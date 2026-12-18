"""Quet goc camera pan-tilt (18/12): moi goc chup 3 khung, chay AI (pipeline v2) -> so la hop le + do net.
Ghi CSV; goc tot nhat = nhieu la hop le nhat (hoa thi net hon).

    venv/bin/python quet_goc.py <nhom: ot_la|ca_chua_la|dua_leo_la> <file.csv> [luu]
"luu": ghi goc tot nhat vao camera_cai_dat.json (tram tu quay ve goc nay truoc moi lan chup).
Chi chay khi da `make pi-servo-setup` (pan_tilt.py trong ~/smartfarm). Mat ~2 phut."""
import csv, json, sys, time
sys.path.insert(0, "/home/pi/smartfarm")
import cv2
import camera_on_dinh as cod
import demo_anh_mau as dam
import pipeline_v2
import tram_gia_lap as tram
from pan_tilt import PanTilt

NHOM, RA, LUU = sys.argv[1], sys.argv[2], sys.argv[3:] == ["luu"]
cd = cod.doc_cai_dat()
ai, pt = dam.AI(10), PanTilt()
dong = []
for pan in (-30, -15, 0, 15, 30):
    for tilt in (-30, -15, 0, 15):
        pt.move(pan, tilt)
        time.sleep(0.4)
        files = cod.chup_3(f"/tmp/quet_{pan}_{tilt}.jpg", cd["xoay"], cd["awb"])
        la, net, kq = [], [], []
        for f in files:
            bgr = cv2.imread(str(f))
            s, n, loi = tram.chat_luong(bgr)
            r = pipeline_v2.chay(ai, NHOM, f)
            la.append(len(r["la"])); net.append(n); kq.append(r["kq"])
        d = dict(gio=time.strftime("%H:%M:%S"), pan=pan, tilt=tilt, khung=len(la), la_tb=round(sum(la) / max(len(la), 1), 2), la=la,
                 net_tb=round(sum(net) / max(len(net), 1), 1), ket_luan=kq)
        print(json.dumps(d, ensure_ascii=False), flush=True)
        dong.append(d)
with open(RA, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, list(dong[0]))
    w.writeheader(); w.writerows(dong)
# uu tien goc du 3 khung (2 khung: rpicam cat som, so la kem tin cay)
tot = max(dong, key=lambda d: (d["khung"] == 3, d["la_tb"], d["net_tb"]))
print("TOT NHAT:", json.dumps(tot, ensure_ascii=False))
if LUU:
    cod.ghi_cai_dat(pan=tot["pan"], tilt=tot["tilt"])
    print("da luu goc vao camera_cai_dat.json")
pt.move(tot["pan"], tot["tilt"])
