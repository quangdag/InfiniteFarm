#!/usr/bin/env python3
"""DASHBOARD NỘI BỘ cho buổi demo/vấn đáp (17/12/2026) – cổng 8005, CHỈ mạng SmartFarm (wlan0), dây LAN laptop
và hotspot iPhone hotspot (laptop + Pi wlan1, 172.20.10.0/28). KHÔNG mở qua Tailscale Funnel. Dữ liệu node là THẬT (~/smartfarm/farm.db do t3/mqtt_logger.py ghi).

Khối: camera trực tiếp (MJPEG ~5 khung/s) + AI 2 tầng trên khung mới nhất mỗi 2 s · hiệu năng Edge (độ trễ AI,
P50/P95 100 lần gần nhất, CPU, nhiệt, RAM, throttle) · node bed1 (online, RSSI, seq, mất gói, boot, số đo, lỗi) ·
nhật ký MQTT 50 tin · bảng thử nhanh (gọi t3/pump_cmd.py) · bảng kết quả kiểm thử (CSV).

An toàn: đăng nhập bằng mật khẩu của app 8003 (app_gia_lap/mat_khau, PBKDF2), khóa 5 phút sau 5 lần sai, cookie
HttpOnly + SameSite=Strict (không đặt Secure vì chạy http trong LAN). AI KHÔNG BAO GIỜ tạo lệnh bơm: chỉ nút bấm
của người đã đăng nhập; node vẫn tự cắt ở 20 s. Lúc dashboard chạy, camera bị giữ: trang 8004 không chụp được.

    venv/bin/python dashboard_noibo.py            (systemd: smartfarm-dash.service)
"""
import collections
import ipaddress
import json
import secrets
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import app_gia_lap as app  # noqa: E402  (dung_mk: cung mat khau voi app 8003)
import camera_on_dinh as cod  # noqa: E402  (KhoaCamera: chi 1 tien trinh dung camera)
import demo_anh_mau as dam  # noqa: E402  (AI 2 tang, ve khung)

PORT = 8005
DB = HERE / "farm.db"
CSV_TEST = HERE / "BieuMau_KetQua_KiemThu.csv"
PUMP = ["/usr/bin/python3", str(HERE / "t3/pump_cmd.py")]
NODE = "bed1"
MANG_CHO_PHEP = [ipaddress.ip_network(n) for n in ("10.42.0.0/24", "192.168.137.0/24", "172.20.10.0/28", "100.64.0.0/10", "127.0.0.0/8")]  # 100.64/10 = may trong tailnet Tailscale
SAI_TOI_DA, KHOA_S, PHIEN_S = 5, 300, 12 * 3600
AI_MOI_S = 2.0


# ---------------------------------------------------------------- camera + AI
class Camera:
    def __init__(self):
        self.jpg, self.ai_jpg, self.ai_kq, self.loi = None, None, None, "đang mở camera"
        self.ms = collections.deque(maxlen=100)
        self.cay = app.tram.cay_theo_app(app.LUONG_CAM, "ca_chua_la")  # cung cay luong 1 tren app
        self.n_khung, self.t_khung = 0, time.time()
        threading.Thread(target=self.quay, daemon=True).start()
        threading.Thread(target=self.chay_ai, daemon=True).start()

    def quay(self):
        # 18/12 do tren Pi: 820x616 5 fps q80 = 76 KB/khung, 3,0 Mbit/s; 640x480 12 fps q60 = 21 KB, 13 khung/s, 2,2 Mbit/s
        # -> muot gap 2,4 lan ma nhe hon cho Wi-Fi SmartFarm (demo khong can day LAN)
        cmd = ["rpicam-vid", "-n", "-t", "0", "--codec", "mjpeg", "--width", "640", "--height", "480",
               "--framerate", "12", "-q", "60", "-o", "-"]
        while True:
            try:
                with cod.KhoaCamera(chup=False):
                    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
                    buf = b""
                    while True:
                        c = p.stdout.read(65536)
                        if not c:
                            break
                        if cod.CAN_CHUP.exists():  # tram luong 1 can chup anh tinh: nhuong camera, chup xong mo lai
                            p.terminate()
                            break
                        buf += c
                        while True:  # tach tung anh JPEG (FFD8 ... FFD9)
                            a = buf.find(b"\xff\xd8")
                            b = buf.find(b"\xff\xd9", a + 2) if a >= 0 else -1
                            if b < 0:
                                break
                            self.jpg, buf = buf[a:b + 2], buf[b + 2:]
                            self.n_khung += 1
                            self.loi = None
                        if len(buf) > 2_000_000:
                            buf = b""
                    p.wait(timeout=5)
                    self.loi = f"rpicam-vid dừng (mã {p.returncode}); thử lại sau 5 s"
            except Exception as ex:
                self.loi = f"camera lỗi: {ex}"[:150]
            time.sleep(5)

    def chay_ai(self):
        import cv2
        import numpy as np
        try:
            ai = dam.AI(10)
        except Exception as ex:
            self.loi = f"không nạp được mô hình: {ex}"[:150]
            return
        while True:
            t0 = time.time()
            jpg = self.jpg
            if jpg:
                try:
                    bgr = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
                    r = ai.chay(self.cay, Path("truc_tiep.jpg"), bgr=bgr)
                    self.ms.append(r["ms"]["tong"])
                    self.ai_jpg = dam.ve(r, 640, f"CAMERA TRỰC TIẾP · {dam.CAY[self.cay][0]}")
                    self.ai_kq = dict(kq=r["kq"], so_la=len(r["la"]), ms=round(r["ms"]["tong"]),
                                      nghi=[dam.TEN_BENH.get(n, n) for n, _ in r["nghi"]])
                except Exception as ex:
                    self.ai_kq = dict(kq=f"AI lỗi: {ex}"[:120], so_la=0, ms=0, nghi=[])
            time.sleep(max(0.2, AI_MOI_S - (time.time() - t0)))


# ---------------------------------------------------------------- he thong
class HeThong:
    def __init__(self):
        self.cpu, self.throttle = None, "?"
        threading.Thread(target=self.do, daemon=True).start()

    @staticmethod
    def stat():
        v = [int(x) for x in Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:]]
        return sum(v), v[3] + v[4]

    def do(self):
        a = self.stat()
        while True:
            time.sleep(2)
            b = self.stat()
            tong = b[0] - a[0]
            self.cpu = round(100 * (1 - (b[1] - a[1]) / tong), 1) if tong else None
            a = b
            try:
                self.throttle = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True,
                                               timeout=3).stdout.strip().split("=")[-1]
            except Exception:
                self.throttle = "?"

    def so(self):
        mem = {ln.split(":")[0]: int(ln.split()[1]) for ln in Path("/proc/meminfo").read_text().splitlines()}
        nhiet = int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
        return dict(cpu=self.cpu, nhiet=round(nhiet, 1), throttle=self.throttle,
                    ram_mb=round((mem["MemTotal"] - mem["MemAvailable"]) / 1024), ram_tong_mb=round(mem["MemTotal"] / 1024))


# ---------------------------------------------------------------- du lieu node that
def db():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=3)


def node_tt():
    if not DB.exists():
        return dict(loi="chưa có farm.db")
    c = db()
    try:
        st = c.execute("SELECT state, ts_pi FROM status WHERE node=? ORDER BY id DESC LIMIT 1", (NODE,)).fetchone()
        t = c.execute("SELECT boot, seq, ts_pi, temp_c, rh, soil_raw, soil_pct, rssi, fw, err, raw FROM telemetry "
                      "WHERE node=? ORDER BY id DESC LIMIT 1", (NODE,)).fetchone()
        mat = None
        if t:
            lo, hi, n = c.execute("SELECT MIN(seq), MAX(seq), COUNT(*) FROM telemetry WHERE node=? AND boot=?",
                                  (NODE, t[0])).fetchone()
            mat = dict(nhan=n, mat=(hi - lo + 1) - n, seq_dau=lo, seq_cuoi=hi)
    finally:
        c.close()
    d = dict(trang_thai=st[0] if st else "?", tt_luc=st[1] if st else None)
    if t:
        try:
            raw = json.loads(t[10] or "{}")
        except ValueError:
            raw = {}
        d.update(boot=t[0], seq=t[1], luc=t[2], cach_s=round(time.time() - t[2]), nhiet=t[3], am=t[4], dat_raw=t[5],
                 dat=t[6], rssi=t[7], fw=t[8], loi=t[9], ph=app.ph_hop_le(raw), sang=app.sang_pct(raw), dht=raw.get("dht"),
                 bom=raw.get("pump"),
                 goi=mat)
    return d


def chi_so_html():
    n = app.node_tt()
    return app.o_cam_bien(app.chi_so(n, app.cay_cua(app.LUONG_CAM)), lien_ket=False) if n else ""


def nhat_ky(n=50):
    if not DB.exists():
        return []
    c = db()
    try:
        rows = c.execute("SELECT ts_pi, 'telemetry', raw FROM telemetry WHERE node=? ORDER BY id DESC LIMIT ?", (NODE, n)).fetchall()
        rows += c.execute("SELECT ts_pi, 'status', state FROM status WHERE node=? ORDER BY id DESC LIMIT ?", (NODE, n)).fetchall()
        rows += c.execute("SELECT ts_pi, 'event', raw FROM event WHERE node=? ORDER BY id DESC LIMIT ?", (NODE, n)).fetchall()
        rows += c.execute("SELECT ts_pi, 'cmd', raw FROM cmd WHERE node=? ORDER BY id DESC LIMIT ?", (NODE, n)).fetchall()
    finally:
        c.close()
    rows.sort(key=lambda r: -r[0])
    return [dict(luc=time.strftime("%H:%M:%S", time.localtime(r[0])), loai=r[1], noi_dung=(r[2] or "")[:200]) for r in rows[:n]]


def bang_test():
    if not CSV_TEST.exists():
        return []
    import csv
    with CSV_TEST.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- bang thu nhanh (lenh bom qua MQTT that)
class Thu:
    NUT = {"tuoi30": "Tưới 30 s (node phải cắt ở 20 s)", "trung_id": "Gửi 2 lệnh trùng id (lần 2: duplicate)",
           "het_han": "Lệnh hết hạn TTL (expired)", "cooldown": "Lệnh 3 s ngay sau lần tưới (cooldown)",
           "dung": "DỪNG bơm", "quet_lai": "Quét lại 6 vùng camera (servo)"}

    def __init__(self):
        self.khoa, self.ket_qua = threading.Lock(), collections.deque(maxlen=8)

    def chay(self, nut):
        if not self.khoa.acquire(blocking=False):
            return False
        threading.Thread(target=self._chay, args=(nut,), daemon=True).start()
        return True

    def _chay(self, nut):
        try:
            if nut == "quet_lai":  # nho tram 8002 quet lai 6 vung (chay nen ~1 phut); khong phai lenh bom
                import urllib.request
                ra = urllib.request.urlopen("http://127.0.0.1:8002/quet-lai", data=b"luong=luong_1", timeout=10).status
                self.ket_qua.appendleft(dict(luc=time.strftime("%H:%M:%S"), nut=self.NUT[nut],
                                             ra=f"trạm nhận lệnh (HTTP {ra}); xem camera trực tiếp, servo quay lần lượt 6 vùng"))
                return
            id_ = secrets.token_hex(4)
            ds = {"tuoi30": [["--on", "30"]], "het_han": [["--on", "3", "--old"]], "cooldown": [["--on", "3"]],
                  "dung": [["--on", "0", "--wait", "3"]],
                  "trung_id": [["--on", "3", "--id", id_], ["--on", "3", "--id", id_]]}[nut]
            out = []
            for a in ds:
                r = subprocess.run(PUMP + ["--node", NODE] + a, capture_output=True, text=True, timeout=60)
                out.append((r.stdout + r.stderr).strip()[-600:])
            self.ket_qua.appendleft(dict(luc=time.strftime("%H:%M:%S"), nut=self.NUT[nut], ra="\n".join(out)))
        except Exception as ex:
            self.ket_qua.appendleft(dict(luc=time.strftime("%H:%M:%S"), nut=self.NUT[nut], ra=f"lỗi: {ex}"))
        finally:
            self.khoa.release()


# ---------------------------------------------------------------- dang nhap
class Phien:
    def __init__(self):
        self.ds, self.sai, self.khoa_den = {}, 0, 0

    def tao(self):
        tok = secrets.token_urlsafe(32)
        self.ds[tok] = time.time() + PHIEN_S
        return tok

    def hop_le(self, tok):
        return bool(tok) and self.ds.get(tok, 0) > time.time()


TRANG = """<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Bảng điều khiển trạm – Smart Farm Group 2</title><style>%CSS%
main.luoi-lon{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px;margin-top:14px}
.the{border-radius:24px;padding:18px}.the h2{font-size:17px;margin:0 0 12px;letter-spacing:-.01em}
.the img{width:100%;border-radius:16px;background:#000;min-height:120px;display:block}
.the td,.the th{vertical-align:top}#hn th,#node th{font-weight:500;color:var(--phu);width:42%}
.ok{color:var(--tot);font-weight:600}.xau{color:var(--xau);font-weight:600}
.the button,.the select{font:inherit;font-size:15px;padding:9px 14px;margin:3px;border-radius:12px;border:0;background:var(--ke);color:var(--muc);cursor:pointer}
pre{white-space:pre-wrap;font-size:12px;margin:4px 0;background:var(--ke);padding:8px;border-radius:10px}
#log td{font:12px ui-monospace,Menlo,monospace}.event{background:rgba(239,176,42,.16)}
.chip-tren{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.chip-tren span{border-radius:999px;padding:6px 12px;font-size:14px}
</style><body class=tot><div class=nen aria-hidden=true></div><div class=khung style="max-width:1400px">
<div class=dau-trang><div><h1 class=lon style="font-size:clamp(28px,4vw,40px)">Bảng điều khiển trạm</h1>
<div class=chip-tren><span class=kinh><b>Group 2</b></span><span class=kinh>Trạm luống 1 (bed1): số thật</span><span class=kinh id=gio></span></div></div>
<form method=post action=/dang-xuat><button class=nut-chu>Đăng xuất</button></form></div>
<div class=luoi id=chiso></div>
<main class=luoi-lon>
<div class="the kinh"><h2>Camera trực tiếp</h2><img src="/stream" alt="Luồng camera trực tiếp từ Pi"><div id=camloi class=xau></div></div>
<div class="the kinh"><h2>AI 2 tầng trên khung mới nhất (mỗi 2 s)</h2><img id=ai alt="Khung mới nhất có khung lá và nhãn AI">
<div id=aikq></div><form method=post action=/cay>Cây: <select name=cay onchange=this.form.submit()>%CAY%</select></form></div>
<div class="the kinh"><h2>Hiệu năng Edge (Pi 4)</h2><table id=hn></table></div>
<div class="the kinh"><h2>Node bed1</h2><table id=node></table></div>
<div class="the kinh"><h2>Bảng thử nhanh (lệnh bơm thật qua MQTT)</h2><div id=nut>%NUT%</div><div id=thu></div></div>
<div class="the kinh"><h2>Nhật ký MQTT (50 tin)</h2><div style="max-height:420px;overflow:auto"><table id=log></table></div></div>
<div class="the kinh" style="grid-column:1/-1"><h2>Kết quả kiểm thử (BieuMau_KetQua_KiemThu.csv)</h2><div style="overflow:auto"><table id=test></table></div></div>
</main></div><script>
const e=s=>String(s??'—').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const dong=(k,v,c='')=>`<tr><th>${e(k)}</th><td class="${c}">${e(v)}</td></tr>`;
async function nap(){try{const r=await fetch('/api');if(r.status==401){location='/';return}const d=await r.json();
gio.textContent='Giờ Pi: '+d.gio+(d.gio_ok?'':' (chưa đồng bộ)');chiso.innerHTML=d.chiso;
camloi.textContent=d.cam.loi||'';ai.src='/ai.jpg?'+Date.now();
const k=d.cam.ai;aikq.innerHTML=k?`<b>${e(k.kq)}</b> · ${k.so_la} lá · ${k.ms} ms${k.nghi.length?' · nghi: '+e(k.nghi.join(', ')):''}`:'đang nạp mô hình…';
const h=d.hn;hn.innerHTML=dong('Độ trễ AI lần cuối',k?k.ms+' ms':'—')+dong(`P50 / P95 (${d.cam.n} lần)`,`${d.cam.p50??'—'} / ${d.cam.p95??'—'} ms`)
+dong('Camera',d.cam.fps+' khung/s')+dong('CPU',h.cpu+' %')+dong('Nhiệt SoC',h.nhiet+' °C',h.nhiet>=80?'xau':'')
+dong('RAM',`${h.ram_mb} / ${h.ram_tong_mb} MB`)+dong('Throttle',h.throttle,h.throttle=='0x0'?'ok':'xau');
const n=d.node;const on=n.trang_thai=='online'&&n.cach_s<30;
node.innerHTML=dong('Trạng thái',on?'ONLINE':'OFFLINE ('+n.trang_thai+')',on?'ok':'xau')+dong('Tin cuối',n.cach_s!=null?n.cach_s+' s trước':'—')
+dong('RSSI',n.rssi!=null?n.rssi+' dBm':'—')+dong('boot / seq',`${n.boot} / ${n.seq}`)
+dong('Gói (boot này)',n.goi?`nhận ${n.goi.nhan}, mất ${n.goi.mat}`:'—',n.goi&&n.goi.mat?'xau':'')
+dong('Nhiệt / ẩm',`${n.nhiet??'—'} °C / ${n.am??'—'} % (DHT ${n.dht??'?'})`)+dong('Đất',`${n.dat??'—'} % (raw ${n.dat_raw??'—'})`)
+dong('Ánh sáng',n.sang!=null?n.sang+' %':'—')+dong('pH',n.ph??'chưa gắn que đo')+dong('Relay bơm',n.bom?'BẬT':'tắt',n.bom?'xau':'')+dong('fw',n.fw)+dong('Lỗi',n.loi||'không',n.loi?'xau':'ok');
log.innerHTML=d.log.map(x=>`<tr class="${x.loai=='event'||x.loai=='cmd'?'event':''}"><td>${x.luc}</td><td>${x.loai}</td><td>${e(x.noi_dung)}</td></tr>`).join('');
thu.innerHTML=(d.thu_dang?'<p>Đang chạy lệnh…</p>':'')+d.thu.map(x=>`<p><b>${x.luc} ${e(x.nut)}</b><pre>${e(x.ra)}</pre></p>`).join('');
const t=d.test;test.innerHTML=t.length?'<tr>'+Object.keys(t[0]).map(c=>`<th>${e(c)}</th>`).join('')+'</tr>'+t.map(r=>'<tr>'+Object.values(r).map(v=>`<td>${e(v)}</td>`).join('')+'</tr>').join(''):'<tr><td>chưa chép file CSV lên Pi</td></tr>';
}catch(x){}}
async function bam(n){if(!confirm('Gửi lệnh: '+n+'?'))return;await fetch('/thu',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'nut='+n});nap()}
nap();setInterval(nap,2000);</script></html>"""

def dang_nhap(loi=""):
    return app.trang_dang_nhap(loi).replace("Group 2 · Thiết kế hệ thống nhúng &amp; IoT<br>ĐH Bách khoa Đà Nẵng",
                                            "Group 2 · Bảng điều khiển trạm. Dùng mật khẩu của app khách hàng.")


def chay():
    cam, ht, thu, phien = Camera(), HeThong(), Thu(), Phien()

    def p(v):
        v = sorted(v)
        return round(v[min(len(v) - 1, int(len(v) * 0.95))]) if v else None

    class H(BaseHTTPRequestHandler):
        def tra(self, data, kieu="text/html; charset=utf-8", ma=200, cookie=None):
            b = data.encode() if isinstance(data, str) else data
            self.send_response(ma)
            self.send_header("Content-Type", kieu)
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            if cookie is not None:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(b)

        def ve_dau(self, cookie=None):
            self.send_response(303)
            self.send_header("Location", "/")
            if cookie is not None:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()

        def cho_phep(self):
            ip = ipaddress.ip_address(self.client_address[0])
            if not any(ip in n for n in MANG_CHO_PHEP):
                self.tra("chỉ mở trong mạng SmartFarm / dây LAN", ma=403)
                return False
            return True

        def dang_nhap_roi(self):
            c = SimpleCookie(self.headers.get("Cookie", ""))
            return phien.hop_le(c["dash"].value if "dash" in c else "")

        def form(self):
            n = min(int(self.headers.get("Content-Length", 0) or 0), 4096)
            return {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}

        def do_GET(self):
            if not self.cho_phep():
                return
            if not self.dang_nhap_roi():
                return self.tra(dang_nhap(), ma=200 if self.path == "/" else 401)
            if self.path == "/":
                cay = "".join(f"<option value={k}{' selected' if k == cam.cay else ''}>{v[0]}</option>" for k, v in dam.CAY.items())
                nut = "".join(f"<button onclick=\"bam('{k}')\">{v}</button>" for k, v in Thu.NUT.items())
                return self.tra(TRANG.replace("%CSS%", app.CSS).replace("%CAY%", cay).replace("%NUT%", nut))
            if self.path.startswith("/ai.jpg"):
                return self.tra(cam.ai_jpg or b"", "image/jpeg") if cam.ai_jpg else self.tra("", ma=204)
            if self.path == "/stream":
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=khung")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                # Wi-Fi cham: dem gui nho + gui ngay -> chi xep hang vai khung, khong tre dan (luon gui khung moi nhat)
                self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 64 * 1024)
                cu = None
                try:
                    while True:
                        j = cam.jpg
                        if j is not None and j is not cu:
                            cu = j
                            self.wfile.write(b"--khung\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                             + str(len(j)).encode() + b"\r\n\r\n" + j + b"\r\n")
                        time.sleep(0.03)
                except (BrokenPipeError, ConnectionResetError):
                    return
            if self.path == "/api":
                v = list(cam.ms)
                now = time.time()
                fps = round(cam.n_khung / max(1e-3, now - cam.t_khung), 1)
                cam.n_khung, cam.t_khung = 0, now
                d = dict(gio=time.strftime("%d/%m %H:%M:%S"), gio_ok=bool(dam_time_ok()),
                         cam=dict(loi=cam.loi, ai=cam.ai_kq, n=len(v), fps=fps,
                                  p50=round(sorted(v)[len(v) // 2]) if v else None, p95=p(v)),
                         hn=ht.so(), node=node_tt(), log=nhat_ky(), thu=list(thu.ket_qua), thu_dang=thu.khoa.locked(),
                         test=bang_test(), chiso=chi_so_html())
                return self.tra(json.dumps(d, ensure_ascii=False), "application/json")
            self.tra("không có", ma=404)

        def do_POST(self):
            if not self.cho_phep():
                return
            if self.path == "/dang-nhap":
                f = self.form()
                if time.time() < phien.khoa_den:
                    return self.tra(dang_nhap("Sai quá 5 lần, chờ 5 phút."), ma=429)
                if app.dung_mk(f.get("mk", "")):
                    phien.sai = 0
                    return self.ve_dau(f"dash={phien.tao()}; HttpOnly; SameSite=Strict; Path=/; Max-Age={PHIEN_S}")
                phien.sai += 1
                if phien.sai >= SAI_TOI_DA:
                    phien.sai, phien.khoa_den = 0, time.time() + KHOA_S
                return self.tra(dang_nhap("Sai mật khẩu."), ma=401)
            if not self.dang_nhap_roi():
                return self.tra("cần đăng nhập", ma=401)
            if self.path == "/dang-xuat":
                c = SimpleCookie(self.headers.get("Cookie", ""))
                phien.ds.pop(c["dash"].value if "dash" in c else "", None)
                return self.ve_dau("dash=; Max-Age=0; Path=/")
            if self.path == "/cay":
                c = self.form().get("cay")
                if c in dam.CAY:
                    cam.cay = c
                return self.ve_dau()
            if self.path == "/thu":
                n = self.form().get("nut")
                if n not in Thu.NUT:
                    return self.tra("nút lạ", ma=400)
                return self.tra("ok") if thu.chay(n) else self.tra("đang chạy lệnh khác", ma=409)
            self.tra("không có", ma=404)

        def log_message(self, *a):
            pass

    print(f"san sang: 0.0.0.0:{PORT} (chi nhan {', '.join(map(str, MANG_CHO_PHEP))})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()


def dam_time_ok():
    try:
        import tram_gia_lap as tram
        return tram.time_ok()
    except Exception:
        return False


if __name__ == "__main__":
    chay()
