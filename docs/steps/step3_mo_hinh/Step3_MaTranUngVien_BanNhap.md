# Step 3 — Chọn mô hình & huấn luyện: Candidate Model Matrix (bản nháp 25/11/2026)


## 0. Tóm tắt (đọc 5 dòng này là đủ để trả lời thầy)
1. So **6 ứng viên** trên cùng ảnh test: baseline màu (không AI), SVM tuần 11, **A** (1 model phân lớp cả ảnh), **B** (2 tầng: tìm lá → phân lớp từng lá), B với MobileNetV3-Small, model lớn YOLOv8s-cls.
2. Baseline màu và SVM bị loại: báo nhầm lá khỏe ở ảnh vườn 23–77%.
3. **Chọn B (YOLOv8n 512 tìm lá + YOLOv8n-cls 224 Khỏe/Có vấn đề)**, dù A ngang B trên ảnh test chụp gần 1 lá: camera trạm chụp cả luống nhiều lá nên cần biết *lá nào* bệnh và cần "không thấy lá → Không kết luận".
4. Từ 25/11, tầng 2 cà chua và ớt dùng bản **v5** (train thêm ảnh vườn 2 nguồn mới), chọn bằng quy tắc trên val chốt trước khi xem test.
5. **KPI chưa đạt hết:** cà chua báo nhầm 17% trên test_field Mendeley (KPI ≤ 10%) nhưng 4,5% trên ảnh vườn Pakistan chưa thấy; test_lab F1 0,93 (KPI ≥ 0,95). Nguyên nhân chính là **khác biệt giữa các nguồn ảnh**, không phải kiến trúc. Số cuối cùng đo trên ảnh nhà màng của nhóm ở Step 6.

## 1. Cách đo (giống nhau cho mọi ứng viên)
- **Đầu ra mỗi lá:** Khỏe / Có vấn đề / Không chắc chắn (p = xác suất bệnh; p ≥ hi → Có vấn đề, p < lo → Khỏe, còn lại → Không chắc chắn). Bảng ma trận dùng ngưỡng 0,5 để so công bằng; vùng Không chắc chắn ghi riêng ở mục 6.
- **Báo nhầm** = lá khỏe bị báo "Có vấn đề" (KPI ≤ 10%). **Recall** = lá bệnh bị bắt (KPI ≥ 0,90). **Macro-F1** trên ảnh lab (KPI ≥ 0,95).
- **3 mức đo:**
  - *lá cắt đúng khung* (khung gán tay, giả sử tầng 1 đúng 100%) — chỉ để thấy lỗi riêng của tầng 2;
  - **2 tầng thật** (tầng 1 tự cắt lá → tầng 2) — **số chính thức**, giống trên Pi;
  - cả ảnh (ứng viên A).
- **Bộ test:**
  - `test_field` cà chua 221 lá (69 khỏe / 152 bệnh): Mendeley Bangladesh chụp ở vườn + PlantDoc;
  - `test_lab` cà chua 77 lá (32 / 45): Tomato-Village, lá hái rời nền giấy;
  - `test_field` dưa leo 191 lá (79 / 112);
  - **nguồn mới** (từ 25/11): 40% ảnh vườn Pakistan (cà chua, 44 / 156), 40% ảnh ruộng Ấn Độ (ớt, 128 / 448).
- **Khoảng tin cậy 95% (KTC)** tính bằng bootstrap. Vì chỉ có 69 lá khỏe, 1 lá sai = 1,4 điểm %, nên 2 con số chênh nhau vài % thường **không khác nhau thật**.
- Nhãn: nhãn chốt 24/11 (39 lá val/test có đốm li ti dày đổi sang "Có vấn đề" theo người xem mù; train giữ nhãn gốc). Số theo nhãn cũ ghi ở mục 5.

## 2. Ma trận ứng viên — cà chua, `test_field` (221 lá: 69 khỏe / 152 bệnh)
| Ứng viên | Báo nhầm lá khỏe (KTC 95%) | Recall bệnh | Macro-F1 | Tham số | Dung lượng | GFLOPs | Trễ PC P95 | Trễ Pi P95 |
|---|---|---|---|---|---|---|---|---|
| Màu, cả ảnh (không AI) | 75,4% (64,9–84,9) | 52,0% | 0,39 | 1 ngưỡng | 0 | — | 6,3 ms | (Step 4) |
| Màu, lá cắt | 76,8% (66,2–86,7) | 61,2% | 0,42 | 1 ngưỡng | 0 | — | 3,9 ms | (Step 4) |
| SVM HSV+LBP tuần 11, cả ảnh | 58,0% (46,0–69,0) | 98,0% | 0,72 | 149,6 k | 1,22 MB | — | 17,9 ms | (Step 4) |
| SVM tuần 11, lá cắt | 47,8% (35,9–60,0) | 95,4% | 0,76 | 145,2 k | 1,18 MB | — | 12,3 ms | (Step 4) |
| **A** YOLOv8n-cls 224, cả ảnh | **4,3% (0–9,7)** | 91,4% | 0,919 | 1,44 M | 2,96 MB | 0,41 | 15,7 ms | ~52 ms (cùng kiến trúc tầng 2, đo trên lá cắt) |
| B tầng 2 v2, lá cắt đúng khung | 7,2% (1,5–13,9) | 94,1% | 0,927 | 1,44 M | 2,96 MB | 0,41 | 10,0 ms | (Step 4) |
| **B 2 tầng thật, v2** | 10,1% (3,5–17,9) | 92,8% | 0,907 | 4,58 M | 9,44 MB | 6,01 | 52,6 ms | 297 ms (1 lá) / 400 ms (≤ 5 lá), NCNN FP32 |
| B tầng 2 MobileNetV3-Small, lá cắt đúng khung | 13,0% (5,6–21,5) | 96,7% | 0,925 | 1,52 M | 6,2 MB | 0,12 | 24,2 ms | (Step 4) |
| B 2 tầng thật, MobileNetV3-Small | 8,7% (2,9–15,9) | 97,4% | 0,947 | 4,66 M | 12,68 MB | 5,72 | 58,7 ms | (Step 4) |
| **B 2 tầng thật, v5 (CHÍNH từ 25/11)** | **17,4% (8,8–26,4)** | 94,1% | 0,888 | 4,58 M | 9,44 MB | 6,01 | ≈ v2 (cùng kiến trúc) | **290 ms (1 lá) / 401 ms (≤ 5 lá), NCNN FP16** |
| Model lớn YOLOv8s-cls (tầng 2, lá cắt) | 17,4% | — | val F1 0,866 | lớn hơn ~3,5× | — | — | — | không đưa lên Pi |

Ghi chú: "Màu, lá cắt" KTC lấy từ `m2_candidates.csv` cột `kt95_*`. Hàng v5 lấy từ `m2_tang2_lan2_so_sanh.csv` (model `v5vuon_s0`, đầu vào `la_t1`). Tham số/GFLOPs của B = tầng 1 + tầng 2. Cột Pi: đo thật trên Pi 4 ở Step 4 (`40_Step4_ToiUu_ChoEdge/m2_ket_qua_toi_uu.md`), tính cả đọc ảnh + tiền/hậu xử lý; baseline màu/SVM không triển khai nên không đo. B đạt KPI P95 ≤ 1 s.

**Cà chua `test_lab` (77 lá, macro-F1; KPI ≥ 0,95):** màu 0,73 · SVM 0,81 · A 0,89 · B khung đúng 0,88 · B 2 tầng thật v2 0,90 · MobileNetV3 khung đúng 0,946 · MobileNetV3 2 tầng thật 0,92 · **v5 2 tầng thật 0,93**. Chưa ứng viên nào đạt 0,95.

## 3. Các cây khác
**Dưa leo lá, `test_field` (191 lá: 79 khỏe / 112 bệnh):**
| Ứng viên | Báo nhầm (KTC 95%) | Recall | Macro-F1 | Trễ PC P95 |
|---|---|---|---|---|
| Màu (cả ảnh / lá cắt) | 22,8% (13,6–32,5) | 42,0% | 0,56 | 10,8 / 5,4 ms |
| SVM cả ảnh / lá cắt | 31,6% / 32,9% | 98,2% | 0,85 / 0,84 | 19,1 / 10,7 ms |
| A cả ảnh | 6,3% (1,3–12,3) | 99,1% | 0,967 | 11,1 ms |
| B lá cắt đúng khung | 5,1% (1,2–10,7) | 99,1% | 0,973 | 7,9 ms |
| **B 2 tầng thật (CHÍNH, v2)** | **9,1% (2,9–15,8)** | 98,2% | 0,950 | 40,2 ms |

1,6% ảnh dưa leo tầng 1 không thấy lá → "Không kết luận" (không tính là đoán sai). Thử fine-tune thêm ảnh trộn (v2ft_mix) không hơn quá 0,01 F1 trên val → giữ v2.

**Ớt lá:**
| Bộ test | Model | Báo nhầm (KTC 95%) | Recall | Macro-F1 |
|---|---|---|---|---|
| `test_field` PlantDoc ớt chuông (chỉ 14 lá: 7 / 7) | v2 / v5 | 28,6% / 28,6% (2/7 lá) | 100% / 85,7% | 0,85 / 0,78 — **quá ít ảnh, không kết luận** |
| Ruộng Ấn Độ, 40% test (576 lá: 128 / 448) | v2 | 10,2% (5,6–15,7) | 78,1% | 0,77 |
| Ruộng Ấn Độ, 40% test | **v5 (CHÍNH)** | 3,1% (0,7–6,5) | 98,4% | 0,97 |
| Ruộng Ấn Độ, test **bỏ 291 ảnh có cùng lá trong train** (n = 285) | **v5 (CHÍNH)** | **5,6% (1,3–11,6)** | 97,7% | **0,958** |
| `test_lab` Bangladesh nền giấy (231 lá: 70 / 161) | v2 / v5 | 2,9% / 4,3% | 100% / 100% | 0,99 / 0,98 |

**Quả dưa leo (Chụp quả, phân lớp cả ảnh):** đúng 100% trên 72 ảnh test cùng nguồn Sultana (37 ảnh không giống ảnh train nào, cosine < 0,85, cũng đúng hết). Cần ảnh quả thật để kiểm chứng (Step 6).

**Tầng 1 (tìm lá, 1 lớp, mọi loài):** YOLOv8n 512 bản v2 mAP50 0,942 trên test tầng 1, so với best.pt tuần 11 (gộp 7 lớp thành 1) 0,844; riêng cà chua 0,955 so với 0,797 (`ketqua/m2_tang1_so_voi_tuan11.csv`).

**Tầng 2b — tên bệnh cà chua (9 bệnh, chỉ chạy khi tầng 2 báo "Có vấn đề"):** đúng 1 tên 55% (vườn, 56 lá) / 69% (lab, 45 lá); **đúng trong 3 tên 87,5% / 97,8%**; ảnh vườn Pakistan chưa thấy: đúng trong 3 tên 76%, 1 tên 48%. Khảm lá 0/7, xoăn vàng lá gần như 0. → App hiện **"3 bệnh nghi ngờ"**, ghi rõ là gợi ý, không phải chẩn đoán. Bản v2 thêm ảnh Dhaka (12 lớp) không hơn v1 trên val (top-1 0,61 vs 0,67) → giữ v1.

## 4. Vì sao chọn B, vì sao YOLOv8n-cls, vì sao v5
**B (2 tầng) thay vì A (1 model cả ảnh):**
- Trên bộ test này A **ngang hoặc hơn** B: cà chua báo nhầm 4,3% vs 10,1%, nhưng KTC chồng nhau (0–9,7% và 3,5–17,9%) → không khác nhau rõ. Ta nói thẳng điều này trong báo cáo.
- A thắng vì ảnh test là **ảnh chụp gần 1 lá**. Camera trạm chụp cả khay 50×50 cm từ 1,2 m, mỗi ảnh nhiều lá → A chỉ nói "ảnh có bệnh", không chỉ được lá nào, không đếm được số lá bệnh, không áp được luật 2/3 theo vị trí lá.
- B có lối thoát an toàn: tầng 1 không thấy lá (ảnh mờ, tối, che) → "Không kết luận" thay vì đoán bừa.
- Tầng 1 dùng chung cho 3 cây; tầng 2 nhỏ (2,96 MB), thay riêng từng cây mà không train lại tầng 1.
- Cái giá: B nặng hơn ~3 lần (9,44 MB, 6,01 GFLOPs, PC 52,6 ms so với 2,96 MB, 0,41 GFLOPs, 15,7 ms). Trên Pi dự kiến vẫn dưới KPI 1 s/ảnh — Step 4 đo để chốt.

**YOLOv8n-cls thay vì MobileNetV3-Small cho tầng 2:**
- MobileNetV3 tốt hơn một chút trên `test_field` (2 tầng thật 8,7% vs 10,1%) và test_lab (0,946 vs 0,88 khi khung đúng), nhưng trên ảnh vườn nguồn lạ Pakistan còn tệ hơn (báo nhầm 82% vs 70%).
- YOLOv8n-cls đi cùng đường xuất Ultralytics → NCNN đã chạy được trên Pi ở M0; MobileNetV3 (torchvision) phải đi ONNX → pnnx/NCNN, thêm rủi ro khi chỉ còn 1 tuần.
- MobileNetV3-Small được giữ làm **student** cho thí nghiệm Knowledge Distillation ở Step 4.

**Model lớn không giúp:** YOLOv8s-cls có val F1 cao nhất (0,866) nhưng ảnh vườn báo nhầm 17,4% → model to hơn không sửa được lỗi do dữ liệu.

**v5 thay vì v2 (cà chua, ớt):**
- v2 chỉ thấy lá khỏe của 1 nguồn → ảnh vườn nguồn lạ Pakistan (cả cây) báo nhầm 70% lá khỏe; ớt ruộng Ấn Độ recall chỉ 78%.
- v5 train thêm lá do tầng 1 tự cắt + ảnh Dhaka (lab) + 40% ảnh vườn Pakistan (cà chua) / 40% ảnh ruộng Ấn Độ (ớt); 20% vào val; **chấm trên 40% còn lại**.
- **Quy tắc chọn chốt trước khi xem kết quả: chọn trên val** (val cũ + 20% val mới), không dùng test. (Khác với v2 hôm 24/11: v2 được chọn sau khi đã xem test → số 7,2% của v2 hơi lạc quan.)
- Đánh đổi: cà chua `test_field` Mendeley báo nhầm 10,1% → 17,4%; Pakistan 70% → 4,5%; test_lab F1 0,90 → 0,93.

## 5. Trung thực về KPI cà chua (trả lời câu hỏi "sao chưa đạt?")
| KPI (plan mục 2) | Cà chua v5 | Dưa leo v2 | Ớt v5 |
|---|---|---|---|
| Recall bệnh ảnh vườn ≥ 0,90 | ĐẠT 94% | ĐẠT 98% | ĐẠT 98% (Ấn Độ) |
| Báo nhầm lá khỏe ≤ 10% | **CHƯA** 17% test_field (KTC 9–26%); 4,5% Pakistan (3,6% sau khi bỏ rò rỉ) | ĐẠT 9,1% (sát ngưỡng, KTC 3–16%) | ĐẠT 5,6% Ấn Độ sau khi bỏ rò rỉ (KTC 1,3–11,6%); test_field 14 ảnh không kết luận |
| Macro-F1 ảnh lab ≥ 0,95 | **CHƯA** 0,93 | (không có bộ lab) | ĐẠT 0,98 |

Nguyên nhân, có bằng chứng:
1. **Nhãn nguồn:** nhiều lá Mendeley ghi "khỏe" có đốm trắng/vàng li ti dày (vết chích hút nhện đỏ/bọ trĩ hoặc cặn thuốc). Nhóm định nghĩa loại lá này là "Có vấn đề" (HANDOFF 15, 24/11) và đổi nhãn 39 lá val/test theo người xem mù. Cùng model v2: báo nhầm `test_field` **16,5% theo nhãn cũ → 7,2% theo nhãn mới** (`ketqua/m2_v3_so_sanh_nhan_cu_moi.csv`). Lỗi chính còn lại cũng là đốm chích hút li ti (`ketqua/m2_loi_b2tang_ca_chua_la.jpg`).
2. **Lỗi nằm ở dữ liệu, không ở model:** 12/14 lá khỏe bị báo nhầm là **cùng một lá** ở cả YOLOv8n-cls và MobileNetV3.
3. **Dao động giữa các lần train:** cùng dữ liệu, 3 seed khác nhau → báo nhầm `test_field` 14–22%. Con số 7–10% của v2 là một lần may, không nên viết như kết quả chắc chắn.
4. **Khác nguồn ảnh:** model làm tốt trên nguồn đã thấy lá khỏe, kém trên nguồn chưa thấy (v2: Mendeley 10% nhưng Pakistan 70%; v5: Pakistan 4,5% nhưng Mendeley 17%). Đây là giới hạn quan trọng nhất và là lý do Step 6 phải đo trên ảnh nhà màng thật.

Nhóm **không hạ ngưỡng KPI sau khi xem kết quả**. Báo cáo ghi: số trên bộ công khai + KTC + n; số chốt là ảnh nhà màng của nhóm (Step 6, chỉ test, không train — HANDOFF mục 2).

## 6. Vùng "Không chắc chắn" (giảm báo nhầm mà không giấu lỗi)
- Cà chua v2, vùng [0,3; 0,7) chọn trên val: báo nhầm 7,2% → 5,8%, 3,6% lá vào "Không chắc chắn", recall 92,1%, bỏ sót im lặng 5,9%.
- Ớt v5, vùng [0,42; 0,93): báo nhầm 3% → 0,8%, "Không chắc chắn" 6,4%.
- Lá "Không chắc chắn" hiện trên app là "cần xem lại", **không tính là đã bắt được bệnh** khi tính recall.
- Vùng của từng model ghi trong `m2_model_chinh/danh_sach_model.csv`; cà chua v5 dùng [0,3; 0,7).

## 7. Giới hạn cần nói rõ
- Ớt `test_field` chỉ 14 ảnh → dùng thêm 40% ruộng Ấn Độ. Chia 40/20/40 theo thứ tự ảnh làm **51% ảnh test Ấn Độ (291/576) có cùng lá trong train** (kiểm bằng đặc trưng CNN đã trừ vector trung bình, cosine ≥ 0,80, xác nhận bằng mắt; `ketqua/m2_ro_ri_cung_cay.csv`). Bỏ các ảnh đó: báo nhầm 3,1% → **5,6%**, F1 0,973 → 0,958 — vẫn đạt KPI, nhưng **số báo cáo chính dùng số sau khi bỏ rò rỉ**. Cà chua Pakistan: bỏ 33/200 ảnh, báo nhầm 4,5% → 3,6% (không bị lạc quan).
- v5 đã train trên ảnh Dhaka → số v5 trên Dhaka (báo nhầm 0%) là số trên ảnh đã thấy, **không dùng**. Số hợp lệ trên Dhaka là của v2 (nguồn chưa thấy): báo nhầm 16,8%, recall 94%, F1 0,75 (chỉ 101 lá khỏe).
- Cà chua `test_lab` chỉ 32 lá khỏe → báo nhầm trên lab không tin được.
- Dữ liệu 3 kho mới hiện chỉ nằm trong `.build` (tạo lại bằng `make ung-vien-lan2-du-lieu`), chưa vào `data_manifest.csv`.
- Độ trễ Pi đo trên ảnh Pakistan thu nhỏ 1280 px, chưa phải ảnh camera 3280×2464 → đo lại ở Step 6.

## 8. Hình và file để đưa vào báo cáo
- `ketqua/m2_candidates_pareto.png` — báo nhầm vs độ trễ/kích thước của mọi ứng viên (hình chính Step 3).
- `ketqua/m2_loi_b2tang_ca_chua_la.jpg`, `ketqua/m2_loi_b2tang_dua_leo_la.jpg` — ảnh lỗi của B 2 tầng thật.
- `ketqua/m2_candidates.csv`, `ketqua/m2_tang2_lan2_so_sanh.csv` — số đầy đủ, có KTC.
- `ketqua/m2_v3_so_sanh_nhan_cu_moi.csv` — nhãn cũ vs nhãn mới.
- `ketqua/m2_tang1_so_voi_tuan11.csv`, `ketqua/m2_ten_benh_cachua_test.csv`, `ketqua/m2_thay_yolov8s_cachua.csv`.
- `m2_model_chinh/README.md`, `danh_sach_model.csv` — model chính, md5, ngưỡng.

