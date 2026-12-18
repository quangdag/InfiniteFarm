#!/usr/bin/env python3
"""APP TỐI THIỂU – BẢN DEMO 12/12 trên dữ liệu GIẢ LẬP (trạm = tram_gia_lap.py, cảm biến = gia_lap_node.py).
Không đưa số ở đây vào báo cáo/ketqua. HANDOFF mục 11 rút gọn, chỉ thư viện chuẩn Python, chỉ mở trong LAN/qua ssh -L.

Màn hình: Đăng nhập · Vườn của tôi (thẻ mỗi luống xanh/vàng/đỏ + 1 câu "việc cần làm") · Chi tiết luống (ảnh mới nhất có
khung, kết quả, phiên bản mô hình, cảm biến 24 h, nút Đúng/Sai lưu kèm phiên bản mô hình, tưới tay có xác nhận).
17/12 (demo Nhúng & IoT): cảm biến + lệnh bơm lấy từ NODE THẬT bed1 (~/smartfarm/farm.db, broker thật theo ~/smartfarm/.env);
ảnh luống vẫn là ảnh có sẵn của tram_gia_lap.py (camera dành cho dashboard_noibo.py). Giao diện ghi rõ phần nào thật/giả lập.
An toàn: mật khẩu băm PBKDF2-SHA256 (lưu ngoài git, quyền 600), cookie HttpOnly + SameSite=Strict (+ Secure khi vào bằng HTTPS *.ts.net), khóa 5 phút
sau 5 lần sai, mã CSRF cho mọi form. Tưới tay gửi tới node THẬT bed1 qua t3/pump_cmd.py, tối đa 20 s; AI không
bao giờ tự tưới. Giao diện 17/12: kính mờ kiểu Apple, 5 chỉ số (nhiệt, ẩm KK, ẩm đất, ánh sáng, pH) bằng lời dễ hiểu.

Chạy trên Pi (~/smartfarm/app_gia_lap.py):
    venv/bin/python app_gia_lap.py dat-mat-khau      (một lần; tự gõ mật khẩu, không hiện ra màn hình)
    venv/bin/python app_gia_lap.py bat | tat          cổng 8003 trên 127.0.0.1 -> ssh -N -L 8003:127.0.0.1:8003 pi@...
"""
import argparse
import getpass
import hashlib
import hmac
import html
import json
import os
import secrets
import signal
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
import tram_gia_lap as tram  # noqa: E402  (ten luong, mau trang thai)

RUN = HERE / "app_gia_lap"
MK = RUN / "mat_khau"
APP_DB = RUN / "app_gia_lap.db"
PORT = 8003
SAI_TOI_DA, KHOA_S, PHIEN_S = 5, 300, 12 * 3600
TUOI_MAX_S = 20
DB_THAT, NODE_THAT = HERE / "farm.db", "bed1"   # node ESP32 that tren PCB (t3/mqtt_logger.py ghi)
LUONG_CAM = "luong_1"                            # luong 1 = luong that: node bed1 + camera chup tu tren cao
QUET_S = 120                                     # "Them luong": node gui so trong 2 phut gan nhat ma chua gan luong
# Cookie Secure chi khi vao bang HTTPS (tailscale serve, ten *.ts.net); LAN http giu khong Secure (iPhone bo cookie Secure tren http)
APP_HTTPS = os.environ.get("APP_HTTPS") == "1"
AM_NAM = 80                                      # do am khong khi >= 80 % + AI nghi benh -> goi y chong nam (chi hien thi)
# Ho so cay theo luong (17/12, nguon: nhat ky 17/12 + Step6): node dung dry/wet (tuoi tu dong) va hot/cool (mai che);
# app dung nhiet/ph de bao muc. Dat % la thang tuong doi cua cam bien dien tro, tu suy theo dac tinh cay (ot so ung).
CAY = {"ca_chua": dict(ten="Cà chua", dry=35, wet=55, hot=32, cool=28, nhiet=(18, 27), ph=(6.0, 6.5)),
       "ot": dict(ten="Ớt", dry=25, wet=45, hot=32, cool=28, nhiet=(18, 28), ph=(6.0, 6.5)),
       "dua_leo": dict(ten="Dưa leo", dry=40, wet=60, hot=35, cool=31, nhiet=(18, 30), ph=(6.0, 7.5))}
CAY_MAC_DINH = "ca_chua"
# tu kiem: moi ho so phai qua duoc applyProfile() cua firmware 0.4.2 (khong thi node tu choi ca goi)
assert all(10 <= p["dry"] <= 55 and p["dry"] + 10 <= p["wet"] < 65 and 28 <= p["hot"] <= 40
           and p["hot"] - 8 <= p["cool"] <= p["hot"] - 2 for p in CAY.values())
VIEC = {tram.DO: "Ngắt bỏ lá có đốm, tưới gốc thay vì tưới lên lá; hỏi người có chuyên môn trước khi phun thuốc.",
        tram.VANG: "Theo dõi thêm, xem lại kết quả ở lần chụp sau.",
        tram.XANH: "Không cần làm gì.",
        tram.XAM: "Chưa đủ dữ liệu: chờ thêm vòng chụp."}
e = html.escape


# ---------------------------------------------------------------- mat khau, phien
def bam(mk, muoi=None, vong=300_000):
    muoi = muoi or secrets.token_bytes(16)
    return f"pbkdf2_sha256${vong}${muoi.hex()}${hashlib.pbkdf2_hmac('sha256', mk.encode(), muoi, vong).hex()}"


def dung_mk(mk):
    try:
        _, vong, muoi, h = MK.read_text().strip().split("$")
    except (OSError, ValueError):
        return False
    return hmac.compare_digest(bam(mk, bytes.fromhex(muoi), int(vong)), f"pbkdf2_sha256${vong}${muoi}${h}")


class Phien:
    def __init__(self):
        self.ds, self.sai, self.khoa_den, self.lock = {}, 0, 0.0, threading.Lock()

    def tao(self):
        tok = secrets.token_urlsafe(32)
        with self.lock:
            self.ds[tok] = (time.time() + PHIEN_S, secrets.token_urlsafe(16))
        return tok

    def lay(self, tok):
        with self.lock:
            v = self.ds.get(tok or "")
            if v and v[0] > time.time():
                return v
            self.ds.pop(tok or "", None)
            return None

    def xoa(self, tok):
        with self.lock:
            self.ds.pop(tok or "", None)


# ---------------------------------------------------------------- du lieu
def ro(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)


def db_tram():
    """DB tram dang chay (bo anh demo hoac day du): file moi ghi gan nhat."""
    ds = [p for p in (tram.RUN / "tram_that.db", tram.RUN / "tram_gia_lap_demo.db", tram.RUN / "tram_gia_lap.db")
          if p.exists()]
    return max(ds, key=lambda p: max(p.stat().st_mtime, (p.parent / (p.name + "-wal")).stat().st_mtime
                                     if (p.parent / (p.name + "-wal")).exists() else 0)) if ds else None


def vong_moi(lg, n=1):
    f = db_tram()
    if not f:
        return []
    return ro(f).execute("SELECT id,ts,time_ok,anh,nguon,chat_luong,ket_luan,p_max,so_la,nghi,ms,trang_thai,mo_hinh "
                         "FROM vong WHERE luong=? ORDER BY id DESC LIMIT ?", (lg, n)).fetchall()


def vung_gan(lg):
    """Ket qua moi nhat cua tung vung camera (tram quet lan luot, 18/12): (vung moi nhat, {i: (ket_luan, vung)})."""
    f = db_tram()
    if not f:
        return None, {}
    try:
        rows = ro(f).execute("SELECT ket_luan, vung FROM vong WHERE luong=? AND vung IS NOT NULL ORDER BY id DESC LIMIT 40",
                             (lg,)).fetchall()
    except sqlite3.OperationalError:  # DB cu chua co cot vung
        return None, {}
    moi, ds = None, {}
    for kl, vj in rows:
        try:
            v = json.loads(vj)
        except ValueError:
            continue
        moi = moi or v
        ds.setdefault(v["i"], (kl, v))
    return moi, ds


def sang_pct(raw):
    """Anh sang 0-100 %: BH1750 (lux, J7) neu co, khong thi quang tro J11 (do 17/12: che tay ~3800, phong 2600-3700,
    den flash 0-180 -> raw cang nho cang sang)."""
    lux = raw.get("lux")
    if isinstance(lux, (int, float)) and lux >= 0:
        return min(100.0, lux / 10)  # shortcut: 1000 lux = 100 %, chinh lai khi gan BH1750 that
    r = raw.get("light_raw")
    return None if not isinstance(r, (int, float)) or r < 0 else round((4095 - r) / 4095 * 100)


def ph_hop_le(raw):
    """pH chi tin khi chan PO trong 0,2-4,8 V va ket qua trong 3-10 (dat/nuoc tuoi that); rut que do PO troi ~4 V -> pH ~0
    -> None ("chua gan que do")."""
    ph, v = raw.get("ph"), raw.get("ph_v")
    if not isinstance(ph, (int, float)) or not isinstance(v, (int, float)) or not 0.2 < v < 4.8 or not 3 <= ph <= 10:
        return None
    return round(ph, 1)


def node_tt(node=NODE_THAT):
    """Trang thai 1 node: on, tuoi_s, nhiet, am, dat, sang (%), ph, rssi, bom, err. None neu chua co farm.db."""
    if not DB_THAT.exists():
        return None
    c = ro(DB_THAT)
    try:
        st = c.execute("SELECT state FROM status WHERE node=? ORDER BY id DESC LIMIT 1", (node,)).fetchone()
        t = c.execute("SELECT ts_pi,temp_c,rh,soil_pct,err,rssi,raw FROM telemetry WHERE node=? ORDER BY id DESC LIMIT 1",
                      (node,)).fetchone()
    finally:
        c.close()
    d = dict(on=bool(st and st[0] == "online"), tuoi_s=None, nhiet=None, am=None, dat=None, sang=None, ph=None,
             rssi=None, bom=False, err="", mai=False, che_do=None, cay_node=None)
    if t:
        try:
            raw = json.loads(t[6] or "{}")
        except ValueError:
            raw = {}
        d.update(tuoi_s=time.time() - t[0], nhiet=t[1], am=t[2], dat=t[3], err=t[4] or "", rssi=t[5],
                 sang=sang_pct(raw), ph=ph_hop_le(raw), bom=bool(raw.get("pump")), mai=bool(raw.get("roof")),
                 che_do=raw.get("mode"), cay_node=raw.get("crop"), gia_lap=str(raw.get("fw", "")).endswith("-sim"))
    d["on"] = d["on"] and d["tuoi_s"] is not None and d["tuoi_s"] <= 30
    return d


def so(v, f=".0f", rong="–"):
    return rong if v is None else format(v, f)


LOI_CB = {"dht": "cảm biến nhiệt độ, độ ẩm", "soil": "cảm biến đất"}  # loi khac (ph khi chua gan que, no_time) bo qua


def canh_bao(ten, n, dk, cay=CAY_MAC_DINH):
    """Canh bao cua 1 luong, moi cau ngan. Mat ket noi da bao o dong trang thai nen khong lap lai."""
    if n is None or not n["on"]:
        return []
    ds = []
    if n["dat"] is not None and n["dat"] < CAY[cay]["dry"]:
        ds.append(f"Đất {ten.lower()} khô ({n['dat']:.0f}%)")
    loi = [LOI_CB[x] for x in LOI_CB if f'"{x}"' in (n["err"] or "")]
    if loi:
        ds.append(f"{ten}: lỗi " + ", ".join(loi))
    if dk["bom"]["kho_nuoc"]:
        ds.append(f"{ten}: {KHO_NUOC[0][0].lower()}{KHO_NUOC[0][1:]}")
    return ds


def cam_bien_24h(node=NODE_THAT):
    if not DB_THAT.exists():
        return []
    now, c = time.time(), ro(DB_THAT)
    try:
        return c.execute(
            "SELECT CAST(ts_pi/600 AS INT)*600 AS h, AVG(temp_c), AVG(rh), AVG(soil_pct), COUNT(*), "
            "AVG(json_extract(raw,'$.light_raw')) FROM telemetry "
            "WHERE node=? AND ts_pi BETWEEN ? AND ? GROUP BY h ORDER BY h", (node, now - 86400, now + 60)).fetchall()
    finally:
        c.close()


def app_db():
    RUN.mkdir(exist_ok=True)
    c = sqlite3.connect(str(APP_DB), timeout=5, isolation_level=None)
    c.executescript("CREATE TABLE IF NOT EXISTS phan_hoi(id INTEGER PRIMARY KEY, ts REAL, luong TEXT, vong_id INTEGER, "
                    "db TEXT, ket_luan TEXT, dung INTEGER, mo_hinh TEXT);"
                    "CREATE TABLE IF NOT EXISTS tuoi_tay(id INTEGER PRIMARY KEY, ts REAL, luong TEXT, node TEXT, "
                    "giay INTEGER, ket_qua TEXT);"
                    "CREATE TABLE IF NOT EXISTS luong(id TEXT PRIMARY KEY, ten TEXT, node TEXT UNIQUE, ts REAL);"
                    "CREATE TABLE IF NOT EXISTS cay_luong(luong TEXT PRIMARY KEY, cay TEXT);")
    return c


def luong_ds():
    """[(id, ten, node)]: luong 1 (node bed1 + camera) luon co, sau do cac luong them bang nut "Them luong"."""
    c = app_db()
    try:
        them = c.execute("SELECT id, ten, node FROM luong ORDER BY ts").fetchall()
    finally:
        c.close()
    return [(LUONG_CAM, "Luống 1", NODE_THAT)] + [tuple(r) for r in them]


def cay_cua(lg):
    c = app_db()
    try:
        r = c.execute("SELECT cay FROM cay_luong WHERE luong=?", (lg,)).fetchone()
    finally:
        c.close()
    return r[0] if r and r[0] in CAY else CAY_MAC_DINH


def gui_ho_so(node, cay):
    """Gui nguong cua cay xuong node (farm/<node>/cmd/profile, giu lai: node khoi dong lai van nhan). True neu gui duoc."""
    p = CAY[cay]
    try:
        sys.path.insert(0, str(HERE / "t3"))
        import mqtt_common as mc
        c, host, port = mc.make_client("app-cay")
        c.connect(host, port, 10)
        c.loop_start()
        c.publish(f"farm/{node}/cmd/profile", json.dumps(dict(crop=cay, dry=p["dry"], wet=p["wet"], hot=p["hot"],
                                                              cool=p["cool"])), qos=1, retain=True).wait_for_publish(3)
        c.loop_stop()
        c.disconnect()
        return True
    except Exception as ex:  # noqa: BLE001  (mat broker: bao nguoi dung, khong lam sap app)
        print("khong gui duoc ho so cay:", repr(ex), flush=True)
        return False


def gui_ho_so_khi_khoi_dong(lan=30, cho_s=10):
    """Gui lai ho so cay moi luong khi app khoi dong. Pi vua cam dien thi broker chua nhan ket noi (18/12: ConnectionRefused)
    ma broker con giu ban "giu lai" cu tu truoc khi mat dien -> node quay ve cay cu. Thu lai moi 10 s, toi 5 phut."""
    for _ in range(lan):
        if all([gui_ho_so(nd, cay_cua(lg)) for lg, _, nd in luong_ds()]):
            return True
        time.sleep(cho_s)
    return False


def dat_cay(lg, cay):
    node = node_cua(lg)
    if not node or cay not in CAY:
        return "Luống hoặc loại cây không hợp lệ."
    c = app_db()
    try:
        c.execute("INSERT OR REPLACE INTO cay_luong(luong, cay) VALUES(?,?)", (lg, cay))
    finally:
        c.close()
    if not gui_ho_so(node, cay):
        return f"Đã lưu {CAY[cay]['ten']}, nhưng chưa gửi được xuống trạm. Kiểm tra Pi và Wi-Fi rồi chọn lại."
    return f"Đã chọn {CAY[cay]['ten']}. Trạm nhận ngưỡng mới sau vài giây."


def node_cua(lg):
    return next((n for i, _, n in luong_ds() if i == lg), None)


def quet_node():
    """Node da gui so trong QUET_S giay gan nhat ma chua gan luong nao (logger ghi moi node vao farm.db)."""
    if not DB_THAT.exists():
        return []
    da_gan = {n for _, _, n in luong_ds()}
    c = ro(DB_THAT)
    try:
        ds = [r[0] for r in c.execute("SELECT DISTINCT node FROM telemetry WHERE ts_pi > ?", (time.time() - QUET_S,))]
    finally:
        c.close()
    out = []
    for nd in sorted(set(ds) - da_gan):
        n = node_tt(nd)
        out.append(dict(node=nd, dat=chi_so(n)["dat"]["v"], song=song(n and n["rssi"]), truoc=truoc(n and n["tuoi_s"])))
    return out


def them_luong(node):
    """Gan node vao luong moi "Luong N" (N = so luong hien co + 1). Tra ve id luong hoac None neu node khong hop le."""
    if node not in {x["node"] for x in quet_node()}:
        return None
    so_moi = max([int(i.split("_")[1]) for i, _, _ in luong_ds()]) + 1
    lg = f"luong_{so_moi}"
    c = app_db()
    try:
        c.execute("INSERT INTO luong(id, ten, node, ts) VALUES(?,?,?,?)", (lg, f"Luống {so_moi}", node, time.time()))
    finally:
        c.close()
    return lg


def go_luong(lg):
    c = app_db()
    try:
        return c.execute("DELETE FROM luong WHERE id=?", (lg,)).rowcount > 0  # luong 1 khong nam trong bang -> khong go duoc
    finally:
        c.close()


def song(rssi):
    return "–" if not rssi else "Mạnh" if rssi >= -60 else "Vừa" if rssi >= -72 else "Yếu"


def loi_lenh(kq):
    """Doi ket qua t3/pump_cmd.py sang cau ngan de hieu."""
    if kq.startswith("dang bat "):
        return f"Đang tưới {kq.split()[2]} giây."
    if kq.startswith("bat "):
        return f"Đã tưới {vn(kq.split()[1])} giây."
    if kq.startswith("da doi "):
        return {"roof_on": "Đã bật mái che.", "roof_off": "Đã tắt mái che.", "mode_auto": "Đã chuyển sang tưới tự động.",
                "mode_manual": "Đã chuyển sang tưới thủ công."}.get(kq.split()[-1], "Đã đổi.")
    if "tu choi" in kq:
        ly_do = kq.rsplit("=", 1)[-1].strip()
        return {"soil_wet": "Đất đủ ẩm, trạm không tưới.", "cooldown": "Trạm đang nghỉ sau lần tưới trước.",
                "busy": "Bơm đang chạy.", "already_off": "Bơm đã tắt.", "day_limit": "Hôm nay đã tưới đủ 3 phút.",
                "duplicate": "Lệnh này đã gửi rồi.", "expired": "Lệnh tới trễ, hãy bấm lại.",
                "soil_err": "Cảm biến đất lỗi nên trạm không tưới.", "bad_on_s": "Trạm cần cập nhật firmware.",
                "clock_skew": "Giờ trạm và Pi đang lệch, bấm lại sau vài giây."}.get(
            ly_do, f"Trạm từ chối ({ly_do}).")
    if "khong co su kien" in kq:
        return "Trạm không trả lời. Kiểm tra điện và Wi-Fi của trạm."
    return "Đã gửi lệnh, chờ trạm báo lại."


def lenh_node(lg, args, ghi):
    """Gui 1 lenh toi node that qua t3/pump_cmd.py (broker theo ~/smartfarm/.env), tra ve cau de hieu."""
    node = node_cua(lg)
    if not node:
        return "Luống này chưa có trạm."
    for lan in range(2):  # lech gio Pi-node (Pi vua cam lai): node tu lay gio lai roi bao expired/clock_skew -> gui lai 1 lan
        r = subprocess.run([sys.executable, str(HERE / "t3/pump_cmd.py"), "--node", node, "--ttl", "30", "--nhanh"] + args,
                           capture_output=True, text=True, timeout=30)
        tho = (r.stdout.strip().splitlines() or ["(không có phản hồi)"])[-1].replace("KET_QUA: ", "")
        if lan or not tho.endswith(("= expired", "= clock_skew")):
            break
        time.sleep(3)
    kq = loi_lenh(tho)
    app_db().execute("INSERT INTO tuoi_tay(ts,luong,node,giay,ket_qua) VALUES(?,?,?,?,?)", (time.time(), lg, node, ghi, kq))
    return kq


# ---------------------------------------------------------------- giao dien (kieu app Home cua Apple: o nho, trang thai ngan)
PH_DA_HIEU_CHUAN = False  # 17/12: chua co que do (de o nha) -> pH chi "tham khao"; calib xong (PH_V7/PH_SLOPE firmware) doi True
KHO_NUOC = ["Bơm chạy mà đất không ẩm thêm: xem bình nước, ống và que đo đất"]
COOLDOWN_S = 60           # = PUMP_COOLDOWN_S trong firmware node (nghi giua 2 lan tuoi)

IC = {  # bieu tuong net 24x24 (stroke = mau chu cua o)
    "nhiet": '<path d="M14 14.8V5a2 2 0 1 0-4 0v9.8a4 4 0 1 0 4 0Z"/><path d="M12 9v7"/>',
    "am": '<path d="M12 3.5s6 6.4 6 10.8a6 6 0 0 1-12 0c0-4.4 6-10.8 6-10.8Z"/>',
    "dat": '<path d="M12 20v-7"/><path d="M12 13c0-4 2.8-6.5 7-6.5 0 4-2.8 6.5-7 6.5Z"/><path d="M12 15.5C12 12.6 10 10.5 6 10.5c0 2.9 2 5 6 5Z"/><path d="M4 20h16"/>',
    "sang": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
    "ph": '<path d="M9 3h6M10 3v6.2L5.2 17.6A2.3 2.3 0 0 0 7.2 21h9.6a2.3 2.3 0 0 0 2-3.4L14 9.2V3"/><path d="M7.4 15.5h9.2"/>',
    "bieu_do": '<path d="M4 4v16h16"/><path d="m8 15 3.5-4.5 3 2.5L19 7"/>',
    "bom": '<path d="M12 3.5s5 5.6 5 9.3a5 5 0 0 1-10 0c0-3.7 5-9.3 5-9.3Z"/><path d="M9.5 13.5a2.5 2.5 0 0 0 2.5 2.5"/>',
    "mai": '<path d="m3 11.5 9-7 9 7"/><path d="M5.5 10v10h13V10"/><path d="M10 20v-5h4v5"/>',
    "che_do": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
}
MAU = {"nhiet": "#e0773a", "am": "#4a86e8", "dat": "#2a8fc4", "sang": "#d79a00", "ph": "#8a6fd1", "bieu_do": "#1d9452",
       "bom": "#2a8fc4", "mai": "#d2691e", "che_do": "#1d9452"}


def svg(k):
    return (f"<svg class=ic viewBox='0 0 24 24' fill=none stroke=currentColor stroke-width=1.8 stroke-linecap=round "
            f"stroke-linejoin=round aria-hidden=true style='color:{MAU[k]}'>{IC[k]}</svg>")


CSS = """:root{--muc:#0f1f17;--phu:rgba(15,31,23,.6);--kinh:rgba(255,255,255,.55);--dac:rgba(255,255,255,.94);
--vien:rgba(255,255,255,.75);--ke:rgba(15,31,23,.09);--bong:0 6px 24px rgba(20,60,40,.1);--nen:#d9e9df;
--c1:#9edcb6;--c2:#9fcfee;--c3:#d4ecb9;--tot:#1d9452;--chu_y:#b77c00;--xau:#d03c32;--trong:#8b958f;--nhan:#1f7fc0;
color-scheme:light dark}
@media (prefers-color-scheme:dark){:root{--muc:#eef6f1;--phu:rgba(238,246,241,.62);--kinh:rgba(36,46,41,.55);
--dac:rgba(58,68,63,.96);--vien:rgba(255,255,255,.12);--ke:rgba(255,255,255,.1);--bong:0 6px 24px rgba(0,0,0,.35);
--nen:#0b1410;--c1:#14573a;--c2:#143f5a;--c3:#304a1b;--tot:#45c27a;--chu_y:#efb02a;--xau:#ff6b5d;--nhan:#5ab6ea}
body.chu_y{--c1:#5c4710}body.xau{--c1:#5e241c}}
body.chu_y{--c1:#f3d488}body.xau{--c1:#f3ab9e}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}html{-webkit-text-size-adjust:100%}
body{margin:0;min-height:100vh;color:var(--muc);-webkit-font-smoothing:antialiased;background:
radial-gradient(60% 40% at 10% 0%,var(--c1),transparent 70%),radial-gradient(55% 45% at 100% 20%,var(--c2),transparent 70%),
radial-gradient(70% 50% at 30% 100%,var(--c3),transparent 70%) fixed,var(--nen);
font:16px/1.4 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",system-ui,sans-serif}
.khung{max-width:880px;margin:auto;padding:max(14px,env(safe-area-inset-top)) 16px calc(28px + env(safe-area-inset-bottom))}
.kinh{background:var(--kinh);-webkit-backdrop-filter:blur(24px) saturate(170%);backdrop-filter:blur(24px) saturate(170%);
border:.5px solid var(--vien);box-shadow:var(--bong)}
@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){.kinh{background:var(--dac)}}
:focus-visible{outline:3px solid var(--nhan);outline-offset:2px}a{color:var(--nhan)}h1,h2,h3,p{margin:0}
.dau-trang{display:flex;justify-content:space-between;align-items:center;min-height:40px}
.dau-trang a{text-decoration:none;font-weight:600;font-size:17px}.dau-trang b{font-weight:600;color:var(--phu);font-size:15px}
.nut-chu{appearance:none;background:none;border:0;color:var(--nhan);font-family:inherit;font-size:16px;font-weight:600;cursor:pointer;padding:8px 0}
.lon{font:700 34px/1.1 -apple-system,"SF Pro Display",system-ui,sans-serif;letter-spacing:-.022em;margin-top:2px}
.dong-tt{display:flex;align-items:center;gap:7px;color:var(--phu);font-size:15px;margin:4px 0 14px}
h2{font-size:20px;font-weight:700;letter-spacing:-.012em;margin:22px 2px 10px}
.cham{width:8px;height:8px;border-radius:50%;flex:none;background:var(--trong);display:inline-block}
.m-tot{background:var(--tot)}.m-chu_y{background:var(--chu_y)}.m-xau{background:var(--xau)}
.canh{border-radius:16px;padding:10px 14px;display:flex;flex-direction:column;gap:6px;font-size:15px;font-weight:600}
.canh span{display:flex;gap:9px;align-items:center}
.luoi{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
@media (min-width:700px){.luoi{grid-template-columns:repeat(6,minmax(0,1fr))}}
.o{border-radius:20px;padding:12px;display:flex;flex-direction:column;gap:3px;min-height:112px;color:inherit;text-decoration:none}
.ic{width:24px;height:24px;flex:none}.o .ic{margin-bottom:auto}
.o-ten{font-size:13px;color:var(--phu);font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.o-so{font:600 24px/1.1 -apple-system,"SF Pro Display",system-ui,sans-serif;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.o-so small{font-size:14px;font-weight:500;color:var(--phu);margin-left:1px}
.o-tt{font-size:13px;font-weight:600;display:flex;gap:5px;align-items:center;white-space:nowrap}
.dk-luoi{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.dk{appearance:none;font:inherit;color:inherit;text-align:left;cursor:pointer;border-radius:20px;padding:12px;min-height:104px;
display:flex;flex-direction:column;gap:2px;transition:background .2s,transform .15s}
.dk:active{transform:scale(.97)}.dk .ic{margin-bottom:auto;color:var(--phu)!important}
.dk b{font-size:15px;font-weight:600}.dk span{font-size:13px;color:var(--phu);font-variant-numeric:tabular-nums}
.dk.bat{background:var(--dac)}.dk.bat .ic{color:var(--mau)!important}.dk.bat span{color:var(--mau);font-weight:600}
.dk[aria-disabled=true]{opacity:.62}
.ds{border-radius:18px;overflow:hidden}.dong{display:flex;align-items:center;gap:12px;padding:12px 14px;color:inherit;text-decoration:none;min-height:52px}
.dong+.dong{border-top:.5px solid var(--ke)}.dong-chu{flex:1;min-width:0;font-weight:500}
.nhan{font-size:13px;font-weight:600;padding:3px 10px;border-radius:999px;white-space:nowrap}.mui{color:var(--phu);font-size:22px;line-height:1}
.tam{border-radius:22px;padding:16px;margin-top:10px}.tam img{width:100%;border-radius:14px;display:block;background:var(--ke)}
.tam h3{font-size:17px;font-weight:650;margin-bottom:10px}.nho{font-size:14px;color:var(--phu)}
.nut{appearance:none;border:0;border-radius:14px;padding:13px 20px;font-family:inherit;font-size:17px;font-weight:600;line-height:1;
background:var(--tot);color:#fff;cursor:pointer;min-height:48px}.nut.phu{background:var(--ke);color:var(--muc)}.nut.do{background:var(--xau)}
.hang{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.phan{display:flex;padding:3px;border-radius:11px;background:var(--ke);gap:2px;margin:0 0 12px}
.phan label{flex:1;text-align:center;padding:8px 6px;border-radius:9px;font-size:14px;font-weight:600;cursor:pointer;color:var(--phu);white-space:nowrap}
.an{position:absolute;opacity:0;width:1px;height:1px;pointer-events:none}
.phan input:checked+label{background:var(--dac);color:var(--muc);box-shadow:0 1px 4px rgba(0,0,0,.12)}
.an:focus-visible+label{outline:3px solid var(--nhan)}
.bd{display:none}#dt-dat:checked~.bd-dat,#dt-nhiet:checked~.bd-nhiet,#dt-am:checked~.bd-am,#dt-sang:checked~.bd-sang{display:block}
#dt-dat:checked~.phan [for=dt-dat],#dt-nhiet:checked~.phan [for=dt-nhiet],#dt-am:checked~.phan [for=dt-am],
#dt-sang:checked~.phan [for=dt-sang]{background:var(--dac);color:var(--muc);box-shadow:0 1px 4px rgba(0,0,0,.12)}
.do-thi{position:relative}.do-thi svg{width:100%;height:auto;display:block;touch-action:pan-y;overflow:visible}
.do-thi text{font-size:10px;fill:var(--phu);font-variant-numeric:tabular-nums}
.meo{position:absolute;pointer-events:none;padding:5px 9px;border-radius:9px;font-size:13px;font-weight:600;background:var(--dac);
box-shadow:var(--bong);transform:translate(-50%,-125%);display:none;white-space:nowrap;font-variant-numeric:tabular-nums}
dialog.sheet{border:0;margin:auto auto 0;width:min(560px,100%);max-width:100%;border-radius:26px 26px 0 0;
padding:20px 18px calc(18px + env(safe-area-inset-bottom));color:var(--muc);background:#fbfdfc}
@media (prefers-color-scheme:dark){dialog.sheet{background:#232d28}}
dialog.sheet::backdrop{background:rgba(0,0,0,.28)}dialog.sheet h3{font-size:20px;font-weight:700;margin-bottom:4px}
dialog.sheet .nho{margin-bottom:14px}dialog.sheet .nut{width:100%;margin-top:8px}
.toast{position:fixed;left:50%;bottom:calc(18px + env(safe-area-inset-bottom));transform:translate(-50%,20px);opacity:0;
border-radius:14px;padding:11px 16px;font-size:15px;font-weight:600;transition:opacity .2s,transform .2s;pointer-events:none;
max-width:calc(100% - 32px);background:var(--dac);box-shadow:var(--bong)}.toast.hien{opacity:1;transform:translate(-50%,0)}
.o-nhap{width:100%;font:inherit;font-size:17px;padding:14px 16px;border-radius:14px;border:.5px solid var(--vien);background:var(--dac);color:var(--muc)}
.dn{max-width:380px;margin:12vh auto 0;border-radius:28px;padding:26px 22px;display:flex;flex-direction:column;gap:12px}
.loi{color:var(--xau);font-weight:600;font-size:15px}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}td,th{text-align:left;padding:6px 8px 6px 0;border-bottom:.5px solid var(--ke)}
details summary{cursor:pointer;color:var(--nhan);font-weight:600;font-size:15px;margin-top:12px}
.tieu-luong{display:flex;align-items:baseline;gap:10px;color:inherit;text-decoration:none;margin:22px 2px 10px}
.tieu-luong h2{margin:0}.tieu-luong .nho{flex:1;display:flex;align-items:center;gap:5px}
.them{appearance:none;font:inherit;font-weight:600;color:var(--nhan);width:100%;border-radius:18px;padding:15px;margin-top:22px;cursor:pointer}
#ds-node:empty{display:none}#ds-node{margin-bottom:10px}#ds-node .dong{width:100%;border:0;background:none;font:inherit;color:inherit;
text-align:left;cursor:pointer}
.chan{margin:30px auto 0;max-width:520px;color:var(--phu);font-size:12px;text-align:center}
[hidden]{display:none!important}
.suc-khoe{display:flex;align-items:center;gap:14px;border-radius:22px;padding:14px 16px;margin:0 0 10px;color:inherit;text-decoration:none;background:linear-gradient(135deg,color-mix(in srgb,var(--m) 16%,transparent),transparent 70%),var(--kinh)}.cay-hinh{width:76px;height:76px;flex:none}.sk-chu{display:flex;flex-direction:column;gap:2px;flex:1;min-width:0}.sk-tieu{font-size:19px;font-weight:700;letter-spacing:-.01em}.sk-viec{font-size:15px;font-weight:600;margin-top:4px}.suc-khoe .cham{width:10px;height:10px}.ban-do{display:grid;gap:8px;margin-top:10px}.vung{border-radius:14px;padding:10px;min-height:64px;display:flex;flex-direction:column;gap:2px;background:color-mix(in srgb,var(--m) 22%,transparent);border:2px solid var(--m)}.vung span{font-size:13px}.vung.tiep{border-style:dashed}
.hieu{display:inline-flex;align-items:center;gap:8px}.nhom{font-size:12px;font-weight:600;letter-spacing:.01em;padding:3px 9px;border-radius:999px;color:var(--muc);background:var(--kinh);border:.5px solid var(--vien);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px)}
.phan-doan{position:relative;display:grid;grid-template-columns:repeat(var(--n),1fr);padding:3px;border-radius:11px;background:rgba(118,118,128,.16);margin:0 0 12px}.phan-doan button{position:relative;z-index:1;border:0;background:none;font:inherit;font-size:14px;font-weight:600;color:var(--muc);padding:7px 0;border-radius:8px;cursor:pointer;-webkit-tap-highlight-color:transparent}.phan-doan button[aria-selected=false]{color:var(--phu)}.phan-doan .thumb{position:absolute;top:3px;bottom:3px;left:3px;width:calc((100% - 6px)/var(--n));border-radius:8px;background:var(--dac);box-shadow:0 3px 8px rgba(0,0,0,.12),0 1px 1px rgba(0,0,0,.04);transform:translateX(calc(var(--p,0)*100%))}.lat{display:flex;gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;overscroll-behavior-x:contain;scrollbar-width:none;border-radius:22px}.lat::-webkit-scrollbar{display:none}.lat-trang{flex:0 0 100%;min-width:0;scroll-snap-align:start;scroll-snap-stop:always;display:flex}.lat-trang>*{margin:0!important;flex:1}.suc-khoe{transition:transform .2s cubic-bezier(.2,.8,.2,1)}.suc-khoe:active{transform:scale(.98)}.cay-hinh .la{transform-box:view-box;transform-origin:32px 31px}.sk-tot .la-t{animation:dua 3.4s ease-in-out infinite}.sk-tot .la-p{animation:dua 3.4s ease-in-out -1.7s infinite}.sk-vang .la{animation:dua 5s ease-in-out infinite}.sk-do .la-t{animation:ru-t 4s ease-in-out infinite}.sk-do .la-p{animation:ru-p 4s ease-in-out -2s infinite}@keyframes dua{0%,100%{transform:rotate(-5deg)}50%{transform:rotate(5deg)}}@keyframes ru-t{0%,100%{transform:rotate(-17deg)}50%{transform:rotate(-12deg)}}@keyframes ru-p{0%,100%{transform:rotate(17deg)}50%{transform:rotate(12deg)}}.vung.tiep{animation:nhip 1.8s ease-in-out infinite}@keyframes nhip{50%{box-shadow:0 0 0 5px color-mix(in srgb,var(--m) 28%,transparent)}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}"""

JS = r"""// Smart Farm: cap nhat so moi 3 s (khong tai lai trang), dieu khien bom / mai / che do, bieu do cham xem so
const $=s=>document.querySelector(s),$$=s=>document.querySelectorAll(s),CSRF=document.body.dataset.csrf;
let ttHien=null,lgHien='luong_1';
const sach=x=>String(x).replace(/[<&>"']/g,c=>'&#'+c.charCodeAt(0)+';');
function bao(t){const x=$('#toast');if(!x)return;x.textContent=t;x.classList.add('hien');clearTimeout(bao.h);
bao.h=setTimeout(()=>x.classList.remove('hien'),3500)}
function ve(d){ttHien=d;document.body.className=d.tt;const s=(k,v)=>$$(k).forEach(e=>e.textContent=v);
const v0=$('#vuon');if(v0&&+v0.dataset.so!=d.luong.length){location.reload();return}
s('[data-tieu]',d.tieu);s('[data-phu]',d.phu);const c=$('[data-cham]');if(c)c.className='cham m-'+(d.on?'tot':'xau');
const cb=$('#canh');if(cb){cb.hidden=!d.canh.length;cb.innerHTML=d.canh.map(x=>`<span><i class="cham m-${d.tt=='xau'?'xau':'chu_y'}"></i>${sach(x)}</span>`).join('')}
for(const L of d.luong){const g=$(`[data-lg="${L.id}"]`);if(!g)continue;const p=g.querySelector('[data-lphu]');if(p)p.textContent=L.phu;
const lc=g.querySelector('[data-lcham]');if(lc)lc.className='cham m-'+(L.on?'tot':'xau');
for(const[k,v]of Object.entries(L.cs)){const o=g.querySelector(`[data-k=${k}]`);if(!o)continue;o.querySelector('[data-v]').textContent=v.v;
o.querySelector('[data-t]').textContent=v.t;o.querySelector('.cham').className='cham m-'+v.m}
for(const[k,v]of Object.entries(L.dk)){const o=g.querySelector(`[data-dk=${k}]`);if(!o)continue;o.querySelector('span').textContent=v.t;
o.classList.toggle('bat',!!v.bat);o.setAttribute('aria-disabled',v.khoa?'true':'false');o.setAttribute('aria-pressed',v.bat?'true':'false')}}}
async function nap(){if(document.hidden||!$('[data-dk]'))return;try{const r=await fetch('/api',{cache:'no-store'});
if(r.status==401||r.redirected){location='/dang-nhap';return}ve(await r.json())}catch(e){}}
async function lenh(b){const f=new URLSearchParams(b);if(!f.has('luong'))f.set('luong',lgHien);f.set('csrf',CSRF);
try{const r=await fetch('/lenh',{method:'POST',body:f});const d=await r.json();bao(d.tb);if(d.di){setTimeout(()=>location=d.di,700);return}
if(d.tt)ve(d.tt)}catch(e){bao('Không gửi được lệnh. Kiểm tra mạng.')}}
$$('[data-dk]').forEach(o=>o.addEventListener('click',()=>{const g=o.closest('[data-lg]'),k=o.dataset.dk;lgHien=g.dataset.lg;
const L=ttHien&&ttHien.luong.find(x=>x.id==lgHien),v=L&&L.dk[k];
if(k=='bom'){if(v&&v.tt=='nghi'){bao(`Trạm đang nghỉ ${v.nghi} giây sau lần tưới trước.`);return}
if(v&&v.tt=='bat'){$('#sh-dung').showModal();return}$('#sh-bom h3').textContent='Tưới '+g.dataset.ten.toLowerCase();$('#sh-bom').showModal()}
if(k=='mai')lenh({viec:'mai',bat:v&&v.bat?0:1});
if(k=='che_do')$('#sh-che-do').showModal()}));
const sb=$('#sh-bom');if(sb)sb.addEventListener('close',()=>{if(sb.returnValue=='tuoi'){const g=sb.querySelector('input[name=giay]:checked').value;
bao(`Đang gửi lệnh tưới ${g} giây…`);lenh({viec:'tuoi',giay:g})}});
const sd=$('#sh-dung');if(sd)sd.addEventListener('close',()=>{if(sd.returnValue=='dung')lenh({viec:'dung'})});
const sc=$('#sh-che-do');if(sc)sc.addEventListener('close',()=>{if(sc.returnValue=='auto'||sc.returnValue=='manual')lenh({viec:'che_do',v:sc.returnValue})});
async function tim(){const ds=$('#ds-node');ds.innerHTML='<p class=dong>Đang tìm node mới…</p>';
try{const r=await fetch('/api/quet',{cache:'no-store'}),a=await r.json();
ds.innerHTML=a.length?a.map(n=>`<button type=button class=dong data-node="${sach(n.node)}"><span class=dong-chu>Node ${sach(n.node)}<br>
<span class=nho>Đất ${sach(n.dat)}%, sóng ${sach(n.song).toLowerCase()}, ${sach(n.truoc)}</span></span><span class=nhan style="background:var(--ke)">Thêm</span></button>`).join('')
:'<p class=dong>Chưa thấy node mới. Kiểm tra node đã cắm điện, chờ 1 phút rồi bấm Tìm lại.</p>';
ds.querySelectorAll('[data-node]').forEach(b=>b.addEventListener('click',()=>lenh({viec:'them',node:b.dataset.node})))}
catch(e){ds.innerHTML='<p class=dong>Không tìm được. Kiểm tra mạng.</p>'}}
const nt=$('#nut-them');if(nt){nt.addEventListener('click',()=>{$('#sh-them').showModal();tim()});$('#tim-lai').addEventListener('click',tim)}
const nc=$('#nut-chup');if(nc)nc.addEventListener('click',()=>{nc.disabled=true;nc.textContent='Đang chụp và chạy AI…';lenh({viec:'chup',luong:'luong_1'})});
const nq=$('#nut-quet');if(nq)nq.addEventListener('click',()=>{nq.disabled=true;nq.textContent='Đang quét lại…';lenh({viec:'quet_lai',luong:'luong_1'})});
{const q=location.hash.match(/^#quet(\d*)$/);if(q){const k=$('.lat-khung .lat');if(k)requestAnimationFrame(()=>k.scrollLeft=k.scrollWidth);
const n=+(q[1]||0);if(n<9)setTimeout(()=>{history.replaceState(null,'','#quet'+(n+1));location.reload()},10000)}}
const ng=$('#nut-go');if(ng)ng.addEventListener('click',()=>{if(confirm('Gỡ luống này khỏi app? Node vẫn chạy, có thể thêm lại sau.'))lenh({viec:'go',luong:ng.dataset.lg})});
if($('[data-dk]')){nap();setInterval(nap,3000);document.addEventListener('visibilitychange',nap)}
$$('.do-thi').forEach(k=>{const svg=k.querySelector('svg'),meo=k.querySelector('.meo'),dot=svg.querySelector('.tro'),
pts=JSON.parse(svg.dataset.pts||'[]'),vb=svg.viewBox.baseVal;if(!pts.length)return;
function chon(ev){const r=svg.getBoundingClientRect(),x=(ev.clientX-r.left)/r.width*vb.width;let b=pts[0];
for(const p of pts)if(Math.abs(p[0]-x)<Math.abs(b[0]-x))b=p;dot.setAttribute('cx',b[0]);dot.setAttribute('cy',b[1]);
dot.style.display='';meo.textContent=b[2]+'  '+b[3];meo.style.left=(b[0]/vb.width*100)+'%';
meo.style.top=(b[1]/vb.height*r.height)+'px';meo.style.display='block'}
svg.addEventListener('pointermove',chon);svg.addEventListener('pointerdown',chon);
svg.addEventListener('pointerleave',()=>{dot.style.display='none';meo.style.display='none'})});
const h=location.hash&&$('input#'+location.hash.slice(1));if(h&&h.name=='dt')h.checked=true;

// Khung vuot ngang (Suc khoe la | Ban do vung): vien truot chay theo ngon tay, bam nut thi cuon toi trang
$$('.lat-khung').forEach(k=>{const l=k.querySelector('.lat'),b=[...k.querySelectorAll('[data-lat]')];let r=0;
const buoc=()=>l.clientWidth+12,dat=()=>{r=0;const p=Math.max(0,Math.min(b.length-1,l.scrollLeft/buoc()));
k.style.setProperty('--p',p);const i=Math.round(p);b.forEach((x,j)=>x.setAttribute('aria-selected',j===i))};
l.addEventListener('scroll',()=>{r=r||requestAnimationFrame(dat)},{passive:true});
b.forEach((x,j)=>x.addEventListener('click',()=>l.scrollTo({left:j*buoc(),
behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'})))});
"""


def vn(s):
    return s.replace(".", ",")  # so thap phan kieu Viet


def muc_nhiet(v, p):
    lo, hi = p["nhiet"]
    return ("Chưa có", "trong") if v is None else ("Lạnh", "chu_y") if v < lo else ("Dễ chịu", "tot") if v <= hi \
        else ("Nóng", "chu_y") if v < p["hot"] else ("Rất nóng", "xau")


def muc_am(v, p=None):
    return ("Chưa có", "trong") if v is None else ("Khô", "chu_y") if v < 40 else ("Vừa", "tot") if v <= 80 \
        else ("Ẩm cao", "chu_y")


def muc_dat(v, p):
    return ("Chưa có", "trong") if v is None else ("Khô", "xau") if v < p["dry"] \
        else ("Vừa đủ", "tot") if v < 65 else ("Ướt", "tot")


def muc_sang(v, p=None):
    return ("Chưa có", "trong") if v is None else ("Tối", "chu_y") if v < 15 else ("Dịu", "tot") if v < 50 \
        else ("Sáng", "tot") if v < 85 else ("Gắt", "chu_y")


def muc_ph(v, p):
    if v is None:
        return "Chưa đo", "trong"
    if not PH_DA_HIEU_CHUAN:
        return "Tham khảo", "chu_y"
    lo, hi = p["ph"]
    return ("Chua", "chu_y") if v < lo else ("Tốt", "tot") if v <= hi else ("Kiềm", "chu_y")


CAM_BIEN = [("nhiet", "Nhiệt độ", "°", muc_nhiet), ("am", "Độ ẩm", "%", muc_am), ("dat", "Đất", "%", muc_dat),
            ("sang", "Ánh sáng", "%", muc_sang), ("ph", "pH", "", muc_ph)]


def chi_so(n, cay=CAY_MAC_DINH):
    """{khoa: {v, t, m}}: so da dinh dang, 1-2 chu trang thai, muc mau (theo nguong cua cay)."""
    out = {}
    for k, _, _, f in CAM_BIEN:
        x = n.get(k) if n else None
        t, m = f(x, CAY[cay])
        out[k] = dict(v="–" if x is None else vn(format(x, ".1f" if k in ("nhiet", "ph") else ".0f")), t=t, m=m)
    return out


def o_cam_bien(cs, lien_ket=True, lg=LUONG_CAM):
    """6 o: 5 cam bien + o Bieu do. Cham o -> trang luong 1, mo san bieu do chi so do (dashboard: chi 5 o, khong link)."""
    the = ""
    for k, ten, dv, _ in CAM_BIEN:
        c = cs[k]
        dich = f"/luong/{lg}#dt-{k}" if k in ("nhiet", "am", "dat", "sang") else f"/luong/{lg}"
        mo, dong = (f"<a class='o kinh' href='{dich}' data-k={k}>", "</a>") if lien_ket else ("<div class='o kinh'>", "</div>")
        the += (f"{mo}{svg(k)}<span class=o-ten>{ten}</span>"
                f"<span class=o-so><span data-v>{c['v']}</span><small>{dv}</small></span>"
                f"<span class=o-tt><i class='cham m-{c['m']}'></i><span data-t>{c['t']}</span></span>{dong}")
    return the if not lien_ket else the + (f"<a class='o kinh' href=/luong/{lg}#dt-dat>{svg('bieu_do')}<span class=o-ten>24 giờ</span>"
                  "<span class=o-so style='font-size:17px'>Biểu đồ</span><span class=o-tt>Xem</span></a>")


def dieu_khien(n, node=NODE_THAT):
    """Trang thai bom / mai / che do. Bom lay tu bang event (bat/tat/nghi tuc thi), mai + che do lay telemetry,
    su kien moi hon telemetry thi theo su kien."""
    d = dict(bom="tat", con=0, nghi=0, mai=bool(n and n.get("mai")), che_do=(n or {}).get("che_do") or "manual",
             ly_do="")
    if DB_THAT.exists():
        now, c = time.time(), ro(DB_THAT)
        try:
            ev = c.execute("SELECT ts_pi, raw FROM event WHERE node=? AND ts_pi>? ORDER BY id",
                           (node, now - 900)).fetchall()
        finally:
            c.close()
        t_tel = now - n["tuoi_s"] if n and n.get("tuoi_s") is not None else 0
        bat = None
        for ts, raw in ev:
            try:
                a = json.loads(raw or "{}")
            except ValueError:
                continue
            act = a.get("action")
            if act == "on":
                bat = (ts, a.get("on_s") or 0)
            elif act == "off":
                bat, d["nghi"], d["ly_do"] = None, max(0, round(COOLDOWN_S - (now - ts))), a.get("reason") or ""
            elif act in ("roof_on", "roof_off") and ts >= t_tel:
                d["mai"] = act == "roof_on"
            elif act in ("mode_auto", "mode_manual") and ts >= t_tel:
                d["che_do"] = act[5:]
        if bat and now - bat[0] < bat[1] + 3:
            d.update(bom="bat", con=max(0, round(bat[1] - (now - bat[0]))), nghi=0)
        elif d["nghi"] > 0:
            d["bom"] = "nghi"
    tu_dong = d["che_do"] == "auto"
    return {"bom": dict(tt=d["bom"], con=d["con"], nghi=d["nghi"], bat=d["bom"] == "bat", khoa=d["bom"] == "nghi",
                        kho_nuoc=d["ly_do"] == "no_rise",
                        t={"bat": f"Đang tưới, còn {d['con']} giây", "nghi": f"Nghỉ {d['nghi']} giây"}.get(d["bom"], "Tắt")),
            "mai": dict(bat=d["mai"], t="Bật" if d["mai"] else "Tắt"),
            "che_do": dict(bat=tu_dong, v=d["che_do"], t="Tự động" if tu_dong else "Thủ công")}


def trang_thai():
    """Mot ban trang thai cho ca HTML dau tien va /api (JS cap nhat moi 3 s): tong vuon + tung luong."""
    ds, canh, mat = [], [], []
    for lg, ten, node in luong_ds():
        n = node_tt(node)
        dk = dieu_khien(n, node)
        on = bool(n and n["on"])
        cay = cay_cua(lg)
        if not on:
            mat.append(ten)
        canh += canh_bao(ten, n, dk, cay)
        ds.append(dict(id=lg, ten=ten, node=node, on=on, cs=chi_so(n, cay), dk=dk, cay=cay, cay_node=(n or {}).get("cay_node"),
                       phu=("Trực tuyến, " + truoc(n["tuoi_s"])) if on else "Mất kết nối"))
        if n and n.get("gia_lap"):
            ds[-1]["phu"] = "Node giả lập, " + ds[-1]["phu"].lower()
    v = vong_moi(LUONG_CAM)
    if v and v[0][11] == tram.DO:
        canh.append("Luống 1: ảnh lá nghi bệnh")
    am1 = ds[0]["cs"]["am"]["v"]
    if v and v[0][11] in (tram.DO, tram.VANG) and am1 != "–" and float(am1.replace(",", ".")) >= AM_NAM:
        canh.append(f"Luống 1: lá nghi bệnh và không khí ẩm {am1}%, dễ lây nấm. Nên tưới gốc, tránh tưới lên lá")
    tt = "xau" if mat or (v and v[0][11] == tram.DO) else "chu_y" if canh else "tot"
    phu = ("Mất kết nối: " + ", ".join(mat)) if mat else \
        (ds[0]["phu"].replace("Trực tuyến", "Trạm trực tuyến") if len(ds) == 1 else f"{len(ds)} luống, tất cả trực tuyến")
    return dict(tt=tt, on=not mat, tieu={"tot": "Vườn ổn", "chu_y": "Cần để ý", "xau": "Cần xem ngay"}[tt],
                phu=phu, canh=canh, luong=ds)


def truoc(s):
    return "chưa có số" if s is None else f"{s:.0f} giây trước" if s < 90 else f"{s / 60:.0f} phút trước"


def khung(noi_dung, tieu_de="Vườn", trang_thai_css="tot", csrf=""):
    return ("<!doctype html><html lang=vi><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1,viewport-fit=cover'>"
            "<meta name=apple-mobile-web-app-capable content=yes><meta name=mobile-web-app-capable content=yes>"
            "<meta name=apple-mobile-web-app-title content='Smart Farm'>"
            f"<title>{e(tieu_de)} – Smart Farm Group 2</title><style>{CSS}</style>"
            f"<body class={trang_thai_css} data-csrf='{e(csrf)}'><main class=khung>{noi_dung}"
            "<p class=chan>Luống 1 là luống thật: node ESP32 bed1 đo và điều khiển bơm, mái che; camera Pi chụp lá thật. "
            "AI chỉ báo tình trạng lá, không bao giờ tự bật bơm.</p></main>"
            "<div id=toast class=toast role=status aria-live=polite></div><script src=/app.js defer></script></html>")


def dau_trang(csrf, trai="<b class=hieu>Smart Farm<span class=nhom>Group 2</span></b>"):
    return (f"<div class=dau-trang>{trai}<form method=post action=/dang-xuat><input type=hidden name=csrf value={csrf}>"
            "<button class=nut-chu>Đăng xuất</button></form></div>")


def trang_dang_nhap(loi=""):
    return khung("<form class='dn kinh' method=post action=/dang-nhap><h1 class=lon>Smart Farm</h1>"
                 "<p class=nho>Group 2 · Thiết kế hệ thống nhúng &amp; IoT<br>ĐH Bách khoa Đà Nẵng</p>"
                 + (f"<p class=loi role=alert>{e(loi)}</p>" if loi else "") +
                 "<label class=an for=mk>Mật khẩu</label><input class=o-nhap id=mk type=password name=mk "
                 "placeholder='Mật khẩu' required autofocus autocomplete=current-password>"
                 "<button class=nut>Đăng nhập</button></form>", "Đăng nhập")


def gio(ts, ok=1):
    return time.strftime("%H:%M, %d/%m", time.localtime(ts)) + ("" if ok else " (giờ chưa đồng bộ)")


def khoi_luong(L, chi_tiet=False):
    """Cam bien + dieu khien cua 1 luong (data-lg de JS cap nhat). Trang vuon: co tieu de luong link vao chi tiet."""
    ph = f"<section data-lg={L['id']} data-ten='{e(L['ten'])}'>"
    if not chi_tiet:
        ph += (f"<a class=tieu-luong href=/luong/{L['id']}><h2>{e(L['ten'])}</h2>"
               f"<span class=nho><i class='cham m-{'tot' if L['on'] else 'xau'}' data-lcham></i> <span data-lphu>{e(L['phu'])}</span>"
               "</span><span class=mui aria-hidden=true>›</span></a>")
    if not chi_tiet and L["id"] == LUONG_CAM:
        ph += the_suc_khoe(L["id"], link=True)
    ph += "<div class=luoi>" + o_cam_bien(L["cs"], lg=L["id"]) + "</div><div class=dk-luoi style='margin-top:10px'>"
    for k, ten in (("bom", "Bơm nước"), ("mai", "Mái che"), ("che_do", "Chế độ tưới")):
        v = L["dk"][k]
        ph += (f"<button class='dk kinh{' bat' if v['bat'] else ''}' style='--mau:{MAU[k]}' data-dk={k} "
               f"aria-pressed={'true' if v['bat'] else 'false'} aria-disabled={'true' if v.get('khoa') else 'false'}>"
               f"{svg(k)}<b>{ten}</b><span>{e(v['t'])}</span></button>")
    return ph + "</div></section>"


SHEET = ("<dialog id=sh-bom class=sheet><form method=dialog><h3>Tưới</h3>"
         f"<p class=nho>Trạm tự dừng khi hết giờ, khi đất đủ ẩm, và tối đa {TUOI_MAX_S} giây mỗi lần.</p>"
         "<div class=phan role=radiogroup aria-label='Thời gian tưới'>"
         + "".join(f"<input class=an type=radio name=giay id=g{x} value={x}{' checked' if x == 10 else ''}>"
                   f"<label for=g{x}>{x} giây</label>" for x in (5, 10, 20)) +
         "</div><button class=nut value=tuoi>Tưới</button><button class='nut phu' value=huy>Huỷ</button></form></dialog>"
         "<dialog id=sh-dung class=sheet><form method=dialog><h3>Bơm đang chạy</h3><p class=nho>Dừng bơm ngay?</p>"
         "<button class='nut do' value=dung>Dừng bơm</button><button class='nut phu' value=huy>Để bơm chạy tiếp</button></form></dialog>"
         "<dialog id=sh-che-do class=sheet><form method=dialog><h3>Chế độ tưới</h3>"
         "<p class=nho>Tự động: đất khô dưới ngưỡng của loại cây thì tưới tới khi đủ ẩm, chỉ từ 5 giờ sáng tới 6 giờ chiều. "
         "Nóng quá ngưỡng của cây hoặc nắng gắt thì bật mái che. Bơm chạy mà đất không ẩm thêm thì tự ngừng. "
         "Thủ công: chỉ tưới khi bạn bấm.</p>"
         "<button class=nut value=auto>Tự động</button><button class='nut phu' value=manual>Thủ công</button>"
         "<button class='nut-chu' value=huy style='width:100%'>Huỷ</button></form></dialog>")


# The "suc khoe la" (18/12): AI chi co ich neu nguoi dung hieu ngay nen lam gi -> 1 nhan vat cay doi net mat theo
# trang thai luong (luat 2/3 lan chup), 1 cau viec can lam, 3 cham = 3 lan chup gan nhat. Mau chi o hinh + cham, chu giu mau chu.
SK = {tram.XANH: ("Cây đang khỏe", "Các lần chụp gần đây không thấy lá bệnh."),
      tram.VANG: ("Cần theo dõi", "Có lần chụp thấy lá lạ nhưng chưa chắc."),
      tram.DO: ("Lá có dấu hiệu bệnh", "2 trong 3 lần chụp gần nhất thấy lá nghi bệnh."),
      tram.XAM: ("Chưa đủ ảnh để đánh giá", "Bấm Chụp ngay để kiểm tra lá.")}


def cay_svg(t):
    """Nhan vat chau cay 64x64: la xanh/vang/dom nau/xam, mat cuoi / phang / lo / ngu theo trang thai luong."""
    la = {tram.XANH: "#3fae5a", tram.VANG: "#b3bd3c", tram.DO: "#86a046", tram.XAM: "#a7b0aa"}[t]
    mieng = {tram.XANH: "M27 47q5 5 10 0", tram.VANG: "M28 48h8", tram.DO: "M27 50q5-5 10 0", tram.XAM: "M29 48q3 2 6 0"}[t]
    mat = ("<path d='M23 43h5M36 43h5' stroke='#4a2f22' stroke-width='2' stroke-linecap='round'/>" if t == tram.XAM else
           "<circle cx='25.5' cy='43' r='2.3' fill='#4a2f22'/><circle cx='38.5' cy='43' r='2.3' fill='#4a2f22'/>")
    them = {tram.XANH: "<circle cx='21' cy='48' r='2.6' fill='#f08a8a' opacity='.55'/><circle cx='43' cy='48' r='2.6' fill='#f08a8a' opacity='.55'/>",
            tram.DO: "<circle cx='21' cy='15' r='2' fill='#7a4a24'/><circle cx='25' cy='21' r='1.6' fill='#7a4a24'/>"
                     "<circle cx='43' cy='17' r='2' fill='#7a4a24'/><path d='M47 34q2 4 0 6q-2-2 0-6z' fill='#7cc3ee'/>",
            tram.VANG: "<path d='M49 30q3-6-1-8' stroke='#4a2f22' stroke-width='1.6' fill='none' stroke-linecap='round'/>",
            tram.XAM: "<text x='46' y='30' font-size='9' font-weight='700' fill='#6b7570'>z</text>"}[t]
    tt = {tram.XANH: "tot", tram.VANG: "vang", tram.DO: "do", tram.XAM: "xam"}[t]
    return (f"<svg class='cay-hinh sk-{tt}' viewBox='0 0 64 64' aria-hidden='true'>"
            f"<path class='la la-t' d='M32 31C22 29 14 19 16 8c10 2 16 12 16 23z' fill='{la}'/>"
            f"<path class='la la-p' d='M32 31c10-2 18-12 16-23-10 2-16 12-16 23z' fill='{la}'/>"
            "<path d='M32 31v4' stroke='#5c8a3a' stroke-width='2'/>"
            "<path d='M17 36h30l-4 23H21z' fill='#d9895b'/><rect x='14' y='33' width='36' height='6' rx='3' fill='#c4734a'/>"
            f"{mat}<path d='{mieng}' stroke='#4a2f22' stroke-width='2' fill='none' stroke-linecap='round'/>{them}</svg>")


def the_suc_khoe(lg, link=False):
    """The suc khoe la cua luong co camera: hinh cay + tieu de + viec can lam + 3 lan chup gan nhat."""
    v = vong_moi(lg, 3)
    t = v[0][11] if v else tram.XAM
    moi = vung_gan(lg)[0]
    vg = f", vùng {moi['i'] + 1}/{moi['n']}" if moi else ""
    tieu, ly_do = SK[t]
    cham = "".join(f"<i class=cham style='background:{tram.dam.MAU.get(r[6], tram.MAU_LUONG[tram.XAM])}' "
                   f"title='{gio(r[1], r[2])}: {e(r[6])}'></i>" for r in reversed(v))
    ds = ", ".join(e(r[6]) for r in reversed(v))
    lan = (f"<p class=nho style='display:flex;gap:6px;align-items:center;margin-top:6px'>{cham}"
           f"<span class=an>{ds}. </span>Lần chụp mới nhất {gio(v[0][1], v[0][2])}{vg}</p>") if v else ""
    viec = "" if t == tram.XAM else f"<p class=sk-viec>{e(VIEC[t])}</p>"
    noi = (f"<div class=sk-chu><b class=sk-tieu>{e(tieu)}</b>" + ("" if link else f"<span class=nho>{e(ly_do)}</span>")
           + f"{viec}{lan}</div>"
           + ("<span class=mui aria-hidden=true>›</span>" if link else ""))
    m = tram.MAU_LUONG[t]
    the = "a href=/luong/" + lg if link else "section"
    return (f"<{the} class='suc-khoe kinh' style='--m:{m}' aria-label='Sức khỏe lá: {e(tieu)}'>{cay_svg(t)}{noi}"
            f"</{'a' if link else 'section'}>")


NGAN_KQ = {tram.dam.KHOE: "Khỏe", tram.dam.BENH: "Có vấn đề", tram.dam.NGO: "Chưa chắc"}


def ban_do_vung(lg):
    """Luoi o vuong dung theo vi tri servo (cot = pan, hang = tilt): mau = ket qua moi nhat cua vung, dau tich = da quet
    trong luot nay, vien dut = vung se chup tiep. Nguoi xem thay camera da nhin nhung dau, cho nao co la la."""
    moi, ds = vung_gan(lg)
    if not moi:
        return ""
    n, luot, da = moi["n"], moi["luot"], moi["da"]
    goc = {i: (v["pan"], v["tilt"]) for i, (_, v) in ds.items()}
    for i, pt in enumerate(tram.VUNG_MAC_DINH[:n]):
        goc.setdefault(i, pt)
    pans, tilts = sorted({p for p, _ in goc.values()}), sorted({t for _, t in goc.values()}, reverse=True)
    xong = {i for i, (_, v) in ds.items() if v["luot"] == luot}
    tiep = min((i for i in range(n) if i not in xong), default=0)
    o = ""
    for i in range(n):
        if i not in goc:
            continue
        kl, v = ds.get(i, (None, None))
        m = tram.dam.MAU.get(kl, tram.MAU_LUONG[tram.XAM]) if kl else "#9aa5a0"
        chu = NGAN_KQ.get(kl, "Không thấy lá" if kl else "Chưa quét")
        o += (f"<div class='vung{' tiep' if i == tiep else ''}' style='--m:{m};grid-column:{pans.index(goc[i][0]) + 1};"
              f"grid-row:{tilts.index(goc[i][1]) + 1}'><b>Vùng {i + 1}{' ✓' if i in xong else ''}</b>"
              f"<span>{e(chu)}{' · zoom ×' + str(v['zoom']) if v and v.get('zoom', 1) > 1 else ''}</span></div>")
    return (f"<section class='tam kinh ban-do-the'><p class=nho>Lượt quét {luot}: đã quét {da}/{n} vùng. Vùng đã quét thì bỏ qua "
            f"tới lượt sau; lá ở xa thì tự zoom ×2.</p>"
            f"<div class=ban-do style='grid-template-columns:repeat({len(pans)},1fr)'>{o}</div>"
            "<p class=nho>Viền nhấp nháy: vùng camera chụp tiếp theo.</p>"
            "<button class='nut phu' id=nut-quet type=button style='width:100%;margin-top:10px'>Quét lại 6 vùng</button></section>")


def lat(ten, trang):
    """Khung vuot ngang kieu iOS: nut chon cac muc (vien truot theo ngon tay) + trang bat dung cho (scroll-snap).
    Khong co JS van vuot duoc; JS chi dong bo nut chon voi vi tri vuot."""
    trang = [(t, h) for t, h in trang if h]
    if len(trang) < 2:
        return "".join(h for _, h in trang)
    nut = "".join(f"<button type=button role=tab data-lat={i} aria-selected={'true' if i == 0 else 'false'}>{e(t)}</button>"
                  for i, (t, _) in enumerate(trang))
    return (f"<div class=lat-khung style='--n:{len(trang)}'><div class=phan-doan role=tablist aria-label='{e(ten)}'>"
            f"<i class=thumb aria-hidden=true></i>{nut}</div><div class=lat>"
            + "".join(f"<div class=lat-trang role=tabpanel aria-label='{e(t)}'>{h}</div>" for t, h in trang) + "</div></div>")


def trang_vuon(csrf):
    s = trang_thai()
    ph = dau_trang(csrf) + f"<h1 class=lon data-tieu>{s['tieu']}</h1>"
    ph += f"<p class=dong-tt><i class='cham m-{'tot' if s['on'] else 'xau'}' data-cham></i><span data-phu>{e(s['phu'])}</span></p>"
    ph += (f"<div id=canh class='canh kinh'{'' if s['canh'] else ' hidden'}>"
           + "".join(f"<span><i class='cham m-{'xau' if s['tt'] == 'xau' else 'chu_y'}'></i>{e(x)}</span>" for x in s["canh"])
           + "</div>")
    ph += f"<div id=vuon data-so={len(s['luong'])}>" + "".join(khoi_luong(L) for L in s["luong"]) + "</div>"
    ph += ("<button class='them kinh' id=nut-them>＋ Thêm luống</button>"
           "<dialog id=sh-them class=sheet><form method=dialog><h3>Thêm luống</h3>"
           "<p class=nho>Gắn cảm biến vào node mới, cắm điện, chờ khoảng 1 phút để node vào Wi-Fi SmartFarm. "
           "Pi sẽ tìm node mới và hiện ở dưới.</p><div id=ds-node class='ds kinh'></div>"
           "<button class='nut phu' type=button id=tim-lai>Tìm lại</button>"
           "<button class='nut-chu' value=huy style='width:100%'>Đóng</button></form></dialog>")
    return khung(ph + SHEET, "Vườn", s["tt"], csrf)


NGAN = {tram.XANH: "Ổn", tram.VANG: "Theo dõi", tram.DO: "Nghi bệnh", tram.XAM: "Chưa có ảnh"}
DO_THI = [("dat", "Đất", "%", 3, 0, 100, "#2a8fc4"), ("nhiet", "Nhiệt độ", "°C", 1, None, None, "#e0773a"),
          ("am", "Độ ẩm", "%", 2, 0, 100, "#4a86e8"), ("sang", "Ánh sáng", "%", 5, 0, 100, "#d79a00")]


def bieu_do(rows):
    """Bieu do 24 h: moi lan 1 chi so (nut chon kieu iOS), cham/re ngon tay de xem so tung moc 10 phut."""
    if len(rows) < 2:
        return "<p class=nho>Chưa đủ số để vẽ. Biểu đồ hiện sau khoảng 20 phút trạm chạy.</p>"
    W, H, L, R, T, B = 360, 170, 28, 8, 10, 22
    t0, t1 = rows[0][0], rows[-1][0]
    o, nut, bd = "", "", ""
    for i, (k, ten, dv, cot, lo, hi, mau) in enumerate(DO_THI):
        o += f"<input class=an type=radio name=dt id=dt-{k}{' checked' if i == 0 else ''}>"
        nut += f"<label for=dt-{k}>{ten}</label>"
        pts = [(r[0], r[cot] if k != "sang" else (None if r[5] is None else (4095 - r[5]) / 4095 * 100)) for r in rows]
        pts = [p for p in pts if p[1] is not None]
        if len(pts) < 2:
            bd += f"<div class='bd bd-{k}'><p class=nho>Chưa có số.</p></div>"
            continue
        if lo is None:
            lo, hi = int(min(p[1] for p in pts)) - 2, int(max(p[1] for p in pts)) + 3

        def x(t):
            return L + (t - t0) / max(1, t1 - t0) * (W - L - R)

        def y(v):
            return T + (1 - (v - lo) / (hi - lo)) * (H - T - B)
        xy = [(x(t), y(v), time.strftime("%H:%M", time.localtime(t)), f"{vn(format(v, '.1f' if k == 'nhiet' else '.0f'))} {dv}")
              for t, v in pts]
        luoi = "".join(f"<line x1={L} x2={W - R} y1={y(g):.1f} y2={y(g):.1f} stroke='currentColor' stroke-opacity=.12 />"
                       f"<text x={L - 6} y={y(g) + 4:.1f} text-anchor=end>{g:.0f}</text>" for g in (lo, (lo + hi) / 2, hi))
        duong = " ".join(f"{a:.1f},{b:.1f}" for a, b, _, _ in xy)
        vung = f"{xy[0][0]:.1f},{H - B} {duong} {xy[-1][0]:.1f},{H - B}"
        pts_js = e(json.dumps([[round(a, 1), round(b, 1), c, d] for a, b, c, d in xy], ensure_ascii=False))
        bd += (f"<div class='bd bd-{k} do-thi'><svg viewBox='0 0 {W} {H}' role=img aria-label='{ten} 24 giờ qua, "
               f"từ {xy[0][3]} lúc {xy[0][2]} tới {xy[-1][3]} lúc {xy[-1][2]}' data-pts='{pts_js}'>"
               f"{luoi}<polygon points='{vung}' fill='{mau}' fill-opacity=.12 />"
               f"<polyline points='{duong}' fill=none stroke='{mau}' stroke-width=2 stroke-linejoin=round stroke-linecap=round />"
               f"<circle cx={xy[-1][0]:.1f} cy={xy[-1][1]:.1f} r=4.5 fill='{mau}' style='stroke:var(--dac);stroke-width:2' />"
               f"<circle class=tro r=5 fill='{mau}' style='stroke:var(--dac);stroke-width:2;display:none' />"
               f"<text x={L} y={H - 6}>{xy[0][2]}</text><text x={W - R} y={H - 6} text-anchor=end>{xy[-1][2]}</text>"
               f"</svg><div class=meo></div><p class=nho>Bây giờ <b>{xy[-1][3]}</b>. Chạm biểu đồ để xem từng lúc.</p></div>")
    return f"{o}<div class=phan role=radiogroup aria-label='Chọn chỉ số'>{nut}</div>{bd}"


def cb_luc_chup(vong_id):
    """So cam bien bed1 luc chup (tram luong that luu kem), "" neu DB cu khong co cot cam_bien."""
    try:
        c = ro(db_tram())
        try:
            r = c.execute("SELECT cam_bien FROM vong WHERE id=?", (vong_id,)).fetchone()
        finally:
            c.close()
        t, h, d, sg = json.loads(r[0])
    except (sqlite3.Error, TypeError, ValueError):
        return ""
    return (f"<p class=nho>Lúc chụp: {vn(so(t, '.1f'))}°C, ẩm {so(h)}%, đất {so(d)}%, ánh sáng {so(sg)}%</p>")


def quet_lai():
    """Nho tram quet lai ca 6 vung (tram chay nen ~1 phut, trang tu tai lai de thay ban do to mau dan)."""
    import urllib.request
    try:
        urllib.request.urlopen("http://127.0.0.1:8002/quet-lai", data=b"luong=" + LUONG_CAM.encode(), timeout=10).read()
    except OSError:
        return "Trạm camera chưa chạy."
    return "Camera đang quét lại 6 vùng, khoảng 1 phút. Bản đồ tự cập nhật."


def chup_ngay():
    """Nho tram (cong 8002, chi 127.0.0.1) chup luong 1 ngay; tra ve ket luan moi nhat."""
    import urllib.request
    truoc = vong_moi(LUONG_CAM)
    try:
        urllib.request.urlopen("http://127.0.0.1:8002/chup", data=b"luong=" + LUONG_CAM.encode(), timeout=90).read()
    except OSError:
        return "Trạm camera chưa chạy."
    v = vong_moi(LUONG_CAM)
    return f"Đã chụp: {v[0][6]}." if v and v != truoc else "Chưa chụp được, thử lại sau."


def trang_luong(lg, csrf, tb=""):
    s = trang_thai()
    L = next(x for x in s["luong"] if x["id"] == lg)
    ph = dau_trang(csrf, "<a href=/>‹ Vườn</a>")
    if tb:
        ph += f"<p class='canh kinh' role=status>{e(tb)}</p>"
    ph += (f"<h1 class=lon>{e(L['ten'])}</h1><p class=dong-tt><i class='cham m-{'tot' if L['on'] else 'xau'}'></i>"
           f"<span>Node {e(L['node'])}, {e(L['phu'].lower())}</span></p>")
    ph += khoi_luong(L, chi_tiet=True)
    v = vong_moi(lg, 6) if lg == LUONG_CAM else []
    if lg == LUONG_CAM:
        ph += "<h2>Lá luống này</h2>" + lat("Lá luống này", [("Sức khỏe lá", the_suc_khoe(lg)), ("Bản đồ vùng", ban_do_vung(lg))])
    if v:
        r0 = v[0]
        ph += (f"<section class='tam kinh'><img src='/anh/{lg}.jpg?{r0[1]:.0f}' "
               f"alt='Ảnh lá luống này, có khung quanh từng lá AI tìm thấy' loading=lazy>"
               f"<p style='margin-top:12px'><b>{e(r0[6])}</b></p>"
               f"<p class=nho>{gio(r0[1], r0[2])}, {r0[8]} lá, AI chạy {r0[10]:.0f} ms trên Pi</p>"
               + cb_luc_chup(r0[0])
               + (f"<p class=nho>Nghi: {e(r0[9])}. Cần người có chuyên môn xác nhận.</p>" if r0[9] else "") +
               f"<form method=post action=/phan-hoi class=hang style='margin-top:12px'><input type=hidden name=csrf value={csrf}>"
               f"<input type=hidden name=luong value={lg}><input type=hidden name=vong value={r0[0]}>"
               "<span class=nho style='flex:1'>Kết quả đúng không?</span>"
               "<button class=nut name=dung value=1>Đúng</button><button class='nut phu' name=dung value=0>Sai</button></form>"
               "<button class='nut phu' id=nut-chup type=button style='width:100%;margin-top:10px'>Chụp ngay</button>"
               "<details><summary>Các lần chụp trước</summary><table><tr><th>Lúc<th>Kết luận<th>Luống</tr>"
               + "".join(f"<tr><td>{gio(r[1], r[2])}<td>{e(r[6])}<td>{e(NGAN.get(r[11], r[11]))}" for r in v) + "</table>"
               f"<p class=nho>Mô hình: {e(r0[12])}</p></details></section>")
    elif lg == LUONG_CAM:
        ph += ("<section class='tam kinh'><p>Chưa có lần chụp nào.</p>"
               "<button class='nut phu' id=nut-chup type=button style='width:100%;margin-top:10px'>Chụp ngay</button></section>")
    p, cn = CAY[L["cay"]], L["cay_node"]
    nhan = ("chưa báo (firmware cũ)" if not cn else CAY[cn]["ten"] if cn in CAY else "ngưỡng mặc định")
    ph += (f"<section class='tam kinh'><h3>Cây trồng</h3><form method=post action=/cay class=hang>"
           f"<input type=hidden name=csrf value={csrf}><input type=hidden name=luong value={lg}>"
           "<label class=an for=chon-cay>Loại cây</label><select class=o-nhap id=chon-cay name=cay style='flex:1'>"
           + "".join(f"<option value={k}{' selected' if k == L['cay'] else ''}>{e(v['ten'])}</option>" for k, v in CAY.items())
           + "</select><button class=nut>Đổi cây</button></form>"
           f"<p class=nho>Tự động tưới khi đất dưới {p['dry']}%, ngừng ở {p['wet']}%. Mái che bật từ {p['hot']}°C, "
           f"tắt dưới {p['cool']}°C. Nhiệt độ tốt {p['nhiet'][0]}–{p['nhiet'][1]}°C, pH tốt {vn(str(p['ph'][0]))}–{vn(str(p['ph'][1]))}.</p>"
           f"<p class=nho>Trạm đang dùng: {e(nhan)}"
           + (" (khác lựa chọn, chờ trạm nhận hoặc chọn lại)" if cn != L["cay"] else "") + "</p></section>")
    rows = cam_bien_24h(L["node"])
    bang = "".join(f"<tr><td>{time.strftime('%H:%M', time.localtime(r[0]))}<td>{vn(so(r[1], '.1f'))}<td>{so(r[2])}"
                   f"<td>{so(r[3])}<td>{so(None if r[5] is None else (4095 - r[5]) / 4095 * 100)}" for r in rows[-12:])
    ph += (f"<section class='tam kinh'><h3>24 giờ qua</h3>{bieu_do(rows)}<details><summary>Xem dạng bảng</summary>"
           "<table><tr><th>Lúc<th>°C<th>Độ ẩm %<th>Đất %<th>Sáng %</tr>"
           f"{bang}</table><p class=nho>Mỗi dòng là trung bình 10 phút.</p></details></section>")
    if lg != LUONG_CAM:
        ph += f"<button class='nut-chu' id=nut-go data-lg={lg} style='width:100%;color:var(--xau);margin-top:14px'>Gỡ luống này</button>"
    return khung(ph + SHEET, L["ten"], s["tt"], csrf)


# ---------------------------------------------------------------- may chu
def chay_web(host):
    phien = Phien()

    class H(BaseHTTPRequestHandler):
        def tra(self, data, kieu="text/html; charset=utf-8", ma=200, cookie=None):
            self.send_response(ma)
            self.send_header("Content-Type", kieu)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; img-src 'self'")
            if cookie is not None:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(data)

        def ve_dau(self, url, cookie=None):
            self.send_response(303)
            self.send_header("Location", url)
            self.send_header("Content-Length", "0")
            if cookie is not None:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()

        def sec(self):
            https = APP_HTTPS or self.headers.get("Host", "").split(":")[0].endswith(".ts.net")
            return "; Secure" if https else ""

        def tok(self):
            c = SimpleCookie(self.headers.get("Cookie", ""))
            return c["phien"].value if "phien" in c else None

        def form(self):
            n = min(int(self.headers.get("Content-Length") or 0), 2000)
            return {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode(errors="replace")).items()}

        def do_GET(self):
            p, ph = self.path.split("?")[0], phien.lay(self.tok())
            if p == "/dang-nhap":
                return self.tra(trang_dang_nhap().encode())
            if p == "/app.js":
                return self.tra(JS.encode(), "text/javascript; charset=utf-8")
            if not ph:
                return self.ve_dau("/dang-nhap")
            if p == "/":
                return self.tra(trang_vuon(ph[1]).encode())
            if p == "/api":
                return self.tra(json.dumps(trang_thai(), ensure_ascii=False).encode(), "application/json")
            if p == "/api/quet":
                return self.tra(json.dumps(quet_node(), ensure_ascii=False).encode(), "application/json")
            if p.startswith("/luong/") and p[7:] in {i for i, _, _ in luong_ds()}:
                tb = parse_qs(self.path.split("?", 1)[1]).get("tb", [""])[0][:200] if "?" in self.path else ""
                return self.tra(trang_luong(p[7:], ph[1], tb).encode())
            lg = p[5:-4] if p.startswith("/anh/") and p.endswith(".jpg") else None
            if lg == LUONG_CAM and (tram.RUN / f"{lg}.jpg").exists():
                return self.tra((tram.RUN / f"{lg}.jpg").read_bytes(), "image/jpeg")
            self.send_error(404)

        def do_POST(self):
            f, tok = self.form(), self.tok()
            if self.path == "/dang-nhap":
                if time.time() < phien.khoa_den:
                    return self.tra(trang_dang_nhap(f"Sai quá {SAI_TOI_DA} lần, thử lại sau "
                                                    f"{phien.khoa_den - time.time():.0f} giây.").encode(), ma=429)
                if not MK.exists():
                    return self.tra(trang_dang_nhap("Chưa đặt mật khẩu: chạy lệnh dat-mat-khau trên Pi.").encode(), ma=503)
                if dung_mk(f.get("mk", "")):
                    phien.sai = 0
                    return self.ve_dau("/", f"phien={phien.tao()}; Path=/; HttpOnly{self.sec()}; SameSite=Strict; "
                                            f"Max-Age={PHIEN_S}")
                phien.sai += 1
                time.sleep(1)
                if phien.sai >= SAI_TOI_DA:
                    phien.sai, phien.khoa_den = 0, time.time() + KHOA_S
                    print(time.strftime("%H:%M:%S"), "khoa dang nhap 5 phut", flush=True)
                return self.tra(trang_dang_nhap("Sai mật khẩu.").encode(), ma=401)
            ph = phien.lay(tok)
            if not ph:
                return self.ve_dau("/dang-nhap")
            if not hmac.compare_digest(f.get("csrf", ""), ph[1]):
                return self.send_error(403)
            lg = f.get("luong", LUONG_CAM)
            if self.path == "/lenh":
                viec, di = f.get("viec"), None
                if viec == "chup":
                    kq, di = chup_ngay(), f"/luong/{LUONG_CAM}"
                elif viec == "quet_lai":
                    kq, di = quet_lai(), f"/luong/{LUONG_CAM}#quet"
                elif viec == "them":
                    lg_moi = them_luong(f.get("node", ""))
                    kq = f"Đã thêm {lg_moi.replace('luong_', 'Luống ')}." if lg_moi else "Node này không còn trực tuyến, hãy tìm lại."
                    di = "/" if lg_moi else None
                elif viec == "go" and lg != LUONG_CAM:
                    kq, di = ("Đã gỡ luống.", "/") if go_luong(lg) else ("Không tìm thấy luống.", None)
                elif not node_cua(lg):
                    return self.send_error(400)
                elif viec == "tuoi" and f.get("giay") in ("5", "10", "20"):
                    kq = lenh_node(lg, ["--on", f["giay"]], int(f["giay"]))
                elif viec == "dung":
                    kq = lenh_node(lg, ["--on", "0"], 0)
                elif viec == "mai" and f.get("bat") in ("0", "1"):
                    kq = lenh_node(lg, ["--roof", f["bat"]], -1)
                elif viec == "che_do" and f.get("v") in ("auto", "manual"):
                    kq = lenh_node(lg, ["--mode", f["v"]], -2)
                else:
                    return self.send_error(400)
                print(time.strftime("%H:%M:%S"), "lenh", viec, "->", kq, flush=True)
                time.sleep(0.3)  # cho logger ghi su kien vao farm.db de trang thai tra ve la moi
                return self.tra(json.dumps(dict(tb=kq, tt=trang_thai(), di=di), ensure_ascii=False).encode(),
                                "application/json")
            if self.path == "/dang-xuat":
                phien.xoa(tok)
                return self.ve_dau("/dang-nhap", f"phien=; Path=/; HttpOnly{self.sec()}; SameSite=Strict; Max-Age=0")
            from urllib.parse import quote
            if self.path == "/cay" and node_cua(lg) and f.get("cay") in CAY:
                return self.ve_dau(f"/luong/{lg}?tb=" + quote(dat_cay(lg, f["cay"])))
            if lg != LUONG_CAM:
                return self.send_error(400)
            if self.path == "/phan-hoi":
                v = [r for r in vong_moi(lg, 50) if str(r[0]) == f.get("vong")]
                if not v or f.get("dung") not in ("0", "1"):
                    return self.send_error(400)
                app_db().execute("INSERT INTO phan_hoi(ts,luong,vong_id,db,ket_luan,dung,mo_hinh) VALUES(?,?,?,?,?,?,?)",
                                 (time.time(), lg, v[0][0], db_tram().name, v[0][6], int(f["dung"]), v[0][12]))
                return self.ve_dau(f"/luong/{lg}?tb=" + quote("Đã lưu ý kiến của bạn. Cảm ơn bạn!"))
            self.send_error(404)

        def log_message(self, *args):
            pass

    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    # gui lai ho so cay moi luong luc khoi dong (node moi / broker moi khoi dong van nhan dung nguong); chay nen, khong cho
    threading.Thread(target=gui_ho_so_khi_khoi_dong, daemon=True).start()
    print(f"san sang: {host}:{PORT}", flush=True)
    ThreadingHTTPServer((host, PORT), H).serve_forever()


def pid_song():
    try:
        pid = int((RUN / "app.pid").read_text())
        return pid if Path(__file__).name in Path(f"/proc/{pid}/cmdline").read_text() else None
    except (OSError, ValueError):
        return None


def bat(mo_mang):
    if pid_song():
        sys.exit("app dang chay roi")
    RUN.mkdir(exist_ok=True)
    if not MK.exists():
        print("CHU Y: chua dat mat khau -> chay: venv/bin/python app_gia_lap.py dat-mat-khau")
    cmd = [sys.executable, str(Path(__file__).resolve()), "web"] + (["--mo-mang"] if mo_mang else [])
    with open(RUN / "app.log", "a") as log:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    (RUN / "app.pid").write_text(str(p.pid))
    for _ in range(40):
        time.sleep(0.25)
        if "san sang" in (RUN / "app.log").read_text()[-2000:]:
            return print(f"DA BAT app gia lap, cong {PORT}")
        if p.poll() is not None:
            break
    print((RUN / "app.log").read_text()[-1500:])
    sys.exit("app khong bat duoc")


def tat():
    pid = pid_song()
    if pid:
        os.kill(pid, signal.SIGTERM)
        print("da tat app gia lap")
    (RUN / "app.pid").unlink(missing_ok=True)


def dat_mat_khau():
    a = getpass.getpass("Mat khau moi cho app (>= 8 ky tu): ")
    if len(a) < 8 or a != getpass.getpass("Go lai: "):
        sys.exit("khong khop hoac qua ngan, chua luu")
    RUN.mkdir(exist_ok=True)
    old = os.umask(0o077)
    try:
        MK.write_text(bam(a) + "\n")
    finally:
        os.umask(old)
    os.chmod(MK, 0o600)
    print("da luu mat khau (da bam) vao", MK)


def main():
    ap = argparse.ArgumentParser(description="App toi thieu tren du lieu GIA LAP")
    ap.add_argument("lenh", choices=("bat", "tat", "web", "dat-mat-khau"))
    ap.add_argument("--mo-mang", action="store_true", help="mo cho may khac trong LAN (van can dang nhap)")
    a = ap.parse_args()
    if a.lenh == "dat-mat-khau":
        return dat_mat_khau()
    if a.lenh == "bat":
        return bat(a.mo_mang)
    if a.lenh == "tat":
        return tat()
    tram.KICH_BAN.update(tram.KICH_BAN_DEMO) if db_tram() and db_tram().name == "tram_gia_lap_demo.db" else None
    chay_web("0.0.0.0" if a.mo_mang else "127.0.0.1")


if __name__ == "__main__":
    main()
