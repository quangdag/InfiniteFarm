"""Node ESP32 GIA LAP (17/12): thay ESP32 thu hai de thu nut "Them luong" cua app khi nhom chi co 1 node that.

Noi MQTT KHONG mat khau nhu firmware env "node" (ten = client id, vd n-sim001): gui telemetry moi 10 s, status
online/offline, nhan lenh bom / mai che / che do va tra su kien giong firmware 0.4.0 (nghi 60 s, toi da 20 s,
dat >= 65 % tu choi/ngung). So do la so bia (dat giam dan, bom chay thi dat tang), fw ghi "sim" de khong nham.
Chay: make node-gia-lap (tren laptop) hoac venv/bin/python t3/node_gia_lap.py --node n-sim001 (tren Pi).
"""
import argparse
import json
import math
import random
import threading
import time

import paho.mqtt.client as mqtt

COOLDOWN_S, MAX_S, WET = 60, 20, 65.0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--node", default="n-sim001")
    ap.add_argument("--host", default="localhost")
    a = ap.parse_args()
    t = {k: f"farm/{a.node}/{k}" for k in ("telemetry", "status", "event")}
    t_cmd = f"farm/{a.node}/cmd/pump"
    st = dict(dat=48.0, bom_den=0.0, bat_luc=0.0, tat_luc=-1e9, mai=False, auto=False, seq=0, boot=random.randint(1, 99), id="")
    lock = threading.Lock()
    try:  # paho 2.x
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=a.node, clean_session=True)
    except AttributeError:  # paho 1.x
        c = mqtt.Client(client_id=a.node, clean_session=True)
    c.will_set(t["status"], "offline", qos=1, retain=True)

    def su_kien(id_, action, reason, **x):
        c.publish(t["event"], json.dumps(dict(id=id_, action=action, reason=reason, ts=int(time.time()),
                                              boot=st["boot"], **x)), qos=1)

    def bat_bom(id_, on_s, nguon):
        now = time.time()
        if st["bom_den"] > now:
            return su_kien(id_, "reject", "busy")
        if st["dat"] >= WET:
            return su_kien(id_, "reject", "soil_wet")
        if now - st["tat_luc"] < COOLDOWN_S:
            return su_kien(id_, "reject", "cooldown")
        s = min(on_s, MAX_S)
        st.update(bom_den=now + s, bat_luc=now, id=id_)
        su_kien(id_, "on", nguon, on_s=s, req_s=on_s)

    def tat_bom(ly_do):
        st.update(bom_den=0.0, tat_luc=time.time())
        su_kien(st["id"], "off", ly_do, ran_ms=int((st["tat_luc"] - st["bat_luc"]) * 1000))

    def on_connect(cl, *_):
        cl.publish(t["status"], "online", qos=1, retain=True)
        cl.subscribe(t_cmd, qos=1)
        print(time.strftime("%H:%M:%S"), a.node, "da noi broker", flush=True)

    def on_message(_c, _u, m):
        try:
            d = json.loads(m.payload)
        except ValueError:
            return
        id_ = str(d.get("id", ""))[:32]
        if abs(time.time() - d.get("ts", 0)) > max(5, min(int(d.get("ttl_s", 30)), 300)):
            return su_kien(id_, "reject", "expired")
        with lock:
            if "roof" in d:
                st["mai"] = bool(d["roof"])
                su_kien(id_, "roof_on" if st["mai"] else "roof_off", "app")
            if d.get("mode") in ("auto", "manual"):
                st["auto"] = d["mode"] == "auto"
                su_kien(id_, "mode_" + d["mode"], "app")
            if "on_s" in d:
                if int(d["on_s"]) <= 0:
                    if st["bom_den"] > time.time():
                        tat_bom("app_stop")
                    else:
                        su_kien(id_, "reject", "already_off")
                else:
                    bat_bom(id_, int(d["on_s"]), "manual")

    c.on_connect, c.on_message = on_connect, on_message
    c.connect_async(a.host, 1883, keepalive=30)
    c.loop_start()
    t0, lan_gui = time.time(), 0.0
    try:
        while True:
            time.sleep(1)
            with lock:
                now = time.time()
                bom = st["bom_den"] > now
                st["dat"] = min(100.0, st["dat"] + 1.2) if bom else max(0.0, st["dat"] - 0.01)
                if st["bom_den"] and not bom:
                    tat_bom("done")
                elif bom and st["dat"] >= WET:
                    tat_bom("soil_wet")
                if st["auto"] and not bom and st["dat"] < 30:
                    bat_bom(f"auto-{int(now)}", MAX_S, "auto")
                if now - lan_gui < 10:
                    continue
                lan_gui = now
                gio = (now % 86400) / 86400 * 2 * math.pi
                raw = 3000 + random.randint(-80, 80)
                c.publish(t["telemetry"], json.dumps(dict(
                    ts=int(now), temp_c=round(29 + 2 * math.sin(gio) + random.uniform(-.2, .2), 1),
                    rh=round(65 + 5 * math.cos(gio), 1), soil_raw=int(4095 - st["dat"] * 17.5),
                    soil_pct=round(st["dat"], 1), lux=None, light_raw=raw, ph_v=3.95, ph=None,
                    pump=int(bom), roof=int(st["mai"]), mode="auto" if st["auto"] else "manual",
                    rssi=-50 - random.randint(0, 8), fw="0.4.0-sim", seq=st["seq"], boot=st["boot"],
                    up_s=int(now - t0), dht="22", err=[])), qos=0)
                st["seq"] += 1
    except KeyboardInterrupt:
        pass
    finally:
        c.publish(t["status"], "offline", qos=1, retain=True)
        time.sleep(0.5)
        c.loop_stop()


if __name__ == "__main__":
    main()
