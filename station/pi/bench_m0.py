"""M0: do do tre YOLOv8n NCNN tren Pi (ca tien xu ly), RAM, nhiet do.

    python3 bench_m0.py --models models --imgs m0_imgs --imgsz 640 512 --runs 100 --out out
Moi cau hinh: 5 lan khoi dong (khong tinh) + RUNS lan do, xoay vong tren anh trong --imgs.
Ghi: out/m0_latency_pi.csv (tung lan), out/m0_latency_summary.csv (P50/P95...), out/m0_mau/ (anh co khung).
Giua 2 cau hinh doi CPU nguoi (< 60 do C, toi da 90 s) de so do khong bi lech vi nong.
"""
import argparse
import csv
import platform
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np

from yolo_ncnn import YoloNcnn, cpu_temp_c, draw, rss_mb


def class_names(model_dir):
    names, inside = {}, False
    for line in (Path(model_dir) / "metadata.yaml").read_text(encoding="utf-8").splitlines():
        if line.startswith("names:"):
            inside = True
        elif inside and line.startswith("  ") and ":" in line:
            k, v = line.strip().split(":", 1)
            names[int(k)] = v.strip().strip("'\"")
        elif inside:
            break
    return names


def throttled():
    try:
        return subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "n/a"


def cpu_mhz():
    try:
        return int(Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq").read_text()) // 1000
    except OSError:
        return -1


def cool_down(limit=60.0, max_s=90):
    t0 = time.time()
    while cpu_temp_c() > limit and time.time() - t0 < max_s:
        time.sleep(3)


def pct(a, p):
    return round(float(np.percentile(a, p)), 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="models")
    ap.add_argument("--imgs", default="m0_imgs")
    ap.add_argument("--imgsz", type=int, nargs="+", default=[640, 512])
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", default="out")
    a = ap.parse_args()

    out = Path(a.out)
    (out / "m0_mau").mkdir(parents=True, exist_ok=True)
    files = sorted(Path(a.imgs).glob("*.jpg"))
    if not files:
        raise SystemExit(f"khong co anh trong {a.imgs}")
    raw_f = open(out / "m0_latency_pi.csv", "w", newline="", encoding="utf-8")
    raw = csv.writer(raw_f)
    raw.writerow(["cau_hinh", "lan", "anh", "decode_ms", "pre_ms", "infer_ms", "post_ms", "tong_ms",
                  "tong_khong_decode_ms", "so_khung", "nhiet_c", "cpu_mhz", "rss_mb"])
    summary = []
    for sz in a.imgsz:
        mdir = Path(a.models) / f"best_ncnn_{sz}"
        cool_down()
        rss_before, _ = rss_mb()
        det = YoloNcnn(mdir, sz, a.threads)
        names = class_names(mdir)
        cfg = f"ncnn_fp32_{sz}_t{a.threads}"
        temp_start, thr_start = cpu_temp_c(), throttled()
        tot, tot_nodec = [], []
        for i in range(a.warmup + a.runs):
            f = files[i % len(files)]
            t0 = time.perf_counter()
            img = cv2.imread(str(f))
            dec = (time.perf_counter() - t0) * 1e3
            boxes, t = det(img)
            if i < a.warmup:
                continue
            n = i - a.warmup
            s = dec + t["pre"] + t["infer"] + t["post"]
            tot.append(s)
            tot_nodec.append(s - dec)
            raw.writerow([cfg, n, f.name, round(dec, 1), round(t["pre"], 1), round(t["infer"], 1),
                          round(t["post"], 1), round(s, 1), round(s - dec, 1), len(boxes),
                          round(cpu_temp_c(), 1), cpu_mhz(), round(rss_mb()[0], 1)])
            if n < 6:
                lab = "|".join(sorted({names.get(b[5], str(b[5])) for b in boxes})) or "khong_thay_la"
                cv2.imwrite(str(out / "m0_mau" / f"{sz}_{f.stem}.jpg"),
                            draw(img, boxes, names))
                print(f"  mau {f.name}: {len(boxes)} khung ({lab})")
        _, peak = rss_mb()
        row = {"cau_hinh": cfg, "imgsz": sz, "threads": a.threads, "so_lan": a.runs,
               "p50_ms": pct(tot, 50), "p95_ms": pct(tot, 95), "tb_ms": round(float(np.mean(tot)), 1),
               "max_ms": round(max(tot), 1), "p50_khong_decode_ms": pct(tot_nodec, 50),
               "p95_khong_decode_ms": pct(tot_nodec, 95), "rss_dinh_mb": round(peak, 1),
               "rss_truoc_nap_model_mb": round(rss_before, 1),
               "model_bin_mb": round((mdir / "model.ncnn.bin").stat().st_size / 2**20, 2),
               "nhiet_dau_c": round(temp_start, 1), "nhiet_cuoi_c": round(cpu_temp_c(), 1),
               "throttled_dau": thr_start, "throttled_cuoi": throttled(),
               "may": platform.node(), "python": platform.python_version(),
               "thoi_diem": time.strftime("%Y-%m-%d %H:%M:%S")}
        summary.append(row)
        print({k: row[k] for k in ("cau_hinh", "p50_ms", "p95_ms", "rss_dinh_mb", "nhiet_cuoi_c", "throttled_cuoi")})
        del det
    raw_f.close()
    with open(out / "m0_latency_summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)


if __name__ == "__main__":
    main()
