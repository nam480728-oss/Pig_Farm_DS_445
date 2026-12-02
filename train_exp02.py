#!/usr/bin/env python3
"""EXP-02: train YOLO11m from official pretrained, without editing V3.
Place this file beside pig.py in Pig_Det_V3. Existing resume/calibrate/test CLI
remains compatible because a standard full-data main run is created.
"""
import argparse
import time
from pathlib import Path
from src.common import DATA, ROOT
from src.data import require_audit, working_copy
from src.training import read_config, validate_config, train


def main(argv=None):
    p = argparse.ArgumentParser(description='EXP-02: full-data YOLO11m, fixed LR, up to 100 epochs')
    p.add_argument('--dataset', type=Path, default=DATA)
    p.add_argument('--device', choices=('mps', 'cpu'), default='mps')
    p.add_argument('--epochs', type=int, default=100, choices=range(20, 101), metavar='20..100')
    p.add_argument('--lr0', type=float, choices=(0.0002, 0.0003), required=True)
    p.add_argument('--patience', type=int, default=0, help='0: disable early stopping; complete requested epochs')
    a = p.parse_args(argv)
    if a.patience < 0:
        p.error('--patience must be >= 0')
    # Keep the original baseline training settings except for explicitly selected LR/epochs/patience.
    cfg = read_config()
    cfg.update(model='yolo11m.pt', imgsz=640, batch=4, lr0=a.lr0,
               epochs=a.epochs, patience=a.patience, seed=42, close_mosaic=5)
    validate_config(cfg)
    if not (ROOT / 'models' / 'yolo11m.pt').is_file():
        raise FileNotFoundError('Missing models/yolo11m.pt (official pretrained weights)')
    report = require_audit(a.dataset)
    start = time.perf_counter()
    data = working_copy(report, 'disk', 1.0, 1.0, cfg['seed'])
    elapsed = time.perf_counter() - start
    print(f'EXP-02: imgsz=640, batch=4, lr0={a.lr0}, epochs={a.epochs}, patience={a.patience}, close_mosaic=5', flush=True)
    print('Full Train/Validation; no test-based tuning; new main run.', flush=True)
    run = train(data, cfg, 'disk', 'main', 1.0, 1.0, report['fingerprint'], a.device, prepare_seconds=elapsed)
    print('EXP-02 RUN:', run, flush=True)
    return run


if __name__ == '__main__':
    main()
