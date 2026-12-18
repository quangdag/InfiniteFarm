"""Step 3 (25/11): Candidate Model Matrix + ten benh nghi ngo ca chua + thu model lon (teacher) cho ca chua.

    python ai/training/ung_vien_step3.py tao        # du lieu -> .build/m4_uv (la cat tu zip chot, ca anh tu anh goc)
    python ai/training/ung_vien_step3.py train      # train tren CPU: A (ca anh) x2, ten benh, YOLOv8n/YOLOv8s ca chua
    python ai/training/ung_vien_step3.py do         # -> 30_Step3_MoHinh_Train/ketqua/m2_candidates.csv (+ du doan tung anh)
    python ai/training/ung_vien_step3.py ten-benh   # -> .../ketqua/m2_ten_benh_cachua_test.csv
    python ai/training/ung_vien_step3.py thay       # -> .../ketqua/m2_thay_yolov8s_cachua.csv
Lan 2 (25/11, phan A + B; make ung-vien-lan2-du-lieu -> make ung-vien-train -> make ung-vien-lan2):
    cat-t1 / moi / cat-moi / tao-v4 / tao-v5   du lieu: la do tang 1 cat, 3 kho moi (Pakistan, Dhaka, ot An Do), v4, v5
    mnv3 / tang1-cu / domain-gap               them hang MobileNetV3, tang 1 vs best.pt tuan 11, bang domain gap (Step 2)
    so-sanh-tang2 / vung-v5 / hinh             moi model tang 2 + to hop (val chon, test bao cao), vung Khong chac v5, hinh
    ten-benh-moi / ten-benh-v2                 ten benh tren nguon moi, ban ten benh them Dhaka

Ung vien (HANDOFF 4.3), cham tren CUNG anh vuon test_field (+ test_lab cho ca chua), nhan chot 24/11:
  mau_*   baseline khong AI: ti le pixel vang/nau tren pixel cay; nguong chon tren val
  svm_*   SVM tuan 11 (histogram HSV + LBP, 96 px), train lai tren dung tap train hien tai
  A       YOLOv8n-cls 224 phan lop CA ANH (khong tim la truoc)
  B_khung_dung  model chinh tang 2 tren la cat theo khung co san (= so da bao cao o M2)
  B_2_tang_that tang 1 tim la tren ca anh -> la lon nhat (+ le 10%) -> tang 2; khong thay la -> "Khong ket luan"
  *_ca_anh = dau vao la ca anh, *_la_cat = dau vao la la da cat (de thay phan nao do tang 1 dong gop).
Do tre do tren PC (i9-12900H, CPU), 1 anh/lan; so tren Pi do o Step 4. Ngưỡng 0,5 (chua dung vung "Khong chac").
"""
import argparse
import csv
import io
import os
import shutil
import sys
import time
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from make_colab_zip import DATA, MANIFEST, shrink  # noqa: E402
from sua_nhan_cachua import chi_so  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ZIP = ROOT / ".build" / "colab" / "EdgeAI_M2_data.zip"     # zip chot 24/11 (chi 39 la val/test doi nhan)
W = ROOT / ".build" / "m4_uv"
KQ = ROOT / "30_Step3_MoHinh_Train" / "ketqua"
CHINH = ROOT / "30_Step3_MoHinh_Train" / "m2_model_chinh"
T1 = CHINH / "tang1_la_yolov8n_512_v2.pt"
NHOM = ("ca_chua_la", "dua_leo_la")
SPLITS = ("val", "test_field", "test_lab")
EPOCHS, BATCH, PATIENCE, IMGSZ = 40, 64, 10, 224       # giong notebook tang 2
# ten benh (lop_goc PlantDoc / Tomato-Village) -> thu muc lop; Mendeley chi co D/H nen khong dung
TEN_BENH = {
    "Tomato Early blight leaf": "dom_vong_early_blight", "Early_blight": "dom_vong_early_blight",
    "Tomato leaf late blight": "moc_suong_late_blight", "Late_blight": "moc_suong_late_blight",
    "Tomato Septoria leaf spot": "dom_la_septoria", "Tomato leaf bacterial spot": "dom_vi_khuan",
    "Tomato leaf mosaic virus": "kham_la_virus", "Tomato leaf yellow virus": "xoan_vang_la_virus",
    "Tomato mold leaf": "moc_la", "Leaf Miner": "sau_ve_bua", "Spotted Wilt Virus": "heo_dom_virus",
}
V2 = {n: CHINH / f"tang2_{n}_yolov8ncls_224_v2.pt" for n in NHOM + ("ot_la",)}
RUNS = {  # ten run -> (thu muc du lieu, model goc, seed, so epoch)
    "A_ca_chua_la_yolov8ncls_224_ca_anh": (W / "ca_anh" / "ca_chua_la", "yolov8n-cls.pt", 0, EPOCHS),
    "A_dua_leo_la_yolov8ncls_224_ca_anh": (W / "ca_anh" / "dua_leo_la", "yolov8n-cls.pt", 0, EPOCHS),
    "ten_benh_ca_chua_yolov8ncls_224": (W / "ten_benh" / "data", "yolov8n-cls.pt", 0, EPOCHS),
    "tang2_ca_chua_la_yolov8ncls_224_v3chot_cpu": (W / "la_cat" / "ca_chua_la", "yolov8n-cls.pt", 0, EPOCHS),
    "tang2_ca_chua_la_yolov8scls_224_v3chot_cpu": (W / "la_cat" / "ca_chua_la", "yolov8s-cls.pt", 0, EPOCHS),
    # 25/11 lan 2 (phan A): tang 2 hoc ca la do TANG 1 cat (la_mix = la cat theo khung + la tang 1 cat; val = la tang 1 cat)
    "tang2_dua_leo_la_yolov8ncls_224_v2ft_mix": (W / "la_mix" / "dua_leo_la", str(V2["dua_leo_la"]), 0, 20),
    "tang2_ca_chua_la_yolov8ncls_224_v2ft_mix": (W / "la_mix" / "ca_chua_la", str(V2["ca_chua_la"]), 0, 20),
    "tang2_ca_chua_la_yolov8ncls_224_mix_s0": (W / "la_mix" / "ca_chua_la", "yolov8n-cls.pt", 0, EPOCHS),
    "tang2_ca_chua_la_yolov8ncls_224_mix_s1": (W / "la_mix" / "ca_chua_la", "yolov8n-cls.pt", 1, EPOCHS),
    "tang2_ca_chua_la_yolov8ncls_224_mix_s2": (W / "la_mix" / "ca_chua_la", "yolov8n-cls.pt", 2, EPOCHS),
    # do dao dong giua cac lan train cung cong thuc M2 (la cat theo khung)
    "tang2_ca_chua_la_yolov8ncls_224_v3chot_cpu_s1": (W / "la_cat" / "ca_chua_la", "yolov8n-cls.pt", 1, EPOCHS),
    "tang2_ca_chua_la_yolov8ncls_224_v3chot_cpu_s2": (W / "la_cat" / "ca_chua_la", "yolov8n-cls.pt", 2, EPOCHS),
    # phan B: them anh Dhaka (lab) vao train; Pakistan de test
    "tang2_ca_chua_la_yolov8ncls_224_v4dhaka_s0": (W / "la_v4" / "ca_chua_la", "yolov8n-cls.pt", 0, EPOCHS),
    "ten_benh_ca_chua_yolov8ncls_224_v2dhaka": (W / "ten_benh2" / "data", "yolov8n-cls.pt", 0, EPOCHS),
    # v5: them 40% anh vuon Pakistan (ca chua) / An Do (ot) vao train, 20% vao val
    "tang2_ca_chua_la_yolov8ncls_224_v5vuon_s0": (W / "la_v5" / "ca_chua_la", "yolov8n-cls.pt", 0, EPOCHS),
    "tang2_ot_la_yolov8ncls_224_v5vuon_s0": (W / "la_v5" / "ot_la", "yolov8n-cls.pt", 0, EPOCHS),
}


def ten_zip(r):
    return f"{r['nguon']}_{int(r['id']):05d}.jpg"


def manifest():
    with open(MANIFEST, encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if r["tang2"] == "1"]


# ---------------------------------------------------------------- du lieu
def tao():
    rows = manifest()
    with zipfile.ZipFile(ZIP) as z:                     # la cat: lay nguyen tu zip chot (giong het du lieu M2)
        for n in z.namelist():
            p = n.split("/")
            if n.startswith("tang2/") and p[1] in NHOM and n.endswith(".jpg"):
                dst = W / "la_cat" / "/".join(p[1:])
                if not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(z.read(n))
    st = Counter()
    for r in rows:                                      # ca anh: anh goc xoay EXIF, <= 1024 px (nhu anh tang 1)
        nhom = f"{r['cay']}_{r['bo_phan']}"
        if nhom not in NHOM:
            continue
        dst = W / "ca_anh" / nhom / r["split2"] / r["nhan"] / ten_zip(r)
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shrink(ImageOps.exif_transpose(Image.open(DATA / r["file"])), 1024).convert("RGB").save(dst, quality=90)
        st[f"ca_anh {nhom} {r['split2']}"] += 1
        lop = TEN_BENH.get(r["lop_goc"]) if r["cay"] == "ca_chua" and r["nhan"] == "benh" else None
        if lop:                                         # ten benh: train/val de train, test de rieng (it lop hon)
            sp = r["split2"]
            d = W / "ten_benh" / ("data" if sp in ("train", "val") else "test") / sp / lop / ten_zip(r)
            if not d.exists():
                d.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(W / "la_cat" / nhom / sp / "benh" / ten_zip(r), d)
            st[f"ten_benh {sp}"] += 1
    for k in sorted(st):
        print(f"  {k}: {st[k]}")
    for nhom in NHOM:                                   # 2 cach cat phai cung danh sach anh
        a = sorted(p.relative_to(W / "la_cat" / nhom) for p in (W / "la_cat" / nhom).rglob("*.jpg"))
        b = sorted(p.relative_to(W / "ca_anh" / nhom) for p in (W / "ca_anh" / nhom).rglob("*.jpg"))
        assert a == b, f"{nhom}: la_cat {len(a)} anh != ca_anh {len(b)} anh"
        print(f"{nhom}: {len(a)} anh, la_cat == ca_anh: DAT")


# ---------------------------------------------------------------- la do tang 1 cat
def cat_t1():
    """Tang 1 v2 cat la lon nhat tren ca anh -> la_t1/; la_mix/ = train (la cat theo khung + la tang 1 cat) va
    val/test = la tang 1 cat (giong luc chay that). Anh tang 1 khong thay la: train bo qua, val/test ghi ra danh sach."""
    from ultralytics import YOLO
    t1 = YOLO(str(T1))
    st, khong = Counter(), []
    for nhom in NHOM:
        for split in ("train",) + SPLITS:
            for ten, nhan in ds_anh(nhom, split):
                dst = W / "la_t1" / nhom / split / nhan / ten
                if not dst.exists():
                    c = la_lon_nhat(t1, mo(nhom, "ca_anh", split, ten, nhan))
                    if c is None:
                        khong.append((nhom, split, ten, nhan))
                        st[f"{nhom} {split} khong thay la"] += 1
                    else:
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        c.save(dst, quality=90)
                nguon = [("la_t1", f"t1_{ten}")] if dst.exists() else []
                if split == "train":
                    nguon.append(("la_cat", ten))        # train luon giu la cat theo khung
                for goc, ten2 in nguon:
                    m = W / "la_mix" / nhom / split / nhan / ten2
                    if not m.exists():
                        m.parent.mkdir(parents=True, exist_ok=True)
                        os.link(W / goc / nhom / split / nhan / ten, m)
                    st[f"{nhom} {split} la_mix"] += 1
    with open(W / "la_t1_khong_thay_la.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([("nhom", "split", "file", "nhan")] + khong)
    for k in sorted(st):
        print(f"  {k}: {st[k]}")


# ---------------------------------------------------------------- train
def train(chi=None):
    from ultralytics import YOLO
    os.chdir(W)                                         # model goc tai ve nam trong .build/m4_uv, khong o goc repo
    for name, (data, base, seed, epochs) in RUNS.items():
        if chi and name not in chi:
            continue
        run = W / "runs" / name
        if (run / ".xong").exists():
            print(name, "da xong -> bo qua")
            continue
        t = time.time()
        YOLO(base).train(data=str(data), imgsz=IMGSZ, epochs=epochs, batch=BATCH, patience=PATIENCE, workers=0,
                         device="cpu", seed=seed, deterministic=False, plots=True, project=str(W / "runs"), name=name,
                         exist_ok=True)
        (run / ".xong").write_text(f"{time.strftime('%Y-%m-%d %H:%M')} {time.time() - t:.0f}s\n")
        with open(W / "thoi_gian_train.csv", "a", newline="") as fh:
            csv.writer(fh).writerow([name, time.strftime("%Y-%m-%d %H:%M"), round(time.time() - t), "cpu"])
        print(name, f"xong {time.time() - t:.0f} s")


def best(name):
    return W / "runs" / name / "weights" / "best.pt"


# ---------------------------------------------------------------- ung vien
def mau(im):
    """Baseline khong AI: ti le pixel vang/nau (H 5-24) tren pixel 'cay' (vang/nau + xanh H 25-95), S > 40, V > 30."""
    a = np.asarray(im.convert("RGB").resize((256, 256)).convert("HSV"), dtype=np.int16)
    h, s, v = a[..., 0] * 180 // 256, a[..., 1], a[..., 2]   # PIL H 0-255 -> thang 0-180 cua OpenCV
    ok = (s > 40) & (v > 30)
    vn = ok & (h >= 5) & (h <= 24)
    xanh = ok & (h >= 25) & (h <= 95)
    return float(vn.sum() / max(int(vn.sum() + xanh.sum()), 1))


def dac_trung_svm(im):
    """Giong het baseline_svm.py tuan 11 (20_Step2_DuLieu/tuan11_code_va_demo)."""
    from skimage.feature import local_binary_pattern
    im = im.convert("RGB").resize((96, 96))
    hsv = np.asarray(im.convert("HSV"))
    h, _ = np.histogramdd(hsv.reshape(-1, 3), bins=(12, 4, 4), range=((0, 256), (0, 256), (0, 256)))
    h = h.flatten() / h.sum()
    g = np.asarray(im.convert("L"))
    l1, _ = np.histogram(local_binary_pattern(g, 8, 1, "uniform"), bins=10, range=(0, 10))
    l2, _ = np.histogram(local_binary_pattern(g, 16, 2, "uniform"), bins=18, range=(0, 18))
    return np.concatenate([np.sqrt(h), l1 / l1.sum(), l2 / l2.sum()])


def ds_anh(nhom, split):
    d = W / "la_cat" / nhom / split
    return [(p.name, p.parent.name) for p in sorted(d.rglob("*.jpg"))] if d.exists() else []


def mo(nhom, cach, split, ten, nhan):
    with Image.open(W / cach / nhom / split / nhan / ten) as im:
        return im.convert("RGB")


def p_benh_yolo(model, ims):
    i = [k for k, v in model.names.items() if v == "benh"][0]
    out = []
    for k in range(0, len(ims), 32):
        out += [float(r.probs.data[i]) for r in model.predict(ims[k:k + 32], imgsz=IMGSZ, device="cpu", verbose=False)]
    return out


def la_lon_nhat(t1, im):
    """Tang 1 tren ca anh -> la lon nhat + le 10% (giong crop_box o make_colab_zip) hoac None neu khong thay la."""
    b = t1.predict(im, imgsz=512, conf=0.25, device="cpu", verbose=False)[0].boxes.xyxy.numpy()
    if not len(b):
        return None
    x0, y0, x1, y1 = max(b, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
    px, py = 0.1 * (x1 - x0), 0.1 * (y1 - y0)
    return im.crop((int(max(0, x0 - px)), int(max(0, y0 - py)), int(min(im.width, x1 + px)), int(min(im.height, y1 + py))))


def nguong_val(score, y):
    """Nguong t (score >= t -> benh) lam max (TPR + TNR) / 2 tren val."""
    best_ = (-1, 0.5)
    for t in np.unique(score):
        b = score >= t
        key = ((b[y == "benh"].mean() + (~b[y == "khoe"]).mean()) / 2, t)
        best_ = max(best_, key)
    return float(best_[1])


def khoang_tin_cay(y, p, n=2000):
    """Bootstrap 95% (lay mau lai anh co hoan lai) cho bao dong gia, recall, macro-F1."""
    rng = np.random.default_rng(0)
    y, p = np.asarray(y), np.asarray(p)
    v = {"bao_dong_gia_khoe": [], "recall_benh": [], "macro_f1": []}
    for _ in range(n):
        k = rng.integers(0, len(y), len(y))
        c = chi_so(y[k], p[k])
        for key in v:
            v[key].append(c[key])
    return {key: f"{np.nanpercentile(x, 2.5):.3f}-{np.nanpercentile(x, 97.5):.3f}" for key, x in v.items()}


def do_tre(f, ims, lap=50):
    for im in ims[:5]:
        f(im)
    t = []
    for im in (ims * 2)[:lap]:
        t0 = time.perf_counter()
        f(im)
        t.append((time.perf_counter() - t0) * 1000)
    return round(float(np.percentile(t, 50)), 1), round(float(np.percentile(t, 95)), 1)


def kich_thuoc(pt, imgsz):
    from ultralytics import YOLO
    from ultralytics.utils.torch_utils import get_flops
    m = YOLO(pt).model
    return dict(so_tham_so=sum(x.numel() for x in m.parameters()), dung_luong_mb=round(Path(pt).stat().st_size / 1e6, 2),
                gflops=round(get_flops(m, imgsz), 2))


def do():
    import joblib
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVC
    from ultralytics import YOLO
    t1 = YOLO(str(T1))
    out, dd = [], KQ / "m2_candidates_du_doan"
    dd.mkdir(exist_ok=True)
    for nhom in NHOM:
        t2 = YOLO(str(CHINH / f"tang2_{nhom}_yolov8ncls_224_v2.pt"))
        a = YOLO(str(best(f"A_{nhom}_yolov8ncls_224_ca_anh")))
        anh = {s: ds_anh(nhom, s) for s in ("train",) + SPLITS}
        y = {s: np.array([n for _, n in anh[s]]) for s in anh}
        # anh val/test giu trong RAM (~1,5 GB); anh train chi doc tung anh de tinh dac trung SVM
        im = {(c, s): [mo(nhom, c, s, t, n) for t, n in anh[s]] for c in ("la_cat", "ca_anh") for s in SPLITS}
        print(nhom, {s: len(v) for s, v in anh.items()})
        diem = {}                                       # (ung vien, split) -> p (>= 0.5 -> benh), khong ket luan = nan
        info = {}
        for c in ("ca_anh", "la_cat"):
            sc = {s: np.array([mau(x) for x in im[(c, s)]]) for s in SPLITS if anh[s]}
            t = nguong_val(sc["val"], y["val"])
            for s in sc:
                diem[(f"mau_{c}", s)] = (sc[s] >= t).astype(float)
            info[f"mau_{c}"] = dict(mo_ta=f"baseline khong AI: ti le pixel vang/nau >= {t:.3f} (chon tren val)",
                                    so_tham_so=1, dung_luong_mb=0, gflops="",
                                    tre=do_tre(lambda x: mau(x) >= t, im[(c, "test_field")]))
            X = {s: np.array([dac_trung_svm(x) for x in im[(c, s)]]) for s in SPLITS if anh[s]}
            X["train"] = np.array([dac_trung_svm(mo(nhom, c, "train", t, n)) for t, n in anh["train"]])
            svm = make_pipeline(StandardScaler(), SVC(C=10, gamma="scale", probability=True, class_weight="balanced",
                                                      random_state=0)).fit(X["train"], y["train"])
            ib = list(svm.classes_).index("benh")
            for s in SPLITS:
                if anh[s]:
                    diem[(f"svm_{c}", s)] = svm.predict_proba(X[s])[:, ib]
            f = W / "models" / f"svm_{nhom}_{c}.joblib"
            f.parent.mkdir(exist_ok=True)
            joblib.dump(svm, f)
            info[f"svm_{c}"] = dict(mo_ta="SVM tuan 11 (HSV + LBP, 96 px), train lai tren tap train",
                                    so_tham_so=int(svm[-1].support_vectors_.size), dung_luong_mb=round(f.stat().st_size / 1e6, 2),
                                    gflops="", tre=do_tre(lambda x: svm.predict_proba([dac_trung_svm(x)]), im[(c, "test_field")]))
        for s in SPLITS:
            if not anh[s]:
                continue
            diem[("A_ca_anh", s)] = np.array(p_benh_yolo(a, im[("ca_anh", s)]))
            diem[("B_khung_dung", s)] = np.array(p_benh_yolo(t2, im[("la_cat", s)]))
            cat = [la_lon_nhat(t1, x) for x in im[("ca_anh", s)]]
            p = np.full(len(cat), np.nan)
            k = [i for i, x in enumerate(cat) if x is not None]
            if k:
                p[k] = p_benh_yolo(t2, [cat[i] for i in k])
            diem[("B_2_tang_that", s)] = p
        kt1, kt2, ka = kich_thuoc(str(T1), 512), kich_thuoc(str(CHINH / f"tang2_{nhom}_yolov8ncls_224_v2.pt"), IMGSZ), \
            kich_thuoc(str(best(f"A_{nhom}_yolov8ncls_224_ca_anh")), IMGSZ)
        tf_ca, tf_la = im[("ca_anh", "test_field")], im[("la_cat", "test_field")]
        info["A_ca_anh"] = dict(mo_ta="YOLOv8n-cls 224 phan lop ca anh (khong tim la)", **ka,
                                tre=do_tre(lambda x: p_benh_yolo(a, [x]), tf_ca))
        info["B_khung_dung"] = dict(mo_ta="tang 2 chinh v2 tren la cat theo khung co san (gia su tang 1 dung 100%)", **kt2,
                                    tre=do_tre(lambda x: p_benh_yolo(t2, [x]), tf_la))

        def b_that(x):
            c = la_lon_nhat(t1, x)
            return None if c is None else p_benh_yolo(t2, [c])
        info["B_2_tang_that"] = dict(mo_ta="tang 1 v2 (512, conf 0.25) -> la lon nhat -> tang 2 v2; khong thay la -> Khong ket luan",
                                     so_tham_so=kt1["so_tham_so"] + kt2["so_tham_so"],
                                     dung_luong_mb=round(kt1["dung_luong_mb"] + kt2["dung_luong_mb"], 2),
                                     gflops=round(kt1["gflops"] + kt2["gflops"], 2), tre=do_tre(b_that, tf_ca))
        for (uv, s), p in diem.items():
            ok = ~np.isnan(p)
            c = chi_so(y[s][ok], p[ok])
            nb = int((y[s] == "benh").sum())
            row = dict(nhom=nhom, ung_vien=uv, split=s, n_anh=len(p), ti_le_khong_ket_luan=round(float((~ok).mean()), 4),
                       **c, recall_benh_tinh_ca_khong_ket_luan=round(float(((p >= 0.5) & (y[s] == "benh")).sum() / nb), 4) if nb else "")
            if s == "test_field":
                row.update({f"kt95_{k}": v for k, v in khoang_tin_cay(y[s][ok], p[ok]).items()})
            i = info[uv]
            row.update(so_tham_so=i["so_tham_so"], dung_luong_mb=i["dung_luong_mb"], gflops=i["gflops"],
                       tre_pc_p50_ms=i["tre"][0], tre_pc_p95_ms=i["tre"][1], tre_pi_p95_ms="(Step 4)", mo_ta=i["mo_ta"])
            out.append(row)
            if s == "test_field":
                print(f"  {uv:15s} test_field bao dong gia {c['bao_dong_gia_khoe']:.3f} recall {c['recall_benh']:.3f}"
                      f" F1 {c['macro_f1']:.3f} khong ket luan {row['ti_le_khong_ket_luan']:.3f} tre PC {i['tre']}")
            with open(dd / f"{nhom}_{uv}.csv", "a" if s != "val" else "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                if s == "val":
                    w.writerow(["split", "file", "nhan", "p_benh"])
                w.writerows((s, t, n, "" if np.isnan(q) else round(float(q), 4)) for (t, n), q in zip(anh[s], p))
    keys = list(dict.fromkeys(k for r in out for k in r))
    with open(KQ / "m2_candidates.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(out)
    print("ghi", KQ / "m2_candidates.csv")


# ---------------------------------------------------------------- ten benh
def ten_benh(run="ten_benh_ca_chua_yolov8ncls_224", hau_to=""):
    from ultralytics import YOLO
    m = YOLO(str(best(run)))
    rows, chi_tiet = [], []
    for s in ("val", "test_field", "test_lab"):
        d = W / "ten_benh" / ("data" if s == "val" else "test") / s
        files = sorted(d.rglob("*.jpg"))
        res = m.predict([str(f) for f in files], imgsz=IMGSZ, device="cpu", verbose=False)
        dung1 = dung3 = 0
        lop = Counter()
        for f, r in zip(files, res):
            top = [m.names[i] for i in r.probs.top5[:3]]
            that = f.parent.name
            dung1 += top[0] == that
            dung3 += that in top
            lop[(that, top[0] == that)] += 1
            chi_tiet.append(dict(split=s, file=f.name, benh_that=that, du_doan_1=top[0],
                                 do_tin_1=round(float(r.probs.top1conf), 4), du_doan_2=top[1], du_doan_3=top[2]))
        rows.append(dict(split=s, lop="tat_ca", n=len(files), top1=round(dung1 / len(files), 4), top3=round(dung3 / len(files), 4)))
        for c in sorted({k[0] for k in lop}):
            n = lop[(c, True)] + lop[(c, False)]
            rows.append(dict(split=s, lop=c, n=n, top1=round(lop[(c, True)] / n, 4), top3=""))
        print(s, rows[-len({k[0] for k in lop}) - 1])
    for f, data in ((f"m2_ten_benh_cachua_test{hau_to}.csv", rows), (f"m2_ten_benh_cachua_du_doan{hau_to}.csv", chi_tiet)):
        with open(KQ / f, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    print("ghi", KQ / f"m2_ten_benh_cachua_test{hau_to}.csv")


# ---------------------------------------------------------------- thay (model lon)
def thay():
    from ultralytics import YOLO
    from chon_vung_khong_chac import ba_muc, chon
    out = []
    ds = {s: ds_anh("ca_chua_la", s) for s in SPLITS}
    for ten, pt in (("v2_chinh", CHINH / "tang2_ca_chua_la_yolov8ncls_224_v2.pt"),
                    ("yolov8n_v3chot_cpu", best("tang2_ca_chua_la_yolov8ncls_224_v3chot_cpu")),
                    ("yolov8s_v3chot_cpu", best("tang2_ca_chua_la_yolov8scls_224_v3chot_cpu"))):
        m = YOLO(str(pt))
        p = {s: np.array(p_benh_yolo(m, [str(W / "la_cat" / "ca_chua_la" / s / n / t) for t, n in ds[s]])) for s in SPLITS}
        y = {s: np.array([n for _, n in ds[s]]) for s in SPLITS}
        lo, hi = chon(p["val"], y["val"])
        kt = kich_thuoc(str(pt), IMGSZ)
        for s in SPLITS:
            b = ba_muc(p[s], y[s], lo, hi)
            out.append(dict(model=ten, split=s, **chi_so(y[s], p[s]), vung_val=f"[{lo:.2f}, {hi:.2f})",
                            vung_bao_dong_gia=b["khoe_Benh"], vung_recall=b["benh_Benh"], vung_khong_chac=b["ti_le_khong_chac"],
                            **kt))
            print(ten, s, {k: out[-1][k] for k in ("bao_dong_gia_khoe", "recall_benh", "macro_f1")})
    with open(KQ / "m2_thay_yolov8s_cachua.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("ghi", KQ / "m2_thay_yolov8s_cachua.csv")


# ---------------------------------------------------------------- bo sung ma tran (25/11 lan 2)
MNV3 = ROOT / ".build" / "m2_local" / "runs" / "tang2_ca_chua_la_mnv3s_224_v2" / "best.pt"
OLD_T1 = ROOT / "30_Step3_MoHinh_Train" / "tuan11_yolov8n_tim_la_cachua" / "best.pt"


def dong(nhom, uv, s, y, p, i):
    """1 hang ma tran ung vien (cung cot voi do())."""
    ok = ~np.isnan(p)
    nb = int((y == "benh").sum())
    row = dict(nhom=nhom, ung_vien=uv, split=s, n_anh=len(p), ti_le_khong_ket_luan=round(float((~ok).mean()), 4),
               **chi_so(y[ok], p[ok]),
               recall_benh_tinh_ca_khong_ket_luan=round(float(((p >= 0.5) & (y == "benh")).sum() / nb), 4) if nb else "")
    if s == "test_field":
        row.update({f"kt95_{k}": v for k, v in khoang_tin_cay(y[ok], p[ok]).items()})
    row.update(so_tham_so=i["so_tham_so"], dung_luong_mb=i["dung_luong_mb"], gflops=i["gflops"],
               tre_pc_p50_ms=i["tre"][0], tre_pc_p95_ms=i["tre"][1], tre_pi_p95_ms="(Step 4)", mo_ta=i["mo_ta"])
    return row


def ghi_ma_tran(moi):
    """Thay/them cac hang (nhom, ung_vien) moi vao m2_candidates.csv, giu thu tu cu."""
    f = KQ / "m2_candidates.csv"
    with open(f, encoding="utf-8") as fh:
        cu = list(csv.DictReader(fh))
    bo = {(r["nhom"], r["ung_vien"]) for r in moi}
    rows = [r for r in cu if (r["nhom"], r["ung_vien"]) not in bo] + moi
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(f, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print("ghi", f, len(moi), "hang moi/thay")


def mnv3():
    """Ung vien tang 2 thu 2 (HANDOFF 4.3): MobileNetV3-Small v2 (train CPU 24/11), cham lai voi nhan chot."""
    import torch
    from train_cls_torch import predict_torch, tao_mnv3s, tf_eval
    from ultralytics.utils.torch_utils import get_flops
    ck = torch.load(MNV3, map_location="cpu", weights_only=False)
    m = tao_mnv3s(pretrained=False)
    m.load_state_dict(ck["model"])
    m.eval()
    tf = tf_eval(ck["imgsz"])

    def mot(x):
        with torch.no_grad():
            return torch.softmax(m(tf(x)[None]), 1)[0, 0]
    tf_la = [mo("ca_chua_la", "la_cat", "test_field", t, n) for t, n in ds_anh("ca_chua_la", "test_field")[:50]]
    info = dict(so_tham_so=sum(x.numel() for x in m.parameters()), dung_luong_mb=round(MNV3.stat().st_size / 1e6, 2),
                gflops=round(get_flops(m, 224), 2), tre=do_tre(mot, tf_la))
    from ultralytics import YOLO
    t1, kt1 = YOLO(str(T1)), kich_thuoc(str(T1), 512)
    tf_ca = [mo("ca_chua_la", "ca_anh", "test_field", t, n) for t, n in ds_anh("ca_chua_la", "test_field")[:50]]

    def hai_tang(x):
        c = la_lon_nhat(t1, x)
        return None if c is None else mot(c)
    info2 = dict(so_tham_so=info["so_tham_so"] + kt1["so_tham_so"],
                 dung_luong_mb=round(info["dung_luong_mb"] + kt1["dung_luong_mb"], 2),
                 gflops=round(info["gflops"] + kt1["gflops"], 2), tre=do_tre(hai_tang, tf_ca))
    out = []
    for cach, uv, mt, inf in (("la_cat", "B_khung_dung_mnv3s", "MobileNetV3-Small v2 tren la cat theo khung (ung vien tang 2 thu 2)", info),
                              ("la_t1", "B_2_tang_that_mnv3s", "tang 1 v2 -> la lon nhat -> MobileNetV3-Small v2", info2)):
        for s in SPLITS:
            ds = ds_anh("ca_chua_la", s)
            d = {f: pb for f, _, _, pb in predict_torch(str(MNV3), str(W / cach / "ca_chua_la" / s))}
            y = np.array([n for _, n in ds])
            p = np.array([d.get(t, np.nan) for t, _ in ds], dtype=float)
            out.append(dong("ca_chua_la", uv, s, y, p, dict(inf, mo_ta=mt)))
            if s == "test_field":
                r = out[-1]
                print(uv, r["bao_dong_gia_khoe"], r["recall_benh"], r["macro_f1"], r["ti_le_khong_ket_luan"])
    ghi_ma_tran(out)


def tang1_cu():
    """Tang 1 v2 so voi best.pt tuan 11 (7 lop benh ca chua, gop thanh 1 lop 'la') tren tap test tang 1."""
    from ultralytics import YOLO
    with open(MANIFEST, encoding="utf-8") as fh:
        cay = {ten_zip(r)[:-4]: r["cay"] for r in csv.DictReader(fh) if r["tang1"] == "1"}
    with zipfile.ZipFile(ZIP) as z:
        for n in z.namelist():
            if n.startswith(("tang1_la/images/test/", "tang1_la/labels/test/")) and not n.endswith("/"):
                stem = Path(n).stem
                for bo in ("tat_ca", "ca_chua"):
                    if bo == "ca_chua" and cay.get(stem) != "ca_chua":
                        continue
                    dst = W / "tang1" / bo / "/".join(n.split("/")[1:])
                    if not dst.exists():
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        dst.write_bytes(z.read(n))
    out = []
    for bo in ("tat_ca", "ca_chua"):
        yml = W / "tang1" / bo / "data.yaml"
        yml.write_text(f"path: {(W / 'tang1' / bo).as_posix()}\ntrain: images/test\nval: images/test\ntest: images/test\n"
                       "names:\n  0: la\n")
        n_anh = len(list((W / "tang1" / bo / "images" / "test").glob("*.jpg")))
        for ten, pt in (("tang1_v2_1_lop_la", T1), ("tuan11_7_lop_gop_1", OLD_T1)):
            r = YOLO(str(pt)).val(data=str(yml), split="test", imgsz=512, batch=16, device="cpu", single_cls=True,
                                  plots=False, verbose=False, project=str(W / "runs_val"), name=f"{bo}_{ten}", exist_ok=True)
            kt = kich_thuoc(str(pt), 512)
            out.append(dict(tap_test=bo, n_anh=n_anh, model=ten, mAP50=round(float(r.box.map50), 4),
                            mAP50_95=round(float(r.box.map), 4), precision=round(float(r.box.mp), 4),
                            recall=round(float(r.box.mr), 4), **kt))
            print(out[-1])
    with open(KQ / "m2_tang1_so_voi_tuan11.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("ghi", KQ / "m2_tang1_so_voi_tuan11.csv")


# ---------------------------------------------------------------- domain gap (Step 2)
LOAI_ANH = {"plantdoc": "anh internet ngoai vuon (PlantDoc)", "cachua_mendeley_thucte": "vuon, 1 la/anh (Mendeley Bangladesh)",
            "tomato_village": "lab: la hai roi, nen giay", "dualeo_mendeley_vuon": "nha kinh, ca tan (Mendeley)",
            "dualeo_sultana_la": "ruong ngoai troi (Sultana)", "dualeo_sultana_qua": "ruong / nen dat (Sultana)",
            "ot_cay_bangladesh_la": "lab: la hai roi, nen giay trang"}


def domain_gap():
    """Model chinh v2 tung nhom, tach theo nguon anh trong tung tap -> 20_Step2_DuLieu/ketqua/m1_domain_gap.csv."""
    with open(ROOT / "20_Step2_DuLieu" / "nhan_sua_tay_cachua.csv", encoding="utf-8") as fh:
        sua = {r["ten_zip"]: r["nhan_moi"] for r in csv.DictReader(fh)}
    out = []
    for nhom in ("ca_chua_la", "dua_leo_la", "ot_la", "dua_leo_qua"):
        with open(KQ / "m2_lan2_du_doan" / f"du_doan_tang2_{nhom}_yolov8ncls_224_v2.csv", encoding="utf-8") as fh:
            d = list(csv.DictReader(fh))
        for split in ("val", "test_field", "test_lab"):
            for nguon in sorted({r["nguon"] for r in d if r["split"] == split}):
                r = [x for x in d if x["split"] == split and x["nguon"] == nguon]
                y = np.array([sua.get(x["file"], x["nhan"]) for x in r])
                c = chi_so(y, np.array([float(x["p_benh"]) for x in r]))
                out.append(dict(nhom=nhom, split=split, nguon=nguon, loai_anh=LOAI_ANH.get(nguon, ""), n=len(r), **c))
                print(nhom, split, nguon, c)
    f = ROOT / "20_Step2_DuLieu" / "ketqua" / "m1_domain_gap.csv"
    with open(f, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("ghi", f)


# ---------------------------------------------------------------- nguon moi (25/11, phan B): CHI de test
EXT = DATA / "external"
NGUON_MOI = {  # ten -> (nhom, zip, ten zip long ben trong ("" = khong co; "*" = file dau tien), loc duong dan, {lop: (nhan, ten benh)})
    "cachua_pakistan_vuon": ("ca_chua_la", "Tomato Leaf Disease Classification Dataset in Paki.zip", "*", "Dataset (raw)/", {
        "Tomato_Healthy_leaf": ("khoe", ""), "Tomato_Early_blight_leaf": ("benh", "dom_vong_early_blight"),
        "Tomato_leaf_late_blight": ("benh", "moc_suong_late_blight"), "Tomato_Septoria_leaf_spot": ("benh", "dom_la_septoria"),
        "Tomato_leaf_yellow_curl_virus": ("benh", "xoan_vang_la_virus"), "Tomato_mold_leaf": ("benh", "moc_la")}),
    "cachua_dhaka_lab": ("ca_chua_la", "Tomato leaf diseases.zip", "", "Tomato Leaf/", {
        "Healthy": ("khoe", ""), "Bacterial Spot": ("benh", "dom_vi_khuan"), "Early Blight": ("benh", "dom_vong_early_blight"),
        "Late Blight": ("benh", "moc_suong_late_blight"), "Leaf Miner": ("benh", "sau_ve_bua"), "Leaf Mold": ("benh", "moc_la"),
        "Tomato Leaf Curl Virus": ("benh", "xoan_vang_la_virus"), "Cercospora leaf mold": ("benh", ""),
        "Insect Damage": ("benh", ""), "Spider Mites": ("benh", "")}),
    "ot_ando_vuon": ("ot_la", "Image Dataset on Chili Leaf Diseases in the Krishn.zip",
                     "Image Dataset on Chili Leaf Diseases in the Krishn/Chili Leaf Disease Original Dataset.zip", "Original Dataset/", {
        "Healthy Leaf": ("khoe", ""), "Bacterial Spot": ("benh", ""), "Cercospora Leaf Spot": ("benh", ""),
        "Curl Virus": ("benh", ""), "Nutrition Deficiency": ("benh", ""), "White spot": ("benh", "")}),
}


def dhash_bytes(b):
    """Giong prepare_data.dhash() nhung doc tu bytes."""
    im = Image.open(io.BytesIO(b))
    im.draft("L", (128, 128))
    g = np.asarray(im.convert("L").resize((9, 8), Image.LANCZOS), dtype=np.int16)
    return int("".join("1" if v else "0" for v in (g[:, :-1] > g[:, 1:]).flatten()), 2)


def kiem_zip_moi():
    """3 zip phai dung ban da dung 25/11 (byte + md5 trong 20_Step2_DuLieu/kho_moi_zip_md5.csv), khong thi dung lai."""
    import hashlib
    with open(ROOT / "20_Step2_DuLieu" / "kho_moi_zip_md5.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            f = EXT / r["zip"]
            if not f.exists():
                sys.exit(f"thieu {f}: tai tu {r['mendeley']} (xem DATASETS.md)")
            h = hashlib.md5()
            with open(f, "rb") as z:
                for b in iter(lambda: z.read(1 << 22), b""):
                    h.update(b)
            if f.stat().st_size != int(r["byte"]) or h.hexdigest() != r["md5"]:
                sys.exit(f"{f.name} khac ban 25/11 (byte/md5) -> so lieu Step 3-4 khong tai lap duoc")
            print("zip dung ban:", f.name)


def moi():
    """Giai nen 2 nguon cà chua moi -> .build/m4_uv/moi/<nguon>/<nhan>/, ghi moi/danh_sach.csv; kiem tra trung (dHash <= 4)
    voi toan bo data_manifest.csv va giua cac anh moi. Anh trung voi du lieu cu bi loai khoi test."""
    kiem_zip_moi()
    with open(MANIFEST, encoding="utf-8") as fh:
        cu = [(int(r["dhash"], 16), r["nguon"], r["split2"] or r["split"]) for r in csv.DictReader(fh) if r["dhash"]]
    hc = np.array([h for h, _, _ in cu], dtype=np.uint64)
    out = []
    for nguon, (nhom, zf, long_, loc, lop) in NGUON_MOI.items():
        z = zipfile.ZipFile(EXT / zf)
        if long_:
            z = zipfile.ZipFile(io.BytesIO(z.read(z.namelist()[0] if long_ == "*" else long_)))
        names = sorted(n for n in z.namelist() if loc in n and n.lower().endswith((".jpg", ".jpeg", ".png")) and "Augmented" not in n)
        for k, n in enumerate(names):
            thu = n.split("/")[-2]
            if thu not in lop:
                continue
            nhan, benh = lop[thu]
            b = z.read(n)
            h = dhash_bytes(b)
            d = np.array([bin(x).count("1") for x in (hc ^ np.uint64(h)).tolist()])
            j = int(d.argmin())
            ten = f"{nguon}_{k:05d}.jpg"
            dst = W / "moi" / nguon / nhan / ten
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                im = ImageOps.exif_transpose(Image.open(io.BytesIO(b)))
                shrink(im, 1024).convert("RGB").save(dst, quality=90)
            out.append(dict(nhom=nhom, nguon=nguon, file=ten, goc=n, lop_goc=thu, nhan=nhan, ten_benh=benh, dhash=f"{h:016x}",
                            trung_cu=int(d[j] <= 4), gan_nhat_cu=f"{cu[j][1]}/{cu[j][2]}:{int(d[j])}"))
    hs = [int(r["dhash"], 16) for r in out]   # trung giua cac anh moi (ghi lai, khong loai)
    for i, r in enumerate(out):
        r["trung_moi"] = sum(1 for j, h in enumerate(hs) if j != i and bin(h ^ hs[i]).count("1") <= 4)
    with open(W / "moi" / "danh_sach.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    c = Counter((r["nguon"], r["nhan"], r["trung_cu"]) for r in out)
    for k in sorted(c):
        print(" ", k, c[k])
    print("anh moi trung nhau:", sum(r["trung_moi"] > 0 for r in out))


# ---------------------------------------------------------------- so sanh tang 2 lan 2 (25/11): val chon, test chi bao cao
KTOP = 5   # anh ca cay (Pakistan): tang 2 chay tren toi da 5 la lon nhat, anh = xac suat benh LON NHAT


def la_top(t1, im, k=KTOP):
    b = t1.predict(im, imgsz=512, conf=0.25, device="cpu", verbose=False)[0].boxes.xyxy.numpy()
    b = sorted(b, key=lambda q: -(q[2] - q[0]) * (q[3] - q[1]))[:k]
    out = []
    for x0, y0, x1, y1 in b:
        px, py = 0.1 * (x1 - x0), 0.1 * (y1 - y0)
        out.append(im.crop((int(max(0, x0 - px)), int(max(0, y0 - py)), int(min(im.width, x1 + px)), int(min(im.height, y1 + py)))))
    return out


def moi_ds():
    """Anh moi dung de test: bo anh trung du lieu cu; trong moi nguon chi giu 1 anh/cum gan giong (dHash <= 4)."""
    with open(W / "moi" / "danh_sach.csv", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["trung_cu"] == "0"]
    giu, h_giu = [], {}
    for r in rows:
        h = int(r["dhash"], 16)
        hs = h_giu.setdefault(r["nguon"], [])
        if any(bin(h ^ x).count("1") <= 4 for x in hs):
            continue
        hs.append(h)
        r["phan"] = PHAN[len(hs) % 10]     # chia co dinh theo thu tu: 40% train, 20% val, 40% test (dung tu v5)
        giu.append(r)
    return giu


PHAN = ["train"] * 4 + ["val"] * 2 + ["test"] * 4
NGUON_TRAIN_V5 = ("cachua_pakistan_vuon", "ot_ando_vuon")   # 40% train / 20% val tu v5; chi cham phan test


def cat_moi():
    """Tang 1 cat toi da KTOP la/anh moi -> moi_t1/<nguon>/<nhan>/<file>__<k>.jpg (k = 0 la la lon nhat)."""
    from ultralytics import YOLO
    t1 = YOLO(str(T1))
    st = Counter()
    for r in moi_ds():
        d = W / "moi_t1" / r["nguon"] / r["nhan"]
        if list(d.glob(r["file"][:-4] + "__*.jpg")) or (W / "moi_t1" / r["nguon"] / ".khong" / r["file"]).exists():
            continue
        with Image.open(W / "moi" / r["nguon"] / r["nhan"] / r["file"]) as im:
            la = la_top(t1, im.convert("RGB"))
        if not la:
            (W / "moi_t1" / r["nguon"] / ".khong").mkdir(parents=True, exist_ok=True)
            (W / "moi_t1" / r["nguon"] / ".khong" / r["file"]).write_text("")
        d.mkdir(parents=True, exist_ok=True)
        for k, c in enumerate(la):
            c.save(d / f"{r['file'][:-4]}__{k}.jpg", quality=90)
        st[(r["nguon"], len(la))] += 1
    print(sorted(st.items()))


def p_files_yolo(pt, files):
    from ultralytics import YOLO
    m = YOLO(str(pt))
    i = [k for k, v in m.names.items() if v == "benh"][0]
    out = []
    for k in range(0, len(files), 64):
        out += [float(r.probs.data[i]) for r in m.predict([str(f) for f in files[k:k + 64]], imgsz=IMGSZ, device="cpu", verbose=False)]
    return dict(zip([Path(f).name for f in files], out))


def p_thu_muc(model, d):
    """{ten file: p_benh} cho moi anh trong d/<benh|khoe>/ (YOLO .pt hoac MobileNetV3 'mnv3')."""
    if model == "mnv3":
        from train_cls_torch import predict_torch
        return {f: pb for f, _, _, pb in predict_torch(str(MNV3), str(d))}
    return p_files_yolo(model, sorted(f for lop in ("benh", "khoe") for f in (Path(d) / lop).glob("*.jpg")))


def tang2_models(nhom):
    r = W / "runs"
    m = {"v2_chinh": V2[nhom]}
    if nhom == "ca_chua_la":
        m.update({"mnv3s_v2": "mnv3", "v3chot_s0": best("tang2_ca_chua_la_yolov8ncls_224_v3chot_cpu"),
                  "v3chot_s1": best("tang2_ca_chua_la_yolov8ncls_224_v3chot_cpu_s1"),
                  "v3chot_s2": best("tang2_ca_chua_la_yolov8ncls_224_v3chot_cpu_s2"),
                  "yolov8s_v3chot": best("tang2_ca_chua_la_yolov8scls_224_v3chot_cpu"),
                  "v2ft_mix": best("tang2_ca_chua_la_yolov8ncls_224_v2ft_mix"),
                  "mix_s0": best("tang2_ca_chua_la_yolov8ncls_224_mix_s0"), "mix_s1": best("tang2_ca_chua_la_yolov8ncls_224_mix_s1"),
                  "mix_s2": best("tang2_ca_chua_la_yolov8ncls_224_mix_s2"),
                  "v4dhaka_s0": best("tang2_ca_chua_la_yolov8ncls_224_v4dhaka_s0"),
                  "v5vuon_s0": best("tang2_ca_chua_la_yolov8ncls_224_v5vuon_s0")})
    elif nhom == "ot_la":
        m["v5vuon_s0"] = best("tang2_ot_la_yolov8ncls_224_v5vuon_s0")
    else:
        m["v2ft_mix"] = best(f"tang2_{nhom}_yolov8ncls_224_v2ft_mix")
    return {k: v for k, v in m.items() if v == "mnv3" or Path(v).exists()}, r


TO_HOP = [  # (nhom, ten, cac model) - chot 25/11 15:00 truoc khi xem ket qua v5
    ("ca_chua_la", "tb_v3chot_s012", ("v3chot_s0", "v3chot_s1", "v3chot_s2")),
    ("ca_chua_la", "tb_mix_s012", ("mix_s0", "mix_s1", "mix_s2")),
    ("ca_chua_la", "tb_v5_v2", ("v5vuon_s0", "v2_chinh")),
    ("ca_chua_la", "tb_v5_mix012", ("v5vuon_s0", "mix_s0", "mix_s1", "mix_s2")),
    ("ca_chua_la", "tb_v5_mnv3s", ("v5vuon_s0", "mnv3s_v2")),
    ("ot_la", "tb_v5_v2", ("v5vuon_s0", "v2_chinh")),
    ("dua_leo_la", "tb_v2_v2ft", ("v2_chinh", "v2ft_mix")),
]


def so_sanh_tang2():
    """Moi model tang 2: val/test_field/test_lab voi la cat theo khung va la tang 1 cat (2 tang that);
    nguon moi (ca chua): la lon nhat va max KTOP la. Trung binh 3 seed (tb_*) de do lai/ensemble."""
    rows = []
    moi_rows = [r for r in moi_ds() if r["nguon"] not in NGUON_TRAIN_V5 or r["phan"] in ("val", "test")]
    for nhom in NHOM + ("ot_la",):
        models, _ = tang2_models(nhom)
        P = {}
        for ten, pt in models.items():
            for cach in ("la_cat", "la_t1"):
                for s in SPLITS:
                    if (W / cach / nhom / s).exists():
                        P[(ten, cach, s)] = p_thu_muc(pt, W / cach / nhom / s)
            for ng in sorted({r["nguon"] for r in moi_rows if r["nhom"] == nhom}):
                P[(ten, "moi", ng)] = p_thu_muc(pt, W / "moi_t1" / ng)
            print(nhom, ten, "xong")
        pa = best(f"A_{nhom}_yolov8ncls_224_ca_anh")
        if pa.exists():   # ung vien A tren anh moi nguyen (khong tang 1)
            for ng in sorted({r["nguon"] for r in moi_rows if r["nhom"] == nhom}):
                P[("A_ca_anh", "moi_ca_anh", ng)] = p_thu_muc(pa, W / "moi" / ng)
        for nh, tb, ds in TO_HOP:           # ghep model (trung binh xac suat), danh sach CHOT TRUOC khi xem ket qua v5
            if nh == nhom and all(d in models for d in ds):
                for k in [k for k in P if k[0] == ds[0]]:
                    P[(tb, k[1], k[2])] = {f: float(np.mean([P[(d, k[1], k[2])][f] for d in ds])) for f in P[k]
                                           if all(f in P[(d, k[1], k[2])] for d in ds)}
        for (ten, cach, s), d in P.items():
            if cach in ("moi", "moi_ca_anh"):
                for phan in ("test", "val"):    # nguon vuon dung cho v5: phan val (20%) de CHON, phan test (40%) de bao cao
                    if phan == "val" and s not in NGUON_TRAIN_V5:
                        continue
                    ds = [r for r in moi_rows if r["nguon"] == s and (s not in NGUON_TRAIN_V5 or r["phan"] == phan)]
                    tap = s if phan == "test" else s + "__val"
                    y = np.array([r["nhan"] for r in ds])
                    if cach == "moi_ca_anh":
                        rows.append(_hang(nhom, ten, "ca_anh", tap, y, np.array([d.get(r["file"], np.nan) for r in ds], dtype=float)))
                        continue
                    for cach2, f in (("la_lon_nhat", lambda st: d.get(st + "__0.jpg", np.nan)),
                                     (f"max_{KTOP}_la", lambda st: max([d[st + f"__{k}.jpg"] for k in range(KTOP)
                                                                        if st + f"__{k}.jpg" in d], default=np.nan))):
                        p = np.array([f(r["file"][:-4]) for r in ds], dtype=float)
                        rows.append(_hang(nhom, ten, cach2, tap, y, p))
            else:
                ds = ds_anh(nhom, s)
                y = np.array([n for _, n in ds])
                p = np.array([d.get(t, np.nan) for t, _ in ds], dtype=float)
                rows.append(_hang(nhom, ten, cach, s, y, p))
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(KQ / "m2_tang2_lan2_so_sanh.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print("ghi", KQ / "m2_tang2_lan2_so_sanh.csv")


def _hang(nhom, ten, cach, s, y, p):
    ok = ~np.isnan(p)
    nb = int((y == "benh").sum())
    r = dict(nhom=nhom, model=ten, dau_vao=cach, tap=s, n=len(p), khong_thay_la=round(float((~ok).mean()), 4),
             **chi_so(y[ok], p[ok]),
             recall_tinh_ca_khong_thay_la=round(float(((p >= 0.5) & (y == "benh")).sum() / nb), 4) if nb else "")
    if s != "val":
        r.update({f"kt95_{k}": v for k, v in khoang_tin_cay(y[ok], p[ok], n=1000).items()})
    return r


# ---------------------------------------------------------------- hinh cho bao cao Step 3
def hinh():
    """ketqua/m2_candidates_pareto.png (F1 test_field vs do tre PC, co = dung luong) + m2_loi_b2tang_<nhom>.jpg."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import ImageDraw
    with open(KQ / "m2_candidates.csv", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["split"] == "test_field"]
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
    for ax, nhom, ten in zip(axs, NHOM, ("La ca chua", "La dua leo")):
        for r in [r for r in rows if r["nhom"] == nhom]:
            x, y, mb = float(r["tre_pc_p95_ms"]), float(r["macro_f1"]), float(r["dung_luong_mb"] or 0)
            mau = "#2e7d32" if r["ung_vien"].startswith("B") else "#1565c0" if r["ung_vien"].startswith("A") else "#9e9e9e"
            ax.scatter(x, y, s=40 + 25 * mb, c=mau, alpha=0.75, edgecolors="k", linewidths=0.5)
            ax.annotate(f"{r['ung_vien']}\nbao nham {float(r['bao_dong_gia_khoe']):.0%}", (x, y), fontsize=7,
                        xytext=(5, -10), textcoords="offset points")
        ax.axhline(0.90, ls="--", c="#c62828", lw=0.8)
        ax.set(xscale="log", xlabel="Do tre / anh tren PC i9, P95 (ms) - Pi do o Step 4", ylabel="macro-F1 test_field (anh vuon)",
               title=f"{ten}: do chinh xac vs do tre (co cham = dung luong MB)", ylim=(0.3, 1.0))
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(KQ / "m2_candidates_pareto.png", dpi=130)
    print("ghi", KQ / "m2_candidates_pareto.png")
    for nhom in NHOM:   # anh doan sai cua B 2 tang that tren test_field
        f = KQ / "m2_candidates_du_doan" / f"{nhom}_B_2_tang_that.csv"
        with open(f, encoding="utf-8") as fh:
            d = [r for r in csv.DictReader(fh) if r["split"] == "test_field" and r["p_benh"] != ""]
        sai = [r for r in d if (float(r["p_benh"]) >= 0.5) != (r["nhan"] == "benh")]
        sai.sort(key=lambda r: (r["nhan"], -abs(float(r["p_benh"]) - 0.5)))
        S = Image.new("RGB", (6 * 200, ((len(sai[:30]) + 5) // 6) * 220), "white")
        dr = ImageDraw.Draw(S)
        for k, r in enumerate(sai[:30]):
            with Image.open(W / "la_t1" / nhom / "test_field" / r["nhan"] / r["file"]) as im:
                im = im.convert("RGB")
                im.thumbnail((196, 196))
            x, y = (k % 6) * 200, (k // 6) * 220
            S.paste(im, (x + 2, y + 2))
            nhan = "KHOE bi bao benh" if r["nhan"] == "khoe" else "BENH bi bo sot"
            dr.text((x + 4, y + 200), f"{nhan} p={float(r['p_benh']):.2f}", fill=(198, 40, 40) if r["nhan"] == "khoe" else (21, 101, 192))
        S.save(KQ / f"m2_loi_b2tang_{nhom}.jpg", quality=88)
        print("ghi", KQ / f"m2_loi_b2tang_{nhom}.jpg", len(sai), "anh sai")


def ten_benh_moi(pt=CHINH / "tang2b_ten_benh_ca_chua_yolov8ncls_224_v1.pt", hau_to="", nguon=None):
    """Model ten benh tren la lon nhat (tang 1 cat) cua anh benh co ten o nguon moi -> m2_ten_benh_nguon_moi.csv."""
    from ultralytics import YOLO
    m = YOLO(str(pt))
    ds = [r for r in moi_ds() if r["ten_benh"] and (nguon is None or r["nguon"] in nguon) and (W / "moi_t1" / r["nguon"] / "benh" / (r["file"][:-4] + "__0.jpg")).exists()]
    st = Counter()
    for k in range(0, len(ds), 64):
        ch = ds[k:k + 64]
        res = m.predict([str(W / "moi_t1" / r["nguon"] / "benh" / (r["file"][:-4] + "__0.jpg")) for r in ch], imgsz=IMGSZ,
                        device="cpu", verbose=False)
        for r, q in zip(ch, res):
            top = [m.names[i] for i in q.probs.top5[:3]]
            for lop in ("tat_ca", r["ten_benh"]):
                st[(r["nguon"], lop, "n")] += 1
                st[(r["nguon"], lop, "top1")] += top[0] == r["ten_benh"]
                st[(r["nguon"], lop, "top3")] += r["ten_benh"] in top
    out = [dict(nguon=ng, lop=lop, n=st[(ng, lop, "n")], top1=round(st[(ng, lop, "top1")] / st[(ng, lop, "n")], 4),
                top3=round(st[(ng, lop, "top3")] / st[(ng, lop, "n")], 4))
           for ng, lop, c in sorted(st) if c == "n"]
    for r in out:
        print(r)
    with open(KQ / f"m2_ten_benh_nguon_moi{hau_to}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)


# ---------------------------------------------------------------- v4 (25/11, phan B): them Dhaka (anh lab co ten benh) vao TRAIN
TEN_DHAKA_THEM = {"Spider Mites": "nhen_do", "Insect Damage": "con_trung_can", "Cercospora leaf mold": "moc_den_cercospora"}


def tao_v4():
    """la_v4/ca_chua_la: train = la_mix train + la lon nhat (tang 1 cat) cua anh Dhaka; val/test = la tang 1 cat (nhu la_mix).
    ten_benh2/data: ten_benh/data + Dhaka co ten (moi anh thu 7 vao val de lop moi co val). Pakistan KHONG dung -> test sach."""
    dh = [r for r in moi_ds() if r["nguon"] == "cachua_dhaka_lab"]
    st = Counter()

    def lien_ket(src, dst):
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, dst)
        st[str(dst.parent.relative_to(W)).split(os.sep)[0] + " " + dst.parent.parent.name] += dst.exists()
    for split in ("train",) + SPLITS:                  # tang 2: lay lai la_mix
        for f in (W / "la_mix" / "ca_chua_la" / split).rglob("*.jpg"):
            lien_ket(f, W / "la_v4" / "ca_chua_la" / split / f.parent.name / f.name)
    for r in dh:
        src = W / "moi_t1" / r["nguon"] / r["nhan"] / (r["file"][:-4] + "__0.jpg")
        lien_ket(src, W / "la_v4" / "ca_chua_la" / "train" / r["nhan"] / r["file"])
    for split in ("train", "val"):                     # ten benh
        for f in (W / "ten_benh" / "data" / split).rglob("*.jpg"):
            lien_ket(f, W / "ten_benh2" / "data" / split / f.parent.name / f.name)
    for k, r in enumerate(x for x in dh if x["nhan"] == "benh"):
        lop = r["ten_benh"] or TEN_DHAKA_THEM.get(r["lop_goc"])
        if lop:
            src = W / "moi_t1" / r["nguon"] / "benh" / (r["file"][:-4] + "__0.jpg")
            lien_ket(src, W / "ten_benh2" / "data" / ("val" if k % 7 == 0 else "train") / lop / r["file"])
    for k in sorted(st):
        print(f"  {k}: {st[k]}")


def tao_v5():
    """la_v5/ca_chua_la = la_v4 + Pakistan; la_v5/ot_la = ot_la zip chot + An Do. Phan train/val cua nguon vuon moi:
    anh khoe -> moi la tang 1 cat (toi da 5) la 'khoe'; anh benh -> chi la lon nhat la 'benh' (la nho co the khoe)."""
    st = Counter()

    def lk(src, dst):
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, dst)
        st[f"{dst.parts[-4]} {dst.parts[-3]} {dst.parts[-2]}"] += 1
    with zipfile.ZipFile(ZIP) as z:                     # ot_la goc (la lab cat sat + PlantDoc) tu zip chot
        for n in z.namelist():
            if n.startswith("tang2/ot_la/") and n.endswith(".jpg"):
                dst = W / "la_cat" / "ot_la" / "/".join(n.split("/")[2:])
                if not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(z.read(n))
    for split in ("train",) + SPLITS:
        for f in (W / "la_v4" / "ca_chua_la" / split).rglob("*.jpg"):
            lk(f, W / "la_v5" / "ca_chua_la" / split / f.parent.name / f.name)
        for f in (W / "la_cat" / "ot_la" / split).rglob("*.jpg"):
            lk(f, W / "la_v5" / "ot_la" / split / f.parent.name / f.name)
    for r in moi_ds():
        if r["nguon"] not in NGUON_TRAIN_V5 or r["phan"] == "test":
            continue
        d = W / "moi_t1" / r["nguon"] / r["nhan"]
        la = sorted(d.glob(r["file"][:-4] + "__*.jpg")) if r["nhan"] == "khoe" else [d / (r["file"][:-4] + "__0.jpg")]
        for f in la:
            if f.exists():
                lk(f, W / "la_v5" / r["nhom"] / r["phan"] / r["nhan"] / f.name)
    for k in sorted(st):
        print(f"  {k}: {st[k]}")


def vung_v5():
    """Vung 'Khong chac chan' cho model v5 (va v2 de so): chon tren val cu + 20% val anh vuon moi (la lon nhat),
    cham tren test -> ketqua/m2_v5_vung_khong_chac.csv. Ca chua: val khong dat recall 0,90 -> dung khoi diem [0,3; 0,7)."""
    from chon_vung_khong_chac import ba_muc, chon
    out = []
    for nhom, ng, pt in (("ca_chua_la", "cachua_pakistan_vuon", best("tang2_ca_chua_la_yolov8ncls_224_v5vuon_s0")),
                         ("ca_chua_la", "cachua_pakistan_vuon", V2["ca_chua_la"]),
                         ("ot_la", "ot_ando_vuon", best("tang2_ot_la_yolov8ncls_224_v5vuon_s0")), ("ot_la", "ot_ando_vuon", V2["ot_la"])):
        P, Y = {}, {}
        for s in SPLITS:
            if (W / "la_t1" / nhom / s).exists():
                d = p_thu_muc(pt, W / "la_t1" / nhom / s)
                ok = [(t, n) for t, n in ds_anh(nhom, s) if t in d]
                P[s], Y[s] = np.array([d[t] for t, _ in ok]), np.array([n for _, n in ok])
        d = p_thu_muc(pt, W / "moi_t1" / ng)
        for phan in ("val", "test"):
            ds = [r for r in moi_ds() if r["nguon"] == ng and r["phan"] == phan and r["file"][:-4] + "__0.jpg" in d]
            P[f"{ng}_{phan}"] = np.array([d[r["file"][:-4] + "__0.jpg"] for r in ds])
            Y[f"{ng}_{phan}"] = np.array([r["nhan"] for r in ds])
        vk = [k for k in ("val", f"{ng}_val") if k in P]
        lo, hi = chon(np.concatenate([P[k] for k in vk]), np.concatenate([Y[k] for k in vk]))
        for k in P:
            for cach, lo_, hi_ in (("argmax", .5, .5), ("vung_val", lo, hi)):
                b = ba_muc(P[k], Y[k], lo_, hi_)
                out.append(dict(nhom=nhom, model=pt.parts[-3] if pt.stem == "best" else pt.stem, tap=k, cach=cach, lo=lo_, hi=hi_,
                                n=len(Y[k]), bao_dong_gia=b["khoe_Benh"], recall=b["benh_Benh"], khong_chac=b["ti_le_khong_chac"],
                                bo_sot=b["benh_Khoe"]))
    with open(KQ / "m2_v5_vung_khong_chac.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("ghi", KQ / "m2_v5_vung_khong_chac.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("viec", choices=("tao", "cat-t1", "train", "do", "ten-benh", "thay", "mnv3", "tang1-cu", "domain-gap", "moi", "cat-moi", "so-sanh-tang2", "hinh", "ten-benh-moi", "tao-v4", "ten-benh-v2", "tao-v5", "vung-v5"))
    ap.add_argument("--chi", nargs="*", help="chi train cac run nay (ten trong RUNS)")
    a = ap.parse_args()
    {"tao": tao, "cat-t1": cat_t1, "train": lambda: train(a.chi), "do": do, "ten-benh": ten_benh, "thay": thay, "mnv3": mnv3, "tang1-cu": tang1_cu, "domain-gap": domain_gap, "moi": moi, "cat-moi": cat_moi, "so-sanh-tang2": so_sanh_tang2, "hinh": hinh, "ten-benh-moi": ten_benh_moi, "tao-v4": tao_v4, "tao-v5": tao_v5, "vung-v5": vung_v5,
     "ten-benh-v2": lambda: (ten_benh("ten_benh_ca_chua_yolov8ncls_224_v2dhaka", "_v2dhaka"),
                             ten_benh_moi(best("ten_benh_ca_chua_yolov8ncls_224_v2dhaka"), "_v2dhaka", {"cachua_pakistan_vuon"}))}[a.viec]()
