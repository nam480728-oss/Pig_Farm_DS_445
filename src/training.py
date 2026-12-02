"""Native Ultralytics training, independently monitored fixed LR."""
import csv, math, time, sys, platform, os
from pathlib import Path
from .common import ROOT, dump, load, sha, check_version, device_check, newdir

class LRMonitor:
    def __init__(self, file, lr):
        self.path=Path(file); self.lr=float(lr); self.step=0; self.optimizer=None; self.handle=None; self.epoch=0
        if self.path.exists():
            with self.path.open() as f:
                for row in csv.DictReader(f):
                    if row['passed']!='True' or abs(float(row['actual_lr'])-self.lr)>1e-9: raise RuntimeError('LR log cũ không hợp lệ')
                    self.step=max(self.step,int(row['step']))
        else:
            with self.path.open('w',newline='') as f: csv.writer(f).writerow(['epoch','step','group','expected_lr','actual_lr','passed'])
    def attach(self, optimizer):
        if self.optimizer is optimizer: return
        if self.handle: self.handle.remove()
        self.optimizer=optimizer; self.handle=optimizer.register_step_pre_hook(self.before_step)
    def before_step(self, optimizer, args, kwargs):
        self.step+=1; self.verify(optimizer,log=True)
    def verify(self, optimizer, log=False):
        rows=[]
        for i,g in enumerate(optimizer.param_groups):
            lr=float(g['lr']); ok=math.isfinite(lr) and abs(lr-self.lr)<=1e-9
            rows.append([self.epoch,self.step,i,self.lr,lr,ok])
        if log or not all(r[-1] for r in rows):
            with self.path.open('a',newline='') as f: csv.writer(f).writerows(rows)
        if not rows or not all(r[-1] for r in rows): raise RuntimeError('FIXED LR VIOLATION – dừng run')
    def close(self):
        if self.handle: self.handle.remove(); self.handle=None


def resource(torch):
    import psutil
    v=psutil.virtual_memory(); s=psutil.swap_memory()
    d={'rss_GiB':psutil.Process().memory_info().rss/2**30,'system_available_GiB':v.available/2**30,'swap_used_GiB':s.used/2**30}
    if torch.backends.mps.is_available():
        for key in ('current_allocated_memory','driver_allocated_memory','recommended_max_memory'):
            if hasattr(torch.mps,key): d[key+'_GiB']=getattr(torch.mps,key)()/2**30
    return d


def read_config():
    import yaml
    return yaml.safe_load((ROOT/'configs'/'train.yaml').read_text())


def validate_config(cfg):
    for key,val in {'model':'yolo11m.pt','optimizer':'AdamW','lrf':1.0,'warmup_epochs':0.0,'cos_lr':False,'amp':False,'workers':0}.items():
        if cfg.get(key)!=val: raise ValueError(f'Ràng buộc V3: {key}={val}')
    if not math.isfinite(float(cfg['lr0'])) or float(cfg['lr0'])<=0: raise ValueError('LR phải dương')
    if cfg['imgsz'] not in (640,800,960) or cfg['batch'] not in (1,2,4,8): raise ValueError('imgsz/batch ngoài phạm vi hỗ trợ')


def train(data, cfg, mode, kind, fraction, val_fraction, fingerprint, device='mps', run=None, resume=False, prepare_seconds=0):
    u=check_version(); torch=device_check(device); validate_config(cfg)
    run=Path(run) if run else newdir(kind)
    run.mkdir(exist_ok=True,parents=True)
    meta={'kind':kind,'config':cfg,'cache':mode,'fraction':fraction,'val_fraction':val_fraction,'dataset_fingerprint':fingerprint,'data':str(Path(data).resolve()),'device':device}
    if resume:
        if load(run/'run_config.json')!=meta: raise RuntimeError('Resume config/dataset mismatch')
        if not (run/'lr_steps.csv').exists(): raise RuntimeError('Không có LR log để resume')
        if load(run/'status.json')['state']=='PASS': raise RuntimeError('Run đã hoàn thành, không resume')
    else:
        dump(run/'run_config.json',meta)
        dump(run/'environment.json',{'python':sys.version,'platform':platform.platform(),'torch':torch.__version__,'ultralytics':u.__version__,'executable':sys.executable})
    monitor=LRMonitor(run/'lr_steps.csv',cfg['lr0']); starting_steps=monitor.step
    started=time.perf_counter(); epoch_start=started; setup=None; epoch_rows=[]; actual_cache=None; peak={}; handle=None
    def sample():
        r=resource(torch)
        for k,v in r.items():
            if k=='system_available_GiB': peak[k]=min(peak.get(k,v),v)
            else: peak[k]=max(peak.get(k,v),v)
        return r
    def attach(t):
        monitor.epoch=int(getattr(t,'epoch',0))+1
        monitor.attach(t.optimizer); monitor.verify(t.optimizer)
    def on_start(t):
        nonlocal setup,actual_cache
        if str(t.device).split(':')[0]!=device: raise RuntimeError('Trainer dùng sai device')
        if Path(t.save_dir).resolve()!=(run/'training').resolve(): raise RuntimeError('Trainer save_dir không đúng run')
        for k in ('optimizer','lr0','lrf','warmup_epochs','cos_lr','amp','batch','imgsz'):
            if getattr(t.args,k)!=cfg[k]: raise RuntimeError(f'Trainer args mismatch: {k}')
        attach(t)
        actual_cache=getattr(t.train_loader.dataset,'cache',None)
        if mode in ('ram','disk') and actual_cache!=mode: raise RuntimeError(f'Cache yêu cầu {mode}, thực tế {actual_cache}; không ghi nhận benchmark sai')
        if mode=='none' and actual_cache not in (None,False): raise RuntimeError(f'Baseline cache không tắt: {actual_cache}')
        if device=='mps': torch.mps.synchronize()
        setup=time.perf_counter()-started; sample()
    def on_epoch(t):
        nonlocal epoch_start
        epoch_start=time.perf_counter(); attach(t); sample()
    def on_batch(t):
        if monitor.optimizer is not t.optimizer: attach(t)
        if t.args.batch!=cfg['batch']: raise RuntimeError('Batch bị thay đổi tự động; chạy cấu hình khác')
    batch_counter=0
    def after_batch(t):
        nonlocal batch_counter
        batch_counter+=1
        if batch_counter%20==0: sample()
    def on_fit_end(t):
        if epoch_rows and epoch_rows[-1]['epoch']==int(t.epoch)+1: return
        if device=='mps': torch.mps.synchronize()
        if not torch.isfinite(t.tloss).all().item(): raise RuntimeError('Loss NaN/Inf')
        r=sample(); elapsed=time.perf_counter()-epoch_start
        row={'epoch':int(t.epoch)+1,'seconds':elapsed,'optimizer_steps':monitor.step,**r}; epoch_rows.append(row)
        p=run/'timing.csv'; new=not p.exists()
        with p.open('a',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(row));
            if new: w.writeheader()
            w.writerow(row)
        print(f'V3 epoch {row["epoch"]}: {elapsed:.1f}s, LR verified steps={monitor.step}',flush=True)
    dump(run/'status.json',{'state':'RUNNING','resume':resume})
    try:
        from ultralytics import YOLO
        checkpoint=run/'training'/'weights'/'last.pt'
        if resume:
            if not checkpoint.exists(): raise FileNotFoundError(checkpoint)
            model=YOLO(str(checkpoint));
            # Ultralytics removes optimizer from completed/stripped checkpoints.
            ckpt=model.ckpt
            if not ckpt or ckpt.get('optimizer') is None: raise RuntimeError('last.pt không có optimizer state, không thể resume chuẩn')
        else:
            # Only official pretrained YOLO11m, never a previous pig model.
            weights=ROOT/'models'/'yolo11m.pt'
            model=YOLO(str(weights))
            if not weights.exists(): raise RuntimeError('Không tìm thấy pretrained sau download')
            dump(run/'pretrained.json',{'path':str(weights),'sha256':sha(weights)})
        for event,cb in [('on_train_start',on_start),('on_train_epoch_start',on_epoch),('on_train_batch_start',on_batch),('on_train_batch_end',after_batch),('on_fit_epoch_end',on_fit_end)]: model.add_callback(event,cb)
        opts={k:v for k,v in cfg.items() if k!='model'}
        opts['close_mosaic']=min(cfg['close_mosaic'],max(0,cfg['epochs']-1))
        # Benchmarks use identical augmentation and only train/val subset on disk.
        if resume: model.train(resume=True,device=device)
        else: model.train(data=str(data),device=device,cache=False if mode=='none' else mode,project=str(run),name='training',exist_ok=False,**opts)
        if monitor.step<=starting_steps or setup is None or not epoch_rows: raise RuntimeError('Không ghi nhận đủ optimizer step / epoch')
        best=run/'training'/'weights'/'best.pt'
        if not best.is_file(): raise RuntimeError('Thiếu best.pt')
        dump(run/'status.json',{'state':'PASS','lr_verified_steps':monitor.step,'actual_cache':actual_cache,'setup_seconds':setup,'prepare_seconds':prepare_seconds,'session_seconds':time.perf_counter()-started,'epoch_rows':epoch_rows,'resource_sampled_extrema':peak,'best_sha256':sha(best),'note':'PASS = run kết thúc và LR kiểm tra đạt; không phải nghiệm thu chất lượng'})
        print('TRAIN RUN PASS:',run,flush=True)
    except BaseException as exc:
        dump(run/'status.json',{'state':'FAIL','error':repr(exc),'lr_verified_steps':monitor.step,'session_seconds':time.perf_counter()-started,'epoch_rows':epoch_rows,'resource_sampled_extrema':peak}); raise
    finally: monitor.close()
    return run
