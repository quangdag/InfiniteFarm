"""Sinh ai/training/colab_train.ipynb tu cac o code ben duoi (sua o day roi chay lai, khong sua tay file .ipynb).

    python ai/training/build_colab_notebook.py           # ghi notebook
    python ai/training/build_colab_notebook.py --script  # ghi .build/colab/colab_train_test.py de chay thu tren may
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NB = ROOT / "90_Code" / "ml" / "colab_train.ipynb"

CELLS = [
("md", """# M2 — Train 2 tầng AI trên Colab (đồ án Edge AI nhóm 4)

**Cách dùng (sáng 24/11):**
1. Tải file `EdgeAI_M2_data.zip` lên Google Drive, vào thư mục **`MyDrive/EdgeAI_M2/`** (tạo thư mục nếu chưa có).
2. Colab: menu **Runtime → Change runtime type → T4 GPU**.
3. Menu **Runtime → Run all**. Lần đầu Colab hỏi quyền truy cập Drive → bấm cho phép.

Kết quả lưu ở `MyDrive/EdgeAI_M2/runs/` (best.pt + log từng epoch) và `MyDrive/EdgeAI_M2/ketqua/` (CSV độ chính xác trên test_field / test_lab).
Colab bị ngắt giữa chừng? Bấm **Run all** lại: model nào xong rồi thì bỏ qua, model đang dở thì train tiếp từ `last.pt`.

Tầng 1: YOLOv8n tìm lá (1 lớp `la`, imgsz 512). Tầng 2: YOLOv8n-cls 224 Khỏe/Bệnh, 1 hàm `train_cls()` cho từng (cây, bộ phận).

**Lần 2 (`RUN_TAG = "v2"`, 23/11 tối):** sửa khung lá cà chua bị lệch do cờ xoay EXIF; chia lại Tomato-Village (lần 1 lá bệnh chỉ có ở test); cắt lá cà chua theo khung; gom thêm ảnh "chụp lại cùng cảnh" bằng đặc trưng CNN. Model lần 2 có đuôi `_v2`, model lần 1 giữ nguyên để so.
**Lần 3 (`RUN_TAG = "v3"`, 24/11):** 39 lá cà chua val/test nhãn "khỏe" có đốm trắng/vàng li ti dày (vết chích hút) đổi thành "bệnh" (= Có vấn đề) theo người xem mù (`ai/training/sua_nhan_cachua.py`); **train giữ nhãn gốc** (đã thử đổi train theo điểm đốm: báo nhầm ảnh vườn tăng 7% → 20%, bỏ). Model cà chua chính là bản v2 train trên CPU máy (`30_Step3_MoHinh_Train/m2_model_chinh/`); chạy v3 ở đây chỉ để kiểm tra lại. Tầng 1 không đổi nên giữ tên `_v2` (`RUN_TAG_T1`): đã train xong ở lần 2 thì Run all bỏ qua.
**Ứng viên 2 (24/11):** ô MobileNetV3-Small (torchvision), chấm y hệt YOLOv8n-cls → `ketqua/tang2_mnv3s_test_v2.csv`. Mặc định TẮT (`TRAIN_MNV3 = []`, đã thử trên PC: báo nhầm ảnh vườn cao hơn YOLO); muốn chạy thì đặt `TRAIN_MNV3 = ["ca_chua_la"]` rồi Run all — model đã xong được bỏ qua.
Kết quả mỗi model tầng 2 có 2 cách: `argmax` (ngưỡng 0,5) và `nguong_val` (ngưỡng "bệnh" chọn trên **val** để báo động giả ≤ 10%), kèm số đo theo từng nguồn ảnh và file `du_doan_*.csv` (xác suất bệnh của từng ảnh).
**Tải zip mới:** xóa zip cũ trên Drive trước, nếu không Drive sẽ lưu thành "EdgeAI_M2_data (1).zip" và notebook vẫn đọc zip cũ.
Dữ liệu được chia bằng `ai/training/prepare_data.py` (không có ảnh trùng giữa các tập, 40 ảnh M0 nằm trong test)."""),
("code", """# === Cấu hình (đổi ở đây nếu cần) ===
import os
DRIVE_DIR = os.environ.get("EDGEAI_DRIVE_DIR", "/content/drive/MyDrive/EdgeAI_M2")   # thư mục trên Drive
ZIP_NAME  = "EdgeAI_M2_data.zip"
WORK      = os.environ.get("EDGEAI_WORK", "/content/data")                            # giải nén vào đĩa Colab (nhanh hơn Drive)
QUICK     = os.environ.get("EDGEAI_QUICK", "0") == "1"   # 1 = chạy thử cực ngắn để bắt lỗi

EPOCHS_T1, IMGSZ_T1, BATCH_T1 = 80, 512, 32     # tầng 1 tìm lá
EPOCHS_T2, IMGSZ_T2, BATCH_T2 = 40, 224, 64     # tầng 2 phân lớp
PATIENCE_T1, PATIENCE_T2 = 20, 10
NGUONG_CHAC = 0.7                                # xác suất < ngưỡng -> "Không chắc chắn" (HANDOFF 4.1)
NHOM_T2 = ["ca_chua_la", "dua_leo_la", "ot_la", "dua_leo_qua"]   # thứ tự train tầng 2 (cà chua trước)
ULTRA_VER = "8.4.216"                            # cùng bản với máy PC (export NCNN ở M0)
WORKERS   = 0 if os.name == "nt" else 2          # Windows (card máy PC): tiến trình con chạy lại cả script -> 0
SEED      = int(os.environ.get("EDGEAI_SEED", "0"))   # đổi hạt giống để đo độ dao động giữa các lần train
# v2 (23/11 tối): sửa khung cà chua lệch EXIF, chia lại Tomato-Village, cắt lá cà chua theo khung.
# v3 (24/11): 39 lá cà chua val/test "khỏe" có đốm chích hút dày -> "bệnh" (20_Step2_DuLieu/nhan_sua_tay_cachua.csv);
#             train giữ nhãn gốc
RUN_TAG   = "v3"
RUN_TAG_T1 = "v2"    # dữ liệu tầng 1 không đổi ở v3 -> giữ tên v2, Run all bỏ qua tầng 1 đã train xong
TRAIN_T1  = os.environ.get("EDGEAI_SKIP_T1", "0") != "1"                     # máy PC (CPU) bỏ qua tầng 1
if os.environ.get("EDGEAI_NHOM"):                # "none" = bỏ qua YOLO tầng 2 (máy PC chỉ train ứng viên 2)
    NHOM_T2 = [x for x in os.environ["EDGEAI_NHOM"].split(",") if x and x != "none"]
# Ứng viên 2 (ma trận Step 3): MobileNetV3-Small (torchvision), cùng dữ liệu, cùng cách chấm (vd ["ca_chua_la"]).
# Đã thử cà chua trên PC 24/11 (make train-mnv3): ảnh lab tốt hơn (F1 0,95 vs 0,88) nhưng báo nhầm ảnh vườn 26% (YOLO 16%)
# -> không dùng làm chính; kết quả ở 30_Step3_MoHinh_Train/ketqua/m2_lan2_cpu_mnv3s_tang2_test.csv
TRAIN_MNV3 = []
if "EDGEAI_MNV3" in os.environ:
    TRAIN_MNV3 = [x for x in os.environ["EDGEAI_MNV3"].split(",") if x and x != "none"]
# Thí nghiệm thêm (vd [("ca_chua_la", 320)]). Đã thử cà chua 320 px trên PC 24/11: báo nhầm ảnh vườn 35% (224 px: 16%)
# -> không dùng; kết quả ở 30_Step3_MoHinh_Train/ketqua/m2_lan2_cpu_tang2_test.csv
THU_THEM_T2 = []
if "EDGEAI_THU" in os.environ:
    THU_THEM_T2 = [(x.split(":")[0], int(x.split(":")[1])) for x in os.environ["EDGEAI_THU"].split(",") if x]
if QUICK:
    EPOCHS_T1 = EPOCHS_T2 = 1
    IMGSZ_T1, BATCH_T1, BATCH_T2 = 160, 8, 16"""),
("code", """# === Kết nối Drive, kiểm tra GPU, cài ultralytics ===
import subprocess, sys
try:
    from google.colab import drive
    drive.mount("/content/drive")
    IN_COLAB = True
except ImportError:
    IN_COLAB = False
if IN_COLAB:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", f"ultralytics=={ULTRA_VER}"], check=True)
import torch
DEVICE = 0 if torch.cuda.is_available() else "cpu"
print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "KHÔNG CÓ (vào Runtime → Change runtime type → T4 GPU)")
os.makedirs(f"{DRIVE_DIR}/runs", exist_ok=True)
os.makedirs(f"{DRIVE_DIR}/ketqua", exist_ok=True)"""),
("code", """# === Giải nén dữ liệu từ Drive ===
import zipfile, shutil, time
zip_path = f"{DRIVE_DIR}/{ZIP_NAME}"
assert os.path.exists(zip_path), f"Không thấy {zip_path} — tải EdgeAI_M2_data.zip lên Drive thư mục EdgeAI_M2 trước"
if not os.path.exists(f"{WORK}/.xong"):
    t = time.time()
    shutil.rmtree(WORK, ignore_errors=True)
    zipfile.ZipFile(zip_path).extractall(WORK)
    open(f"{WORK}/.xong", "w").close()
    print(f"giải nén xong {time.time() - t:.0f} s")
for root in (f"{WORK}/tang1_la/images", f"{WORK}/tang2"):
    for d in sorted(os.listdir(root)):
        print(root.split("/")[-1], d, {s: sum(len(f) for _, _, f in os.walk(f"{root}/{d}/{s}")) for s in sorted(os.listdir(f"{root}/{d}"))}
              if os.path.isdir(f"{root}/{d}") and root.endswith("tang2") else len(os.listdir(f"{root}/{d}")))
# data.yaml với đường dẫn tuyệt đối
yaml_t1 = f"{WORK}/tang1_la/data_abs.yaml"
open(yaml_t1, "w").write(f"path: {WORK}/tang1_la\\ntrain: images/train\\nval: images/val\\ntest: images/test\\nnames:\\n  0: la\\n")"""),
("code", """# === Hàm chung: train (hoặc train tiếp nếu Colab bị ngắt), bỏ qua nếu đã xong ===
from ultralytics import YOLO
import csv, datetime

def train_or_resume(name, base_model, **kw):
    run = f"{DRIVE_DIR}/runs/{name}"
    best, last = f"{run}/weights/best.pt", f"{run}/weights/last.pt"
    if os.path.exists(f"{run}/.xong") and os.path.exists(best):
        print(f"[{name}] đã train xong trước đó -> bỏ qua ({best})")
        return best
    t = time.time()
    if os.path.exists(last) and not QUICK:
        print(f"[{name}] train tiếp từ {last}")
        try:
            YOLO(last).train(resume=True)
        except Exception as e:      # last.pt đã chạy hết epoch -> không resume được
            print("  không resume được:", e)
    else:
        if QUICK:
            kw["fraction"] = 0.1    # chạy thử: chỉ 10% ảnh train
        YOLO(base_model).train(project=f"{DRIVE_DIR}/runs", name=name, exist_ok=True, device=DEVICE,
                               seed=SEED, deterministic=False, plots=True, **kw)
    open(f"{run}/.xong", "w").write(f"{datetime.datetime.now():%Y-%m-%d %H:%M} {time.time() - t:.0f}s\\n")
    with open(f"{DRIVE_DIR}/ketqua/thoi_gian_train.csv", "a", newline="") as fh:
        csv.writer(fh).writerow([name, f"{datetime.datetime.now():%Y-%m-%d %H:%M}", round(time.time() - t), DEVICE])
    return best"""),
("code", """# === TẦNG 1: YOLOv8n tìm lá (1 lớp), imgsz 512 ===
if TRAIN_T1:
    T1_NAME = f"tang1_la_yolov8n_512_{RUN_TAG_T1}"
    best_t1 = train_or_resume(T1_NAME, "yolov8n.pt", data=yaml_t1, imgsz=IMGSZ_T1, epochs=EPOCHS_T1,
                              batch=BATCH_T1, patience=PATIENCE_T1, single_cls=True, workers=WORKERS)
    m = YOLO(best_t1).val(data=yaml_t1, split="test", imgsz=IMGSZ_T1, device=DEVICE, project=f"{DRIVE_DIR}/runs",
                          name=f"{T1_NAME}_test", exist_ok=True)
    row = dict(model=T1_NAME, split="test", mAP50=round(float(m.box.map50), 4), mAP50_95=round(float(m.box.map), 4),
               precision=round(float(m.box.mp), 4), recall=round(float(m.box.mr), 4))
    print(row)
    with open(f"{DRIVE_DIR}/ketqua/tang1_test_{RUN_TAG_T1}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row)); w.writeheader(); w.writerow(row)
else:
    print("Bỏ qua tầng 1 (EDGEAI_SKIP_T1=1)")"""),
("code", """# === TẦNG 2: 1 hàm dùng chung cho mọi (cây, bộ phận) ===
from pathlib import Path
import numpy as np

def du_doan(best, nhom, split, imgsz=IMGSZ_T2):
    \"\"\"Dự đoán từng ảnh của 1 tập -> [(file, nguon, nhan_that, p_benh)].\"\"\"
    d = Path(f"{WORK}/tang2/{nhom}/{split}")
    files = [(p, lab) for lab in ("benh", "khoe") for p in sorted((d / lab).glob("*.jpg"))] if d.exists() else []
    if not files:
        return []
    model = YOLO(best)
    i_benh = [k for k, v in model.names.items() if v == "benh"][0]
    out = []
    for i in range(0, len(files), 64):
        chunk = files[i:i + 64]
        for (p, lab), r in zip(chunk, model.predict([str(p) for p, _ in chunk], imgsz=imgsz, device=DEVICE, verbose=False)):
            out.append((p.name, p.name.rsplit("_", 1)[0], lab, round(float(r.probs.data[i_benh]), 4)))
    return out

def chi_so(rows, nguong):
    \"\"\"Gọi 'bệnh' khi p_benh >= nguong. Recall bệnh, báo động giả trên lá khỏe, macro-F1, tỉ lệ 'Không chắc chắn'.\"\"\"
    y = np.array([r[2] for r in rows]); p = np.array([r[3] for r in rows])
    yhat = np.where(p >= nguong, "benh", "khoe")
    def f1(c):
        tp = ((yhat == c) & (y == c)).sum(); pr = tp / max((yhat == c).sum(), 1); rc = tp / max((y == c).sum(), 1)
        return 0.0 if pr + rc == 0 else 2 * pr * rc / (pr + rc)
    nb, nk = int((y == "benh").sum()), int((y == "khoe").sum())
    return dict(n=len(y), n_benh=nb, n_khoe=nk, accuracy=round(float((y == yhat).mean()), 4),
                recall_benh=round(float(((yhat == "benh") & (y == "benh")).sum() / nb), 4) if nb else "",
                bao_dong_gia_khoe=round(float(((yhat == "benh") & (y == "khoe")).sum() / nk), 4) if nk else "",
                macro_f1=round(float((f1("benh") + f1("khoe")) / 2), 4) if nb and nk else "",
                ti_le_khong_chac=round(float((np.maximum(p, 1 - p) < NGUONG_CHAC).mean()), 4))

RECALL_MUC = 0.95   # KPI recall bệnh >= 0,90 trên test -> giữ dư 0,05 trên val

def chon_nguong(rows_val):
    \"\"\"Chọn ngưỡng trên VAL (không bao giờ trên test): trong các ngưỡng giữ recall bệnh >= RECALL_MUC,
    lấy ngưỡng có báo động giả trên lá khỏe thấp nhất (hoà -> gần 0,5). Không có ngưỡng nào -> 0,5.\"\"\"
    cands = []
    for t in np.arange(0.05, 0.96, 0.01):
        c = chi_so(rows_val, float(t))
        if c["recall_benh"] != "" and c["recall_benh"] >= RECALL_MUC:
            cands.append((-(c["bao_dong_gia_khoe"] or 0), -abs(t - 0.5), round(float(t), 2)))
    return max(cands)[2] if cands else 0.5

def train_cls(cay_bo_phan, imgsz=IMGSZ_T2, base_model="yolov8n-cls.pt"):
    \"\"\"Train phân lớp Khỏe/Bệnh (ảnh imgsz px) cho 1 (cây, bộ phận), vd 'ca_chua_la'; đo val/test_field/test_lab, lưu dự đoán từng ảnh.\"\"\"
    data = f"{WORK}/tang2/{cay_bo_phan}"
    name = f"tang2_{cay_bo_phan}_yolov8ncls_{imgsz}_{RUN_TAG}"
    best = train_or_resume(name, base_model, data=data, imgsz=imgsz, epochs=EPOCHS_T2, batch=BATCH_T2,
                           patience=PATIENCE_T2, workers=WORKERS)
    pred = {s: du_doan(best, cay_bo_phan, s, imgsz) for s in ("val", "test_field", "test_lab")}
    return danh_gia(name, cay_bo_phan, imgsz, pred)

def danh_gia(name, nhan_model, imgsz, pred):
    \"\"\"Dùng chung cho mọi kiến trúc: lưu du_doan_<name>.csv, chọn ngưỡng trên val, tính chỉ số từng tập + từng nguồn ảnh.\"\"\"
    with open(f"{DRIVE_DIR}/ketqua/du_doan_{name}.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["split", "file", "nguon", "nhan", "p_benh"])
        w.writerows([s, *r] for s, rows in pred.items() for r in rows)
    t = chon_nguong(pred["val"])
    out = []
    for s, rows in pred.items():
        if not rows:
            continue
        for cach, ng in (("argmax", 0.5), ("nguong_val", t)):
            out.append(dict(model=nhan_model, imgsz=imgsz, split=s, nguon="tat_ca", cach=cach, nguong=ng, **chi_so(rows, ng)))
        for src in sorted({r[1] for r in rows}):
            out.append(dict(model=nhan_model, imgsz=imgsz, split=s, nguon=src, cach="nguong_val", nguong=t,
                            **chi_so([r for r in rows if r[1] == src], t)))
    for r in out:
        print(r)
    return out

ket_qua_t2 = []
for nhom in NHOM_T2:
    ket_qua_t2 += train_cls(nhom)
for nhom, sz in THU_THEM_T2:          # thí nghiệm thêm (ma trận ứng viên Step 3)
    ket_qua_t2 += train_cls(nhom, imgsz=sz)
if ket_qua_t2:
    with open(f"{DRIVE_DIR}/ketqua/tang2_test_{RUN_TAG}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ket_qua_t2[0])); w.writeheader(); w.writerows(ket_qua_t2)"""),
("code", "# === ỨNG VIÊN 2: MobileNetV3-Small — code chép nguyên từ ai/training/train_cls_torch.py (sửa ở file đó, không sửa ở đây) ===\n"
 + (ROOT / "90_Code" / "ml" / "train_cls_torch.py").read_text(encoding="utf-8").rstrip("\n")),
("code", """# === ỨNG VIÊN 2: train + chấm y hệt YOLOv8n-cls (cùng tập, cùng ngưỡng, cùng bảng) ===
DEV_T = "cuda" if torch.cuda.is_available() else "cpu"
ket_qua_mnv3 = []
for nhom in TRAIN_MNV3:
    name = f"tang2_{nhom}_mnv3s_{IMGSZ_T2}_{RUN_TAG}"
    best, giay = train_torch(f"{WORK}/tang2/{nhom}", f"{DRIVE_DIR}/runs/{name}", imgsz=IMGSZ_T2, epochs=EPOCHS_T2,
                             batch=BATCH_T2, patience=PATIENCE_T2, device=DEV_T, quick=QUICK)
    if giay is not None:
        with open(f"{DRIVE_DIR}/ketqua/thoi_gian_train.csv", "a", newline="") as fh:
            csv.writer(fh).writerow([name, f"{datetime.datetime.now():%Y-%m-%d %H:%M}", giay, DEV_T])
    pred = {s: predict_torch(best, f"{WORK}/tang2/{nhom}/{s}", DEV_T) for s in ("val", "test_field", "test_lab")}
    ket_qua_mnv3 += danh_gia(name, f"{nhom}_mnv3s", IMGSZ_T2, pred)
if ket_qua_mnv3:
    with open(f"{DRIVE_DIR}/ketqua/tang2_mnv3s_test_{RUN_TAG}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ket_qua_mnv3[0])); w.writeheader(); w.writerows(ket_qua_mnv3)"""),
("code", """# === Tóm tắt (chép bảng này vào nhật ký / báo cáo Step 3) ===
for f in (f"tang1_test_{RUN_TAG_T1}.csv", f"tang2_test_{RUN_TAG}.csv", f"tang2_mnv3s_test_{RUN_TAG}.csv",
          "thoi_gian_train.csv"):   # thoi_gian: model, xong lúc, giây, device
    if not os.path.exists(f"{DRIVE_DIR}/ketqua/{f}"):
        continue
    print(f"\\n--- {f}")
    for r in csv.reader(open(f"{DRIVE_DIR}/ketqua/{f}")):
        print("  ".join(f"{x:>12}" for x in r))
print("\\nModel (best.pt) nằm ở:", f"{DRIVE_DIR}/runs/*_{RUN_TAG}/weights/best.pt (YOLO),",
      f"{DRIVE_DIR}/runs/*_mnv3s_*_{RUN_TAG}/best.pt (MobileNetV3) -> tải về để export NCNN + PTQ")"""),
]


def build_nb():
    cells = []
    for kind, src in CELLS:
        lines = src.split("\n")
        source = [l + "\n" for l in lines[:-1]] + [lines[-1]]
        c = {"cell_type": "markdown" if kind == "md" else "code", "metadata": {}, "source": source}
        if kind == "code":
            c.update(execution_count=None, outputs=[])
        cells.append(c)
    nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4"},
                                       "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                       "language_info": {"name": "python"}},
          "nbformat": 4, "nbformat_minor": 0}
    NB.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print("ghi", NB)


def build_script():
    out = ROOT / ".build" / "colab" / "colab_train_test.py"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n\n".join(src for kind, src in CELLS if kind == "code"), encoding="utf-8")
    print("ghi", out)


if __name__ == "__main__":
    build_script() if "--script" in sys.argv else build_nb()
