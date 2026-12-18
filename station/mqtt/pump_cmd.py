#!/usr/bin/env python3
"""Gui 1 lenh tuoi xuong node va in cac su kien bom tra ve (T3, kiem thu tren Pi).

    python3 pump_cmd.py --node bed1 --on 30            # xin 30 s -> node phai cat o 20 s
    python3 pump_cmd.py --node bed1 --on 5 --old       # lenh qua han TTL -> node phai tu choi
    python3 pump_cmd.py --node bed1 --on 5 --id abc    # gui 2 lan cung id -> lan 2 bi tu choi (duplicate)
    python3 pump_cmd.py --node bed1 --on 0             # lenh DUNG bom (luon duoc nhan)
    python3 pump_cmd.py --node bed1 --roof 1           # bat relay mai che (fw 0.3.0+), --roof 0 de tat
    python3 pump_cmd.py --node bed1 --mode auto        # che do tu dong (node tu tuoi khi dat < 30 %), manual = thu cong
    them --nhanh: tra ket qua ngay khi node bao su kien dau tien (bat / tu choi), khong cho bom tat (dung cho app)
Lenh khong bao gio retained. Gio `ts` lay theo dong ho Pi (node cung lay gio Pi qua chrony).
"""
import argparse
import json
import time
import uuid

from mqtt_common import make_client


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--node", default="bed1")
    ap.add_argument("--on", type=int, default=5, help="so giay xin bat (0 = dung)")
    ap.add_argument("--ttl", type=int, default=60)
    ap.add_argument("--id", default=None)
    ap.add_argument("--old", action="store_true", help="gia lenh cu 1 gio truoc (kiem tra TTL)")
    ap.add_argument("--wait", type=float, default=None, help="so giay cho su kien (mac dinh on+8)")
    ap.add_argument("--roof", type=int, choices=(0, 1), default=None, help="1 = bat mai che, 0 = tat")
    ap.add_argument("--mode", choices=("auto", "manual"), default=None, help="che do tuoi cua node")
    ap.add_argument("--nhanh", action="store_true", help="dung cho khi co su kien dau tien")
    a = ap.parse_args()

    cmd = {"id": a.id or uuid.uuid4().hex[:8], "ttl_s": a.ttl, "ts": int(time.time()) - (3600 if a.old else 0)}
    dat = a.roof is not None or a.mode is not None  # lenh mai / che do: khong kem on_s
    if a.roof is not None:
        cmd["roof"] = a.roof
    if a.mode is not None:
        cmd["mode"] = a.mode
    if not dat:
        cmd["on_s"] = a.on
    events = []
    client, host, port = make_client(f"station-pump-{cmd['id']}")
    t0 = [None]

    def on_message(_c, _u, msg):
        now = time.time()
        try:
            d = json.loads(msg.payload)
        except ValueError:
            d = {"raw": msg.payload.decode(errors="replace")}
        events.append((now, d))
        rel = now - t0[0] if t0[0] else 0.0
        print(f"  +{rel:6.2f} s  su kien: {json.dumps(d, ensure_ascii=False)}", flush=True)

    client.on_message = on_message
    client.connect(host, port, keepalive=30)
    client.subscribe(f"farm/{a.node}/event", qos=1)
    client.loop_start()
    time.sleep(0.5)
    t0[0] = time.time()
    topic = f"farm/{a.node}/cmd/pump"
    print(f"gui {topic}: {json.dumps(cmd)}", flush=True)
    client.publish(topic, json.dumps(cmd), qos=1, retain=False).wait_for_publish(5)
    end = time.time() + (a.wait if a.wait is not None else 5 if (dat or a.nhanh) else max(a.on, 0) + 8)
    while time.time() < end:
        time.sleep(0.2)
        mine = [d for _, d in events if d.get("id") == cmd["id"]]
        if mine and (dat or a.nhanh):
            break
        if any(d.get("action") in ("off", "reject") for d in mine) and a.wait is None:
            time.sleep(0.5)
            break
    client.loop_stop()
    client.disconnect()

    on = [t for t, d in events if d.get("id") == cmd["id"] and d.get("action") == "on"]
    off = [t for t, d in events if d.get("id") == cmd["id"] and d.get("action") == "off"]
    rej = [d for _, d in events if d.get("id") == cmd["id"] and d.get("action") == "reject"]
    khac = [d for _, d in events if d.get("id") == cmd["id"] and d.get("action") not in ("on", "off", "reject")]
    if khac:
        print(f"KET_QUA: da doi {khac[0].get('action')}")
    elif on and a.nhanh and not off:
        print(f"KET_QUA: dang bat {a.on} s")
    elif on and off:
        print(f"KET_QUA: bat {off[0] - on[0]:.1f} s (theo gio Pi nhan su kien), xin {a.on} s")
    elif rej:
        print(f"KET_QUA: bi tu choi, ly do = {rej[0].get('reason')}")
    elif not events:
        print("KET_QUA: khong co su kien nao (node offline? sai mat khau?)")
    else:
        print("KET_QUA: chua thay su kien tat trong thoi gian cho")


if __name__ == "__main__":
    main()
