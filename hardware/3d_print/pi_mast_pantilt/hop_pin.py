"""Hop pin cho mach ha ap servo (tuy chon, khi khong muon dung chung adapter 12 V cua node), kep vao ong cot PVC.

Pin 2S (nguoi dung chon 2 cell cho nhe), mua o Dien tu Spider:
  2 x "Pin lithium 18650 2000mah dong xa 10C" + "MACH BAO VE PIN 2S DONG XA 8A" + de pin 2 cell 18650 noi tiep (day ra).
  Sac: thao 2 vien ra, sac bang "Sac 2 pin 18650 loai tot". 7,4 V (6,0-8,4 V) -> LM2596 ra ~5 V; pin gan can thi ra
  hoi duoi 5 V (SG90 van chay 4,8 V), mach bao ve 2S cat khi pin qua can.
De pin 2 cell pho bien ~77-78 x 40-41 x 20-21 mm; mach bao ve 2S dan sau lung de -> hoc 43 (Y) x 27 (X) x 84 (Z, du 3 mm duoi vanh nap).
Day ra di len tren, noi vao dau IN cua mach ha ap tren tay.

Gan: hop dung doc phia -X cua ong (doi dien tay, lam doi trong), dinh hop cach mieng duoi o cam ong 5 mm.
2 day rut 2,5 mm (dai >= 100 mm) luon qua 2 ham sau lung hop roi vong quanh ong. Lung hop co mang cong om ong.
    python hop_pin.py -> p_hop_pin.stl (in dung, day xuong ban), p_nap_pin.stl (in up), p_hop_lap.stl + p_nap_lap.stl
Toa do giong cot_treo_pi.py (Z = 0 o mieng chau, truc ong tai X = Y = 0).
"""
import cadquery as cq

# --- lay tu cot_treo_pi.py ---
PIPE_OD = 21.4
Z_ARM = -40.0 + 600.0         # dinh ong = mat duoi tam tay
SOCK_DEPTH = 35.0
# --- pin ---
P_W, P_T, P_H = 43.0, 27.0, 84.0      # hoc: rong (Y), day (X), cao (Z)
WALL, FLOOR = 2.0, 2.0
GAP_PIPE = 4.5                         # lung hop cach mat ong (cho ham day rut)
XB = -PIPE_OD / 2 - GAP_PIPE           # mat lung hop
XF = XB - P_T - 2 * WALL               # mat truoc hop
Z1 = Z_ARM - SOCK_DEPTH - 5.0          # dinh hop
H = FLOOR + P_H
Z0 = Z1 - H
TIE_W, TIE_T = 3.4, 2.0
LID_T, LIP_D, LIP_T, FIT = 2.0, 2.5, 1.4, 0.2
CABLE_W = 6.0                          # khe ra day pin o nap


def box(x0, y0, z0, x1, y1, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(x, y, z0, h, d):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(h)


BW = P_W + 2 * WALL
hop = box(XF, -BW / 2, Z0, XB, BW / 2, Z1).edges("|Z").fillet(3)
hop = hop.cut(box(XF + WALL, -P_W / 2, Z0 + FLOOR, XB - WALL, P_W / 2, Z1 + 1).edges("|Z").fillet(1.5))
TIE_Z = (Z0 + 15, Z1 - 15)
for z in TIE_Z:   # yen om ong sau lung + ham day rut theo Y
    yen = box(XB - 0.1, -12, z - 7, -PIPE_OD / 2 + 3.5, 12, z + 7)  # om ~1/3 ong
    yen = yen.cut(cyl(0, 0, z - 8, 16, PIPE_OD + 0.6))
    yen = yen.cut(box(XB + 0.4, -13, z - TIE_W / 2, XB + 0.4 + TIE_T, 13, z + TIE_W / 2))
    hop = hop.union(yen)
XM = (XF + XB) / 2
for sy in (-1, 1):   # lom cho gai khoa nap, tren 2 vach dai (mat Y)
    y0, y1 = sorted((sy * (P_W / 2 - 0.1), sy * (P_W / 2 + 0.5)))
    hop = hop.cut(box(XM - 4, y0, Z1 - LIP_D + 0.6, XM + 4, y1, Z1 - LIP_D + 1.6))

nap = box(XF, -BW / 2, Z1, XB, BW / 2, Z1 + LID_T).edges("|Z").fillet(3)
lx0, lx1, ly = XF + WALL + FIT, XB - WALL - FIT, P_W / 2 - FIT
lip = box(lx0, -ly, Z1 - LIP_D, lx1, ly, Z1 + 0.1).cut(box(lx0 + LIP_T, -ly + LIP_T, Z1 - LIP_D - 1, lx1 - LIP_T, ly - LIP_T, Z1 + 1))
for sy in (-1, 1):
    y0, y1 = (ly, ly + 0.4) if sy > 0 else (-ly - 0.4, -ly)
    lip = lip.union(box(XM - 3, y0, Z1 - LIP_D + 0.8, XM + 3, y1, Z1 - LIP_D + 1.4))
nap = nap.union(lip)
# khe ra day o mep truoc nap (phia ngoai), day pin di len mach ha ap tren tay
nap = nap.cut(box(XF - 1, P_W / 2 - 4 - CABLE_W, Z1 - LIP_D - 1, lx0 + LIP_T + 0.5, P_W / 2 - 4, Z1 + LID_T + 1))

if __name__ == "__main__":
    def ex(s, f, tol=0.05):
        cq.exporters.export(s, f, tolerance=tol, angularTolerance=0.2)
    ex(hop.translate((0, 0, -Z0)), "p_hop_pin.stl")
    ex(nap.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, Z1 + LID_T)), "p_nap_pin.stl")
    ex(hop, "p_hop_lap.stl", 0.1)
    ex(nap, "p_nap_lap.stl", 0.1)
    print(f"hop pin X {XF:.1f}..{XB:.1f}, Y +-{BW / 2:.1f}, Z {Z0:.0f}..{Z1:.0f} (cao {H + LID_T:.0f}); day rut Z {TIE_Z}")
