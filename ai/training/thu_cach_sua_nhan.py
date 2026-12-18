"""Lan 3 (24/11): chon cach sua nhan TRAIN ca chua bang tap VAL (val/test da duoc nguoi xem mu cham, sua_nhan_cachua.py).

    python ai/training/thu_cach_sua_nhan.py tao                     # 3 bien the du lieu -> .build/m3_<D|A|C>/data
    python ai/training/thu_cach_sua_nhan.py train --seeds 0 1 2     # train YOLOv8n-cls 224 ca chua (notebook dang script)
    python ai/training/thu_cach_sua_nhan.py so-sanh                 # -> 30_Step3.../ketqua/m2_v3_so_sanh_cach_sua_nhan.csv

Nhan val/test giong nhau o ca 3 bien the (theo nguoi xem). La "khoe" Mendeley cua TRAIN (342 la):
  D  giu nguyen
  A  diem_dom >= nguong can bang tren val (max (TPR+TNR)/2)             -> benh   (= cach dung cho v3)
  C  diem_dom >= t_hi (ti le bat nham tren val <= 10%) -> benh; t_lo <= diem < t_hi -> bo khoi train (mo ho);
     t_lo = diem thap nhat cua la co dom o val (bat 100%)
Du lieu goc: tang2/ca_chua_la giai nen tu zip v2 (CHUA sua nhan) o .build/m2_local/data - tu 24/11 02:00 thu muc do da
la v3, muon chay lai "tao" thi giai nen zip v2 vao do truoc. Moi bien the x seed train 1 lan (card may:
make venv-gpu), chon cach theo F1 TRUNG BINH tren val voi nhan moi; test chi de cham. Seed 0 o .build/m3_<v>, seed s>0 o
.build/m3_<v>_s<s>.
"""
import argparse
import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from chon_vung_khong_chac import ba_muc, chon  # noqa: E402
from sua_nhan_cachua import CACHE, OUT as SUA, chi_so, doc_manifest, nguong_tu_val, ten_zip  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / ".build"
GOC = BUILD / "m2_local"
BIEN_THE = ("D", "A", "C")
TEN_RUN = "tang2_ca_chua_la_yolov8ncls_224_v3"


def thu_muc(v, s):
    return BUILD / (f"m3_{v}" if s == 0 else f"m3_{v}_s{s}")


def nhan_nguoi_xem():
    """{ten_zip: nhan_moi} cua la val/test nguoi xem da cham (tu file sua nhan)."""
    with open(SUA, encoding="utf-8") as fh:
        return {r["ten_zip"]: r["nhan_moi"] for r in csv.DictReader(fh) if r["cach"] == "nguoi_xem_mu"}


def tao():
    rows = doc_manifest()
    with open(CACHE, encoding="utf-8") as fh:
        diem = {r["file"]: float(r["diem"]) for r in csv.DictReader(fh)}
    d = {ten_zip(r): diem[r["file"]] for r in rows}
    sp = {ten_zip(r): r["split2"] for r in rows}
    goc = {ten_zip(r): (r.get("nhan_goc") or r["nhan"]) for r in rows}
    co = set(nhan_nguoi_xem())
    with open(ROOT / "20_Step2_DuLieu" / "ketqua" / "m1_v3_xem_mu_bang_so.csv", encoding="utf-8") as fh:
        xem = {r["file"] for r in csv.DictReader(fh)}
    va_co = [d[z] for z in co if sp[z] == "val"]
    va_k = [d[z] for z in xem - co if sp[z] == "val"]
    t_a = nguong_tu_val(d, {z for z in co if sp[z] == "val"}, {z for z in xem - co if sp[z] == "val"})[0]
    t_lo = min(va_co)
    t_hi = min(t for t in sorted(set(va_co + va_k)) if sum(x >= t for x in va_k) / len(va_k) <= 0.10)
    print(f"nguong: A {t_a}  C t_lo {t_lo} t_hi {t_hi}")
    tr = [z for z in d if sp[z] == "train" and goc[z] == "khoe"]
    bt = {"D": (set(), set()), "A": ({z for z in tr if d[z] >= t_a}, set()),
          "C": ({z for z in tr if d[z] >= t_hi}, {z for z in tr if t_lo <= d[z] < t_hi})}
    for v, (doi_tr, bo_tr) in bt.items():
        work = thu_muc(v, 0) / "data"
        t2 = work / "tang2" / "ca_chua_la"
        if t2.exists():
            shutil.rmtree(t2)
        shutil.copytree(GOC / "data" / "tang2" / "ca_chua_la", t2)
        for c in t2.rglob("*.cache"):
            c.unlink()
        (work / "tang1_la" / "images").mkdir(parents=True, exist_ok=True)
        (work / ".xong").write_text("bien the thu\n")
        for z in co | doi_tr:
            (t2 / sp[z] / "khoe" / z).rename(t2 / sp[z] / "benh" / z)
        for z in bo_tr:
            (t2 / "train" / "khoe" / z).unlink()
        print(v, f"doi nhan train {len(doi_tr)}, bo train {len(bo_tr)}, val/test {len(co)}")


def train(py, seeds):
    subprocess.run([sys.executable, str(ROOT / "90_Code" / "ml" / "build_colab_notebook.py"), "--script"], check=True)
    for s in seeds:
        for v in BIEN_THE:
            dst = thu_muc(v, s)
            dst.mkdir(parents=True, exist_ok=True)
            z = dst / "EdgeAI_M2_data.zip"
            if not z.exists():
                os.link(GOC / "EdgeAI_M2_data.zip", z)   # notebook chi kiem tra zip co ton tai
            env = dict(os.environ, PYTHONUTF8="1", EDGEAI_SEED=str(s), EDGEAI_DRIVE_DIR=str(dst),
                       EDGEAI_WORK=str(thu_muc(v, 0) / "data"), EDGEAI_SKIP_T1="1", EDGEAI_NHOM="ca_chua_la",
                       EDGEAI_MNV3="none")
            with open(dst / "train.log", "w", encoding="utf-8") as log:
                subprocess.run([py, str(BUILD / "colab" / "colab_train_test.py")], env=env, stdout=log,
                               stderr=subprocess.STDOUT, check=True)
            print(v, "seed", s, "xong")


def so_sanh(out):
    moi = nhan_nguoi_xem()
    rows = []
    for v in BIEN_THE:
        preds = []
        for s in range(10):
            p = thu_muc(v, s) / "ketqua" / f"du_doan_{TEN_RUN}.csv"
            if p.exists():
                with open(p, encoding="utf-8") as fh:
                    preds.append((f"s{s}", {(r["split"], r["file"]): (float(r["p_benh"]), moi.get(r["file"], r["nhan"]))
                                            for r in csv.DictReader(fh)}))
        if len(preds) > 1:   # trung binh xac suat cac seed (de doi chieu, chua dung tren Pi)
            ks = list(preds[0][1])
            preds.append(("tb", {k: (float(np.mean([pp[k][0] for _, pp in preds])), preds[0][1][k][1]) for k in ks}))
        for tag, d in preds:
            row = dict(cach=v, seed=tag)
            sp = {}
            for split in ("val", "test_field", "test_lab"):
                ks = [k for k in d if k[0] == split]
                sp[split] = (np.array([d[k][0] for k in ks]), np.array([d[k][1] for k in ks]))
                c = chi_so(sp[split][1], sp[split][0])
                row.update({f"{split}_bao_dong_gia": c["bao_dong_gia_khoe"], f"{split}_recall": c["recall_benh"],
                            f"{split}_f1": c["macro_f1"]})
            lo, hi = chon(*sp["val"])
            b = ba_muc(*sp["test_field"], lo, hi)
            row.update(vung_val_lo=lo, vung_val_hi=hi, tf_vung_bao_dong_gia=b["khoe_Benh"],
                       tf_vung_khong_chac=b["ti_le_khong_chac"], tf_vung_recall=b["benh_Benh"],
                       tf_vung_bo_sot=b["benh_Khoe"])
            rows.append(row)
    keys = [k for k in rows[0] if k not in ("cach", "seed")]
    for v in BIEN_THE:
        r = [x for x in rows if x["cach"] == v and x["seed"].startswith("s")]
        if r:
            rows.append(dict(cach=v, seed="tb_sd", **{k: f"{np.mean([x[k] for x in r]):.3f}+-{np.std([x[k] for x in r]):.3f}"
                                                       for k in keys}))
            print(v, f"val F1 {rows[-1]['val_f1']}  test_field bao dong gia {rows[-1]['test_field_bao_dong_gia']}"
                     f"  F1 {rows[-1]['test_field_f1']}  test_lab F1 {rows[-1]['test_lab_f1']}")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cach", "seed"] + keys)
        w.writeheader()
        w.writerows(rows)
    print("ghi", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("viec", choices=("tao", "train", "so-sanh"))
    ap.add_argument("--py", default=str(ROOT / ".venv-gpu" / "Scripts" / "python.exe"))
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--out", default=str(ROOT / "30_Step3_MoHinh_Train" / "ketqua" / "m2_v3_so_sanh_cach_sua_nhan.csv"))
    a = ap.parse_args()
    {"tao": tao, "train": lambda: train(a.py, a.seeds), "so-sanh": lambda: so_sanh(a.out)}[a.viec]()
