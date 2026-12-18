#!/usr/bin/env python3
"""DEMO PIPELINE v2 (12/12) – chỉ đổi khâu XỬ LÝ ẢNH và GỘP KẾT LUẬN cho camera Pi thật; KHÔNG đổi mô hình, KHÔNG đổi
ngưỡng lo/hi của tầng 2, không train lại. Các số KPI đã báo cáo (17,4 %, 22 lượt V&V…) đo bằng pipeline gốc, giữ nguyên.

Lý do (12/12, cây ớt xanh tốt trên trang 8004/luống 3 bị báo "Có vấn đề"): ảnh camera Pi chụp cả cây, lá chồng nhau,
nhiều lá bị mép ảnh cắt, ánh đèn trong nhà làm ám màu; mô hình học từ ảnh lá đơn chụp ban ngày. Đã kiểm tra thứ tự
kênh màu: ảnh đọc bằng cv2 (BGR) và pi_step4.Model đổi BGR→RGB ở cả tầng 1 và tầng 2, giống lúc train → không lỗi kênh.

  1. chinh_mau (tùy chọn, đang TẮT – xem CHINH_MAU): cân bằng trắng theo vùng trung tính (pixel ít bão hòa, đủ sáng như giấy/tường) – KHÔNG dùng gray-world
     cả ảnh vì ảnh toàn lá xanh sẽ bị kéo về xám; hệ số mỗi kênh giới hạn 0,75–1,35; thiếu vùng trung tính thì bỏ qua.
     Sau đó gamma nhẹ đưa độ sáng trung vị về ~0,45 nếu ngoài 0,35–0,60.
  2. loc_la: bỏ khung lá bị mép ảnh cắt, nhỏ hơn 1,5 % diện tích ảnh, tầng 1 kém tự tin (< 0,40), hoặc chồng > 0,5 IoU
     lên một khung lớn hơn.
  3. ket_luan_khung: "Có vấn đề" khi ≥ 2 lá hợp lệ có vấn đề, hoặc 1 lá có vấn đề trong ảnh chỉ có 1–2 lá (ảnh cận lá);
     1 lá có vấn đề giữa nhiều lá khỏe → "Không chắc chắn" (cần xem lại). Luật 2/3 của luống giữ nguyên.
"""
import numpy as np

TEN = "demo pipeline v2 (12/12)"
# Chỉnh màu TẮT mặc định: thử trên 34 ảnh thật đã lưu (chưa nhãn) không thấy lợi ổn định (ớt +1 "Khỏe",
# cà chua thêm 2 "Có vấn đề") → không bật. Bật lại: CHINH_MAU = True.
CHINH_MAU = False
DIEN_TICH_MIN, CONF_MIN, IOU_MAX, MEP = 0.015, 0.40, 0.5, 0.005
HE_SO = (0.75, 1.35)


def chinh_mau(bgr):
    """Trả về (bgr_moi, mô tả ngắn)."""
    import cv2
    x = bgr.astype(np.float32) / 255.0
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    trung_tinh = (hsv[..., 1] < 40) & (hsv[..., 2] > 90) & (hsv[..., 2] < 250)
    ghi = []
    if trung_tinh.mean() >= 0.02:
        tb = x[trung_tinh].mean(axis=0)                       # B, G, R của vùng trung tính
        k = np.clip(tb.mean() / np.maximum(tb, 1e-3), *HE_SO)
        x = np.clip(x * k, 0, 1)
        ghi.append("WB " + "/".join(f"{v:.2f}" for v in k[::-1]))   # R/G/B
    else:
        ghi.append("WB bỏ qua (ít vùng trung tính)")
    sang = float(np.median(x.max(axis=2)))
    if not 0.35 <= sang <= 0.60 and 0.02 < sang < 0.98:
        g = float(np.clip(np.log(0.45) / np.log(sang), 0.6, 1.6))
        x = np.power(x, g)
        ghi.append(f"gamma {g:.2f}")
    return (x * 255 + 0.5).astype(np.uint8), ", ".join(ghi)


def iou(a, b):
    w = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = w * h
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def la_hop_le(la, w, h):
    """Giữ lá theo thứ tự diện tích giảm dần; trả về (giữ, số bỏ theo lý do)."""
    bo = {"mép": 0, "nhỏ": 0, "kém tự tin": 0, "chồng": 0}
    giu = []
    for x in sorted(la, key=lambda x: -(x["khung"][2] - x["khung"][0]) * (x["khung"][3] - x["khung"][1])):
        b = x["khung"]
        if len(b) >= 5 and b[4] < CONF_MIN:
            bo["kém tự tin"] += 1
        elif (b[2] - b[0]) * (b[3] - b[1]) < DIEN_TICH_MIN * w * h:
            bo["nhỏ"] += 1
        elif b[0] <= MEP * w or b[1] <= MEP * h or b[2] >= (1 - MEP) * w or b[3] >= (1 - MEP) * h:
            bo["mép"] += 1
        elif any(iou(b, g["khung"]) > IOU_MAX for g in giu):
            bo["chồng"] += 1
        else:
            giu.append(x)
    return giu, bo


def ket_luan_khung(giu, dam):
    n_benh = sum(x["kq"] == dam.BENH for x in giu)
    n_ngo = sum(x["kq"] == dam.NGO for x in giu)
    n_khoe = sum(x["kq"] == dam.KHOE for x in giu)
    if not giu:
        return dam.KHONG
    if n_benh >= 2 or (n_benh == 1 and len(giu) <= 2):
        return dam.BENH
    if n_benh == 1:
        return dam.NGO
    return dam.KHOE if n_khoe > n_ngo else dam.NGO


def ap_dung(ai, nhom, r):
    """r = kết quả ai.chay(...). Lọc lá, tính lại kết luận + bệnh nghi ngờ (cà chua)."""
    import demo_anh_mau as dam
    h, w = r["bgr"].shape[:2]
    giu, bo = la_hop_le(r["la"], w, h)
    kq = ket_luan_khung(giu, dam)
    benh = [x for x in giu if x["kq"] == dam.BENH]
    xau = max(benh or giu, key=lambda x: x["p"]) if giu else None
    nghi = []
    if kq == dam.BENH and nhom == "ca_chua_la" and xau is not None:
        pr = ai.t2b.infer(ai.t2b.pre(xau["cat"])[0]).reshape(-1)
        nghi = [(ai.ten_benh[int(i)], float(pr[i])) for i in pr.argsort()[::-1][:3]]
    r.update(la=giu, bo_la=sum(bo.values()), bo_chi_tiet=bo, xau=xau, kq=kq, p=xau["p"] if xau else None, nghi=nghi)
    return r


def chay(ai, nhom, f):
    """Đọc ảnh → chỉnh màu → AI 2 tầng (mô hình + ngưỡng gốc) → lọc lá → kết luận khung."""
    import cv2
    bgr = cv2.imread(str(f))
    if bgr is None:
        raise RuntimeError(f"không đọc được ảnh {f}")
    moi, mau = chinh_mau(bgr) if CHINH_MAU else (bgr, "không chỉnh màu")
    r = ap_dung(ai, nhom, ai.chay(nhom, f, moi))
    r["chinh_mau"] = mau
    return r
