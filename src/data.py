"""Read-only audit, content-addressed independent working copies."""
from collections import Counter, defaultdict
from pathlib import Path
import csv, hashlib, math, random, shutil, tempfile
from .common import ROOT, DATA, EXPECTED, images, sha, dump, load


def parse_label(path):
    boxes=[]; seen=set()
    for n,line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(),1):
        if not line.strip(): continue
        try:
            cls,x,y,w,h=map(float,line.split())
            if not all(math.isfinite(v) for v in (cls,x,y,w,h)) or cls!=0 or not(0<=x<=1 and 0<=y<=1 and 0<w<=1 and 0<h<=1):
                raise ValueError('class/toạ độ không hợp lệ')
            if min(x-w/2,y-h/2)<-1e-6 or max(x+w/2,y+h/2)>1+1e-6: raise ValueError('box vượt biên')
            if (x,y,w,h) in seen: raise ValueError('box trùng')
            seen.add((x,y,w,h)); boxes.append((x,y,w,h))
        except ValueError as exc: raise ValueError(f'{path}:{n}: {exc}') from exc
    return boxes


def audit(root=DATA, out=None, official=True, near=True):
    import cv2, numpy as np
    root=Path(root).resolve(); errors=[]; rows=[]; stats={}; hashes=defaultdict(list); names=defaultdict(set); dh=defaultdict(list)
    for split in EXPECTED:
        imgs=images(root,split); labels=root/'labels'/split
        stems=Counter(p.stem for p in imgs); labelnames={p.stem for p in labels.glob('*.txt')}
        if any(n>1 for n in stems.values()): errors.append(f'{split}: duplicate stem')
        if set(stems)!=labelnames: errors.append(f'{split}: missing/orphan labels: {sorted(set(stems)^labelnames)[:20]}')
        boxes=0; pix=0; resized=0; sources=Counter(); areas=[]
        for p in imgs:
            try:
                lp=labels/(p.stem+'.txt'); b=parse_label(lp)
                if official and not b: raise ValueError('nhãn rỗng trong official split')
                raw=p.read_bytes(); hsh=hashlib.sha256(raw).hexdigest(); im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
                if im is None: raise ValueError('ảnh không đọc được')
                h,w=im.shape[:2]; boxes+=len(b); pix+=h*w*3; s=960/max(h,w); resized+=round(h*s)*round(w*s)*3
                areas.extend(v[2]*v[3]*100 for v in b); sources[p.name.split('_')[0]]+=1
                rows.append({'split':split,'image':p.name,'label':lp.name,'image_sha':hsh,'label_sha':sha(lp),'width':w,'height':h,'boxes':len(b)})
                hashes[hsh].append((split,p.name)); names[p.name].add(split)
                if near:
                    g=cv2.cvtColor(cv2.resize(im,(9,8)),cv2.COLOR_BGR2GRAY); bits=g[:,1:]>g[:,:-1]
                    dh[split].append((int.from_bytes(np.packbits(bits.ravel()).tobytes(),'big'),p.name))
            except Exception as exc: errors.append(f'{split}/{p.name}: {exc}')
        if official and (len(imgs),boxes)!=EXPECTED[split]: errors.append(f'{split}: count mismatch {(len(imgs),boxes)} != {EXPECTED[split]}')
        stats[split]={'images':len(imgs),'boxes':boxes,'original_GiB':pix/2**30,'resized960_GiB':resized/2**30,'median_area_pct':float(np.median(areas)) if areas else None,'sources':dict(sources)}
    for h,loc in hashes.items():
        if len({s for s,_ in loc})>1: errors.append(f'cross-split exact duplicate {loc}')
    for name,sp in names.items():
        if len(sp)>1: errors.append(f'cross-split filename {name}')
    pairs=[]
    if near:
        for a,b in [('train','val'),('train','test'),('val','test')]:
            for x,n in dh[a]:
                for y,m in dh[b]:
                    d=(x^y).bit_count()
                    if d<=4: pairs.append({'split_a':a,'image_a':n,'split_b':b,'image_b':m,'distance':d})
    fingerprint=hashlib.sha256(str([(r['split'],r['image'],r['image_sha'],r['label_sha']) for r in rows]).encode()).hexdigest()
    result={'root':str(root),'fingerprint':fingerprint,'stats':stats,'errors':errors,'near_pairs':pairs,'rows':rows,'official':official}
    if out:
        out=Path(out); out.mkdir(parents=True,exist_ok=True); dump(out/'audit.json',result)
        for filename,records,fields in [('manifest.csv',rows,['split','image','label','image_sha','label_sha','width','height','boxes']),('near_pairs.csv',pairs,['split_a','image_a','split_b','image_b','distance'])]:
            with (out/filename).open('w',newline='',encoding='utf-8') as f:
                writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(records)
    return result


def require_audit(root=DATA):
    report=audit(root,ROOT/'reports'/'data_audit',near=True)
    if report['errors']: raise RuntimeError('Dataset audit FAIL. Xem reports/data_audit/audit.json')
    print('Dataset audit PASS:',report['fingerprint'][:16], 'near candidates:',len(report['near_pairs']),flush=True)
    return report


def subset(rows, fraction, seed=42, val_fraction=1):
    if not 0<fraction<=1 or not 0<val_fraction<=1: raise ValueError('fraction phải trong (0,1]')
    selected=[]
    for split,f in [('train',fraction),('val',val_fraction)]:
        group=[r for r in rows if r['split']==split]
        if f<1:
            group=random.Random(seed).sample(group,max(1,round(len(group)*f)))
        selected+=sorted(group,key=lambda r:r['image'])
    return selected


def working_copy(report, mode, fraction=1, val_fraction=1, seed=42, test=False, fresh=False):
    import yaml
    if mode not in ('none','disk','ram'): raise ValueError(mode)
    selected=subset(report['rows'],fraction,seed,val_fraction)
    if test: selected += [r for r in report['rows'] if r['split']=='test']
    key=hashlib.sha256(str([(r['split'],r['image'],r['image_sha'],r['label_sha']) for r in selected]).encode()).hexdigest()[:24]
    dest=ROOT/'cache'/f'{key}_{mode}'
    dest.parent.mkdir(parents=True,exist_ok=True)
    if fresh: dest=Path(tempfile.mkdtemp(prefix=f'{key}_{mode}_',dir=ROOT/'cache')); dest.rmdir()
    source=Path(report['root']); dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():
        temp=Path(tempfile.mkdtemp(prefix='staging_',dir=dest.parent))
        try:
            for r in selected:
                for folder,field,hfield in [('images','image','image_sha'),('labels','label','label_sha')]:
                    p=source/folder/r['split']/r[field]; target=temp/folder/r['split']/r[field]; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,target)
                    if sha(target)!=r[hfield]: raise RuntimeError(f'Copy checksum mismatch: {p}')
            dump(temp/'manifest.json',{'fingerprint':report['fingerprint'],'rows':selected,'mode':mode})
            temp.rename(dest)
        finally:
            if temp.exists(): shutil.rmtree(temp)
    else:
        m=load(dest/'manifest.json')
        if m['rows']!=selected or m['mode']!=mode: raise RuntimeError('Cache manifest mismatch; dùng --fresh')
        for r in selected:
            for folder,field,hfield in [('images','image','image_sha'),('labels','label','label_sha')]:
                if sha(dest/folder/r['split']/r[field])!=r[hfield]: raise RuntimeError('Bản sao đã thay đổi; dùng --fresh')
        for split in {r['split'] for r in selected}:
            expected={r['image'] for r in selected if r['split']==split}
            if {p.name for p in images(dest,split)}!=expected: raise RuntimeError('Bản sao có ảnh thừa; dùng --fresh')
    if mode!='disk' and any((dest/'images').rglob('*.npy')): raise RuntimeError('Cache .npy không được dùng trong baseline/RAM; dùng --fresh')
    data={'path':str(dest.resolve()),'train':'images/train','val':'images/val','names':{0:'pig'}}
    if test: data['test']='images/test'
    p=dest/'data.yaml'; p.write_text(yaml.safe_dump(data,allow_unicode=True),encoding='utf-8')
    return p
