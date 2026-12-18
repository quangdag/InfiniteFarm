# Step 4 — Tối ưu mô hình cho thiết bị biên (bản nháp báo cáo, 25/11/2026)


## 0. Tóm tắt (5 dòng)
1. Thiết bị biên: **Raspberry Pi 4 4 GB, CPU Cortex-A72 4 nhân, không NPU**, runtime NCNN.
2. Làm đủ **3 kỹ thuật thầy yêu cầu** trên tầng 2 cà chua (và PTQ thêm cho tầng 1): **PTQ INT8, Pruning 30%/50%, Knowledge Distillation**; thêm FP16, ONNX Runtime và GPU Vulkan để so.
3. **Chọn: tầng 1 + tầng 2 ở NCNN FP16 trên CPU.** Với ảnh camera 8 MP: chuỗi 2 tầng P95 **422 ms** (1 lá) / **555 ms** (tối đa 5 lá), RAM đỉnh **275 MB** (ảnh 1280 px: 290 / 401 ms, 209 MB) → đạt KPI ≤ 1 s, ≤ 1 GB.
4. INT8, Pruning, KD **chạy được nhưng không chọn**: trên Pi 4 chúng nhanh hơn rất ít ở cả chuỗi mà làm tăng báo nhầm lá khỏe. Đây là kết quả âm, ghi trung thực.
5. Điện năng là **ước tính** từ %CPU đo thật (nhóm không có đồng hồ USB): ~6 W khi chạy liên tục, ~1,7 J/ảnh (tính cả nền), ~0,9 J/ảnh (phần do AI).

## 1. Lý thuyết ngắn (cho phần "theory" thầy yêu cầu)
### 1.1 Lượng tử hóa sau huấn luyện (PTQ 8-bit)
- Đổi trọng số (và activation) từ số thực 32 bit sang số nguyên 8 bit: x ≈ s · (q − z), với s là thang, z là điểm 0, q ∈ [−128, 127].
- **Sau huấn luyện**: không train lại, chỉ cần một ít ảnh **hiệu chuẩn** (ở đây 200 ảnh val) để đo khoảng giá trị activation và tính s, z (MinMax).
- Trọng số lượng tử **theo từng kênh** (mỗi bộ lọc một thang) để giữ độ chính xác; dạng QDQ (Quantize–DeQuantize) trong ONNX.
- Lợi ích kỳ vọng: model nhỏ ~4 lần, nhanh hơn **nếu CPU có lệnh tính nguyên 8 bit hiệu quả**. Rủi ro: tụt độ chính xác, nhất là ở lớp đầu ra.
- **FP16** (nửa độ chính xác) là bước trung gian: model nhỏ 2 lần, gần như không mất độ chính xác.

### 1.2 Tỉa mô hình (Pruning)
- Bỏ bớt tham số ít quan trọng. **Không cấu trúc** (đặt từng trọng số = 0) làm file nén nhỏ nhưng **không nhanh hơn** trên CPU thường vì phép nhân ma trận vẫn đủ kích thước.
- **Có cấu trúc** (bỏ cả bộ lọc/kênh) làm mạng thật sự mỏng đi → nhanh hơn trên mọi runtime. Nhóm dùng loại này: xếp hạng bộ lọc theo độ lớn L2 theo nhóm phụ thuộc (torch-pruning), cắt 30% / 50%, rồi **fine-tune** 15 epoch để lấy lại độ chính xác.

### 1.3 Chưng cất tri thức (Knowledge Distillation, KD)
- Model "trò" học theo **xác suất mềm** của model "thầy" (chia logit cho nhiệt độ T > 1 để lộ "lá này giống bệnh bao nhiêu"), cộng với nhãn thật: L = α · KL(thầy‖trò, T) · T² + (1 − α) · CE(nhãn, trò).
- Mục đích: giúp model nhỏ đạt gần độ chính xác của model lớn, hoặc model cùng cỡ học được "kiến thức tổng hợp" của nhiều model.
- Thiết lập nhóm: **thầy** = trung bình xác suất của v5 YOLOv8n-cls + MobileNetV3-Small (tổ hợp có điểm val cao nhất ở Step 3); **trò** = YOLOv8n-cls (đúng kiến trúc đang triển khai), khởi tạo từ v5; T = 2, α = 0,5, 12 epoch. So "trò học thường" (v5) với "trò có KD".

## 2. Cách đo (đảm bảo công bằng)
- Chọn cấu hình **chỉ theo val**; test (test_field, test_lab, 40% Pakistan) chỉ để báo cáo.
- Độ chính xác đo bằng **đúng runtime chạy trên Pi** (NCNN / ONNX Runtime), không dùng số PyTorch.
- Trên Pi: mỗi cấu hình 1 tiến trình riêng, 10 lần khởi động + **100 lần đo**, tính cả đọc ảnh, tiền xử lý, suy luận, hậu xử lý; ghi P50/P95, FPS, RAM đỉnh, nhiệt, trạng thái hạ xung.
- Script trên Pi đã kiểm tra khớp Ultralytics trên 50 ảnh (tầng 1: 168/168 lá; tầng 2: xác suất lệch 0).

## 3. Kết quả (rút gọn — bảng đầy đủ: `m2_ket_qua_toi_uu.md` mục 2)
### Tầng 2 cà chua — 3 kỹ thuật
| Cấu hình | MB | Tham số | Pi P50 / P95 | val F1 (chọn theo cột này) | Pakistan test: báo nhầm | test_lab F1 | Kết luận |
|---|---|---|---|---|---|---|---|
| **v5 NCNN FP16 (chọn)** | 2,9 | 1,44 M | 35 / 51 ms | **0,853** | **4,5%** | 0,932 | chọn |
| PTQ INT8 (ONNX) | 1,6 | 1,44 M | 24 / 40 ms | 0,846 | 9,1% | 0,932 | không chọn |
| Tỉa 30% + fine-tune | 1,3 | 0,66 M | 24 / 40 ms | 0,810 | 11,4% | 0,890 | không chọn |
| Tỉa 50% + fine-tune | 0,7 | 0,37 M | 22 / 38 ms | 0,821 | 20,5% | 0,862 | không chọn |
| KD (thầy v5 + MobileNetV3) | 2,9 | 1,44 M | 34 / 51 ms | 0,843 | 4,5% | 0,905 | không chọn |

### Tầng 1 tìm lá — PTQ
| Định dạng | MB | mAP50 | Pi P50 / P95 |
|---|---|---|---|
| PyTorch FP32 | 6,5 | 0,942 | — |
| NCNN FP32 | 12,6 | 0,936 | 249 / 258 ms |
| **NCNN FP16 (chọn)** | 6,3 | 0,936 | 251 / 258 ms |
| ONNX FP32 | 12,7 | 0,936 | 325 / 340 ms |
| ONNX INT8 | 3,5 | 0,930 | 264 / 277 ms |

### Cả chuỗi 2 tầng trên Pi
| Định dạng | 1 lá/ảnh P50 / P95 | tối đa 5 lá (TB 2,3 lá) P50 / P95 | RAM đỉnh | ảnh/giây | Năng lượng ước tính / ảnh (cả nền / phần AI) |
|---|---|---|---|---|---|
| NCNN FP32 | 288 / 297 ms | 305 / 400 ms | 204–209 MB | 3,54 | 1,69 J / 0,93 J |
| **NCNN FP16** | **282 / 290 ms** | **304 / 401 ms** | **206–209 MB** | **3,59** | **1,67 J / 0,92 J** |
| ONNX FP32 | 480 / 527 ms | 528 / 637 ms | 148–155 MB | 2,22 | 2,87 J / 1,67 J |
| ONNX INT8 | 365 / 409 ms | 375 / 458 ms | 154–156 MB | 2,80 | 2,27 J / 1,32 J |

"Phần AI" = (W khi chạy − 2,7 W lúc nghỉ) / ảnh mỗi giây — nhóm tính thêm từ `m2_nang_luong_pha.csv`. GPU Vulkan (V3D) chậm hơn CPU 21–23 lần → loại. Không hạ xung (0x0), nhiệt cao nhất 70 °C khi chạy liên tục.

### Ảnh cỡ camera thật 3280×2464 (đo bổ sung 25/11 tối) — **số sát thực tế hơn**
| Cấu hình NCNN FP16 | Ảnh | Đọc ảnh (giải mã JPEG) | P50 / P95 | Lá/ảnh | RAM đỉnh |
|---|---|---|---|---|---|
| Tầng 1 | 1280 px | 11 ms | 251 / 258 ms | – | 177 MB |
| Tầng 1 | camera Pi 8 MP | 118 ms | 362 / 369 ms | – | 256 MB |
| Chuỗi 1 lá | 8 MP vườn | 100 ms | 403 / **422 ms** | 1,0 | 275 MB |
| Chuỗi tối đa 5 lá | 8 MP vườn | 103 ms | 474 / **555 ms** | 2,8 | 275 MB |

- Giải mã JPEG 8 MP tốn ~100–120 ms; thu nhỏ về 512 chỉ ~7 ms → vẫn đạt KPI (P95 0,42–0,56 s), không cần luồng chụp nhỏ riêng.
- **Báo cáo độ trễ ở cả 2 mức:** 1280 px (so sánh các kỹ thuật tối ưu) và **8 MP (số triển khai chính)**.
- Mỗi lá thêm ~60 ms với ảnh 8 MP vườn Pakistan vì đó là ảnh **chụp gần**, lá rất to phải thu nhỏ nhiều. Ảnh khay thật chụp từ 1,2 m (~18 px/cm) thì lá chỉ ~90–200 px → chi phí mỗi lá dự kiến thấp hơn, nhưng **số lá mỗi ảnh nhiều hơn** → đo lại bằng ảnh khay thật ở Step 6.

## 4. Diễn giải (vì sao kết quả như vậy)
1. **Tầng 1 chiếm ~85–90% thời gian chuỗi** (~250 ms trên ~290 ms). Tối ưu tầng 2 (Pruning, INT8, KD) chỉ chạm vào ~10–12% còn lại → dù tầng 2 nhanh hơn 30–37%, cả chuỗi chỉ nhanh hơn ~4%.
2. **INT8 có làm nhanh hơn — trong cùng runtime:** ONNX FP32 → ONNX INT8: tầng 1 P50 325 → 264 ms (−19%), cả chuỗi 480 → 365 ms (−24%). Nhưng **NCNN FP32 vốn đã nhanh hơn ONNX INT8** (249 vs 264 ms), nên INT8 trên ONNX không thắng được NCNN. Cortex-A72 (ARMv8.0) không có lệnh tích vô hướng INT8 (SDOT, có từ ARMv8.2) nên lợi ích INT8 trên Pi 4 nhỏ hơn trên CPU đời mới hoặc NPU.
3. **FP16 không nhanh hơn FP32 trên Pi 4** (251 vs 249 ms): A72 không có phép tính FP16 phần cứng (cũng cần ARMv8.2), NCNN chỉ **lưu** trọng số FP16 rồi tính FP32. Lợi ích thật của FP16 ở đây: **file nhỏ một nửa, độ chính xác không đổi** → vẫn chọn.
4. **Pruning có cấu trúc làm mạng thật sự nhỏ/nhanh** (tham số −54%/−75%, GFLOPs −56%/−66%), nhưng 15 epoch fine-tune không đủ lấy lại độ chính xác: báo nhầm ảnh vườn nguồn lạ tăng 4,5% → 11–20%. Với bài toán này, **báo nhầm quan trọng hơn vài chục ms**.
5. **KD không hơn** (val F1 0,843 vs 0,853, trong mức nhiễu): trò khởi tạo từ v5 và đã ở gần độ chính xác của thầy; một thành viên của thầy (MobileNetV3) lại khái quát kém trên nguồn lạ (Step 3: báo nhầm Pakistan 82%). KD thường có ích khi trò **nhỏ hơn hẳn** thầy.
6. **Năng lượng chủ yếu là Pi để chạy nền:** 2,7 W × 24 h ≈ 65 Wh/ngày, trong khi phần AI ~0,9 J/ảnh → 1.000 ảnh/ngày chỉ ~0,26 Wh (< 0,5%). Muốn tiết kiệm điện thì tắt/ngủ Pi giữa các vòng chụp, không phải ép model nhỏ hơn.

## 5. Kết luận cho báo cáo
- Cấu hình triển khai: **NCNN FP16, CPU 4 luồng** cho tầng 1 và mọi model tầng 2 (cà chua v5, ớt v5, dưa leo lá v2, quả dưa leo v2, tên bệnh 2b — đều YOLOv8n-cls 224, đã xuất FP16 và đo trên Pi: P95 49–52 ms, RAM ~93 MB, lệch xác suất so với PyTorch ≤ 0,02).
- Đủ 3 kỹ thuật thầy yêu cầu, có lý thuyết, có số đo thật trên Pi, có lý do chọn/không chọn bằng số.
- Ca nặng nhất (lá cà chua bệnh, chạy thêm tên bệnh): ~0,25 + 0,035 + 0,035 ≈ 0,32 s/lá đầu tiên.

## 6. Giới hạn (nói thật)
- Điện năng là **ước tính**: W = 2,7 + 3,7 × %CPU (số công bố Pi 4B), khoảng sai số theo các nguồn đo khác nhau ghi trong `m2_ket_qua_toi_uu.md` mục 2. Chưa tính camera, Wi-Fi phát AP.
- Đã đo thêm ảnh 8 MP (mục 3), nhưng ảnh 8 MP là ảnh vườn chụp gần, chưa phải ảnh khay nhiều lá chụp từ 1,2 m → đo lại ở Step 6.
- Số lá mỗi ảnh ảnh hưởng độ trễ (~30 ms/lá); ảnh khay thật có thể nhiều lá hơn 2,3 → đo lại ở Step 6.
- INT8 mới thử bằng ONNX Runtime; chưa thử INT8 của NCNN.
- KD với trò nhỏ hơn hẳn (trò = model tỉa 50%) **không làm vì hết thời gian** (người dùng quyết 25/11); đây là hướng làm tiếp hợp lý (Pruning + KD kết hợp).
- Ngưỡng tầng 1: trạm đang dùng conf 0,30, đo ở 0,25 → thống nhất ở Step 5.

