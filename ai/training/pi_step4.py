"""Step 4: do tren Raspberry Pi (chi can numpy, opencv, pillow, ncnn, onnxruntime; KHONG can torch). Chep len Pi bang make deploy4.

    python pi_step4.py --tat-ca               # moi cau hinh trong cau_hinh.csv, moi cai 1 tien trinh rieng -> out4/
    python pi_step4.py --nang-luong 60        # cac pha 60 s (nghi / tang 1 / chuoi 2 tang) de doc dong ho dien USB
    python pi_step4.py --mot <cau hinh...>    # (noi bo) do 1 cau hinh, in 1 dong JSON

Do tre tinh ca tien xu ly: doc anh (imread) + tien xu ly + suy luan + hau xu ly, 100 lan, 4 luong, sau 10 lan khoi dong.
Chuoi 2 tang: tang 1 tren ca anh -> la lon nhat (hoac toi da 5 la) cat + le 10% -> tang 2 tung la.
"""
import argparse
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ANH = os.environ.get("PI4_ANH")                      # PI4_ANH=anh_cam: thay thu muc anh (vd anh camera Pi 3280x2464), ten them _<thu muc>
VULKAN = os.environ.get("PI4_VULKAN") == "1"           # PI4_VULKAN=1: NCNN chay tren GPU V3D cua Pi (ten cau hinh them _vulkan)


class Model:
    """1 model NCNN (thu muc *_ncnn_model) hoac ONNX (.onnx). task: detect (letterbox vuong) / classify (canh ngan + cat giua)."""

    def __init__(self, path, task, imgsz, threads=4):
        self.path, self.task, self.imgsz = Path(path), task, int(imgsz)
        if self.path.suffix == ".onnx":
            import onnxruntime as ort
            so = ort.SessionOptions()
            so.intra_op_num_threads = threads
            so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            self.sess = ort.InferenceSession(str(self.path), so, providers=["CPUExecutionProvider"])
            self.inp = self.sess.get_inputs()[0].name
        else:
            import ncnn
            self.net = ncnn.Net()
            self.net.opt.use_vulkan_compute = VULKAN
            self.net.opt.num_threads = threads
            if self.net.load_param(str(self.path / "model.ncnn.param")) or self.net.load_model(str(self.path / "model.ncnn.bin")):
                raise RuntimeError(f"khong nap duoc {self.path}")
            self.ncnn = ncnn

    def pre(self, bgr):
        s = self.imgsz
        if self.task == "classify":                      # y het torchvision Resize(canh ngan, PIL bilinear) + CenterCrop
            h, w = bgr.shape[:2]
            nw, nh = (s, int(s * h / w)) if w <= h else (int(s * w / h), s)
            rgb = np.asarray(Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).resize((nw, nh), Image.BILINEAR))
            y0, x0 = int(round((nh - s) / 2.0)), int(round((nw - s) / 2.0))
            rgb = rgb[y0:y0 + s, x0:x0 + s]
            return np.ascontiguousarray(rgb.transpose(2, 0, 1), dtype=np.float32) / 255.0, None
        else:                                            # letterbox vuong, nen 114
            h, w = bgr.shape[:2]
            k = s / max(h, w)
            nw, nh = round(w * k), round(h * k)
            im = np.full((s, s, 3), 114, np.uint8)
            top, left = (s - nh) // 2, (s - nw) // 2
            im[top:top + nh, left:left + nw] = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_LINEAR)
            meta = (k, left, top)
        x = np.ascontiguousarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB).transpose(2, 0, 1), dtype=np.float32) / 255.0
        return x, meta

    def infer(self, x):
        if hasattr(self, "sess"):
            return self.sess.run(None, {self.inp: x[None]})[0][0]
        ex = self.net.create_extractor()
        ex.input("in0", self.ncnn.Mat(x))
        _, out = ex.extract("out0")
        return np.array(out)

    def post(self, out, meta, bgr, conf=0.25, iou=0.5):          # mac dinh predict cua Ultralytics 8.4
        """classify -> xac suat benh (lop 0); detect -> [(x1, y1, x2, y2, diem)] tren anh goc."""
        if self.task == "classify":
            return float(out.reshape(-1)[0])
        out = out.reshape(5, -1)                         # 1 lop: cx, cy, w, h, diem
        keep = out[4] > conf                             # Ultralytics: diem > conf
        if not keep.any():
            return []
        cx, cy, bw, bh, sc = (out[i, keep] for i in range(5))
        xyxy = np.stack([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], 1)
        k, left, top = meta
        H, W = bgr.shape[:2]
        return [(max(0, (xyxy[i, 0] - left) / k), max(0, (xyxy[i, 1] - top) / k),
                 min(W, (xyxy[i, 2] - left) / k), min(H, (xyxy[i, 3] - top) / k), float(sc[i]))
                for i in nms(xyxy, sc, iou)]

    def __call__(self, bgr):
        x, meta = self.pre(bgr)
        return self.post(self.infer(x), meta, bgr)


def nms(xyxy, sc, iou, max_det=300):
    """NMS tham lam giong torchvision.ops.nms (bo khung co IoU > iou voi khung diem cao hon)."""
    order, keep = np.argsort(-sc, kind="stable"), []
    area = (xyxy[:, 2] - xyxy[:, 0]) * (xyxy[:, 3] - xyxy[:, 1])
    while order.size and len(keep) < max_det:
        i, rest = order[0], order[1:]
        keep.append(i)
        w = np.clip(np.minimum(xyxy[i, 2], xyxy[rest, 2]) - np.maximum(xyxy[i, 0], xyxy[rest, 0]), 0, None)
        h = np.clip(np.minimum(xyxy[i, 3], xyxy[rest, 3]) - np.maximum(xyxy[i, 1], xyxy[rest, 1]), 0, None)
        inter = w * h
        order = rest[inter / (area[i] + area[rest] - inter + 1e-9) <= iou]
    return keep


def cat_la(bgr, boxes, k):
    """k la lon nhat, moi la + le 10% moi phia (giong Step 3)."""
    out = []
    for x1, y1, x2, y2, _ in sorted(boxes, key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))[:k]:
        px, py = 0.1 * (x2 - x1), 0.1 * (y2 - y1)
        H, W = bgr.shape[:2]
        out.append(bgr[int(max(0, y1 - py)):int(min(H, y2 + py)), int(max(0, x1 - px)):int(min(W, x2 + px))])
    return [c for c in out if c.size]


def doc_cau_hinh():
    with open(HERE / "cau_hinh.csv", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def nhiet():
    try:
        return float(subprocess.run(["vcgencmd", "measure_temp"], capture_output=True, text=True).stdout.split("=")[1][:-3])
    except Exception:
        return float("nan")


def ha_xung():
    try:
        return subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True).stdout.strip()
    except Exception:
        return ""


def ram_dinh_mb():
    for ln in open("/proc/self/status"):
        if ln.startswith("VmHWM"):
            return round(int(ln.split()[1]) / 1024, 1)
    return float("nan")


def ram_mb():
    for ln in open("/proc/self/status"):
        if ln.startswith("VmRSS"):
            return round(int(ln.split()[1]) / 1024, 1)
    return float("nan")


def mot(c, runs, threads):
    """Do 1 cau hinh. c = 1 dong cau_hinh.csv: ten, loai (don|chuoi), task, model, imgsz, [model2, imgsz2, so_la], anh."""
    ram0 = ram_mb()
    m = Model(HERE / c["model"], c["task"], c["imgsz"], threads)
    m2 = Model(HERE / c["model2"], "classify", c["imgsz2"], threads) if c["loai"] == "chuoi" else None
    files = sorted((HERE / (ANH or c["anh"])).glob("*.jpg"))
    t_doc, t_pre, t_inf, t_post, t_tong, so_la = [], [], [], [], [], []
    for i in range(10 + runs):
        f = files[i % len(files)]
        a = time.perf_counter()
        bgr = cv2.imread(str(f))
        b = time.perf_counter()
        if m2 is None:
            x, meta = m.pre(bgr)
            c_ = time.perf_counter()
            out = m.infer(x)
            d = time.perf_counter()
            m.post(out, meta, bgr)
            e = time.perf_counter()
            n_la = 1
        else:                                           # chuoi: cot tien_xu_ly = ca tang 1, hau_xu_ly = cat la + tang 2
            boxes = m(bgr)
            c_ = d = time.perf_counter()
            la = cat_la(bgr, boxes, int(c["so_la"]))
            for crop in la:
                m2(crop)
            e = time.perf_counter()
            n_la = len(la)
        if i >= 10:
            t_doc.append((b - a) * 1e3)
            t_pre.append((c_ - b) * 1e3)
            t_inf.append((d - c_) * 1e3)
            t_post.append((e - d) * 1e3)
            t_tong.append((e - a) * 1e3)
            so_la.append(n_la)
    t = np.array(t_tong)
    return dict(ten=c["ten"], loai=c["loai"], so_lan=runs, luong=threads,
                p50_ms=round(float(np.percentile(t, 50)), 1), p95_ms=round(float(np.percentile(t, 95)), 1),
                tb_ms=round(float(t.mean()), 1), max_ms=round(float(t.max()), 1), fps=round(1000 / float(t.mean()), 2),
                doc_anh_ms=round(float(np.median(t_doc)), 1), tien_xu_ly_ms=round(float(np.median(t_pre)), 1),
                suy_luan_ms=round(float(np.median(t_inf)), 1), hau_xu_ly_ms=round(float(np.median(t_post)), 1),
                so_la_tb=round(float(np.mean(so_la)), 2), ram_truoc_nap_mb=ram0, ram_dinh_mb=ram_dinh_mb()), t_tong


def tat_ca(runs, threads, chi=None):
    out_d = HERE / "out4"
    out_d.mkdir(exist_ok=True)
    rows, raw = [], []
    for c in doc_cau_hinh():
        if chi and c["ten"] not in chi:
            continue
        n0 = nhiet()
        r = subprocess.run([sys.executable, __file__, "--mot", c["ten"], "--runs", str(runs), "--luong", str(threads)],
                           capture_output=True, text=True)
        if r.returncode:
            print("LOI", c["ten"], r.stderr[-500:])
            continue
        d = json.loads(r.stdout.strip().splitlines()[-1])
        if VULKAN:
            d["ten"] += "_vulkan"
        if ANH:
            d["ten"] += "_" + ANH
        d.update(nhiet_dau_c=n0, nhiet_cuoi_c=nhiet(), ha_xung=ha_xung(), thoi_diem=time.strftime("%Y-%m-%d %H:%M:%S"))
        raw += [(c["ten"], k, v) for k, v in enumerate(d.pop("raw"))]
        rows.append(d)
        print({k: d[k] for k in ("ten", "p50_ms", "p95_ms", "fps", "ram_dinh_mb", "nhiet_cuoi_c")}, flush=True)
        time.sleep(5)                                    # nguoi bot giua cac cau hinh
    if chi:                                              # do lai vai cau hinh: thay dung cac dong do, giu dong khac
        moi = {r["ten"] for r in rows}
        if (out_d / "m2_toi_uu_pi.csv").exists():
            with open(out_d / "m2_toi_uu_pi.csv", encoding="utf-8") as fh:
                rows = [r for r in csv.DictReader(fh) if r["ten"] not in moi] + rows
        if (out_d / "m2_toi_uu_pi_tung_lan.csv").exists():
            with open(out_d / "m2_toi_uu_pi_tung_lan.csv", encoding="utf-8") as fh:
                raw = [(r["ten"], r["lan"], float(r["ms"])) for r in csv.DictReader(fh) if r["ten"] not in moi] + raw
        thu_tu = [c["ten"] for c in doc_cau_hinh()]
        rows.sort(key=lambda r: thu_tu.index(r["ten"]) if r["ten"] in thu_tu else len(thu_tu))
    with open(out_d / "m2_toi_uu_pi.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    with open(out_d / "m2_toi_uu_pi_tung_lan.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([("ten", "lan", "ms")] + [(a, b, round(c, 2)) for a, b, c in raw])
    print("ghi", out_d / "m2_toi_uu_pi.csv")


# Pi 4 KHONG co cam bien dong dien -> khong do duoc W neu khong co dong ho USB. Do THAT: %CPU (/proc/stat), anh/giay, nhiet.
# Uoc tinh W = P_nghi + (P_day - P_nghi) * %CPU (mo hinh tuyen tinh theo tai CPU), so cong bo cua Pi 4B:
#   chinh: 2,7 W nghi / 6,4 W stress --cpu 4 (pidramble.com/node/27, Raspberry Pi OS Lite)
#   khoang: 2,1 / 6,41 W (firmware moi) .. 2,89 / 7,28 W (firmware luc ra mat) (cnx-software.com 2019-12-01)
# Chua tinh camera / quat / USB. Khi co dong ho USB thi thay bang so do that.
P_NGHI, P_DAY = 2.7, 6.4
P_THAP, P_CAO = (2.1, 6.41), (2.89, 7.28)


def cpu_ticks():
    v = [int(x) for x in open("/proc/stat").readline().split()[1:9]]
    return sum(v), v[3] + v[4]                          # tong, nghi (idle + iowait)


def nang_luong(giay, threads):
    """Moi pha `giay` giay: nghi, roi chuoi 2 tang (1 la) o 4 dinh dang. Ghi %CPU that + W / J moi anh uoc tinh."""
    cs = {c["ten"]: c for c in doc_cau_hinh()}
    pha = [("nghi", None)] + [(t, cs[t]) for t in ("chuoi_ncnn_fp32_1la", "chuoi_ncnn_fp16_1la", "chuoi_onnx_fp32_1la",
                                                   "chuoi_onnx_int8_1la") if t in cs]
    log = []
    for ten, c in pha:
        print(f"== PHA {ten}: BAT DAU {time.strftime('%H:%M:%S')}", flush=True)
        if c is not None:                               # nap model truoc khi bat dau dem CPU
            m = Model(HERE / c["model"], c["task"], c["imgsz"], threads)
            m2 = Model(HERE / c["model2"], "classify", c["imgsz2"], threads) if c["loai"] == "chuoi" else None
            files = sorted((HERE / c["anh"]).glob("*.jpg"))
        tong0, nghi0 = cpu_ticks()
        t0, n = time.time(), 0
        if c is None:
            time.sleep(giay)
        else:
            while time.time() - t0 < giay:
                bgr = cv2.imread(str(files[n % len(files)]))
                boxes = m(bgr)
                if m2 is not None:
                    for crop in cat_la(bgr, boxes, int(c["so_la"])):
                        m2(crop)
                n += 1
        dt = time.time() - t0
        tong1, nghi1 = cpu_ticks()
        u = 1 - (nghi1 - nghi0) / max(1, tong1 - tong0)  # ty le ban cua ca 4 loi (0..1)
        w = {k: lo + (hi - lo) * u for k, (lo, hi) in (("w", (P_NGHI, P_DAY)), ("w_thap", P_THAP), ("w_cao", P_CAO))}
        aps = n / dt
        r = dict(pha=ten, bat_dau=time.strftime("%H:%M:%S", time.localtime(t0)), giay=round(dt, 1), so_anh=n,
                 anh_moi_giay=round(aps, 3), cpu_phan_tram=round(100 * u, 1), nhiet_c=nhiet(), ha_xung=ha_xung(),
                 w_uoc_tinh=round(w["w"], 2), w_thap=round(w["w_thap"], 2), w_cao=round(w["w_cao"], 2))
        if n:
            r.update(j_moi_anh=round(w["w"] / aps, 3), j_moi_anh_thap=round(w["w_thap"] / aps, 3),
                     j_moi_anh_cao=round(w["w_cao"] / aps, 3), j_them_do_ai_moi_anh=round((w["w"] - P_NGHI) / aps, 3))
        log.append(r)
        print(r, flush=True)
        time.sleep(10)
    (HERE / "out4").mkdir(exist_ok=True)
    with open(HERE / "out4" / "m2_nang_luong_pha.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in log for k in r)))
        w.writeheader()
        w.writerows(log)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tat-ca", action="store_true")
    ap.add_argument("--chi", nargs="*")
    ap.add_argument("--mot")
    ap.add_argument("--nang-luong", type=int)
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--luong", type=int, default=4)
    a = ap.parse_args()
    os.chdir(HERE)
    if a.mot:
        c = {x["ten"]: x for x in doc_cau_hinh()}[a.mot]
        d, raw = mot(c, a.runs, a.luong)
        print(json.dumps(dict(d, raw=raw)))
    elif a.nang_luong:
        nang_luong(a.nang_luong, a.luong)
    elif a.tat_ca:
        tat_ca(a.runs, a.luong, a.chi)
    else:
        ap.print_help()
