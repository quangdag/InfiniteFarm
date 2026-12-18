"""Tai anh PlantDoc tu GitHub ma khong can 'git checkout'.

Vi sao: ~30 file PlantDoc co dau '?' trong ten, Windows khong tao duoc -> git checkout bao loi
va khong ghi file nao. Script nay clone khong checkout (chi tai cay thu muc), tai cac blob can
dung trong 1 lan, roi tu ghi ra o dia voi ten da doi ky tu cam (? : * " < > |) thanh '_'.

    python ai/training/fetch_plantdoc.py            # ca 2 repo
Ket qua:
    20_Step2_DuLieu/data/plantdoc_repo/files/{train,test}/<lop>/<ten>      (ban phan loai, ca chua + ot chuong)
    20_Step2_DuLieu/data/plantdoc_det_repo/files/...                         (ban co khung, moi loai)
Ham safe_name() duoc prepare_data.py dung lai de tim file theo ten trong plantdoc_filter.csv.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "20_Step2_DuLieu" / "data"
REPOS = [
    # (url, thu muc, regex duong dan can lay)
    ("https://github.com/pratikkayal/PlantDoc-Dataset.git", "plantdoc_repo",
     r"^(train|test)/(Tomato|Bell_pepper)[^/]*/[^/]+$"),
    ("https://github.com/pratikkayal/PlantDoc-Object-Detection-Dataset.git", "plantdoc_det_repo",
     r"^(TRAIN|TEST)/[^/]+$|^[^/]+\.csv$"),
]
BAD = re.compile(r'[?:*"<>|]')


def safe_name(name: str) -> str:
    return BAD.sub("_", name)


def git(repo: Path, *args, inp=None):
    return subprocess.run(["git", "-C", str(repo), *args], input=inp, capture_output=True, check=True).stdout


def fetch(url: str, folder: str, pattern: str):
    repo = DATA / folder
    if not (repo / ".git").exists():
        print(f"clone {url} -> {repo}")
        subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none", "--no-checkout", url, str(repo)], check=True)
    rx = re.compile(pattern)
    items = []  # (oid, path)
    for line in git(repo, "ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if not line:
            continue
        meta, path = line.split(b"\t", 1)
        mode, typ, oid = meta.split()
        path = path.decode("utf-8")
        if typ == b"blob" and rx.search(path):
            items.append((oid.decode(), path))
    out_root = repo / "files"
    todo = [(o, p) for o, p in items if not (out_root / safe_name(p)).exists()]
    print(f"{folder}: {len(items)} file khop, can ghi {len(todo)}")
    if not todo:
        return
    # Tai tat ca blob con thieu trong 1 lan (cach git tu lam voi partial clone)
    missing = git(repo, "cat-file", "--batch-check=%(objectname)", "--batch-all-objects")  # da co
    have = set(missing.decode().split())
    need = sorted({o for o, _ in todo if o not in have})
    if need:
        print(f"  tai {len(need)} blob ...")
        subprocess.run(["git", "-C", str(repo), "-c", "fetch.negotiationAlgorithm=noop", "fetch", "origin",
                        "--no-tags", "--no-write-fetch-head", "--recurse-submodules=no", "--filter=blob:none",
                        "--stdin"], input="\n".join(need).encode(), check=True)
    # Ghi file bang cat-file --batch (1 tien trinh cho tat ca)
    p = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    renamed = 0
    for oid, path in todo:
        p.stdin.write((oid + "\n").encode())
        p.stdin.flush()
        header = p.stdout.readline().split()
        size = int(header[2])
        data = p.stdout.read(size)
        p.stdout.read(1)  # dau xuong dong sau noi dung
        dst = out_root / safe_name(path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        renamed += safe_name(path) != path
    p.stdin.close()
    p.wait()
    print(f"  da ghi {len(todo)} file ({renamed} file doi ten vi co ky tu cam tren Windows)")


if __name__ == "__main__":
    for url, folder, pattern in REPOS:
        if len(sys.argv) > 1 and folder not in sys.argv[1:]:
            continue
        fetch(url, folder, pattern)
