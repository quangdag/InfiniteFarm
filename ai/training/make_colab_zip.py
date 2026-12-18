"""M1 -> M2: dong goi du lieu da chia (data_manifest.csv) thanh 1 zip de tai len Google Drive.

    python ai/training/make_colab_zip.py            # -> .build/colab/EdgeAI_M2_data.zip
    python ai/training/make_colab_zip.py --verify   # chi giai nen-dem lai zip da co

Trong zip:
  tang1_la/images/{train,val,test}/*.jpg + labels/.../*.txt (YOLO, 1 lop 'la'), anh <= 1024 px
  tang2/<cay>_<bo_phan>/{train,val,test_field,test_lab}/{khoe,benh}/*.jpg, anh <= 512 px
  data_manifest.csv
Anh ot nen giay (ot_cay_bangladesh_la) duoc cat sat la bang nguong nen trang truoc khi thu nho.
Tang 1: PlantDoc giu huong pixel goc (khop kich thuoc trong CSV khung; neu bi dao thi xoay theo EXIF);
ca chua Mendeley xoay theo EXIF (khung ve tren anh da xoay). Tang 2 xoay theo EXIF; ca chua Mendeley
cat la theo khung (giong anh tang 1 cat ra tren Pi).
"""
import argparse
import csv
import io
import time
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "20_Step2_DuLieu" / "data"
MANIFEST = ROOT / "90_Code" / "ml" / "data_manifest.csv"
OUT = ROOT / ".build" / "colab" / "EdgeAI_M2_data.zip"
MAX1, MAX2, Q = 1024, 512, 90


def shrink(im, m):
    if max(im.size) > m:
        im = im.copy()
        im.thumbnail((m, m), Image.LANCZOS)
    return im


def jpg_bytes(im):
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=Q)
    return b.getvalue()


def crop_paper(im):
    """Cat sat vat the tren nen giay trang: pixel 'khong phai nen' = do bao hoa cao hoac toi."""
    small = im.convert("RGB")
    small.thumbnail((256, 256))
    a = np.asarray(small.convert("HSV"), dtype=np.int16)
    mask = (a[..., 1] > 50) | (a[..., 2] < 110)
    if mask.mean() < 0.02:          # khong thay la ro -> giu nguyen
        return im, False
    ys, xs = np.nonzero(mask)
    # bo 1% diem ngoai le moi phia de bong/ban nho khong keo khung ra
    x0, x1 = np.percentile(xs, [1, 99])
    y0, y1 = np.percentile(ys, [1, 99])
    sx, sy = im.width / small.width, im.height / small.height
    pad = 0.06 * max(x1 - x0, y1 - y0)
    box = (max(0, (x0 - pad) * sx), max(0, (y0 - pad) * sy),
           min(im.width, (x1 + pad) * sx), min(im.height, (y1 + pad) * sy))
    if (box[2] - box[0]) * (box[3] - box[1]) > 0.92 * im.width * im.height:
        return im, False
    return im.crop(tuple(int(v) for v in box)), True


def mendeley_boxes(rel):
    """File YOLO cua ca chua Mendeley -> [(cx, cy, w, h) dang chuoi], toa do tren anh da xoay EXIF."""
    out = []
    for ln in (DATA / rel).read_text().split("\n"):
        p = ln.split()
        if len(p) == 5:
            out.append(tuple(p[1:]))
    return out


def crop_box(im, boxes, pad=0.10):
    """Cat khung lon nhat (YOLO chuan hoa) + le pad moi phia."""
    if not boxes:
        return im
    cx, cy, w, h = max((tuple(map(float, b)) for b in boxes), key=lambda b: b[2] * b[3])
    W, H = im.size
    x0, x1 = (cx - w / 2 - pad * w) * W, (cx + w / 2 + pad * w) * W
    y0, y1 = (cy - h / 2 - pad * h) * H, (cy + h / 2 + pad * h) * H
    return im.crop((int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))))


_DET = {}


def det_boxes(ref):
    """ref = '<duong dan labels.csv>#<filename>' -> ((w, h) ghi trong csv, [(x0, y0, x1, y1), ...])"""
    lab, fn = ref.split("#", 1)
    if lab not in _DET:
        d = {}
        with open(DATA / lab, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                e = d.setdefault(r["filename"], [(int(r["width"]), int(r["height"])), []])
                e[1].append(tuple(float(r[k]) for k in ("xmin", "ymin", "xmax", "ymax")))
        _DET[lab] = d
    size, boxes = _DET[lab][fn]
    return size, boxes


def to_yolo(boxes, w, h):
    out = []
    for x0, y0, x1, y1 in boxes:
        x0, x1 = max(0, min(x0, w)), max(0, min(x1, w))
        y0, y1 = max(0, min(y0, h)), max(0, min(y1, h))
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        out.append(f"0 {(x0 + x1) / 2 / w:.6f} {(y0 + y1) / 2 / h:.6f} {(x1 - x0) / w:.6f} {(y1 - y0) / h:.6f}")
    return out


def build():
    t0 = time.time()
    rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8")))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    st = Counter()
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        z.write(MANIFEST, "data_manifest.csv")
        z.writestr("tang1_la/data.yaml", "path: .\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n  0: la\n")
        for k, r in enumerate(rows):
            src = DATA / r["file"]
            name = f"{r['nguon']}_{int(r['id']):05d}.jpg"
            raw = Image.open(src)
            raw.load()
            if r["tang1"] == "1":
                im, lines = raw, []
                if r["nguon"] == "plantdoc_det":
                    (aw, ah), boxes = det_boxes(r["khung"])
                    if (aw, ah) != raw.size and (ah, aw) == raw.size:
                        im = ImageOps.exif_transpose(raw)
                        st["t1_xoay_exif"] += 1
                    w, h = (aw, ah) if aw and ah else im.size
                    lines = to_yolo(boxes, w, h)
                else:  # ca chua Mendeley: file YOLO san, gop lop 0/1 -> 0
                    # Khung Mendeley ve tren anh DA xoay theo EXIF (866/1028 anh co co xoay 90 do).
                    # Lan 1 (23/11) quen xoay -> khung lech; da sua 23/11 toi.
                    im = ImageOps.exif_transpose(raw)
                    st["t1_mendeley_xoay_exif"] += im.size != raw.size
                    lines = ["0 " + " ".join(b) for b in mendeley_boxes(r["khung"])]
                if not lines:
                    st["t1_bo_khong_khung"] += 1
                else:
                    z.writestr(f"tang1_la/images/{r['split']}/{name}", jpg_bytes(shrink(im, MAX1)))
                    z.writestr(f"tang1_la/labels/{r['split']}/{name[:-4]}.txt", "\n".join(lines) + "\n")
                    st[f"t1_{r['split']}"] += 1
                    st["t1_khung"] += len(lines)
            if r["tang2"] == "1":
                im = ImageOps.exif_transpose(raw)
                if r["nguon"] == "ot_cay_bangladesh_la":
                    im, done = crop_paper(im)
                    st["t2_ot_cat_sat"] += done
                elif r["nguon"] == "cachua_mendeley_thucte" and r["khung"]:
                    # Tang 2 tren Pi nhan anh 1 la do tang 1 cat ra -> cat la theo khung co san (khung lon nhat + le 10%)
                    im = crop_box(im, mendeley_boxes(r["khung"]))
                    st["t2_cachua_cat_theo_khung"] += 1
                z.writestr(f"tang2/{r['cay']}_{r['bo_phan']}/{r['split2']}/{r['nhan']}/{name}", jpg_bytes(shrink(im, MAX2)))
                st[f"t2_{r['cay']}_{r['bo_phan']}_{r['split2']}"] += 1
            if (k + 1) % 1000 == 0:
                print(f"  {k + 1}/{len(rows)} anh ({time.time() - t0:.0f} s)")
    tmp.replace(OUT)
    print(f"xong {OUT} ({OUT.stat().st_size / 1e6:.0f} MB, {time.time() - t0:.0f} s)")
    for k in sorted(st):
        print(f"  {k}: {st[k]}")
    return st


def verify():
    rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8")))
    with zipfile.ZipFile(OUT) as z:
        bad = z.testzip()
        names = z.namelist()
    t1 = Counter(n.split("/")[2] for n in names if n.startswith("tang1_la/images/"))
    l1 = Counter(n.split("/")[2] for n in names if n.startswith("tang1_la/labels/"))
    t2 = Counter("/".join(n.split("/")[1:4]) for n in names if n.startswith("tang2/"))
    exp2 = Counter(f"{r['cay']}_{r['bo_phan']}/{r['split2']}/{r['nhan']}" for r in rows if r["tang2"] == "1")
    print("zip loi CRC:", bad)
    print("tang1 anh:", dict(t1), "nhan:", dict(l1))
    ok = bad is None and t1 == l1 and t2 == exp2
    for k in sorted(exp2):
        print(f"  tang2 {k}: zip {t2[k]} / manifest {exp2[k]}")
    print("KIEM TRA ZIP:", "DAT" if ok else "KHONG DAT")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    if not a.verify:
        build()
    verify()
