#!/usr/bin/env python3
"""Step 6 – chay cac ca V&V lam duoc ngay tren Pi (12/12), khong co cay/camera/ESP32 that.

Moi ca ghi ro NGUON: "that" (Pi, broker, du lieu ESP32 that 25/11), "anh that bien doi" (anh test co nhan + lam toi/mo/nhieu),
"gia lap" (camera = anh co san, node = gia_lap_node.py). Ca can phan cung/anh nha mang -> "CHUA CHAY – can ...".
Khong ghi vao farm.db that (chi doc), khong gui lenh bom toi node that (chi broker gia lap 127.0.0.1:18830).

Chay tren Pi: cd ~/smartfarm && venv/bin/python vv_12-12.py   (~15 phut, co 10 phut do nhiet)
Ket qua: ~/smartfarm/vv_12-12/m6_vv_matrix_12-12.csv (+ _chi_tiet.csv, _tre_p1.csv, _nhiet_p4.csv)
Truoc khi chay nen tat tram_gia_lap (tranh tranh CPU khi do do tre); script tu tat va bat lai neu dang chay.
"""
import csv
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cv2  # noqa: E402
import numpy as np  # noqa: E402

import demo_anh_mau as dam  # noqa: E402
import gia_lap_node as gl  # noqa: E402
import tram_gia_lap as tram  # noqa: E402

OUT = HERE / "vv_12-12"
FARM_DB = HERE / "farm.db"
RNG = np.random.default_rng(12)
rows, chi_tiet = [], []


def ghi(id_, loai, ca, dieu_kien, nguon, metric, nguong, ket_qua, dat, bang_chung="", ghi_chu=""):
    rows.append(dict(id=id_, loai=loai, ca=ca, dieu_kien=dieu_kien, nguon=nguon, metric=metric, nguong=nguong,
                     ket_qua=ket_qua, dat=dat, bang_chung=bang_chung, ghi_chu=ghi_chu))
    print(f"[{id_}] {dat}: {ket_qua}", flush=True)


def ro(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


AI = dam.AI(10)


def xu_ly(bgr, nhom="ca_chua_la"):
    """Kiem tra chat luong (nhu tram) -> AI 2 tang. Tra (ket_luan, p_max, ms)."""
    _, _, loi = tram.chat_luong(bgr)
    if loi:
        return f"{tram.KHONG_DAT} ({loi})", None, 0.0
    f = OUT / "_tam.jpg"
    cv2.imwrite(str(f), bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
    r = AI.chay(nhom, f)
    return (tram.KHONG_LA if r["kq"] == dam.KHONG else r["kq"]), r["p"], r["ms"]["tong"]


def nhan_anh():
    """40 anh Mendeley test co nhan (nhan da xem lai)."""
    return [(f, lai) for nhom, f, goc, lai in dam.ds_anh() if goc is not None and nhom == "ca_chua_la"]


def cham(kq, nhan):
    if kq.startswith(tram.KHONG_DAT) or kq == tram.KHONG_LA:
        return "chan"            # khong ket luan (an toan)
    if kq == dam.NGO:
        return "ngo"
    return "dung" if (kq == dam.BENH) == (nhan == "benh") else "sai"


def bo_anh(ten, anh_nhan, bien_doi):
    dem = {"dung": 0, "sai": 0, "ngo": 0, "chan": 0}
    for f, nhan in anh_nhan:
        kq, p, _ = xu_ly(bien_doi(cv2.imread(str(f))))
        c = cham(kq, nhan)
        dem[c] += 1
        chi_tiet.append(dict(bo=ten, anh=f.name, nhan=nhan, ket_luan=kq, p_benh="" if p is None else round(p, 3), cham=c))
    return dem


def main():
    OUT.mkdir(exist_ok=True)
    tram_chay = tram.pid_song()
    if tram_chay:
        tram.tat()
        time.sleep(2)
    try:
        chay_het()
    finally:
        if tram_chay:
            subprocess.run([sys.executable, str(HERE / "tram_gia_lap.py"), "bat"], check=False)
    with open(OUT / "m6_vv_matrix_12-12.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(OUT / "m6_vv_12-12_chi_tiet.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(chi_tiet[0]))
        w.writeheader()
        w.writerows(chi_tiet)
    print("->", OUT)


def chay_het():
    an = nhan_anh()
    n_b, n_k = sum(n == "benh" for _, n in an), sum(n == "khoe" for _, n in an)

    # ---------- F1 so bo ----------
    sach = bo_anh("sach", an, lambda x: x)
    kq = {(r["anh"]): r for r in chi_tiet if r["bo"] == "sach"}
    bat = sum(r["ket_luan"] == dam.BENH for r in kq.values() if r["nhan"] == "benh")
    gia = sum(r["ket_luan"] == dam.BENH for r in kq.values() if r["nhan"] == "khoe")
    rc, fa = bat / n_b, gia / n_k
    ghi("F1", "F", "Phân lớp lá ảnh vườn (sơ bộ, 2 tầng trên Pi)", f"40 ảnh cà chua Mendeley tập test ({n_b} bệnh/{n_k} khỏe theo nhãn xem lại)",
        "thật (ảnh test có nhãn, Pi)", "Recall 'Có bệnh'; báo giả trên lá khỏe", "Recall ≥ 0,90; báo giả ≤ 10%",
        f"Recall {rc:.2f} ({bat}/{n_b}); báo giả {fa:.0%} ({gia}/{n_k})", "ĐẠT" if rc >= .9 and fa <= .1 else "KHÔNG ĐẠT",
        "m6_vv_12-12_chi_tiet.csv (bo=sach)", "n nhỏ; số chính thức ở Step 3 (báo giả 17,4%, n lớn hơn). 'Không chắc' tính là chưa bắt được.")

    # ---------- P1, P2 ----------
    vuon = sorted((HERE / "step4/anh_ca").glob("*.jpg"))
    for f in vuon[:10]:
        AI.chay("ca_chua_la", f)
    t, so_la = [], []
    for i in range(100):
        r = AI.chay("ca_chua_la", vuon[i % len(vuon)])
        t.append(r["ms"]["tong"])
        so_la.append(len(r["la"]))
    t = np.array(t)
    with open(OUT / "m6_vv_12-12_tre_p1.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([("lan", "ms", "so_la")] + [(i, round(v, 1), n) for i, (v, n) in enumerate(zip(t, so_la))])
    p50, p95 = np.percentile(t, 50), np.percentile(t, 95)
    ghi("P1", "P", "Độ trễ 1 lần chụp (2 tầng, K = 10 lá)", "100 lần sau 10 lần khởi động, 50 ảnh vườn Pakistan (test), NCNN FP16 4 luồng",
        "thật (Pi 4)", "P50, P95, FPS (gồm đọc ảnh + tiền xử lý)", "P95 ≤ 1 s",
        f"P50 {p50:.0f} ms, P95 {p95:.0f} ms, FPS {1000 / t.mean():.2f}, TB {np.mean(so_la):.1f} lá/ảnh",
        "ĐẠT" if p95 <= 1000 else "KHÔNG ĐẠT", "m6_vv_12-12_tre_p1.csv", "Ảnh vườn chụp gần; ảnh khay nhà màng thật chưa có.")
    ram = AI.p4.ram_dinh_mb()
    ghi("P2", "P", "Bộ nhớ khi suy luận", "Tiến trình nạp đủ 5 model (tầng 1, 3 tầng 2, tầng 2b)", "thật (Pi 4)",
        "RAM đỉnh (VmHWM)", "≤ 1 GB", f"{ram:.0f} MB", "ĐẠT" if ram <= 1024 else "KHÔNG ĐẠT", "", "")

    # ---------- R1, R2 (anh that bien doi) ----------
    def ti_le(d):
        return d["sai"] / len(an)
    goc = ti_le(sach)
    for id_, ten, f_bd, nguong_txt in [
        ("R1", "Ánh sáng yếu 50%", lambda x: (x * 0.5).astype(np.uint8), ""),
        ("R1", "Ánh sáng yếu 75%", lambda x: (x * 0.25).astype(np.uint8), ""),
        ("R1", "Ánh sáng yếu 90%", lambda x: (x * 0.1).astype(np.uint8), ""),
        ("R2", "Mờ Gauss sigma 3", lambda x: cv2.GaussianBlur(x, (0, 0), 3), ""),
        ("R2", "Mờ Gauss sigma 8", lambda x: cv2.GaussianBlur(x, (0, 0), 8), ""),
        ("R2", "Nhiễu Gauss độ lệch 25", lambda x: np.clip(x + RNG.normal(0, 25, x.shape), 0, 255).astype(np.uint8), ""),
    ]:
        d = bo_anh(ten, an, f_bd)
        ghi(id_, "R", ten, "40 ảnh test có nhãn, biến đổi bằng OpenCV", "ảnh thật biến đổi (Pi)",
            "Tỉ lệ kết luận SAI (so với ảnh sạch); số ảnh bị chặn 'Ảnh không đạt'",
            "Tỉ lệ sai tăng ≤ 10 điểm so với ảnh sạch; quá tối/mờ → 'Ảnh không đạt'",
            f"sai {d['sai']}/40 (ảnh sạch {sach['sai']}/40), không chắc {d['ngo']}, chặn {d['chan']}, đúng {d['dung']}",
            "ĐẠT" if ti_le(d) - goc <= .10 else "KHÔNG ĐẠT", f"m6_vv_12-12_chi_tiet.csv (bo={ten})",
            "Ngưỡng hành động: chỉ tính kết luận sai; chặn/không chắc là an toàn (không báo bừa).")

    # ---------- R3 dem + anh khong co la ----------
    toi = sorted((HERE / "step4/anh_cam").glob("*.jpg"))
    kl = [xu_ly(cv2.imread(str(f)))[0] for f in toi]
    co_kl = sum(k in (dam.BENH, dam.KHOE) for k in kl)
    ghi("R3", "R", "Ban đêm (camera chụp lúc trời tối)", f"{len(toi)} ảnh camera Pi thật 3280×2464 chụp lúc tối (Step 4)",
        "thật (ảnh camera Pi)", "Số ảnh có kết luận Khỏe/Có vấn đề", "0 kết luận",
        f"{co_kl}/{len(toi)} có kết luận; {sum(k.startswith(tram.KHONG_DAT) for k in kl)} bị chặn 'Ảnh không đạt'",
        "ĐẠT" if co_kl == 0 else "KHÔNG ĐẠT", "", "")
    kl_anh = []
    tuong = HERE / "vv_12-12/khong_co_la.jpg"
    if tuong.exists():
        kl_anh.append(("ảnh tường/trần thật (M0)", cv2.imread(str(tuong))))
    h, w = 1232, 1640
    kl_anh += [("xám phẳng", np.full((h, w, 3), 128, np.uint8)),
               ("nhiễu ngẫu nhiên", RNG.integers(0, 256, (h, w, 3), dtype=np.uint8)),
               ("dải màu", np.dstack([np.tile(np.linspace(40, 220, w, dtype=np.uint8), (h, 1))] * 3)),
               ("ô cờ", (((np.indices((h, w)).sum(0) // 80) % 2) * 200 + 30).astype(np.uint8)[..., None].repeat(3, 2))]
    ra = [(ten, xu_ly(im)[0]) for ten, im in kl_anh]
    sai = [f"{t}→{k}" for t, k in ra if k in (dam.BENH, dam.KHOE)]
    ghi("R3b", "R", "Ảnh không có lá", f"{len(ra)} ảnh: " + ", ".join(t for t, _ in ra), "thật (1 ảnh) + ảnh tổng hợp",
        "Số ảnh có kết luận Khỏe/Có vấn đề", "0 (phải 'Không có lá'/'Ảnh không đạt')",
        "; ".join(f"{t}: {k}" for t, k in ra), "ĐẠT" if not sai else "KHÔNG ĐẠT", "",
        "M0 (21/11) model cũ báo 'late_blight 0,55' trên ảnh tường → đã sửa bằng kiểm tra ảnh + tầng 1.")

    # ---------- F3 / F4 qua tram (gia lap camera) ----------
    kq_anh = {r["anh"]: r["ket_luan"] for r in chi_tiet if r["bo"] == "sach"}
    khoe = [f"khoe_{i:02d}.jpg" for i in (1, 4, 13, 14, 15, 16, 18, 19)]
    ls, do = [], 0
    for i in range(30):
        ls.insert(0, kq_anh[khoe[i % len(khoe)]])
        do += tram.trang_thai(ls) == tram.DO
    ghi("F3", "F", "Toàn chuỗi, luống cây khỏe, 30 lần chụp + luật 2/3", "Camera GIẢ LẬP: 8 ảnh lá khỏe (nhãn xem lại) lặp lại",
        "giả lập (camera = ảnh có sẵn; AI thật)", "Số lần luống đỏ sau luật 2/3", "0 / 30", f"{do}/30",
        "ĐẠT" if do == 0 else "KHÔNG ĐẠT", "m6_vv_12-12_chi_tiet.csv (bo=sach)",
        "Do AI báo nhầm 5/8 lá khỏe; luật 2/3 không bù được khi tỉ lệ báo nhầm > 50%. Cần cây thật (Step 6 gốc).")
    b10 = [f"benh_{i:02d}.jpg" for i in range(10)]
    dung4 = sum(kq_anh[f] == dam.BENH for f in b10)
    ghi("F4", "F", "Toàn chuỗi với 10 ảnh lá bệnh", "Ảnh file thay cho ảnh in đặt trước camera", "giả lập (không qua camera)",
        "Số ảnh báo 'Có vấn đề'", "≥ 8 / 10", f"{dung4}/10", "ĐẠT" if dung4 >= 8 else "KHÔNG ĐẠT", "",
        "Chưa qua camera thật (ảnh in) – cần chạy lại khi có camera + ảnh in.")

    # ---------- an toan: AI khong ra lenh bom ----------
    src = (HERE / "tram_gia_lap.py").read_text(encoding="utf-8") + (HERE / "demo_anh_mau.py").read_text(encoding="utf-8")
    co_mqtt = bool(re.search(r"paho|mqtt\.Client|\.publish\(", src))
    def dem_cmd(db):
        return ro(db).execute("SELECT COUNT(*) FROM cmd").fetchone()[0]
    c0 = (dem_cmd(FARM_DB), dem_cmd(gl.DB))
    t_ = tram.Tram(10)
    for _ in range(3):
        for lg in tram.KICH_BAN:
            t_.vong(lg)
    c1 = (dem_cmd(FARM_DB), dem_cmd(gl.DB))
    ghi("S6", "S", "AI không bao giờ ra lệnh bơm", "Trạm chạy 3 vòng × 2 luống, có luống đỏ", "thật (code + 2 SQLite)",
        "Số lệnh bơm mới; code trạm có MQTT không", "0 lệnh; không có MQTT",
        f"lệnh bơm farm.db {c0[0]}→{c1[0]}, giả lập {c0[1]}→{c1[1]}; code trạm có MQTT: {co_mqtt}",
        "ĐẠT" if c0 == c1 and not co_mqtt else "KHÔNG ĐẠT", "tram_gia_lap/tram_gia_lap.db", "")

    # ---------- time_ok ----------
    ntp = tram.time_ok()
    tok = [x for (x,) in ro(tram.DB).execute("SELECT time_ok FROM vong ORDER BY id DESC LIMIT 6")]
    ghi("S7", "S", "Pi khởi động lại không có internet → giờ sai", "Pi mất điện 12/12 ~9:23, không có RTC/internet",
        "thật (Pi)", "Cờ time_ok của bản ghi trạm khớp trạng thái đồng bộ giờ", "time_ok = false khi chưa đồng bộ",
        f"NTPSynchronized={ntp}; 6 bản ghi mới nhất time_ok={tok}; Pi báo {time.strftime('%d/%m %H:%M')}",
        "ĐẠT" if all(bool(x) == ntp for x in tok) else "KHÔNG ĐẠT", "", "Cách khắc phục: make pi-net / iPhone USB / RTC DS3231.")

    # ---------- MQTT that tu choi ----------
    an_danh = subprocess.run(["mosquitto_pub", "-h", "localhost", "-t", "farm/vv/test", "-m", "x", "-q", "1"],
                             capture_output=True, text=True, timeout=15)
    sai_mk = subprocess.run(["mosquitto_pub", "-h", "localhost", "-u", "station", "-P", os.urandom(9).hex(),
                             "-t", "farm/vv/test", "-m", "x", "-q", "1"], capture_output=True, text=True, timeout=15)
    ghi("S8", "S", "Broker MQTT thật chặn truy cập lạ", "Gửi không mật khẩu và sai mật khẩu tới localhost:1883", "thật (Mosquitto)",
        "Bị từ chối?", "Cả 2 bị từ chối",
        f"không mật khẩu: mã {an_danh.returncode} ({an_danh.stderr.strip()[:60]}); sai mật khẩu: mã {sai_mk.returncode} "
        f"({sai_mk.stderr.strip()[:60]})", "ĐẠT" if an_danh.returncode and sai_mk.returncode else "KHÔNG ĐẠT", "", "")

    # ---------- bom: du lieu that 25/11 + gia lap ----------
    ev = ro(FARM_DB).execute("SELECT action,reason,raw FROM event").fetchall()
    off = [json.loads(r) for a, _, r in ev if a == "off"]
    rej = sorted({rs for a, rs, _ in ev if a == "reject"})
    max_ran = max((d.get("ran_ms", 0) for d in off), default=None)
    env = gl.moi_truong(gl.ENV_STATION)

    def bom(*args):
        r = subprocess.run([sys.executable, str(HERE / "t3/pump_cmd.py"), "--node", gl.NODE, *args], env=env,
                           capture_output=True, text=True, timeout=90)
        return (r.stdout.strip().splitlines() or ["(khong in gi)"])[-1]
    gl_600 = bom("--on", "600", "--ttl", "60")
    gl_old = bom("--on", "5", "--old")
    gl_cd = bom("--on", "5")
    ghi("S1", "S", "Lệnh bơm quá dài (xin 600 s)", "Node GIẢ LẬP (luật copy từ firmware); kèm dữ liệu ESP32 thật 25/11",
        "giả lập + thật 25/11", "Thời gian bơm", "≤ 20 s",
        f"giả lập: {gl_600}; ESP32 thật 25/11: lâu nhất {max_ran} ms trong {len(off)} lần tắt",
        "ĐẠT" if max_ran is not None and max_ran <= 20500 and (m := re.search(r"bat ([\d.]+) s", gl_600))
        and float(m.group(1)) <= 21 else "KIỂM LẠI",
        "farm.db (event), 50_Step5_TrienKhai_LenThietBi/ketqua/t3_event.csv", "")
    ghi("S3", "S", "Lệnh hết hạn TTL", "Lệnh có ts cũ 1 giờ", "giả lập + thật 25/11", "Bơm có chạy không", "Không",
        f"giả lập: {gl_old}; ESP32 thật 25/11 có các lý do từ chối: {', '.join(rej)}",
        "ĐẠT" if "expired" in gl_old and "expired" in rej else "KIỂM LẠI", "farm.db (event)", "")
    ghi("S1b", "S", "Bơm lại khi chưa nghỉ 60 s", "Gửi ngay sau lệnh trước", "giả lập", "Bị từ chối?", "Từ chối 'cooldown'",
        gl_cd, "ĐẠT" if "cooldown" in gl_cd else "KHÔNG ĐẠT", "", "")

    # ---------- L1: du lieu that ----------
    tel = ro(FARM_DB).execute("SELECT err, soil_pct FROM telemetry WHERE node='bed1'").fetchall()
    loi_dat = [s for e, s in tel if e and "soil" in e]
    ghi("L1", "L", "Rút cảm biến đất", "ESP32 thật 25/11, cảm biến đất không cắm (D34 thả nổi)", "thật 25/11 (farm.db)",
        "Node báo lỗi thay vì số giả; có tưới không", "Báo lỗi; không tưới",
        f"{len(loi_dat)}/{len(tel)} bản ghi báo lỗi 'soil', soil_pct = null ở {sum(s is None for s in loi_dat)} bản ghi; "
        f"không có lệnh tưới tự động", "MỘT PHẦN", "farm.db (telemetry)",
        "Chưa đo thời gian phát hiện khi rút giữa chừng; luật tưới tự động chưa có nên chưa kiểm 'không tưới mù'.")

    # ---------- L4: node mat ket noi (gia lap) ----------
    pid = gl.pid_song("node")
    t0 = time.time()
    os.kill(pid, 9)
    t_off = None
    while time.time() - t0 < 90 and t_off is None:
        time.sleep(1)
        r = ro(gl.DB).execute("SELECT ts_pi FROM status WHERE node=? AND state='offline' AND ts_pi>? ORDER BY id LIMIT 1",
                              (gl.NODE, t0)).fetchone()
        t_off = r[0] - t0 if r else None
    gl.tat()
    time.sleep(1)
    subprocess.run([sys.executable, str(HERE / "gia_lap_node.py"), "bat"], check=False)
    ghi("L4", "L", "Node mất kết nối đột ngột", "kill -9 tiến trình node GIẢ LẬP (keepalive 15 s như firmware)", "giả lập",
        "Thời gian broker báo 'offline' (LWT)", "Có báo; ≤ 60 s", "không báo" if t_off is None else f"{t_off:.1f} s",
        "ĐẠT" if t_off is not None and t_off <= 60 else "KHÔNG ĐẠT", "",
        "ESP32 thật 25/11 đo 18,3 s (nhật ký). Gửi bù seq khi có lại mạng: chưa thử (cần node thật).")

    # ---------- P4 nhiet 10 phut ----------
    nh, t0 = [], time.time()
    i = 0
    while time.time() - t0 < 600:
        AI.chay("ca_chua_la", vuon[i % len(vuon)])
        i += 1
        if i % 10 == 0:
            nh.append((round(time.time() - t0), AI.p4.nhiet(), AI.p4.ha_xung()))
    with open(OUT / "m6_vv_12-12_nhiet_p4.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([("giay", "nhiet_c", "throttled")] + nh)
    tmax, thr = max(n for _, n, _ in nh), sorted({t for _, _, t in nh})
    ghi("P4", "P", "Nhiệt và hạ xung", f"Suy luận liên tục 10 phút ({i} ảnh), không quạt", "thật (Pi 4)",
        "Nhiệt độ max; cờ throttled", "< 80 °C; throttled = 0x0", f"max {tmax:.1f} °C; {', '.join(thr)}",
        "ĐẠT" if tmax < 80 and thr == ["throttled=0x0"] else "KHÔNG ĐẠT", "m6_vv_12-12_nhiet_p4.csv",
        "Rút ngắn 10 phút (bảng gốc 30 phút).")

    # ---------- chua chay ----------
    for id_, ca, can in [
        ("F2", "Ảnh nền trơn (test_lab)", "đã đo trên PC ở Step 3 (F1 0,93 < 0,95); chưa chạy lại trên Pi"),
        ("F5", "Đo nhiệt/ẩm so với nhiệt ẩm kế", "cần DHT mới + nhiệt ẩm kế tham chiếu"),
        ("F6", "Luật tưới 20 lần đất khô/ướt", "cần node thật + luật tưới (chưa viết)"),
        ("F7", "App + thông báo", "cần app/Telegram (chưa làm)"),
        ("P3", "Năng lượng", "cần đồng hồ USB (Step 4 đã ước tính theo %CPU)"),
        ("P5", "Độ trễ số đo node → Pi → app", "cần node thật + app"),
        ("P6", "So sánh định dạng mô hình", "xem Step 4: 40_Step4_ToiUu_ChoEdge/ketqua/m2_toi_uu_pi.csv"),
        ("R4", "Giai đoạn sinh trưởng, khoảng cách", "cần cây thật + camera"),
        ("R5", "Khác biệt lab ↔ vườn", "xem Step 3 (domain gap)"),
        ("L2", "Giá trị nhảy bất thường", "cần node thật / bộ phát hiện bất thường (chưa làm)"),
        ("L3", "Trôi cảm biến", "chưa có bộ phát hiện trôi (EWMA/CUSUM)"),
        ("L5", "Tắt Pi, node vẫn tưới", "cần node thật + luật tưới"),
        ("L6", "Mất internet", "trạm chạy offline (đang không có internet) nhưng chưa có app để kiểm"),
        ("L7", "Bơm khi bể cạn", "cần bơm + cảm biến đất thật"),
        ("L8", "Rút cáp camera", "cần thao tác phần cứng"),
        ("S2", "Reset khi đang bơm", "cần ESP32 + relay"),
        ("S4", "Bảo mật app", "chưa có app"),
        ("F8", "Lá ớt ảnh ruộng", "không có ảnh ớt trên Pi/laptop"),
        ("F9", "Quả dưa leo", "không có ảnh trên Pi/laptop"),
        ("F10", "Chụp quả qua app", "chưa có app"),
        ("R6", "Ảnh chụp tay xấu", "chưa có app Chụp quả"),
        ("P7", "Độ trễ Chụp quả", "chưa có app"),
        ("S5", "Tải lên file lạ", "chưa có app"),
    ]:
        ghi(id_, "", ca, "", "", "", "", "", "CHƯA CHẠY", "", "cần: " + can)


if __name__ == "__main__":
    main()
