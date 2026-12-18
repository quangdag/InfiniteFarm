"""YOLOv8 (xuat tu Ultralytics sang NCNN) chay bang goi `ncnn` + numpy + OpenCV, khong can torch.

Dung chung cho bench_m0.py va demo_m0.py. Moi buoc tra ve thoi gian (ms) de do do tre tung phan.
"""
import time
from pathlib import Path

import cv2
import numpy as np
import ncnn


class YoloNcnn:
    def __init__(self, model_dir, imgsz=640, threads=4, conf=0.30, iou=0.5):
        d = Path(model_dir)
        self.imgsz, self.conf, self.iou = int(imgsz), conf, iou
        self.net = ncnn.Net()
        self.net.opt.use_vulkan_compute = False
        self.net.opt.num_threads = threads
        if self.net.load_param(str(d / "model.ncnn.param")) != 0 or self.net.load_model(str(d / "model.ncnn.bin")) != 0:
            raise RuntimeError(f"khong nap duoc model NCNN trong {d}")

    def letterbox(self, img):
        h, w = img.shape[:2]
        s = self.imgsz / max(h, w)
        nw, nh = round(w * s), round(h * s)
        canvas = np.full((self.imgsz, self.imgsz, 3), 114, np.uint8)
        top, left = (self.imgsz - nh) // 2, (self.imgsz - nw) // 2
        canvas[top:top + nh, left:left + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
        x = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB).transpose(2, 0, 1).astype(np.float32) / 255.0
        return np.ascontiguousarray(x), s, left, top

    def __call__(self, img):
        """img: anh BGR. Tra ve (boxes [[x1,y1,x2,y2,score,cls],...], {pre,infer,post} ms)."""
        t0 = time.perf_counter()
        x, s, left, top = self.letterbox(img)
        t1 = time.perf_counter()
        ex = self.net.create_extractor()
        ex.input("in0", ncnn.Mat(x))
        ret, out = ex.extract("out0")
        if ret != 0:
            raise RuntimeError("ncnn extract loi")
        out = np.array(out)  # (4 + so_lop, so_o)
        t2 = time.perf_counter()
        scores_all = out[4:]
        cls = scores_all.argmax(0)
        scores = scores_all.max(0)
        keep = scores >= self.conf
        boxes = []
        if keep.any():
            cx, cy, bw, bh = out[0, keep], out[1, keep], out[2, keep], out[3, keep]
            sc, cl = scores[keep], cls[keep]
            xywh = np.stack([cx - bw / 2, cy - bh / 2, bw, bh], 1)
            idx = cv2.dnn.NMSBoxes(xywh.tolist(), sc.tolist(), self.conf, self.iou)
            h, w = img.shape[:2]
            for i in np.array(idx).reshape(-1):
                x1 = (xywh[i, 0] - left) / s
                y1 = (xywh[i, 1] - top) / s
                x2 = x1 + xywh[i, 2] / s
                y2 = y1 + xywh[i, 3] / s
                boxes.append([max(0, x1), max(0, y1), min(w, x2), min(h, y2), float(sc[i]), int(cl[i])])
        t3 = time.perf_counter()
        return boxes, {"pre": (t1 - t0) * 1e3, "infer": (t2 - t1) * 1e3, "post": (t3 - t2) * 1e3}


def draw(img, boxes, names=None):
    """names: dict lop -> ten (moi khung in dung ten lop cua no)."""
    names = names or {}
    out = img.copy()
    th = max(2, img.shape[1] // 400)
    for x1, y1, x2, y2, sc, c in boxes:
        cv2.rectangle(out, (int(x1), int(y1)), (int(x2), int(y2)), (60, 200, 60), th)
        cv2.putText(out, f"{names.get(int(c), 'la')} {sc:.2f}", (int(x1), max(15, int(y1) - 6)), cv2.FONT_HERSHEY_SIMPLEX,
                    th * 0.4, (60, 200, 60), max(1, th // 2))
    return out


def cpu_temp_c():
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
    except OSError:
        return float("nan")


def rss_mb():
    """(RSS hien tai, RSS dinh) cua tien trinh, MB, doc tu /proc."""
    cur = peak = float("nan")
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                cur = int(line.split()[1]) / 1024
            elif line.startswith("VmHWM:"):
                peak = int(line.split()[1]) / 1024
    except OSError:
        pass
    return cur, peak
