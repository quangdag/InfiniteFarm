"""Kiem tra ro ri "cung cay, khac goc chup" giua train va test cua 2 kho moi (TASKS 25/11 16:35, nhóm).

    python ai/training/kiem_ro_ri.py      -> 30_Step3_MoHinh_Train/ketqua/m2_ro_ri_cung_cay.csv (+ _cap.csv)

Kho Pakistan (ca chua) va An Do (ot) chia 40/20/40 XEN KE theo thu tu anh (moi_ds), nen anh lien nhau (thuong cung 1 cay)
co the roi vao ca train lan test -> so test hoi lac quan. dHash chi bat anh gan nhu y het; o day dung vector dac trung
CNN (YOLOv8n-cls ImageNet goc, CHUA train tren du lieu nhom) de bat ca anh cung cay khac goc.
Vector ImageNet cua moi anh la deu "giong nhau" (cosine tho >= 0,95 voi moi cap) -> TRU VECTOR TRUNG BINH (cua ca 2 kho)
roi moi tinh cosine. Muc nen: anh test so voi anh train cua kho KHAC (chac chan khong cung cay) cao nhat 0,73.
Kiem bang mat 25/11: ot An Do cosine 0,97 / 0,89 / 0,82 deu la CUNG 1 LA chup lech goc (ten file lien nhau);
ca chua Pakistan 0,88 / 0,82 la cung luong, khac la. -> nguong chinh 0,80, in them 0,88 va 0,70.
Cham lai model chinh v5 tren test khi bo cac anh do; ghi ca so goc va so da bo, kem KTC 95%.
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from sua_nhan_cachua import chi_so  # noqa: E402
from ung_vien_step3 import CHINH, KQ, ROOT, W, khoang_tin_cay, moi_ds  # noqa: E402

NGUONG = 0.80                                      # cosine da tru trung binh; >= 0,80 thay cung 1 la (kiem bang mat)
BASE = ROOT / "yolov8n-cls.pt"                     # trong so ImageNet goc cua Ultralytics (khong train tren du lieu nhom)
KHO = {"cachua_pakistan_vuon": "tang2_ca_chua_la_yolov8ncls_224_v5.pt", "ot_ando_vuon": "tang2_ot_la_yolov8ncls_224_v5.pt"}


def vector(m, files):
    v = []
    for k in range(0, len(files), 64):
        v += [e.numpy().reshape(-1) for e in m.embed([str(f) for f in files[k:k + 64]], imgsz=224, device="cpu", verbose=False)]
    return np.array(v, dtype=np.float32)


def chuan(v, mu):
    v = v - mu
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def main():
    from ultralytics import YOLO
    base = YOLO(str(BASE), task="classify")
    ds = moi_ds()
    out, cap = [], []
    anh = lambda r: W / "moi" / r["nguon"] / r["nhan"] / r["file"]  # noqa: E731
    V, R = {}, {}
    for nguon in KHO:
        for phan in ("train", "test"):
            R[nguon, phan] = [r for r in ds if r["nguon"] == nguon and r["phan"] == phan]
            V[nguon, phan] = vector(base, [anh(r) for r in R[nguon, phan]])
    mu = np.concatenate(list(V.values())).mean(0)
    for nguon, f_model in KHO.items():
        tr, te = R[nguon, "train"], R[nguon, "test"]
        khac = [g for g in KHO if g != nguon][0]
        nen = (chuan(V[nguon, "test"], mu) @ chuan(V[khac, "train"], mu).T).max(1)   # muc nen: kho khac
        cos = chuan(V[nguon, "test"], mu) @ chuan(V[nguon, "train"], mu).T
        mx, idx = cos.max(1), cos.argmax(1)
        for r, c, i in zip(te, mx, idx):
            cap.append(dict(nguon=nguon, test=r["file"], nhan_test=r["nhan"], train_gan_nhat=tr[i]["file"],
                            nhan_train=tr[i]["nhan"], cosine=round(float(c), 4)))
        # cham v5 tren la lon nhat do tang 1 cat (giong m2_toi_uu_chinh_xac / Step 3)
        la = [(r, W / "moi_t1" / r["nguon"] / r["nhan"] / (r["file"][:-4] + "__0.jpg")) for r in te]
        co = [(k, r, f) for k, (r, f) in enumerate(la) if f.exists()]
        m = YOLO(str(CHINH / f_model), task="classify")
        p = []
        for k in range(0, len(co), 64):
            p += [float(q.probs.data[0]) for q in m.predict([str(f) for _, _, f in co[k:k + 64]], imgsz=224, device="cpu",
                                                             verbose=False)]
        y, p, c_la = np.array([r["nhan"] for _, r, _ in co]), np.array(p), mx[[k for k, _, _ in co]]
        for nguong in (None, 0.88, NGUONG, 0.70):
            giu = np.ones(len(y), bool) if nguong is None else c_la < nguong
            d = dict(nguon=nguon, model=f_model, tap="test 40%", bo_anh_co_train_cosine_ge=nguong or "",
                     cosine_nen_kho_khac_max=round(float(nen.max()), 3),
                     n_anh_test_co_la=len(y), n_bi_bo=int((~giu).sum()), ti_le_bi_bo=round(float((~giu).mean()), 3),
                     **chi_so(y[giu], p[giu]))
            d.update({"kt95_" + k: v for k, v in khoang_tin_cay(y[giu], p[giu]).items()})
            out.append(d)
            print(d, flush=True)
    KQ.mkdir(parents=True, exist_ok=True)
    for ten, rows in (("m2_ro_ri_cung_cay.csv", out), ("m2_ro_ri_cung_cay_cap.csv", cap)):
        with open(KQ / ten, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    print("ghi", KQ / "m2_ro_ri_cung_cay.csv")


if __name__ == "__main__":
    main()
