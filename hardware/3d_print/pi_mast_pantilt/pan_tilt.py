#!/usr/bin/env python3
"""Dieu khien cum pan-tilt 2 servo SG90 tren Raspberry Pi 4 bang PWM phan cung (khong rung, khong can thu vien).

Chuan bi (1 lan):
  1) Them vao /boot/firmware/config.txt:   dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4
     -> GPIO12 = PWM0 (servo PAN), GPIO13 = PWM1 (servo TILT). Khoi dong lai Pi.
  2) Cap nguon servo tu nguon 5 V rieng (>= 2 A), NOI CHUNG GND voi Pi. Khong lay 5 V tu chan Pi cho 2 servo.

Dung:
  python3 pan_tilt.py 0 0             # (user pi trong nhom gpio, khong can sudo) pan 0 do, tilt 0 do (nhin thang xuong)
  sudo python3 pan_tilt.py 30 -20     # pan 30, tilt -20
  sudo python3 pan_tilt.py off        # tat xung, servo tha long (giam nong, giam rung anh)
Trong code khac:  from pan_tilt import PanTilt; PanTilt().move(30, -20)
"""
import os
import sys
import time

CHIP = "/sys/class/pwm/pwmchip0"
PERIOD_NS = 20_000_000                    # 50 Hz
PULSE_MIN_US, PULSE_MAX_US = 500, 2400    # SG90 ~0..180 do; hieu chinh neu servo ket o 2 dau
PAN_LIMIT, TILT_LIMIT = (-90, 90), (-45, 25)   # da do va cham trong mo hinh 3D: tilt ngoai khoang nay cham khung pan hoac vo Pi
PAN_TRIM, TILT_TRIM = 0, 0                # bu lech khi lap horn (do)
SETTLE_S = 0.6                            # cho servo dung yen truoc khi chup anh


def _w(path, val):
    with open(path, "w") as f:
        f.write(str(val))


class PanTilt:
    def __init__(self):
        if not os.path.isdir(CHIP):
            sys.exit("Khong thay " + CHIP + ": chua them dtoverlay=pwm-2chan vao config.txt?")
        for ch in (0, 1):
            d = f"{CHIP}/pwm{ch}"
            if not os.path.isdir(d):
                _w(f"{CHIP}/export", ch)
            for _ in range(20):  # udev cua Pi OS can ~0,1-0,5 s de cho nhom gpio quyen ghi (chay khong can sudo)
                try:
                    _w(f"{d}/period", PERIOD_NS)
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                _w(f"{d}/period", PERIOD_NS)

    def _set(self, ch, deg):
        us = PULSE_MIN_US + (deg + 90) / 180 * (PULSE_MAX_US - PULSE_MIN_US)
        d = f"{CHIP}/pwm{ch}"
        _w(f"{d}/duty_cycle", int(us * 1000))
        _w(f"{d}/enable", 1)

    def move(self, pan, tilt, wait=True):
        pan = max(PAN_LIMIT[0], min(PAN_LIMIT[1], pan)) + PAN_TRIM
        tilt = max(TILT_LIMIT[0], min(TILT_LIMIT[1], tilt)) + TILT_TRIM
        self._set(0, pan)
        self._set(1, tilt)
        if wait:
            time.sleep(SETTLE_S)
        return pan, tilt

    def off(self):
        for ch in (0, 1):
            _w(f"{CHIP}/pwm{ch}/enable", 0)


if __name__ == "__main__":
    pt = PanTilt()
    if len(sys.argv) == 2 and sys.argv[1] == "off":
        pt.off()
    elif len(sys.argv) == 3:
        print("pan, tilt =", pt.move(float(sys.argv[1]), float(sys.argv[2])))
    else:
        print(__doc__)
