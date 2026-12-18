# Model chính sau M2 (chốt 24/11 sáng)

Thư mục này giữ bản **duy nhất ngoài `.build`** của các model dùng tiếp cho Step 4–6. `make clean` xóa `.build`, nên model phải nằm ở đây.
File `.pt` không đưa vào git (`.gitignore: *.pt`). Danh sách, md5 và ngưỡng nằm trong `danh_sach_model.csv` (có trong git).

| Tầng | Model | Ghi chú |
|---|---|---|
| 1 – tìm lá | `tang1_la_yolov8n_512_v2.pt` | Tải từ `MyDrive/EdgeAI_M2/runs/tang1_la_yolov8n_512_v2/weights/best.pt` (6.482.794 byte, 24/11). test: mAP50 0,942. File `tang1_la_yolov8n_512_v1_LUOT1.pt` là model lượt 1 (tải nhầm 24/11, giữ để so), không dùng |
| 2 – cà chua lá (v2, **rollback**) | `tang2_ca_chua_la_yolov8ncls_224_v2.pt` | Train CPU máy, train nhãn gốc. Nhãn mới (39 lá đốm dày = Có vấn đề), test_field: báo nhầm 7,2%, recall 94,1%; test_lab F1 0,88 (**chưa đạt 0,95**) |
| 2 – dưa leo lá | `tang2_dua_leo_la_yolov8ncls_224_v2.pt` | test_field: báo nhầm 5,1%, recall 99,1% |
| 2 – ớt lá (v2, **rollback**) | `tang2_ot_la_yolov8ncls_224_v2.pt` | test_lab F1 0,99; test_field chỉ 14 ảnh |
| **2 – cà chua lá (CHÍNH từ 25/11)** | `tang2_ca_chua_la_yolov8ncls_224_v5.pt` | Train thêm lá do tầng 1 cắt + ảnh Dhaka (lab) + 40% ảnh vườn cả cây Pakistan. Vườn Pakistan (test 40%, chưa thấy): báo nhầm **4,5%** (v2: 70%), recall 94%; test_field Mendeley báo nhầm 17% (v2: 10%), test_lab F1 0,93. Vùng Không chắc [0,3; 0,7) |
| **2 – ớt lá (CHÍNH từ 25/11)** | `tang2_ot_la_yolov8ncls_224_v5.pt` | Train thêm 40% ảnh ruộng Ấn Độ. Ruộng Ấn Độ (test 40%): báo nhầm 3%, recall 98%, F1 0,97 (v2: 10% / 78% / 0,77). Vùng [0,42; 0,93) |
| 2 – quả dưa leo | `tang2_dua_leo_qua_yolov8ncls_224_v2.pt` | 100% trên 72 ảnh cùng nguồn (cần ảnh thật kiểm chứng) |
| 2b – tên bệnh cà chua | `tang2b_ten_benh_ca_chua_yolov8ncls_224_v1.pt` | Thêm 25/11. 9 bệnh (PlantDoc + Tomato-Village). **Chỉ chạy khi tầng 2 cà chua báo "Có vấn đề"**, hiện **3 bệnh nghi ngờ**: đúng trong 3 là 87,5% (vườn) / 97,8% (lab); chỉ 1 tên thì đúng 55% / 69%; khảm lá (mosaic) 0/7. `ketqua/m2_ten_benh_cachua_test.csv` |

**Quy tắc 3 mức tầng 2** (p = xác suất bệnh): p ≥ hi → "Có vấn đề"; p < lo → "Khỏe"; còn lại → "Không chắc chắn". lo/hi từng model trong `danh_sach_model.csv`.

**Vì sao cà chua dùng v2 chứ không phải v3:** xem `NHAT_KY_BAN_GIAO.md` 2 mục 24/11 sáng (02:10 và mục kế tiếp), `ketqua/m2_v3_so_sanh_nhan_cu_moi.csv`.
Số test của v2 cà chua hơi lạc quan vì đã chọn v2 sau khi xem test; số cuối cùng phải đo trên ảnh nhà màng của nhóm (Step 6).

**25/11 – vì sao đổi cà chua và ớt sang v5:** model v2 chỉ thấy lá khỏe của 1 nguồn, nên báo nhầm 58–70% lá khỏe ở ảnh vườn nguồn lạ (Pakistan). Chọn trên val (val cũ + 20% val ảnh vườn mới), không dùng test. Tổ hợp v5 + MobileNetV3 điểm val cao hơn 0,011 (nhiễu, 24 lá khỏe) nhưng xét 5 lá/ảnh kém hơn (F1 val 0,875 vs 0,93) và cần 2 model → chọn v5 một mình. Dưa leo giữ v2 (v2ft_mix chỉ hơn 0,006 < 0,01). Tên bệnh giữ v1. Chi tiết: `ketqua/m2_tang2_lan2_so_sanh.csv`, nhật ký 25/11.
