# Step 4 — Model Optimization for Edge Deployment

Điểm Proposal V2: **2/4**.

**Thầy cần / thư mục này chứa:** Optimization Experiment Matrix: FP32 → FP16 → INT8, NCNN/TFLite, đo trước/sau trên Pi (dung lượng, độ trễ P50/P95, RAM, năng lượng, accuracy); nêu kỹ thuật không dùng và lý do.

**Đang có (25/11, đo thật trên Pi 4):**
- `Step4_BaoCao_BanNhap.md`: **lý thuyết 3 kỹ thuật (PTQ INT8, Pruning, KD) + bảng rút gọn + diễn giải + kết luận + giới hạn** — dùng file này để viết báo cáo/slide Step 4 (nhóm)
- `m2_ket_qua_toi_uu.md`: bảng đầy đủ và cách đo (nhóm)
- `ketqua/`: `m2_optimization.csv` (bảng tổng), `m2_toi_uu_chinh_xac.csv`, `m2_toi_uu_dung_luong.csv`, `m2_toi_uu_pi.csv` (+ `_tung_lan`), `m2_nang_luong_pha.csv` (điện năng **ước tính**), `m2_ncnn_vulkan_vs_cpu.csv`
- **Chọn:** tầng 1 + tầng 2 NCNN FP16 trên CPU; chuỗi P95 290 ms (1 lá) / 401 ms (≤ 5 lá), RAM 209 MB

**Cần làm:**
- Đo lại độ trễ bằng ảnh camera thật 3280×2464 khi có phần mềm trạm (Step 5/6)

Số đo thật, bảng, hình → `ketqua/`. Mỗi lần thêm/sửa file ở đây thì ghi 1 mục vào `NHAT_KY_BAN_GIAO.md`.


## Yêu cầu của thầy (thông báo sau buổi tư vấn 21/11) — phải có cả LÝ THUYẾT và BÁO CÁO cho đủ 3 kỹ thuật
1. **Quantization** — 8-bit, Post-Training Quantization.
2. **Pruning** — bỏ bớt nơ-ron/bộ lọc thừa.
3. **Knowledge Distillation** — mô hình nhỏ (student) học từ mô hình lớn (teacher).
→ Không được chỉ ghi "không dùng" cho pruning/distillation như plan cũ. Kế hoạch (bản 4.2):
| Kỹ thuật | Làm trên | Thí nghiệm | Đo |
|---|---|---|---|
| PTQ INT8 | Tầng 1 YOLOv8n + tầng 2 cà chua | FP32 → FP16 → INT8 (ảnh hiệu chuẩn từ val) bằng NCNN và/hoặc TFLite | dung lượng, P50/P95 trên Pi, RAM, năng lượng, accuracy/recall |
| Pruning | Tầng 2 cà chua (mô hình nhỏ, train nhanh) | Cắt bộ lọc theo độ lớn (structured, 30% / 50%) + fine-tune ngắn; so với không cắt | như trên; ghi rõ nếu cắt không có cấu trúc thì NCNN **không nhanh hơn** (bằng chứng trung thực) |
| Knowledge Distillation | Tầng 2 cà chua | Teacher lớn (ví dụ EfficientNet-B0/ResNet-50) train trên PC/Colab → student MobileNetV3-Small học từ teacher; so student học thường vs student có KD | accuracy/recall trên test_field, độ trễ student trên Pi |
Chỉ làm đủ 3 kỹ thuật trên **1 mô hình tầng 2 (cà chua)** để tiết kiệm thời gian; các cây khác dùng cấu hình thắng.
