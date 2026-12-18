#!/usr/bin/env python3
"""CAMERA THẬT – chụp cây thật bằng Pi Camera, chạy AI 2 tầng, lưu ảnh + kết quả làm DỮ LIỆU TEST (HANDOFF mục 2:
ảnh nhóm tự chụp CHỈ dùng để kiểm thử, KHÔNG BAO GIỜ đưa vào train). Người dùng gán nhãn từng lần chụp
(Khỏe / Có vấn đề / Không rõ) để tính báo nhầm, bỏ sót thật ở Step 6.

Trang cổng 8004 (127.0.0.1): chọn cây (cà chua / ớt / dưa leo) → "Chụp & chạy AI" → ảnh có khung lá, kết luận,
độ trễ từng phần → bấm nhãn. Kết quả: ~/smartfarm/anh_that_12-12/{goc,khung}/*.jpg + ket_qua.csv
Kéo về laptop: scp -r pi@raspberrypi.local:smartfarm/anh_that_12-12 "60_Step6_KiemThu_DanhGia/ketqua/"

    venv/bin/python demo_camera_that.py bat | tat | chup <cay> [--xoay] [--mot-anh]   (mac dinh: che do on dinh)     (ssh -N -L 8004:127.0.0.1:8004 pi@raspberrypi.local)
"""
import csv
import html
import os
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import demo_anh_mau as dam  # noqa: E402  (AI 2 tang, ve khung)
import tram_gia_lap as tram  # noqa: E402  (kiem tra chat luong anh, time_ok)
import camera_on_dinh as cod  # noqa: E402  (che do on dinh: khoa AWB, chong soc 50 Hz, 3 khung + bo phieu 2/3)
import pipeline_v2  # noqa: E402  (demo pipeline v2 12/12: loc la mep/nho/chong + luat ket luan khung; mo hinh giu nguyen)

OUT = HERE / "anh_that_12-12"
CSV = OUT / "ket_qua.csv"
RUN = HERE / "demo_camera_that"
PORT = 8004
COT = ["id", "thoi_diem", "time_ok", "cay", "file", "rong", "cao", "sang", "net", "chat_luong", "ket_luan", "p_benh_max",
       "so_la", "n_co_van_de", "n_khong_chac", "n_khoe", "benh_nghi_ngo", "ms_chup", "ms_ai", "mo_hinh", "nhan_nguoi",
       "che_do", "awb", "phieu_3_khung"]
NHAN = {"khoe": "Khỏe", "benh": "Có vấn đề", "khong_ro": "Không rõ"}
e = html.escape


def doc_csv():
    if not CSV.exists():
        return []
    with open(CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ghi_csv(rows):
    tmp = CSV.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COT)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(CSV)


class May:
    def __init__(self, k):
        for d in (OUT / "goc", OUT / "khung", RUN):
            d.mkdir(parents=True, exist_ok=True)
        self.ai, self.khoa, self.moi = dam.AI(k), threading.Lock(), None

    def chup(self, cay, xoay=False, on_dinh=True, awb="indoor"):
        import cv2
        with self.khoa:
            rows = doc_csv()
            i = max([int(r["id"]) for r in rows] or [0]) + 1
            ten = f"{time.strftime('%Y%m%d_%H%M%S')}_{cay}_{i:03d}.jpg"
            f = OUT / "goc" / ten
            phieu = ""
            if on_dinh:      # 3 khung 1640x1232, AWB khoa, chong soc 50 Hz, bo phieu 2/3 (camera_on_dinh.py)
                kq = cod.chay(self.ai, cay, f, xoay, awb, tram.chat_luong, tram.KHONG_DAT, tram.KHONG_LA,
                              "CAMERA PI THẬT – ảnh test")
                ms_chup, sang, net, loi, bgr = kq["ms_chup"], kq["sang"], kq["net"], kq["loi"], kq["bgr"]
                phieu = " | ".join(kq["phieu"])
                (OUT / "khung" / ten).write_bytes(kq["anh_ghep"])
            else:            # che do cu: 1 anh 8 MP, AWB tu dong
                t0 = time.time()
                cod.chup_1(f, xoay)
                ms_chup = (time.time() - t0) * 1000
                bgr = cv2.imread(str(f))
                sang, net, loi = tram.chat_luong(bgr)
                if loi:
                    kq = dict(bgr=bgr, la=[], kq=f"{tram.KHONG_DAT} ({loi})", p=None, nghi=[], ms=dict(tong=0.0))
                else:
                    kq = pipeline_v2.chay(self.ai, cay, f)     # demo pipeline v2 (12/12)
                    if kq["kq"] == dam.KHONG:
                        kq["kq"] = tram.KHONG_LA
                (OUT / "khung" / ten).write_bytes(dam.ve(kq, 1100, f"CAMERA PI THẬT – ảnh test, không train · {pipeline_v2.TEN}"))
            dem = {k: sum(x["kq"] == k for x in kq["la"]) for k in (dam.BENH, dam.NGO, dam.KHOE)}
            rows.append(dict(id=i, thoi_diem=time.strftime("%Y-%m-%d %H:%M:%S"), time_ok=int(tram.time_ok()), cay=cay, file=ten,
                             rong=bgr.shape[1], cao=bgr.shape[0], sang=round(sang, 1), net=round(net, 1),
                             chat_luong=loi or "đạt", ket_luan=kq["kq"], p_benh_max="" if kq["p"] is None else round(kq["p"], 3),
                             so_la=len(kq["la"]), n_co_van_de=dem[dam.BENH], n_khong_chac=dem[dam.NGO], n_khoe=dem[dam.KHOE],
                             benh_nghi_ngo=" | ".join(dam.TEN_BENH.get(n, n) for n, _ in kq["nghi"]),
                             ms_chup=round(ms_chup), ms_ai=round(kq["ms"]["tong"], 1),
                             mo_hinh=f"tang1_v2 + {dam.CAY[cay][1]} (NCNN FP16)", nhan_nguoi="",
                             che_do="ổn định 3 khung" if on_dinh else "1 ảnh 8 MP", awb=awb if on_dinh else "auto",
                             phieu_3_khung=phieu))
            ghi_csv(rows)
            self.moi = (i, kq)
            print(time.strftime("%H:%M:%S"), ten, kq["kq"], f"{kq['ms']['tong']:.0f} ms", flush=True)
            return i

    def gan_nhan(self, i, nhan):
        with self.khoa:
            rows = doc_csv()
            for r in rows:
                if r["id"] == str(i):
                    r["nhan_nguoi"] = nhan
            ghi_csv(rows)


CSS = dam.CSS + """.khung{max-width:1150px;margin:auto;padding:16px}.nut{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
select,button{font:inherit;padding:10px 16px;border-radius:10px}button{border:0;background:#1f8a4c;color:#fff;cursor:pointer}
button.phu{background:#5f6b66}button.do{background:#c62828}.loi{background:#fde8e8;border:1px solid #f0a0a0;padding:8px 12px;border-radius:8px}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:3px 8px 3px 0;font-size:15px}"""


def trang(may, loi="", cay="ca_chua_la", xoay=False, on_dinh=True, awb="indoor"):
    rows = doc_csv()
    moi = rows[-1] if rows else None
    chon = "".join(f"<option value={k} {'selected' if k == cay else ''}>{v[0]}</option>" for k, v in dam.CAY.items())
    the = ""
    if moi:
        nhan = moi["nhan_nguoi"]
        the = (f"<div class=the><img src='/anh/{e(moi['file'])}' alt='Ảnh chụp mới nhất có khung lá'>"
               f"<p>#{moi['id']} · {e(moi['thoi_diem'])} · {e(dam.CAY[moi['cay']][0])}: <b style='color:"
               f"{dam.MAU.get(moi['ket_luan'], '#5f6b66')}'>{e(moi['ket_luan'])}</b> · {moi['so_la']} lá "
               f"({moi['n_co_van_de']} có vấn đề, {moi['n_khong_chac']} không chắc, {moi['n_khoe']} khỏe) · "
               f"chụp {moi['ms_chup']} ms, AI {moi['ms_ai']} ms · sáng {moi['sang']}, nét {moi['net']}</p>"
               + (f"<p>Chế độ ổn định (AWB {e(moi.get('awb') or '')}): 3 khung = {e(moi['phieu_3_khung'])} → bỏ phiếu 2/3: "
                  f"<b>{e(moi['ket_luan'])}</b></p>" if moi.get("phieu_3_khung") else "")
               + (f"<p>Bệnh nghi ngờ: {e(moi['benh_nghi_ngo'])}</p>" if moi["benh_nghi_ngo"] else "") +
               f"<form method=post action=/nhan class=nut><input type=hidden name=id value={moi['id']}>"
               f"<b>Người xem thấy cây này:</b> <button name=nhan value=khoe>Khỏe</button>"
               f"<button name=nhan value=benh class=do>Có vấn đề</button><button name=nhan value=khong_ro class=phu>Không rõ</button>"
               f"<span>{'Đã ghi: ' + e(NHAN.get(nhan, nhan)) if nhan else 'Chưa gán nhãn'}</span></form></div>")
    ls = "".join(f"<tr><td>{r['id']}<td>{e(r['thoi_diem'][11:])}<td>{e(dam.CAY[r['cay']][0])}<td>{e(r['ket_luan'])}"
                 f"<td>{r['so_la']}<td>{r['ms_ai']}<td>{e(NHAN.get(r['nhan_nguoi'], '—'))}" for r in reversed(rows[-15:]))
    co_nhan = [r for r in rows if r["nhan_nguoi"] in ("khoe", "benh") and r["ket_luan"] in (dam.BENH, dam.KHOE, dam.NGO)]
    kh = [r for r in co_nhan if r["nhan_nguoi"] == "khoe"]
    be = [r for r in co_nhan if r["nhan_nguoi"] == "benh"]
    tom = (f"Đã gán nhãn {len(co_nhan)} ảnh có kết luận: báo nhầm {sum(r['ket_luan'] == dam.BENH for r in kh)}/{len(kh)} ảnh khỏe; "
           f"bắt được {sum(r['ket_luan'] == dam.BENH for r in be)}/{len(be)} ảnh có vấn đề.") if co_nhan else ""
    return (f"<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>Camera thật – AI 2 tầng</title><style>{CSS}</style><div class=mau style='background:#1f6b3f'>CAMERA PI THẬT · "
            f"ảnh lưu làm dữ liệu TEST (không train) · {len(rows)} ảnh đã chụp</div><div class=khung><h1>Chụp cây thật – AI 2 tầng trên Pi</h1>"
            + (f"<p class=loi>{e(loi)}</p>" if loi else "") +
            f"<form method=post action=/chup class=nut><label>Cây: <select name=cay>{chon}</select></label>"
            f"<label><input type=checkbox name=xoay value=1 {'checked' if xoay else ''}> Xoay ảnh 180° (camera lắp ngược)</label>"
            f"<label><input type=checkbox name=on_dinh value=1 {'checked' if on_dinh else ''}> Chế độ ổn định "
            f"(3 ảnh, bỏ phiếu 2/3)</label><label>Cân bằng trắng: <select name=awb>"
            + "".join(f"<option {'selected' if a == awb else ''}>{a}</option>" for a in cod.AWB_CHON) + "</select></label>"
            f"<button>📷 Chụp &amp; chạy AI</button><small>(khoảng 4–5 giây)</small></form>"
            f"<p><small><b>{e(pipeline_v2.TEN)}</b>: bỏ lá bị mép ảnh cắt, lá nhỏ hơn 1,5 % ảnh, lá chồng lên lá lớn hơn; "
            "chỉ kết luận 'Có vấn đề' khi ≥ 2 lá có vấn đề (hoặc ảnh cận 1–2 lá), 1 lá lẻ → 'Không chắc chắn'. "
            "Chế độ ổn định thêm: khóa cân bằng trắng, chống sọc đèn 50 Hz, bỏ phiếu 3 ảnh. Mô hình AI và ngưỡng KHÔNG đổi; "
            f"số KPI trong báo cáo đo bằng pipeline gốc. Đặt camera cách cây 40–60 cm để thấy trọn lá.</small></p>{the}"
            f"<p>{e(tom)}</p><div class=the><h3>Các lần chụp gần đây</h3><table><tr><th>#<th>Giờ<th>Cây<th>Kết luận<th>Số lá"
            f"<th>AI ms<th>Nhãn người</tr>{ls}</table></div></div></html>")


def web(may, host):
    cd = cod.doc_cai_dat()
    st = {"cay": "ca_chua_la", "xoay": cd["xoay"], "on_dinh": cd["on_dinh"], "awb": cd["awb"]}

    class H(BaseHTTPRequestHandler):
        def tra(self, data, kieu="text/html; charset=utf-8"):
            self.send_response(200)
            self.send_header("Content-Type", kieu)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def ve(self):
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            p = self.path.split("?")[0]
            if p == "/":
                return self.tra(trang(may, st.pop("loi", ""), st["cay"], st["xoay"], st["on_dinh"], st["awb"]).encode())
            ten = p[len("/anh/"):]
            if p.startswith("/anh/") and "/" not in ten and (OUT / "khung" / ten).exists():
                return self.tra((OUT / "khung" / ten).read_bytes(), "image/jpeg")
            self.send_error(404)

        def do_POST(self):
            n = min(int(self.headers.get("Content-Length") or 0), 400)
            f = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}
            if self.path == "/chup" and f.get("cay") in dam.CAY:
                st["cay"], st["xoay"], st["on_dinh"] = f["cay"], f.get("xoay") == "1", f.get("on_dinh") == "1"
                st["awb"] = f.get("awb") if f.get("awb") in cod.AWB_CHON else "indoor"
                cod.ghi_cai_dat(xoay=st["xoay"], awb=st["awb"], on_dinh=st["on_dinh"])   # tram luong ot dung chung
                try:
                    may.chup(f["cay"], st["xoay"], st["on_dinh"], st["awb"])
                except Exception as ex:
                    st["loi"] = f"Không chụp được: {ex}"
                    print("loi chup:", repr(ex), flush=True)
                return self.ve()
            if self.path == "/nhan" and f.get("nhan") in NHAN and f.get("id", "").isdigit():
                may.gan_nhan(f["id"], f["nhan"])
                return self.ve()
            self.send_error(400)

        def log_message(self, *a):
            pass

    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    print(f"san sang: {host}:{PORT}", flush=True)
    ThreadingHTTPServer((host, PORT), H).serve_forever()


def pid_song():
    try:
        pid = int((RUN / "web.pid").read_text())
        return pid if Path(__file__).name in Path(f"/proc/{pid}/cmdline").read_text() else None
    except (OSError, ValueError):
        return None


def main():
    lenh = sys.argv[1] if len(sys.argv) > 1 else ""
    if lenh == "bat":
        if pid_song():
            sys.exit("dang chay roi")
        RUN.mkdir(exist_ok=True)
        with open(RUN / "web.log", "a") as log:
            p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "web"] + sys.argv[2:3], stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        (RUN / "web.pid").write_text(str(p.pid))
        for _ in range(80):
            time.sleep(0.25)
            if "san sang" in (RUN / "web.log").read_text()[-2000:]:
                return print(f"DA BAT camera that, cong {PORT}")
            if p.poll() is not None:
                break
        sys.exit("khong bat duoc:\n" + (RUN / "web.log").read_text()[-1500:])
    if lenh == "tat":
        pid = pid_song()
        if pid:
            os.kill(pid, signal.SIGTERM)
            print("da tat camera that")
        return (RUN / "web.pid").unlink(missing_ok=True)
    if lenh == "web":
        return web(May(10), "0.0.0.0" if "--mo-mang" in sys.argv else "127.0.0.1")
    if lenh == "chup":  # thu nhanh tren dong lenh: chup <cay>
        cd = cod.doc_cai_dat()
        May(10).chup(sys.argv[2] if len(sys.argv) > 2 else "ca_chua_la", "--xoay" in sys.argv or cd["xoay"],
                     "--mot-anh" not in sys.argv, cd["awb"])
        return print(open(CSV, encoding="utf-8").read().splitlines()[-1])
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
