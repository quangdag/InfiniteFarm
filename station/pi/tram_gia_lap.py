#!/usr/bin/env python3
"""GIẢ LẬP TRẠM – CHỈ DÙNG ĐỂ DEMO 12/12 khi chưa có cây/camera/ESP32 thật; KHÔNG đưa số ở đây vào báo cáo/ketqua
(trừ khi ghi rõ "giả lập"). Bản tối thiểu của phần mềm trạm theo HANDOFF mục 4.1 + mục 15 (25/11 22:20):

  moi vong (mac dinh 60 s), voi tung luong:
    1. lay anh: "camera gia lap" = anh mau theo kich ban cua luong (hoac --camera-that: chup bang rpicam-still)
    2. kiem tra chat luong: do sang TB < 35 -> "Ảnh không đạt (tối)", > 235 -> (chói), phuong sai Laplacian < 25 -> (mờ):
       KHONG chay AI. Nguong khoi diem do 12/12 tren anh co san (anh camera that bi toi ~7, anh la it nhat 70 / 31,5).
    3. AI 2 tang NCNN FP16 (demo_anh_mau.AI: K = 10 la, conf 0,25 / IoU 0,5, vung Khong chac chan theo danh_sach_model.csv)
       khong thay la -> "Không có lá trong ảnh"
    4. luat 2/3: luong DO khi >= 2 trong 3 vong gan nhat ket luan "Có vấn đề"; VANG khi co 1 vong co van de hoac
       khong chac; XANH khi co ket luan va khong co van de; XAM khi chua co ket luan nao
    5. diem nguy co nam (UOC LUONG, chua hieu chuan) tu nhiet/am node gia lap
    6. luu SQLite rieng (~/smartfarm/tram_gia_lap/tram_gia_lap.db) kem co time_ok (timedatectl NTPSynchronized)
    7. luong chuyen DO -> ghi 1 canh bao (toi da 1/luong/ngay); chua gui Telegram
  AI KHONG BAO GIO RA LENH BOM: file nay khong ket noi MQTT, khong gui lenh nao.

Chay tren Pi (~/smartfarm/tram_gia_lap.py), khong can sudo:
    venv/bin/python tram_gia_lap.py bat [--chu-ky 60]   chay nen + trang web cong 8002 (xem qua ssh -L 8002:127.0.0.1:8002)
    venv/bin/python tram_gia_lap.py tat
    venv/bin/python tram_gia_lap.py vong --so 10        chay 10 vong ngay (khong web), in ket qua
"""
import argparse
import html
import json
import os
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import demo_anh_mau as dam  # noqa: E402  (AI 2 tang, ve khung, so lieu cam bien gia lap)
import camera_on_dinh as cod  # noqa: E402  (luong 3 ot: camera Pi that, che do on dinh)

RUN = HERE / "tram_gia_lap"
DB = RUN / "tram_gia_lap.db"
PORT = 8002
SANG_MIN, SANG_MAX, NET_MIN = 35, 235, 25
KHONG_DAT = "Ảnh không đạt"
KHONG_LA = "Không có lá trong ảnh"
MO_HINH = "tang1_v2 + tang2_cachua_v5 + tang2b_ten_benh_v1 (NCNN FP16)"
MO_HINH_LUONG = {"luong_3": "tang1_v2 + tang2_ot_v5 (NCNN FP16), 3 khung + bỏ phiếu 2/3"}
XANH, VANG, DO, XAM = "Bình thường", "Theo dõi", "Cảnh báo bệnh", "Chưa đủ dữ liệu"
MAU_LUONG = {XANH: "#1f8a4c", VANG: "#c77700", DO: "#c62828", XAM: "#5f6b66"}

# Kich ban "camera gia lap" cua tung luong (anh that co san tren Pi; vong thu 6 cua luong 1 la anh camera that bi toi)
KICH_BAN = {
    "luong_1": dict(ten="Luống 1 – cà chua (kịch bản: cây khỏe)", cay="ca_chua_la", node="node_gia_lap",
                    anh=[f"m0_imgs/khoe_{i:02d}.jpg" for i in (1, 4, 13, 14, 15, 16, 18, 19)], anh_toi_moi=6),
    "luong_2": dict(ten="Luống 2 – cà chua (kịch bản: lá bệnh)", cay="ca_chua_la", node=None,
                    anh=[f"m0_imgs/benh_{i:02d}.jpg" for i in range(20)], anh_toi_moi=0),
    # Luong 3: KHONG co anh mau ot tren Pi -> moi vong chup that bang camera Pi (che do on dinh: AWB khoa, chong soc 50 Hz,
    # 3 khung + bo phieu 2/3; xoay/AWB lay tu trang 8004 qua camera_cai_dat.json). Anh moi nhat ghi de, khong luu kho.
    "luong_3": dict(ten="Luống 3 – ớt (camera Pi thật, chế độ ổn định)", cay="ot_la", node=None, anh=[], anh_toi_moi=0,
                    camera=True),
}
# BO ANH DEMO (mac dinh khi bat): anh CHON TRUOC ma AI nhan dung (kiem 12/12, m6_vv_12-12_chi_tiet.csv) de trinh dien luong
# chay dung thiet ke; KHONG phai ti le that. Luong 2: 1 anh khoe roi anh benh -> thay luat 2/3 doi xanh -> vang -> do.
KICH_BAN_DEMO = {
    "luong_1": dict(KICH_BAN["luong_1"], ten="Luống 1 – cà chua (bộ ảnh demo: lá khỏe)",
                    anh=[f"m0_imgs/khoe_{i:02d}.jpg" for i in (14, 16, 18)], anh_toi_moi=6),
    "luong_2": dict(KICH_BAN["luong_2"], ten="Luống 2 – cà chua (bộ ảnh demo: lá bắt đầu bệnh)",
                    anh=["m0_imgs/khoe_14.jpg"] + [f"m0_imgs/benh_{i:02d}.jpg" for i in (3, 7, 11, 15, 19)]),
}
# LUONG THAT (17/12, --luong-that): chi luong 1 = luong ca chua that, camera Pi nhin tu tren cao (che do on dinh 3 khung),
# node ESP32 bed1 tren PCB. Ket hop voi node: khong chup khi bom dang chay / vua tuoi (la uot bong -> AI de sai), khong chup
# khi cam bien anh sang bao toi; moi lan chup luu kem so cam bien that. AI van KHONG ra lenh bom.
NODE_THAT, FARM_DB = "bed1", HERE / "farm.db"
NGHI_SAU_TUOI_S, SANG_TOI_PCT = 120, 9  # 9 %: phong toi nhat do duoc 3700 (~10 %) van chup, che tay 3750-3815 (<= 8 %) thi bo
LUONG_THAT = {"luong_1": dict(ten="Luống 1 (luống thật)", cay="ca_chua_la", node=NODE_THAT, anh=[], anh_toi_moi=0, camera=True)}
GHI_DEMO = ("BỘ ẢNH DEMO – ảnh chọn trước, không phải tỉ lệ thật; số thật xem Step 3 "
            "(báo nhầm lá khỏe 17,4%) và Step 6 (m6_vv_matrix_12-12.csv).")
BO_ANH = "day-du"
ANH_TOI = sorted((HERE / "step4/anh_cam").glob("*.jpg"))   # 20 anh chup that bang camera Pi luc troi toi (Step 4)

SCHEMA = """
CREATE TABLE IF NOT EXISTS vong(id INTEGER PRIMARY KEY, ts REAL, time_ok INTEGER, luong TEXT, cay TEXT, nguon TEXT,
  anh TEXT, sang REAL, net REAL, chat_luong TEXT, ket_luan TEXT, p_max REAL, so_la INTEGER, n_benh INTEGER,
  n_ngo INTEGER, n_khoe INTEGER, nghi TEXT, ms REAL, trang_thai TEXT, nguy_co_nam INTEGER, mo_hinh TEXT);
CREATE TABLE IF NOT EXISTS canh_bao(id INTEGER PRIMARY KEY, ts REAL, time_ok INTEGER, luong TEXT, noi_dung TEXT,
  da_gui TEXT);
"""


APP_DB = HERE / "app_gia_lap" / "app_gia_lap.db"
CAY_AI = {"ca_chua": "ca_chua_la", "ot": "ot_la", "dua_leo": "dua_leo_la"}


def cay_theo_app(lg, mac_dinh):
    """Loai cay nguoi dung chon tren app (bang cay_luong) -> nhom mo hinh AI; chua chon / loi doc thi giu mac dinh."""
    try:
        c = sqlite3.connect(f"file:{APP_DB}?mode=ro", uri=True, timeout=2)
        try:
            row = c.execute("SELECT cay FROM cay_luong WHERE luong=?", (lg,)).fetchone()
        finally:
            c.close()
    except sqlite3.Error:
        return mac_dinh
    return CAY_AI.get(row[0], mac_dinh) if row else mac_dinh


# Quet theo vung (18/12): luoi 3 pan x 2 tilt cach 30 / 25 do (camera V2 nhin ~62 x 49 do -> 2 vung ke nhau chong it),
# thu tu ran ran cho servo di ngan. Moi lan chup lay vung CHUA quet trong luot; quet het 6 vung moi sang luot moi.
# Ghi de bang "vung": [[pan, tilt], ...] trong camera_cai_dat.json. Luot dang do luu file -> mat dien van nho.
VUNG_MAC_DINH = [(-30, 0), (0, 0), (30, 0), (30, -25), (0, -25), (-30, -25)]
VUNG_FILE = RUN / "vung_quet.json"
LA_IT, ZOOM = 2, 2  # it hon 2 la hop le o x1 -> tu chup lai x2 (la xa / nho), giu lan thay nhieu la hon


def vung_tiep(n):
    """(chi so vung chua quet dau tien, trang thai luot {da, luot}); het vung thi mo luot moi."""
    try:
        st = json.loads(VUNG_FILE.read_text())
        st = {"da": [int(x) for x in st["da"] if 0 <= int(x) < n], "luot": int(st["luot"])}
    except (OSError, ValueError, KeyError, TypeError):
        st = {"da": [], "luot": 1}
    con = [k for k in range(n) if k not in st["da"]]
    if not con:
        st, con = {"da": [], "luot": st["luot"] + 1}, list(range(n))
    return con[0], st


def danh_dau_vung(k, st):
    st["da"] = sorted(set(st["da"]) | {k})
    ghi_vung(st)


def ghi_vung(st):
    tmp = VUNG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st))
    tmp.replace(VUNG_FILE)


def quay_camera(pan, tilt):
    """Quay camera toi (pan, tilt). pan_tilt.py duoc `make pi-servo-setup` chep vao ~/smartfarm.
    Chua co servo / PWM / file -> False, tram chup o goc hien tai (van chay duoc: plug and demo)."""
    try:
        from pan_tilt import PanTilt
        PanTilt().move(pan, tilt)
        return True
    except (ImportError, OSError, SystemExit) as ex:  # PanTilt goi sys.exit khi chua bat PWM
        print("khong quay duoc camera:", repr(ex), flush=True)
        return False


def time_ok():
    """Gio dang tin duoc: NTP da dong bo, hoac BAT_DEMO vua dat gio Pi theo laptop (file /tmp mat khi Pi khoi dong lai,
    luc do gio Pi lai sai vi khong co pin dong ho)."""
    if Path("/tmp/smartfarm_gio_laptop").exists():
        return True
    try:
        return subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"], capture_output=True,
                              text=True, timeout=5).stdout.strip() == "yes"
    except (OSError, subprocess.SubprocessError):
        return False


def chat_luong(bgr):
    import cv2
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    s = 640 / max(g.shape)
    g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    sang, net = float(g.mean()), float(cv2.Laplacian(g, cv2.CV_64F).var())
    loi = "tối" if sang < SANG_MIN else "chói" if sang > SANG_MAX else "mờ" if net < NET_MIN else None
    return sang, net, loi


def nguy_co_nam(nhiet, am):
    """0-100, UOC LUONG don gian (am cao keo dai + 15-27 do C thuan loi cho nam/moc suong). Chua hieu chuan."""
    if nhiet is None or am is None:
        return None
    f_am = min(1.0, max(0.0, (am - 75) / 20))
    f_t = 1.0 if 15 <= nhiet <= 27 else max(0.0, 1 - min(abs(nhiet - 15), abs(nhiet - 27)) / 6)
    return round(100 * f_am * f_t)


def trang_thai(ket_luans):
    """Luat 2/3 tren 3 vong gan nhat (moi nhat dau tien)."""
    ba = ket_luans[:3]
    if sum(k == dam.BENH for k in ba) >= 2:
        return DO
    if any(k in (dam.BENH, dam.NGO) for k in ba):
        return VANG
    if any(k == dam.KHOE for k in ba):
        return XANH
    return XAM


class Tram:
    def __init__(self, k, camera_that=False):
        RUN.mkdir(exist_ok=True)
        self.ai, self.camera_that, self.khoa = dam.AI(k), camera_that, threading.Lock()
        self.db = sqlite3.connect(str(DB), check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        try:
            self.db.execute("ALTER TABLE vong ADD COLUMN cam_bien TEXT")  # 17/12: [nhiet, am, dat, sang %] luc chup
        except sqlite3.OperationalError:
            pass  # da co cot
        try:
            self.db.execute("ALTER TABLE vong ADD COLUMN vung TEXT")  # 18/12: {i, n, pan, tilt, zoom, luot, da}
        except sqlite3.OperationalError:
            pass
        self.dem = {lg: self.db.execute("SELECT COUNT(*) FROM vong WHERE luong=?", (lg,)).fetchone()[0] for lg in KICH_BAN}
        self.dang_quet = threading.Lock()

    def quet_lai(self, lg):
        """Nut "Quet lai" (app / dashboard, 18/12): mo luot moi va chup lien het cac vung trong luong nen (~1 phut).
        Dang quet thi bo qua lan bam sau. Khong co servo thi vung khong duoc danh dau -> chi chup 1 lan roi dung."""
        if not self.dang_quet.acquire(blocking=False):
            return False

        def chay():
            try:
                n = len(cod.doc_cai_dat().get("vung") or VUNG_MAC_DINH)
                _, st = vung_tiep(n)
                ghi_vung({"da": [], "luot": st["luot"] + (1 if st["da"] else 0)})
                for _ in range(n):
                    self.vong(lg)
                    if len(vung_tiep(n)[1]["da"]) in (0, n):  # xong luot (hoac luot moi da mo)
                        break
            except Exception as ex:
                print("loi quet lai:", repr(ex), flush=True)
            finally:
                self.dang_quet.release()
        threading.Thread(target=chay, daemon=True).start()
        return True

    def bo_qua(self, lg, kb, t0, tok, ly_do):
        """Ghi 1 vong "Khong chup (ly do)": khong chay AI, khong tinh vao luat 2/3."""
        truoc = [x for (x,) in self.db.execute("SELECT ket_luan FROM vong WHERE luong=? ORDER BY id DESC LIMIT 2", (lg,))]
        tt = trang_thai(truoc)
        self.db.execute("INSERT INTO vong(ts,time_ok,luong,cay,nguon,anh,chat_luong,ket_luan,so_la,ms,trang_thai,mo_hinh) "
                        "VALUES(?,?,?,?,?,?,?,?,0,0,?,?)", (t0, int(tok), lg, kb["cay"], "camera Pi", "", ly_do,
                                                          f"Không chụp ({ly_do})", tt, MO_HINH))
        print(f"{time.strftime('%H:%M:%S')} {lg} khong chup: {ly_do}", flush=True)
        bao_oled(f"Không chụp ({ly_do})")
        return tt

    def lay_anh(self, lg):
        kb, n = KICH_BAN[lg], self.dem[lg]
        if kb.get("camera"):
            return RUN / f"cap_{lg}.jpg", "camera Pi (ổn định)"
        if self.camera_that and lg == "luong_1":
            f = RUN / "cap.jpg"
            subprocess.run(["rpicam-still", "-n", "-t", "800", "--width", "3280", "--height", "2464", "-o", str(f)],
                           check=True, capture_output=True, timeout=30)
            return f, "camera Pi"
        if kb["anh_toi_moi"] and ANH_TOI and n % kb["anh_toi_moi"] == kb["anh_toi_moi"] - 1:
            return ANH_TOI[(n // kb["anh_toi_moi"]) % len(ANH_TOI)], "ảnh camera thật lúc trời tối"
        return HERE / kb["anh"][n % len(kb["anh"])], "ảnh mẫu"

    def vong(self, lg):
        import cv2
        with self.khoa:
            kb, t0, tok = KICH_BAN[lg], time.time(), time_ok()
            if kb["node"] == NODE_THAT:  # luong that: AI dung dung cay nguoi dung chon tren app (18/12)
                kb = dict(kb, cay=cay_theo_app(lg, kb["cay"]))
            ly_do = ly_do_khong_chup() if kb["node"] == NODE_THAT else None
            if ly_do:
                return self.bo_qua(lg, kb, t0, tok, ly_do)
            f, nguon = self.lay_anh(lg)
            vung = None
            if kb.get("camera"):
                cd = cod.doc_cai_dat()
                ds = [tuple(v) for v in cd.get("vung") or VUNG_MAC_DINH]
                k, st = vung_tiep(len(ds))
                co_servo = quay_camera(*ds[k])
                try:
                    r = cod.chay(self.ai, kb["cay"], f, cd["xoay"], cd["awb"], chat_luong, KHONG_DAT, KHONG_LA,
                                 "CAMERA PI THẬT")
                    if not r["loi"] and len(r["la"]) < LA_IT:  # tu zoom: la xa / nho qua
                        try:
                            r2 = cod.chay(self.ai, kb["cay"], f, cd["xoay"], cd["awb"], chat_luong, KHONG_DAT, KHONG_LA,
                                          "CAMERA PI THẬT", zoom=ZOOM)
                        except Exception as ex:  # lan zoom loi: giu ket qua x1 da co
                            print("loi chup zoom:", repr(ex), flush=True)
                            r2 = None
                        if r2 and len(r2["la"]) > len(r["la"]):
                            r = r2
                    if co_servo:
                        danh_dau_vung(k, st)
                        vung = dict(i=k, n=len(ds), pan=ds[k][0], tilt=ds[k][1], zoom=r["zoom"], luot=st["luot"],
                                    da=len(st["da"]))
                except Exception as ex:  # camera rut / loi: bao "khong ket luan", khong lay anh mau thay
                    print("loi camera:", repr(ex), flush=True)
                    return self.bo_qua(lg, kb, t0, tok, "camera lỗi, kiểm tra cáp camera")
                sang, net, loi = r["sang"], r["net"], r["loi"]
                (RUN / f"{lg}.jpg").write_bytes(r["anh_ghep"])
            else:
                bgr = cv2.imread(str(f))
                if bgr is None:
                    raise RuntimeError(f"khong doc duoc {f}")
                sang, net, loi = chat_luong(bgr)
                ghi = "CAMERA PI" if nguon == "camera Pi" else "GIẢ LẬP CAMERA – ảnh có sẵn, không phải camera trực tiếp"
                if loi:
                    r = dict(bgr=bgr, la=[], kq=f"{KHONG_DAT} ({loi})", p=None, nghi=[], ms=dict(tong=0.0))
                else:
                    r = self.ai.chay(kb["cay"], f)
                    if r["kq"] == dam.KHONG:
                        r["kq"] = KHONG_LA
                (RUN / f"{lg}.jpg").write_bytes(dam.ve(r, 900, ghi))
            truoc = [x for (x,) in self.db.execute("SELECT ket_luan FROM vong WHERE luong=? ORDER BY id DESC LIMIT 2", (lg,))]
            tt = trang_thai([r["kq"]] + truoc)
            cb = cam_bien(kb["node"]) if kb["node"] else None
            nc = nguy_co_nam(cb[0], cb[1]) if cb else None
            dem = {k: sum(x["kq"] == k for x in r["la"]) for k in (dam.BENH, dam.NGO, dam.KHOE)}
            self.db.execute(
                "INSERT INTO vong(ts,time_ok,luong,cay,nguon,anh,sang,net,chat_luong,ket_luan,p_max,so_la,n_benh,n_ngo,"
                "n_khoe,nghi,ms,trang_thai,nguy_co_nam,mo_hinh,cam_bien,vung) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (t0, int(tok), lg, kb["cay"], nguon, f.name, round(sang, 1), round(net, 1), loi or "đạt", r["kq"],
                 r["p"], len(r["la"]), dem[dam.BENH], dem[dam.NGO], dem[dam.KHOE],
                 " | ".join(dam.TEN_BENH.get(n, n) for n, _ in r["nghi"]), round(r["ms"]["tong"], 1), tt, nc,
                 MO_HINH_LUONG.get(lg, MO_HINH), json.dumps(cb[:3] + cb[4:]) if cb else None,
                 json.dumps(vung) if vung else None))
            self.dem[lg] += 1
            truoc_tt = self.db.execute("SELECT trang_thai FROM vong WHERE luong=? ORDER BY id DESC LIMIT 1 OFFSET 1",
                                       (lg,)).fetchone()
            if tt == DO and (truoc_tt is None or truoc_tt[0] != DO):
                hom_nay = time.strftime("%Y-%m-%d")
                da_co = self.db.execute("SELECT COUNT(*) FROM canh_bao WHERE luong=? AND date(ts,'unixepoch','+7 hours')=?",
                                        (lg, hom_nay)).fetchone()[0]
                if not da_co:  # toi da 1 canh bao / luong / ngay
                    self.db.execute("INSERT INTO canh_bao(ts,time_ok,luong,noi_dung,da_gui) VALUES(?,?,?,?,?)",
                                    (t0, int(tok), lg, f"{kb['ten']}: 2/3 lần chụp gần nhất có lá nghi bệnh",
                                     "hiện trên app"))
            if kb["node"] == NODE_THAT:
                bao_oled(r["kq"])
            print(f"{time.strftime('%H:%M:%S')} {lg} {f.name} {loi or 'dat'} -> {r['kq']} | luong: {tt} | "
                  f"{r['ms']['tong']:.0f} ms | time_ok={tok}" + (f" | vung {vung}" if vung else ""), flush=True)
            return tt


def cam_bien(node="node_gia_lap"):
    """(nhiet, am, am_dat, ts, sang %) moi nhat: node that bed1 tu farm.db, khac thi node GIA LAP. None neu cu hon 3 phut."""
    if node != NODE_THAT:
        c = dam.cam_bien()
        return c if c and time.time() - c[3] <= 180 else None
    try:
        db = sqlite3.connect(f"file:{FARM_DB}?mode=ro", uri=True, timeout=2)
        try:
            r = db.execute("SELECT temp_c, rh, soil_pct, ts_pi, json_extract(raw,'$.light_raw') FROM telemetry "
                           "WHERE node=? ORDER BY id DESC LIMIT 1", (node,)).fetchone()
        finally:
            db.close()
    except sqlite3.Error:
        return None
    if not r or time.time() - r[3] > 180:
        return None
    return r[:4] + (None if r[4] is None else round((4095 - r[4]) / 4095 * 100),)


def bao_oled(ket_luan):
    """Gui ket qua AI moi nhat len OLED node bed1 (topic farm/bed1/cfg, giu lai). Chi de hien thi tren hop node,
    KHONG phai lenh dieu khien; mat mang thi bo qua."""
    chu = {dam.KHOE: "Khoe", dam.BENH: "Nghi benh", dam.NGO: "Khong chac", KHONG_LA: "Khong thay la"}.get(ket_luan) or \
        ("Bo qua" if ket_luan.startswith("Không chụp") else "Anh khong dat")
    try:
        sys.path.insert(0, str(HERE / "t3"))
        import mqtt_common as mc
        c, host, port = mc.make_client("tram-ai")
        c.connect(host, port, 10)
        c.loop_start()
        c.publish(f"farm/{NODE_THAT}/cfg", json.dumps({"ai": chu}), qos=1, retain=True).wait_for_publish(3)
        c.loop_stop()
        c.disconnect()
    except Exception as ex:  # noqa: BLE001  (OLED chi la phu, khong lam hong vong chup)
        print("khong gui duoc OLED:", repr(ex), flush=True)


def ly_do_khong_chup():
    """Ly do bo qua lan chup luong that theo trang thai node bed1, hoac None (duoc chup)."""
    try:
        db = sqlite3.connect(f"file:{FARM_DB}?mode=ro", uri=True, timeout=2)
        try:
            ev = db.execute("SELECT ts_pi, json_extract(raw,'$.action') FROM event WHERE node=? AND "
                            "json_extract(raw,'$.action') IN ('on','off') ORDER BY id DESC LIMIT 1", (NODE_THAT,)).fetchone()
        finally:
            db.close()
    except sqlite3.Error:
        ev = None
    if ev and ev[1] == "on" and time.time() - ev[0] < 25:
        return "bơm đang tưới"
    if ev and ev[1] == "off" and time.time() - ev[0] < NGHI_SAU_TUOI_S:
        return "vừa tưới, lá còn ướt"
    cb = cam_bien(NODE_THAT)
    if cb and cb[4] is not None and cb[4] < SANG_TOI_PCT:
        return "trời tối theo cảm biến ánh sáng"
    return None


def trang(tram):
    e, db = html.escape, tram.db
    tok = time_ok()
    the = []
    for lg, kb in KICH_BAN.items():
        rows = db.execute("SELECT ts,anh,nguon,chat_luong,ket_luan,p_max,so_la,nghi,ms,trang_thai,time_ok,nguy_co_nam "
                          "FROM vong WHERE luong=? ORDER BY id DESC LIMIT 8", (lg,)).fetchall()
        if not rows:
            the.append(f"<section class=the><h2>{e(kb['ten'])}</h2><p>Chưa có vòng chụp nào."
                       + (" Luống này chỉ chụp khi bấm nút (không tự chụp).</p><form method=post action=/chup>"
                          f"<button name=luong value={lg}>Chụp ngay</button></form>" if kb.get("camera") else "</p>")
                       + "</section>")
            continue
        tt, moi = rows[0][9], rows[0]
        cb = cam_bien() if kb["node"] else None
        so = (f"<p>Cảm biến (DỮ LIỆU MÔ PHỎNG): {cb[0]:.1f} °C, ẩm không khí {cb[1]:.0f} %, ẩm đất {cb[2]:.0f} %. "
              f"Nguy cơ nấm (ước lượng): <b>{nguy_co_nam(cb[0], cb[1])}/100</b></p>") if cb else \
            "<p>Luống này chưa có node cảm biến.</p>"
        ls = "".join(
            f"<tr><td>{time.strftime('%H:%M:%S', time.localtime(r[0]))}{'' if r[10] else ' *'}<td>{e(r[1])}"
            f"<td style='color:{dam.MAU.get(r[4], '#5f6b66')}'>{e(r[4])}<td>{'' if r[5] is None else f'{100 * r[5]:.0f}%'}"
            f"<td style='color:{MAU_LUONG[r[9]]}'>{e(r[9])}" for r in rows)
        the.append(
            f"<section class=the><div class=dau><h2>{e(kb['ten'])}</h2><span class=tt style='background:{MAU_LUONG[tt]}'>"
            f"{e(tt)}</span></div><div class=hai><img src='/anh/{lg}.jpg?{moi[0]:.0f}' alt='Ảnh vòng chụp mới nhất'>"
            f"<div><p>Vòng mới nhất: <b style='color:{dam.MAU.get(moi[4], '#5f6b66')}'>{e(moi[4])}</b> "
            f"({e(moi[2])}, {moi[6]} lá, {moi[8]:.0f} ms)</p>"
            + (f"<p>Bệnh nghi ngờ: {e(moi[7])}</p>" if moi[7] else "") + so +
            f"<form method=post action=/chup><button name=luong value={lg}>Chụp ngay</button></form></div></div>"
            f"<table><tr><th>Giờ<th>Ảnh<th>Kết luận<th>P bệnh<th>Trạng thái luống (2/3)</tr>{ls}</table></section>")
    cb_rows = db.execute("SELECT ts,luong,noi_dung,da_gui,time_ok FROM canh_bao ORDER BY id DESC LIMIT 5").fetchall()
    canh = "".join(f"<li>{time.strftime('%d/%m %H:%M', time.localtime(r[0]))}{'' if r[4] else ' *'} – {e(r[2])} "
                   "</li>" for r in cb_rows) or "<li>Chưa có.</li>"
    return (f"<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<meta http-equiv=refresh content=15><title>Trạm – GIẢ LẬP</title><style>{dam.CSS}{CSS_THEM}</style>"
            f"<div class=mau>GIẢ LẬP TRẠM: luống 1–2 camera = ảnh có sẵn; luống 3 (ớt) = camera Pi thật; cảm biến = dữ liệu "
            f"mô phỏng. AI chạy thật trên Raspberry Pi 4. "
            f"AI không bao giờ ra lệnh bơm.</div>" + (f"<div class=mau>{GHI_DEMO}</div>" if BO_ANH == "demo" else "")
            + "<div class=khung><h1>Trạm giám sát – các luống</h1>"
            + ("" if tok else "<p class=canh>Giờ Pi chưa đồng bộ (time_ok = false): các mốc giờ có dấu * có thể sai.</p>")
            + "".join(the) + f"<section class=the><h2>Cảnh báo (tối đa 1 lần/luống/ngày)</h2><ul>{canh}</ul></section>"
            f"<p><small>Mô hình: {MO_HINH}. Kiểm tra ảnh: sáng {SANG_MIN}–{SANG_MAX}, nét ≥ {NET_MIN}. "
            f"Tự tải lại mỗi 15 giây.</small></p></div></html>")


CSS_THEM = """.khung{max-width:1100px;margin:auto;padding:16px}.dau{display:flex;justify-content:space-between;align-items:center;gap:8px}
.tt{color:#fff;font-weight:700;padding:6px 12px;border-radius:999px;white-space:nowrap}.hai{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;margin:10px 0}
@media(max-width:700px){.hai{grid-template-columns:minmax(0,1fr)}}.hai img{max-height:320px}th{text-align:left;font-size:14px;color:#55665d}
td{padding:4px 8px 4px 0;font-size:15px}td:last-child{text-align:left}.canh{background:#fff4e0;border:1px solid #f0c36d;padding:8px 12px;border-radius:8px}"""


def web(tram, chu_ky, host):
    dung = threading.Event()

    def lich():
        while not dung.is_set():
            for lg in KICH_BAN:
                if KICH_BAN[lg].get("camera") and BO_ANH != "that":  # 12/12: luong 3 KHONG tu chup (rieng tu); luong that tu chup
                    continue
                try:
                    tram.vong(lg)
                except Exception as ex:  # 1 vong loi khong lam dung tram
                    print("loi vong:", lg, repr(ex), flush=True)
            dung.wait(chu_ky)

    class H(BaseHTTPRequestHandler):
        def tra(self, data, kieu="text/html; charset=utf-8"):
            self.send_response(200)
            self.send_header("Content-Type", kieu)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            p = self.path.split("?")[0]
            if p == "/":
                return self.tra(trang(tram).encode())
            lg = p[len("/anh/"):-len(".jpg")] if p.startswith("/anh/") and p.endswith(".jpg") else None
            if lg in KICH_BAN and (RUN / f"{lg}.jpg").exists():
                return self.tra((RUN / f"{lg}.jpg").read_bytes(), "image/jpeg")
            self.send_error(404)

        def do_POST(self):
            n = min(int(self.headers.get("Content-Length") or 0), 200)
            lg = parse_qs(self.rfile.read(n).decode()).get("luong", [""])[0]
            if self.path == "/quet-lai" and lg in KICH_BAN and KICH_BAN[lg].get("camera"):
                tram.quet_lai(lg)  # chay nen, tra loi ngay
                self.send_response(303)
                self.send_header("Location", "/")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if self.path != "/chup" or lg not in KICH_BAN:
                return self.send_error(400)
            try:
                tram.vong(lg)
            except Exception as ex:
                print("loi chup ngay:", repr(ex), flush=True)
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    signal.signal(signal.SIGTERM, lambda *_: (dung.set(), os._exit(0)))
    threading.Thread(target=lich, daemon=True).start()
    print(f"san sang: {host}:{PORT}", flush=True)
    ThreadingHTTPServer((host, PORT), H).serve_forever()


def pid_song():
    try:
        pid = int((RUN / "tram.pid").read_text())
        return pid if Path(__file__).name in Path(f"/proc/{pid}/cmdline").read_text() else None
    except (OSError, ValueError):
        return None


def bat(a):
    if pid_song():
        sys.exit("tram gia lap dang chay roi (muon chay lai: tat truoc, roi bat)")
    RUN.mkdir(exist_ok=True)
    cmd = [sys.executable, str(Path(__file__).resolve()), "web", "--chu-ky", str(a.chu_ky), "--k", str(a.k)]
    cmd += ["--bo-anh", a.bo_anh] + (["--mo-mang"] if a.mo_mang else []) + (["--camera-that"] if a.camera_that else [])
    cmd += ["--luong-that"] if a.luong_that else []
    with open(RUN / "tram.log", "a") as log:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    (RUN / "tram.pid").write_text(str(p.pid))
    for _ in range(60):
        time.sleep(0.5)
        if p.poll() is not None:
            break
        if "san sang" in (RUN / "tram.log").read_text()[-3000:]:
            print(f"DA BAT tram gia lap ({'luong that' if a.luong_that else a.bo_anh}), moi {a.chu_ky:g} s, cong {PORT}")
            return
    print((RUN / "tram.log").read_text()[-1500:])
    tat()
    sys.exit("tram khong bat duoc")


def tat():
    pid = pid_song()
    if pid:
        os.kill(pid, signal.SIGTERM)
        print("da tat tram gia lap")
    (RUN / "tram.pid").unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description="Tram GIA LAP (camera = anh co san)")
    ap.add_argument("lenh", choices=("bat", "tat", "web", "vong"))
    ap.add_argument("--chu-ky", type=float, default=60)
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--so", type=int, default=10, help="so vong cho lenh vong")
    ap.add_argument("--mo-mang", action="store_true", help="cho may khac trong mang noi bo mo trang (khong co dang nhap)")
    ap.add_argument("--bo-anh", choices=("demo", "day-du"), default="demo",
                    help="demo: anh chon truoc (mac dinh, DB rieng); day-du: anh khoe/benh theo ti le that cua tap test")
    ap.add_argument("--camera-that", action="store_true", help="luong 1 chup bang camera Pi thay vi anh mau")
    ap.add_argument("--luong-that", action="store_true",
                    help="chi luong 1 that: camera Pi + node bed1 (DB rieng tram_that.db), tu chup moi --chu-ky giay")
    a = ap.parse_args()
    if a.chu_ky < 10 or a.k < 1 or a.so < 1:
        sys.exit("--chu-ky >= 10, --k >= 1, --so >= 1")
    if a.lenh == "bat":
        return bat(a)
    if a.lenh == "tat":
        return tat()
    global DB, BO_ANH
    if a.luong_that:
        KICH_BAN.clear()
        KICH_BAN.update(LUONG_THAT)
        DB, BO_ANH = RUN / "tram_that.db", "that"
    elif a.bo_anh == "demo":
        KICH_BAN.update(KICH_BAN_DEMO)
        DB, BO_ANH = RUN / "tram_gia_lap_demo.db", "demo"
    tram = Tram(a.k, a.camera_that)
    if a.lenh == "web":
        return web(tram, a.chu_ky, "0.0.0.0" if a.mo_mang else "127.0.0.1")
    for _ in range(a.so):
        for lg in KICH_BAN:
            tram.vong(lg)


if __name__ == "__main__":
    main()
