"""Gia treo Raspberry Pi 4 + pan-tilt 2 servo SG90 tren 1 chau cay (cao 28 cm, mieng D20 cm) — CadQuery, tham so hoa.
Chay: pip install cadquery ; python cot_treo_pi.py

Cot = ong nhua PVC phi 21 mua san (Binh Minh 21: OD do thuc te ~21,4 mm), cat dai PIPE_L. Chi in 4 chi tiet:
  c_kep_mieng_chau.stl   kep chu U up len mieng chau + o cam ong (vit M4 khoa ong, vit M4 ep thanh chau)
  c_dau_cot_tay.stl      o cam dau ong + tam tay vuon toi tam chau + vach treo Pi (vo nhom 94x59x31) dung doc
  c_khung_pan.stl        gan horn servo pan, mang servo tilt
  c_noi_tilt_camera.stl  cang tilt + gia camera Pi V2
Pi DUNG DOC dua lung vao vach treo, dau cong USB/LAN (co khe cap camera) chia xuong -> cap ribbon 15 cm toi camera.

Toa do lap rap: Z = 0 mat mieng chau, truc ong tai (0, 0), tam chau (ARM_L, 0), tay vuon +X.
"""
import cadquery as cq

# ============ THONG SO (mm) ============
# Chau
POT_D_TOP, POT_H = 200.0, 280.0
CLAMP_GAP = 12.0              # khe kep: thanh chau + mep loe toi da 12 mm
# Ong PVC phi 21 (Binh Minh: OD trung binh 21,4 theo phieu thu nghiem; do lai ong mua ve)
PIPE_OD = 21.4
PIPE_L = 600.0                # chieu dai cat ong
SOCK_ID = PIPE_OD + 0.5
SOCK_OD = SOCK_ID + 9.0
SOCK_DEPTH = 35.0
POLE_Z0 = -40.0               # day ong nam duoi mieng chau 40 mm
# Tay vuon
ARM_L = 118.0                 # truc ong -> truc pan = tam chau
ARM_T = 8.0                   # tam day 8 mm, mat tren phang de up xuong ban in
# Vo nhom Pi 4 co san
MC_L, MC_W, MC_H = 94.0, 59.0, 31.0
TF = 0.6
# SG90 (datasheet: than 22,2 x 11,8, cao tong ~31 tinh ca truc, tai dai 32,2, mat duoi tai cach day 16, lo tai 27,5-28)
SG_L, SG_W = 22.2, 11.8
SG_TAB_BOT, SG_TAB_T = 16.0, 2.5
SG_BODY_H, SG_TOTAL_H = 22.7, 31.0
SG_TAB_SPAN = 32.2
SG_HOLE_SPACING = 27.8
SG_SHAFT_FROM_END = 5.9       # tam truc cach dau than (DO LAI)
SG_ABOVE_TAB = SG_BODY_H - (SG_TAB_BOT + SG_TAB_T)          # than nho qua mat tai phia truc: 4,2
SG_HORN_FACE = SG_TOTAL_H - (SG_TAB_BOT + SG_TAB_T) + 1.0   # mat ngoai horn cach mat tai phia truc: 13,5
SLOP = 0.4                    # hoc than 22,6 x 12,2
# Pi Camera V2: 25 x 23,86, lo M2 21 x 12,5 (cach mep tren 2), ong kinh cach mep tren 9,46
CAM_W, CAM_H = 25.0, 23.86
CAM_HOLES = (21.0, 12.5)
CAM_LENS_FROM_TOP = 9.46
CAM_LENS_BOX = 9.0
M4_NUT_AF, M4_NUT_T = 7.0, 3.2


def cyl(x, y, z0, h, d):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(h)


def tube(x, y, z0, h, od, id_):
    return cyl(x, y, z0, h, od).cut(cyl(x, y, z0 - 1, h + 2, id_))


def box(x0, y0, z0, x1, y1, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def m4_lock(solid, z):
    """vau ben -X cua o ong: dai oc M4 chim + lo vit day vao ong (khong phai khoan ong)."""
    r = SOCK_OD / 2
    solid = solid.union(box(-r - 7, -7, z - 7, -r + 2, 7, z + 7))
    solid = solid.cut(cq.Workplane("YZ", origin=(-r - 8, 0, 0)).center(0, z).circle(2.2).extrude(12))
    solid = solid.cut(box(-r - 4.5, -(M4_NUT_AF + 0.4) / 2, z - 4.3, -r - 4.5 + M4_NUT_T + 0.4, (M4_NUT_AF + 0.4) / 2, z + 8))  # khe dai oc mo phia tren
    return solid


# ============ KEP MIENG CHAU ============
XO = SOCK_OD / 2 + 4.0          # mat chan ngoai ap thanh ngoai chau
XI = XO + CLAMP_GAP             # mat chan trong
clamp = tube(0, 0, POLE_Z0 - 5, 60, SOCK_OD, SOCK_ID).union(cyl(0, 0, POLE_Z0 - 5, 5, SOCK_OD))
clamp = clamp.union(box(XO - 6, -15.6, POLE_Z0 - 5, XO, 15.6, 6))            # chan ngoai
clamp = clamp.union(box(XO - 6, -15.6, 0, XI + 6, 15.6, 6))                   # cau tren mieng chau
clamp = clamp.union(box(XI, -15.6, -26, XI + 6, 15.6, 6))                     # chan trong
clamp = clamp.cut(cyl(0, 0, POLE_Z0, 80, SOCK_ID))
clamp = clamp.cut(cq.Workplane("YZ", origin=(XI - 1, 0, 0)).center(0, -14).circle(2.2).extrude(10))       # vit M4 ep thanh chau
clamp = clamp.cut(cq.Workplane("YZ", origin=(XI + 2.6, 0, 0)).center(0, -14).rect(M4_NUT_AF + 0.4, 30).extrude(M4_NUT_T + 0.4))  # khe dai oc tha tu tren xuong
clamp = m4_lock(clamp, POLE_Z0 + 25)

# ============ DAU COT + TAM TREO Pi ============
z_arm = POLE_Z0 + PIPE_L                  # mat duoi tam = dinh ong
head = tube(0, 0, z_arm - SOCK_DEPTH, SOCK_DEPTH, SOCK_OD, SOCK_ID)
head = m4_lock(head, z_arm - SOCK_DEPTH / 2)
# Pi DUNG DOC duoi tay: dau cong USB/LAN (co khe cap camera) chia xuong; mat lon ap vach treo
PI_FACE_X = ARM_L - 45.0                  # mat vo Pi gan servo, cach truc pan 45 mm (da do va cham pan/tilt)
PI_T, PI_W = MC_H, MC_W                   # day 31 theo X, rong 59 theo Y, cao 94 theo Z
PX0 = PI_FACE_X - PI_T                    # mat vo Pi ap vach
WT = 5.0                                  # day vach
WX1 = PX0 - TF                            # mat truoc vach
WX0 = WX1 - WT
WY = PI_W / 2 + TF + 3.0
Z_PI_BOT = z_arm - MC_L - TF
plate = box(-SOCK_OD / 2, -18, z_arm, ARM_L + 22, 18, z_arm + ARM_T).edges("|Z").fillet(4)
plate = plate.union(box(WX0 - 6, -WY, z_arm, PI_FACE_X + 4, WY, z_arm + ARM_T).edges("|Z").fillet(4))
head = head.union(plate)
wall = box(WX0, -WY, Z_PI_BOT - 2.5, WX1, WY, z_arm + 0.1)
wall = wall.union(box(WX0 - 8, -WY, z_arm - 8, WX0 + 0.1, WY, z_arm + 0.1))            # gan goc vach-tam
for sy in (-1, 1):                                                                      # 2 moc do day vo Pi
    y0, y1 = sorted((sy * (PI_W / 2 + TF), sy * (PI_W / 2 - 5)))
    wall = wall.union(box(WX0, y0, Z_PI_BOT - 2.5, WX1 + 4.5, y1, Z_PI_BOT))
for z in (z_arm - 30, z_arm - 72):                                                      # ranh dinh vi 2 dai velcro (sau 1,5 mm, rong 22)
    for sy in (-1, 1):
        y0, y1 = sorted((sy * WY, sy * (WY - 1.5)))
        wall = wall.cut(box(WX0 - 1, y0, z - 11, WX1 + 1, y1, z + 11))
    wall = wall.cut(box(WX0 - 1, -WY - 1, z - 11, WX0 + 1.5, WY + 1, z + 11))
for z in (z_arm - 50,):                                                                 # khe thoat nhiet giua vach
    wall = wall.cut(box(WX0 - 1, -18, z - 12, WX1 + 1, 18, z + 12).edges("|X").fillet(4))
head = head.union(wall)
# hoc SG90 pan o dau tay: servo lon nguoc, tai ty len mat tam, truc chui xuong
PAN_X = ARM_L
body_cx = PAN_X + (SG_L / 2 - SG_SHAFT_FROM_END)
head = head.cut(box(body_cx - SG_L / 2 - SLOP, -SG_W / 2 - SLOP, z_arm - 1, body_cx + SG_L / 2 + SLOP, SG_W / 2 + SLOP, z_arm + ARM_T + 1))
for s in (-1, 1):   # lo tai dang ranh 1,8 x 3 (bu 27,5-28)
    head = head.cut(box(body_cx + s * SG_HOLE_SPACING / 2 - 0.9 - 0.3, -0.9, z_arm - 1, body_cx + s * SG_HOLE_SPACING / 2 + 0.9 + 0.3, 0.9, z_arm + ARM_T + 1))
for x in (40.0, ARM_L - 24):                                            # khe day rut kep day servo/USB-C
    head = head.cut(box(x - 1.5, 13, z_arm - 1, x + 1.5, 16, z_arm + ARM_T + 1))

# ============ KHUNG PAN ============
z_pan_top = z_arm + ARM_T - SG_HORN_FACE
PLATE_T = 3.0
Y_LUG = -24.0
pan = box(PAN_X - 16, Y_LUG - 2.5, z_pan_top - PLATE_T, PAN_X + 24, 6, z_pan_top).edges("|Z").fillet(3)
pan = pan.cut(box(PAN_X - 17, -3.2, z_pan_top - 1.6, PAN_X + 17, 3.2, z_pan_top + 1))      # ranh horn doi
pan = pan.cut(cyl(PAN_X, 0, z_pan_top - PLATE_T - 1, PLATE_T + 2, 7.5))
for dx in (-10, -6, 6, 10):
    pan = pan.cut(cyl(PAN_X + dx, 0, z_pan_top - PLATE_T - 1, PLATE_T + 2, 1.5))
TILT_Z = z_pan_top - PLATE_T - 10.5
WALL_Y0 = -1.5
pan = pan.union(box(PAN_X - 12, WALL_Y0, TILT_Z - 10, PAN_X + 21.5, WALL_Y0 + 3, z_pan_top - PLATE_T + 0.1))
tilt_cx = PAN_X + (SG_L / 2 - SG_SHAFT_FROM_END)
pan = pan.cut(box(tilt_cx - SG_L / 2 - SLOP, WALL_Y0 - 1, TILT_Z - SG_W / 2 - SLOP, tilt_cx + SG_L / 2 + SLOP, WALL_Y0 + 4, TILT_Z + SG_W / 2 + SLOP))
for s in (-1, 1):
    pan = pan.cut(box(tilt_cx + s * SG_HOLE_SPACING / 2 - 1.2, WALL_Y0 - 1, TILT_Z - 0.9, tilt_cx + s * SG_HOLE_SPACING / 2 + 1.2, WALL_Y0 + 4, TILT_Z + 0.9))
pan = pan.union(box(PAN_X - 7, Y_LUG - 2.5, TILT_Z - 7, PAN_X + 7, Y_LUG, z_pan_top - PLATE_T + 0.1))
pan = pan.cut(cq.Workplane("XZ").center(PAN_X, TILT_Z).circle(1.6).extrude(-60, both=True))

# ============ CANG TILT + GIA CAMERA ============
Y_HORN = WALL_Y0 + SG_HORN_FACE
ARM_A0, ARM_A1 = Y_HORN, Y_HORN + 3
ARM_B0, ARM_B1 = Y_LUG - 2.5 - 6.0, Y_LUG - 2.5 - 3.0
Z_CAM = TILT_Z - 24
yoke = box(PAN_X - 8, ARM_A0, Z_CAM, PAN_X + 8, ARM_A1, TILT_Z + 8)
yoke = yoke.union(box(PAN_X - 8, ARM_B0, Z_CAM, PAN_X + 8, ARM_B1, TILT_Z + 8))
yoke = yoke.union(box(PAN_X - 16, ARM_B0, Z_CAM - 3, PAN_X + 16, ARM_A1, Z_CAM))
yoke = yoke.edges("|Y and (<Z or >Z)").fillet(1.5)
yoke = yoke.cut(box(PAN_X - 3.2, ARM_A0 - 1, TILT_Z - 17, PAN_X + 3.2, ARM_A0 + 1.6, TILT_Z + 17))
yoke = yoke.cut(cq.Workplane("XZ").center(PAN_X, TILT_Z).circle(3.75).extrude(10, both=True).translate((0, ARM_A1, 0)))
for dz in (-10, -6, 6, 10):
    yoke = yoke.cut(cq.Workplane("XZ").center(PAN_X, TILT_Z + dz).circle(0.75).extrude(10, both=True).translate((0, ARM_A0, 0)))
yoke = yoke.cut(cq.Workplane("XZ").center(PAN_X, TILT_Z).circle(1.65).extrude(10, both=True).translate((0, (ARM_B0 + ARM_B1) / 2, 0)))
# camera xoay: mep tren huong +X, o cap huong -X (ve phia Pi); ong kinh nam dung truc pan
cam_cy = (ARM_B0 + ARM_A1) / 2
cam_cx = PAN_X - (CAM_H / 2 - CAM_LENS_FROM_TOP)
yoke = yoke.cut(box(PAN_X - CAM_LENS_BOX / 2, cam_cy - CAM_LENS_BOX / 2, Z_CAM - 5, PAN_X + CAM_LENS_BOX / 2, cam_cy + CAM_LENS_BOX / 2, Z_CAM + 1))
cxh, cyh = CAM_HOLES
for hx in (cam_cx + CAM_H / 2 - 2, cam_cx + CAM_H / 2 - 2 - cyh):
    for sy in (-1, 1):
        yoke = yoke.cut(cyl(hx, cam_cy + sy * cxh / 2, Z_CAM - 5, 6, 2.2))

# ============ XUAT ============
def ex(shape, name, tol=0.05):
    cq.exporters.export(shape, name, tolerance=tol, angularTolerance=0.2)


ex(clamp.translate((0, 0, -(POLE_Z0 - 5))), "c_kep_mieng_chau.stl")    # in dung nhu khi lap; bat support chi duoi chan trong
ex(head.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, z_arm + ARM_T)), "c_dau_cot_tay.stl")  # in up: mat tren tam (phang) xuong ban
ex(pan.rotate((0, 0, 0), (1, 0, 0), 180), "c_khung_pan.stl")
ex(yoke, "c_noi_tilt_camera.stl")
ex(clamp, "c_kep_lap.stl", 0.2)
ex(cyl(0, 0, POLE_Z0, PIPE_L, PIPE_OD).cut(cyl(0, 0, POLE_Z0 - 1, PIPE_L + 2, PIPE_OD - 3.4)), "c_ong_lap.stl", 0.2)
ex(head, "c_dau_lap.stl", 0.1)
ex(pan, "c_pan_lap.stl", 0.1)
ex(yoke, "c_tilt_lap.stl", 0.1)


def servo(face_pt, axis):
    body = box(-SG_L / 2, -SG_W / 2, -(SG_BODY_H - SG_ABOVE_TAB), SG_L / 2, SG_W / 2, SG_ABOVE_TAB)
    body = body.union(box(-SG_TAB_SPAN / 2, -SG_W / 2, -SG_TAB_T, SG_TAB_SPAN / 2, SG_W / 2, 0))
    body = body.union(cyl(-(SG_L / 2 - SG_SHAFT_FROM_END), 0, SG_ABOVE_TAB, 4.0, 11.8))
    body = body.union(cyl(-(SG_L / 2 - SG_SHAFT_FROM_END), 0, SG_ABOVE_TAB, SG_HORN_FACE - SG_ABOVE_TAB - 1.5, 4.8))
    body = body.union(box(-(SG_L / 2 - SG_SHAFT_FROM_END) - 17, -3, SG_HORN_FACE - 1.5, -(SG_L / 2 - SG_SHAFT_FROM_END) + 17, 3, SG_HORN_FACE))
    body = body.translate((SG_L / 2 - SG_SHAFT_FROM_END, 0, 0))
    body = body.rotate((0, 0, 0), (1, 0, 0), 180) if axis == "-Z" else body.rotate((0, 0, 0), (1, 0, 0), -90)
    return body.translate(face_pt)


ex(servo((PAN_X, 0, z_arm + ARM_T), "-Z"), "m_servo_pan.stl", 0.2)
ex(servo((PAN_X, WALL_Y0, TILT_Z), "+Y"), "m_servo_tilt.stl", 0.2)
pi = box(PX0, -PI_W / 2, Z_PI_BOT, PI_FACE_X, PI_W / 2, z_arm - TF).edges("|Z").fillet(3)
pi = pi.union(box(PX0 + 8, 8, Z_PI_BOT - 20, PX0 + 22, 22, Z_PI_BOT))                    # USB Wi-Fi cam xuong
ex(pi, "m_pi4.stl", 0.2)
cam = box(cam_cx - CAM_H / 2, cam_cy - CAM_W / 2, Z_CAM, cam_cx + CAM_H / 2, cam_cy + CAM_W / 2, Z_CAM + 1.0)
cam = cam.union(box(PAN_X - 4.25, cam_cy - 4.25, Z_CAM - 4.5, PAN_X + 4.25, cam_cy + 4.25, Z_CAM))
ex(cam, "m_camera.stl", 0.2)
# cap ribbon 15 cm (minh hoa): tu khe cap tren vo Pi (gan canh +X) -> o cap camera
slot = (PX0 + PI_T / 2, 0, Z_PI_BOT)
cam_conn = (cam_cx - CAM_H / 2, cam_cy, Z_CAM + 1)
print(f"Dinh ong {z_arm:.0f} mm tren mieng chau; day vo Pi (dau USB) {Z_PI_BOT:.0f}; vach X {WX0:.0f}..{WX1:.0f}; camera {Z_CAM:.0f} mm; truc pan X={PAN_X}")
print(f"TILT_Z={TILT_Z:.1f} z_pan_top={z_pan_top:.1f} Y_HORN={Y_HORN:.1f} cam_cx={cam_cx:.1f} cam_cy={cam_cy:.1f}")
dx, dz = cam_conn[0] - slot[0], slot[2] - cam_conn[2]
print(f"Ribbon: khe vo ({slot[0]:.0f}, {slot[2]:.0f}) -> o camera ({cam_conn[0]:.0f}, {cam_conn[2]:.0f}); thang ~{(dx*dx+dz*dz)**0.5:.0f} mm")
