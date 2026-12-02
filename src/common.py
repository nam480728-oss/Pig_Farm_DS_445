from pathlib import Path
import hashlib, json, datetime, uuid, os

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / 'data_pig_det_final'
EXPECTED = {'train': (2431, 33197), 'val': (250, 3544), 'test': (250, 5436)}
EXT = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def dump(path, obj):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False, default=str), encoding='utf-8')
    os.replace(tmp, path)

def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def newdir(kind):
    p = ROOT / 'runs' / (kind + '_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:6])
    p.mkdir(parents=True, exist_ok=False)
    return p

def images(root, split):
    return sorted(p for p in (Path(root)/'images'/split).iterdir() if p.is_file() and p.suffix.lower() in EXT)

def check_version():
    import ultralytics
    if ultralytics.__version__ != '8.4.48':
        raise RuntimeError(f'Cần Ultralytics 8.4.48, đang dùng {ultralytics.__version__}')
    return ultralytics

def device_check(device):
    import torch
    if device == 'mps' and not torch.backends.mps.is_available():
        raise RuntimeError('MPS không khả dụng. Không tự chuyển CPU.')
    if device not in ('mps', 'cpu'):
        raise ValueError('Bản này hỗ trợ mps hoặc cpu (debug).')
    return torch
