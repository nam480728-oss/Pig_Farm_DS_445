#!/usr/bin/env python3
"""Pig V3 command line: run with conda run -n pig_v3 python pig.py ..."""
import argparse, sys, time, csv, subprocess, inspect, platform, math
from pathlib import Path
from src.common import ROOT, DATA, dump, load, newdir, check_version, device_check
from src.data import require_audit, working_copy
from src.training import train, read_config, resource


def doctor(device):
    import torch, torchvision, numpy as np, cv2, ultralytics, pandas, matplotlib, scipy, lap, psutil, yaml
    check_version(); device_check(device)
    a=np.ones((4,4),np.float32); assert np.array_equal(torch.from_numpy(a).numpy(),a)
    net=torch.nn.Conv2d(3,8,3).to(device); opt=torch.optim.AdamW(net.parameters(),lr=.0005)
    x=torch.randn(2,3,32,32,device=device); loss=net(x).square().mean(); loss.backward(); opt.step(); assert torch.isfinite(loss).item()
    if device=='mps': torch.mps.synchronize()
    from ultralytics.engine.trainer import BaseTrainer
    from ultralytics.data.base import BaseDataset
    check=subprocess.run([sys.executable,'-m','pip','check'],capture_output=True,text=True)
    info={'python':sys.version,'executable':sys.executable,'platform':platform.platform(),'device':device,'torch':torch.__version__,'torchvision':torchvision.__version__,'ultralytics':ultralytics.__version__,'numpy':np.__version__,'opencv':cv2.__version__,'pip_check':check.stdout+check.stderr,'loss':loss.item(),'resources':resource(torch)}
    dump(ROOT/'reports'/'doctor.json',info)
    # Local library source, exact installed version, for technical verification.
    out=ROOT/'reports'/'installed_source_notes.txt'; out.parent.mkdir(exist_ok=True)
    with out.open('w',encoding='utf-8') as f:
        for cls,names in [(BaseTrainer,['_setup_scheduler','optimizer_step']),(BaseDataset,['cache_images','cache_images_to_disk','load_image'])]:
            for name in names:
                try: f.write(f'\n===== {cls.__name__}.{name} =====\n'+inspect.getsource(getattr(cls,name)))
                except (AttributeError,OSError,TypeError) as exc: f.write(f'\nUnavailable {name}: {exc}\n')
    if check.returncode: raise RuntimeError('pip check FAIL, xem reports/doctor.json')
    print('DOCTOR PASS:',info)


def config(args,kind):
    c=read_config()
    for k in ('epochs','batch','imgsz','lr0','seed'):
        value=getattr(args,k,None)
        if value is not None: c[k]=value
    if kind=='main' and not 20<=c['epochs']<=40: raise ValueError('Main: epochs 20–40')
    if kind!='main': c['patience']=0; c['close_mosaic']=0 # identical pilot conditions; no early stop
    return c


def run_train(args,report):
    kind=args.command; c=config(args,kind); fraction=1.0 if kind=='main' else args.fraction; vf=1.0 if kind=='main' else args.val_fraction
    t=time.perf_counter(); data=working_copy(report,args.cache,fraction,vf,c['seed'],fresh=args.fresh); prepare=time.perf_counter()-t
    return train(data,c,args.cache,kind,fraction,vf,report['fingerprint'],args.device,prepare_seconds=prepare)


def run_benchmark(args,report):
    import statistics
    c=config(args,'pilot'); results=[]; folder=newdir('benchmark_'+args.axis)
    if args.axis=='cache': variations=[('none',{},'cold'),('disk',{},'cold'),('disk',{},'warm'),('ram',{},'cold')]
    elif args.axis=='lr': variations=[(args.cache,{'lr0':v},'standard') for v in (.0003,.0005,.001)]
    elif args.axis=='size': variations=[(args.cache,{'imgsz':v},'standard') for v in (640,800,960)]
    else: variations=[(args.cache,{'batch':v},'standard') for v in (2,4,8)]
    disk_data=None
    for mode,change,phase in variations:
        cc={**c,**change}; start=time.perf_counter(); row={'axis':args.axis,'cache':mode,'phase':phase,'lr0':cc['lr0'],'imgsz':cc['imgsz'],'batch':cc['batch'],'epochs':cc['epochs'],'fraction':args.fraction,'val_fraction':args.val_fraction}
        run=newdir('benchmark_trial'); row['run']=str(run)
        try:
            if phase=='warm':
                if disk_data is None: raise RuntimeError('Disk cold run failed')
                data=disk_data
            else:
                data=working_copy(report,mode,args.fraction,args.val_fraction,cc['seed'],fresh=args.axis=='cache')
            prep=time.perf_counter()-start
            # Fresh process per trial to release MPS/RAM, keep failures visible.
            job={'data':str(data),'cfg':cc,'mode':mode,'kind':'benchmark','fraction':args.fraction,'val_fraction':args.val_fraction,'fingerprint':report['fingerprint'],'device':args.device,'run':str(run),'prepare_seconds':prep}
            dump(run/'job.json',job)
            subprocess.run([sys.executable,str(ROOT/'pig.py'),'_worker','--job',str(run/'job.json')],check=True)
            if args.axis=='cache' and mode=='disk' and phase=='cold': disk_data=data
            status=load(run/'status.json'); times=[r['seconds'] for r in status['epoch_rows']]
            n_train=load(Path(data).parent/'manifest.json')['rows']; n_train=sum(r['split']=='train' for r in n_train)
            median=statistics.median(times[1:] or times)
            row.update(state='PASS',prepare_s=prep,setup_s=status['setup_seconds'],median_epoch_s=median,train_images_per_epoch=n_train,images_per_epoch_second=n_train/median,total_session_s=status['session_seconds'],estimated_30_same_subset_s=prep+status['setup_seconds']+30*median,resource_sampled_extrema=status['resource_sampled_extrema'])
            log=run/'training'/'results.csv'
            if log.exists():
                with log.open() as f: vals=[{k.strip():v for k,v in x.items()} for x in csv.DictReader(f)]
                if vals:
                    best=max(vals,key=lambda r:float(r['metrics/mAP50-95(B)']))
                    row.update(val_map50_95=float(best['metrics/mAP50-95(B)']),val_recall=float(best['metrics/recall(B)']),val_precision=float(best['metrics/precision(B)']))
        except Exception as exc: row.update(state='FAIL',error=repr(exc))
        results.append(row); dump(folder/'benchmark.json',results)
        keys=list(dict.fromkeys(k for r in results for k in r))
        with (folder/'benchmark.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=keys); w.writeheader(); w.writerows(results)
    print('Benchmark report:',folder/'benchmark.csv')
    print('Subset timing is not a full dataset training time estimate; use --fraction 1 --val-fraction 1 for full benchmark.')


def parser():
    p=argparse.ArgumentParser(description='Pig_Det_V3 – YOLO11m standalone training')
    p.add_argument('--dataset',type=Path,default=DATA,help='Original dataset (read-only)'); p.add_argument('--device',choices=['mps','cpu'],default='mps')
    sp=p.add_subparsers(dest='command',required=True)
    sp.add_parser('doctor'); sp.add_parser('audit')
    for name in ('smoke','pilot','main','benchmark'):
        q=sp.add_parser(name); q.add_argument('--cache',choices=['none','disk','ram'],default='disk'); q.add_argument('--imgsz',type=int,choices=[640,800,960],default=640 if name=='smoke' else None); q.add_argument('--batch',type=int,choices=[1,2,4,8],default=2 if name=='smoke' else None); q.add_argument('--epochs',type=int,default=2 if name in ('smoke','benchmark') else 5 if name=='pilot' else None); q.add_argument('--lr0',type=float); q.add_argument('--seed',type=int); q.add_argument('--fresh',action='store_true')
        if name!='main': q.add_argument('--fraction',type=float,default=.1 if name in ('smoke','benchmark') else 1.0); q.add_argument('--val-fraction',type=float,default=.2 if name in ('smoke','benchmark') else 1.0)
        if name=='benchmark': q.add_argument('--axis',choices=['cache','lr','size','batch'],required=True)
    q=sp.add_parser('resume'); q.add_argument('--run',type=Path,required=True)
    q=sp.add_parser('prepare'); q.add_argument('--cache',choices=['none','disk','ram'],default='disk'); q.add_argument('--fresh',action='store_true')
    for name in ('calibrate','test','release'):
        q=sp.add_parser(name); q.add_argument('--run',type=Path,required=True)
        if name=='calibrate': q.add_argument('--sizes',type=int,nargs='+',choices=[640,800,960],default=[800,960]); q.add_argument('--ious',type=float,nargs='+',default=[.5,.6,.7,.8,.85])
    q=sp.add_parser('predict'); q.add_argument('--weights',type=Path,required=True); q.add_argument('--source',type=Path,required=True); q.add_argument('--inference',type=Path); q.add_argument('--imgsz',type=int,default=960); q.add_argument('--conf',type=float,default=.25); q.add_argument('--iou',type=float,default=.7)
    q=sp.add_parser('video'); q.add_argument('--weights',type=Path,required=True); q.add_argument('--source',type=Path,required=True); q.add_argument('--zones',type=Path,required=True); q.add_argument('--inference',type=Path); q.add_argument('--imgsz',type=int,default=960); q.add_argument('--conf',type=float,default=.25); q.add_argument('--iou',type=float,default=.7)
    q=sp.add_parser('_worker'); q.add_argument('--job',type=Path,required=True)
    return p


def main():
    args=parser().parse_args(); cmd=args.command
    if cmd=='doctor': return doctor(args.device)
    if cmd=='_worker': return train(**load(args.job))
    if cmd in ('predict','video'):
        from src.inference import infer
        return infer(args)
    if cmd=='release':
        from src.evaluation import release
        return release(args.run)
    report=require_audit(args.dataset)
    if cmd=='audit': return
    if cmd=='prepare':
        print('Working dataset:',working_copy(report,args.cache,fresh=args.fresh)); print('Native image cache is generated by Ultralytics at trainer initialization.'); return
    if cmd in ('smoke','pilot','main'): return run_train(args,report)
    if cmd=='benchmark': return run_benchmark(args,report)
    if cmd=='resume':
        run=args.run.resolve(); meta=load(run/'run_config.json')
        if meta['dataset_fingerprint']!=report['fingerprint']: raise RuntimeError('Dataset thay đổi')
        data=Path(meta['data']); checked=working_copy(report,meta['cache'],meta['fraction'],meta['val_fraction'],meta['config']['seed'])
        if checked.resolve()!=data.resolve(): raise RuntimeError('Resume chỉ hỗ trợ working copy chuẩn, không --fresh')
        return train(data,meta['config'],meta['cache'],meta['kind'],meta['fraction'],meta['val_fraction'],meta['dataset_fingerprint'],meta['device'],run=run,resume=True)
    from src.evaluation import calibrate,final_test
    if cmd=='calibrate':
        if any(not 0<x<1 for x in args.ious): raise ValueError('IoU phải trong (0,1)')
        data=working_copy(report,'none'); return calibrate(args.run,data,report,args.device,sizes=args.sizes,ious=args.ious)
    if cmd=='test':
        data=working_copy(report,'none',test=True); return final_test(args.run,data,report,args.device)

if __name__=='__main__': main()
