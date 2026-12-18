# Hướng dẫn A–Z: lắp ESP32 lên PCB, mắc cảm biến, nạp firmware, nối Wi-Fi của Pi

Môn Thiết kế hệ thống nhúng & IoT. Soạn 17/12/2026 theo logbook Step 5 (DHT22, đất điện dung, BH1750, pH, relay bơm) và PCB SubModule Rev 1.x (`90_Code/hardware/kicad/node_esp32/`). Firmware: `firmware/node/` bản **0.2.0-pcb**.

Mỗi bước có ô "Ghi kết quả": điền số đo vào `03_KiemThu/BieuMau_KetQua_KiemThu.csv`. Đó chính là bằng chứng testing để vấn đáp.

---
## 0. Chuẩn bị

| Thứ | Ghi chú |
|---|---|
| PCB SubModule đã hàn đủ linh kiện | Kiểm tra 4 lỗ M3 ở 4 góc |
| ESP32 DOIT DevKit V1 **30 chân** | Cắm lên 2 hàng chân cái J1, J2 |
| Adapter **12 V ≥ 1 A**, jack 5,5×2,1 mm, dương ở lõi | Cắm J4 (hoặc bắt dây vào domino J3) |
| Module relay **2 kênh 5 V có jumper H/L** | **Jumper đặt ở H** (kích mức cao). Loại chỉ kích mức thấp sẽ BẬT bơm lúc khởi động — không dùng |
| DHT22, cảm biến đất điện dung v2.0, BH1750, PH-4502C + đầu dò | Thiếu cái nào thì firmware gửi `null` + mã lỗi, không treo |
| Bơm + ống | Xem cảnh báo điện áp ở mục 5 |
| Đồng hồ vạn năng, tua vít dẹt nhỏ, cáp micro-USB có dữ liệu | |
| Pi 4 + USB Wi-Fi (Mercusys MU6H) + iPhone/hotspot | |

---
## 1. Kiểm tra PCB trần (chưa cắm gì, chưa cấp điện)

Đồng hồ để thang đo điện trở / còi:
1. Giữa **+12V và GND** (domino J3: chân "+12V" và "GND"): không được kêu còi (không chập).
2. Giữa **+5V và GND** (domino J6 chân 1 và 2): không chập.
3. Giữa **3V3 và GND** (domino J7 chân 1 và 2): không chập.

Ghi kết quả: UT-PWR-01 (đạt / không đạt).

## 2. Cấp nguồn thử, chưa cắm ESP32

1. Cắm adapter 12 V vào J4. LED **POWER ON (D3)** phải sáng.
2. Đo J6 chân 1 (+5V) so với chân 2 (GND): **4,9–5,1 V**.
3. Sờ 7805 (U1): ấm nhẹ là bình thường.
4. Rút adapter.

Ghi kết quả: UT-PWR-02 (điện áp 5 V đo được).

## 3. Cắm ESP32 (luôn rút điện trước)

- Đầu **anten** của ESP32 quay về mép trên PCB (chữ "ANTENNA – KEEP CLEAR"), cổng **USB quay xuống** (chữ "USB").
- Chân **VIN** của ESP32 trùng chữ **VIN** trên PCB, chân **3V3** trùng chữ **3V3**. Cắm ngược sẽ cháy ESP32.
- Cắm adapter: đo J7 chân 1 (3V3) so với GND: **3,25–3,35 V**.

Ghi kết quả: UT-PWR-03 (3V3 đo được).

**Quy tắc khi nạp code:** rút adapter 12 V rồi mới cắm USB laptop (tránh 2 nguồn 5 V cùng lúc). Chạy thật thì rút USB, cắm adapter.

---
## 4. Mắc cảm biến (bảng chân domino)

Đọc số chân từ chữ in trên PCB cạnh mỗi domino.

| Domino | Nhãn PCB | Cảm biến | Nối dây | Chân ESP32 |
|---|---|---|---|---|
| **J8** | DHT22 SENSOR | DHT22 (3 chân hoặc module) | +3V3 → VCC · DATA → DAT/OUT · GND → GND | D4 (PCB có sẵn trở kéo lên 10 k) |
| **J9** | SOIL SENSOR 1 | Đất điện dung v2.0 | +3V3 → VCC · SIG → AOUT · GND → GND | D34 |
| J10 | SOIL SENSOR 2 | (dự phòng, firmware chưa đọc) | | D33 |
| **J7** | I2C SENSOR (SHT30) | **BH1750** | +3V3 → VCC · GND → GND · SCL → SCL · SDA → SDA (chân ADDR để trống → địa chỉ 0x23) | SDA D21, SCL D22 |
| J11 | LIGHT SENSOR | (chỉ khi không có BH1750) quang trở module có AO | +3V3 · AO → SIG · GND | D35 |
| **J12** | pH SENSOR | PH-4502C | **+5V** → V+ · PO → SIG · GND → G (bỏ chân T1, DO) | D32 qua cầu chia 10 k/15 k (PO 5 V → chân 3,0 V) |

Lưu ý:
- Cảm biến đất cấp **3,3 V**, không cấp 5 V (tín hiệu sẽ vượt 3,3 V của ADC).
- BH1750 cắm vào J7 vì J7 là cổng I2C (PCB ghi SHT30 nhưng dùng chung bus).
- Dây DHT22 dài ≤ 2 m.

---
## 5. Relay và bơm

**J6 (RELAY) → module relay 2 kênh:**

| J6 chân | Module relay |
|---|---|
| 1 +5V | VCC (DC+) |
| 2 GND | GND (DC−) |
| 3 IN1 (PUMP, D26) | IN1 |
| 4 IN2 (ROOF, D27) | IN2 (firmware giữ TẮT) |

Jumper **H/L đặt ở H**. PCB có trở kéo xuống 10 k ở IN1, IN2 nên relay TẮT ngay lúc khởi động.

**Mạch bơm:** J5 (PUMP POWER OUT) ra đúng điện áp adapter (12 V).
- J5 "+12V" → **COM** kênh 1 của relay.
- **NO** kênh 1 → dây (+) bơm.
- Dây (−) bơm → J5 "GND".

> ⚠️ **Bơm 12 V:** nối như trên.
> ⚠️ **Bơm 5 V (logbook ghi bơm 5 V 0,5 A): KHÔNG lấy từ J5 (12 V sẽ làm cháy bơm), và KHÔNG lấy từ +5V của PCB (7805 chỉ 1 A, đang nuôi ESP32 + relay).** Dùng nguồn 5 V riêng (sạc USB 5 V 2 A cắt dây): (+) nguồn → COM, NO → (+) bơm, (−) bơm → (−) nguồn.

Chưa có bơm thì vẫn test được: nghe tiếng "tách" và nhìn đèn kênh 1 trên module relay.

---
## 6. Nạp firmware (máy Quang, thư mục `C:\Users\Public\Edge AI`)

Firmware 0.2 thêm so với bản T3: DHT22 trước rồi mới thử DHT11, BH1750 (tự dò, không có thì đọc analog D35), pH (D32), gửi dữ liệu **10 s/lần** (logbook 5D), **không tưới khi đất ≥ 65% hoặc đọc đất lỗi**, đang tưới mà đất ≥ 65% thì tắt (logbook 5C), **nút BƠM (SW1) tưới tại chỗ 10 s**, bấm lại để dừng. Giới hạn cũ giữ nguyên: tối đa 20 s/lần, nghỉ 60 s, 180 s/ngày, lệnh có TTL + id.

```
mingw32-make fw-secrets              # nhập tên Wi-Fi SmartFarm, mật khẩu Wi-Fi, mật khẩu MQTT của bed1 (chỉ lần đầu)
mingw32-make fw NODE=bed1            # biên dịch (lần đầu tải thư viện BH1750)
# rút adapter 12 V, cắm USB vào ESP32
mingw32-make fw-flash NODE=bed1      # nạp (không vào được: giữ nút BOOT trên ESP32 lúc "Connecting...")
mingw32-make fw-mon NODE=bed1        # xem log, thoát Ctrl+C
```

Log đúng khi chạy:
```
[BOOT] node bed1 fw 0.2.0-pcb boot #N
[BOOT] BH1750 OK (0x23)
[WIFI] OK (status 3) 10.42.0.x
[MQTT] OK
[TEL] {"ts":...,"temp_c":28.4,"rh":70.1,"soil_raw":2100,"soil_pct":52.9,"lux":180,"ph_v":2.48,"ph":7.1,"pump":0,...}
```
Biên dịch báo lỗi: đọc dòng lỗi đầu tiên (thường do thiếu `include/secrets.h` hoặc thư viện).

Dự phòng demo khi không cắm cảm biến đất: thêm `-DSOIL_REQUIRED=0` vào `build_flags` của `[env:bed1]` trong `platformio.ini` (khi đó đất lỗi vẫn cho tưới). Mặc định = 1, đúng logbook.

---
## 7. Hiệu chuẩn (làm 10 phút, ghi số vào biểu mẫu)

**Đất (bắt buộc):**
1. Để cảm biến ngoài không khí, đọc `soil_raw` (ví dụ 3050) → `SOIL_DRY`.
2. Nhúng vào cốc nước đến vạch giới hạn, đọc `soil_raw` (ví dụ 1350) → `SOIL_WET`.
3. Sửa 2 số trong `src/main.cpp` (dòng `static const int SOIL_DRY = ..., SOIL_WET = ...;`), nạp lại. Khô ≈ 0%, trong nước ≈ 100%.

**pH (nếu có gói dung dịch chuẩn 6,86 và 4,00):**
1. Nhúng 6,86, chờ 1 phút, đọc `ph_v` → đặt `PH_V7` (gần đúng pH 7).
2. Rửa đầu dò, nhúng 4,00, đọc `ph_v` = V4 → `PH_SLOPE = (V4 − PH_V7) / 3`.
3. Không có dung dịch chuẩn: vặn biến trở offset trên module cho `ph_v` ≈ 2,50 V khi chập đầu BNC, ghi rõ "chưa hiệu chuẩn bằng dung dịch chuẩn" khi báo cáo.

**BH1750:** che kín → `lux` < 10; đèn phòng → khoảng 100–500; đèn flash điện thoại sát → > 1000.

**DHT22:** so với nhiệt kế/ẩm kế (hoặc app thời tiết khi để ngoài trời): lệch ≤ 0,5 °C, ≤ 5 %RH.

---
## 8. Pi: vừa phát Wi-Fi "SmartFarm" cho ESP32, vừa vào internet bằng USB Wi-Fi

- **wlan0** (Wi-Fi có sẵn của Pi) = phát mạng **SmartFarm** 2,4 GHz kênh 6, Pi = 10.42.0.1. ESP32 vào mạng này. Không đổi.
- **wlan1** (USB Wi-Fi) = vào Wi-Fi nhà 5 GHz / hotspot điện thoại để có internet (giờ, cài gói, Tailscale).

Cắm USB Wi-Fi vào **cổng USB 2.0 màu đen** của Pi. SSH vào Pi (`ssh pi@raspberrypi.local`) rồi chạy:

```bash
lsusb                      # phải thấy Realtek (Mercusys MU6H = RTL8811CU)
nmcli dev                  # phải có wlan1 kiểu wifi
```
Không có wlan1 (USB đang ở chế độ "ổ đĩa driver"): cắm iPhone vào Pi lấy internet tạm (`mingw32-make iphone`), rồi:
```bash
sudo apt install -y usb-modeswitch usb-modeswitch-data
# rút USB Wi-Fi ra cắm lại, chạy lại: nmcli dev
```
Có wlan1 rồi thì nối internet (mật khẩu tự gõ, không lưu vào file):
```bash
sudo nmcli --ask dev wifi connect "TEN_WIFI_NHA_HOAC_HOTSPOT" ifname wlan1
sudo nmcli con mod "TEN_WIFI_NHA_HOAC_HOTSPOT" connection.autoconnect yes
nmcli -t -f NAME,DEVICE con show --active   # phải thấy SmartFarm trên wlan0 VÀ wifi nhà trên wlan1
ip route | grep default                      # default ... dev wlan1
ping -c 3 8.8.8.8
chronyc tracking | grep Leap                 # "Normal" = giờ đã đúng
```
Mất SmartFarm sau khi nối: `mingw32-make pi-ap` (ở laptop) để bật lại AP trên wlan0.

Ghi kết quả: IT-05 (wlan0 + wlan1 cùng chạy, ping được).

---
## 9. Chạy thật đầu-cuối (node thật thay node giả lập)

Trên Pi đang có **node giả lập** của Hải (`gia_lap_node.py`). Tắt nó để không lẫn với node thật bed1:
```bash
cd ~/smartfarm && venv/bin/python gia_lap_node.py tat
```
Ở laptop:
```
mingw32-make mqtt-watch          # xem tin MQTT trực tiếp: telemetry 10 s/lần, status online
mingw32-make db                  # xem các dòng mới nhất trong SQLite của Pi
mingw32-make pump NODE=bed1 S=30 # lệnh tưới 30 s -> relay bật, tự tắt ở 20 s (event "timeout")
```
Kiểm tra thêm:
- Bấm **SW1 (PUMP)** trên PCB: relay bật 10 s, tự tắt (event "button" rồi "done"). Bấm lần nữa khi đang chạy: tắt ngay ("button_stop").
- Nhúng cảm biến đất vào nước rồi ra lệnh tưới: bị từ chối "soil_wet".
- Rút dây cảm biến đất rồi ra lệnh tưới: bị từ chối "soil_err".
- Rút adapter node: Pi báo `offline` sau ~18 s.

App/trạm của Hải (cổng 8002/8003) đang đọc dữ liệu giả lập. Muốn app hiện node thật thì xem `tram_gia_lap.py`/`app_gia_lap.py` đọc DB nào và trỏ sang `~/smartfarm/farm.db` (dữ liệu thật). Không kịp thì demo node thật bằng `mqtt-watch` + `db` + Serial monitor.

---
## 10. Lắp vào hộp in 3D

Dùng **bản v3 mỏng** (`04_VoHop_In3D/v3_mong/`, có README riêng): cao 38,6 mm, trên mặt PCB trống 28 mm (tản nhiệt tối đa 25 mm, cao hơn thì sửa `HEATSINK_H`), OLED trên nắp, 4 nút nối căn đúng tâm nút. Bản cũ nằm ở `04_VoHop_In3D/_v2_cu/` và `_v1_cu/`. Mô hình 3D tương tác: mở `hardware/3d_print/pi_mast_pantilt/xem3d/index.html`.

---
## 11. Sự cố thường gặp

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
|---|---|---|
| LED nguồn không sáng | Adapter cắm sai cực, F1 polyfuse ngắt do chập | Rút điện, đo chập (mục 1), đợi polyfuse nguội |
| `[MQTT] loi state=5` | Sai mật khẩu MQTT | `mingw32-make fw-secrets` gõ lại, nạp lại |
| `[WIFI] mat` mãi | AP SmartFarm tắt hoặc kẹt | `mingw32-make pi-ap-restart`; node tự thử lại sau 45 s |
| `"err":["dht"]` | Dây DHT lỏng / DHT hỏng | Kiểm tra J8, thay DHT |
| `BH1750 khong thay` | Đảo SDA/SCL, chưa cấp 3V3 | Đổi 2 dây SDA/SCL trên J7 |
| `"err":["soil"]` | Rút dây / dây đứt | Kiểm tra J9 |
| `"ph":null` | PO không nối hoặc module chưa cấp 5 V | Kiểm tra J12 |
| Relay bật ngay khi cấp điện | Jumper đang ở L hoặc module chỉ kích mức thấp | Chuyển jumper sang H |
| Lệnh tưới bị từ chối `day_limit` | Đã tưới đủ 180 s hôm nay (đúng thiết kế) | Bình thường. Demo cần xóa: `pio run -t erase` rồi nạp lại (xóa bộ nhớ NVS) |
| `cooldown` | Chưa đủ 60 s từ lần tưới trước | Chờ 60 s |
| `no_time` / `expired` | Node chưa lấy được giờ từ Pi / giờ Pi sai | Cho Pi có internet (mục 8) hoặc `mingw32-make pi-net` |
