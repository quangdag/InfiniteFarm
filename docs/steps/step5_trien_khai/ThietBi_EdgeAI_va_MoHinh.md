# Thiết bị Edge AI của nhóm và các mô hình chạy trên đó (theo yêu cầu của thầy, tư vấn 21/11)


## 1. Thiết bị
| Vai trò | Thiết bị | Phần cứng tính toán | Chạy AI? | Ghi chú |
|---|---|---|---|---|
| **Thiết bị Edge AI chính** | **Raspberry Pi 4 Model B, 4 GB RAM** | CPU 4 nhân ARM Cortex-A72 1,5 GHz (NEON SIMD); GPU VideoCore VI (Vulkan); **không có NPU/TPU** | **Có — toàn bộ suy luận AI** | Debian 13 64-bit, Python 3.13, runtime **NCNN**; camera Pi V2 (IMX219, 8 MP) trên giá xoay 2 trục |
| Nút cảm biến (MCU) | ESP32 DOIT DevKit V1 30 chân (ESP-WROOM-32) ×2, cắm trên PCB "SubModule" Rev 1.0 | 2 nhân Xtensa LX6 240 MHz, 520 KB SRAM | Không chạy mạng nơ-ron; chạy **luật** (tưới theo độ ẩm, giới hạn an toàn bơm) + lọc nhiễu + phát hiện lỗi cảm biến bằng thống kê | Gửi số đo qua MQTT về Pi |
| Thiết bị người dùng | iPhone (iOS 17/18) | — | Không — chỉ hiển thị app và chụp ảnh quả gửi về Pi | Ảnh không gửi lên cloud |
| Huấn luyện (không phải Edge) | PC / Google Colab | GPU | Chỉ train và chuyển đổi mô hình | Mô hình xuất ra rồi chép sang Pi |

**Vì sao chọn Pi 4 (không chọn Jetson/Coral):** ngân sách sinh viên, nhóm đã có sẵn. Tần suất suy luận thấp (vài lần chụp/ngày), nên CPU đủ đáp ứng KPI P95 ≤ 1 s. Đã đo thực tế: tầng 1 ở 512 px mất 280 ms P95.

## 2. Các mô hình chạy trên Pi 4
| # | Mô hình | Nhiệm vụ | Đầu vào | Đầu ra | Kiến trúc | Định dạng trên Pi | Độ trễ P95 trên Pi | Trạng thái |
|---|---|---|---|---|---|---|---|---|
| 1 | **Tầng 1 — tìm lá** | Phát hiện vị trí từng lá trong ảnh camera | Ảnh camera, 512×512 | Khung lá (1 lớp "lá") | YOLOv8n (~3,2 triệu tham số) | NCNN FP32 → FP16/INT8 (Step 4) | 280 ms (đo kiến trúc bằng model tuần 11, 21/11) | Chưa train model 1 lớp (M2) |
| 2 | Tầng 2 — lá cà chua | Lá đã cắt: Khỏe / Có bệnh (+ tên bệnh nghi ngờ) | Ảnh lá cắt 224×224 | Xác suất các lớp → "Không chắc chắn" nếu thấp | MobileNetV3-Small hoặc YOLOv8n-cls (chọn ở Step 3) | NCNN | (sẽ đo) | M2 |
| 3 | Tầng 2 — lá dưa leo | Khỏe / Có bệnh | 224×224 | như trên | như trên | NCNN | (sẽ đo) | M2 |
| 4 | Tầng 2 — lá ớt cay | Khỏe / Có bệnh | 224×224 | như trên | như trên | NCNN | (sẽ đo) | M2 |
| 5 | Quả dưa leo ("Chụp quả") | Ảnh iPhone: Quả khỏe / Quả bệnh | Cả ảnh 224×224 | như trên | như trên | NCNN | (sẽ đo) | M2 |
| — | Kiểm tra chất lượng ảnh | Ảnh tối/mờ → không kết luận | Ảnh camera | Đạt / Không đạt | Không phải mạng nơ-ron (độ sáng + phương sai Laplacian, OpenCV) | Python | (sẽ đo) | M3 |
| — | Luật quyết định | 2/3 lần chụp, điểm nguy cơ bệnh nấm | Kết quả AI + số đo cảm biến | Trạng thái luống xanh/vàng/đỏ | Luật | Python | — | M3 |

**Mỗi lần chụp chỉ nạp mô hình 1 + mô hình tầng 2 của cây đang trồng** ở luống đó. Ngân sách độ trễ: ~280 ms (tầng 1) + tối đa 8 lá × tầng 2 + kiểm tra ảnh ≤ 1 s.

## 3. Ở ESP32: không dùng AI, vì sao
Quyết định tưới phải chắc chắn và giải thích được, nên dùng luật có giới hạn cứng (Step 8). Lọc nhiễu (trung vị) và phát hiện trôi/nhảy cảm biến dùng thống kê đơn giản (EWMA/CUSUM). Nếu còn thời gian, có thể thử TinyML trên ESP32 làm future plan.
