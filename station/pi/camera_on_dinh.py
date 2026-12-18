#!/usr/bin/env python3
"""CHẾ ĐỘ CHỤP ỔN ĐỊNH cho camera Pi thật (IMX219) – CẢI THIỆN PHẦN TRÌNH DIỄN, KHÔNG ĐỔI MÔ HÌNH.

Vấn đề thấy ngày 12/12 khi chụp cây ớt thật (trang 8004): ảnh ám tím/xanh (cân bằng trắng tự động sai dưới đèn
trong nhà), có sọc ngang (đèn nhấp nháy 50 Hz), kết luận nhảy giữa các lần chụp liên tiếp cùng một cây.
Cách làm ở đây:
  1. khóa cân bằng trắng (--awb <chế độ>, mặc định "indoor"; chỉnh trên trang 8004, lưu vào camera_cai_dat.json)
  2. --flicker-period 10000us: thời gian phơi là bội số 10 ms -> không sọc với đèn 50 Hz
  3. chụp liền 3 khung (timelapse 500 ms, 1640x1232 = chế độ binning toàn khung, ít nhiễu hơn 8 MP) trong 1 lần mở camera
  4. bỏ khung lá quá nhỏ (< 1 % diện tích ảnh) hoặc tầng 1 kém tự tin (conf < 0,40)
  5. bỏ phiếu 2/3 giữa 3 khung -> 1 kết luận cho cả cây; không đủ 2 phiếu giống nhau -> "Không chắc chắn"
Khóa file /tmp/smartfarm_camera.lock để trang 8004 và trạm 8002 (luống ớt) không mở camera cùng lúc.
"""
import fcntl
import io
import json
import subprocess
import time
from pathlib import Path

import pipeline_v2

HERE = Path(__file__).resolve().parent
CAI_DAT = HERE / "camera_cai_dat.json"
KHOA = "/tmp/smartfarm_camera.lock"
AWB_CHON = ("indoor", "fluorescent", "auto", "daylight", "incandescent", "cloudy")
CONF_MIN, DIEN_TICH_MIN = 0.40, 0.01


def doc_cai_dat():
    d = {"xoay": True, "awb": "indoor", "on_dinh": True}   # camera dang lap nguoc (12/12)
    try:
        d.update(json.loads(CAI_DAT.read_text()))
    except (OSError, ValueError):
        pass
    if d["awb"] not in AWB_CHON:
        d["awb"] = "indoor"
    return d


def ghi_cai_dat(**kw):
    d = doc_cai_dat()
    d.update(kw)
    tmp = CAI_DAT.with_suffix(".tmp")
    tmp.write_text(json.dumps(d))
    tmp.replace(CAI_DAT)


CAN_CHUP = Path("/tmp/smartfarm_can_chup")  # co: dang cho chup anh tinh -> luong truc tiep (dashboard) nhuong camera


class KhoaCamera:
    """Khoa camera giua cac chuong trinh. chup=True (anh tinh, tram): dat co CAN_CHUP de luong truc tiep tam nhuong."""
    def __init__(self, chup=True):
        self.chup = chup

    def __enter__(self):
        if self.chup:
            CAN_CHUP.touch()
        else:  # luong truc tiep: cho anh tinh chup xong (co cu hon 60 s coi nhu sot lai, bo qua)
            while CAN_CHUP.exists() and time.time() - CAN_CHUP.stat().st_mtime < 60:
                time.sleep(0.5)
        self.f = open(KHOA, "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)          # cho trang/tram kia chup xong
        return self

    def __exit__(self, *a):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()
        if self.chup:
            CAN_CHUP.unlink(missing_ok=True)


def chup_1(f, xoay, awb=None, on_dinh=False):
    """1 anh 8 MP (che do cu, giu nguyen hanh vi cu khi tat che do on dinh)."""
    cmd = ["rpicam-still", "-n", "-t", "1500", "--width", "3280", "--height", "2464", "-q", "92", "-o", str(f)]
    cmd += ["--rotation", "180"] if xoay else []
    with KhoaCamera():
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
    if r.returncode or not Path(f).exists():
        raise RuntimeError("camera loi: " + (r.stderr.strip().splitlines() or ["?"])[-1][:150])
    return [Path(f)]


def chup_3(goc, xoay, awb, zoom=1):
    """3 khung lien tiep -> [goc_a.jpg, goc_b.jpg, goc_c.jpg]. zoom > 1: cat giua cam bien (--roi), la to hon trong khung."""
    goc = Path(goc)
    mau = goc.with_name(goc.stem + "_%d.jpg")
    cmd = ["rpicam-still", "-n", "-t", "2000", "--timelapse", "500",  # 1700 ms: 7/20 lan chi ra 2 khung (18/12)
           "--width", "1640", "--height", "1232", "-q", "92",
           "--awb", awb, "--flicker-period", "10000us", "--denoise", "cdn_hq", "-o", str(mau)]
    cmd += ["--rotation", "180"] if xoay else []
    if zoom > 1:
        c = (1 - 1 / zoom) / 2
        cmd += ["--roi", f"{c:.3f},{c:.3f},{1 / zoom:.3f},{1 / zoom:.3f}"]
    with KhoaCamera():
        for f in goc.parent.glob(goc.stem + "_*.jpg"):
            f.unlink()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
    ra = sorted(goc.parent.glob(goc.stem + "_*.jpg"), key=lambda p: int(p.stem.rsplit("_", 1)[1]))
    if r.returncode or not ra:
        raise RuntimeError("camera loi: " + (r.stderr.strip().splitlines() or ["?"])[-1][:150])
    out = []
    for i, f in enumerate(ra):
        if i < 3:
            dich = goc.with_name(f"{goc.stem}_{'abc'[i]}.jpg")
            f.replace(dich)
            out.append(dich)
        else:
            f.unlink()
    return out


def loc_la(ai, nhom, r):
    """Bo khung la qua nho / tang 1 kem tu tin, tinh lai ket luan + benh nghi ngo."""
    import demo_anh_mau as dam
    h, w = r["bgr"].shape[:2]
    giu = [x for x in r["la"] if (len(x["khung"]) < 5 or x["khung"][4] >= CONF_MIN) and
           (x["khung"][2] - x["khung"][0]) * (x["khung"][3] - x["khung"][1]) >= DIEN_TICH_MIN * w * h]
    r["bo_la"] = len(r["la"]) - len(giu)
    r["la"] = giu
    xau = max(giu, key=lambda x: x["p"]) if giu else None
    if xau is not r.get("xau"):
        r["nghi"] = []
        if xau and xau["kq"] == dam.BENH and nhom == "ca_chua_la":
            pr = ai.t2b.infer(ai.t2b.pre(xau["cat"])[0]).reshape(-1)
            r["nghi"] = [(ai.ten_benh[int(i)], float(pr[i])) for i in pr.argsort()[::-1][:3]]
    r["xau"], r["kq"], r["p"] = xau, (xau["kq"] if xau else dam.KHONG), (xau["p"] if xau else None)
    return r


def bo_phieu(phieu):
    """Luat 2/3 giua cac khung cua CUNG 1 lan chup."""
    import demo_anh_mau as dam
    for k in (dam.BENH, dam.KHOE):
        if sum(p == k for p in phieu) >= 2:
            return k
    khong = [p for p in phieu if p not in (dam.BENH, dam.KHOE, dam.NGO)]
    if len(khong) >= 2:
        return max(set(khong), key=khong.count)
    return dam.NGO


def chay(ai, nhom, goc, xoay, awb, chat_luong, KHONG_DAT, KHONG_LA, ghi="CAMERA PI THẬT", zoom=1):
    """Chup 3 khung + AI + loc + bo phieu. Tra ve dict giong demo_anh_mau.AI.chay (+ khung, phieu, anh_ghep)."""
    import cv2
    import demo_anh_mau as dam
    t0 = time.time()
    files = chup_3(goc, xoay, awb, zoom)
    ms_chup = (time.time() - t0) * 1000
    khung, ms_ai = [], 0.0
    for f in files:
        bgr = cv2.imread(str(f))
        sang, net, loi = chat_luong(bgr)
        if loi:
            r = dict(bgr=bgr, la=[], kq=f"{KHONG_DAT} ({loi})", p=None, nghi=[], ms=dict(tong=0.0), bo_la=0)
        else:
            r = pipeline_v2.chay(ai, nhom, f)        # demo pipeline v2 (12/12): loc la + luat ket luan khung
            if r["kq"] == dam.KHONG:
                r["kq"] = KHONG_LA
        r.update(sang=sang, net=net, loi=loi, file=f)
        ms_ai += r["ms"]["tong"]
        khung.append(r)
    phieu = [r["kq"] for r in khung]
    kq = bo_phieu(phieu)
    # khung dai dien: khung co ket luan trung phieu thang, uu tien p cao nhat
    cung = [r for r in khung if r["kq"] == kq] or khung
    dai = max(cung, key=lambda r: -1 if r["p"] is None else r["p"])
    return dict(bgr=dai["bgr"], la=dai["la"], kq=kq, p=dai["p"], nghi=dai["nghi"], khung=khung, phieu=phieu,
                ms=dict(tong=ms_ai), ms_chup=ms_chup, sang=dai["sang"], net=dai["net"], loi=dai["loi"], zoom=zoom,
                anh_ghep=ghep(khung, kq, ghi + (f" · zoom ×{zoom}" if zoom > 1 else "")))


def ghep(khung, kq, ghi):
    """3 anh nho canh nhau + dai ket qua bo phieu."""
    import demo_anh_mau as dam
    from PIL import Image, ImageDraw
    nho = [Image.open(io.BytesIO(dam.ve(r, 640, f"Khung {'ABC'[i]}: {r['kq']}"))) for i, r in enumerate(khung)]
    w, h = sum(i.width for i in nho) + 8 * (len(nho) - 1), max(i.height for i in nho)
    ft = dam.font(26)
    im = Image.new("RGB", (w, h + 50), "#223029")
    x = 0
    for i in nho:
        im.paste(i, (x, 0))
        x += i.width + 8
    d = ImageDraw.Draw(im)
    d.rectangle((0, h, w, h + 50), fill=dam.MAU.get(kq, "#5f6b66"))
    d.text((12, h + 10), f"Bỏ phiếu 2/3: {kq}  ·  {ghi} – chế độ ổn định · {pipeline_v2.TEN}", fill="white", font=ft)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()
