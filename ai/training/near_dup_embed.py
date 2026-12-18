"""Tinh dac trung CNN (embedding) cho moi anh trong data_manifest.csv de bat anh "gan giong" ma dHash bo sot
(chup lai cung canh, lech khung / phong to nhe: dHash lech 10-12 bit nhung van la cung 1 canh).

    .venv/Scripts/python.exe ai/training/near_dup_embed.py      # -> .build/m1_embed.npz (file, vec chuan hoa)

Mo hinh: YOLOv8n-cls (ImageNet, chua train them), anh 224, vector dac trung lop cuoi truoc phan lop.
prepare_data.py doc file nay neu co va noi 2 anh vao cung cum khi cosine >= nguong (xem EMB_COS trong prepare_data).
"""
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "20_Step2_DuLieu" / "data"
OUT = ROOT / ".build" / "m1_embed.npz"
WEIGHTS = ROOT / ".build" / "yolov8n-cls.pt"   # khong co thi ultralytics tu tai "yolov8n-cls.pt"


def load(path):
    im = Image.open(path)
    im.draft("RGB", (448, 448))
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((256, 256))
    return np.asarray(im)[:, :, ::-1]  # BGR cho ultralytics


def main():  # chay TRUOC prepare_data.py
    from ultralytics import YOLO
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    from prepare_data import load_rows   # cung danh sach anh voi prepare_data (khong can manifest cu)
    rows = load_rows()
    old = {}
    if OUT.exists():
        z = np.load(OUT, allow_pickle=False)
        old = dict(zip(z["files"].tolist(), z["vec"]))
    todo = [r["file"] for r in rows if r["file"] not in old]
    print(f"{len(rows)} anh, can tinh {len(todo)}")
    model = YOLO(str(WEIGHTS) if WEIGHTS.exists() else "yolov8n-cls.pt")
    t0 = time.time()
    for i in range(0, len(todo), 32):
        chunk = todo[i:i + 32]
        embs = model.embed([load(DATA / f) for f in chunk], imgsz=224, verbose=False)
        for f, e in zip(chunk, embs):
            v = e.cpu().numpy().astype(np.float32).ravel()
            old[f] = v / (np.linalg.norm(v) + 1e-9)
        if (i // 32) % 25 == 0:
            print(f"  {i + len(chunk)}/{len(todo)} ({time.time() - t0:.0f} s)")
    files = [r["file"] for r in rows]
    np.savez(OUT, files=np.array(files), vec=np.stack([old[f] for f in files]))
    print(f"ghi {OUT} ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
