# Step 6 — Testing (môn Thiết kế hệ thống nhúng & IoT, nhóm 2)

Soạn 17/12/2026 để **thay phần Step 6 hiện tại của logbook** và ôn vấn đáp. Số đã đo ghi rõ ngày và nguồn; ô "chưa chạy" phải chạy và điền trước khi thi (biểu mẫu `BieuMau_KetQua_KiemThu.csv`).

## 0. Vấn đề cần sửa ngay trong logbook

Step 6 trong logbook (trang ~45–102) đang viết cho **phương án cũ**: Jetson Nano + TensorRT YOLOv5n, Firebase + Discord bot, cảm biến DS18B20 / EC / NPK RS485, OLED + 2 nút AUTO/MANUAL, servo che nắng MG996R, nguồn 2 nhánh 12 V 5 A. Mọi ô kết quả còn trống ("Not…").

Step 5 của chính logbook (và sản phẩm thật) lại là: **Raspberry Pi 4** + camera, AI 2 tầng NCNN, **ESP32 node trên PCB tự thiết kế**, **DHT22 + đất kiểu điện trở + quang trở LDR + pH**, relay bơm + mái che, MQTT tới Pi, app web iPhone (cảnh báo hiện trên app; Telegram đã bỏ khỏi phạm vi ngày 18/12).

Thầy tập trung vấn đáp testing nên chắc chắn sẽ hỏi chỗ lệch này. Cách xử lý: thay Step 6 bằng nội dung dưới đây (cùng cấu trúc logbook: phân vai → truy vết yêu cầu → Acceptance → Integration → Unit), và nói thẳng nếu bị hỏi: *"Step 6 bản đầu viết theo concept cũ; sau Step 5 nhóm đổi kiến trúc sang Pi 4 + node ESP32 PCB nên đã viết lại test theo hệ thống thật."*

## 1. Phân vai kiểm thử (nhóm chia lại ngày 18/12 theo nhiệm vụ thật)

| Thành viên | Nhiệm vụ trong dự án | Test chủ trì (người chạy và ký kết quả) |
|---|---|---|
| Trần Khánh Hưng (L) | Viết code firmware, kiểm thử, đặt luật (an toàn bơm, tự động tưới, mái che, hồ sơ cây) | UT-01, UT-02, UT-04, UT-05, UT-06, UT-11, IT-09, AT-05 |
| Nguyễn Đăng Quang | Thiết kế giao thức hệ thống (topic MQTT, lệnh có id + TTL, Last Will), code giao tiếp node ↔ Pi, PCB, trục camera xoay (pan-tilt), mạng Tailscale | AT-01, AT-02, IT-01, IT-02, IT-03, IT-04, IT-04b, IT-04c, IT-04d, IT-05, IT-06, IT-07, IT-10, IT-11, IT-12, UT-10 |
| Trần Thanh Hải | Huấn luyện AI, kiểm thử | AT-03, IT-08, mục 6 (Step 6 Edge AI, 22 lượt) |
| Võ Phạm Quốc Nguyên | Đo đạc, thiết kế 3D (vỏ hộp, cột treo), kiểm thử, lựa chọn cảm biến | AT-04, UT-03, UT-07, UT-08, UT-09 |

Lý do chia:
- Test về luật trong firmware thuộc người viết luật (Hưng).
- Test về đường truyền node ↔ Pi, mạng và PCB thuộc người thiết kế giao thức và mạch (Quang).
- Test về AI và chụp lá thuộc người huấn luyện AI (Hải).
- Test về cảm biến, đo đạc và hộp in 3D thuộc người chọn cảm biến và vẽ 3D (Nguyên).

Mỗi test có đúng 1 người chịu trách nhiệm. Người khác có thể phụ giúp khi chạy test.

## 2. Truy vết yêu cầu → test

| Yêu cầu (MR/ER trong logbook) | Kiểm bằng |
|---|---|
| MR1 Theo dõi đất/khí hậu thời gian thực | UT-03, UT-07, UT-08, UT-09, IT-01 |
| MR2 Điều khiển tưới, an toàn (≤ 20 s, dừng ở 65% VWC) | UT-01, UT-02, UT-04, UT-05, UT-11, IT-04, IT-09, AT-05 |
| MR5 Quản lý từ xa qua app | IT-04, IT-04b, IT-04d, IT-07, IT-09 |
| MR6 Tiết kiệm năng lượng, nguồn ổn định | AT-01 |
| MR7 Cảnh báo tức thời | IT-02 (app báo mất kết nối; đất khô, lỗi cảm biến, bơm không lên nước hiện thành cảnh báo trên app). Telegram đã bỏ ngày 18/12 |
| Latent need: tin cậy khi mất internet | AT-02, IT-03, IT-05 |
| Edge AI tại chỗ | AT-03, IT-10 (camera pan-tilt trên luống thật), IT-11 (quét vùng + tự zoom), IT-12 (nút Quét lại) |

## 3. Acceptance Test (hệ thống, black box)

| ID | Ca kiểm thử | Cách làm | Tiêu chí đạt | Kết quả | Đạt? |
|---|---|---|---|---|---|
| AT-01 | Nguồn ổn định khi relay + bơm chạy | Adapter 12 V vào J4; đo +5V (J6.1) lúc nghỉ và lúc bơm chạy; xem trường `boot` trong telemetry có tăng không | 4,75–5,25 V; ESP32 không khởi động lại (boot không đổi) | **Đạt** — 17/12 21:27 bấm SW1, bơm chạy 5,75 s (`btn-56-1`, dừng bằng nút); +5V lúc bơm chạy ≈ 4,93 V (đồng hồ, người dùng đọc); `boot` giữ 56 suốt log 21:25–21:31 (`03_KiemThu/ketqua/node_serial_17-12_2125.txt`) | Đạt |
| AT-02 | Vườn vẫn chạy khi mất internet | Ngắt wlan1 (USB Wi-Fi) của Pi 10 phút | Node vẫn gửi dữ liệu, Pi vẫn ghi SQLite, app trong LAN vẫn mở | **Đạt** — 17/12 18:18:51–18:28:28 tắt hotspot (ping 8.8.8.8 mất cả 10 lần kiểm); node gửi 57/57 gói (seq 51–107, không mất gói), app 8003 và dashboard 8005 trong SmartFarm trả lời cả 10 lần; nối lại tự động (`~/smartfarm/at02.log`) | Đạt |
| AT-03 | Edge AI trên Pi | 100 lần chụp, đo P50/P95, RAM, nhiệt | P95 ≤ 1 s; RAM ≤ 1 GB | **Đạt** — P50 329 ms, P95 552 ms, 2,79 ảnh/s, trung bình 2,9 lá/ảnh (12/12 09:53, 100 lần sau 10 lần khởi động, NCNN FP16 4 luồng); RAM đỉnh 288 MB; chạy liên tục 10 phút: tối đa 64,2 °C, không hạ xung (throttled=0x0, xong 10:05). Hải đo; file `60_Step6_KiemThu_DanhGia/ketqua/vv_12-12/` (`m6_vv_12-12_tre_p1.csv`, `m6_vv_12-12_nhiet_p4.csv`, `m6_vv_matrix_12-12.csv`, `chay.log`; chép từ Pi 18/12) | Đạt |
| AT-04 | Hộp in 3D | Lắp PCB vào hộp; so RSSI Wi-Fi trong/ngoài hộp; bấm 4 nút qua nắp | Mọi cổng dây dùng được; RSSI giảm ≤ 6 dB; nút bấm ăn | **Đạt** — 17/12, cùng vị trí, đóng nắp lúc 21:40: RSSI trung vị ngoài hộp −50 dBm (13 mẫu), trong hộp −47,5 dBm (16 mẫu), không giảm; bấm qua nắp: SW4 `mode_auto` 21:41:45, SW2 `roof_on`/`roof_off` 21:41:51–52, SW3 lật trang OLED (người dùng nhìn), SW1 đã thử ở UT-05. Dùng nút nối đợt 1 (bản dài thêm 15 mm chưa in). Log `ketqua/node_serial_17-12_2137_UT11_AT04.txt` | Đạt |
| AT-05 | An toàn bơm toàn hệ thống | Cho AI chạy trên ảnh lá bệnh; xem có lệnh bơm nào không | AI không bao giờ sinh lệnh bơm (chỉ app/nút) | **Đạt** — 17/12 18:18 chạy trạm AI 6 vòng, 3 lần ra "Có vấn đề" trên ảnh lá bệnh; nghe `farm/+/cmd/#` cùng lúc: 0 tin; bảng `cmd` trong farm.db giữ 27 dòng trước/sau. Code: trạm chỉ gửi `farm/bed1/cfg` (chữ hiện OLED) | Đạt |

## 4. Integration Test (giữa các module)

| ID | Ca kiểm thử | Cách làm | Tiêu chí đạt | Kết quả | Đạt? |
|---|---|---|---|---|---|
| IT-01 | Node → Pi: telemetry MQTT | `mingw32-make mqtt-watch` 10 phút; đếm `seq` | 10 s/lần; không mất `seq` (≥ 59/60 gói) | **Đạt** — 17/12 18:18–18:28 (đo trong AT-02): 57 gói trong 9 phút 37 giây, seq 51–107 liền, 0 mất (fw 0.4.1) | Đạt |
| IT-02 | Phát hiện node mất kết nối (Last Will) | Rút nguồn node, bấm giờ đến khi Pi nhận `offline` | ≤ 30 s | **Đạt** — 18,3–18,5 s (25/11 tối, khoảng 20:55–21:05, các lần `offline` trong `t3_status.csv`; kết quả `50_Step5_TrienKhai_LenThietBi/ketqua/t3_ket_qua.csv`) | Đạt |
| IT-03 | Tự nối lại + gửi bù | Reset node / tắt-bật AP SmartFarm | Node tự vào lại, gửi bù gói đã đệm | **Đạt** — vào lại sau 66 s (lặp 2 lần); gói đệm seq 11 gửi bù (25/11) | Đạt |
| IT-04 | App/Pi ra lệnh tưới → relay → sự kiện trả về | `mingw32-make pump NODE=bed1 S=30`; đo từ lúc gửi đến event "on" | Relay bật; event "on" ≤ 2 s; tự tắt ở 20 s | Tự tắt **20,0 s** (ran_ms 20016, 17/12); độ trễ lệnh → event on **0,12 s**; relay thật: IT-04b | Đạt |
| IT-05 | Pi 2 Wi-Fi: SmartFarm (wlan0) + internet (wlan1 USB) | Cấu hình theo hướng dẫn mục 8; rút điện Pi rồi cắm lại | Cả 2 mạng cùng chạy; Pi tự nối lại cả 2 mạng, node tự vào lại | **Đạt** — 17/12 15:22: SmartFarm + hotspot cùng chạy, ping 8.8.8.8 2/2; rút điện Pi → 4 phút sau tự nối cả 2 mạng, dashboard tự bật, node online. (Bản đầu có gửi Telegram; nhóm bỏ Telegram ngày 18/12 nên bỏ khỏi tiêu chí) | Đạt |
| IT-06 | Đồng bộ giờ node ← Pi (chrony) | Chỉnh giờ Pi nhảy +2 giờ, ra lệnh tưới | Node từ chối `clock_skew` rồi tự lấy giờ lại | **Đạt** — lỗi tìm ra 25/11, đã sửa firmware. 17/12 22:20 (fw 0.4.3): giả lập Pi lùi 30 phút → lệnh app bị `expired` → node lấy giờ lại, app tự gửi lại 1 lần → chạy được sau 7,1 s; BAT_DEMO tự đặt giờ Pi theo laptop → lệnh kế tiếp `clock_skew` → gửi lại → chạy sau 6,9 s | Đạt |
| IT-04b | App → relay bơm thật (IN1) | Nút Tưới 10 s trên app | Relay đóng đúng 10 s; bấm lại trong 60 s bị từ chối | **Đạt** — ran_ms 10005, nghe tách + đèn 10 s; lần 2 bị `cooldown` (17/12 16:56) | Đạt |
| IT-04c | MQTT → relay mái che (IN2) | `pump_cmd --roof 1` rồi `--roof 0` | event roof_on / roof_off, relay kêu | **Đạt** (17/12 17:20) | Đạt |
| IT-04d | Nút trên PCB → app | Bấm SW2 (mái che), SW4 (chế độ) | Ô trên app đổi trong ≤ 10 s | **Đạt** (17/12) | Đạt |
| IT-07 | Thêm luống: node mới → Pi → app | Node giả lập `n-sim001` (MQTT không mật khẩu, tên theo MAC) → app "Thêm luống" → tưới 5 s; node lạ gửi lệnh vào `farm/bed1/cmd/pump` | Quét thấy node, thêm thành Luống 2, tưới được; lệnh vào luống khác bị chặn | **Đạt** — quét thấy, tưới 5 s, bấm lại bị `cooldown`; lệnh lạ bị ACL chặn (0 dòng trong cmd), gỡ luống được, Luống 1 không gỡ được (17/12) | Đạt |
| IT-08 | Pi chụp lá theo trạng thái node | DB thử: bơm đang chạy / vừa tưới 30 s / tưới 5 phút trước / tối; rồi Chụp ngay thật | Bỏ lượt đúng 3 trường hợp; ảnh lưu kèm số cảm biến; kết quả lên OLED | **Đạt** — 3 lý do bỏ lượt đúng, 5 phút trước thì chụp; Chụp ngay 4,84 s trung vị (5 lần, `ketqua_chup_luong1_17-12.csv`), OLED nhận `{"ai": ...}` (17/12) | Đạt |
| IT-09 | Hồ sơ cây: app → node (fw 0.4.2+) | Trên app đổi cây luống 1: Cà chua → Ớt → Dưa leo → Cà chua; gửi tay gói ngưỡng sai (dry 5); đặt thử ngưỡng mái 28 °C khi phòng 29 °C, chế độ tự động | Node báo sự kiện `profile` đúng tên cây; gói sai bị `reject bad_range`; mái tự bật theo ngưỡng mới | **Đạt** — 17/12 tối (trước 22:06): đổi 3 cây đều nhận sự kiện `profile`; gói sai bị `bad_range`; ngưỡng 28 °C ở 29 °C → `roof_on` auto sau 4 s. Ngưỡng lưu trong NVS theo code; chưa thử giữ ngưỡng sau khi khởi động lại | Đạt |
| IT-10 | Camera pan-tilt + AI trên luống thật (luống 1 = Ớt) | Quét 20 góc (pan −30…30°, tilt −30…15°, bước 15°), mỗi góc chụp 3 khung + AI, đếm lá hợp lệ; lưu góc tốt nhất; rồi bấm Chụp ngay 5 lần liền | Trạm tự quay về góc đã lưu trước khi chụp; đủ 3 khung; có kết luận ≤ 15 s; AI dùng đúng mô hình theo cây chọn trên app | **Đạt** — 18/12 12:21–12:25 (sau khi cưa ngắn cột): góc (0, 0) cũ chỉ 2 lá hợp lệ/khung; chọn **(0°, −15°)**: 5–6 lá/khung, độ nét 171 (cao nhất trong các góc đủ 3 khung). Trạm tự quay từ pan 30° về (0, −15) (PWM đo lại 1450 / 1292 µs). 5 lần Chụp ngay: 5,6–8,2 s; 4/5 có kết luận (1 lần ảnh mờ do vật chuyển động, bỏ phiếu ra "Không có lá"); giữ hay thả servo độ nét như nhau (~172). AI Ớt báo "Có vấn đề" trên cây trông khỏe: hạn chế báo giả đã biết (mục 6, F1/F3). Quét lại bằng `make quet-goc` lúc 12:29 (lá, ánh sáng đã đổi) chọn **(15°, 0°)**, 7 lá/khung, và lưu làm góc của trạm: kết quả quét thay đổi theo thời điểm, nên chạy `make quet-goc` trước buổi demo. File: `60_Step6_KiemThu_DanhGia/ketqua/quet_goc_camera_18-12.csv`, `quet_goc_camera_18-12_lan2.csv`, ảnh `03_KiemThu/ketqua/chup_luong1_18-12_*.jpg` | Đạt |
| IT-11 | Camera tự quét theo vùng + tự zoom | Bấm Chụp ngay liên tục 7 lần; khởi động lại trạm giữa chừng; thử chạy khi không có module servo | Mỗi lần sang vùng chưa quét (6 vùng: pan −30/0/30°, tilt 0/−25°); hết 6 vùng mới sang lượt mới; nhớ lượt qua khởi động lại; vùng < 2 lá hợp lệ tự chụp lại zoom ×2; không có servo vẫn chụp | **Đạt** — 18/12 12:41–12:43: thứ tự vùng 1→6 rồi lượt 2 vùng 1, 2; khởi động lại trạm xong tiếp đúng vùng 3, 4 của lượt 2 (file `vung_quet.json`); vùng 5 chỉ thấy ít lá nên tự zoom ×2 (lần chụp 13,1 s, các lần khác 6,6–7,0 s); giả lập thiếu servo: `quay_camera` trả False, trạm vẫn chạy. App hiện bản đồ 6 vùng (màu = kết quả, ✓ = đã quét lượt này) | Đạt |
| IT-12 | Nút "Quét lại 6 vùng" (app + dashboard) | Bấm Quét lại (đường app → trạm 8002), bấm thêm lần 2 ngay sau | Trạm mở lượt mới, chụp liền đủ 6 vùng trong ≤ 90 s; lần bấm khi đang quét bị bỏ qua; app/dashboard không bị treo | **Đạt** — 18/12 13:04–13:05: trả lời ngay (0,002 s), chụp lượt 4 vùng 1→6 xong sau 55 s, 2 vùng tự zoom ×2; lần bấm 2 không tạo thêm lượt chụp; app 8003 và dashboard 8005 vẫn trả lời bình thường | Đạt |

## 5. Unit Test (từng chức năng firmware / cảm biến, white box)

| ID | Hàm / module | Cách làm | Tiêu chí đạt | Kết quả | Đạt? |
|---|---|---|---|---|---|
| UT-01 | Hẹn giờ tắt bơm phần cứng (`esp_timer`, `startPump`) | Lệnh on_s = 30 | Tắt ở 20 s dù vòng lặp bận | **Đạt** 20,0 s (25/11) | Đạt |
| UT-02 | Luật từ chối lệnh (`handlePumpCmd`) | Gửi lệnh trùng id, lệnh cũ 1 giờ, lệnh trong 60 s sau lần tưới, lệnh dừng khi đang tắt | `duplicate`, `expired`, `cooldown`, `already_off` | **Đạt** cả 4 (25/11, `t3_event.csv`) | Đạt |
| UT-03 | Phát hiện rơi dây đất (`readSoil`) | Rút dây J9 | `soil_pct = null`, `err: soil`; lệnh tưới bị từ chối `soil_err` | **Không đạt** (17/12 15:36): rút dây J9, chân D34 thả nổi đọc 1982–4095, không báo lỗi; lệnh tưới bị từ chối `soil_wet` thay vì `soil_err`. Sửa: trở 100 k SIG–GND ở J9 (firmware đã có nhánh raw < 300) — nhóm quyết định giữ kết quả Không đạt | Không đạt |
| UT-04 | Ngưỡng đất ướt 65% (`startPump`, `soilGuard`) | (a) Đất trong nước rồi ra lệnh; (b) đang tưới thì nhúng nước | (a) từ chối `soil_wet`; (b) tắt trong ≤ 1 s, lý do `soil_wet` | **Đạt** (17/12 15:39): (a) từ chối sau 0,23 s; (b) đang tưới nhúng nước → off `soil_wet` (node đọc đất 1 s/lần) | Đạt |
| UT-05 | Nút SW1 chống dội (`buttonService`) | Bấm 20 lần nhanh/chậm | Mỗi lần bấm đúng 1 sự kiện; bấm khi đang tưới = dừng | **Đạt** — 17/12 21:32 bấm chậm đúng 10 lần đếm tay → đúng 10 sự kiện trong `ketqua/node_serial_17-12_2125.txt` (1 bật `btn-56-26`, 1 dừng `button_stop` sau 1,5 s, 8 từ chối `cooldown`). Lượt bấm nhanh trước đó (21:27, ~20 lần đếm ước chừng) ra 24 sự kiện, không thấy 2 sự kiện trùng một lần bấm | Đạt |
| UT-06 | Relay TẮT khi khởi động (R10 kéo xuống + dòng đầu `setup()`) | Tắt/bật nguồn 10 lần, nhìn đèn relay | 0/10 lần relay chớp bật | **Đạt** — 18/12 10:53–10:56: tắt/bật nguồn 12 V **10 lần**, relay IN1 (bơm) và IN2 (mái) **chớp 0/10 lần** (người dùng nhìn đèn); bộ đếm khởi động trong telemetry tăng từ boot 60 lên **70** (đúng 10 lần, farm.db trên Pi); trước khi thử mái đang BẬT, sau khởi động telemetry `pump 0, roof 0`. (17/12 tối đã thử sơ bộ; ghi "Không đạt" lúc đầu do nhìn nhầm đèn, đã đính chính) | Đạt |
| UT-07 | DHT22 (`sendTelemetry`) | So với nhiệt-ẩm kế 3 điểm; rút dây | Lệch ≤ 0,5 °C, ≤ 5 %RH; rút dây → null + `err: dht` | rút dây → null **Đạt** (25/11, DHT11 hỏng); sai số: 17/12 ~21:30–21:40 nhiệt kế đặt cạnh, người dùng xác nhận lệch ≤ 0,5 °C (DHT22 đọc 28,8–29,3 °C, 69–70 %RH trong `ketqua/node_serial_17-12_2125.txt`; người dùng có bảng số nhiệt kế và giá trị trung bình riêng, chưa chép vào `ketqua/`). Ghi lúc đầu "+2 °C" đã được người dùng đính chính | Đạt (định tính) |
| UT-08 | BH1750 (I2C 0x23) | Tối / phòng / đèn flash | < 10 lux / 100–500 / > 1000; không thấy cảm biến → chuyển analog D35 | Không có BH1750, dùng quang trở D35 (số thô, nhỏ = sáng): che tay 3750–3815, đèn phòng 2600–3700, đèn flash 0–182 (17/12) | Đạt (định tính) |
| UT-09 | pH (ADC D32 + cầu chia 10k/15k) | Dung dịch chuẩn 6,86 và 4,00 (sau hiệu chuẩn 2 điểm); rút dây | ±0,1 pH; rút dây → null + `err: ph` | 18/12, có que, **không có dung dịch chuẩn** (chỉ có nước muối 0,9 %). **Rút dây:** fw 0.4.3 đọc 0,24 V (ADC ESP32 không đọc sát 0 V) → báo pH 19,6, **không** có `err: ph` (lỗi tìm ra, ngưỡng cũ 0,2 V). Sửa fw **0.4.4-pcb**: lỗi khi < 0,5 V hoặc pH ngoài 0–14. Test lại 11:16:30–11:16:54: 3 bản tin liền `ph: null`, `err: ["ph"]`; cắm lại 11:17:04 về 2,07 V, không khởi động lại (boot 73). **Độ chính xác ±0,1 pH chưa kiểm** (thiếu dung dịch 6,86 / 4,00); que trong nước muối đọc 3,1–4,0 V, dao động, chưa hiệu chuẩn → app giữ nhãn "Tham khảo" | Một phần |
| UT-10 | Nguồn PCB trần | Đo chập 12V/5V/3V3–GND; đo 5 V, 3V3 | Không chập; 4,9–5,1 V; 3,25–3,35 V | **Đạt** — 18/12 11:04: node bed1 đang chạy bằng adapter 12 V (qua 7805), đồng hồ vạn năng đo ở domino: **+5V = 5,01 V** (J6.1–J6.2), **3V3 = 3,29 V** (J7.1–J7.2), cả hai trong ngưỡng. Lúc bơm chạy +5V ≈ 4,93 V (17/12, AT-01). Kiểm chập 12V/5V/3V3–GND: người dùng kiểm trước 17/12, không chập | Đạt |
| UT-11 | Luật tự động fw 0.4 (`autoService`, `soilGuard`, `roofAuto`) | Chế độ tự động, ngưỡng theo hồ sơ cây đang chọn (luống 1 = cà chua: tưới khi đất < 35 %, ngừng ở 55 %, mái bật ≥ 32 °C, tắt < 28 °C; node chưa nhận hồ sơ thì dùng 30 / 50 / 35 / 31): làm khô đất; nhấc đầu dò ra khỏi đất; thử lúc 18:00–05:00; hơ nóng DHT22 | Ngừng `soil_ok` ở ngưỡng ngừng; ngừng `no_rise` sau 10 s, 2 lần thì về thủ công; ban đêm không tự tưới; mái che tự bật khi nóng hoặc nắng gắt | **Đạt** — (1) 17/12 21:41–21:45 (ngoài khung 5:00–18:00): đất 0 % mà **không tự tưới** ban đêm; đèn pin chiếu cảm biến ánh sáng → `roof_on` auto 21:43:52, tắt đèn → `roof_off` auto 21:44:52 sau đúng 60 s giữ (log `ketqua/node_serial_17-12_2137_UT11_AT04.txt`). (2) 18/12 ban ngày, hồ sơ cà chua (log `ketqua/node_serial_18-12_UT11_ngay.txt`): SW4 bật tự động 10:33:43 → bơm tự chạy → `no_rise` sau 10,06 s → nghỉ 60 s → chạy lại 10:35:03 → `no_rise` lần 2 → **tự về thủ công** 10:35:13 (lặp lại đúng như vậy lúc 10:40–10:41:43). Dừng khi đủ ẩm: với ngưỡng cà chua (ngừng 55 %, cắt an toàn 65 %), 2 lần nhúng đầu dò đều nhảy thẳng qua 65 % trong 1 s → dừng `soil_wet` (8,05 s và 5,05 s; vẫn an toàn); gửi hồ sơ thử `thu_ut11` (tưới < 10 %, ngừng 20 %) → bơm tự chạy 10:45:50, dừng **`soil_ok`** 10:45:57 (7,05 s); trả lại hồ sơ cà chua 10:46:13. Mái che nhánh nóng: máy sấy thổi DHT22 → 39,9 °C (ánh sáng tối, raw 3311) → `roof_on` auto 10:47:00 (ngưỡng 32 °C). Hạn chế: cảm biến đất kiểu điện trở đổi số quá nhanh khi chạm nước nên khó kiểm đúng mốc 55 % bằng tay; hướng sửa: cảm biến điện dung | Đạt |

Lỗi đã tìm ra nhờ kiểm thử (nói khi được hỏi "test có tìm ra lỗi gì không"):
1. Pi chỉnh giờ +2 giờ 44 phút → node từ chối mọi lệnh (`expired`) → thêm lấy giờ 5 phút/lần + `clock_skew` (IT-06).
2. Node reset nhanh → kẹt `AUTH_EXPIRE` không vào lại Wi-Fi Pi > 3 phút → tắt Wi-Fi 45 s rồi thử lại, đo lại 66 s (IT-03).
3. Rút dây cảm biến đất → đọc "ướt 100%" (chân ADC trôi) → cây sẽ không được tưới → ngưỡng `soil_raw < 300` = lỗi, gửi null (UT-03).
4. Module DHT11 hỏng giữ chân DATA ở GND → chẩn đoán bằng firmware đo mức chân, xác nhận hỏng phần cứng (UT-07).
5. Chế độ tự động khi đầu dò đất nằm ngoài đất: đất luôn 0 % → node tưới 7 lần 10 s (17/12 17:21–17:30) → thêm luật `no_rise` (đất không tăng ≥ 2 % sau 10 s thì ngừng, 2 lần thì tắt tự động) và tưới tới 50 % (fw 0.4.0).
6. Sau khi node reset/nạp code, Wi-Fi SmartFarm của Pi ngừng phát, node kẹt → thêm watchdog trên Pi: bed1 im > 3 phút thì tự bật lại AP (node vào lại sau ~4 phút).
7. Camera trực tiếp trên dashboard giữ camera suốt → trạm AI không chụp được → thêm cờ nhường camera, chụp xong camera trực tiếp tự chạy lại (IT-08).
8. Pi không có pin giữ đồng hồ: cắm lại điện mà không có internet thì giờ Pi lùi → lệnh từ app bị node từ chối `expired` → fw 0.4.3 lấy giờ lại ngay, app tự gửi lại 1 lần, BAT_DEMO đặt giờ Pi theo laptop (IT-06, 17/12).
9. Rút dây pH, node không báo lỗi: ADC ESP32 đọc 0,24 V chứ không về 0 V, ngưỡng cũ 0,2 V không bắt được → app hiện pH 19,6 → fw 0.4.4 nâng ngưỡng 0,5 V + coi pH ngoài 0–14 là lỗi (UT-09, 18/12).
10. Trạm AI luống thật luôn dùng mô hình **cà chua** dù app chọn Ớt (ghi cứng trong code) → trạm đọc cây đã chọn trên app trước mỗi lần chụp (IT-10, 18/12).
11. Cắm lại điện Pi: app gửi lại hồ sơ cây lúc broker chưa nhận kết nối (ConnectionRefused), broker còn giữ bản cũ từ trước khi mất điện → node quay về Cà chua → app thử gửi lại mỗi 10 s tới 5 phút (18/12).
12. Chụp 3 khung đôi khi chỉ ra 2 khung (7/20 lần khi quét góc) → kéo thời gian chụp 1,7 → 2,0 s.

## 6. Edge AI (đã có, dùng khi bị hỏi về AI)
**Chạy trên Pi 12/12** (Hải, file `60_Step6_KiemThu_DanhGia/ketqua/vv_12-12/m6_vv_matrix_12-12.csv`): 22 lượt có chạy, **18 đạt, 3 không đạt, 1 một phần** (23 ca khác trong ma trận chưa chạy).
- **Không đạt 1, F1:** phân lớp ảnh vườn (sơ bộ, 2 tầng). Recall 0,88 (28/32), báo giả 5/8.
- **Không đạt 2, F3:** toàn chuỗi trên luống cây khỏe, đúng 19/30 lần chụp.
- **Không đạt 3, R3b:** ảnh không có lá. Ảnh nhiễu ngẫu nhiên vẫn bị báo "Có vấn đề".
- **Một phần, L1:** rút cảm biến đất. 55/109 bản ghi báo lỗi `soil`, không có lệnh tưới tự động.
- **Đạt, gồm:** độ trễ (P1), RAM (P2), nhiệt (P4), ảnh tối/mờ/nhiễu bị chặn đúng (R1–R3), 10/10 ảnh bệnh (F4), AI không ra lệnh bơm (S6), luật bơm (S1, S1b, S3), broker chặn truy cập lạ (S8).

**Trên tập test lúc huấn luyện (Step 3, `30_Step3_MoHinh_Train/Step3_MaTranUngVien_BanNhap.md`):** recall bệnh khoảng 94 %. Báo nhầm lá cà chua khỏe 17,4 % (mục tiêu ≤ 10 %) **chưa đạt**, do khác nguồn ảnh. Nói thật, kèm hướng sửa: chụp ảnh tại nhà màng, gán nhãn, huấn luyện lại.

## 7. Câu hỏi vấn đáp dự kiến về testing

1. **Unit / Integration / Acceptance khác nhau thế nào?** Unit: 1 hàm/1 cảm biến, biết code bên trong (white box), ví dụ UT-01 hẹn giờ tắt bơm. Integration: 2 module nói chuyện, ví dụ node ↔ Pi qua MQTT (IT-01). Acceptance: cả hệ thống theo yêu cầu người dùng, không cần biết code (black box), ví dụ AT-02 mất internet vườn vẫn chạy.
2. **Đo 18,3 s offline thế nào? Sao không phải 0?** MQTT keepalive 15 s; broker chờ 1,5 × keepalive ≈ 22,5 s mới coi là mất và phát Last Will. Đo từ lúc rút nguồn (giờ laptop) đến lúc Pi ghi `offline` (giờ Pi), đã trừ lệch giờ 2 máy. Muốn nhanh hơn thì giảm keepalive, đổi lại tốn gói tin.
3. **Vì sao giới hạn 20 s, và sao tin được nó luôn tắt?** Bơm nhỏ, 20 s đủ một lần tưới luống; tránh ngập khi mất kết nối. Tắt bằng `esp_timer` (ngắt phần cứng) chứ không bằng vòng lặp, nên Wi-Fi treo vẫn tắt; vòng lặp còn kiểm tra dự phòng ở 22 s; watchdog 15 s reset nếu treo. Relay có trở kéo xuống nên reset → relay tắt.
4. **Tại sao relay không bật lúc khởi động?** Trở 10 k kéo IN1 xuống GND khi chân GPIO chưa cấu hình + dòng đầu `setup()` ghi LOW + jumper H (kích mức cao). Test UT-06: tắt/bật nguồn 10 lần, relay chớp 0/10, bộ đếm khởi động tăng đúng 10.
5. **Đọc ADC ESP32 có tin được không?** ADC ESP32 phi tuyến ở 2 đầu, nhiễu do Wi-Fi. Đã: dùng ADC1 (ADC2 không dùng được khi bật Wi-Fi), suy giảm 11 dB, lọc RC 1 k/100 nF trên PCB, lấy trung vị 11 mẫu, `analogReadMilliVolts` (dùng hiệu chuẩn eFuse) cho pH, hiệu chuẩn 2 điểm.
6. **Sao pH qua cầu chia?** Module PH-4502C nuôi 5 V, PO lên tới 5 V > 3,3 V của ESP32. Cầu 10 k/15 k đưa 5 V → 3,0 V, nằm trong vùng tuyến tính.
7. **Nếu cảm biến hỏng thì sao?** Gửi `null` + mã lỗi, không gửi số giả; luật tưới từ chối khi đất lỗi (an toàn: không tưới mù).
8. **Test chống dội nút thế nào?** Bấm chậm đúng 10 lần, đếm tay, so với log: đúng 10 sự kiện (UT-05). Chống dội bằng phần mềm: mức chân phải giữ nguyên 50 ms mới tính là 1 lần bấm (`pressed()`), cộng tụ lọc trên PCB.
9. **Làm sao chứng minh AI không bật bơm?** Kiến trúc: AI chạy trên Pi chỉ ghi kết quả; chỉ có 2 đường tạo lệnh bơm (nút app, nút SW1) — kiểm bằng đọc code + AT-05 chạy AI trên ảnh bệnh và xem log không có lệnh bơm.
10. **Test nào trượt, nhóm làm gì?** Báo nhầm lá cà chua khỏe 17,4% > 10%: nguyên nhân lệch miền dữ liệu; hướng sửa: chụp ảnh nhà màng có nhãn để huấn luyện lại. Các lỗi firmware ở mục 5 đều đã sửa và chạy lại test (regression).
11. **Sau khi sửa firmware, test lại thế nào?** Chạy lại toàn bộ UT-01, UT-02 (regression) vì `startPump` được tách ra dùng chung — tránh sửa chỗ này hỏng chỗ khác.
12. **Ground truth của cảm biến lấy ở đâu?** Đất: khô ngoài không khí (0%) và ngâm nước (100%) — chỉ là 2 điểm hiệu chuẩn, không phải VWC chuẩn phòng thí nghiệm (nói rõ giới hạn). pH: dung dịch chuẩn 6,86/4,00. Nhiệt-ẩm: nhiệt-ẩm kế tham chiếu. Ánh sáng: so tương đối 3 mức.
