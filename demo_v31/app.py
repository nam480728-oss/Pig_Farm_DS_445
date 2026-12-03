#!/usr/bin/env python3
"""V3.1 local testing lab; pig and person detection without tracking."""
from __future__ import annotations
import argparse, base64, csv, hashlib, json, math, shutil, sys, threading, time, uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
WEIGHTS = ROOT / 'models' / 'pig_set_demo.pt'
EXPECTED_HASH = 'cc7fc00b71feacc429493005ea2864097d468135119aba89a3bc6e12d77cf379'
MAX_UPLOAD = 2 * 1024**3
LOCK = threading.RLock()
STOP = threading.Event()
S = {'status':'idle', 'message':'Chọn video để bắt đầu', 'seq':0, 'frame':None, 'preview':None,
     'video':None, 'run':None, 'events':[], 'tracks':[], 'counts':{}, 'processed':0, 'total':0,
     'timestamp':0., 'speed':0., 'mode':None, 'settings':{}, 'stable_count':None, 'count_state':None}
BUSY = {'uploading','starting','running','stopping'}
COUNT_FIELDS = ['detected_count','inside_count','outside_count','boundary_count','person_count','filtered_count']
STATES = {'INSIDE':'Trong chuồng','BOUNDARY':'Chạm biên','OUTSIDE_PENDING':'Đang xác nhận','ESCAPED':'Sổng chuồng','LOST_ESCAPE':'Mất dấu con đã sổng','LOST':'Mất dấu','UNKNOWN':'Ngoài / chưa rõ nguồn','RETURN_PENDING':'Đang xác nhận trở về','RETURNED':'Đã trở về','UNTRACKED':'Chưa có ID'}


def new_dir(prefix):
    p = ROOT/'runs'/f'{prefix}_{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}'
    p.mkdir(parents=True, exist_ok=False)
    return p


def image_jpeg(im, limit=1280):
    import cv2
    h,w=im.shape[:2]
    if w>limit: im=cv2.resize(im,(limit,max(1,round(h*limit/w))),interpolation=cv2.INTER_AREA)
    ok, buf=cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,82])
    if not ok: raise RuntimeError('Không mã hóa được ảnh JPEG')
    return buf.tobytes()


def inspect_video(path):
    import cv2
    cap=cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened(): raise ValueError('Không mở được video. Hãy thử MP4 H.264.')
        fps=float(cap.get(cv2.CAP_PROP_FPS)); total=float(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        ok,im=cap.read()
        if not ok or not math.isfinite(fps) or fps<=0: raise ValueError('Video không có khung hình hoặc FPS không hợp lệ.')
        h,w=im.shape[:2]
        return {'width':w,'height':h,'fps':fps,'total':int(total) if math.isfinite(total) and total>0 else 0},image_jpeg(im)
    finally: cap.release()


def check_model():
    if not WEIGHTS.is_file(): raise FileNotFoundError('Thiếu models/pig_set_demo.pt. Chạy git lfs pull trong dự án.')
    with WEIGHTS.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual!=EXPECTED_HASH: raise ValueError('SHA-256 không khớp model V3 đã chốt (hoặc file chỉ là Git LFS pointer). Không chạy nhầm model.')
    from src.common import check_version
    check_version()


def validate_settings(body, meta):
    from src.business import validate_polygon
    if not isinstance(body,dict): raise ValueError('Dữ liệu cấu hình không hợp lệ')
    pts=body.get('polygon')
    if not isinstance(pts,list) or not 3<=len(pts)<=32: raise ValueError('Vẽ từ 3 đến 32 đỉnh vùng chuồng.')
    clean=[]
    for p in pts:
        if not isinstance(p,list) or len(p)!=2: raise ValueError('Tọa độ không hợp lệ')
        x,y=map(float,p)
        if not (math.isfinite(x) and math.isfinite(y) and 0<=x<=1 and 0<=y<=1): raise ValueError('Đỉnh phải nằm trong ảnh')
        clean.append([x,y])
    validate_polygon([(x*meta['width'],y*meta['height']) for x,y in clean])
    count=body.get('registered_count')
    if type(count) is not int or not 0<=count<=10000: raise ValueError('Số lợn đăng ký phải là số nguyên từ 0 đến 10000')
    device=body.get('device','mps'); mode=body.get('mode','short'); conf=float(body.get('conf',.35)); iou=float(body.get('iou',.6)); size=int(body.get('imgsz',640))
    amin=float(body.get('min_area',0)); amax=float(body.get('max_area',100)); pc=float(body.get('person_conf',.35))
    if device not in ('mps','cpu') or mode not in ('standard','short','veryshort') or not (.05<=conf<=.95 and .1<=iou<=.9 and .05<=pc<=.95) or size not in (640,800,960,1280) or not 0<=amin<amax<=100: raise ValueError('Cấu hình không hợp lệ')
    return dict(polygon=clean,registered_count=count,device=device,mode=mode,conf=conf,imgsz=size,iou=iou,min_area=amin,max_area=amax,person_conf=pc,person=bool(body.get('person',True)),clahe=bool(body.get('clahe',False)),nested=bool(body.get('nested',False)),expanded=bool(body.get('expanded',False)),save_video=bool(body.get('save_video',False)),hold=5.,cooldown=300.,session={'standard':900,'short':15,'veryshort':8}[mode],recount={'standard':120,'short':10,'veryshort':5}[mode])


def publish(**kwargs):
    with LOCK: S.update(kwargs)


def process_video(path,cfg,run):
    cap=None; video_writer=None; n=0; event_count=0; error=None; start=time.perf_counter(); last=-1.; fallbacks=0; history=[]
    try:
        import cv2, numpy as np
        from ultralytics import YOLO
        from src.business import relation, expand, validate_polygon, inside
        from src.common import device_check
        from logic import filter_boxes, Monitor
        check_model(); device_check(cfg['device']); pig=YOLO(str(WEIGHTS))
        if pig.names!={0:'pig'}: raise ValueError('Model pig phải có đúng một lớp pig')
        human=None
        if cfg['person']:
            publish(message='Đang nạp YOLO11n COCO để phát hiện người (lần đầu có thể tải weights)...')
            person_path=ROOT/'models'/'yolo11n.pt'
            human=YOLO(str(person_path) if person_path.is_file() else 'yolo11n.pt')
            if human.names.get(0)!='person': raise ValueError('YOLO11n không có class 0 person')
        cap=cv2.VideoCapture(str(path)); fps=cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not math.isfinite(fps) or fps<=0: raise ValueError('Không đọc được video')
        monitor=Monitor(cfg['registered_count'],cfg['hold'],cfg['cooldown'],cfg['session'],cfg['recount'])
        (run/'settings.json').write_text(json.dumps({**cfg,'weight_sha256':EXPECTED_HASH,'tracking':False},ensure_ascii=False,indent=2))
        contrast=cv2.createCLAHE(clipLimit=2.0,tileGridSize=(8,8))
        publish(status='running',message='Đang xử lý detection thuần — không Tracking ID')
        with (run/'frames.csv').open('w',newline='') as f,(run/'events.jsonl').open('w') as ef,(run/'detections.jsonl').open('w') as df:
            writer=csv.DictWriter(f,fieldnames=['frame','timestamp_s',*COUNT_FIELDS]); writer.writeheader()
            while not STOP.is_set():
                ok,im=cap.read()
                if not ok: break
                h,w=im.shape[:2]; poly=validate_polygon([(x*w,y*h) for x,y in cfg['polygon']]); t=cap.get(cv2.CAP_PROP_POS_MSEC)/1000
                if not math.isfinite(t) or t<0 or t<=last: t=max(n/fps,last+1/fps); fallbacks+=1
                last=t
                src=im
                if cfg['clahe']:
                    lab=cv2.cvtColor(im,cv2.COLOR_BGR2LAB); lab[:,:,0]=contrast.apply(lab[:,:,0]); src=cv2.cvtColor(lab,cv2.COLOR_LAB2BGR)
                opts=dict(imgsz=cfg['imgsz'],iou=cfg['iou'],max_det=300,device=cfg['device'],classes=[0],verbose=False)
                def detect(model,confidence):
                    boxes=model.predict(src,conf=confidence,**opts)[0].boxes; ds=[]
                    if boxes is not None:
                        for b,c in zip(boxes.xyxy.cpu().tolist(),boxes.conf.cpu().tolist()):
                            b=[max(0,min(w,b[0])),max(0,min(h,b[1])),max(0,min(w,b[2])),max(0,min(h,b[3]))]
                            if b[2]>b[0] and b[3]>b[1]: ds.append({'bbox_raw':b,'confidence':float(c)})
                    return ds
                raw=detect(pig,cfg['conf']); ds,removed=filter_boxes(raw,w,h,cfg['min_area'],cfg['max_area'],cfg['nested']); persons=detect(human,cfg['person_conf']) if human else []
                counts=dict(detected_count=len(ds),inside_count=0,outside_count=0,boundary_count=0,person_count=len(persons) if human else None,filtered_count=len(removed))
                display=src.copy(); cv2.polylines(display,[np.asarray(poly,dtype=np.int32)],True,(0,220,255),max(2,w//550))
                def paint(b,label,color):
                    x1,y1,x2,y2=map(int,b); cv2.rectangle(display,(x1,y1),(x2,y2),color,2); cv2.putText(display,label,(x1,max(15,y1-5)),cv2.FONT_HERSHEY_SIMPLEX,max(.4,min(.8,w/1500)),color,2,cv2.LINE_AA)
                for d in ds:
                    b=d['bbox_raw']; rel=relation(b,poly); d['region']=rel; d['bbox_expanded']=expand(b,w,h)
                    if inside(((b[0]+b[2])/2,(b[1]+b[3])/2),poly): counts['inside_count']+=1
                    if rel=='OUTSIDE': counts['outside_count']+=1
                    if rel=='BOUNDARY': counts['boundary_count']+=1
                    color={'INSIDE':(80,220,60),'BOUNDARY':(0,180,255),'OUTSIDE':(50,60,255)}[rel]; paint(b,f'pig {d["confidence"]:.2f}',color)
                    if cfg['expanded']:
                        x1,y1,x2,y2=map(int,d['bbox_expanded']); cv2.rectangle(display,(x1,y1),(x2,y2),(230,175,60),1)
                for d in persons: paint(d['bbox_raw'],f'person {d["confidence"]:.2f}',(255,170,60))
                # Center count follows V3; boundary is an overlapping diagnostic, not outside.
                r=monitor.step(t,counts['inside_count'],counts['outside_count']); events=[]
                for event in r['events']:
                    event_count+=1; name=f'event_{event_count:06d}.jpg'; (run/name).write_bytes(image_jpeg(display)); e={**event,'snapshot':name,'frame':n}; ef.write(json.dumps(e,ensure_ascii=False)+'\n'); ef.flush(); events.append(e)
                writer.writerow({'frame':n,'timestamp_s':round(t,6),**counts}); df.write(json.dumps(dict(frame=n,timestamp_s=t,pigs=ds,persons=persons,filtered=removed),ensure_ascii=False)+'\n')
                if cfg['save_video']:
                    if video_writer is None:
                        video_writer=cv2.VideoWriter(str(run/'annotated.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h))
                        if not video_writer.isOpened(): raise RuntimeError('Không mở được bộ ghi MP4; tắt xuất video để chạy lại')
                    video_writer.write(display)
                if not history or t-history[-1]['t']>=.5: history.append(dict(t=t,inside=counts['inside_count'],outside=counts['outside_count'],person=counts['person_count']))
                n+=1; jpg=image_jpeg(display)
                with LOCK:
                    S['events']=(S['events']+events)[-100:]
                    for e in events:
                        if 'stable_count' in e: S['stable_count']=e['stable_count']; S['count_state']=e['loai']
                    S.update(frame=jpg,seq=S['seq']+1,processed=n,timestamp=t,counts=counts,tracks=[],speed=n/max(time.perf_counter()-start,1e-6),event_count=event_count,history=history[-400:],outside_elapsed=r['outside_elapsed'],outside_active=r['outside_active'],stable_preview=r['stable_preview'])
        if not n and not STOP.is_set(): raise RuntimeError('Không giải mã được frame nào')
    except Exception as exc: error=f'{type(exc).__name__}: {exc}'
    finally:
        if cap is not None: cap.release()
        if video_writer is not None: video_writer.release()
        status='error' if error else 'stopped' if STOP.is_set() else 'done'
        with LOCK: counts=dict(S['counts']); stable=S['stable_count']; state=S['count_state']
        try: (run/'summary.json').write_text(json.dumps(dict(status=status,error=error,frames=n,events=event_count,last_counts=counts,stable_count=stable,count_state=state,elapsed_s=time.perf_counter()-start,timestamp_fallback_frames=fallbacks,farm_validation='NOT_RUN'),ensure_ascii=False,indent=2))
        except Exception as exc: status='error'; error=str(exc)
        publish(status=status,message=error or ('Đã dừng' if status=='stopped' else 'Đã xử lý xong video'))

def snapshot(after=-1):
    with LOCK:
        data={k:v for k,v in S.items() if k not in ('frame','preview','video','run')}
        if S['seq']!=after and S['frame'] is not None: data['image']='data:image/jpeg;base64,'+base64.b64encode(S['frame']).decode('ascii')
        data['has_video']=S['video'] is not None
        data['output_dir']=str(S['run'].relative_to(ROOT)) if S['run'] else None
        data['video_export']=bool(S['run'] and (S['run']/'annotated.mp4').is_file() and S['status'] not in BUSY)
        data['downloads']=bool(S['run'] and S['status'] not in BUSY and (S['run']/'frames.csv').exists())
        return data


class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args): pass
    def reply(self,data,status=200,kind='application/json; charset=utf-8',name=None):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode('utf-8')
        self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        if name: self.send_header('Content-Disposition',f'attachment; filename="{name}"')
        self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError): pass
    def do_GET(self):
        url=urlsplit(self.path)
        try:
            if url.path=='/': return self.reply(Path(__file__).with_name('index.html').read_bytes(),kind='text/html; charset=utf-8')
            if url.path=='/api/state': return self.reply(snapshot(int(parse_qs(url.query).get('after',['-1'])[0])))
            if url.path in ('/api/download','/api/event-image'):
                name=parse_qs(url.query).get('name',[''])[0]
                with LOCK: run=S['run']; busy=S['status'] in BUSY
                if not run: return self.reply({'error':'Chưa có kết quả'},404)
                if url.path=='/api/download':
                    if busy or name not in ('frames.csv','events.jsonl','summary.json','settings.json','detections.jsonl','annotated.mp4'): return self.reply({'error':'Chưa sẵn sàng'},409)
                    p=run/name; mime='text/csv' if name.endswith('.csv') else 'application/octet-stream'
                    if not p.is_file(): return self.reply({'error':'Không có file'},404)
                    self.send_response(200); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(p.stat().st_size)); self.send_header('Content-Disposition',f'attachment; filename="{name}"'); self.end_headers()
                    try:
                        with p.open('rb') as f: shutil.copyfileobj(f,self.wfile,1024*1024)
                    except (BrokenPipeError,ConnectionResetError): pass
                    return
                import re
                if not re.fullmatch(r'event_\d{6,}\.jpg',name): return self.reply({'error':'Tên ảnh không hợp lệ'},400)
                p=run/name
                if not p.is_file(): return self.reply({'error':'Không có ảnh'},404)
                return self.reply(p.read_bytes(),kind='image/jpeg')
            self.reply({'error':'Không tìm thấy'},404)
        except Exception as e: self.reply({'error':str(e)},400)
    def do_POST(self):
        route=urlsplit(self.path).path
        # No cross-origin browser writes: UI is served from this exact local origin.
        origin=self.headers.get('Origin')
        if origin and origin not in ('http://'+self.headers.get('Host',''),): return self.reply({'error':'Origin không hợp lệ'},403)
        try:
            if route=='/api/upload': return self.upload()
            length=int(self.headers.get('Content-Length','0'))
            if not 0<=length<=65536: return self.reply({'error':'Request quá lớn'},413)
            body=json.loads(self.rfile.read(length) or b'{}')
            if route=='/api/start':
                with LOCK:
                    if S['status'] in BUSY or S['video'] is None: return self.reply({'error':'Hãy tải video hoặc chờ lượt chạy hiện tại'},409)
                    cfg=validate_settings(body,S['meta']); run=new_dir('demo_v31'); path=S['video']; STOP.clear()
                    S.update(status='starting',message='Đang nạp model V3...',run=run,events=[],tracks=[],counts={},processed=0,timestamp=0.,speed=0.,mode=cfg['mode'],settings=cfg,stable_count=None,count_state=None,event_count=0,history=[],outside_elapsed=0,outside_active=False,stable_preview=None,frame=S['preview'],seq=S['seq']+1)
                    thread=threading.Thread(target=process_video,args=(path,cfg,run),daemon=True); thread.start()
                return self.reply({'ok':True})
            if route=='/api/preview':
                with LOCK:
                    if S['status'] in BUSY or not S['video']: return self.reply({'error':'Chưa sẵn sàng'},409)
                    S.update(status='ready',message='Chỉnh vùng chuồng hoặc cấu hình rồi chạy lại',frame=S['preview'],seq=S['seq']+1)
                return self.reply({'ok':True})
            if route=='/api/stop':
                with LOCK:
                    if S['status'] in ('starting','running','stopping'): STOP.set(); S.update(status='stopping',message='Đang dừng sau frame hiện tại...')
                return self.reply({'ok':True})
            self.reply({'error':'Không tìm thấy'},404)
        except Exception as e: self.reply({'error':str(e)},400)
    def upload(self):
        length=int(self.headers.get('Content-Length','0'))
        if not 0<length<=MAX_UPLOAD: return self.reply({'error':'Video tối đa 2 GiB'},413)
        suffix=Path(parse_qs(urlsplit(self.path).query).get('name',['video.mp4'])[0]).suffix.lower()
        if suffix not in ('.mp4','.mov','.avi','.mkv','.m4v','.webm'): return self.reply({'error':'Định dạng không được hỗ trợ'},400)
        with LOCK:
            if S['status'] in BUSY: return self.reply({'error':'Đang có tác vụ'},409)
            S.update(status='uploading',message='Đang nhận video...')
        folder=None
        try:
            folder=new_dir('demo_v31_upload'); path=folder/('source'+suffix)
            with path.open('wb') as f:
                remain=length
                while remain:
                    chunk=self.rfile.read(min(remain,1024*1024))
                    if not chunk: raise ValueError('Tải video bị gián đoạn')
                    f.write(chunk); remain-=len(chunk)
            meta,jpg=inspect_video(path)
            with LOCK:
                old=S['video']; S.update(video=path,meta=meta,preview=jpg,frame=jpg,seq=S['seq']+1,total=meta['total'],status='ready',message='Vẽ vùng chuồng rồi bấm Chạy',run=None,events=[],tracks=[],counts={},processed=0,timestamp=0.,speed=0.,mode=None,settings={},stable_count=None,count_state=None,event_count=0,history=[],outside_elapsed=0,outside_active=False,stable_preview=None)
            # Preserve uploaded videos for reproducible comparisons.
            self.reply({'ok':True,'meta':meta})
        except Exception as e:
            if folder: shutil.rmtree(folder,ignore_errors=True)
            publish(status='ready' if S['video'] else 'idle',message=str(e)); self.reply({'error':str(e)},400)


def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=8766); a=p.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
    print(f'Pig Monitor V3.1 Testing Lab: http://127.0.0.1:{a.port}',flush=True)
    print('Local only. Ctrl+C to exit. Videos and outputs remain in runs/.',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: STOP.set()
    finally: server.server_close()

if __name__=='__main__': main()
