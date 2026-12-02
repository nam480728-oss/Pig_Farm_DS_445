"""Official AP and independent operational counting/detection metrics."""
import csv, math, time, shutil
from pathlib import Path
from .common import ROOT, dump, load, sha, images, check_version, device_check, newdir
from .data import parse_label


def iou(a,b):
    w=max(0,min(a[2],b[2])-max(a[0],b[0])); h=max(0,min(a[3],b[3])-max(a[1],b[1])); inter=w*h
    union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter
    return inter/union if union>0 else 0.


def match(pred,gt,threshold=.5):
    used=set(); matches=[]
    for box,confidence in sorted(pred,key=lambda x:-x[1]):
        available=[(iou(box,g),i) for i,g in enumerate(gt) if i not in used]
        if available:
            score,index=max(available)
            if score>=threshold: used.add(index); matches.append(index)
    return matches


def summarize(rows):
    if not rows: raise ValueError('Không có ảnh để đánh giá')
    tp=sum(r['tp'] for r in rows); fp=sum(r['fp'] for r in rows); fn=sum(r['fn'] for r in rows); n=len(rows)
    p=tp/(tp+fp) if tp+fp else 0.; r=tp/(tp+fn) if tp+fn else 0.
    errs=[x['pred']-x['gt'] for x in rows]
    d={'images':n,'tp':tp,'fp':fp,'fn':fn,'precision':p,'recall':r,'f1':2*p*r/(p+r) if p+r else 0.,'mae':sum(map(abs,errs))/n,'rmse':math.sqrt(sum(e*e for e in errs)/n),'bias':sum(errs)/n,'exact_count':sum(e==0 for e in errs)/n,'under_count':sum(e<0 for e in errs)/n,'over_count':sum(e>0 for e in errs)/n}
    for group in ('isolated','near','crowded','small'):
        a=sum(x[group+'_tp'] for x in rows); b=sum(x[group+'_gt'] for x in rows); d[group+'_recall']=a/b if b else None; d[group+'_support']=b
    return d


def per_image(pred,gt,name):
    matched=set(match(pred,gt)); row={'image':name,'gt':len(gt),'pred':len(pred),'tp':len(matched),'fp':len(pred)-len(matched),'fn':len(gt)-len(matched)}
    for g in ('isolated','near','crowded','small'): row[g+'_tp']=row[g+'_gt']=0
    for i,b in enumerate(gt):
        overlap=max((iou(b,c) for j,c in enumerate(gt) if j!=i),default=0.)
        group='isolated' if overlap<.1 else 'near' if overlap<.3 else 'crowded'
        for g in [group]+(['small'] if (b[2]-b[0])*(b[3]-b[1])<.01 else []):
            row[g+'_gt']+=1; row[g+'_tp']+=i in matched
    return row


def predictions(model, root, split, imgsz, nms, device, min_conf=.1):
    import cv2
    files=images(root,split); gt={}; preds={}; durations=[]
    for path in files:
        # Read one image at a time to bound memory.
        im=cv2.imread(str(path));
        if im is None: raise RuntimeError(f'Ảnh lỗi {path}')
        h,w=im.shape[:2]; labels=parse_label(root/'labels'/split/(path.stem+'.txt'))
        gt[path.name]=[(x-bw/2,y-bh/2,x+bw/2,y+bh/2) for x,y,bw,bh in labels]
        result=model.predict(im,imgsz=imgsz,conf=min_conf,iou=nms,max_det=300,device=device,classes=[0],verbose=False)[0]
        b=result.boxes
        preds[path.name]=[(tuple(map(float,xy)),float(c)) for xy,c in zip(b.xyxyn.cpu().tolist(),b.conf.cpu().tolist())]
        durations.append(float(sum(result.speed.values())))
    return gt,preds,durations


def rows_at(gt,pred,conf):
    return [per_image([p for p in pred[name] if p[1]>=conf],boxes,name) for name,boxes in gt.items()]


def write_csv(path,rows):
    if not rows: return
    with Path(path).open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def verify_run(run):
    run=Path(run).resolve(); status=load(run/'status.json'); meta=load(run/'run_config.json'); weight=run/'training'/'weights'/'best.pt'
    if status['state']!='PASS' or meta['kind']!='main' or meta['fraction']!=1 or meta['val_fraction']!=1: raise RuntimeError('Chỉ run main toàn bộ train/val đã PASS được calibration/test')
    if sha(weight)!=status['best_sha256']: raise RuntimeError('best.pt checksum mismatch')
    return run,meta,weight


def calibrate(run,data,report,device,sizes=(640,800,960),ious=(.5,.6,.7,.8,.85),confs=(.1,.15,.2,.25,.3,.35,.4,.5)):
    check_version(); device_check(device); from ultralytics import YOLO
    run,meta,weight=verify_run(run)
    if meta['dataset_fingerprint']!=report['fingerprint']: raise RuntimeError('Dataset đổi sau train')
    if (run/'final_test.json').exists(): raise RuntimeError('Đã final test, không calibrate lại run này')
    model=YOLO(str(weight)); root=Path(data).parent; rows=[]
    for size in sizes:
        for nms in ious:
            gt,pred,times=predictions(model,root,'val',size,nms,device,min(confs))
            for conf in confs:
                s=summarize(rows_at(gt,pred,conf)); rows.append({'imgsz':size,'nms_iou':nms,'confidence':conf,'mean_model_ms':sum(times[1:] or times)/len(times[1:] or times),**s})
            print(f'Calibration val: size={size}, NMS={nms}',flush=True)
    write_csv(run/'calibration.csv',rows)
    eligible=[r for r in rows if r['precision']>=.90 and r['recall']>=.95]
    # Prefer count error among target-meeting choices; otherwise choose F1, not test.
    choice=min(eligible,key=lambda r:(r['mae'],-r['recall'],-r['f1'],r['mean_model_ms'])) if eligible else max(rows,key=lambda r:(r['f1'],-r['mae'],r['recall']))
    dump(run/'inference.json',{'config':choice,'met_pr_target':bool(eligible),'weight_sha256':sha(weight),'dataset_fingerprint':report['fingerprint'],'selection':'validation only; precision>=.90 and recall>=.95, minimize MAE; fallback max F1'})
    print('Calibration saved:',run/'inference.json',flush=True)


def final_test(run,data,report,device):
    check_version(); device_check(device); from ultralytics import YOLO
    run,meta,weight=verify_run(run); cal=load(run/'inference.json'); cfg=cal['config']
    if (run/'final_test.json').exists(): raise RuntimeError('Final test đã được ghi nhận; không dùng test để chỉnh ngưỡng')
    if cal['weight_sha256']!=sha(weight) or cal['dataset_fingerprint']!=report['fingerprint'] or meta['dataset_fingerprint']!=report['fingerprint']: raise RuntimeError('Model/dataset không khớp calibration')
    model=YOLO(str(weight)); size=cfg['imgsz']; nms=cfg['nms_iou']; conf=cfg['confidence']
    ap=model.val(data=str(data),split='test',imgsz=size,batch=2,device=device,conf=.001,iou=nms,max_det=300,workers=0,plots=True,project=str(run),name='test_ap',exist_ok=False)
    official={'map50':float(ap.box.map50),'map75':float(ap.box.map75),'map50_95':float(ap.box.map),'precision_curve':float(ap.box.mp),'recall_curve':float(ap.box.mr)}
    gt,pred,times=predictions(model,Path(data).parent,'test',size,nms,device,conf); rows=rows_at(gt,pred,conf); s=summarize(rows)
    write_csv(run/'test_per_image.csv',rows); worst=sorted(rows,key=lambda x:(x['fn']+x['fp'],abs(x['pred']-x['gt'])),reverse=True)[:12]
    write_csv(run/'test_worst.csv',worst)
    import cv2
    out=run/'test_examples'; out.mkdir(exist_ok=True)
    for r in worst:
        name=r['image']; im=cv2.imread(str(Path(data).parent/'images'/'test'/name)); h,w=im.shape[:2]
        def draw(box,col):
            x1,y1,x2,y2=box; cv2.rectangle(im,(round(x1*w),round(y1*h)),(round(x2*w),round(y2*h)),col,2)
        for g in gt[name]: draw(g,(0,255,0))
        for p,c in pred[name]:
            if c>=conf: draw(p,(0,100,255))
        cv2.imwrite(str(out/name),im)
    dump(run/'final_test.json',{'official_ap':official,'operational':s,'mean_model_ms':sum(times[1:] or times)/len(times[1:] or times),'weight_sha256':sha(weight),'calibration_sha256':sha(run/'inference.json'),'dataset_fingerprint':report['fingerprint'],'benchmark_ap_pass':official['map50_95']>=.80,'operating_targets_pass':official['map50']>=.95 and s['precision']>=.90 and s['recall']>=.95 and s['f1']>=.92,'farm_validation':'NOT_RUN','note':'AP dùng conf=.001; operational dùng confidence đã khóa. Thời gian model không phải FPS toàn pipeline.'})
    print('Test report:',run/'final_test.json',flush=True)


def release(run):
    run,meta,weight=verify_run(run); report=load(run/'final_test.json')
    if report['weight_sha256']!=sha(weight) or report['calibration_sha256']!=sha(run/'inference.json'): raise RuntimeError('Test/calibration không khớp model')
    if not report['benchmark_ap_pass'] or not report['operating_targets_pass']: raise RuntimeError('Chưa đạt tiêu chí benchmark; không xuất pig_set.pt')
    dest=run/'release'; dest.mkdir(exist_ok=False); shutil.copy2(weight,dest/'pig_set.pt'); shutil.copy2(run/'inference.json',dest/'inference.json'); shutil.copy2(run/'final_test.json',dest/'final_test.json'); dump(dest/'release_status.json',{'state':'BENCHMARK_CANDIDATE','farm_and_pipeline':'NOT_RUN','sha256':sha(dest/'pig_set.pt')})
    print('Benchmark candidate:',dest/'pig_set.pt')
