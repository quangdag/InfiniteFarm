"""Tao firmware/node/include/secrets.h (gitignore) tu mat khau nguoi dung go (khong hien chu).

    python tools/fw_secrets.py        (goi qua: mingw32-make fw-secrets, chay trong terminal)
Mat khau Wi-Fi = mat khau da dat o `make pi-ap`; mat khau MQTT = mat khau cua node (bed1) o `make mqtt-setup`.
"""
import getpass
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "firmware/node/include/secrets.h"


def ask(prompt):
    while True:
        a = getpass.getpass(prompt + ": ")
        if a and a == getpass.getpass("Go lai: "):
            if any(c in a for c in '"\\') or not a.isprintable():
                print("  khong dung dau nhay kep / gach cheo.")
                continue
            return a
        print("  trong hoac 2 lan khong giong nhau, go lai.")


def main():
    wifi = ask("Mat khau Wi-Fi SmartFarm")
    mqtt = ask("Mat khau MQTT cua node (bed1)")
    OUT.write_text(
        "// Tao boi tools/fw_secrets.py - KHONG commit (gitignore).\n#pragma once\n"
        '#define WIFI_SSID "SmartFarm"\n'
        f'#define WIFI_PASS "{wifi}"\n'
        '#define MQTT_HOST "10.42.0.1"\n'
        f'#define MQTT_PASS "{mqtt}"\n', encoding="utf-8")
    print("da ghi", OUT)


if __name__ == "__main__":
    main()
