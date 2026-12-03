#!/usr/bin/env python3
"""Same-frame comparison; optional manually verified visible pig counts (not AP)."""
import argparse,csv,math,json,time
from pathlib import Path
from itertools import product
import app
from logic import filter_boxes

def main():
    p=argparse.ArgumentParser();p.add_argument('--video',type=Path,required=True);p.add_argument('--samples',type=int,default=5);p.add_argument('--device',choices=['mps','cpu'],default='mps');p.add_argument('--truth',type=Path,help='CSV columns frame,count; counts of visible pigs on full frame');a=p.parse_args()
    if not 1<=a.samples<=30 or not a.video.is_file():p.error('Video must exist; samples 1..30')
    import cv2
    from ultralytics import YOLO
    from src.common import device_check
    app.check_model();device_check(a.device); model=YOLO(str(app.WEIGHTS));assert model.names=={0:'pig'}
    cap=cv2.VideoCapture(str(a.video));total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));fps=cap.get(cv2.CAP_PROP_FPS)
    if not cap.isOpened() or total<=0 or not math.isfinite(fps) or fps<=0:raise ValueError('Cannot read video metadata')
    truth={}
    if a.truth:
        with a.truth.open() as f:
            for r in csv.DictReader(f):
                if r['count'].strip():
                    k,v=int(r['frame']),int(r['count']);
                    if not 0<=k<total or v<0 or k in truth:raise ValueError('Invalid truth frame/count')
                    truth[k]=v
        if not truth:raise ValueError('No verified count in truth CSV')
    indices=sorted(truth) if truth else sorted(set(round(i*(total-1)/max(1,a.samples-1)) for i in range(a.samples)))
    run=app.new_dir('v31_compare');(run/'raw').mkdir();(run/'predictions').mkdir();rows=[];clahe=cv2.createCLAHE(2.,(8,8))
    configs=[(640,.35,.60,False,False),(640,.15,.60,False,False),(960,.35,.60,False,False),(960,.15,.60,False,False),(1280,.35,.60,False,False),(960,.35,.45,False,False),(960,.35,.60,True,False),(960,.35,.60,False,True)]
    try:
        for frame in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES,frame);ok,im=cap.read()
            if not ok: raise RuntimeError(f'Cannot decode {frame}')
            cv2.imwrite(str(run/'raw'/f'frame_{frame:06d}.jpg'),im);h,w=im.shape[:2]
            print(f'Frame {frame} / {total} ({frame/fps:.2f}s)',flush=True)
            for size,conf,iou,contrast,nested in configs:
                name=f's{size}_c{conf:.2f}_i{iou:.2f}_clahe{int(contrast)}_nested{int(nested)}';src=im
                if contrast:
                    lab=cv2.cvtColor(im,cv2.COLOR_BGR2LAB);lab[:,:,0]=clahe.apply(lab[:,:,0]);src=cv2.cvtColor(lab,cv2.COLOR_LAB2BGR)
                start=time.perf_counter();boxes=model.predict(src,imgsz=size,conf=conf,iou=iou,max_det=300,classes=[0],device=a.device,verbose=False)[0].boxes
                ds=[dict(bbox_raw=b,confidence=c) for b,c in zip(boxes.xyxy.cpu().tolist(),boxes.conf.cpu().tolist())];kept,removed=filter_boxes(ds,w,h,nested=nested);elapsed=time.perf_counter()-start
                display=src.copy()
                for d in kept:
                    x,y,X,Y=map(int,d['bbox_raw']);cv2.rectangle(display,(x,y),(X,Y),(0,220,0),2);cv2.putText(display,f'{d["confidence"]:.2f}',(x,max(15,y-3)),cv2.FONT_HERSHEY_SIMPLEX,.6,(0,220,0),2)
                cv2.imwrite(str(run/'predictions'/f'{frame:06d}_{name}.jpg'),display);ref=truth.get(frame)
                rows.append(dict(frame=frame,seconds=frame/fps,config=name,count=len(kept),raw_count=len(ds),removed=len(removed),truth=ref,absolute_error=abs(len(kept)-ref) if ref is not None else None,squared_error=(len(kept)-ref)**2 if ref is not None else None,elapsed_ms=elapsed*1000))
    finally:cap.release()
    with (run/'counts.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    with (run/'truth_template.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['frame','count']);writer.writerows((k,truth.get(k,'')) for k in indices)
    summary=[]
    for name in sorted({r['config'] for r in rows}):
        group=[r for r in rows if r['config']==name];v=[r for r in group if r['truth'] is not None];n=len(group);summary.append(dict(config=name,frames=n,mean_count=sum(r['count'] for r in group)/n,verified_frames=len(v),mae=sum(r['absolute_error'] for r in v)/len(v) if v else None,rmse=math.sqrt(sum(r['squared_error'] for r in v)/len(v)) if v else None,mean_ms=sum(r['elapsed_ms'] for r in group)/n))
    with (run/'summary.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    (run/'provenance.json').write_text(json.dumps(dict(video=str(a.video.resolve()),sha256=app.EXPECTED_HASH,device=a.device,frames=indices,truth=str(a.truth) if a.truth else None),indent=2))
    print('Output:',run);print('Counts are not accuracy without verified labels. MAE/RMSE only for manually counted frames.')
if __name__=='__main__':main()
