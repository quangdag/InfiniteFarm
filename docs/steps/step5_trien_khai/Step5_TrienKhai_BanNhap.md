# Step 5 — Deployment to Edge Device (BẢN NHÁP để tư vấn 21/11)

Điểm Proposal V2: **2/4**. Thầy yêu cầu (nhận xét V2): chốt chia MCU / máy Edge / cloud; mô tả giao thức, đệm dữ liệu, hành vi khi lỗi, an toàn cơ cấu chấp hành; vẽ Deployment Architecture tới mức thi công được; chốt thiết bị/runtime chính + dự phòng; kiểm tra tương thích camera/driver/toán tử; mô tả chạy offline, watchdog, đường cập nhật; có software stack + resource budget.

## 5.0 Chia việc giữa các tầng thiết bị
| Tầng | Thiết bị | Làm gì | Không làm gì |
|---|---|---|---|
| MCU (mỗi luống) | ESP32 DOIT DevKit V1 30 chân trên PCB SubModule Rev 1.0 (nguồn 12–24 V → 5 V) | Đọc cảm biến, lọc nhiễu, **luật tưới + giới hạn an toàn bơm**, đệm số đo khi mất Pi | Không chạy AI ảnh |
| Máy Edge (1 trạm) | Raspberry Pi 4 4GB | Camera + pan-tilt, AI 2 tầng, MQTT broker, cơ sở dữ liệu, API + app, luật cảnh báo | **Không điều khiển bơm trực tiếp**; chỉ gửi lệnh tay của người dùng (có TTL) |
| Cloud | Không dùng cho AI hay lưu trữ | Tailscale chỉ làm đường HTTPS cho iPhone truy cập từ xa | Không gửi ảnh lên cloud |
Lý do không dùng cloud: nhà màng thường mạng yếu; ảnh ở lại tại chỗ; không tốn phí. Khi mất internet, hệ thống vẫn chạy đủ trong mạng nội bộ.

## 5.1 Chuyển mô hình sang định dạng chạy trên Pi
| Mô hình | Huấn luyện | Định dạng chính | Dự phòng | Tham số chuyển đổi cần ghi lại |
|---|---|---|---|---|
| Tầng 1: YOLOv8n tìm lá (1 lớp) | PyTorch (Colab/PC) | **NCNN** (`ultralytics export format=ncnn`) | TFLite INT8 (`format=tflite int8`), ONNX Runtime | imgsz (512 hoặc 640), FP32/FP16/INT8, tập ảnh hiệu chuẩn INT8, phiên bản ultralytics/ncnn |
| Tầng 2: phân lớp Khỏe/Bệnh mỗi cây (224×224) | PyTorch | NCNN hoặc TFLite | ONNX Runtime | như trên + ngưỡng "Không chắc chắn" |
- Xuất mô hình trên PC (Pi chỉ chạy suy luận), chép sang Pi kèm file `model_card.json`: tên, phiên bản, ngày, định dạng, độ chính xác, imgsz, tham số lượng tử, mã băm SHA-256.
- Đặt tên: `leafdet_v<số>_<định dạng>_<độ chính xác>_<imgsz>`, ví dụ `leafdet_v2_ncnn_fp16_512`.
- Kiểm tra sau chuyển đổi: chạy cùng 50 ảnh test bằng .pt (PC) và NCNN (Pi), so khung/nhãn → sai lệch mAP/accuracy ≤ 1 điểm.

## 5.2 Tích hợp vào phần mềm trên Pi
Luồng xử lý (mức thi công):
```
Pi Camera (Picamera2/libcamera) → kiểm tra chất lượng ảnh (độ sáng, độ nét Laplacian)
  → tiền xử lý (letterbox về imgsz, RGB, chuẩn hóa giống lúc train)
  → NCNN: YOLOv8n tìm lá → cắt tối đa 8 lá lớn nhất
  → NCNN/TFLite: phân lớp Khỏe/Bệnh theo cây của luống (+ tên bệnh cho cà chua)
  → hậu xử lý: ngưỡng "Không chắc chắn", luật 2/3 lần chụp
  → logic ứng dụng: trạng thái luống xanh/vàng/đỏ, câu "việc cần làm", giới hạn ≤ 1 thông báo/luống/ngày
  → đầu ra: app PWA + thông báo đẩy iPhone (KHÔNG nối tới bơm)
  → lưu cục bộ: SQLite (kết quả, phiên bản mô hình, phản hồi Đúng/Sai) + ảnh trên thẻ nhớ
ESP32 ⇄ MQTT (Mosquitto trên Pi) ⇄ SQLite ⇄ FastAPI ⇄ Tailscale Funnel (HTTPS) ⇄ iPhone
```
Software stack:
| Thành phần | Trên Pi | Trên ESP32 |
|---|---|---|
| Hệ điều hành | Debian 13 (trixie) 64-bit, Python 3.13 (`pi-info.md`); camera V2 IMX219 nhận được | — |
| Ngôn ngữ/runtime | Python 3 (venv), ncnn python / tflite-runtime, OpenCV, Picamera2 | Arduino-ESP32 (C++) |
| Dịch vụ | systemd: `mosquitto`, `smartfarm-vision`, `smartfarm-api` (FastAPI + uvicorn), tự khởi động lại | FreeRTOS task đọc cảm biến, task MQTT, watchdog |
| Lưu trữ | SQLite + thư mục ảnh (xóa ảnh cũ > 30 ngày, giữ ảnh có phản hồi Sai) | RAM/NVS đệm số đo |
| Mạng | MQTT nội bộ cổng 1883 (chỉ LAN), HTTPS qua Tailscale | Wi-Fi 2,4 GHz, MQTT + Last Will |
Chọn Python vì đủ nhanh cho tần suất chụp vài lần/ngày; phần nặng (NCNN) đã là C++ bên dưới.

## 5.3 Bộ tăng tốc phần cứng
Pi 4 **không có NPU/TPU**. GPU VideoCore VI có Vulkan nhưng hỗ trợ cho suy luận hạn chế.
Kế hoạch: chạy NCNN trên CPU 4 nhân ARM Cortex-A72 (NEON, 4 luồng); **đo thử NCNN CPU so với NCNN Vulkan** trên cùng mô hình, chọn cái nhanh hơn, ghi số vào `ketqua/`. Kiểm tra log NCNN xem có toán tử nào không hỗ trợ.
Không mua thêm bộ tăng tốc (Coral/Hailo) vì ngân sách sinh viên. Đưa vào future plan nếu độ trễ không đạt.

## 5.4 Ngân sách tài nguyên
| Tài nguyên | Giới hạn | Mục tiêu | Đo thật |
|---|---|---|---|
| Độ trễ 1 lần chụp (cả tiền xử lý, cả 2 tầng) | — | P95 ≤ 1 s | **Tầng 1 đã đo (M0, 21/11, 100 lần, cả đọc ảnh + tiền/hậu xử lý):** YOLOv8n NCNN FP32 **512: P50 276 / P95 280 ms**; 640: P50 390 / P95 402 ms → còn ~700 ms cho tầng 2 + kiểm tra ảnh. Chụp ảnh 1640×1232 mất thêm 1,2–1,5 s (ngoài AI) |
| RAM dịch vụ AI | 4 GB máy | ≤ 1 GB | ~204 MB đỉnh (chỉ tầng 1, M0) |
| RAM toàn hệ thống | 4 GB | ≤ 2,5 GB, không dùng swap khi suy luận | (sẽ đo) |
| Nhiệt độ CPU | Pi hạ xung khi nóng | < 80 °C sau 30 phút chạy liên tục, `vcgencmd get_throttled` = 0x0 | 57–58 °C sau 2 × 100 lần, throttled = 0x0 (chưa chạy đủ 30 phút) |
| Điện năng | adapter 5 V 3 A | ghi W lúc nghỉ, W lúc suy luận, J mỗi lần | (sẽ đo bằng đồng hồ USB) |
| Lưu trữ ảnh | thẻ nhớ | ~3 lần/ngày × 2 luống × 30 ngày, ảnh nén | (sẽ đo MB/ngày) |
| Dung lượng mô hình | — | tầng 1 ≤ 15 MB, tầng 2 ≤ 10 MB | (sẽ đo) |
| ESP32 RAM đệm | ~320 KB | đệm ≥ 6 h số đo (gửi mỗi 60 s, ~40 byte/mẫu) | (sẽ kiểm) |

## 5.5 Giao thức, đệm dữ liệu, hành vi khi lỗi
| Sự cố | Hệ thống làm gì |
|---|---|
| Mất internet | Mọi thứ chạy tiếp trong LAN; app dùng trong LAN; thông báo đẩy gửi bù khi có mạng |
| Pi tắt/treo | Node vẫn tưới theo luật độ ẩm của chính nó (có giới hạn); đệm số đo, gửi bù theo `seq` khi Pi lên lại; systemd + watchdog khởi động lại dịch vụ |
| Node mất Wi-Fi | MQTT Last Will → app hiện "Node offline"; node tự kết nối lại, gửi bù |
| Cảm biến đất hỏng/rút | Node đánh dấu số đo không hợp lệ, **không tưới tự động**, báo app |
| Camera lỗi/rút cáp | Dịch vụ báo "Camera lỗi", không kết luận, không treo |
| Ảnh tối/mờ/không có lá | "Không kết luận", không gửi cảnh báo |
| Mô hình lỗi khi tải | Quay lại phiên bản mô hình trước (rollback) |
MQTT: QoS 1, topic `farm/<node>/telemetry | status | event | cmd/pump | cfg` (chi tiết trong `HANDOFF.md` mục 7.2).

## 5.6 An toàn cơ cấu chấp hành (bơm)
Giới hạn nằm **trong firmware ESP32**, không phụ thuộc Pi hay AI: TẮT khi khởi động/reset · tối đa 20 s mỗi lần, giới hạn số lần mỗi ngày, khoảng nghỉ tối thiểu · bơm X giây mà độ ẩm không tăng → dừng + báo "kiểm tra nước/ống" · lệnh tay từ app có TTL, quá hạn thì bỏ · watchdog. **AI không có đường nào bật bơm.**

## 5.7 Thiết bị chính và dự phòng
| Hạng mục | Chính | Dự phòng |
|---|---|---|
| Runtime | NCNN trên CPU | TFLite INT8 → ONNX Runtime |
| Camera | Pi Camera trên pan-tilt | Camera cố định |
| Node | PCB tự vẽ | Breadboard/board đục lỗ |
| Truy cập app | Tailscale Funnel (HTTPS) | Mở trong LAN bằng IP của Pi |

## 5.8 Rủi ro tương thích cần kiểm
Bộ camera mới của Pi OS (Picamera2) khác bộ cũ · có sẵn bản ncnn/tflite-runtime cho Python và ARM64 không · export trên Pi quá nặng → export trên PC · ADC ESP32 không tuyến tính → hiệu chuẩn 2 điểm · pH ra 5 V → chia áp · iPhone chỉ nhận thông báo đẩy khi app đã "Thêm vào màn hình chính" (iOS ≥ 16.4) · ESP32 chỉ có Wi-Fi 2,4 GHz.

## 5.9 Cập nhật và quay lui
Mô hình: thư mục `models/<phiên bản>/` + liên kết `current`; đổi bản mới chỉ là đổi liên kết, lỗi thì trỏ lại bản cũ. Mọi kết quả trong SQLite ghi kèm phiên bản mô hình. Firmware ESP32: ghi số phiên bản trong telemetry; nạp qua USB trong đồ án, OTA đưa vào future plan. App: đổi phiên bản service worker để iPhone tải bản mới.

## 5.10 Danh sách kiểm tra trước khi triển khai
☐ Mô hình đã chuyển đổi, có model card · ☐ chạy trên Pi cho kết quả khớp PC · ☐ đã đo độ trễ/RAM/nhiệt/điện · ☐ đã thử CPU vs Vulkan · ☐ dịch vụ tự khởi động sau khi cắt điện · ☐ thử mất mạng, tắt Pi, rút cảm biến · ☐ giới hạn bơm hoạt động · ☐ rollback mô hình thử được · ☐ không có mật khẩu trong code.

## Câu hỏi nên hỏi thầy sáng 21/11
1. Pi 4 chỉ chạy CPU (không NPU): đo thêm CPU vs Vulkan để làm bằng chứng mục 5.3 như vậy đã đủ chưa?
2. Không dùng cloud cho AI, chỉ dùng Tailscale làm đường truy cập: thầy thấy hợp lý không?
3. Ngân sách tài nguyên (P95 ≤ 1 s cho vài lần chụp mỗi ngày) đã phù hợp với bài toán chưa, hay thầy muốn mục tiêu khác?
4. Mức độ chi tiết của Deployment Architecture như mục 5.2 đã đạt mức "thi công được" chưa?

## 5.11 Bổ sung bản 4.1 (21/11): lá 3 cây + tính năng "Chụp quả"
- **Mô hình trên Pi:** 1 mô hình tìm lá (tầng 1) + 3 mô hình lá Khỏe/Bệnh (cà chua, dưa leo, ớt cay) + 1 mô hình quả dưa leo. Cùng một kiến trúc nhỏ ở tầng 2 → cùng cách chuyển đổi (NCNN/TFLite) và cùng cách đo. Mỗi lần chụp chỉ nạp mô hình của cây đang trồng ở luống đó, nên RAM không tăng theo số cây.
- **Luồng Chụp quả:** iPhone (app PWA) chụp ảnh → gửi qua HTTPS (Tailscale) lên FastAPI trên Pi → kiểm tra dung lượng/định dạng + chất lượng ảnh → mô hình quả của cây đã chọn → trả "Quả khỏe / Quả bệnh / Không chắc chắn" + độ tin cậy + câu "nên nhờ người có chuyên môn xác nhận". Ảnh, kết quả, phiên bản mô hình, phản hồi Đúng/Sai lưu SQLite. **Ảnh không gửi đi đâu ngoài Pi.**
- **Ngân sách thêm:** độ trễ Chụp quả mục tiêu P95 ≤ 1,5 s (gồm cả truyền ảnh trong LAN); giới hạn ảnh tải lên ≤ 5 MB, thu nhỏ trên điện thoại trước khi gửi.
- **Không làm:** nhận diện quả/thân bằng camera trạm (thiếu dữ liệu quả có khung chụp trong vườn, camera khó thấy quả dưới tán lá) → future plan.
- **Câu hỏi thêm cho thầy:** nhóm làm lá 3 cây (camera tự chụp) là phần chính, quả qua ảnh người trồng tự chụp là phần mở rộng, AI vẫn chạy trên Pi. Thầy thấy phạm vi này hợp lý không?


## 5.12 Số đo M0 (21/11, nhóm đo, nhóm điền)
File: `ketqua/m0_latency_summary.csv`, `ketqua/m0_latency_pi.csv`, ảnh `ketqua/m0_mau/`. Pi 4 4GB, NCNN FP32, 4 luồng, 100 lần trên 40 ảnh vườn, đo 2 lần chênh < 2%. Model là `best.pt` tuần 11 (YOLOv8n 7 lớp) dùng để đo độ trễ kiến trúc tầng 1, chưa phải model cuối.
| Cấu hình | P50 | P95 | RAM đỉnh | Nhiệt cuối | Throttle |
|---|---|---|---|---|---|
| NCNN FP32 640 | 390 ms | 402 ms | 204 MB | 57 °C | 0x0 |
| NCNN FP32 512 | 276 ms | 280 ms | 203 MB | 58 °C | 0x0 |
Ghi chú: giờ trong cột `thoi_diem` của CSV ghi 05/11 do đồng hồ Pi sai lúc đo; giờ thật ≈ 00:20–00:30 ngày 21/11 (đã sửa đồng hồ sau đó).
