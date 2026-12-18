"""Doi best.pt (YOLOv8n tim la, tuan 11) sang NCNN FP32 cho tung imgsz -> .build/models/best_ncnn_<imgsz>/

    python ai/training/export_ncnn.py --imgsz 640 512
Ghi them .build/models/export_log.csv (imgsz, so lop, ten lop, dung luong .pt va .bin).
"""
import argparse
import csv
import shutil
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "30_Step3_MoHinh_Train/tuan11_yolov8n_tim_la_cachua/best.pt"
OUT = ROOT / ".build/models"

ap = argparse.ArgumentParser()
ap.add_argument("--imgsz", type=int, nargs="+", default=[640, 512])
args = ap.parse_args()

OUT.mkdir(parents=True, exist_ok=True)
rows = []
for sz in args.imgsz:
    work = OUT / f"_tmp_{sz}"
    work.mkdir(exist_ok=True)
    pt = work / "best.pt"
    shutil.copy2(SRC, pt)  # export ghi canh file .pt -> lam tren ban sao, khong dong vao thu muc goc
    model = YOLO(str(pt))
    names = model.names
    exported = Path(model.export(format="ncnn", imgsz=sz, half=False))
    dst = OUT / f"best_ncnn_{sz}"
    shutil.rmtree(dst, ignore_errors=True)
    shutil.move(str(exported), dst)
    shutil.rmtree(work, ignore_errors=True)
    rows.append({"imgsz": sz, "so_lop": len(names), "ten_lop": "|".join(names.values()),
                 "pt_mb": round(SRC.stat().st_size / 2**20, 2),
                 "ncnn_bin_mb": round((dst / "model.ncnn.bin").stat().st_size / 2**20, 2)})
    print(rows[-1])

with open(OUT / "export_log.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
