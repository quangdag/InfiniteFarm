#!/bin/sh
# Pi doi khi ngung phat Wi-Fi SmartFarm du nmcli van bao wlan0 "connected" (17/12: laptop khong thay SSID, node bed1
# khong vao duoc). Chay moi phut bang crontab cua user pi (polkit cho pi dieu khien NetworkManager, xem Makefile pi-ap-fix):
# Pi da chay > 5 phut, node bed1 khong gui telemetry > 180 s, lan bat lai truoc > 10 phut -> tat/bat lai ket noi SmartFarm.
DB=/home/pi/smartfarm/farm.db
MARK=/tmp/ap_watchdog_last
LOG=/home/pi/smartfarm/ap_watchdog.log
up=$(cut -d. -f1 /proc/uptime)
[ "$up" -lt 300 ] && exit 0
last=$(sqlite3 -readonly "$DB" "select cast(max(ts_pi) as int) from telemetry where node='bed1'" 2>/dev/null)
[ -z "$last" ] && exit 0
now=$(date +%s)
[ $((now - last)) -lt 180 ] && exit 0
[ -f "$MARK" ] && [ $((now - $(cat "$MARK"))) -lt 600 ] && exit 0
echo "$now" > "$MARK"
echo "$(date '+%F %T') node bed1 im lang $((now - last)) s -> bat lai SmartFarm" >> "$LOG"
nmcli con down SmartFarm >> "$LOG" 2>&1
sleep 2
nmcli con up SmartFarm >> "$LOG" 2>&1
