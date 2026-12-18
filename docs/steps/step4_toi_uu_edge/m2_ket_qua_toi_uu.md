# Step 4 – Kết quả Optimization Experiment Matrix (đo thật 25/11/2026)

_nhóm ghi. Số liệu gốc: `ketqua/`. nhóm dùng file này để viết báo cáo Step 4._

## 1. Làm gì, đo thế nào
- **Model gốc:** tầng 1 tìm lá `tang1_la_yolov8n_512_v2.pt` và tầng 2 cà chua `tang2_ca_chua_la_yolov8ncls_224_v5.pt` (model chính sau Step 3).
- **3 kỹ thuật thầy yêu cầu** (chỉ làm trên tầng 2 cà chua, như README):
  - **Quantization (PTQ):** FP32, FP16 (NCNN), INT8 (ONNX Runtime, QDQ, trọng số INT8 theo kênh, hiệu chuẩn MinMax trên 200 ảnh **val**). INT8 làm cho cả tầng 1.
  - **Pruning:** cắt có cấu trúc 30% / 50% bộ lọc (độ lớn L2 theo nhóm phụ thuộc, torch-pruning), giữ lớp Linear cuối, fine-tune 15 epoch.
  - **Knowledge Distillation:** thầy = trung bình xác suất của v5 YOLO + MobileNetV3-Small v2 (tổ hợp điểm val cao nhất ở Step 3); trò = YOLOv8n-cls khởi tạo từ v5; T = 2, alpha = 0,5, 12 epoch.
    - Khác README Step 4: README ghi thầy EfficientNet/ResNet và trò MobileNetV3. Đổi để thầy là model tốt nhất nhóm đang có và trò giữ đúng kiến trúc đang triển khai.
    - So sánh "trò học thường" (v5) với "trò có KD" (bản kd).
- **Chọn epoch và cấu hình chỉ theo val.** Test (test_field, test_lab, 40% Pakistan) chỉ để báo cáo.
- **Độ chính xác** đo trên PC bằng đúng runtime sẽ chạy trên Pi (NCNN / ONNX Runtime): `ketqua/m2_toi_uu_chinh_xac.csv`.
- **Đo trên Pi 4 (4 GB, CPU 4 luồng):** mỗi cấu hình chạy trong 1 tiến trình riêng, 10 lần khởi động rồi **100 lần**.
  - Thời gian tính cả đọc ảnh, tiền xử lý, suy luận, hậu xử lý.
  - Ghi P50/P95, FPS, RAM đỉnh (VmHWM), nhiệt, trạng thái hạ xung.
  - Ảnh: 50 ảnh vườn Pakistan (test), thu nhỏ cạnh dài 1280 px; lá dùng là lá lớn nhất do tầng 1 cắt.
  - Script Pi (`ai/training/pi_step4.py`, không cần torch) đã kiểm tra khớp Ultralytics trên 50 ảnh: tầng 1 168/168 lá, tầng 2 xác suất lệch 0 (`make toi-uu` bước `kiem-pi`).

## 2. Kết quả chính (`ketqua/m2_optimization.csv`)

### Tầng 1 tìm lá (test tầng 1, 445 ảnh)

| Định dạng | MB | mAP50 | Pi P50 / P95 (ms) | RAM đỉnh (MB) |
|---|---|---|---|---|
| PyTorch FP32 | 6,5 | 0,942 | – | – |
| NCNN FP32 | 12,6 | 0,936 | 249 / 258 | 176 |
| **NCNN FP16** | **6,3** | **0,936** | **251 / 258** | **177** |
| ONNX FP32 | 12,7 | 0,936 | 325 / 340 | 141 |
| ONNX INT8 | 3,5 | 0,930 | 264 / 277 | 142 |

### Tầng 2 cà chua

Báo nhầm = lá khỏe bị báo "Có vấn đề" (ngưỡng 0,5).

| Model / định dạng | MB | Tham số | GFLOPs | val F1 | val báo nhầm | Pakistan val F1 | Pakistan test F1 / báo nhầm | test_lab F1 | Pi P50 / P95 (ms) | RAM (MB) |
|---|---|---|---|---|---|---|---|---|---|---|
| **v5 NCNN FP16** | **2,9** | 1,44 M | 0,41 | **0,853** | 5,6% | 0,908 | 0,924 / 4,5% | 0,932 | **35 / 51** | 93 |
| v5 ONNX INT8 | 1,6 | 1,44 M | 0,41 | 0,846 | 5,6% | 0,958 | 0,909 / 9,1% | 0,932 | 24 / 40 | 97 |
| tỉa 30% NCNN FP16 | 1,3 | 0,66 M | 0,18 | 0,810 | 5,6% | 0,851 | 0,865 / 11,4% | 0,890 | 24 / 40 | 79 |
| tỉa 50% NCNN FP16 | 0,7 | 0,37 M | 0,14 | 0,821 | 5,6% | 0,831 | 0,827 / 20,5% | 0,862 | 22 / 38 | 75 |
| KD NCNN FP16 | 2,9 | 1,44 M | 0,41 | 0,843 | 4,2% | 0,905 | 0,924 / 4,5% | 0,905 | 34 / 51 | 93 |

FP32 và FP16 của NCNN cho cùng độ chính xác. Đủ mọi dòng (PyTorch, NCNN FP32/FP16, ONNX FP32/INT8) xem trong CSV.

### Chuỗi 2 tầng thật trên Pi (tầng 1 → cắt lá → tầng 2 v5)

_Đọc `m2_toi_uu_pi.csv`: ở các dòng `chuoi_*`, cột `tien_xu_ly_ms` = **cả tầng 1** (tiền xử lý + suy luận + hậu xử lý), `hau_xu_ly_ms` = **cắt lá + tầng 2**, `suy_luan_ms` = 0 (không tách riêng)._

| Định dạng | 1 lá/ảnh P50 / P95 | tối đa 5 lá (TB 2,3 lá/ảnh) P50 / P95 | RAM đỉnh |
|---|---|---|---|
| NCNN FP32 | 288 / 297 ms | 305 / 400 ms | 204–209 MB |
| **NCNN FP16** | **282 / 290 ms** | **304 / 401 ms** | **206–209 MB** |
| ONNX FP32 | 480 / 527 ms | 528 / 637 ms | 148–155 MB |
| ONNX INT8 | 365 / 409 ms | 375 / 458 ms | 154–156 MB |

### Ảnh cỡ camera thật 3280×2464 (đo bổ sung 25/11 tối, theo nhóm 17:38 ý 2)
Camera Pi V2 (imx219) chụp full-res, JPEG chất lượng 93, mỗi ảnh khoảng 1,5–2 MB. Hai bộ ảnh:
- `anh_cam`: 20 ảnh chụp thật bằng camera Pi. Trời tối nên ảnh đen, không có lá; chỉ đo được phần đọc ảnh + tầng 1.
- `anh_8mp`: 19 ảnh gốc độ phân giải cao của vườn Pakistan (test), đưa về đúng 3280×2464, chất lượng 93. Có lá thật.

Đo bằng `PI4_ANH=<thư mục> python pi_step4.py --tat-ca --chi ...`; dòng `*_anh_cam` / `*_anh_8mp` trong `m2_toi_uu_pi.csv`.

| Cấu hình (NCNN FP16) | Ảnh | Đọc ảnh (giải mã JPEG) | P50 / P95 | Lá/ảnh | RAM đỉnh |
|---|---|---|---|---|---|
| Tầng 1 | 1280 px (bảng trên) | 11 ms | 251 / 258 ms | – | 177 MB |
| Tầng 1 | camera 8 MP | 118 ms | 362 / 369 ms | – | 256 MB |
| Tầng 1 | 8 MP vườn | 98 ms | 346 / 361 ms | – | 256 MB |
| Chuỗi 1 lá | 8 MP vườn | 100 ms | 403 / 422 ms | 1,0 | 275 MB |
| Chuỗi tối đa 5 lá | 8 MP vườn | 103 ms | 474 / 555 ms | 2,8 | 275 MB |

- **Đọc + thu nhỏ ảnh 8 MP mất khoảng 110–125 ms** (giải mã 100–120 ms, letterbox về 512 chỉ 7 ms), dưới ngưỡng 300 ms. → **Không cần** luồng chụp 1640×1232 riêng cho tầng 1.
- **Vẫn đạt KPI:** P95 0,42 s (1 lá) và 0,56 s (tối đa 5 lá).
- **Lưu ý cho phần mềm trạm:** lá cắt từ ảnh 8 MP to hơn, nên mỗi lá tốn khoảng 60 ms (ảnh 1280 px chỉ khoảng 30 ms), chủ yếu do thu nhỏ lá về 224. Ảnh 10 lá ước khoảng 0,1 + 0,25 + 10 × 0,06 ≈ 0,95 s, sát KPI. Trạm nên:
  - giới hạn **tối đa 5–6 lá lớn nhất mỗi ảnh** (giống cách đo), hoặc
  - thu nhỏ lá to bằng cv2 trước khi đưa vào tầng 2 (cần kiểm lại độ chính xác).

### Năng lượng (`ketqua/m2_nang_luong_pha.csv`) – **ƯỚC TÍNH, chưa đo bằng đồng hồ**
Pi 4 không có cảm biến dòng và nhóm chưa có đồng hồ USB.
- **Đo thật:** % CPU (/proc/stat), số ảnh/giây, nhiệt, mỗi pha 60 giây.
- **Ước tính:** W = 2,7 + (6,4 − 2,7) × %CPU. Số công bố cho Pi 4B: nghỉ 2,7 W, `stress --cpu 4` 6,4 W (pidramble.com).
- **Khoảng sai số:** 2,1–6,41 W đến 2,89–7,28 W (cnx-software.com, 01/12/2019).

| Pha | ảnh/giây | CPU | W ước tính | J/ảnh (khoảng) |
|---|---|---|---|---|
| Nghỉ | – | 0,4% | 2,7 | – |
| Chuỗi NCNN FP32 | 3,54 | 88% | 6,0 | 1,69 (1,67–1,91) |
| **Chuỗi NCNN FP16** | 3,59 | 89% | 6,0 | **1,67 (1,65–1,89)** |
| Chuỗi ONNX FP32 | 2,22 | 99% | 6,4 | 2,87 (2,87–3,26) |
| Chuỗi ONNX INT8 | 2,80 | 99% | 6,4 | 2,27 (2,27–2,58) |

Không có hạ xung (throttled = 0x0); nhiệt cao nhất 70 °C khi đo liên tục.

### NCNN trên GPU (Vulkan, V3D 4.2) so với CPU (`ketqua/m2_ncnn_vulkan_vs_cpu.csv`)
Tầng 2: 719 ms so với 35 ms trên CPU. Tầng 1: 5,7 giây so với 0,25 giây. **Chậm hơn khoảng 21–23 lần**, nên không dùng.

## 3. Cấu hình chọn để triển khai
**Tầng 1 NCNN FP16 + tầng 2 v5 NCNN FP16** (CPU, 4 luồng).
- Chuỗi P95 290 ms (1 lá) / 401 ms (tối đa 5 lá, trung bình 2,3 lá/ảnh), RAM đỉnh 209 MB. **Đạt KPI P95 ≤ 1 s và RAM ≤ 1 GB**, còn dư khoảng 2,5 lần.
- Ước tính khoảng 1,7 J/ảnh.
- Dung lượng chỉ còn một nửa so với FP32, độ chính xác không đổi.
- Các model chính còn lại (ớt v5, lá dưa leo v2, quả dưa leo v2, tên bệnh 2b) cùng kiến trúc YOLOv8n-cls 224, đã xuất NCNN FP16 và **đo trên Pi**.
  - P50 34 ms, P95 49–52 ms, RAM khoảng 93 MB.
  - Kết quả giống PyTorch: xác suất lệch ≤ 0,02, không lá nào đổi lớp trên 30 lá.
  - Trường hợp nặng nhất (cà chua bị bệnh, chạy thêm tầng 2b): khoảng 0,25 + 0,035 + 0,035 ≈ 0,32 s/lá.

## 4. Kỹ thuật đã thử nhưng không chọn (và vì sao)
- **INT8:**
  - **Tầng 1:** INT8 nhỏ hơn (3,5 MB), mAP50 giảm nhẹ (0,936 → 0,930).
    - **Trong cùng ONNX Runtime, INT8 có tăng tốc:** tầng 1 P50 325 → 264 ms (−19%), cả chuỗi 480 → 365 ms (−24%).
    - **Nhưng NCNN FP32/FP16 vẫn nhanh hơn ONNX INT8:** P95 258 so với 277 ms.
    - Lý do: NCNN tối ưu cho ARM tốt hơn ORT. Pi 4 (Cortex-A72, ARMv8.0) thiếu lệnh tích vô hướng INT8 (SDOT, có từ ARMv8.2), nên lợi ích của INT8 nhỏ hơn trên CPU mới.
    - Đã đính chính câu cũ "lượng tử hóa không tăng tốc" (nhóm chỉ ra 25/11 17:38).
    - Bài học: lượng tử hóa cả đầu ra YOLO (tọa độ 0–512 gộp với điểm 0–1 trong 1 thang INT8) làm **mất hết lá** (0 lá / 20 ảnh). Phải chỉ lượng tử hóa Conv.
  - **Tầng 2:** INT8 nhanh hơn 11 ms (24 so với 35 ms), nhưng chỉ bớt khoảng 4% thời gian cả chuỗi. val F1 0,846 < 0,853 và báo nhầm Pakistan test tăng 4,5% → 9,1%. **Không đáng.**
- **FP16 không nhanh hơn FP32** (tầng 1 251 so với 249 ms). A72 không tính FP16 bằng phần cứng; NCNN chỉ lưu trọng số FP16 rồi tính FP32. Lợi ích của FP16 là **file nhỏ một nửa**, độ chính xác không đổi, nên vẫn chọn FP16.
- **Pruning 30% / 50%:**
  - Tham số giảm 54% / 75%, GFLOPs giảm 56% / 66%, tầng 2 trên Pi nhanh hơn 31% / 37%.
  - Nhưng val F1 tụt 0,853 → 0,810 / 0,821, báo nhầm Pakistan test tăng lên 11% / 20%.
  - Tầng 2 chỉ chiếm khoảng 12% thời gian chuỗi, nên lợi ích về tốc độ nhỏ, cái giá về độ chính xác lớn. **Không chọn.**
- **KD:** val F1 0,843 so với 0,853 của v5 (không hơn, trong mức nhiễu), cùng kích thước và tốc độ. KD **không cải thiện** model đã tốt; ghi kết quả âm này trung thực. **Không chọn.**
- **ONNX Runtime:** chậm hơn NCNN 31–67% ở FP32. Chuỗi ONNX FP32 (480 ms) còn chậm hơn tổng hai tầng chạy riêng, có thể do tranh luồng giữa 2 phiên ORT. Giữ NCNN.
- **TFLite:** không thử. NCNN đã đủ nhanh và Ultralytics xuất NCNN trực tiếp; thêm một runtime nữa không giúp quyết định.

## 5. Giới hạn
- **Năng lượng là ước tính** (mô phỏng từ %CPU đo thật). Người dùng quyết định 25/11 **không mua đồng hồ USB**, nên báo cáo dùng số ước tính và ghi rõ khoảng sai số. Nếu sau này có đồng hồ thì chạy `make nangluong4`.
- **Ảnh đo độ trễ chính** là ảnh vườn 1280 px; đã đo bổ sung ảnh cỡ camera 8 MP (mục trên). Ảnh nhà màng thật (nhiều lá) đo ở Step 6.
- **Số lá mỗi ảnh ảnh hưởng độ trễ.** Chế độ "tối đa 5 lá" trên ảnh mẫu thực tế chỉ có **trung bình 2,3 lá/ảnh**. Mỗi lá thêm khoảng 30 ms (cắt + tầng 2). Ước tính 10 lá/ảnh khoảng 0,25 + 10 × 0,03 ≈ 0,55 s, vẫn dưới 1 s; cần đo lại bằng ảnh nhà màng thật.
- **Độ chính xác tầng 2** đo trên lá do tầng 1 cắt (2 tầng thật), theo HANDOFF 15 (25/11 16:35).

## 6. Chạy lại
```
mingw32-make toi-uu       # tia, kd, xuat, chinh-xac, goi-pi, kiem-pi (PC)
mingw32-make deploy4      # chep goi do len ~/smartfarm/step4 tren Pi
mingw32-make bench4       # do 100 lan moi cau hinh + tong hop m2_optimization.csv
mingw32-make nangluong4   # cac pha 60 s: %CPU that + uoc tinh W, J/anh
```
