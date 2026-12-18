# Step 6 — Testing & Evaluation: V&V Matrix (BẢN NHÁP để tư vấn 21/11)

Điểm Proposal V2: **3/4**. Thầy yêu cầu (nhận xét V2): V&V Matrix có test case, điều kiện, ground truth, metric, ngưỡng, cách đo, đạt/không; đủ functional + performance + robustness **trên thiết bị thật**; thêm ca lỗi riêng của đề tài (trôi cảm biến, rút cảm biến, giá trị nhảy bất thường, mất gói, ngày/đêm, giai đoạn sinh trưởng, hỏng hệ thống nước); **ngưỡng gắn với hành động** (ví dụ tỉ lệ tưới sai, bỏ sót bệnh) quan trọng hơn accuracy chung; báo P95 thay vì chỉ trung bình.

## Chỉ số gắn với hành động (ưu tiên hơn accuracy chung)
| Chỉ số | Vì sao quan trọng | Ngưỡng |
|---|---|---|
| Bỏ sót bệnh (1 − recall "Có bệnh", ảnh vườn) | Bệnh lan nếu không báo | ≤ 10% |
| Báo động giả trên lá khỏe (ảnh vườn) | Báo sai nhiều thì người trồng bỏ app | ≤ 10% mỗi lá; sau luật 2/3: 0 lần trong 30 lần chụp cây khỏe |
| Tưới sai (bơm chạy khi đất đủ ẩm) | Tốn nước, úng rễ | 0 / 20 lần thử |
| Bỏ sót tưới (đất khô mà không bơm) | Cây héo | 0 / 20 lần thử |
| Thông báo mỗi ngày khi bình thường | Không làm người trồng "mệt hơn" | ≤ 1 tin/luống/ngày |

## V&V Matrix
Ký hiệu loại: F = chức năng, P = hiệu năng, R = độ bền với môi trường, L = gây lỗi có chủ đích, S = an toàn/bảo mật.

| ID | Loại | Ca kiểm thử | Điều kiện | Ground truth | Metric | Ngưỡng đạt | Cách đo | Kết quả | Đạt? |
|---|---|---|---|---|---|---|---|---|---|
| F1 | F | Phân lớp lá trên ảnh vườn | test_field (PlantDoc + dưa leo), chạy trên Pi | Nhãn dataset | Recall "Có bệnh", tỉ lệ báo giả, macro-F1 | Recall ≥ 0,90; báo giả ≤ 10% | Script đánh giá trên Pi | | |
| F2 | F | Phân lớp lá trên ảnh nền trơn | test_lab | Nhãn dataset | Macro-F1 | ≥ 0,95 | như F1 | | |
| F3 | F | Toàn chuỗi với cây thật | Camera Pi chụp chậu cây khỏe, 30 lần, giờ sáng | Người quan sát: khỏe | Số lần luống bị đỏ sau luật 2/3 | 0 / 30 | Log SQLite | | |
| F4 | F | Toàn chuỗi với ảnh bệnh in | 10 ảnh lá bệnh in từ tập test đặt trước camera | Nhãn ảnh | Số ảnh báo "Có bệnh" | ≥ 8 / 10 | Log + ảnh có khung | | |
| F5 | F | Đo nhiệt độ, độ ẩm không khí | Đặt cạnh nhiệt ẩm kế tham chiếu, 1 giờ | Nhiệt ẩm kế | Sai số trung bình | ≤ 1 °C; ≤ 5 %RH | So sánh CSV | | |
| F6 | F | Luật tưới | Chậu đất khô và ướt, mỗi loại 20 lần | Trạng thái đất đã biết | Tưới sai, bỏ sót tưới | 0 / 20 mỗi loại | Log sự kiện bơm | | |
| F7 | F | App + thông báo | Luống chuyển đỏ; bấm tưới tay trên app | Thời điểm sự kiện | Độ trễ thông báo; độ trễ lệnh tới bơm | ≤ 60 s; ≤ 3 s | Đồng hồ + log | | |
| P1 | P | Độ trễ 1 lần chụp | 100 lần, cả tiền xử lý + 2 tầng | — | P50, **P95** | P95 ≤ 1 s | Script benchmark trên Pi | | |
| P2 | P | Bộ nhớ | Khi suy luận | — | RAM đỉnh dịch vụ AI | ≤ 1 GB | `psutil`/`/proc` | | |
| P3 | P | Năng lượng | Nghỉ và suy luận | — | W nghỉ, W tải, J mỗi lần | Ghi số đo | Đồng hồ USB | | |
| P4 | P | Nhiệt và hạ xung | Chạy liên tục 30 phút | — | Nhiệt độ max, cờ throttled | < 80 °C; throttled = 0x0 | `vcgencmd` | | |
| P5 | P | Độ trễ số đo cảm biến | Node → Pi → app, 200 mẫu | Thời gian gửi | P95 | ≤ 2 s | Dấu thời gian | | |
| P6 | P | So sánh định dạng mô hình | FP32 / FP16 / INT8, CPU vs Vulkan | — | Độ trễ, dung lượng, accuracy | Chọn cấu hình đạt P1 mà accuracy giảm ≤ 2 điểm | Liên kết Step 4 | | |
| R1 | R | Ánh sáng yếu / ngược sáng | Giảm sáng 50%, 75%; ngược sáng | Nhãn gốc | Accuracy giảm | ≤ 10 điểm; ảnh quá tối → "Ảnh không đạt" | Ảnh test có nhiễu nhân tạo + chụp thật | | |
| R2 | R | Mờ, nhiễu | Mờ Gauss, nhiễu Gauss nhiều mức | Nhãn gốc | Accuracy giảm | ≤ 10 điểm; quá mờ → "Ảnh không đạt" | như R1 | | |
| R3 | R | Ngày/đêm | Chụp ban đêm | — | Có kết luận sai hay không | 0 kết luận, 0 thông báo | Log | | |
| R4 | R | Giai đoạn sinh trưởng, khoảng cách | Lá non/lá già; camera cách 0,5 và 1 m | Người quan sát | Số lá tìm thấy, kết quả | Ghi lại, nêu giới hạn | Ảnh + log | | |
| R5 | R | Khác biệt lab ↔ vườn | Train chỉ ảnh lab vs lab + vườn, test trên vườn | Nhãn | Chênh lệch F1 | Báo cáo con số (bằng chứng domain gap) | Liên kết Step 2–3 | | |
| L1 | L | Rút cảm biến đất | Rút dây khi đang chạy | Biết đã rút | Thời gian phát hiện; có tưới không | ≤ 2 chu kỳ; không tưới | Log node | | |
| L2 | L | Giá trị nhảy bất thường | Bơm giá trị giả/chạm dây | — | Có kích bơm không; có cảnh báo không | Không kích bơm; có cảnh báo | Log | | |
| L3 | L | Trôi cảm biến | Lệch dần giá trị (giả lập) so với hiệu chuẩn | Giá trị chuẩn | Phát hiện trôi (EWMA/CUSUM) | Phát hiện trước khi lệch 10% | Script | | |
| L4 | L | Mất gói / mất Wi-Fi node | Tắt Wi-Fi node 10 phút | Số mẫu đã tạo | Tỉ lệ mẫu mất sau khi gửi bù | ≤ 1% | So `seq` | | |
| L5 | L | Tắt Pi | Tắt Pi 2 giờ (demo: 10 phút) | — | Node vẫn tưới đúng luật; dữ liệu đồng bộ lại | Có | Log node + SQLite | | |
| L6 | L | Mất internet | Rút WAN 24 giờ (demo: 10 phút) | — | Mất kết quả? App dùng trong LAN? | Không mất; dùng được | Log | | |
| L7 | L | Hỏng hệ thống nước | Bơm chạy khi bể cạn | — | Dừng bơm + báo "kiểm tra nước" | Dừng sau ≤ X s | Log sự kiện | | |
| L8 | L | Camera hỏng | Rút cáp camera | — | Báo lỗi, dịch vụ không treo, tự hồi phục | Có | Log systemd | | |
| S1 | S | Lệnh bơm quá dài | Gửi lệnh 600 s | — | Thời gian bơm thật | ≤ 20 s | Log node | | |
| S2 | S | Reset khi đang bơm | Nhấn reset ESP32 | — | Trạng thái relay khi khởi động | TẮT | Quan sát + log | | |
| S3 | S | Lệnh hết hạn | Gửi lệnh có TTL đã quá | — | Bơm có chạy không | Không | Log | | |
| S4 | S | Bảo mật app | Sai mật khẩu 10 lần; gọi API không đăng nhập | — | Khóa tạm; mã 401 | Có | Script | | |

## Sản phẩm nộp theo bài giảng Step 6
Script kiểm thử (`90_Code/tests/`) · bảng + biểu đồ kết quả (`ketqua/`) · tóm tắt bài học và kế hoạch cải thiện.

## Câu hỏi nên hỏi thầy sáng 21/11
1. Dùng ảnh lá bệnh **in từ tập test** đặt trước camera cho kiểm thử chức năng toàn chuỗi (F4) có được chấp nhận không?
2. Các ngưỡng gắn với hành động (bỏ sót bệnh ≤ 10%, tưới sai 0/20, ≤ 1 thông báo/ngày) có hợp lý không?
3. Thời gian thử L5/L6 rút ngắn còn 10 phút khi demo, còn trong báo cáo chạy đủ thời gian: được không?
4. Robustness ngày/đêm: hệ thống chọn "không kết luận" ban đêm thay vì cố nhận diện. Thầy có chấp nhận cách này không?

## Bổ sung bản 4.1 (21/11): lá ớt cay + Chụp quả dưa leo
| ID | Loại | Ca kiểm thử | Điều kiện | Ground truth | Metric | Ngưỡng đạt | Cách đo | Kết quả | Đạt? |
|---|---|---|---|---|---|---|---|---|---|
| F8 | F | Lá ớt cay trên ảnh ruộng | test của tập ớt cay (chia theo nhóm), chạy trên Pi | Nhãn dataset | Recall "Có bệnh", báo giả | Recall ≥ 0,90; báo giả ≤ 10% | Script đánh giá | | |
| F9 | F | Quả dưa leo (ảnh chụp tay) | test của `dualeo_sultana_qua` | Nhãn dataset | Recall "Quả bệnh", báo giả | Recall ≥ 0,90; báo giả ≤ 10% | Script đánh giá | | |
| F10 | F | Chụp quả toàn chuỗi | 10 ảnh quả dưa leo thật/in từ tập test, chụp bằng iPhone qua app | Nhãn ảnh | Số ảnh đúng; app hiện đủ kết quả + lời khuyên | ≥ 8/10; 10/10 hiện đủ | Log + ảnh màn hình | | |
| R6 | R | Ảnh chụp tay xấu | Ảnh mờ, tối, không có quả (chụp tường) | — | Kết quả trả về | "Ảnh không đạt" hoặc "Không chắc chắn", không kết luận bệnh | Thử tay 10 ảnh | | |
| P7 | P | Độ trễ Chụp quả | 50 lần gửi ảnh từ iPhone trong LAN | — | P50, P95 (gồm truyền ảnh) | P95 ≤ 1,5 s | Dấu thời gian app + log Pi | | |
| S5 | S | Tải lên file lạ | File không phải ảnh, ảnh > 5 MB, chưa đăng nhập | — | Phản hồi của API | Từ chối (mã 400/413/401), không lưu file | Script | | |

## Bằng chứng đầu tiên (M0, 21/11) — model cũ tuần 11, chưa phải model cuối
- F1 sơ bộ: 40 ảnh lá cà chua ngoài vườn → 18/20 lá khỏe bị báo bệnh, 0/20 báo khỏe đúng; 16/20 lá bệnh báo bệnh, 4 không thấy lá (`30_Step3_MoHinh_Train/ketqua/m0_bestpt_tuan11_anh_vuon.csv`).
- R3/ca "ảnh không có lá": chụp tường/trần → model báo "late_blight 0,55" phủ cả khung (`50_Step5_TrienKhai_LenThietBi/ketqua/m0_demo_baonham_khong_co_la.jpg`) → **KHÔNG ĐẠT**. Đây là lý do thêm kiểm tra chất lượng ảnh + tầng 1 chỉ tìm "lá" + ngưỡng "Không chắc chắn".
- P1 sơ bộ (chỉ tầng 1): NCNN FP32 512 P95 280 ms trên Pi 4.

## Theo yêu cầu của thầy (thông báo 21/11): đủ 4 ý của Step 6
1. Functional testing trong điều kiện edge thật → ca F1–F10 (chạy trên Pi, camera thật, cây thật).
2. Performance: **frame rate (FPS = 1000 / độ trễ ms), latency (P50/P95), power (W nghỉ / W tải / J mỗi lần, đo bằng đồng hồ USB)** → ca P1–P7. Với tầng 1 ở 512: 280 ms P95 ≈ 3,6 FPS (đủ cho vài lần chụp/ngày).
3. Robustness theo môi trường và người dùng → ca R1–R6 (ánh sáng, mờ, ngày/đêm, giai đoạn sinh trưởng, ảnh chụp tay xấu).
4. **Tham chiếu khung chuẩn ngành + nghiên cứu sinh viên** để thiết kế quy trình đánh giá (đưa vào báo cáo, phần Phương pháp):
   - Công cụ đo hiệu năng TensorFlow Lite (benchmark tool) và cách đo trong tài liệu TFLite Performance Measurement — đo độ trễ có lượt khởi động, nhiều lần lặp, báo phân vị.
   - MLPerf Inference/MLPerf Tiny (MLCommons) — nguyên tắc báo độ trễ theo phân vị, tách thời gian tiền xử lý, cố định tập dữ liệu.
   - Edge Impulse Testing & Validation — kiểm thử trên dữ liệu chưa thấy và trên thiết bị.
   - Albumentations/OpenCV cho tập kiểm thử có nhiễu (độ sáng, mờ, nhiễu) — ca R1, R2.
   - Dự án sinh viên trong bài giảng Step 6 (ví dụ "Smart agriculture node classifying healthy vs diseased plants", MIT TinyML, Stanford EE292D) — cách so sánh lab vs thực địa.
   (nhóm sẽ kiểm tra lại link và trích đúng nguồn khi viết báo cáo.)
