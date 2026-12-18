"""Nem chem chan ngoai kep mieng chau (c_kep_mieng_chau.stl) de cot dung thang.

Chau thuc te thuon vao phia duoi, nen khi siet vit M4 day chan ngoai kep ap theo thanh chau va cot nga ra ngoai.
Nguoi dung do 17/12: giu cot thang dung, khe giua day chan ngoai va thanh chau = 12 mm.
Nem: day NEM_DAY o day, mong dan con NEM_DINH o tren (duoi go vien mieng chau); co 1 go nho moc duoi day chan ngoai
de nem khong truot len. Dan vao mat trong chan ngoai bang bang keo xop 2 mat.
    python nem_kep.py -> n_nem_kep.stl (in nam nghieng, mat 31 mm up xuong ban, khong can support)
Toa do giong cot_treo_pi.py (Z = 0 o mieng chau).
"""
import cadquery as cq

SOCK_OD = 21.4 + 0.5 + 9.0
XO = SOCK_OD / 2 + 4.0          # mat trong chan ngoai kep
Z_DAY = -45.0                   # day chan ngoai kep (POLE_Z0 - 5)
NEM_DAY, NEM_DINH = 12.0, 2.0   # do day nem o day / o dinh (mm)
Z_DINH = -8.0                   # dinh nem, chua cho go vien mieng chau
RONG = 31.2                     # bang be rong chan kep
GO_T, GO_L = 2.0, 5.0           # go moc duoi day chan kep: day 2, lui vao 5

nem = (cq.Workplane("XZ")
       .polyline([(XO - GO_L, Z_DAY - GO_T), (XO + NEM_DAY, Z_DAY - GO_T), (XO + NEM_DAY, Z_DAY),
                  (XO + NEM_DINH, Z_DINH), (XO, Z_DINH), (XO, Z_DAY), (XO - GO_L, Z_DAY)]).close()
       .extrude(RONG / 2, both=True))

if __name__ == "__main__":
    cq.exporters.export(nem.translate((0, RONG / 2, 0)).rotate((0, 0, 0), (1, 0, 0), 90), "n_nem_kep.stl", tolerance=0.05, angularTolerance=0.2)
    cq.exporters.export(nem, "n_nem_lap.stl", tolerance=0.1, angularTolerance=0.2)
    bb = nem.val().BoundingBox()
    print(f"nem X {bb.xmin:.1f}..{bb.xmax:.1f}, Y +-{bb.ymax:.1f}, Z {bb.zmin:.0f}..{bb.zmax:.0f}")
