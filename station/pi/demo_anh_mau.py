#!/usr/bin/env python3
"""GIẢ LẬP CAMERA – CHỈ DÙNG ĐỂ DEMO 12/12 khi chưa có ESP32/lá thật; KHÔNG đưa số ở đây vào báo cáo/ketqua.

Demo AI 2 tang tren ANH MAU (khong phai camera truc tiep). Anh la that co san, ket qua AI la that; chi camera la gia lap.

AI chay THAT tren Pi moi lan bam nut, dung model + code da chon o Step 4 (~/smartfarm/step4/pi_step4.py, NCNN FP16):
  tang 1 YOLOv8n 512 tim la (conf 0,25 / IoU 0,5) -> cat toi da K la lon nhat + le 10%
  tang 2 YOLOv8n-cls 224 theo cay -> Khoe / Khong chac chan / Co van de (nguong trong danh_sach_model.csv)
  tang 2b (ca chua, chi khi "Co van de") -> 3 benh nghi ngo cua la co xac suat benh cao nhat
Ket luan ca anh = la co xac suat benh LON NHAT (nhu Step 3); khong thay la -> "Khong ket luan".

Chay tren Pi (~/smartfarm/demo_anh_mau.py), khong can sudo:
    venv/bin/python demo_anh_mau.py bat        bat trang web chay nen, cong 8001 (chi mo trong Pi, xem qua ssh -L)
    venv/bin/python demo_anh_mau.py tat        tat
    venv/bin/python demo_anh_mau.py thu        chay het anh co nhan, in bang + ghi demo_anh_mau/thu.csv
Them --mo-mang sau `bat` de dien thoai trong Wi-Fi SmartFarm mo duoc http://10.42.0.1:8001 (trang khong co dang nhap).

Anh: ~/smartfarm/m0_imgs (40 anh ca chua Mendeley co nhan, deu thuoc tap test, model chua tung hoc) va
~/smartfarm/step4/anh_ca (ca chua vuon Pakistan, tap test, khong kem nhan). Them anh rieng: ~/smartfarm/anh_mau/<nhom>/
voi <nhom> = ca_chua_la | dua_leo_la | ot_la, ten file bat dau bang khoe_ hoac benh_ neu biet nhan.
"""
import argparse
import csv
import html
import io
import os
import signal
import sqlite3
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
STEP4 = HERE / "step4"
RUN = HERE / "demo_anh_mau"
PORT = 8001

# nhom: (ten hien, model tang 2, lo, hi) - nguong trong 30_Step3_MoHinh_Train/m2_model_chinh/danh_sach_model.csv
CAY = {"ca_chua_la": ("Cà chua", "tang2_cachua_v5", 0.30, 0.70),
       "dua_leo_la": ("Dưa leo", "tang2_dualeo_la_v2", 0.13, 0.50),
       "ot_la": ("Ớt", "tang2_ot_v5", 0.42, 0.93)}
KHOE, NGO, BENH, KHONG = "Khỏe", "Không chắc chắn", "Có vấn đề", "Không kết luận"
MAU = {KHOE: "#1f8a4c", NGO: "#c77700", BENH: "#c62828", KHONG: "#5f6b66"}
TEN_BENH = {"dom_la_septoria": "Đốm lá Septoria", "dom_vi_khuan": "Đốm vi khuẩn", "dom_vong_early_blight": "Đốm vòng (cháy sớm)",
            "heo_dom_virus": "Héo đốm (virus)", "kham_la_virus": "Khảm lá (virus)", "moc_la": "Mốc lá",
            "moc_suong_late_blight": "Mốc sương", "sau_ve_bua": "Sâu vẽ bùa", "xoan_vang_la_virus": "Xoăn vàng lá (virus)"}
# 12 anh nhan goc "khoe" da duoc nguoi xem mu doi thanh "benh" (ai/training/data_manifest.csv, cot sua_nhan)
SUA_THANH_BENH = {f"khoe_{i:02d}" for i in (0, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 17)}


def ds_anh():
    """[(nhom, file, nhan_goc, nhan_xem_lai)]. Thu tu co dinh theo NHAN (khong theo ket qua AI): khoe/benh xen ke,
    roi anh nhan con tranh cai, roi anh khong kem nhan."""
    chac, tranh_cai, khong_nhan = {"khoe": [], "benh": []}, [], []
    for nhom in CAY:
        thu_muc = [HERE / "anh_mau" / nhom] + ([HERE / "m0_imgs"] if nhom == "ca_chua_la" else [])
        for d in thu_muc:
            for f in sorted(p for p in d.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png")):
                goc = next((n for n in ("khoe", "benh") if f.name.lower().startswith(n + "_")), None)
                if goc is None:
                    khong_nhan.append((nhom, f, None, None))
                elif d.name == "m0_imgs" and f.stem in SUA_THANH_BENH:
                    tranh_cai.append((nhom, f, goc, "benh"))
                else:
                    chac[goc].append((nhom, f, goc, goc))
    xen = []
    for i in range(max(map(len, chac.values()), default=0)):
        xen += [chac[n][i] for n in ("khoe", "benh") if i < len(chac[n])]
    khong_nhan += [("ca_chua_la", f, None, None) for f in sorted((STEP4 / "anh_ca").glob("*.jpg"))]
    return xen + tranh_cai + khong_nhan


class AI:
    def __init__(self, k):
        sys.path.insert(0, str(STEP4))
        import cv2
        import pi_step4
        self.cv2, self.p4, self.k = cv2, pi_step4, k
        self.t1 = pi_step4.Model(STEP4 / "models/tang1_v2/fp16_ncnn_model", "detect", 512)
        self.t2 = {n: pi_step4.Model(STEP4 / f"models/{c[1]}/fp16_ncnn_model", "classify", 224) for n, c in CAY.items()}
        d2b = STEP4 / "models/tang2b_ten_benh_v1/fp16_ncnn_model"
        self.t2b = pi_step4.Model(d2b, "classify", 224)
        self.ten_benh = self.doc_ten(d2b / "metadata.yaml")

    @staticmethod
    def doc_ten(f):
        ten, trong = {}, False
        for ln in f.read_text(encoding="utf-8").splitlines():
            if trong and ln.startswith("  ") and ":" in ln:
                a, b = ln.split(":", 1)
                ten[int(a)] = b.strip()
            else:
                trong = ln.startswith("names:")
        return ten

    def chay(self, nhom, f, bgr=None):
        """bgr (tuy chon): anh da xu ly san (pipeline demo v2 chinh mau) thay vi doc tu file f."""
        _, _, lo, hi = CAY[nhom]
        t = [time.perf_counter()]
        bgr = self.cv2.imread(str(f)) if bgr is None else bgr
        if bgr is None:
            raise RuntimeError(f"không đọc được ảnh {f.name}")
        t.append(time.perf_counter())
        boxes = sorted(self.t1(bgr), key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))
        t.append(time.perf_counter())
        la = []
        for b in boxes[:self.k]:
            for cat in self.p4.cat_la(bgr, [b], 1):
                p = self.t2[nhom](cat)
                la.append(dict(khung=b, p=p, kq=BENH if p >= hi else KHOE if p < lo else NGO, cat=cat))
        t.append(time.perf_counter())
        xau = max(la, key=lambda x: x["p"]) if la else None
        nghi = []
        if xau and xau["kq"] == BENH and nhom == "ca_chua_la":
            pr = self.t2b.infer(self.t2b.pre(xau["cat"])[0]).reshape(-1)
            nghi = [(self.ten_benh[int(i)], float(pr[i])) for i in pr.argsort()[::-1][:3]]
        t.append(time.perf_counter())
        ms = [(b - a) * 1e3 for a, b in zip(t, t[1:])]
        return dict(bgr=bgr, la=la, so_la_thay=len(boxes), kq=xau["kq"] if xau else KHONG, p=xau["p"] if xau else None,
                    xau=xau, nghi=nghi, ms=dict(doc=ms[0], t1=ms[1], t2=ms[2], t2b=ms[3], tong=sum(ms)),
                    ram=self.p4.ram_mb(), ram_dinh=self.p4.ram_dinh_mb(), nhiet=self.p4.nhiet())


def font(co):
    from PIL import ImageFont
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, co)
    return None


def ve(r, rong=1000, ghi="ẢNH MẪU – không phải camera trực tiếp"):
    """Anh JPEG co khung + nhan + dai chu 'ANH MAU' in thang len anh."""
    import cv2
    from PIL import Image, ImageDraw
    im = Image.fromarray(cv2.cvtColor(r["bgr"], cv2.COLOR_BGR2RGB))
    s = rong / max(im.size)
    im = im.resize((round(im.width * s), round(im.height * s)))
    d, ft = ImageDraw.Draw(im), font(20)

    def chu(x, y, text, nen):
        if ft is None:                                    # khong co font tieng Viet: bo dau
            import unicodedata
            text = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D").replace("–", "-"))
            text = text.encode("ascii", "ignore").decode()
        x0, y0, x1, y1 = d.textbbox((0, 0), text, font=ft)
        w, h = x1 - x0 + 12, y1 - y0 + 10
        x, y = max(0, min(x, im.width - w)), max(0, min(y, im.height - h))
        d.rectangle((x, y, x + w, y + h), fill=nen)
        d.text((x + 6 - x0, y + 5 - y0), text, fill="white", font=ft)

    for x in reversed(r["la"]):
        b = [v * s for v in x["khung"][:4]]
        d.rectangle(b, outline=MAU[x["kq"]], width=4)
    for i, x in reversed(list(enumerate(r["la"], 1))):
        b = [v * s for v in x["khung"][:4]]
        chu(b[0], b[1], f"{i}. {x['kq']} (bệnh {100 * x['p']:.0f}%)" if len(r["la"]) <= 4 else str(i), MAU[x["kq"]])
    chu(0, im.height, ghi, "#223029")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return buf.getvalue()


def cam_bien():
    """So lieu moi nhat cua node GIA LAP (gia_lap_node.py), hoac None."""
    f = Path.home() / "smartfarm/gia_lap/farm_gia_lap.db"
    if not f.exists():
        return None
    try:
        db = sqlite3.connect(f"file:{f}?mode=ro", uri=True, timeout=2)
        try:
            return db.execute("SELECT temp_c, rh, soil_pct, ts_pi FROM telemetry WHERE node='node_gia_lap' "
                              "ORDER BY id DESC LIMIT 1").fetchone()
        finally:
            db.close()
    except sqlite3.Error:
        return None


def html_cam_bien():
    c = cam_bien()
    if not c or time.time() - c[3] > 180:
        return "<p>Bộ giả lập chưa gửi số mới (bật: <code>python3 gia_lap_node.py bat</code>).</p>"
    return (f"<div class=so><div><b>{c[0]:.1f} °C</b>Nhiệt độ</div><div><b>{c[1]:.0f} %</b>Ẩm không khí</div>"
            f"<div><b>{c[2]:.0f} %</b>Ẩm đất</div></div><p>Cập nhật {max(0, time.time() - c[3]):.0f} giây trước</p>")


def so_nhan(kq, nhan):
    """(dung/sai, loi giai thich) so voi nhan da xem lai; None neu khong co nhan."""
    if nhan is None:
        return None, "Ảnh này không kèm nhãn"
    if kq in (NGO, KHONG):
        return None, "AI chưa kết luận"
    dung = (kq == BENH) == (nhan == "benh")
    return dung, "AI khớp nhãn" if dung else "AI khác nhãn"


CSS = """*{box-sizing:border-box}body{margin:0;background:#f3f7f4;color:#1c2b24;font:17px/1.5 system-ui,sans-serif}
.mau{background:#223029;color:#fff;text-align:center;padding:10px;font-weight:700}
main{max-width:1240px;margin:auto;padding:16px;display:grid;grid-template-columns:minmax(0,3fr) minmax(300px,2fr);gap:16px}
@media(max-width:820px){main{grid-template-columns:minmax(0,1fr)}}h1{font-size:22px;margin:0}h2{font-size:16px;margin:0 0 8px}
.the{background:#fff;border:1px solid #d9e4dd;border-radius:10px;padding:14px;margin-bottom:14px}
img{width:100%;max-height:74vh;object-fit:contain;border-radius:8px;background:#e6ede8}.kq{font-size:30px;font-weight:700;line-height:1.25}
p{margin:6px 0}form{display:inline}button,select{font:inherit;padding:10px 16px;border-radius:8px;border:1px solid #b9cbbf;background:#fff}
button.chinh{background:#1f8a4c;border-color:#1f8a4c;color:#fff;font-weight:700}.nut{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
select{max-width:100%}table{width:100%;border-collapse:collapse}td{padding:3px 0}td:last-child{text-align:right;font-variant-numeric:tabular-nums}
.so{display:flex;gap:18px;flex-wrap:wrap}.so b{display:block;font-size:22px}small{color:#55665d}"""


def trang(ds, i, r, loi):
    nhom, f, goc, lai = ds[i]
    e = html.escape
    chon = "".join(f"<option value={j}{' selected' if j == i else ''}>{j + 1}. {CAY[n][0]} – {e(p.stem)}</option>"
                   for j, (n, p, _, _) in enumerate(ds))
    dau = (f"<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
           f"<title>Demo AI 2 tầng – ảnh mẫu</title><style>{CSS}</style>"
           f"<div class=mau>ẢNH MẪU – không phải camera trực tiếp. AI chạy thật trên Raspberry Pi 4.</div><main><div>"
           f"<h1>Giám sát lá cây – AI 2 tầng</h1><div class=nut><form method=post action=/chay><button class=chinh name=i "
           f"value={(i + 1) % len(ds)}>Ảnh tiếp</button></form><form method=post action=/chay><button name=i "
           f"value={(i - 1) % len(ds)}>Ảnh trước</button></form><form method=post action=/chay><select name=i "
           f"aria-label='Chọn ảnh' onchange='this.form.submit()'>{chon}</select></form></div>")
    if r is None:
        return dau + f"<p>{e(loi or 'Bấm Ảnh tiếp để bắt đầu.')}</p></div></main></html>"
    ten = {"khoe": "Khỏe", "benh": "Có vấn đề"}
    _, so = so_nhan(r["kq"], lai)
    if goc is None:
        nhan = so
    elif goc == lai:
        nhan = f"Nhãn của ảnh: <b>{ten[goc]}</b>. {so}."
    else:
        nhan = f"Nhãn gốc: <b>{ten[goc]}</b>. Nhóm xem lại đổi thành: <b>{ten[lai]}</b>. So với nhãn xem lại: {so}."
    p = "" if r["p"] is None else f"<p>Xác suất có bệnh của lá nặng nhất: <b>{100 * r['p']:.0f}%</b></p>"
    nghi = ("<p>3 bệnh nghi ngờ (cần người kiểm tra): " + "; ".join(
        f"<b>{e(TEN_BENH.get(n, n))}</b> {100 * v:.0f}%" for n, v in r["nghi"]) + "</p>") if r["nghi"] else ""
    dem = {k: sum(x["kq"] == k for x in r["la"]) for k in (BENH, NGO, KHOE)}
    m = r["ms"]
    return dau + (
        f"<img src='/anh.jpg?{time.time():.3f}' alt='Ảnh mẫu {e(f.stem)} có khung lá'></div><div>"
        f"<section class=the><h2>{CAY[nhom][0]} – ảnh {i + 1}/{len(ds)} <small>({e(f.name)})</small></h2>"
        f"<div class=kq style='color:{MAU[r['kq']]}'>{r['kq']}</div>{p}{nghi}<p>{nhan}</p></section>"
        f"<section class=the><h2>Các lá</h2><p>Tầng 1 thấy {r['so_la_thay']} lá, xét {len(r['la'])} lá lớn nhất: "
        + ", ".join(f"{v} {k.lower()}" for k, v in dem.items()) + "</p></section>"
        f"<section class=the><h2>Đo trên Pi (lần chạy này)</h2><table>"
        f"<tr><td>Đọc ảnh<td>{m['doc']:.0f} ms<tr><td>Tầng 1: tìm lá<td>{m['t1']:.0f} ms"
        f"<tr><td>Tầng 2: khỏe/bệnh ({len(r['la'])} lá)<td>{m['t2']:.0f} ms<tr><td>Tầng 2b: tên bệnh<td>"
        f"{'%.0f ms' % m['t2b'] if r['nghi'] else 'không chạy'}<tr><td><b>Tổng</b><td><b>{m['tong']:.0f} ms</b>"
        f"<tr><td>RAM chương trình<td>{r['ram']:.0f} MB<tr><td>Nhiệt độ CPU<td>{r['nhiet']:.0f} °C</table></section>"
        f"<section class=the><h2>Cảm biến luống – DỮ LIỆU MÔ PHỎNG</h2><div id=cb>{html_cam_bien()}</div></section>"
        f"</div></main><script>setInterval(()=>fetch('/cam-bien').then(r=>r.ok?r.text():Promise.reject())"
        f".then(t=>{{document.getElementById('cb').innerHTML=t}}).catch(()=>{{}}),5000)</script></html>")


def web(ai, ds, host):
    st, khoa = dict(i=len(ds) - 1, r=None, loi=None, jpg=None), Lock()

    def chay(i):
        nhom, f, _, _ = ds[i]
        try:
            r = ai.chay(nhom, f)
            st.update(i=i, jpg=ve(r), r=r, loi=None)
            print(f"{time.strftime('%H:%M:%S')} {f.name} {r['kq']} {r['ms']['tong']:.0f} ms", flush=True)
        except Exception as ex:                           # hien loi tren trang thay vi sap server
            st.update(i=i, r=None, jpg=None, loi=f"Lỗi: {ex}")
            print("loi:", repr(ex), flush=True)

    class H(BaseHTTPRequestHandler):
        def tra(self, data, kieu="text/html; charset=utf-8", ma=200):
            self.send_response(ma)
            self.send_header("Content-Type", kieu)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            duong = self.path.split("?")[0]
            if duong == "/":
                with khoa:
                    t = trang(ds, st["i"], st["r"], st["loi"])
                self.tra(t.encode())
            elif duong == "/anh.jpg" and st["jpg"]:
                self.tra(st["jpg"], "image/jpeg")
            elif duong == "/cam-bien":
                self.tra(html_cam_bien().encode())
            else:
                self.send_error(404)

        def do_POST(self):
            try:
                n = min(int(self.headers.get("Content-Length") or 0), 1000)
                i = int(parse_qs(self.rfile.read(n).decode())["i"][0])
            except (ValueError, KeyError):
                return self.send_error(400)
            if self.path != "/chay" or not 0 <= i < len(ds):
                return self.send_error(400)
            with khoa:
                chay(i)
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    with khoa:
        chay(0)                                           # lan dau lam nong model
        chay(0)
    print(f"san sang: {host}:{PORT}, {len(ds)} anh", flush=True)
    ThreadingHTTPServer((host, PORT), H).serve_forever()


def thu(ai, ds):
    RUN.mkdir(exist_ok=True)
    ai.chay(*ds[0][:2])                                   # lam nong
    rows = []
    for nhom, f, goc, lai in ds:
        if goc is None:
            continue
        r = ai.chay(nhom, f)
        dung, _ = so_nhan(r["kq"], lai)
        rows.append(dict(anh=f.name, cay=nhom, nhan_goc=goc, nhan_xem_lai=lai, ket_luan=r["kq"],
                         p_benh="" if r["p"] is None else round(r["p"], 3), so_la=len(r["la"]),
                         so_nhan_xem_lai={True: "dung", False: "sai", None: "chua ket luan"}[dung],
                         nghi=" | ".join(n for n, _ in r["nghi"]), **{k + "_ms": round(v, 1) for k, v in r["ms"].items()},
                         ram_mb=r["ram"]))
        print(*(rows[-1][k] for k in ("anh", "nhan_goc", "nhan_xem_lai", "ket_luan", "p_benh", "so_la",
                                      "so_nhan_xem_lai", "tong_ms")), sep=" ; ", flush=True)
    if not rows:
        sys.exit("khong co anh nao kem nhan")
    with open(RUN / "thu.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    t = sorted(r["tong_ms"] for r in rows)
    print(f"{len(rows)} anh; tong P50 {t[len(t) // 2]:.0f} ms, max {t[-1]:.0f} ms; RAM dinh {ai.p4.ram_dinh_mb()} MB -> {RUN / 'thu.csv'}")


def pid_song():
    try:
        pid = int((RUN / "web.pid").read_text())
        return pid if Path(__file__).name in Path(f"/proc/{pid}/cmdline").read_text() else None
    except (OSError, ValueError):
        return None


def bat(a):
    if pid_song():
        sys.exit("trang dang chay roi (muon chay lai: tat truoc, roi bat)")
    RUN.mkdir(exist_ok=True)
    cmd = [sys.executable, str(Path(__file__).resolve()), "web", "--k", str(a.k)] + (["--mo-mang"] if a.mo_mang else [])
    with open(RUN / "web.log", "w") as log:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    (RUN / "web.pid").write_text(str(p.pid))
    for _ in range(60):
        time.sleep(0.5)
        if p.poll() is not None:
            break
        if "san sang" in (RUN / "web.log").read_text():
            print(f"DA BAT trang demo anh mau, cong {PORT}")
            return
    print((RUN / "web.log").read_text()[-1500:])
    tat()
    sys.exit("trang khong bat duoc")


def tat():
    pid = pid_song()
    if pid:
        os.kill(pid, signal.SIGTERM)
        print("da tat trang demo anh mau")
    (RUN / "web.pid").unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description="Demo AI 2 tang tren anh mau")
    ap.add_argument("lenh", choices=("bat", "tat", "web", "thu"))
    ap.add_argument("--k", type=int, default=10, help="xet toi da K la lon nhat (HANDOFF 15: K = 10)")
    ap.add_argument("--mo-mang", action="store_true", help="cho may khac trong mang noi bo mo trang")
    a = ap.parse_args()
    if a.k < 1:
        sys.exit("--k phai tu 1 tro len")
    if a.lenh == "bat":
        return bat(a)
    if a.lenh == "tat":
        return tat()
    ds = ds_anh()
    if not ds:
        sys.exit("khong thay anh mau nao")
    ai = AI(a.k)
    if a.lenh == "thu":
        return thu(ai, ds)
    web(ai, ds, "0.0.0.0" if a.mo_mang else "127.0.0.1")


if __name__ == "__main__":
    main()
