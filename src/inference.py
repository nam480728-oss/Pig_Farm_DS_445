from pathlib import Path
import time, json, math
from .common import ROOT, newdir, load, dump, check_version, device_check, sha
from .business import Engine, expand


def infer(args):
    check_version(); torch=device_check(args.device); from ultralytics import YOLO
    import cv2
    if not args.weights.is_file() or not args.source.exists(): raise FileNotFoundError('weights/source không tồn tại')
    conf=args.conf; nms=args.iou; size=args.imgsz
    if args.inference:
        payload=load(args.inference); cfg=payload['config']; size=cfg['imgsz']; conf=cfg['confidence']; nms=cfg['nms_iou']
        if payload.get('weight_sha256')!=sha(args.weights): raise RuntimeError('inference config không thuộc weights này')
    if not(0<conf<1 and 0<nms<1): raise ValueError('conf/iou phải trong (0,1)')
    model=YOLO(str(args.weights));
    if len(model.names)!=1 or model.names.get(0)!='pig': raise RuntimeError('Weights không phải model pig một class')
    out=newdir(args.command); opts=dict(imgsz=size,iou=nms,max_det=300,device=args.device,classes=[0],verbose=False)
    if args.command=='predict':
        r=model.predict(str(args.source),conf=conf,save=True,project=str(out),name='images',**opts)
        dump(out/'detections.json',[{'image':v.path,'count':len(v.boxes),'detections':[{'bbox_raw':b,'bbox_expanded':expand(b,v.orig_shape[1],v.orig_shape[0]),'confidence':c} for b,c in zip(v.boxes.xyxy.cpu().tolist(),v.boxes.conf.cpu().tolist())]} for v in r]); print(out); return
    zone=load(args.zones); cap=cv2.VideoCapture(str(args.source)); fps=cap.get(cv2.CAP_PROP_FPS)
    if not cap.isOpened() or not math.isfinite(fps) or fps<=0: raise RuntimeError('Video không mở được hoặc FPS không hợp lệ')
    writer=None; engine=None; i=0; last=-1.; start=time.perf_counter(); frames=out/'frames.jsonl'; ev=out/'events.jsonl'; timestamp_fallback=0
    try:
        with frames.open('w') as f,ev.open('w') as ef:
            while True:
                ok,im=cap.read()
                if not ok: break
                h,w=im.shape[:2]
                if engine is None:
                    polygon=[(x*w,y*h) for x,y in zone['polygon_normalized']]
                    if any(not (0<=x<=w and 0<=y<=h) for x,y in polygon): raise ValueError('ROI phải nằm trong ảnh')
                    engine=Engine(polygon,zone['registered_count'],hold=zone.get('hold_seconds',5),cooldown=zone.get('cooldown_seconds',300),max_gap=zone.get('max_gap_seconds',1))
                    writer=cv2.VideoWriter(str(out/'annotated.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h))
                    if not writer.isOpened(): raise RuntimeError('Không tạo được video đầu ra')
                t=cap.get(cv2.CAP_PROP_POS_MSEC)/1000
                if not math.isfinite(t) or t<0 or t<=last: t=max(i/fps,last+1/fps); timestamp_fallback+=1
                last=t
                # Low threshold for association; business counts use operational confidence.
                r=model.track(im,persist=True,tracker='botsort.yaml',conf=min(conf,.1),**opts)[0]; boxes=r.boxes
                ids=boxes.id.cpu().tolist() if boxes.id is not None else [None]*len(boxes)
                ds=[]
                for b,c,tid in zip(boxes.xyxy.cpu().tolist(),boxes.conf.cpu().tolist(),ids):
                    if c<conf: continue
                    b=[max(0.,min(w,b[0])),max(0.,min(h,b[1])),max(0.,min(w,b[2])),max(0.,min(h,b[3]))]
                    if b[2]<=b[0] or b[3]<=b[1]: continue
                    ds.append({'bbox_raw':b,'bbox_expanded':expand(b,w,h),'confidence':c,'track_id':int(tid) if tid is not None else None})
                result=engine.process(t,ds); import numpy as np
                cv2.polylines(im,[np.asarray(engine.poly,dtype=np.int32)],True,(0,255,255),2)
                for d in ds:
                    x1,y1,x2,y2=map(int,d['bbox_raw']); state=result['states'].get(str(d['track_id']),'UNTRACKED'); color=(0,0,255) if state=='ESCAPED' else (0,255,0)
                    cv2.rectangle(im,(x1,y1),(x2,y2),color,2); cv2.putText(im,f'{d["track_id"]} {state}',(x1,max(12,y1-4)),cv2.FONT_HERSHEY_SIMPLEX,.4,color,1)
                cv2.putText(im,f'Inside {result["inside_count"]} | Escape {result["confirmed_escape_count"]} | Lost {result["lost_escape_count"]}',(10,25),cv2.FONT_HERSHEY_SIMPLEX,.6,(0,255,255),2)
                for j,event in enumerate(result['events']):
                    img=out/f'event_{i}_{j}.jpg'; cv2.imwrite(str(img),im)
                    # Offline video seconds, not fake wall-clock times. Diagnostic schema only.
                    obj={'loai':event['loai'],'o':zone['pen_id'],'thoi_gian':t,'muc':'canh_bao' if event['loai'] in ('lac_chuong','dem_thieu') else 'thong_tin','anh':str(img),'du_lieu':{**event,'so_lon_song':result['confirmed_escape_count'],'so_chua_ro':result['lost_escape_count']}}
                    ef.write(json.dumps(obj,ensure_ascii=False)+'\n')
                f.write(json.dumps({'frame':i,'timestamp_s':t,'detections':ds,**result},ensure_ascii=False)+'\n'); writer.write(im); i+=1
    finally:
        cap.release()
        if writer: writer.release()
    if not i: raise RuntimeError('No frames decoded')
    elapsed=time.perf_counter()-start; dump(out/'video_summary.json',{'frames':i,'seconds':elapsed,'end_to_end_fps':i/elapsed,'timestamp_fallback_frames':timestamp_fallback,'status':'DEMO_ONLY','warning':'Track-only counts; ID changes and missing observations can affect output. Not farm validation.'}); print(out)
