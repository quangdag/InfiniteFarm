"""Dung ca cum cot treo + hop ha ap (co mang jack DC), kiem va cham, xuat STL tung mau cho trang xem 3D."""
import json, sys
sys.path.insert(0, ".")  # chay tu thu muc 06_CotTreo_PanTilt: python xem3d/lap3d.py xem3d
import cadquery as cq
src = open("cot_treo_pi.py", encoding="utf-8").read().replace("\ndef ex(shape, name, tol=0.05):\n    cq.exporters.export(shape, name, tolerance=tol, angularTolerance=0.2)", "\ndef ex(*a, **k):\n    pass")
g = {}; exec(src, g)
import hop_ha_ap as h
OUT = sys.argv[1]
box, cyl = g["box"], g["cyl"]
Z = g["z_arm"] + g["ARM_T"]
def vol(a, b):
    try: return round(a.intersect(b).val().Volume(), 2)
    except Exception: return 0.0
ong = cyl(0, 0, g["POLE_Z0"], g["PIPE_L"], g["PIPE_OD"]).cut(cyl(0, 0, g["POLE_Z0"] - 1, g["PIPE_L"] + 2, g["PIPE_OD"] - 3.4))
hha, nha = h.hop.translate((0, 0, Z)), h.nap.translate((0, 0, Z))
# module LM2596 minh hoa: PCB 44 x 21 + cuon cam + 2 tu
mx0 = h.X0 + h.WALL + 1.5; mz = Z + h.FLOOR + 1.5
mod = box(mx0, -10.5, mz, mx0 + 44, 10.5, mz + 1.6)
mod = mod.union(box(mx0 + 15, -6, mz + 1.6, mx0 + 27, 6, mz + 9)).union(cyl(mx0 + 6, 4, mz + 1.6, 12, 8)).union(cyl(mx0 + 38, -4, mz + 1.6, 12, 8))
# jack DC cai co domino (minh hoa) nam trong mang
jx0 = h.X0 - h.JACK_L + 1; jz = Z + h.CR_FLOOR
jack = box(jx0, -7.2, jz, jx0 + 33, 7.2, jz + 11.5).union(
    cq.Workplane("YZ", origin=(jx0 - 0.5, 0, 0)).center(0, jz + 5.75).circle(4).extrude(1))
# chau: vo non cut, mieng D200, cao 280, day D150
chau = cq.Workplane("XZ").polyline([(75, -280), (100, 0), (97, 0), (72.5, -277), (0, -277), (0, -280)]).close().revolve(360, (0, 0, 0), (0, 1, 0))
chau = chau.translate((g["ARM_L"], 0, 0))
parts = {
    "chau": (chau, "#b5652d"), "ong": (ong, "#e8e8e2"), "kep_chau": (g["clamp"], "#f4f1e8"), "dau_cot_tay": (g["head"], "#f4f1e8"),
    "khung_pan": (g["pan"], "#ffb648"), "cang_tilt": (g["yoke"], "#3ccf7a"), "servo_pan": (g["servo"]((g["PAN_X"], 0, Z), "-Z"), "#8ec5ff"),
    "servo_tilt": (g["servo"]((g["PAN_X"], g["WALL_Y0"], g["TILT_Z"]), "+Y"), "#8ec5ff"), "pi4": (g["pi"], "#5f8f6f"), "camera": (g["cam"], "#2f7a3e"),
    "hop_ha_ap": (hha, "#d9534f"), "nap_ha_ap": (nha, "#e57373"), "mach_lm2596": (mod, "#1f5fbf"),
    "jack_dc": (jack, "#333333"),
}
kiem = {
    "hop ha ap (ca mang jack) x dau cot": vol(hha, g["head"]), "hop ha ap x servo pan": vol(hha, parts["servo_pan"][0]),
    "jack x hop": vol(jack, hha), "jack x nap": vol(jack, nha),
}
for k, v in kiem.items():
    print(f"{k}: {v}")
import base64, os, tempfile
man = []
with tempfile.TemporaryDirectory() as tmp:   # trang artifact khong phuc vu .stl -> goi het vao model.json (base64)
    for ten, (s, mau) in parts.items():
        f = os.path.join(tmp, ten + ".stl")
        cq.exporters.export(s, f, tolerance=0.25, angularTolerance=0.4)
        man.append({"ten": ten, "mau": mau, "stl": base64.b64encode(open(f, "rb").read()).decode()})
json.dump(man, open(f"{OUT}/model.json", "w"), separators=(",", ":"))
print("da xuat", len(man), "phan")
