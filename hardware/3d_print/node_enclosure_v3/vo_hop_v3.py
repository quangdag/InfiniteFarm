"""Vo hop v3 (mong) cho PCB SubModule Rev 1.x — CadQuery, tham so hoa.
Chay: pip install cadquery ; python vo_hop_v2.py
Ra: v3_hop_day.stl, v3_nap.stl (da lat de in), v3_nut_noi_x4.stl, v3_*_lap.stl (vi tri lap rap cho mo hinh 3D).
Toa do lap rap: X phai, Y ra sau (Y = 80 - y_PCB_KiCad), Z len; goc PCB tren-trai KiCad = (0, 80).
"""
import cadquery as cq

# ============ THONG SO (mm) ============
PCB_W, PCB_H, PCB_T = 100.0, 80.0, 1.6
GAP_L, GAP_R, GAP_F, GAP_B = 1.5, 8.0, 8.0, 8.0   # khe PCB-tuong: trai (jack DC), phai, truoc (y PCB lon), sau
WALL, FLOOR, LID_T = 2.5, 2.0, 3.0
R_CORNER = 8.0                       # bo goc dung hop
STANDOFF = 4.0                       # chan de PCB (cat chan linh kien THT <= 2.5 mm)
# Linh kien cao nhat theo file STEP: 7805 dung 18.8 mm, domino 13.8, nut 13.0; ESP32 DevKit cam de ~16 mm.
HEATSINK_H = 25.0                    # DO LAI: dinh tan nhiet 7805 tinh tu mat PCB
CLEAR = max(HEATSINK_H, 18.8, 16.0) + 3.0   # khoang trong tren mat PCB
BTN_H = 13.0                         # nut nhan 6x6 cao 13 mm
BTN_NHO = 1.2 + 15.0                 # nut noi nho len khoi mat nap (17/12: them 15 mm cho de bam)
FIT = 0.35                           # khe lap go nap
# OLED 0.96" SSD1306: module 27.3 x 27.8, vung hien thi 21.74 x 10.86 (do lai lo vit thuc te!)
OLED_C = (80.0, 60.0)                # tam module tren nap (toa do lap rap)
OLED_WIN = (25.0, 14.0)
OLED_HOLES = (23.3, 23.8)            # khoang cach lo M2
OLED_WIN_DY = 0.0                    # lech cua so so voi tam module (do module that, chinh neu can)

def P(x, y):  # toa do PCB KiCad -> lap rap
    return (x, PCB_H - y)

PCB_HOLES = [P(4, 4), P(96, 4), P(4, 76), P(96, 76)]
# Tam nut = vi tri footprint + (3.25, 2.25): footprint SW_PUSH_6mm dat goc o chan 1, khong o tam
BUTTONS = [P(65 + 3.25, 43 + 2.25), P(76 + 3.25, 43 + 2.25), P(65 + 3.25, 52 + 2.25), P(76 + 3.25, 52 + 2.25)]  # SW1 BOM, SW2 MAI, SW3 TRANG, SW4 TEST
LED = P(29.5 - 1.27, 62)             # tam LED 3 mm (footprint xoay 180)
U1 = P(27.54, 50.0)                  # 7805 + tan nhiet (tam chan giua)
LID_SCREWS = [(3.0, 84.5), (101.0, 84.5), (3.0, -4.5), (101.0, -4.5)]  # tru vit nap nam trong khe le

X0, X1 = -GAP_L, PCB_W + GAP_R
Y0, Y1 = -GAP_B, PCB_H + GAP_F
Z_PCB_TOP = FLOOR + STANDOFF + PCB_T
Z_TOP = Z_PCB_TOP + CLEAR            # mat duoi nap

def rbox(x0, y0, x1, y1, z0, h, r):
    return (cq.Workplane("XY").workplane(offset=z0).center((x0 + x1) / 2, (y0 + y1) / 2)
            .sketch().rect(x1 - x0, y1 - y0).vertices().fillet(r).finalize().extrude(h))

def cyl(x, y, z0, h, d):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(h)

def wall_slot(plane, c1, c2, w, h, r, at):
    """cua so bo goc tren tuong. plane 'YZ' (tuong trai/phai) hoac 'XZ' (truoc/sau)."""
    o = (at, 0, 0) if plane == "YZ" else (0, at, 0)
    return (cq.Workplane(plane, origin=o).center(c1, c2)
            .sketch().rect(w, h).vertices().fillet(r).finalize().extrude(WALL * 3, both=True))

# ============ HOP DAY ============
outer = rbox(X0 - WALL, Y0 - WALL, X1 + WALL, Y1 + WALL, 0, Z_TOP, R_CORNER).edges("<Z").fillet(1.5)
cavity = rbox(X0, Y0, X1, Y1, FLOOR, Z_TOP, R_CORNER - WALL)
base = outer.cut(cavity)
for x, y in PCB_HOLES:
    base = base.union(cyl(x, y, FLOOR - 0.1, STANDOFF + 0.1, 7.0)).cut(cyl(x, y, FLOOR + 0.5, STANDOFF, 2.5))
for x, y in LID_SCREWS:
    base = base.union(cyl(x, y, FLOOR - 0.1, Z_TOP - FLOOR + 0.1, 8.0)).cut(cyl(x, y, Z_TOP - 12, 13, 2.5))
zc = Z_PCB_TOP + 7.5   # tam cua so day
xl, xr = X0 - WALL / 2, X1 + WALL / 2
yf, yb = Y1 + WALL / 2, Y0 - WALL / 2
base = base.cut(cq.Workplane("YZ", origin=(xl, 0, 0)).center(PCB_H - 13, Z_PCB_TOP + 6.5).circle(5.9).extrude(WALL * 3, both=True))  # jack DC J4
base = base.cut(wall_slot("YZ", (PCB_H - 50 + PCB_H - 21) / 2, zc, 29, 13, 4, xl))      # J3 nguon + J5 nguon bom
base = base.cut(wall_slot("YZ", (PCB_H - 38 + PCB_H - 16) / 2, zc, 22, 13, 4, xr))      # J7 I2C (BH1750)
base = base.cut(wall_slot("YZ", (PCB_H - 60 + PCB_H - 43) / 2, zc, 17, 13, 4, xr))      # J8 DHT22
base = base.cut(wall_slot("XZ", (69 + 92) / 2, zc, 23, 13, 4, yf))                      # J6 relay (mep tren PCB)
base = base.cut(wall_slot("XZ", (8 + 41) / 2, zc, 33, 13, 4, yb))                       # J9, J10 dat
base = base.cut(wall_slot("XZ", (55 + 87) / 2, zc, 32, 13, 4, yb))                      # J11 anh sang, J12 pH
VENT_H = CLEAR - 9.0   # khe thong gio tuong truoc (mep tren PCB, doan trong x 10..58), tranh go nap
for i in range(9):
    base = base.cut(wall_slot("XZ", 12 + i * 5.5, Z_PCB_TOP + 3 + VENT_H / 2, 2.6, VENT_H, 1.2, yf))
for x in (X0 + 10, X1 - 10):   # ho chan cao su
    for y in (Y0 + 10, Y1 - 10):
        base = base.cut(cyl(x, y, -0.1, 1.1, 10.4))

# ============ NAP (vi tri lap rap) ============
lid = rbox(X0 - WALL, Y0 - WALL, X1 + WALL, Y1 + WALL, Z_TOP, LID_T, R_CORNER).edges(">Z").fillet(2.0)
lip = (rbox(X0 + FIT, Y0 + FIT, X1 - FIT, Y1 - FIT, Z_TOP - 4, 4.05, R_CORNER - WALL - FIT)
       .cut(rbox(X0 + FIT + 1.8, Y0 + FIT + 1.8, X1 - FIT - 1.8, Y1 - FIT - 1.8, Z_TOP - 5, 6, R_CORNER - WALL - FIT - 1.8)))
for x, y in LID_SCREWS:
    lip = lip.cut(cyl(x, y, Z_TOP - 6, 7, 9.5))
lid = lid.union(lip)
ztop = Z_TOP + LID_T
for x, y in LID_SCREWS:   # vit M3 dau bang (khoet loe)
    lid = lid.cut(cyl(x, y, Z_TOP - 1, LID_T + 2, 3.4))
    lid = lid.cut(cq.Workplane("XY").add(cq.Solid.makeCone(1.7, 3.4, 1.8, cq.Vector(x, y, ztop - 1.79))))
# OLED: cua so + vat mep 45 do + 4 tru M2 duoi nap
ox, oy = OLED_C
wx, wy = OLED_WIN
lid = lid.cut(rbox(ox - wx / 2, oy - wy / 2 + OLED_WIN_DY, ox + wx / 2, oy + wy / 2 + OLED_WIN_DY, Z_TOP - 1, LID_T + 2, 1.0))
bevel = (cq.Workplane("XY").workplane(offset=ztop - 1.5).center(ox, oy + OLED_WIN_DY).rect(wx, wy)
         .workplane(offset=1.6).rect(wx + 3.2, wy + 3.2).loft())
lid = lid.cut(bevel)
hx, hy = OLED_HOLES
for sx in (-1, 1):
    for sy in (-1, 1):
        x, y = ox + sx * hx / 2, oy + sy * hy / 2
        lid = lid.union(cyl(x, y, Z_TOP - 1.5, 1.6, 4.6)).cut(cyl(x, y, Z_TOP - 1.6, 3.6, 1.6))
# Nut: lo + ong dan huong 18 mm
SLEEVE = CLEAR - BTN_H - 2.0        # ong dan dung cach dinh nut 2 mm
for x, y in BUTTONS:
    lid = lid.union(cyl(x, y, Z_TOP - SLEEVE, SLEEVE + 0.1, 10.4)).cut(cyl(x, y, Z_TOP - SLEEVE - 1, SLEEVE + 5, 7.5))
lid = lid.cut(cyl(*LED, Z_TOP - 1, LID_T + 2, 3.2))
for i in range(7):   # luoi thong gio tren 7805
    x = U1[0] - 13 + i * 4.3
    lid = lid.cut(rbox(x - 1.3, U1[1] - 10, x + 1.3, U1[1] + 10, Z_TOP - 1, LID_T + 2, 1.25))
try:  # chu khac chim 0,6 mm
    lid = lid.cut(cq.Workplane("XY").workplane(offset=ztop - 0.6).center(30, 70).text("SmartFarming", 7.5, 1.0, kind="bold"))
    lid = lid.cut(cq.Workplane("XY").workplane(offset=ztop - 0.6).center(30, 61).text("Submodule 1  -  Group 2", 3.6, 1.0))
except Exception as e:
    print("bo qua chu khac:", e)

# ============ NUT NOI ============
z_btn = Z_PCB_TOP + BTN_H
L = ztop + BTN_NHO - z_btn
# Nut noi: than 7.0 trong lo 7.5; day co lo 3.9 sau 3.1 om dau nut 3.5 -> tu can tam; vanh 8.6 giu khong tuot
plunger = (cyl(0, 0, 0, L, 7.0).union(cyl(0, 0, 0, 1.2, 8.6)).cut(cyl(0, 0, -0.1, 3.1, 3.9))
           .faces(">Z").edges().fillet(1.0))

# ============ XUAT ============
cq.exporters.export(base, "v3_hop_day.stl", tolerance=0.05, angularTolerance=0.2)
cq.exporters.export(lid, "v3_nap_lap.stl", tolerance=0.05, angularTolerance=0.2)
lid_print = lid.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, ztop))  # lat: mat tren xuong ban in
cq.exporters.export(lid_print, "v3_nap.stl", tolerance=0.05, angularTolerance=0.2)
caps = plunger
for i in range(1, 4):
    caps = caps.union(plunger.translate((i * 14, 0, 0)))
cq.exporters.export(caps, "v3_nut_noi_x4.stl", tolerance=0.05, angularTolerance=0.2)
lap = cq.Workplane("XY")
for x, y in BUTTONS:
    lap = lap.add(plunger.translate((x, y, z_btn)).val())
cq.exporters.export(lap, "v3_nut_noi_lap.stl", tolerance=0.1, angularTolerance=0.3)
print(f"Ngoai: {X1 - X0 + 2*WALL:.1f} x {Y1 - Y0 + 2*WALL:.1f} x {ztop:.1f} mm; nut noi dai {L:.1f} mm; Z_PCB_TOP={Z_PCB_TOP}, Z_TOP={Z_TOP}")
