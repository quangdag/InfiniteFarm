"""Step 4 (25/11): Optimization Experiment Matrix cho model chinh (HANDOFF 4.4 + TASKS ban 4.2: PTQ INT8, Pruning, KD).

    python ai/training/toi_uu_step4.py xuat        # NCNN FP32/FP16 + ONNX FP32 + ONNX INT8 (PTQ) -> .build/m5_toiuu/<model>/
    python ai/training/toi_uu_step4.py tia         # Pruning 30% / 50% bo loc tang 2 ca chua v5 + fine-tune (CPU)
    python ai/training/toi_uu_step4.py kd          # Knowledge Distillation: thay = to hop v5 + MobileNetV3, tro = YOLOv8n-cls (tu v5)
    python ai/training/toi_uu_step4.py chinh-xac   # do chinh xac moi cau hinh BANG RUNTIME TREN PI (NCNN / ONNX Runtime) tren PC
                                                  # -> 40_Step4_ToiUu_ChoEdge/ketqua/m2_toi_uu_chinh_xac.csv
Do tre / RAM / nhiet / FPS tren Pi: ai/training/pi_step4.py (make deploy4 bench4).
Model goc: 30_Step3_MoHinh_Train/m2_model_chinh/ (tang 1 v2 512, tang 2 ca chua v5 224). Du lieu do: .build/m4_uv (Step 3).
Chon cau hinh / epoch CHI theo val; test (test_field, test_lab, 40% Pakistan) chi de bao cao.
"""
import argparse
import copy
import csv
import shutil
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from sua_nhan_cachua import chi_so  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CHINH = ROOT / "30_Step3_MoHinh_Train" / "m2_model_chinh"
T1 = CHINH / "tang1_la_yolov8n_512_v2.pt"
T2 = CHINH / "tang2_ca_chua_la_yolov8ncls_224_v5.pt"
MNV3 = ROOT / ".build" / "m2_local" / "runs" / "tang2_ca_chua_la_mnv3s_224_v2" / "best.pt"
W = ROOT / ".build" / "m4_uv"                     # du lieu Step 3
B = ROOT / ".build" / "m5_toiuu"
KQ = ROOT / "40_Step4_ToiUu_ChoEdge" / "ketqua"
ZIP = ROOT / ".build" / "colab" / "EdgeAI_M2_data.zip"
DATA2 = W / "la_v5" / "ca_chua_la"                # train/val cua v5 (val co 20% Pakistan)
N_HIEU_CHUAN = 200                                # so anh val de hieu chuan INT8


def model_ds():
    """ten -> (file .pt, imgsz, task). Tia/KD chi co khi da chay lenh tia/kd."""
    d = {"tang1_v2": (T1, 512, "detect"), "tang2_cachua_v5": (T2, 224, "classify")}
    for ten in ("tang2_cachua_v5_tia30", "tang2_cachua_v5_tia50", "tang2_cachua_v5_kd"):
        p = B / "runs" / ten / "best.pt"
        if p.exists():
            d[ten] = (p, 224, "classify")
    return d


# Cac model chinh con lai (cung kien truc YOLOv8n-cls 224): chi xuat cau hinh da chon (NCNN FP16) + do do tre tren Pi.
# Do chinh xac cua chung da co o Step 3 (FP16 giu nguyen do chinh xac: da kiem tren ca chua, m2_toi_uu_chinh_xac.csv).
MODEL_PHU = {"tang2_ot_v5": "tang2_ot_la_yolov8ncls_224_v5.pt", "tang2_dualeo_la_v2": "tang2_dua_leo_la_yolov8ncls_224_v2.pt",
             "tang2_dualeo_qua_v2": "tang2_dua_leo_qua_yolov8ncls_224_v2.pt",
             "tang2b_ten_benh_v1": "tang2b_ten_benh_ca_chua_yolov8ncls_224_v1.pt"}


def xuat_phu():
    from ultralytics import YOLO
    for ten, f in MODEL_PHU.items():
        d = B / ten
        d.mkdir(parents=True, exist_ok=True)
        src = d / "goc.pt"
        shutil.copyfile(CHINH / f, src)
        if not (d / "fp16_ncnn_model").exists():
            out = Path(YOLO(str(src), task="classify").export(format="ncnn", half=True, imgsz=224, device="cpu"))
            shutil.move(str(out), d / "fp16_ncnn_model")
        print(ten, round((d / "fp16_ncnn_model" / "model.ncnn.bin").stat().st_size / 1e6, 3), "MB")


# ---------------------------------------------------------------- xuat + PTQ INT8
def anh_hieu_chuan(task):
    """200 anh val (khong dung test): tang 1 lay tu zip tang1_la/images/val, tang 2 lay tu la_v5 val."""
    d = B / f"hieu_chuan_{task}"
    if not d.exists():
        d.mkdir(parents=True)
        if task == "detect":
            with zipfile.ZipFile(ZIP) as z:
                ns = sorted(n for n in z.namelist() if n.startswith("tang1_la/images/val/") and n.endswith(".jpg"))
                for n in ns[::max(1, len(ns) // N_HIEU_CHUAN)][:N_HIEU_CHUAN]:
                    (d / Path(n).name).write_bytes(z.read(n))
        else:
            fs = sorted((DATA2 / "val").rglob("*.jpg"))
            for f in fs[::max(1, len(fs) // N_HIEU_CHUAN)][:N_HIEU_CHUAN]:
                shutil.copyfile(f, d / f.name)
    return sorted(d.glob("*.jpg"))


def tien_xu_ly(files, imgsz, task):
    """Giong het Ultralytics: phan lop = Resize canh ngan + CenterCrop; tim la = LetterBox vuong. -> NCHW float32 0..1."""
    from PIL import Image
    if task == "classify":
        from ultralytics.data.augment import classify_transforms
        tf = classify_transforms(imgsz)
        return [tf(Image.open(f).convert("RGB")).numpy()[None] for f in files]
    import cv2
    from ultralytics.data.augment import LetterBox
    lb = LetterBox((imgsz, imgsz), auto=False)
    return [np.ascontiguousarray(lb(image=cv2.imread(str(f)))[..., ::-1].transpose(2, 0, 1))[None].astype(np.float32) / 255
            for f in files]


def int8(onnx_fp32, onnx_int8, files, imgsz, task):
    """PTQ tinh (ONNX Runtime): QDQ, trong so INT8 theo kenh, kich hoat UINT8, hieu chuan MinMax tren anh val."""
    import onnx
    from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static
    from onnxruntime.quantization.shape_inference import quant_pre_process

    class Doc(CalibrationDataReader):
        def __init__(self):
            name = onnx.load(str(onnx_fp32)).graph.input[0].name
            self.it = iter([{name: x} for x in tien_xu_ly(files, imgsz, task)])

        def get_next(self):
            return next(self.it, None)
    pre = onnx_int8.with_suffix(".pre.onnx")
    quant_pre_process(str(onnx_fp32), str(pre))
    # Tim la: chi luong tu hoa Conv. Neu luong tu ca dau ra (Concat toa do 0..512 + diem 0..1 chung 1 thang INT8)
    # thi diem bi lam tron ve 0 -> khong ra la nao (da gap 25/11: 0 la / 20 anh).
    kw = dict(op_types_to_quantize=["Conv"]) if task == "detect" else {}
    quantize_static(str(pre), str(onnx_int8), Doc(), quant_format=QuantFormat.QDQ, per_channel=True,
                    weight_type=QuantType.QInt8, activation_type=QuantType.QUInt8, **kw)
    pre.unlink()
    m8, m32 = onnx.load(str(onnx_int8)), onnx.load(str(onnx_fp32))   # chep metadata (ten lop, imgsz) cho Ultralytics doc lai
    del m8.metadata_props[:]
    m8.metadata_props.extend(m32.metadata_props)
    onnx.save(m8, str(onnx_int8))


def xuat():
    from ultralytics import YOLO
    log = []
    for ten, (pt, sz, task) in model_ds().items():
        d = B / ten
        d.mkdir(parents=True, exist_ok=True)
        src = d / "goc.pt"
        shutil.copyfile(pt, src)                            # export ghi canh file .pt -> lam tren ban sao
        for cau_hinh, kw in (("fp32_ncnn_model", dict(format="ncnn", half=False)),
                             ("fp16_ncnn_model", dict(format="ncnn", half=True)),
                             ("fp32.onnx", dict(format="onnx", simplify=True))):
            dst = d / cau_hinh
            if dst.exists():
                continue
            out = Path(YOLO(str(src), task=task).export(imgsz=sz, device="cpu", **kw))
            shutil.move(str(out), dst)
        if not (d / "int8.onnx").exists():
            int8(d / "fp32.onnx", d / "int8.onnx", anh_hieu_chuan(task), sz, task)
        for f in [src, d / "fp32_ncnn_model" / "model.ncnn.bin", d / "fp16_ncnn_model" / "model.ncnn.bin",
                  d / "fp32.onnx", d / "int8.onnx"]:
            log.append(dict(model=ten, file=f.relative_to(B).as_posix(), mb=round(f.stat().st_size / 1e6, 3)))
            print(log[-1])
    KQ.mkdir(parents=True, exist_ok=True)
    with open(KQ / "m2_toi_uu_dung_luong.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(log[0]))
        w.writeheader()
        w.writerows(log)


# ---------------------------------------------------------------- vong train chung (tia + KD), CPU
def bo_du_lieu(split, train):
    import torchvision.transforms as T
    from torchvision.datasets import ImageFolder
    from ultralytics.data.augment import classify_transforms
    tf = T.Compose([T.RandomResizedCrop(224, scale=(0.5, 1.0)), T.RandomHorizontalFlip(), T.RandomVerticalFlip(),
                    T.ColorJitter(0.3, 0.3, 0.3, 0.02), T.ToTensor()]) if train else classify_transforms(224)
    ds = ImageFolder(str(DATA2 / split), tf)
    assert ds.classes == ["benh", "khoe"], ds.classes      # 0 = benh, giong names cua model YOLO
    return ds


def f1_val(model, dl):
    import torch
    model.eval()
    p, y = [], []
    with torch.no_grad():
        for x, t in dl:
            p.append(model(x)[0][:, 0])                     # eval tra (xac suat, logits) -> xac suat benh
            y.append(t)
    p, y = torch.cat(p).numpy(), torch.cat(y).numpy()
    return chi_so(np.where(y == 0, "benh", "khoe"), p)


def train_vong(model, ten, epochs=15, lr=2e-4, thay=None, T=2.0, alpha=0.5):
    """Fine-tune model phan lop YOLO (nn.Module) tren la_v5; thay(x) -> xac suat thay (B, 2) thi them loss KD.
    Chon epoch theo macro-F1 val. Luu .build/m5_toiuu/runs/<ten>/best.pt dang Ultralytics doc duoc."""
    import torch
    import torch.nn.functional as F
    run = B / "runs" / ten
    run.mkdir(parents=True, exist_ok=True)
    dl_tr = torch.utils.data.DataLoader(bo_du_lieu("train", True), batch_size=64, shuffle=True, num_workers=0,
                                        generator=torch.Generator().manual_seed(0))
    dl_va = torch.utils.data.DataLoader(bo_du_lieu("val", False), batch_size=64, num_workers=0)
    for p in model.parameters():
        p.requires_grad_(True)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=5e-4)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    tot, nhat_ky = None, []
    t0 = time.time()
    for ep in range(epochs):
        model.train()
        tong = 0.0
        for x, t in dl_tr:
            z = model(x)                                    # train: logits
            loss = F.cross_entropy(z, t)
            if thay is not None:
                with torch.no_grad():
                    q = thay(x, T)
                loss = alpha * loss + (1 - alpha) * T * T * F.kl_div(F.log_softmax(z / T, 1), q, reduction="batchmean")
            opt.zero_grad()
            loss.backward()
            opt.step()
            tong += float(loss) * len(t)
        sch.step()
        c = f1_val(model, dl_va)
        nhat_ky.append(dict(epoch=ep + 1, loss=round(tong / len(dl_tr.dataset), 4), giay=round(time.time() - t0), **c))
        print(ten, nhat_ky[-1], flush=True)
        if tot is None or c["macro_f1"] > tot:
            tot = c["macro_f1"]
            torch.save({"model": copy.deepcopy(model).eval(), "train_args": {"task": "classify", "imgsz": 224},
                        "date": time.strftime("%Y-%m-%d %H:%M"), "epoch": ep + 1, "val": c}, run / "best.pt")
    with open(run / "log.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(nhat_ky[0]))
        w.writeheader()
        w.writerows(nhat_ky)


def nap_yolo_module(pt):
    from ultralytics import YOLO
    m = YOLO(str(pt)).model.float()
    return m


def tia():
    """Pruning co cau truc: cat 30% / 50% bo loc (do lon L2 theo nhom phu thuoc, torch-pruning), giu lop Linear cuoi,
    roi fine-tune 15 epoch. So tham so / GFLOPs truoc-sau ghi vao log."""
    import torch
    import torch_pruning as tp
    from c2f_v2 import thay_c2f
    for ti_le in (0.3, 0.5):
        ten = f"tang2_cachua_v5_tia{int(ti_le * 100)}"
        if (B / "runs" / ten / "best.pt").exists():
            print(ten, "da co -> bo qua")
            continue
        m = nap_yolo_module(T2)
        x = torch.rand(1, 3, 224, 224)
        m.eval()
        y0 = m(x)[0]
        print("thay C2f:", thay_c2f(m))
        assert torch.allclose(m(x)[0], y0, atol=1e-5), "C2f_v2 khong cho ket qua giong C2f"
        head = m.model[-1]
        head.export = True                                  # eval tra 1 tensor de torch-pruning lan theo do thi
        macs0, n0 = tp.utils.count_ops_and_params(m, x)
        pr = tp.pruner.MetaPruner(m, x, importance=tp.importance.GroupMagnitudeImportance(p=2), pruning_ratio=ti_le,
                                  ignored_layers=[head.linear], round_to=8)
        pr.step()
        macs1, n1 = tp.utils.count_ops_and_params(m, x)
        head.export = False
        print(ten, f"tham so {n0} -> {n1}, GMACs {macs0 / 1e9:.3f} -> {macs1 / 1e9:.3f}")
        (B / "runs" / ten).mkdir(parents=True, exist_ok=True)
        (B / "runs" / ten / "cat.txt").write_text(f"tham_so {n0} {n1}\nGMACs {macs0 / 1e9:.4f} {macs1 / 1e9:.4f}\n")
        train_vong(m, ten, epochs=15, lr=3e-4)


def kd():
    """KD: thay = trung binh xac suat (nhiet do T) cua v5 YOLO + MobileNetV3-Small v2 (to hop diem val cao nhat Step 3);
    tro = YOLOv8n-cls khoi tao tu v5, 12 epoch, alpha 0,5, T 2."""
    import torch
    from train_cls_torch import MEAN, STD, tao_mnv3s
    ten = "tang2_cachua_v5_kd"
    if (B / "runs" / ten / "best.pt").exists():
        print(ten, "da co -> bo qua")
        return
    ty = nap_yolo_module(T2).eval()
    ck = torch.load(MNV3, map_location="cpu", weights_only=False)
    tm = tao_mnv3s(pretrained=False)
    tm.load_state_dict(ck["model"])
    tm.eval()
    mean, std = torch.tensor(MEAN)[:, None, None], torch.tensor(STD)[:, None, None]

    def thay(x, T):
        z1 = ty(x)[1]                                       # logits YOLO (0 = benh)
        z2 = tm((x - mean) / std)                           # logits MobileNetV3 (LOP = benh, khoe)
        return (torch.softmax(z1 / T, 1) + torch.softmax(z2 / T, 1)) / 2
    train_vong(nap_yolo_module(T2), ten, epochs=12, lr=1e-4, thay=thay)


# ---------------------------------------------------------------- do chinh xac bang runtime cua Pi
def tap_tang2():
    """{ten tap: [(file, nhan)]}: la tang 1 cat (2 tang that) cua val/test cu + la lon nhat Pakistan (val 20%, test 40%)."""
    from ung_vien_step3 import ds_anh, moi_ds
    t = {s: [(W / "la_t1" / "ca_chua_la" / s / n / f, n) for f, n in ds_anh("ca_chua_la", s)
             if (W / "la_t1" / "ca_chua_la" / s / n / f).exists()] for s in ("val", "test_field", "test_lab")}
    for phan in ("val", "test"):
        t[f"pakistan_{phan}"] = [(W / "moi_t1" / r["nguon"] / r["nhan"] / (r["file"][:-4] + "__0.jpg"), r["nhan"])
                                 for r in moi_ds() if r["nguon"] == "cachua_pakistan_vuon" and r["phan"] == phan
                                 and (W / "moi_t1" / r["nguon"] / r["nhan"] / (r["file"][:-4] + "__0.jpg")).exists()]
    return t


def chinh_xac():
    from ultralytics import YOLO
    out = []
    taps = tap_tang2()
    for ten, (pt, sz, task) in model_ds().items():
        d = B / ten
        for cau_hinh in ("pytorch", "fp32_ncnn_model", "fp16_ncnn_model", "fp32.onnx", "int8.onnx"):
            f = d / "goc.pt" if cau_hinh == "pytorch" else d / cau_hinh
            if not f.exists():
                continue
            m = YOLO(str(f), task=task)
            if task == "detect":                            # tang 1: mAP tren test tang 1 (Step 3, 445 anh)
                r = m.val(data=str(W / "tang1" / "tat_ca" / "data.yaml"), split="test", imgsz=sz, batch=1, device="cpu",
                          single_cls=True, plots=False, verbose=False, project=str(B / "val"), name=f"{ten}_{cau_hinh}",
                          exist_ok=True)
                out.append(dict(model=ten, cau_hinh=cau_hinh, tap="test_tang1", n=445, mAP50=round(float(r.box.map50), 4),
                                mAP50_95=round(float(r.box.map), 4)))
                print(out[-1], flush=True)
                continue
            for tap, ds in taps.items():
                p = []
                for k in range(0, len(ds), 32):
                    res = m.predict([str(f_) for f_, _ in ds[k:k + 32]], imgsz=sz, device="cpu", verbose=False)
                    p += [float(r.probs.data[0]) for r in res]   # lop 0 = benh
                c = chi_so(np.array([n for _, n in ds]), np.array(p))
                out.append(dict(model=ten, cau_hinh=cau_hinh, tap=tap, n=len(ds), **c))
                print(out[-1], flush=True)
    keys = list(dict.fromkeys(k for r in out for k in r))
    KQ.mkdir(parents=True, exist_ok=True)
    with open(KQ / "m2_toi_uu_chinh_xac.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(out)
    print("ghi", KQ / "m2_toi_uu_chinh_xac.csv")


# ---------------------------------------------------------------- goi chep len Pi + kiem tra tien xu ly cua script Pi
DINH_DANG = {"ncnn_fp32": "fp32_ncnn_model", "ncnn_fp16": "fp16_ncnn_model", "onnx_fp32": "fp32.onnx", "onnx_int8": "int8.onnx"}
N_ANH_PI = 50                                     # anh mau tren Pi (do tre khong phu thuoc nhan)
CANH_DAI_CA_ANH = 1280                            # anh ca cay thu nho canh dai 1280 px (gan anh camera Pi), giong nhau moi cau hinh


def goi_pi():
    """.build/m5_toiuu/pi_goi/: pi_step4.py + cau_hinh.csv + models/ + anh_ca/ (50 anh ca cay Pakistan test) +
    anh_la/ (50 la lon nhat tang 1 cat). Chi them cau hinh co file. make deploy4 chep thu muc nay len ~/smartfarm/step4."""
    import cv2
    from ung_vien_step3 import moi_ds
    g = B / "pi_goi"
    (g / "models").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).parent / "pi_step4.py", g / "pi_step4.py")
    rows, mds = [], model_ds()
    for ten, (_, sz, task) in mds.items():
        for dd, f in DINH_DANG.items():
            src = B / ten / f
            if not src.exists():
                continue
            dst = g / "models" / ten / f
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                if src.is_dir():
                    shutil.copytree(src, dst)
                else:
                    shutil.copyfile(src, dst)
            ngan = "t1" if task == "detect" else "t2_" + ten.replace("tang2_cachua_", "")
            rows.append(dict(ten=f"{ngan}_{dd}", loai="don", task=task, model=f"models/{ten}/{f}", imgsz=sz,
                             model2="", imgsz2="", so_la="", anh="anh_ca" if task == "detect" else "anh_la"))
    for ten in MODEL_PHU:                               # model chinh con lai: chi NCNN FP16, do tren la cat (do tre)
        src, dst = B / ten / "fp16_ncnn_model", g / "models" / ten / "fp16_ncnn_model"
        if src.exists():
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(src, dst)
            rows.append(dict(ten=f"{ten}_ncnn_fp16", loai="don", task="classify", model=f"models/{ten}/fp16_ncnn_model",
                             imgsz=224, model2="", imgsz2="", so_la="", anh="anh_la"))
    for dd, f in DINH_DANG.items():                     # chuoi 2 tang that: tang 1 + tang 2 v5 cung dinh dang
        if (g / "models" / "tang1_v2" / f).exists() and (g / "models" / "tang2_cachua_v5" / f).exists():
            for k in (1, 5):
                rows.append(dict(ten=f"chuoi_{dd}_{k}la", loai="chuoi", task="detect", model=f"models/tang1_v2/{f}",
                                 imgsz=512, model2=f"models/tang2_cachua_v5/{f}", imgsz2=224, so_la=k, anh="anh_ca"))
    with open(g / "cau_hinh.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ds = [r for r in moi_ds() if r["nguon"] == "cachua_pakistan_vuon" and r["phan"] == "test"]
    ds = ds[::max(1, len(ds) // N_ANH_PI)][:N_ANH_PI]
    for sub in ("anh_ca", "anh_la"):
        (g / sub).mkdir(exist_ok=True)
    for k, r in enumerate(ds):
        im = cv2.imread(str(W / "moi" / r["nguon"] / r["nhan"] / r["file"]))
        s = CANH_DAI_CA_ANH / max(im.shape[:2])
        if s < 1:
            im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(g / "anh_ca" / f"{k:03d}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 90])
        la = W / "moi_t1" / r["nguon"] / r["nhan"] / (r["file"][:-4] + "__0.jpg")
        if la.exists():
            shutil.copyfile(la, g / "anh_la" / f"{k:03d}.jpg")
    print(len(rows), "cau hinh;", len(list((g / "anh_ca").glob("*.jpg"))), "anh ca cay;",
          len(list((g / "anh_la").glob("*.jpg"))), "la ->", g)


def kiem_pi():
    """Script Pi (cv2, khong torch) phai cho cung ket qua voi Ultralytics: so xac suat benh (tang 2) va so la (tang 1)
    tren anh mau cua goi Pi, chay ngay tren PC bang ONNX FP32."""
    from ultralytics import YOLO
    from pi_step4 import Model
    import cv2
    g = B / "pi_goi"
    la = sorted((g / "anh_la").glob("*.jpg"))
    pm = Model(B / "tang2_cachua_v5" / "fp32.onnx", "classify", 224, 4)
    um = YOLO(str(B / "tang2_cachua_v5" / "fp32.onnx"), task="classify")
    p1 = np.array([pm(cv2.imread(str(f))) for f in la])
    p2 = np.array([float(r.probs.data[0]) for r in um.predict([str(f) for f in la], imgsz=224, device="cpu", verbose=False)])
    d = np.abs(p1 - p2)
    print(f"tang 2: {len(la)} la, lech xac suat TB {d.mean():.4f}, max {d.max():.4f}, "
          f"doi nhan (nguong 0,5) {int(((p1 >= .5) != (p2 >= .5)).sum())}")
    ca = sorted((g / "anh_ca").glob("*.jpg"))
    pm = Model(B / "tang1_v2" / "fp32.onnx", "detect", 512, 4)
    um = YOLO(str(B / "tang1_v2" / "fp32.onnx"), task="detect")
    n1 = np.array([len(pm(cv2.imread(str(f)))) for f in ca])
    n2 = np.array([len(r.boxes) for r in um.predict([str(f) for f in ca], imgsz=512, device="cpu", verbose=False)])
    print(f"tang 1: {len(ca)} anh, so la script Pi {n1.sum()} vs Ultralytics {n2.sum()}, anh lech so la {int((n1 != n2).sum())}")


# ---------------------------------------------------------------- bang tong hop Optimization Experiment Matrix
KPI_P95_MS, KPI_RAM_MB = 1000, 1024               # HANDOFF: P95 <= 1 s / anh, RAM <= 1 GB


def doc(f):
    with open(f, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def tong_hop():
    """m2_optimization.csv = dung luong + tham so/GFLOPs + do chinh xac (PC, runtime cua Pi) + do tre/RAM/FPS do tren Pi.
    1 dong / (model, dinh dang); them cac dong chuoi 2 tang (chi co so Pi)."""
    from ultralytics import YOLO
    from ultralytics.utils.torch_utils import get_flops, get_num_params
    dl = {(r["model"], Path(r["file"].replace("\\", "/")).parts[1]): float(r["mb"]) for r in doc(KQ / "m2_toi_uu_dung_luong.csv")}
    cx = {}
    for r in doc(KQ / "m2_toi_uu_chinh_xac.csv"):
        cx.setdefault((r["model"], r["cau_hinh"]), {})[r["tap"]] = r
    pi = {r["ten"]: r for r in doc(KQ / "m2_toi_uu_pi.csv")} if (KQ / "m2_toi_uu_pi.csv").exists() else {}
    rows = []
    for ten, (_, sz, task) in model_ds().items():
        nn_ = YOLO(str(B / ten / "goc.pt"), task=task).model
        n_p, gflops = get_num_params(nn_), get_flops(nn_, sz)
        ngan = "t1" if task == "detect" else "t2_" + ten.replace("tang2_cachua_", "")
        for dd, f in [("pytorch_fp32", "goc.pt")] + list(DINH_DANG.items()):
            cau_hinh = "pytorch" if f == "goc.pt" else f
            r = dict(model=ten, dinh_dang=dd, mb=dl.get((ten, f)), tham_so=n_p, gflops=round(gflops, 3))
            c = cx.get((ten, cau_hinh), {})
            if task == "detect":
                t = c.get("test_tang1", {})
                r.update(t1_test_mAP50=t.get("mAP50"), t1_test_mAP50_95=t.get("mAP50_95"))
            else:
                for tap, ngan_tap in (("val", "val"), ("pakistan_val", "pak_val"), ("pakistan_test", "pak_test"),
                                      ("test_field", "test_field"), ("test_lab", "test_lab")):
                    t = c.get(tap, {})
                    r[f"{ngan_tap}_f1"] = t.get("macro_f1")
                    r[f"{ngan_tap}_bao_nham"] = t.get("bao_dong_gia_khoe")
                    r[f"{ngan_tap}_recall"] = t.get("recall_benh")
            p = pi.get(f"{ngan}_{dd}", {})
            r.update(pi_p50_ms=p.get("p50_ms"), pi_p95_ms=p.get("p95_ms"), pi_fps=p.get("fps"), pi_ram_dinh_mb=p.get("ram_dinh_mb"))
            rows.append(r)
    for ten in MODEL_PHU:
        p = pi.get(f"{ten}_ncnn_fp16")
        if p:
            rows.append(dict(model=ten, dinh_dang="ncnn_fp16", mb=round((B / ten / "fp16_ncnn_model" / "model.ncnn.bin")
                                                                       .stat().st_size / 1e6, 3),
                             pi_p50_ms=p["p50_ms"], pi_p95_ms=p["p95_ms"], pi_fps=p["fps"], pi_ram_dinh_mb=p["ram_dinh_mb"]))
    for ten, p in pi.items():
        if p["loai"] == "chuoi":
            rows.append(dict(model=ten, dinh_dang=ten[len("chuoi_"):], pi_p50_ms=p["p50_ms"],
                             pi_p95_ms=p["p95_ms"], pi_fps=p["fps"], pi_ram_dinh_mb=p["ram_dinh_mb"]))
    for r in rows:
        if r.get("pi_p95_ms"):
            r["dat_kpi_pi"] = int(float(r["pi_p95_ms"]) <= KPI_P95_MS and float(r["pi_ram_dinh_mb"]) <= KPI_RAM_MB)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(KQ / "m2_optimization.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "dong ->", KQ / "m2_optimization.csv")
    if pi:
        dien_step3(pi)


def dien_step3(pi):
    """Dien cot tre_pi_p95_ms cua bang ung vien Step 3 bang so do Pi (NCNN FP32, cung kien truc YOLOv8n / YOLOv8n-cls)."""
    f = ROOT / "30_Step3_MoHinh_Train" / "ketqua" / "m2_candidates.csv"
    rows = doc(f)
    c1, c5, t2 = pi["chuoi_ncnn_fp32_1la"], pi["chuoi_ncnn_fp32_5la"], pi["t2_v5_ncnn_fp32"]
    for r in rows:
        u = r["ung_vien"]
        if u == "B_2_tang_that":
            r["tre_pi_p95_ms"] = f"{c1['p95_ms']} (1 la; 5 la {c5['p95_ms']}; NCNN FP32, Step 4)"
        elif u == "A_ca_anh":
            r["tre_pi_p95_ms"] = f"~{t2['p95_ms']} (cung kien truc YOLOv8n-cls 224, do tren la cat; Step 4)"
        elif u.startswith("B_khung_dung"):
            r["tre_pi_p95_ms"] = "khong ap dung (khung dung chi co khi gan nhan)"
        elif r["tre_pi_p95_ms"] == "(Step 4)":
            r["tre_pi_p95_ms"] = "khong do (khong trien khai)"
    with open(f, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")     # file goc xuong dong kieu LF
        w.writeheader()
        w.writerows(rows)
    print("dien tre_pi_p95_ms ->", f)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("viec", choices=("xuat", "xuat-phu", "tia", "kd", "chinh-xac", "goi-pi", "kiem-pi", "tong-hop"))
    a = ap.parse_args()
    {"xuat": xuat, "xuat-phu": xuat_phu, "tia": tia, "kd": kd, "chinh-xac": chinh_xac, "goi-pi": goi_pi, "kiem-pi": kiem_pi,
     "tong-hop": tong_hop}[a.viec]()
