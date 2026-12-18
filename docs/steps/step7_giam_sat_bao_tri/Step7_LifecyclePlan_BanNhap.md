# Step 7 — Monitoring, Maintenance & Iteration (Lifecycle Plan) — BẢN NHÁP

Nguồn: HANDOFF mục 3, 6, 7, 9, 15; Step 4, Step 5 bản nháp; `90_Code/station/tram_gia_lap.py` (bản giả lập 12/12).

## 7.1 Ghi gì để giám sát (log/telemetry tối thiểu)
| Nguồn | Ghi gì | Ở đâu | Giữ bao lâu |
|---|---|---|---|
| Node ESP32 | seq, nhiệt độ, độ ẩm, ẩm đất (raw + %), lỗi cảm biến (`null` + mã lỗi, không gửi số giả), trạng thái bơm, lý do bơm tắt, RSSI, uptime, phiên bản firmware | MQTT → SQLite trên Pi | 90 ngày |
| Trạm Pi – AI | thời điểm, luống, phiên bản mô hình (tầng 1/2/2b + md5), kết quả từng lá (nhãn, độ tin cậy), số lá, độ trễ từng tầng, kết quả kiểm tra ảnh, cờ `time_ok` | SQLite | 90 ngày; ảnh 30 ngày (giữ lâu hơn ảnh bị người dùng bấm "Sai") |
| Trạm Pi – hệ thống | nhiệt CPU, `get_throttled`, RAM, dung lượng thẻ, trạng thái dịch vụ, lần khởi động lại | SQLite / journald | 30 ngày |
| Người dùng | phản hồi Đúng/Sai trên từng kết quả, lệnh tưới tay | SQLite | không xóa (là nhãn để cải tiến) |

## 7.2 Tín hiệu cần cảnh báo (trôi dữ liệu, lỗi)
| Tín hiệu | Ngưỡng kích hoạt | Hành động |
|---|---|---|
| Tỉ lệ "Không chắc chắn" theo tuần | > 20% (mục tiêu ≤ 10%) | Xem lại ảnh; có thể camera lệch góc/ánh sáng đổi |
| Tỉ lệ người dùng bấm "Sai" | > 15% số kết quả có phản hồi trong 2 tuần | Gom ảnh bị "Sai" để gắn nhãn lại |
| Phân bố độ tin cậy tầng 2 | trung vị giảm > 0,1 so với tuần đầu lắp đặt | Nghi trôi dữ liệu (mùa, giống cây, ánh sáng) |
| Ảnh bị loại do tối/mờ | > 30% số vòng chụp trong ngày | Kiểm tra camera, lịch chụp |
| Không thấy lá | > 50% vòng chụp của 1 luống | Camera lệch hoặc cây đã thu hoạch |
| Độ trễ P95 chuỗi 2 tầng | > 1 s (KPI) | Kiểm tra nhiệt/throttle, tiến trình chạy nền |
| Node offline | > 5 phút (LWT) | Báo app; node vẫn tự tưới theo luật cục bộ |
| Ẩm đất không tăng sau khi bơm | tăng < 2% sau 2 lần bơm | Dừng bơm, báo "bể cạn/tắc ống" |
| Cảm biến lỗi | `soil_raw` < 300 (rút dây), DHT đọc lỗi 3 lần liền | Gửi `null` + lỗi, không tưới mù |
| `time_ok = false` | Pi chưa đồng bộ giờ | App hiện "giờ chưa đồng bộ"; node từ chối lệnh bơm có hạn giờ |

## 7.3 Khi nào train lại / hiệu chuẩn lại
- **Không tự train lại trên thiết bị.** Chỉ train lại trên PC/Colab khi có **≥ 200 ảnh có nhãn đã kiểm** (người dùng bấm Đúng/Sai + một thành viên xem lại).
- Kích hoạt khi một tín hiệu ở 7.2 vượt ngưỡng 2 tuần liền, hoặc thêm cây/giống mới, hoặc đổi camera.
- Mô hình mới chỉ thay khi **thắng mô hình cũ trên cùng tập val + test nhà màng**, với quy tắc chọn chốt trước khi xem test (như Step 3, 25/11). Báo cáo số theo n và KTC 95%.
- Hiệu chuẩn cảm biến đất: đo điểm khô (để ngoài không khí) và ướt (nhúng nước) **mỗi đầu vụ và mỗi 3 tháng**; DHT22/SHT30 so với nhiệt ẩm kế tham chiếu mỗi 6 tháng.

## 7.4 Quản lý phiên bản
| Thành phần | Cách đánh phiên bản | Đã có |
|---|---|---|
| Mô hình | `m2_model_chinh/danh_sach_model.csv`: tên, phiên bản (v2/v5), md5, ngưỡng "Không chắc chắn" | Có |
| Firmware node | chuỗi phiên bản gửi kèm telemetry | Cần thêm vào telemetry |
| Cấu hình (ngưỡng, K lá, lịch chụp) | file cấu hình trong git + bản retained trên MQTT | Một phần |
| Code trạm/app | git (repo cục bộ, không remote) | Có |

## 7.5 Cập nhật an toàn và rollback
1. Chép mô hình mới vào thư mục riêng trên Pi, kiểm md5.
2. Chạy thử song song (**shadow**) 3–7 ngày: mô hình mới chạy nhưng không hiện cho người dùng, so với mô hình cũ.
3. Đổi bằng một dòng trong cấu hình; giữ bản cũ (ví dụ v2 khi dùng v5) để **rollback trong 1 lệnh**.
4. Firmware: cập nhật qua cáp USB (chưa làm OTA); relay luôn TẮT khi khởi động nên lỗi firmware không làm bơm chạy.
5. Mỗi lần cập nhật ghi 1 dòng vào nhật ký (ai, khi nào, phiên bản cũ → mới, lý do).

## 7.6 Ai chịu trách nhiệm
| Việc | Người |
|---|---|
| Xem cảnh báo hằng ngày, bấm Đúng/Sai | Người trồng |
| Kiểm tra camera, nguồn, cảm biến mỗi tuần | Người trồng (theo danh sách trong app) |
| Gắn nhãn lại, train lại, duyệt mô hình mới | Nhóm phát triển |
| Cập nhật firmware/mô hình, rollback | Nhóm phát triển |

## 7.7 Trạng thái hiện tại (nói thật)
- Đã có: log telemetry + LWT, cờ lỗi cảm biến, an toàn bơm trong firmware, danh sách model có md5, bản rollback v2, trạm giả lập ghi kết quả + `time_ok` (12/12, **giả lập**).
- Chưa có: nút Đúng/Sai trong app (app chưa làm), cảnh báo tự động theo 7.2, OTA firmware, phiên bản firmware trong telemetry.
