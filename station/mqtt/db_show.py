#!/usr/bin/env python3
"""Xem nhanh SQLite T3 tren Pi va xuat CSV (de chep ve ketqua/).

    python3 db_show.py                 # dem so dong + 5 dong moi nhat moi bang
    python3 db_show.py --csv out_t3    # them: xuat telemetry/status/event/cmd ra CSV
"""
import argparse
import csv
import sqlite3
import time
from pathlib import Path

from mqtt_common import DB

TABLES = ("telemetry", "status", "event", "cmd")
SHOW = {
    "telemetry": "node,boot,seq,ts_node,ts_pi,temp_c,rh,soil_raw,soil_pct,rssi,fw,err",
    "status": "node,state,retained,ts_pi",
    "event": "node,ts_node,ts_pi,cmd_id,action,reason",
    "cmd": "node,ts_pi,cmd_id,raw",
}


def fmt(v, col):
    if v is not None and col in ("ts_pi", "ts_node"):
        return time.strftime("%m-%d %H:%M:%S", time.localtime(float(v)))
    return "" if v is None else str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--csv")
    a = ap.parse_args()
    if not DB.exists():
        raise SystemExit(f"chua co {DB}: dich vu smartfarm-mqttlog chua chay?")
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    for t in TABLES:
        cols = SHOW[t].split(",")
        n = db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"== {t}: {n} dong")
        print("   " + " | ".join(cols))
        rows = db.execute(f"SELECT {SHOW[t]} FROM {t} ORDER BY id DESC LIMIT ?", (a.n,)).fetchall()
        for r in reversed(rows):
            print("   " + " | ".join(fmt(v, c) for v, c in zip(r, cols)))
    if a.csv:
        out = Path(a.csv)
        out.mkdir(parents=True, exist_ok=True)
        for t in TABLES:
            cur = db.execute(f"SELECT * FROM {t} ORDER BY id")
            with open(out / f"t3_{t}.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow([d[0] for d in cur.description])
                w.writerows(cur)
        print("CSV ->", out)
    db.close()


if __name__ == "__main__":
    main()
