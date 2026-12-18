"""Hop mach ha ap 5 V cho 2 servo SG90, gan tren mat tam tay cua c_dau_cot_tay (cot treo Pi).

Mach: "[Output 5V] Mach nguon on ap DC 5V 3A LM2596S" (Dien tu Spider, dientuspider.com, SKU SP.L3VZQDB0).
Shop khong ghi kich thuoc; module LM2596S xanh pho bien 43-45 x 20-21 x 14 mm -> hoc 47 x 23, cao trong 21.
Module dan xuong day bang bang keo 2 mat (khong dung lo vit: vi tri lo moi lo hang mot khac).

Gan: hop dat tren mat tam (phang), doan X 54..105 (truc ong = 0, truc pan = 118). 2 day rut 2,5 mm (dai >= 100 mm)
luon qua 2 duong ham trong day hop (theo Y) roi vong duoi tam day 8 mm. Ham o X = 81 va 99: duoi tam o day trong
(Pi treo duoi tam chi toi X = 73). Day rut duoi tam cach khung pan quay 5,5 mm -> xoay dau day rut ra mep tam.

    python hop_ha_ap.py      -> h_hop_ha_ap.stl (in dung, day xuong ban), h_nap_ha_ap.stl (in up, mat tren xuong ban),
                                h_hop_lap.stl + h_nap_lap.stl (vi tri lap that, de xem cung cot treo)
Mang giu jack DC cai (them 17/12, nguon 12 V lay tu adapter node qua day chia DC): mang ho dau lien hop o phia X0
(huong ve ong), jack 5,5 x 2,1 co domino vat vit nam doc X, mieng cam quay ra ngoai, dau domino quay vao hop.
Jack pho bien ~30-35 x 14-15 x 11-12 mm -> hoc 36 x 16. 1 day rut luon qua ham o day mang, vong qua lung jack.
Day tu domino di vao hop qua khe U dau X0. Mang in lien voi hop (cung mat day), khong can support.
Toa do giong cot_treo_pi.py nhung Z = 0 o mat tren tam tay.
"""
import cadquery as cq

# --- lay tu cot_treo_pi.py (khong import vi file do xuat lai moi STL khi chay) ---
ARM_HALF_W = 18.0             # tam tay doan hep: Y -18..18 (tu X = 77 toi dau tay)
ARM_T = 8.0
SERVO_TAB_X0 = 107.1          # tai servo pan bat dau o X = 107,1 tren mat tam
PI_X1 = 73.0                  # Pi treo duoi tam tu X = 42 toi 73

# --- module ---
MOD_L, MOD_W = 47.0, 23.0     # hoc (module 43-45 x 20-21 + du)
IN_H = 21.0                   # cao trong (module 14 + bang keo 1-2 + du)
WALL, FLOOR = 2.0, 4.0
X1 = SERVO_TAB_X0 - 2.0       # mep hop cach tai servo 2 mm
X0 = X1 - MOD_L - 2 * WALL
BW = MOD_W + 2 * WALL
H = FLOOR + IN_H              # cao than hop
TIE_W, TIE_H, TIE_Z = 3.4, 1.8, 0.8   # ham day rut 2,5 x 1,1
TIE_X = (81.0, 99.0)
LID_T, LIP_D, LIP_T, FIT = 2.0, 2.5, 1.4, 0.2
NOTCH_W, NOTCH_D = 7.0, 6.0   # khe U dau hop cho day vao 12 V / ra 5 V
JACK_L, JACK_W = 36.0, 16.0   # hoc mang jack DC cai (jack ~30-35 x 14-15 x 11-12)
CR_WALL, CR_FLOOR, CR_WALL_H = 2.0, 3.0, 8.0
CR_LIP = 2.0                  # go chan o mieng mang (cao 2 mm, khong che mieng cam)


def box(x0, y0, z0, x1, y1, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


assert min(TIE_X) - TIE_W / 2 > PI_X1 + 3, "day rut duoi tam cham Pi"
assert X0 < min(TIE_X) - 5 and max(TIE_X) + 5 < X1

hop = box(X0, -BW / 2, 0, X1, BW / 2, H).edges("|Z").fillet(3)
hop = hop.cut(box(X0 + WALL, -MOD_W / 2, FLOOR, X1 - WALL, MOD_W / 2, H + 1).edges("|Z").fillet(1))
for x in TIE_X:   # ham day rut xuyen day hop theo Y
    hop = hop.cut(box(x - TIE_W / 2, -BW, TIE_Z, x + TIE_W / 2, BW, TIE_Z + TIE_H))
for x in (X0, X1 - WALL):   # khe U o 2 dau: vao 12 V (phia Pi), ra 5 V (phia servo)
    hop = hop.cut(box(x - 1, -NOTCH_W / 2, H - NOTCH_D, x + WALL + 1, NOTCH_W / 2, H + 1))
    hop = hop.cut(cq.Workplane("YZ", origin=(x - 1, 0, H - NOTCH_D)).circle(NOTCH_W / 2).extrude(WALL + 2))
# mang jack DC cai ngoai dau X0
cx0 = X0 - JACK_L - CR_LIP
mang = box(cx0, -JACK_W / 2 - CR_WALL, 0, X0 + 1, JACK_W / 2 + CR_WALL, CR_FLOOR + CR_WALL_H).edges("|Z").fillet(2)
mang = mang.cut(box(X0 - JACK_L, -JACK_W / 2, CR_FLOOR, X0 + 2, JACK_W / 2, CR_FLOOR + CR_WALL_H + 1))
mang = mang.cut(box(cx0 - 1, -JACK_W / 2, CR_FLOOR + CR_LIP, X0 - JACK_L + 0.01, JACK_W / 2, CR_FLOOR + CR_WALL_H + 1))
JACK_TIE_X = X0 - JACK_L / 2
mang = mang.cut(box(JACK_TIE_X - TIE_W / 2, -BW, 0.6, JACK_TIE_X + TIE_W / 2, BW, 0.6 + TIE_H))
hop = hop.union(mang)
XM = (X0 + X1) / 2
for sy in (-1, 1):   # lom 0,5 mm tren mat trong 2 vach dai, gai tren vanh nap an vao (khoa nhe)
    y0, y1 = sorted((sy * (MOD_W / 2 - 0.1), sy * (MOD_W / 2 + 0.5)))
    hop = hop.cut(box(XM - 5, y0, H - LIP_D + 0.6, XM + 5, y1, H - LIP_D + 1.6))

nap = box(X0, -BW / 2, H, X1, BW / 2, H + LID_T).edges("|Z").fillet(3)
lx0, lx1, ly = X0 + WALL + FIT, X1 - WALL - FIT, MOD_W / 2 - FIT
lip = box(lx0, -ly, H - LIP_D, lx1, ly, H + 0.1).cut(box(lx0 + LIP_T, -ly + LIP_T, H - LIP_D - 1, lx1 - LIP_T, ly - LIP_T, H + 1))
lip = lip.cut(box(X0, -NOTCH_W / 2 - 0.5, H - LIP_D - 1, lx0 + LIP_T + 0.1, NOTCH_W / 2 + 0.5, H + 1))
lip = lip.cut(box(lx1 - LIP_T - 0.1, -NOTCH_W / 2 - 0.5, H - LIP_D - 1, X1, NOTCH_W / 2 + 0.5, H + 1))
for sy in (-1, 1):   # gai khoa 0,4 mm an vao lom tren vach
    y0, y1 = (ly, ly + 0.4) if sy > 0 else (-ly - 0.4, -ly)
    lip = lip.union(box(XM - 4, y0, H - LIP_D + 0.8, XM + 4, y1, H - LIP_D + 1.4))
nap = nap.union(lip)
for i in range(4):   # khe thoat nhiet
    x = X0 + 12 + i * (X1 - X0 - 24) / 3
    nap = nap.cut(box(x - 1, -7, H - 1, x + 1, 7, H + LID_T + 1))

if __name__ == "__main__":
    def ex(s, f, tol=0.05):
        cq.exporters.export(s, f, tolerance=tol, angularTolerance=0.2)
    ex(hop.translate((-X0, 0, 0)), "h_hop_ha_ap.stl")
    ex(nap.rotate((0, 0, 0), (1, 0, 0), 180).translate((-X0, 0, H + LID_T)), "h_nap_ha_ap.stl")
    ex(hop, "h_hop_lap.stl", 0.1)
    ex(nap, "h_nap_lap.stl", 0.1)
    print(f"mang jack X {cx0:.1f}..{X0:.1f}, rong {JACK_W + 2 * CR_WALL:.0f}, cao {CR_FLOOR + CR_WALL_H:.0f}")
    print(f"hop X {X0:.1f}..{X1:.1f}, rong {BW:.1f} (tam {2 * ARM_HALF_W:.0f}), cao {H + LID_T:.1f} mm; ham day rut X {TIE_X}")
    print("the tich hop", round(hop.val().Volume()), "mm3, nap", round(nap.val().Volume()), "mm3")
