#!/usr/bin/env python3
"""Ghi moi tin MQTT farm/# vao SQLite (T3). Chay tren Pi bang dich vu smartfarm-mqttlog.

Bang (moi dong co ts_pi = gio Pi nhan, giay epoch):
  telemetry(node, boot, seq, ts_node, temp_c, rh, soil_raw, soil_pct, rssi, fw, err, raw)  UNIQUE(node, boot, seq)
  status(node, state, retained)      online / offline (LWT)
  event(node, cmd_id, action, reason, raw)    bom bat/tat/tu choi
  cmd(node, cmd_id, raw)             lenh Pi gui xuong (de doi chieu)
Tin hong (khong phai JSON) van duoc luu cot raw, khong lam dich vu dung.
"""
import json
import signal
import sqlite3
import sys
import time

from mqtt_common import DB, make_client

SCHEMA = """
CREATE TABLE IF NOT EXISTS telemetry(id INTEGER PRIMARY KEY, node TEXT, boot INTEGER, seq INTEGER,
  ts_node INTEGER, ts_pi REAL, temp_c REAL, rh REAL, soil_raw INTEGER, soil_pct REAL, rssi INTEGER,
  fw TEXT, err TEXT, raw TEXT, UNIQUE(node, boot, seq));
CREATE TABLE IF NOT EXISTS status(id INTEGER PRIMARY KEY, node TEXT, state TEXT, retained INTEGER, ts_pi REAL);
CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY, node TEXT, ts_node INTEGER, ts_pi REAL,
  cmd_id TEXT, action TEXT, reason TEXT, raw TEXT);
CREATE TABLE IF NOT EXISTS cmd(id INTEGER PRIMARY KEY, node TEXT, ts_pi REAL, cmd_id TEXT, raw TEXT);
CREATE INDEX IF NOT EXISTS ix_tel_node_ts ON telemetry(node, ts_pi);
"""


def open_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(DB), isolation_level=None)  # autocommit: moi tin 1 giao dich
    db.execute("PRAGMA journal_mode=WAL")  # app/FastAPI doc cung luc khong bi khoa
    db.execute("PRAGMA synchronous=NORMAL")
    db.executescript(SCHEMA)
    return db


def parse(payload):
    try:
        d = json.loads(payload)
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def num(d, k, typ=float):
    v = d.get(k)
    if v is None or isinstance(v, bool):
        return None
    try:
        return typ(v)
    except (TypeError, ValueError):
        return None


def handle(db, topic, payload, retained):
    parts = topic.split("/")
    if len(parts) < 3 or parts[0] != "farm":
        return
    node, kind, now = parts[1], "/".join(parts[2:]), time.time()
    text = payload.decode("utf-8", errors="replace")[:2000]
    if kind == "telemetry":
        d = parse(text)
        err = d.get("err")
        db.execute("INSERT OR IGNORE INTO telemetry(node,boot,seq,ts_node,ts_pi,temp_c,rh,soil_raw,soil_pct,rssi,fw,err,raw)"
                   " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (node, num(d, "boot", int), num(d, "seq", int), num(d, "ts", int), now, num(d, "temp_c"),
                    num(d, "rh"), num(d, "soil_raw", int), num(d, "soil_pct"), num(d, "rssi", int),
                    str(d.get("fw", ""))[:32], json.dumps(err) if err else None, text))
    elif kind == "status":
        db.execute("INSERT INTO status(node,state,retained,ts_pi) VALUES(?,?,?,?)", (node, text[:16], int(retained), now))
    elif kind == "event":
        d = parse(text)
        db.execute("INSERT INTO event(node,ts_node,ts_pi,cmd_id,action,reason,raw) VALUES(?,?,?,?,?,?,?)",
                   (node, num(d, "ts", int), now, str(d.get("id", ""))[:40], str(d.get("action", ""))[:16],
                    str(d.get("reason", ""))[:24], text))
    elif kind.startswith("cmd/"):
        d = parse(text)
        db.execute("INSERT INTO cmd(node,ts_pi,cmd_id,raw) VALUES(?,?,?,?)", (node, now, str(d.get("id", ""))[:40], text))
    print(f"{time.strftime('%H:%M:%S')} {topic} {text[:160]}", flush=True)


def main():
    db = open_db()
    client, host, port = make_client("station-logger")

    def on_connect(c, _u, _f, rc):
        print("ket noi MQTT rc =", rc, flush=True)
        if rc == 0:
            c.subscribe("farm/#", qos=1)

    def on_message(_c, _u, msg):
        try:
            handle(db, msg.topic, msg.payload, msg.retain)
        except sqlite3.Error as e:  # loi DB: ghi log, khong dung dich vu
            print("loi SQLite:", e, file=sys.stderr, flush=True)

    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(1, 30)
    signal.signal(signal.SIGTERM, lambda *_: client.disconnect())
    print("ghi vao", DB, flush=True)
    while True:  # broker chua chay luc khoi dong -> thu lai
        try:
            client.connect(host, port, keepalive=30)
            break
        except OSError as e:
            print("chua ket noi duoc broker:", e, flush=True)
            time.sleep(5)
    client.loop_forever(retry_first_connection=True)
    db.close()


if __name__ == "__main__":
    main()
