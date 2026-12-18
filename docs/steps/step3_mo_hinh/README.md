# Step 3 — Model Selection & Training

Điểm Proposal V2: **4/4**.

**Thầy cần / thư mục này chứa:** Candidate Model Matrix: baseline màu, SVM, A (cả ảnh), B (2 tầng) so trên cùng test_field.

**Đang có (25/11):**
- `Step3_MaTranUngVien_BanNhap.md`: **Candidate Model Matrix** (6 ứng viên × cà chua/dưa leo/ớt, có KTC 95%), lý do chọn B 2 tầng + YOLOv8n-cls + v5, trung thực về KPI chưa đạt, giới hạn — **dùng file này để viết báo cáo Step 3**
- `m2_model_chinh/`: model chính cho Step 4–6 (tầng 1 v2; tầng 2 cà chua/ớt **v5**, dưa leo/quả v2; tầng 2b tên bệnh v1), `README.md`, `danh_sach_model.csv` (md5 + vùng Không chắc chắn)
- `ketqua/`: `m2_candidates.csv`, `m2_tang2_lan2_so_sanh.csv`, `m2_candidates_pareto.png`, ảnh lỗi `m2_loi_b2tang_*.jpg`, so nhãn cũ/mới, tên bệnh, tầng 1 so với tuần 11
- `tuan11_yolov8n_tim_la_cachua/best.pt`: YOLOv8n **phát hiện 7 lớp** (healthy + 6 bệnh cà chua) của tuần 11. **Không phải** model tìm lá 1 lớp (tên thư mục đặt nhầm, giữ nguyên để không vỡ đường dẫn). Chỉ dùng làm mốc so sánh: 18/20 lá khỏe ảnh vườn bị báo bệnh (`ketqua/m0_bestpt_tuan11_anh_vuon.csv`)

**Cần làm:**
- Step 4 điền cột "Trễ Pi P95" (`tre_pi_p95_ms`) cho A và B (nhóm, khi bật Pi)
- Số cuối cùng của KPI đo trên ảnh nhà màng (Step 6)

Số đo thật, bảng, hình → `ketqua/`. Mỗi lần thêm/sửa file ở đây thì ghi 1 mục vào `NHAT_KY_BAN_GIAO.md`.

