"""M0 demo: chup anh bang Pi Camera -> YOLOv8n NCNN -> luu anh co khung + in do tre.

    python3 demo_m0.py                  chup 1 anh, ket qua o out/demo_latest.jpg
    python3 demo_m0.py --image la.jpg   chay tren anh co san (khi chua co camera)
    python3 demo_m0.py --web            trang web cong 8000: nut "Chup" -> anh co khung + do tre
Trang web chi de demo trong mang noi bo / diem phat, KHONG mo ra internet (chua co dang nhap).
"""
import argparse
import html
import shutil
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

import cv2

from bench_m0 import class_names
from yolo_ncnn import YoloNcnn, cpu_temp_c, draw

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"


def capture(path):
    cam = shutil.which("rpicam-still") or shutil.which("libcamera-still")
    if not cam:
        raise RuntimeError("khong thay rpicam-still / libcamera-still (camera chua cai?)")
    subprocess.run([cam, "-n", "-t", "800", "--width", "1640", "--height", "1232", "-o", str(path)],
                   check=True, capture_output=True, timeout=30)


class Demo:
    def __init__(self, imgsz):
        mdir = HERE / "models" / f"best_ncnn_{imgsz}"
        self.det = YoloNcnn(mdir, imgsz)
        self.names = class_names(mdir)
        self.lock = Lock()

    def run(self, image=None):
        with self.lock:  # 1 lan chup/suy luan tai 1 thoi diem
            OUT.mkdir(exist_ok=True)
            src = Path(image) if image else OUT / "cap.jpg"
            t_cap = 0.0
            if not image:
                t0 = time.perf_counter()
                capture(src)
                t_cap = (time.perf_counter() - t0) * 1e3
            t0 = time.perf_counter()
            img = cv2.imread(str(src))
            if img is None:
                raise RuntimeError(f"khong doc duoc anh {src}")
            boxes, t = self.det(img)
            total = (time.perf_counter() - t0) * 1e3
            cv2.imwrite(str(OUT / "demo_latest.jpg"), draw(img, boxes, self.names))
            lops = sorted({self.names.get(b[5], str(b[5])) for b in boxes})
            msg = (f"{len(boxes)} khung la ({', '.join(lops) or 'khong thay la'}) | AI {total:.0f} ms "
                   f"(tien xu ly {t['pre']:.0f}, suy luan {t['infer']:.0f}, hau xu ly {t['post']:.0f})"
                   + (f" | chup {t_cap:.0f} ms" if t_cap else "") + f" | CPU {cpu_temp_c():.0f} do C")
            print(msg)
            return msg


def serve(demo, port):
    state = {"msg": "Bam Chup de bat dau"}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/img"):
                p = OUT / "demo_latest.jpg"
                if not p.exists():
                    self.send_error(404)
                    return
                data = p.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            if self.path.startswith("/chup"):
                try:
                    state["msg"] = demo.run()
                except Exception as e:  # hien loi tren trang thay vi sap server
                    state["msg"] = f"Loi: {e}"
                self.send_response(303)
                self.send_header("Location", "/")
                self.end_headers()
                return
            body = (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                    f"<title>Demo M0</title><body style='font-family:sans-serif;margin:16px;background:#f4f9f4'>"
                    f"<h2 style='color:#1f7a3a'>Tram la ca chua - demo M0</h2>"
                    f"<a href='/chup' style='display:inline-block;padding:12px 24px;background:#2e9e4f;color:#fff;"
                    f"border-radius:8px;text-decoration:none'>Chup</a>"
                    f"<p>{html.escape(state['msg'])}</p>"
                    f"<img src='/img?{time.time():.0f}' style='max-width:100%'></body>").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    print(f"mo http://<dia-chi-Pi>:{port} tren dien thoai/laptop cung mang. Ctrl+C de tat.")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--image")
    ap.add_argument("--imgsz", type=int, default=512)
    ap.add_argument("--web", action="store_true")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    d = Demo(a.imgsz)
    if a.web:
        serve(d, a.port)
    else:
        d.run(a.image)
