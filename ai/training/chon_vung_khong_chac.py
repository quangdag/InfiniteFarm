"""Chon vung "Khong chac chan" cho tang 2 (Khoe/Benh) CHI tren tap val, roi cham tren test.

    python ai/training/chon_vung_khong_chac.py        # du doan lan 2 (CPU) -> 30_Step3.../ketqua/m2_lan2_cpu_vung_khong_chac.csv
    python ai/training/chon_vung_khong_chac.py --du-doan <thu muc du_doan_*.csv> --out <file.csv>   # vd du doan Colab

Quy tac 3 muc (p = xac suat benh model tra ve):  p >= hi -> "Benh";  p < lo -> "Khoe";  con lai -> "Khong chac chan".
lo = hi = 0,5 la argmax; HANDOFF 4.1 (nguong khoi diem 0,7) tuong duong lo 0,3 / hi 0,7.
Chon (lo, hi) tren val: ti le "Khong chac" <= NGAN_SACH va recall benh (chi tinh "Benh") >= RECALL_KPI;
trong cac vung do lay vung it quyet dinh SAI nhat (ti le bao dong gia tren la khoe + ti le bo sot tren la benh),
hoa -> it "Khong chac" hon. Tap test KHONG dung de chon, chi de cham.
Cot ket qua: khoe_Benh = bao dong gia, benh_Benh = recall benh, benh_Khoe = la benh bi bo sot (khong ai xem lai).
"""
import argparse
import csv
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
KQ = ROOT / "30_Step3_MoHinh_Train" / "ketqua"
NGAN_SACH = 0.10      # toi da 10% anh val roi vao "Khong chac chan" (nguoi dung phai chup lai)
RECALL_KPI = 0.90     # KPI recall benh
LO = np.round(np.arange(0.05, 0.5001, 0.01), 2)
HI = np.round(np.arange(0.50, 0.9901, 0.01), 2)
CACH_CO_DINH = (("argmax", 0.5, 0.5), ("hien_tai_0.7", 0.3, 0.7))


def doc(f):
    """du_doan_*.csv (split, file, nguon, nhan, p_benh) -> {split: (p numpy, nhan numpy)}"""
    out = {}
    with open(f, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            p, y = out.setdefault(r["split"], ([], []))
            p.append(float(r["p_benh"]))
            y.append(r["nhan"])
    return {s: (np.array(p), np.array(y)) for s, (p, y) in out.items()}


def ba_muc(p, y, lo, hi):
    """Ti le Benh / Khong chac / Khoe theo tung nhan that + ti le Khong chac chung."""
    quyet = np.where(p >= hi, "Benh", np.where(p < lo, "Khoe", "KhongChac"))
    d = {}
    for nhan in ("khoe", "benh"):
        m = y == nhan
        d[f"n_{nhan}"] = int(m.sum())
        for q in ("Benh", "KhongChac", "Khoe"):
            d[f"{nhan}_{q}"] = round(float((quyet[m] == q).mean()), 4) if m.any() else ""
    d["ti_le_khong_chac"] = round(float((quyet == "KhongChac").mean()), 4)
    return d


def chon(p, y):
    """Vung (lo, hi) chon tren val theo quy tac o dau file. Val thieu 1 lop -> giu nguong khoi diem 0,7."""
    if not ((y == "khoe").any() and (y == "benh").any()):
        return 0.3, 0.7
    best = None
    for lo in LO:
        for hi in HI:
            d = ba_muc(p, y, lo, hi)
            if d["ti_le_khong_chac"] > NGAN_SACH or d["benh_Benh"] < RECALL_KPI:
                continue
            key = (round(d["khoe_Benh"] + d["benh_Khoe"], 6), d["ti_le_khong_chac"], round(hi - lo, 2))
            if best is None or key < best[0]:
                best = (key, float(lo), float(hi))
    return (best[1], best[2]) if best else (0.5, 0.5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--du-doan", default=str(KQ / "m2_lan2_du_doan"))
    ap.add_argument("--out", default=str(KQ / "m2_lan2_cpu_vung_khong_chac.csv"))
    a = ap.parse_args()
    rows = []
    for f in sorted(Path(a.du_doan).glob("du_doan_*.csv")):
        model = f.stem[len("du_doan_"):]
        d = doc(f)
        lo, hi = chon(*d["val"])
        print(f"{model}: vung chon tren val = [{lo:.2f}, {hi:.2f})")
        for cach, l, h in CACH_CO_DINH + (("vung_val", lo, hi),):
            for split in ("val", "test_field", "test_lab"):
                if split in d:
                    r = dict(model=model, cach=cach, lo=l, hi=h, split=split, **ba_muc(*d[split], l, h))
                    rows.append(r)
                    if split != "val":
                        s = {k: (f"{v:.3f}" if v != "" else "-") for k, v in r.items() if "_" in k}
                        print(f"  {cach:13s} {split:10s} la khoe: Benh {s['khoe_Benh']} KhongChac {s['khoe_KhongChac']}"
                              f" | la benh: Benh {s['benh_Benh']} KhongChac {s['benh_KhongChac']} Khoe {s['benh_Khoe']}"
                              f" | KhongChac chung {s['ti_le_khong_chac']}")
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("ghi", a.out)


if __name__ == "__main__":
    main()
