"""M1 - Chuan bi va chia du lieu cho 2 tang AI (khong ro ri giua cac tap).

    python ai/training/prepare_data.py

Doc:
  20_Step2_DuLieu/data/plantdoc_filter/plantdoc_filter.csv   (chi decision = keep; anh o plantdoc_repo/files)
  20_Step2_DuLieu/data/external/external_manifest.csv        (chi quyet_dinh = giu)
  20_Step2_DuLieu/data/plantdoc_det_repo/files               (PlantDoc ban co khung -> tang 1)
  20_Step2_DuLieu/ketqua/m0_anh_da_dung_phai_vao_test.csv    (40 anh M0 bat buoc vao test)
Ghi:
  ai/training/data_manifest.csv                 1 dong / anh: nguon, cay, bo_phan, nhan, split, nhom chia, md5, dhash, ...
  20_Step2_DuLieu/ketqua/m1_data_stats.csv     so anh theo tang x cay x bo_phan x split x nhan
  20_Step2_DuLieu/ketqua/m1_kiemtra_trung.csv  kiem tra 0 anh trung xuyen tap (md5, dHash <= 4)

Cach chia:
  1. Noi cac anh thanh "cum" neu: cung nhom, cung nhom_trung, cung md5, hoac dHash lech <= 4 bit
     (xuyen moi nguon). Hai anh deu nen giay (tomato_village, ot_cay) thi KHONG noi bang dHash vi
     dHash bat nham nen giay (DATASETS.md); chi noi bang md5.
  2. Ca cum vao cung 1 tap. Cum co anh bat buoc test (test goc, val goc ca chua Mendeley, 40 anh M0)
     -> test. Cum co anh val goc (Tomato-Village) -> val. Con lai chia ngau nhien (seed co dinh)
     theo ti le cua nguon, dem theo so anh de sat ti le.
  3. Anh test cua nguon nen giay -> test_lab, con lai -> test_field (cot split2, dung cho tang 2).

3 kho moi them 25/11 (ca chua vuon Pakistan, ca chua lab Dhaka, ot ruong An Do) CO Y KHONG dua vao day: dua vao se chia
lai toan bo du lieu cu va lam mat hieu luc so lieu Step 3-4. Chung duoc tao lai bang `make data-moi` (sau `make data`):
ai/training/ung_vien_step3.py moi / cat-moi / tao-v5, kiem zip theo 20_Step2_DuLieu/kho_moi_zip_md5.csv, loai anh trung du
lieu cu (dHash <= 4), chia 40/20/40 co dinh theo thu tu. Ro ri "cung la khac goc" cua cach chia nay: kiem_ro_ri.py.
"""
import csv
import hashlib
import random
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "20_Step2_DuLieu" / "data"
KQ = ROOT / "20_Step2_DuLieu" / "ketqua"
OUT_MANIFEST = ROOT / "90_Code" / "ml" / "data_manifest.csv"
HASH_CACHE = ROOT / ".build" / "m1_hash_cache.csv"
SEED = 20261123
HAM = 4
PAPER = {"tomato_village", "ot_cay_bangladesh_la"}          # nen giay -> chi md5, test -> test_lab
# Lan 2 (23/11): them "gan giong" theo dac trung CNN (near_dup_embed.py) vi dHash bo sot anh chup lai cung canh
# (qua dua leo test-train lech dHash 10-12 bit nhung cung 1 dong qua). Nguong chon bang mat tren anh mau:
# >= 0,88 hau het la cung vat; 739/739 cap PlantDoc phan loai <-> co khung (cung anh) deu >= 0,93.
# Khong ap cho anh nen giay (la khac nhau van rat giong). Dua leo nha kinh: ca tan la duoi den vang,
# anh nao cung giong -> nguong 0,93 (da co nhom theo video).
SUA_NHAN = ROOT / "20_Step2_DuLieu" / "nhan_sua_tay_cachua.csv"   # lan 3 (24/11): la "khoe" co dom chich hut -> benh
EMB_FILE = ROOT / ".build" / "m1_embed.npz"
EMB_COS = 0.88
EMB_COS_NGUON = {"dualeo_mendeley_vuon": 0.93, "dualeo_sultana_qua": 0.90}   # qua: 0,88 gop chuoi ca lop qua khoe
# ti le (train, val, test) cho nguon chia ngau nhien; None = theo split goc
RATIO = {
    "plantdoc": (0.85, 0.15, 0.0),           # train goc -> train/val; test goc -> test
    "plantdoc_det": (0.85, 0.15, 0.0),
    "cachua_mendeley_thucte": (0.85, 0.15, 0.0),  # train goc -> train/val; val goc -> test
    "tomato_village": (0.70, 0.15, 0.15),   # chia lai theo nhom (split goc lech: benh chi o test)
    "dualeo_mendeley_vuon": (0.70, 0.15, 0.15),
    "dualeo_sultana_la": (0.70, 0.15, 0.15),
    "dualeo_sultana_qua": (0.70, 0.15, 0.15),
    "ot_cay_bangladesh_la": (0.70, 0.15, 0.15),
}
BAD = re.compile(r'[?:*"<>|]')


def safe_name(name):  # giong fetch_plantdoc.py
    return BAD.sub("_", name)


def dhash(path):
    im = Image.open(path)
    im.draft("L", (128, 128))  # JPEG: giai ma nho cho nhanh
    g = np.asarray(im.convert("L").resize((9, 8), Image.LANCZOS), dtype=np.int16)
    bits = (g[:, :-1] > g[:, 1:]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2), im.size


def load_rows():
    rows = []
    # --- PlantDoc ban phan loai (tang 2)
    pd_dir = DATA / "plantdoc_repo" / "files"
    with open(DATA / "plantdoc_filter" / "plantdoc_filter.csv", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if r["decision"] != "keep":
                continue
            rows.append(dict(
                nguon="plantdoc", file=str(Path("plantdoc_repo/files", r["split"], r["plantdoc_class"], safe_name(r["file"]))),
                cay="ca_chua" if r["crop"] == "tomato" else "ot", cay_goc="ca_chua" if r["crop"] == "tomato" else "ot_chuong",
                bo_phan="la", nhan="khoe" if r["binary_label"] == "healthy" else "benh", lop_goc=r["plantdoc_class"],
                split_goc=r["split"], nhom="", nhom_trung="", tang1=0, tang2=1, khung=""))
    # --- 4 tap ngoai (tang 2; ca chua Mendeley co khung -> them tang 1)
    with open(DATA / "external" / "external_manifest.csv", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if r["quyet_dinh"] != "giu":
                continue
            khung = ""
            if r["dataset"] == "cachua_mendeley_thucte":
                p = Path(r["file"])
                lab = Path("external", p.parts[0], "labels", p.parts[2], p.stem + ".txt")
                if (DATA / lab).exists():
                    khung = str(lab)
            rows.append(dict(
                nguon=r["dataset"], file=str(Path("external", r["file"])),
                cay="ot" if r["cay"] == "ot_cay" else r["cay"], cay_goc=r["cay"], bo_phan=r["bo_phan"], nhan=r["nhan"],
                lop_goc=r["lop_goc"], split_goc=r["split_goc"], nhom=r["nhom"],
                nhom_trung=r["nhom_trung"].replace(".0", "") if r["nhom_trung"] else "",
                tang1=1 if khung else 0, tang2=1, khung=khung))
    # --- PlantDoc ban co khung (chi tang 1)
    # khung lay tu train_labels.csv / test_labels.csv (ten file khop tot hon file .xml)
    det = DATA / "plantdoc_det_repo" / "files"
    for sp in ("TRAIN", "TEST"):
        lab = det / f"{sp.lower()}_labels.csv"
        seen = {}
        with open(lab, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                seen.setdefault(r["filename"], set()).add(r["class"])
        for fn in sorted(seen):
            f = det / sp / safe_name(fn)
            if not f.exists():
                print(f"  bo anh PlantDoc co khung khong co file: {sp}/{fn}")
                continue
            rows.append(dict(
                nguon="plantdoc_det", file=str(f.relative_to(DATA)), cay="", cay_goc="", bo_phan="la", nhan="",
                lop_goc=";".join(sorted(seen[fn])), split_goc=sp.lower(), nhom="", nhom_trung="", tang1=1, tang2=0,
                khung=f"{str(lab.relative_to(DATA))}#{fn}"))
    for i, r in enumerate(rows):
        r["id"] = i
        r["file"] = r["file"].replace("\\", "/")
        r["khung"] = r["khung"].replace("\\", "/")
    return rows


def add_hashes(rows):
    cache = {}
    if HASH_CACHE.exists():
        with open(HASH_CACHE, encoding="utf-8") as fh:
            cache = {r["file"]: r for r in csv.DictReader(fh)}
    miss = 0
    t0 = time.time()
    for k, r in enumerate(rows):
        c = cache.get(r["file"])
        if c is None:
            path = DATA / r["file"]
            md5 = hashlib.md5(path.read_bytes()).hexdigest()
            dh, (w, h) = dhash(path)
            c = dict(file=r["file"], md5=md5, dhash=f"{dh:016x}", w=w, h=h)
            cache[r["file"]] = c
            miss += 1
            if miss % 500 == 0:
                print(f"  hash {miss} anh moi ({time.time() - t0:.0f} s)")
        r["md5"], r["dhash"] = c["md5"], c["dhash"]
    HASH_CACHE.parent.mkdir(exist_ok=True)
    with open(HASH_CACHE, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "md5", "dhash", "w", "h"])
        w.writeheader()
        w.writerows(cache.values())
    print(f"hash: {len(rows)} anh, {miss} tinh moi, {time.time() - t0:.0f} s")


def emb_pairs(rows):
    """Cap (i, j, cos) co dac trung CNN giong >= nguong (bo anh nen giay). Can .build/m1_embed.npz."""
    if not EMB_FILE.exists():
        raise SystemExit(f"Thieu {EMB_FILE} -> chay: .venv/Scripts/python.exe ai/training/near_dup_embed.py")
    z = np.load(EMB_FILE)
    idx = {f: k for k, f in enumerate(z["files"].tolist())}
    miss = [r["file"] for r in rows if r["file"] not in idx]
    if miss:
        raise SystemExit(f"{len(miss)} anh chua co dac trung (vd {miss[:2]}) -> chay lai near_dup_embed.py")
    V = z["vec"][[idx[r["file"]] for r in rows]].astype(np.float32)
    V -= V.mean(0)                                  # bo thanh phan chung ("anh la cay") truoc khi so
    V /= np.linalg.norm(V, axis=1, keepdims=True) + 1e-9
    th = np.array([0.0 if r["nguon"] in PAPER else EMB_COS_NGUON.get(r["nguon"], EMB_COS) for r in rows])
    pairs = []
    for s in range(0, len(V), 1024):
        S = V[s:s + 1024] @ V.T
        ii, jj = np.nonzero(S >= 0.85)
        for i, j in zip(ii + s, jj):
            if i < j and th[i] and th[j] and S[i - s, j] >= max(th[i], th[j]):
                pairs.append((int(i), int(j), float(S[i - s, j])))
    return pairs


def near_pairs(rows):
    """Moi cap (i, j) co dHash lech <= HAM, bo cap ma ca 2 deu nen giay."""
    h = np.array([int(r["dhash"], 16) for r in rows], dtype=np.uint64)
    paper = np.array([r["nguon"] in PAPER for r in rows])
    pairs = []
    for s in range(0, len(h), 512):
        d = np.bitwise_count(h[s:s + 512, None] ^ h[None, :])
        ii, jj = np.nonzero(d <= HAM)
        for i, j in zip(ii + s, jj):
            if i < j and not (paper[i] and paper[j]):
                pairs.append((int(i), int(j), int(d[i - s, j])))
    return pairs


class DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def main():
    t0 = time.time()
    rows = load_rows()
    miss = [r["file"] for r in rows if not (DATA / r["file"]).exists()]
    assert not miss, f"{len(miss)} file khong thay, vd {miss[:3]} -> chay fetch_plantdoc.py truoc"
    print(f"{len(rows)} anh: " + ", ".join(f"{k} {v}" for k, v in Counter(r['nguon'] for r in rows).items()))
    add_hashes(rows)

    # 1. noi cum
    dsu = DSU(len(rows))
    keys = defaultdict(list)
    for r in rows:
        keys["md5:" + r["md5"]].append(r["id"])
        if r["nhom"]:
            keys[f"nhom:{r['nguon']}:{r['nhom']}"].append(r["id"])
        if r["nhom_trung"]:
            keys["nt:" + r["nhom_trung"]].append(r["id"])
    for ids in keys.values():
        for i in ids[1:]:
            dsu.union(ids[0], i)
    pairs = near_pairs(rows)
    for i, j, _ in pairs:
        dsu.union(i, j)
    epairs = emb_pairs(rows)
    for i, j, _ in epairs:
        dsu.union(i, j)
    print(f"cap gan giong theo CNN (cos >= {EMB_COS}, nha kinh {EMB_COS_NGUON}): {len(epairs)}")
    comp = defaultdict(list)
    for r in rows:
        comp[dsu.find(r["id"])].append(r["id"])
    sizes = sorted((len(v) for v in comp.values()), reverse=True)
    print(f"cum: {len(comp)}, lon nhat {sizes[:5]}, cap dHash<= {HAM}: {len(pairs)}")

    # 2. chia
    m0 = set()
    with open(KQ / "m0_anh_da_dung_phai_vao_test.csv", encoding="utf-8-sig") as fh:
        m0 = {"external/" + r["file_manifest"] for r in csv.DictReader(fh)}

    def forced(r):
        if r["file"] in m0:
            return "test"
        if r["nguon"] == "tomato_village":
            # Lan 2 (23/11): KHONG giu split goc. Split goc cua Tomato-Village de toan bo la benh o test,
            # train chi co la khoe -> mo hinh hoc meo "nen giay = khoe" (test_lab recall benh 0,37).
            # Chia lai theo nhom 70/15/15 cho ca 2 nhan.
            return ""
        if r["split_goc"] == "test":
            return "test"
        if r["nguon"] == "cachua_mendeley_thucte" and r["split_goc"] == "val":
            return "test"
        return ""

    split_of = {}
    free = defaultdict(list)  # (nguon, nhan) -> [root]
    for root, ids in comp.items():
        f = {forced(rows[i]) for i in ids} - {""}
        if f:
            split_of[root] = "test" if "test" in f else ("val" if "val" in f else "train")
        else:
            r0 = rows[min(ids)]
            free[(r0["nguon"], r0["nhan"])].append(root)
    rng = random.Random(SEED)
    for (nguon, _), roots in sorted(free.items()):
        roots.sort()
        rng.shuffle(roots)
        tr, va, te = RATIO[nguon]
        total = sum(len(comp[x]) for x in roots)
        n_te, n_va = 0, 0
        for x in roots:
            n = len(comp[x])
            if n > 0.5 * max(te, va) * total:   # cum qua lon (vd 1 dong qua chup 60 lan) -> train, de val/test khong lech
                split_of[x] = "train"
            elif n_te + n / 2 <= te * total:
                split_of[x], n_te = "test", n_te + n
            elif n_va + n / 2 <= va * total:
                split_of[x], n_va = "val", n_va + n
            else:
                split_of[x] = "train"
    for root, ids in comp.items():
        for i in ids:
            r = rows[i]
            r["cum"] = root
            r["split"] = split_of[root]
            r["split2"] = ("test_lab" if r["nguon"] in PAPER else "test_field") if r["split"] == "test" else r["split"]
            r["m0"] = int(r["file"] in m0)

    # 2b. Sua nhan SAU khi chia (24/11, nguoi dung duyet): tap va cum giu nguyen, chi doi nhan -> so sanh truoc/sau
    # tren dung cac anh cu. Nguon: SUA_NHAN (tao bang sua_nhan_cachua.py), cot file/nhan_cu/nhan_moi/cach.
    n_sua = 0
    sua = {}
    if SUA_NHAN.exists():
        with open(SUA_NHAN, encoding="utf-8") as fh:
            sua = {r["file"]: r for r in csv.DictReader(fh)}
    con = set(sua)
    for r in rows:
        r["nhan_goc"], r["sua_nhan"] = r["nhan"], ""
        s = sua.get(r["file"])
        if s:
            assert r["nhan"] == s["nhan_cu"], f"{r['file']}: nhan hien tai {r['nhan']} != nhan_cu {s['nhan_cu']}"
            r["nhan"], r["sua_nhan"] = s["nhan_moi"], s["cach"]
            n_sua += 1
            con.discard(r["file"])
    assert not con, f"{len(con)} file trong {SUA_NHAN.name} khong co trong du lieu, vd {sorted(con)[:3]}"
    if sua:
        print(f"doi nhan {n_sua} anh theo {SUA_NHAN.name}: {dict(Counter(s['cach'] for s in sua.values()))}")

    # 3. kiem tra
    checks = []
    md5_split = defaultdict(set)
    for r in rows:
        md5_split[r["md5"]].add(r["split"])
    checks.append(("md5 giong nhau nam o 2 tap khac nhau", sum(len(s) > 1 for s in md5_split.values())))
    checks.append((f"cap dHash <= {HAM} (tru cap nen giay) o 2 tap khac nhau",
                   sum(rows[i]["split"] != rows[j]["split"] for i, j, _ in pairs)))
    checks.append((f"cap gan giong CNN (cos >= {EMB_COS}) o 2 tap khac nhau",
                   sum(rows[i]["split"] != rows[j]["split"] for i, j, _ in epairs)))
    for col in ("nhom", "nhom_trung"):
        g = defaultdict(set)
        for r in rows:
            if r[col]:
                g[(r["nguon"] if col == "nhom" else "", r[col])].add(r["split"])
        checks.append((f"{col} bi tach sang 2 tap", sum(len(s) > 1 for s in g.values())))
    checks.append(("anh M0 nam trong test (can = 40)", sum(r["m0"] and r["split"] == "test" for r in rows)))
    checks.append(("anh M0 nam ngoai test", sum(r["m0"] and r["split"] != "test" for r in rows)))
    lbl = sum(len({rows[i]["nhan"] for i in (i, j) if rows[i]["tang2"]}) > 1 for i, j, _ in pairs)
    checks.append(("cap dHash <= 4 khac nhan khoe/benh (de doc lai)", lbl))
    checks.append(("cap dHash <= 4 giua 2 nguon khac nhau", sum(rows[i]["nguon"] != rows[j]["nguon"] for i, j, _ in pairs)))
    checks.append(("cap gan giong CNN (tong, de doi chieu)", len(epairs)))
    checks.append(("cap gan giong CNN khac nhan khoe/benh (de doc lai)",
                   sum(rows[i]["tang2"] and rows[j]["tang2"] and rows[i]["nhan"] != rows[j]["nhan"] for i, j, _ in epairs)))
    checks.append(("cum lon nhat (so anh)", sizes[0]))
    checks.append(("anh doi nhan sau khi chia (nhan_sua_tay_cachua.csv)", n_sua))
    must0 = [c for c in checks if "2 tap khac nhau" in c[0] or "bi tach" in c[0] or "ngoai test" in c[0]]
    ok = all(v == 0 for _, v in must0) and dict(checks)["anh M0 nam trong test (can = 40)"] == 40
    with open(KQ / "m1_kiemtra_trung.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["kiem_tra", "so_luong"])
        w.writerows(checks)
        w.writerow(["KET LUAN", "DAT" if ok else "KHONG DAT"])
    for c in checks:
        print(f"  {c[0]}: {c[1]}")

    # 4. ghi
    cols = ["id", "nguon", "file", "cay", "cay_goc", "bo_phan", "nhan", "lop_goc", "split_goc", "split", "split2",
            "tang1", "tang2", "khung", "nhom", "nhom_trung", "cum", "m0", "md5", "dhash", "nhan_goc", "sua_nhan"]
    with open(OUT_MANIFEST, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    stats = Counter()
    for r in rows:
        if r["tang1"]:
            stats[("tang1_la", r["nguon"], "", "", r["split"], "la")] += 1
        if r["tang2"]:
            stats[("tang2", r["nguon"], r["cay"], r["bo_phan"], r["split2"], r["nhan"])] += 1
    with open(KQ / "m1_data_stats.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["tang", "nguon", "cay", "bo_phan", "split", "nhan", "so_anh"])
        for k in sorted(stats):
            w.writerow([*k, stats[k]])
    print(f"\nKET LUAN: {'DAT' if ok else 'KHONG DAT'} - {len(rows)} anh, {time.time() - t0:.0f} s")
    summ = Counter()
    for r in rows:
        if r["tang2"]:
            summ[(f"{r['cay']}_{r['bo_phan']}", r["split2"], r["nhan"])] += 1
    for k in sorted(summ):
        print("  tang2", *k, summ[k])
    print("  tang1", dict(Counter(r["split"] for r in rows if r["tang1"])))
    if not ok:
        raise SystemExit("KHONG DAT kiem tra trung - xem m1_kiemtra_trung.csv")


if __name__ == "__main__":
    main()
