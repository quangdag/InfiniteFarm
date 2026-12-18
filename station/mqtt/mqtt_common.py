"""Phan dung chung T3: doc ~/smartfarm/.env, tao client MQTT (paho 1.x hoac 2.x tu apt)."""
import os
from pathlib import Path

import paho.mqtt.client as mqtt

ENV = Path(os.environ.get("SMARTFARM_ENV", Path.home() / "smartfarm/.env"))
DB = Path(os.environ.get("SMARTFARM_DB", Path.home() / "smartfarm/farm.db"))


def load_env():
    cfg = {"MQTT_HOST": "localhost", "MQTT_PORT": "1883", "MQTT_USER": "station", "MQTT_PASS": ""}
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip()
    if not cfg["MQTT_PASS"]:
        raise SystemExit(f"chua co MQTT_PASS trong {ENV}: chay make mqtt-setup")
    return cfg


def make_client(client_id):
    try:  # paho 2.x
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=client_id, clean_session=True)
    except AttributeError:  # paho 1.x
        c = mqtt.Client(client_id=client_id, clean_session=True)
    cfg = load_env()
    c.username_pw_set(cfg["MQTT_USER"], cfg["MQTT_PASS"])
    return c, cfg["MQTT_HOST"], int(cfg["MQTT_PORT"])
