"""Lan 3 (24/11, nguoi dung duyet): la ca chua Mendeley nhan "khoe" nhung co dom trang/vang li ti day dac
(giong vet chich hut cua nhen do / bo tri) -> doi nhan thanh "benh" (= lop "Co van de" cua tang 2).

    python ai/training/sua_nhan_cachua.py --danh-dau "2,6,7,13"     # ghi 20_Step2_DuLieu/nhan_sua_tay_cachua.csv
    python ai/training/sua_nhan_cachua.py --so-sanh <thu muc du_doan_*.csv> --out <file.csv>   # so nhan cu / nhan moi

Quy trinh:
  1. Nguoi xem MU (anh xao tron, khong co diem model, khong biet tap) danh dau la co dom day trong 140 la "khoe"
     cua val + test. Bang so # -> anh: 20_Step2_DuLieu/ketqua/m1_v3_xem_mu_bang_so.csv (+ 4 trang anh m1_v3_xem_mu_*.jpg).
  2. Train (342 la "khoe") GIU NHAN GOC (chot 24/11). Da thu (--sua-train, thu_cach_sua_nhan.py): doi train theo
     diem_dom() (dem cham sang nho, KHONG dung model) voi nguong hieu chinh tren val -> val tot hon nhung anh vuon test
     bao nham tang 7% -> 20% (la khoe dot chup test nhieu cham sang hon val) -> bo.
  3. prepare_data.py doc file sua nhan va doi nhan SAU khi chia tap (tap / cum giu nguyen).
"""
import argparse
import csv
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from make_colab_zip import DATA, MAX2, crop_box, mendeley_boxes, shrink  # noqa: E402  cung cach cat la nhu zip tang 2

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "90_Code" / "ml" / "data_manifest.csv"
BANG_SO = ROOT / "20_Step2_DuLieu" / "ketqua" / "m1_v3_xem_mu_bang_so.csv"
OUT = ROOT / "20_Step2_DuLieu" / "nhan_sua_tay_cachua.csv"
CACHE = ROOT / ".build" / "m1_diem_dom.csv"
NGUON = "cachua_mendeley_thucte"


def diem_dom(bgr):
    """So cham sang nho (1-25 px sau khi dua anh ve 384 px) tren vung la xanh, tinh tren 10.000 px la."""
    h, w = bgr.shape[:2]
    s = 384 / max(h, w)
    a = cv2.resize(bgr, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    la = cv2.inRange(cv2.cvtColor(a, cv2.COLOR_BGR2HSV), (25, 40, 30), (95, 255, 255))   # mau xanh la
    la = cv2.erode(la, np.ones((7, 7), np.uint8))                                       # bo mep la
    th = cv2.morphologyEx(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.MORPH_TOPHAT,
                          cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    m = ((th > 22) & (la > 0)).astype(np.uint8)
    _, _, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    nho = int(((st[1:, cv2.CC_STAT_AREA] >= 1) & (st[1:, cv2.CC_STAT_AREA] <= 25)).sum())
    return nho / max(int((la > 0).sum()), 1) * 1e4


def anh_la(r):
    """Anh la tang 2 giong zip: xoay EXIF, cat la lon nhat theo khung + le 10%, thu ve <= 512 px -> BGR."""
    im = ImageOps.exif_transpose(Image.open(DATA / r["file"]))
    if r["khung"]:
        im = crop_box(im, mendeley_boxes(r["khung"]))
    return cv2.cvtColor(np.asarray(shrink(im, MAX2).convert("RGB")), cv2.COLOR_RGB2BGR)


def ten_zip(r):
    return f"{r['nguon']}_{int(r['id']):05d}.jpg"


def doc_manifest():
    with open(MANIFEST, encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if r["nguon"] == NGUON and r["tang2"] == "1"]


def tinh_diem(rows):
    old = {}
    if CACHE.exists():
        with open(CACHE, encoding="utf-8") as fh:
            old = {r["file"]: float(r["diem"]) for r in csv.DictReader(fh)}
    t0 = time.time()
    for r in rows:
        if r["file"] not in old:
            old[r["file"]] = round(diem_dom(anh_la(r)), 2)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "diem"])
        w.writerows(sorted(old.items()))
    print(f"diem dom: {len(rows)} anh ({time.time() - t0:.0f} s)")
    return old


def nguong_tu_val(diem, co, khong):
    """Nguong t (diem >= t -> co dom) lam can bang dung nhat tren VAL: max (TPR + TNR) / 2, hoa -> t cao hon."""
    best = None
    for t in sorted(set(diem[f] for f in co | khong)):
        tpr = sum(diem[f] >= t for f in co) / len(co)
        tnr = sum(diem[f] < t for f in khong) / len(khong)
        key = ((tpr + tnr) / 2, t)
        if best is None or key > best[0]:
            best = (key, t, tpr, tnr)
    return best[1], best[2], best[3]


def sua_nhan(danh_dau, sua_train=False):
    """Mac dinh (chot 24/11): CHI doi nhan cac la nguoi xem danh dau (val/test), train giu nhan goc.
    sua_train=True: doi them la train theo diem dom (cach A lan 3) - da thu, bao nham anh vuon tang 7% -> 20%, bo."""
    rows = doc_manifest()
    by_zip = {ten_zip(r): r for r in rows}
    with open(BANG_SO, encoding="utf-8") as fh:
        bang = {int(r["so"]): r["file"] for r in csv.DictReader(fh)}
    so = sorted({int(x) for x in danh_dau.replace(";", ",").split(",") if x.strip()})
    sai = [x for x in so if x not in bang]
    assert not sai, f"so khong co trong bang: {sai}"
    da_xem = {by_zip[f]["file"] for f in bang.values()}
    co = {by_zip[bang[x]]["file"] for x in so}
    split = {r["file"]: r["split2"] for r in rows}
    co_val = {f for f in co if split[f] == "val"}
    khong_val = {f for f in da_xem - co if split[f] == "val"}
    co_te = {f for f in co if split[f] == "test_field"}
    khong_te = {f for f in da_xem - co if split[f] == "test_field"}
    print(f"nguoi xem danh dau {len(co)}/{len(da_xem)} la (val {len(co_val)}/{len(co_val) + len(khong_val)},"
          f" test {len(co_te)}/{len(co_te) + len(khong_te)})")
    diem, t = tinh_diem(rows), None   # diem chi ghi kem de doi chieu (co cache .build/m1_diem_dom.csv thi khong doc anh)
    if sua_train:
        assert co_val and khong_val, "can it nhat 1 la danh dau va 1 la khong danh dau o tap val de hieu chinh nguong"
        t, tpr, tnr = nguong_tu_val(diem, co_val, khong_val)
        print(f"nguong diem dom hieu chinh tren val: {t} (val: bat {tpr:.2f} la co dom, giu dung {tnr:.2f} la khong dom)")
        if co_te and khong_te:   # chi de doi chieu, KHONG dung de chon
            print(f"  doi chieu tren test: bat {np.mean([diem[f] >= t for f in co_te]):.2f},"
                  f" giu dung {np.mean([diem[f] < t for f in khong_te]):.2f}")
    ngay = time.strftime("%Y-%m-%d")
    out = []
    for r in rows:
        f = r["file"]
        if (r.get("nhan_goc") or r["nhan"]) != "khoe":   # nhan GOC cua bo du lieu (chay lai sau lan 3 van dung)
            continue
        if f in da_xem:
            if f in co:
                out.append((f, ten_zip(r), r["split2"], "khoe", "benh", "nguoi_xem_mu", diem.get(f, ""), ngay))
        elif sua_train and r["split2"] == "train" and diem[f] >= t:
            out.append((f, ten_zip(r), r["split2"], "khoe", "benh", f"diem_dom>={t}(hieu_chinh_val)", diem[f], ngay))
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "ten_zip", "split2", "nhan_cu", "nhan_moi", "cach", "diem_dom", "ngay"])
        w.writerows(out)
    n_tr = sum(o[2] == "train" for o in out)
    print(f"ghi {OUT}: {len(out)} anh doi nhan (train {n_tr} theo diem dom, val/test {len(out) - n_tr} theo nguoi xem)")


def chi_so(y, p):
    y, b = np.array(y), np.array(p) >= 0.5
    nk, nb = int((y == "khoe").sum()), int((y == "benh").sum())
    fa = float((b & (y == "khoe")).sum() / nk) if nk else float("nan")
    rc = float((b & (y == "benh")).sum() / nb) if nb else float("nan")

    def f1(c, pred):
        tp = (pred & (y == c)).sum()
        pr, re_ = tp / max(pred.sum(), 1), tp / max((y == c).sum(), 1)
        return 0.0 if pr + re_ == 0 else 2 * pr * re_ / (pr + re_)
    return dict(n_khoe=nk, n_benh=nb, bao_dong_gia_khoe=round(fa, 4), recall_benh=round(rc, 4),
                macro_f1=round(float((f1("benh", b) + f1("khoe", ~b)) / 2), 4))


def so_sanh(thu_muc, out):
    with open(OUT, encoding="utf-8") as fh:
        sua = {r["ten_zip"]: r for r in csv.DictReader(fh)}
    rows = []
    for f in sorted(Path(thu_muc).glob("du_doan_tang2_ca_chua_la_*.csv")):
        with open(f, encoding="utf-8") as fh:
            d = list(csv.DictReader(fh))
        for split in ("val", "test_field", "test_lab"):
            r = [x for x in d if x["split"] == split]
            if not r:
                continue
            p = [float(x["p_benh"]) for x in r]
            for nhan, cot in (("cu", "nhan_cu"), ("moi", "nhan_moi")):
                y = [sua[x["file"]][cot] if x["file"] in sua else x["nhan"] for x in r]
                rows.append(dict(model=f.stem[len("du_doan_"):], split=split, nhan=nhan, nguong=0.5, **chi_so(y, p)))
                print(f"{rows[-1]['model']:40s} {split:10s} nhan {nhan:3s} {rows[-1]}")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("ghi", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--danh-dau", help='so # cac la co dom day, vd "2,6,7"')
    ap.add_argument("--sua-train", action="store_true", help="doi them nhan train theo diem dom (cach A, da bo)")
    ap.add_argument("--so-sanh", help="thu muc chua du_doan_tang2_ca_chua_la_*.csv")
    ap.add_argument("--out", default=str(ROOT / "30_Step3_MoHinh_Train" / "ketqua" / "m2_v3_so_sanh_nhan_cu_moi.csv"))
    a = ap.parse_args()
    if a.danh_dau:
        sua_nhan(a.danh_dau, a.sua_train)
    if a.so_sanh:
        so_sanh(a.so_sanh, a.out)
    if not (a.danh_dau or a.so_sanh):
        ap.print_help()
