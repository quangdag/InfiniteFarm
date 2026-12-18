"""Ung vien 2 cho tang 2: MobileNetV3-Small (torchvision, da hoc ImageNet) phan lop Khoe/Benh.

build_colab_notebook.py chep NGUYEN file nay vao 1 o cua colab_train.ipynb (mot nguon code duy nhat), nen file chi
dung torch/torchvision/PIL/numpy, khong import file khac cua repo, khong co khoi __main__.
Chay tren may (CPU): make train-mnv3  (chay notebook dang script, bo qua YOLO).

Du lieu: <data_dir>/{train,val,test_field,test_lab}/{benh,khoe}/*.jpg (thu muc tang2/<cay>_<bo_phan> trong zip M2).
Chi hoc tren train; chon epoch theo macro-F1 tren val (nguong 0,5, hoa -> val loss thap hon); test chi dung de cham.
run_dir: best.pt (trong so + cach tien xu ly), last.pt (train tiep khi Colab bi ngat), log.csv, .xong
"""
import csv
import os
import time

import numpy as np
import torch
from PIL import Image
from torch import nn
from torchvision import models, transforms

LOP = ("benh", "khoe")                                     # chi so 0 = benh, 1 = khoe (giong thu tu thu muc)
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)   # chuan hoa ImageNet


def ds_files(d):
    """[(duong dan anh, chi so lop)] cua 1 tap, thu tu benh roi khoe, ten file sap xep (giong du_doan() cua YOLO)."""
    return [(os.path.join(d, lab, f), i) for i, lab in enumerate(LOP) if os.path.isdir(os.path.join(d, lab))
            for f in sorted(os.listdir(os.path.join(d, lab))) if f.lower().endswith(".jpg")]


class AnhLa(torch.utils.data.Dataset):
    def __init__(self, files, tf):
        self.files, self.tf = files, tf

    def __len__(self):
        return len(self.files)

    def __getitem__(self, k):
        p, y = self.files[k]
        with Image.open(p) as im:
            return self.tf(im.convert("RGB")), y


def tf_eval(imgsz):
    """Tien xu ly luc du doan (tren Pi phai lam y het): canh ngan -> imgsz, cat giua imgsz x imgsz, chuan hoa ImageNet."""
    return transforms.Compose([transforms.Resize(imgsz), transforms.CenterCrop(imgsz), transforms.ToTensor(),
                               transforms.Normalize(MEAN, STD)])


def tf_train(imgsz):
    return transforms.Compose([
        transforms.RandomResizedCrop(imgsz, scale=(0.5, 1.0)),
        transforms.RandomHorizontalFlip(), transforms.RandomVerticalFlip(),
        transforms.ColorJitter(0.3, 0.3, 0.2, 0.02),   # hue rat nho: mau vang/nau cua la la dau hieu benh
        transforms.ToTensor(), transforms.Normalize(MEAN, STD)])


def tao_mnv3s(pretrained=True):
    m = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None)
    m.classifier[3] = nn.Linear(m.classifier[3].in_features, len(LOP))
    return m


def _xac_suat_benh(model, dl, device, loss_fn=None):
    """-> (p_benh numpy, nhan that numpy, loss trung binh hoac None)."""
    model.eval()
    ps, ys, tong = [], [], 0.0
    with torch.no_grad():
        for x, y in dl:
            out = model(x.to(device))
            if loss_fn is not None:
                tong += loss_fn(out, y.to(device)).item() * len(y)
            ps.append(torch.softmax(out, 1)[:, 0].cpu())
            ys.append(y)
    y = torch.cat(ys).numpy()
    return torch.cat(ps).numpy(), y, (tong / max(len(y), 1) if loss_fn is not None else None)


def _chi_so_val(p, y):
    yhat = np.where(p >= 0.5, 0, 1)

    def f1(c):
        tp = ((yhat == c) & (y == c)).sum()
        pr, rc = tp / max((yhat == c).sum(), 1), tp / max((y == c).sum(), 1)
        return 0.0 if pr + rc == 0 else 2 * pr * rc / (pr + rc)
    return dict(val_f1=round(float((f1(0) + f1(1)) / 2), 4),
                val_recall_benh=round(float(((yhat == 0) & (y == 0)).sum() / max((y == 0).sum(), 1)), 4),
                val_bao_dong_gia=round(float(((yhat == 0) & (y == 1)).sum() / max((y == 1).sum(), 1)), 4))


def train_torch(data_dir, run_dir, imgsz=224, epochs=40, batch=64, patience=10, lr=5e-4, device="cpu",
                quick=False, workers=None, log=print):
    """Train MobileNetV3-Small cho 1 (cay, bo phan). -> (duong dan best.pt, so giay train; None neu da xong tu truoc)."""
    best_p, last_p, xong = (os.path.join(run_dir, f) for f in ("best.pt", "last.pt", ".xong"))
    if os.path.exists(xong) and os.path.exists(best_p):
        log(f"[{os.path.basename(run_dir)}] da train xong truoc do -> bo qua ({best_p})")
        return best_p, None
    os.makedirs(run_dir, exist_ok=True)
    torch.manual_seed(0)
    if workers is None:
        workers = 0 if os.name == "nt" else 2   # Windows: tien trinh con chay lai ca script -> khong dung worker
    tr = ds_files(os.path.join(data_dir, "train"))
    va = ds_files(os.path.join(data_dir, "val"))
    assert tr and va, f"thieu anh train/val trong {data_dir}"
    if quick:
        tr, epochs = tr[::10], 1
    dem = np.bincount([y for _, y in tr], minlength=len(LOP))
    w = torch.tensor(len(tr) / (len(LOP) * np.maximum(dem, 1)), dtype=torch.float32)   # can bang 2 lop
    loss_fn = nn.CrossEntropyLoss(weight=w.to(device), label_smoothing=0.1)
    dl_tr = torch.utils.data.DataLoader(AnhLa(tr, tf_train(imgsz)), batch_size=batch, shuffle=True,
                                        num_workers=workers, drop_last=len(tr) > batch)
    dl_va = torch.utils.data.DataLoader(AnhLa(va, tf_eval(imgsz)), batch_size=batch, num_workers=workers)
    model = tao_mnv3s().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    start, best, bad = 0, (-1.0, float("-inf")), 0
    if os.path.exists(last_p) and not quick:
        ck = torch.load(last_p, map_location=device, weights_only=False)
        model.load_state_dict(ck["model"])
        opt.load_state_dict(ck["opt"])
        sched.load_state_dict(ck["sched"])
        start, best, bad = ck["epoch"] + 1, tuple(ck["best"]), ck["bad"]
        log(f"train tiep tu epoch {start} ({last_p})")
    log(f"train {len(tr)} anh (benh {dem[0]}, khoe {dem[1]}), val {len(va)}, trong so lop {w.tolist()}")
    t0 = time.time()
    for ep in range(start, epochs):
        model.train()
        tong = 0.0
        for x, y in dl_tr:
            x, y = x.to(device), y.to(device)
            opt.zero_grad(set_to_none=True)
            loss = loss_fn(model(x), y)
            loss.backward()
            opt.step()
            tong += loss.item() * len(y)
        sched.step()
        p, y, vloss = _xac_suat_benh(model, dl_va, device, loss_fn)
        row = dict(epoch=ep, train_loss=round(tong / max(len(dl_tr.dataset), 1), 4), val_loss=round(vloss, 4),
                   **_chi_so_val(p, y), giay=round(time.time() - t0))
        moi = not os.path.exists(os.path.join(run_dir, "log.csv"))
        with open(os.path.join(run_dir, "log.csv"), "a", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=list(row))
            if moi:
                wr.writeheader()
            wr.writerow(row)
        diem = (row["val_f1"], -row["val_loss"])
        if diem > best:
            best, bad = diem, 0
            torch.save(dict(arch="mobilenet_v3_small", lop=LOP, imgsz=imgsz, mean=MEAN, std=STD, epoch=ep, val=row,
                            model=model.state_dict()), best_p)
        else:
            bad += 1
        log(f"  epoch {ep}: {row}{'  <- best' if bad == 0 else ''}")
        torch.save(dict(model=model.state_dict(), opt=opt.state_dict(), sched=sched.state_dict(), epoch=ep,
                        best=list(best), bad=bad), last_p)
        if bad >= patience:
            log(f"  dung som: {patience} epoch lien tiep val khong tot hon")
            break
    giay = round(time.time() - t0)
    with open(xong, "w") as fh:
        fh.write(f"{time.strftime('%Y-%m-%d %H:%M')} {giay}s\n")
    return best_p, giay


def predict_torch(best_p, split_dir, device="cpu", batch=64):
    """Du doan tung anh 1 tap -> [(file, nguon, nhan_that, p_benh)] (cung dang du_doan() cua YOLO)."""
    files = ds_files(split_dir)
    if not files:
        return []
    ck = torch.load(best_p, map_location="cpu", weights_only=False)
    m = tao_mnv3s(pretrained=False)
    m.load_state_dict(ck["model"])
    m.to(device)
    dl = torch.utils.data.DataLoader(AnhLa(files, tf_eval(ck["imgsz"])), batch_size=batch, num_workers=0)
    p, _, _ = _xac_suat_benh(m, dl, device)
    return [(os.path.basename(f), os.path.basename(f).rsplit("_", 1)[0], LOP[y], round(float(pb), 4))
            for (f, y), pb in zip(files, p)]
