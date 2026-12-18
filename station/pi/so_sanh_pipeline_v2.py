#!/usr/bin/env python3
"""So sánh pipeline gốc và demo pipeline v2 trên ảnh camera Pi thật đã lưu (anh_that_12-12/goc).
ẢNH CHƯA CÓ NHÃN NGƯỜI → chỉ là kiểm tra demo, KHÔNG phải KPI, không tính độ chính xác.
    venv/bin/python so_sanh_pipeline_v2.py  → in bảng + ghi anh_that_12-12/so_sanh_v2.csv
"""
import collections
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cv2  # noqa: E402
import demo_anh_mau as dam  # noqa: E402
import pipeline_v2 as v2  # noqa: E402
import tram_gia_lap as tram  # noqa: E402

OUT = HERE / "anh_that_12-12"
BO_QUA = set(sys.argv[1:])            # id ảnh bỏ qua (ảnh có người, ảnh mờ)


def nhan(kq):
    return tram.KHONG_LA if kq == dam.KHONG else kq


def main():
    ai = dam.AI(10)
    rows = list(csv.DictReader(open(OUT / "ket_qua.csv", encoding="utf-8")))
    ra, dem = [], collections.defaultdict(collections.Counter)
    for r in rows:
        if r["id"] in BO_QUA:
            continue
        f = OUT / "goc" / r["file"]
        bgr = cv2.imread(str(f))
        if bgr is None:
            continue
        _, _, loi = tram.chat_luong(bgr)
        if loi:
            cu = moi = khong_mau = tram.KHONG_DAT
        else:
            cu = nhan(ai.chay(r["cay"], f)["kq"])
            khong_mau = nhan(v2.ap_dung(ai, r["cay"], ai.chay(r["cay"], f))["kq"])
            b2, _ = v2.chinh_mau(bgr)
            moi = nhan(v2.ap_dung(ai, r["cay"], ai.chay(r["cay"], f, b2))["kq"])
        ra.append(dict(id=r["id"], cay=r["cay"], cu=cu, v2_chi_loc=khong_mau, v2=moi))
        for k, v in (("gốc", cu), ("v2 chỉ lọc + luật khung", khong_mau), ("v2 đầy đủ (thêm chỉnh màu)", moi)):
            dem[(r["cay"], k)][v] += 1
    with open(OUT / "so_sanh_v2.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ra[0]))
        w.writeheader()
        w.writerows(ra)
    cot = [dam.KHOE, dam.NGO, dam.BENH, tram.KHONG_LA, tram.KHONG_DAT]
    print("cay | pipeline | " + " | ".join(cot))
    for (cay, k), c in sorted(dem.items()):
        print(f"{cay} | {k} | " + " | ".join(str(c[x]) for x in cot))


if __name__ == "__main__":
    main()
