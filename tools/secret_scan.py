#!/usr/bin/env python3
"""Quet cac commit sap push tim gia tri bi mat truoc `git push`.

    python tools/secret_scan.py [RANGE]     mac dinh: origin/main..HEAD, chua co remote thi quet toan bo lich su

So cac dong duoc them voi gia tri that trong file gitignore (.env, local.mk) va vai mau khoa pho bien
(Tailscale, VAPID/private key, GitHub, Anthropic). Chi in loai trung, khong in gia tri. Ma thoat 1 neu co.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


NOT_SECRET = {"PI_HOST", "PI_USER", "PY", "IMGSZ"}  # gia tri cong khai / mac dinh, khong phai bi mat


def private_values():
    vals = {}
    for name in (".env", "local.mk"):
        p = ROOT / name
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*[:?]?=\s*(.+)", line)
            if m and not line.lstrip().startswith("#") and m.group(1) not in NOT_SECRET:
                v = m.group(2).strip().strip("'\"")
                # bo qua gia tri ngan/chung chung (vd 'pi', duong dan python)
                if len(v) >= 6 and not v.endswith((".exe", "python")) and "/" not in v:
                    vals[f"{name} {m.group(1)}"] = v
    # firmware node: mat khau Wi-Fi/MQTT trong secrets.h (gitignore)
    for p in ROOT.glob("firmware/*/include/secrets.h"):
        for m in re.finditer(r'#define\s+(\w*PASS\w*)\s+"([^"]{6,})"', p.read_text(encoding="utf-8", errors="replace")):
            vals[f"secrets.h {m.group(1)}"] = m.group(2)
    return vals


GENERIC = re.compile(r"(tskey-[A-Za-z0-9-]{10}|sk-ant-[A-Za-z0-9_-]{8}|ghp_[A-Za-z0-9]{20}|github_pat_[A-Za-z0-9_]{20}|"
                     r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----(?:\\n|\n|\s)+[A-Za-z0-9+/]{40}|VAPID_PRIVATE_KEY\s*=\s*\S{20})")
FORBIDDEN = re.compile(r"(^|/)(\.env|local\.mk|secrets\.h|id_ed25519|id_rsa|.*\.pem)$")


def main():
    has_remote = bool(git("remote").strip())
    rng = sys.argv[1] if len(sys.argv) > 1 else ("origin/main..HEAD" if has_remote else "HEAD")
    files = git("log", "--name-only", "--pretty=format:", rng).split()
    added = "\n".join(l for l in git("log", "-p", rng).splitlines() if l.startswith("+") and not l.startswith("+++"))
    hits = [n for n, v in private_values().items() if v in added]
    generic = sorted({m.group(0)[:10] + "..." for m in GENERIC.finditer(added)})
    forbidden = sorted({f for f in files if FORBIDDEN.search(f)})
    print(f"range {rng}: {len(set(files))} file")
    print("gia tri rieng: ", ", ".join(hits) or "khong")
    print("mau khoa:      ", ", ".join(generic) or "khong")
    print("file bi mat:   ", ", ".join(forbidden) or "khong")
    if hits or generic or forbidden:
        print("KHONG an toan de push")
        return 1
    print("OK de push")
    return 0


if __name__ == "__main__":
    sys.exit(main())
