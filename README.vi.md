# InfiniteFarm

Nhà màng nhỏ mở rộng được từng luống: cắm thêm một node ESP32, bấm **Thêm luống** trên app là xong.
Một **Raspberry Pi 4** treo trên chậu cây với camera xoay (pan-tilt), chạy AI nhận bệnh lá **ngay trên Pi**,
không cần cloud. Mỗi luống có một **node ESP32 trên PCB tự vẽ**, đo không khí, đất, ánh sáng, pH và điều khiển
bơm, mái che. Tất cả hiện trên web app, cài lên màn hình chính iPhone được.

Tên dự án là ý tưởng luôn: smart farm mở rộng vô hạn, mỗi lần thêm một node.

> 🇬🇧 **English:** [README.md](README.md).

![PCB node Rev 1.1](hardware/pcb_node_rev1.1/out/node_esp32-3d-top.png)

Đồ án 2 môn ở Trường ĐH Bách khoa – ĐH Đà Nẵng, tháng 12/2026: **Edge AI** và **Thiết kế hệ thống nhúng & IoT**.
Mình để lại đây cho các bạn khóa sau lấy về làm đồ án, khỏi phải làm lại từ đầu.

## Có gì trong repo

| Phần | Làm gì | Ở đâu |
|---|---|---|
| **Firmware node** (ESP32, PlatformIO) | DHT22, độ ẩm đất, ánh sáng, pH, relay bơm, relay mái che, OLED, 4 nút. MQTT có Last Will, gửi bù khi mất Wi-Fi, lấy giờ từ Pi | [`firmware/node`](firmware/node) |
| **PCB node Rev 1.1** (KiCad) | Vào 12 V, L7805 + TVS + cầu chì tự phục hồi, đế cắm ESP32 DevKit 30 chân, cổng cảm biến, 2 ngõ relay. Có Gerber, BOM, STEP, sơ đồ nguyên lý PDF | [`hardware/pcb_node_rev1.1`](hardware/pcb_node_rev1.1) |
| **In 3D** (CadQuery → STL) | Vỏ hộp node v3 mỏng, cột treo Pi kẹp miệng chậu, pan-tilt 2 servo, hộp mạch hạ áp 5 V | [`hardware/3d_print`](hardware/3d_print) |
| **Trạm Pi** (Python) | Mosquitto + ACL, ghi MQTT vào SQLite, camera quét 6 vùng và tự zoom, AI, web app khách hàng (cổng 8003), dashboard nội bộ (cổng 8005) | [`station`](station) |
| **AI** | 2 tầng: YOLOv8n tìm lá (512 px), rồi YOLOv8n-cls trên từng lá báo *Khỏe / Có bệnh / Không chắc* (lá cà chua, ớt, dưa leo và quả dưa leo), thêm model đoán tên bệnh cà chua. Có script train và đo trên Pi | [`ai`](ai) |
| **Tài liệu** | Step 1–8 của môn (KPI, mô hình, tối ưu cho edge, triển khai, kiểm thử, vòng đời, AI có trách nhiệm), hướng dẫn lắp ráp, báo cáo kiểm thử, kịch bản demo, sơ đồ hệ thống | [`docs`](docs) |

## Hệ thống nối với nhau thế nào

```
[cảm biến] → node ESP32 (PCB Rev 1.1) ──MQTT qua Wi-Fi riêng của Pi "SmartFarm"──► Raspberry Pi 4
  DHT22, đất, ánh sáng, pH     relay bơm, relay mái, OLED          Mosquitto + SQLite
                                                                   camera + AI (NCNN FP16 trên CPU)
                                                                   web app :8003 · dashboard :8005
```

Topic MQTT: `farm/<node>/telemetry` (10 s/lần), `status` (online/offline nhờ Last Will), `event`,
`cmd/pump`, `cmd/profile` (hồ sơ cây theo luống), `cfg`.

## Luật an toàn không bao giờ bỏ

- **AI không bao giờ tự bật bơm.** Bơm chỉ chạy theo luật độ ẩm đất trên node hoặc lệnh tay.
- Firmware giới hạn mỗi lần **20 s**, mỗi ngày **180 s**, nghỉ 60 s giữa 2 lần, dừng khi đất đạt **65 %**.
  Hẹn giờ tắt bơm chạy bằng `esp_timer` phần cứng, không phụ thuộc vòng lặp chính. Lệnh có id và TTL.
- Relay **TẮT khi khởi động**. Không thấy lá, ảnh tối hoặc mờ thì AI báo *Không chắc*, không đoán bừa.

## Số đo thật

| Hạng mục | Kết quả |
|---|---|
| AI 2 tầng trên Pi 4, ảnh 8 MP | P95 **422 ms** (1 lá) / **555 ms** (5 lá), RAM đỉnh **275 MB** |
| Model tìm lá, NCNN FP16 | 6,3 MB, mAP50 **0,936**, P95 258 ms |
| Model lá cà chua v5, NCNN FP16 | 2,9 MB, F1 val **0,853**, P95 51 ms |
| INT8 / tỉa / chưng cất (KD) | Làm đủ cả 3 nhưng không chọn: trên Pi 4 nhanh hơn rất ít mà báo nhầm lá khỏe nhiều hơn |
| Camera quét | 6 vùng khoảng **55 s**, tự zoom ×2 lá nhỏ; xem trực tiếp 640×480 khoảng 12 khung/s qua Wi-Fi |
| Kiểm thử nhúng & IoT | **31 test: 27 Đạt, 2 Đạt định tính, 1 Một phần, 1 Không đạt**, ghi đủ trong [`docs/testing`](docs/testing) |

Bảng đầy đủ: [`docs/steps/step4_toi_uu_edge`](docs/steps/step4_toi_uu_edge) và [`docs/testing/Step6_Testing_IoT.md`](docs/testing/Step6_Testing_IoT.md).

## Bắt đầu

**Firmware node**
1. Cài [PlatformIO](https://platformio.org/) (extension VS Code hoặc dòng lệnh).
2. Chép `firmware/node/include/secrets.h.example` thành `secrets.h`, điền Wi-Fi và mật khẩu MQTT
   (hoặc chạy `python tools/fw_secrets.py`). File `secrets.h` không vào git.
3. `make fw` để biên dịch, `make flash` để nạp, `make mon` xem log Serial.
   Env `bed1` đăng nhập MQTT bằng mật khẩu; env `node` tự đặt tên theo MAC (`n-xxxxxx`), cắm điện là thêm luống được.

**Trạm Pi**
- Raspberry Pi OS 64-bit, Pi Camera, Python 3. Chép thư mục `station/` vào `~/smartfarm` trên Pi.
  `tools/pi_setup.sh` tạo venv có NCNN và OpenCV từ file wheel trong `~/smartfarm/wheels`
  (Pi của mình không có internet; bỏ `--no-index` để cài từ PyPI).
- Cấu hình Mosquitto và ACL: `station/mqtt/`. Dịch vụ: `station/systemd/` và `station/pi/smartfarm-demo.service`.
- Vùng quét và zoom camera: `station/pi/camera_cai_dat.json`.
- Model: `ai/models/` (`.pt`), chuyển sang NCNN bằng `ai/training/export_ncnn.py`. Model nào chạy ở đâu ghi trong
  `ai/models/danh_sach_model.csv`.

**PCB và in 3D**
- Mở `hardware/pcb_node_rev1.1/node_esp32.kicad_pro` bằng KiCad 10. Gerber đặt mạch sẵn:
  `out/node_esp32_gerber_Rev1.1_DAT_HANG.zip`. Danh sách mua linh kiện ở Đà Nẵng: `out/MUA_LINH_KIEN_DA_NANG.md`.
- File STL in được luôn; file `.py` cạnh đó là code CadQuery nếu muốn sửa kích thước.

Hướng dẫn lắp ráp từng bước: [`docs/02_lap_rap_pcb_firmware_wifi.md`](docs/02_lap_rap_pcb_firmware_wifi.md).
Một số tài liệu nháp còn nhắc đường dẫn cũ của thư mục dự án (`90_Code/...`), đọc theo bảng ở trên là ra chỗ mới.

## Không có trong repo

- Ảnh train (khoảng 22 GB). Nguồn: PlantDoc và các bộ ảnh lá công khai trên Kaggle, liệt kê trong
  `ai/training/data_manifest.csv` và tài liệu Step 3.
- Slide bài giảng của thầy, và mọi thứ có mật khẩu, địa chỉ mạng nhà hay mã số sinh viên.

## Gợi ý nếu làm tiếp

- Đổi cảm biến đất điện trở sang loại điện dung (loại điện trở bị ăn mòn).
- Hiệu chuẩn pH bằng dung dịch chuẩn 6,86 / 4,00 (test duy nhất còn "Một phần").
- Thêm cây: mỗi loại cây chỉ là thêm một model tầng 2 và một hồ sơ cây.
- Node chạy pin + pin mặt trời, hoặc ESP-NOW cho luống ở xa Wi-Fi.

## Nhóm

Nguyễn Đăng Quang (mình) cùng Trần Khánh Hưng, Trần Thanh Hải và Võ Phạm Quốc Nguyên.

## Giấy phép

MIT, xem [LICENSE](LICENSE). Cứ lấy dùng, sửa, làm nền cho đồ án, chỉ cần giữ lại phần ghi công.
