#!/usr/bin/env python3
"""GIẢ LẬP – CHỈ DÙNG ĐỂ DEMO 12/12 khi chưa có ESP32/lá thật; dữ liệu không phải đo thật, KHÔNG đưa vào báo cáo/ketqua.

Gia lap 1 node ESP32 (so do + bom), dung toi khi co phan cung that.

Chay tren Pi (~/smartfarm/gia_lap_node.py), khong can sudo:
    python3 gia_lap_node.py bat [--chu-ky 10]   bat gia lap chay nen (mac dinh gui moi 10 s; node that la 60 s)
    python3 gia_lap_node.py theo-doi            xem truc tiep tin MQTT (Ctrl+C de thoat, gia lap van chay)
    python3 gia_lap_node.py xem                 xem ban ghi moi nhat trong SQLite gia lap
    python3 gia_lap_node.py bom 30              gui lenh tuoi 30 s -> node gia tu tat sau 20 s
    python3 gia_lap_node.py tat                 tat het

TACH RIENG khoi he that: broker Mosquitto rieng chi nghe 127.0.0.1:18830, SQLite rieng
(~/smartfarm/gia_lap/farm_gia_lap.db), mat khau ngau nhien tu sinh moi lan bat. Khong ghi vao farm.db,
khong gui gi toi broker that (cong 1883) nen khong the bat relay that.
Dung lai nguyen mqtt_logger.py, pump_cmd.py, db_show.py va mosquitto_acl trong t3/.
Topic, JSON, luat bom bat chuoc firmware/node/src/main.cpp (0.1.0-t3); them truong "gia_lap": true.
"""
import argparse
import json
import math
import os
import random
import secrets
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
T3 = HERE / "t3"
RUN = Path.home() / "smartfarm/gia_lap"
ENV_STATION, ENV_NODE, DB = RUN / "env_station", RUN / "env_node", RUN / "farm_gia_lap.db"
NODE, PORT, FW = "node_gia_lap", 18830, "gia-lap-t3"

# Gioi han giong firmware
PUMP_MAX_S, PUMP_COOLDOWN_S, PUMP_DAY_MAX_S = 20, 60, 180
CMD_TTL_MAX_S, CMD_FUTURE_TOL_S, TIME_VALID = 300, 30, 1700000000
SOIL_DRY, SOIL_WET = 4095, 1200


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


class NodeGia:
    def __init__(self, client, state_file):
        self.c, self.state_file = client, state_file
        self.lock = threading.RLock()
        try:
            self.st = json.loads(state_file.read_text())
        except (OSError, ValueError):
            self.st = {}
        self.st["boot"] = self.st.get("boot", 0) + 1
        self.save()
        self.seq, self.t0 = 0, time.monotonic()
        self.soil, self.t_soil = random.uniform(48, 56), time.monotonic()
        self.ids = []
        self.pump = None        # dict lenh dang chay
        self.last_off = None

    def save(self):
        self.state_file.write_text(json.dumps(self.st))

    def topic(self, kind):
        return f"farm/{NODE}/{kind}"

    # ---- bom ----
    def event(self, cid, action, reason, **extra):
        d = {"id": cid, "action": action, "reason": reason, **extra,
             "ts": int(time.time()), "boot": self.st["boot"], "gia_lap": True}
        self.c.publish(self.topic("event"), json.dumps(d))

    def day_used(self):
        day = int((time.time() + 7 * 3600) // 86400)
        if self.st.get("day") != day:
            self.st.update(day=day, used=0)
        return self.st["used"]

    def stop_pump(self, reason, cid=None):
        with self.lock:
            p = self.pump
            if p is None or (cid is not None and p["id"] != cid):
                return False
            p["timer"].cancel()
            ran = time.monotonic() - p["t"]
            self.pump, self.last_off = None, time.monotonic()
            self.soil = min(90.0, self.soil + 0.8 * ran)  # dat am len sau khi tuoi
            self.event(p["id"], "off", reason, on_s=p["on_s"], req_s=p["req_s"], ran_ms=int(ran * 1000))
            return True

    def command(self, payload):
        with self.lock:
            try:
                d = json.loads(payload)
            except ValueError:
                d = None
            if not isinstance(d, dict):
                return self.event("", "reject", "bad_json")
            cid, on_s = d.get("id"), d.get("on_s")
            if not isinstance(cid, str) or not 1 <= len(cid) <= 32:
                return self.event("", "reject", "bad_id")
            if not is_int(on_s):
                return self.event(cid, "reject", "bad_on_s")
            if on_s <= 0:  # lenh DUNG luon duoc nhan
                if not self.stop_pump("manual_stop"):
                    self.event(cid, "reject", "already_off")
                return None
            if cid in self.ids:
                return self.event(cid, "reject", "duplicate")
            self.ids = (self.ids + [cid])[-8:]
            now, ts, ttl = time.time(), d.get("ts"), d.get("ttl_s")
            if now <= TIME_VALID:
                return self.event(cid, "reject", "no_time")
            if not is_int(ts) or not is_int(ttl) or ttl <= 0:
                return self.event(cid, "reject", "no_ttl")
            age = int(now) - ts
            if age < -CMD_FUTURE_TOL_S:
                return self.event(cid, "reject", "clock_skew")
            if age > min(ttl, CMD_TTL_MAX_S):
                return self.event(cid, "reject", "expired")
            if self.pump:
                return self.event(cid, "reject", "busy")
            if self.last_off is not None and time.monotonic() - self.last_off < PUMP_COOLDOWN_S:
                return self.event(cid, "reject", "cooldown")
            left = PUMP_DAY_MAX_S - self.day_used()
            if left <= 0:
                return self.event(cid, "reject", "day_limit")
            planned = min(on_s, PUMP_MAX_S, left)
            self.st["used"] += planned
            self.save()
            reason = "timeout" if on_s > planned else "done"
            timer = threading.Timer(planned, self.stop_pump, (reason, cid))
            timer.daemon = True
            self.pump = {"id": cid, "on_s": planned, "req_s": on_s, "t": time.monotonic(), "timer": timer}
            timer.start()
            self.event(cid, "on", "manual", on_s=planned, req_s=on_s)

    # ---- so do gia ----
    def telemetry(self):
        with self.lock:
            now = time.monotonic()
            self.soil = max(25.0, self.soil - (now - self.t_soil) * 0.004)  # dat kho dan
            self.t_soil = now
            gio = ((time.time() + 7 * 3600) % 86400) / 3600
            song = math.sin((gio - 8) / 24 * 2 * math.pi)  # nong nhat ~14 h, lanh nhat ~2 h
            temp = 27.5 + 4 * song + random.gauss(0, 0.15)
            rh = min(98.0, max(40.0, 74 - 12 * song + random.gauss(0, 0.6)))
            pct = min(100.0, max(0.0, self.soil + random.gauss(0, 0.3)))
            d = {"ts": int(time.time()), "temp_c": round(temp, 1), "rh": round(rh, 1),
                 "soil_raw": round(SOIL_DRY - pct / 100 * (SOIL_DRY - SOIL_WET)), "soil_pct": round(pct, 1),
                 "rssi": round(random.gauss(-55, 3)), "fw": FW, "seq": self.seq, "boot": self.st["boot"],
                 "up_s": int(now - self.t0), "dht": "gia_lap", "gia_lap": True}
            self.seq += 1
            self.c.publish(self.topic("telemetry"), json.dumps(d))


def chay_node(chu_ky):
    """Tien trinh node gia (duoc `bat` goi)."""
    sys.path.insert(0, str(T3))
    from mqtt_common import make_client
    client, host, port = make_client(NODE)
    if port != PORT or host != "127.0.0.1":
        sys.exit("tu choi: chi duoc noi broker gia lap 127.0.0.1:%d" % PORT)
    node, dung = NodeGia(client, RUN / "node_state.json"), threading.Event()

    def on_connect(c, _u, _f, rc):
        print("node gia lap ket noi MQTT rc =", rc, flush=True)
        if rc == 0:
            c.publish(node.topic("status"), "online", qos=1, retain=True)
            c.subscribe(node.topic("cmd/pump"), qos=1)

    client.on_connect = on_connect
    client.on_message = lambda _c, _u, m: node.command(m.payload)
    client.will_set(node.topic("status"), "offline", qos=1, retain=True)
    client.reconnect_delay_set(1, 10)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: dung.set())
    client.connect(host, port, keepalive=15)
    client.loop_start()
    dung.wait(2)
    while not dung.is_set():
        node.telemetry()
        dung.wait(chu_ky)
    node.stop_pump("node_stop")
    client.publish(node.topic("status"), "offline", qos=1, retain=True).wait_for_publish(3)
    client.disconnect()
    client.loop_stop()


# ---------------- bat / tat ----------------
TIEN_TRINH = {"node": "gia_lap_node.py", "logger": "mqtt_logger.py", "broker": "mosquitto"}  # thu tu tat


def pid_song(ten):
    """PID neu tien trinh do `bat` tao ra con chay (so ten lenh de khong dung nham PID)."""
    try:
        pid = int((RUN / f"{ten}.pid").read_text())
        cmd = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace")
    except (OSError, ValueError):
        return None
    return pid if TIEN_TRINH[ten] in cmd else None


def moi_truong(env_file):
    return {**os.environ, "SMARTFARM_ENV": str(env_file), "SMARTFARM_DB": str(DB), "PYTHONUNBUFFERED": "1"}


def chay_nen(ten, cmd, env=None):
    with open(RUN / f"{ten}.log", "w") as log:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                             start_new_session=True, env=env, cwd=RUN)
    (RUN / f"{ten}.pid").write_text(str(p.pid))
    time.sleep(1.5)
    if p.poll() is not None:
        print((RUN / f"{ten}.log").read_text()[-800:])
        tat()
        sys.exit(f"{ten} khong chay duoc (ma {p.returncode})")


def ghi_kin(path, text):
    path.unlink(missing_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(text)


def bat(chu_ky):
    if any(pid_song(t) for t in TIEN_TRINH):
        sys.exit("gia lap dang chay roi (muon chay lai: tat truoc, roi bat)")
    RUN.mkdir(parents=True, exist_ok=True)
    mk = {"station": secrets.token_urlsafe(18), NODE: secrets.token_urlsafe(18)}
    for user, path in (("station", ENV_STATION), (NODE, ENV_NODE)):
        ghi_kin(path, f"MQTT_HOST=127.0.0.1\nMQTT_PORT={PORT}\nMQTT_USER={user}\nMQTT_PASS={mk[user]}\n")
    ghi_kin(RUN / "passwd", "".join(f"{u}:{p}\n" for u, p in mk.items()))
    subprocess.run(["mosquitto_passwd", "-U", str(RUN / "passwd")], check=True)  # doi sang dang bam
    ghi_kin(RUN / "acl", (T3 / "mosquitto_acl").read_text())
    (RUN / "mosquitto.conf").write_text(
        f"listener {PORT} 127.0.0.1\nallow_anonymous false\npassword_file {RUN / 'passwd'}\n"
        f"acl_file {RUN / 'acl'}\npersistence false\n")
    chay_nen("broker", ["/usr/sbin/mosquitto", "-c", str(RUN / "mosquitto.conf")])
    chay_nen("logger", [sys.executable, str(T3 / "mqtt_logger.py")], moi_truong(ENV_STATION))
    chay_nen("node", [sys.executable, str(Path(__file__).resolve()), "node", "--chu-ky", str(chu_ky)],
             moi_truong(ENV_NODE))
    print(f"DA BAT GIA LAP: {NODE}, gui moi {chu_ky:g} s -> {DB}")


def tat():
    for ten in TIEN_TRINH:
        pid = pid_song(ten)
        if pid:
            os.kill(pid, signal.SIGTERM)
            for _ in range(50):
                if not pid_song(ten):
                    break
                time.sleep(0.1)
            else:
                os.kill(pid, signal.SIGKILL)
            print("da tat", ten)
        (RUN / f"{ten}.pid").unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description="Gia lap node ESP32 (SO LIEU GIA)")
    sub = ap.add_subparsers(dest="lenh", required=True)
    for ten in ("bat", "node"):
        sub.add_parser(ten).add_argument("--chu-ky", type=float, default=10)
    sub.add_parser("tat")
    sub.add_parser("theo-doi")
    sub.add_parser("xem").add_argument("--n", type=int, default=5)
    sub.add_parser("bom").add_argument("giay", type=int)
    a = ap.parse_args()
    if a.lenh in ("bat", "node") and not a.chu_ky >= 1:
        sys.exit("--chu-ky phai tu 1 giay tro len")
    if a.lenh == "node":
        return chay_node(a.chu_ky)
    if a.lenh == "bat":
        return bat(a.chu_ky)
    if a.lenh == "tat":
        return tat()
    print(f"*** DU LIEU GIA LAP ({NODE}) - KHONG PHAI SO DO THAT ***", flush=True)
    if a.lenh == "xem":
        print("dang chay:", ", ".join(t for t in TIEN_TRINH if pid_song(t)) or "khong", flush=True)
        cmd = [sys.executable, str(T3 / "db_show.py"), "--n", str(a.n)]
    elif not pid_song("node"):
        sys.exit("gia lap chua bat: python3 gia_lap_node.py bat")
    elif a.lenh == "bom":
        cmd = [sys.executable, str(T3 / "pump_cmd.py"), "--node", NODE, "--on", str(a.giay)]
    else:
        cmd = ["tail", "-n", "5", "-f", str(RUN / "logger.log")]
    try:
        sys.exit(subprocess.run(cmd, env=moi_truong(ENV_STATION)).returncode)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
