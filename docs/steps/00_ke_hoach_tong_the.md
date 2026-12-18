# Plan tổng thể đồ án Edge AI — Nhóm 4 (bản 4.1, duyệt 20/11/2026; 21/11 00:00 người dùng chốt hướng B + ớt)

Hạn: **02/12/2026** (thuyết trình + sản phẩm chạy được). Ưu tiên: (1) thang điểm Step 1–8 của thầy, (2) khách hàng mục tiêu, (3) độ bóng bẩy.
Chi tiết kỹ thuật cho nhóm: `HANDOFF.md` (thư mục gốc). Dữ liệu: `20_Step2_DuLieu/DATASETS.md`. Trạng thái mới nhất: `NHAT_KY_BAN_GIAO.md`.

## Thay đổi so với bản 3
- Chốt mô hình **2 tầng** (tìm lá → Khỏe/Bệnh trên từng lá; cà chua thêm tên bệnh).
- Lọc tay PlantDoc xong: 878 → 695 ảnh. Tìm thêm dữ liệu cà chua khỏe và dưa leo (mục 3).
- Tiến độ trễ: chưa mua linh kiện, mốc gửi PCB 19/11 đã qua → lịch mới (mục 7), gửi PCB **23/11**, chạy breadboard trước.
- Code giao cho nhóm; thư mục `C:\Users\Public\Edge AI` sắp xếp lại theo Step (20/11).
- Thầy hẹn tư vấn Step 5 & Step 6 sáng 21/11 (tiết 2–5, H101, mang KIT Edge nếu được).
- **Bản 4.1 (21/11 00:00):** người dùng chốt **hướng B + ớt**, mục tiêu làm được cả 3 cây:
  - lá cà chua, dưa leo, **ớt cay** (dữ liệu ớt cay thật thay cho ớt chuông) do camera trạm tự chụp;
  - thêm tính năng **"Chụp quả"** trong app: người trồng chụp quả bằng iPhone, Pi chấm Quả khỏe/Quả bệnh. Làm chắc cho dưa leo; cà chua và ớt nếu kịp.
  - Không làm nhận diện quả/thân bằng camera trạm (đưa vào future plan): thiếu dữ liệu quả có khung chụp trong vườn, camera khó thấy quả dưới tán lá.

## 1. Phạm vi
- **Khách hàng chính:** hộ làm nhà màng nhỏ trồng cây ăn quả giá trị cao (cà chua bi, dưa leo, ớt). Phụ: vườn sân thượng.
- **Đơn vị sản phẩm:** 1 trạm (Pi 4 + camera xoay) canh 2–4 luống; mỗi luống 1 node ESP32. Đồ án: 1 trạm + 2 node.
- **AI:** lá **Khỏe / Có bệnh / Không chắc chắn**; tên bệnh nghi ngờ chỉ làm kỹ cho cà chua. Quả (ảnh người trồng tự chụp): **Quả khỏe / Quả bệnh / Không chắc chắn**.
- **Cây:** cà chua + dưa leo + ớt cay — **cả 3 đều là mục tiêu** (bản 4.1). Quả: dưa leo bắt buộc; cà chua, ớt nếu kịp.
- **Dữ liệu:** chỉ dataset công khai.
- **"Đỡ mệt":** 1 app, 1 màn hình chính, chỉ báo khi cần làm gì; AI không tự bật bơm.

## 2. KPI
Recall "Có bệnh" ảnh vườn ≥ 0,90 · báo động giả trên lá khỏe ≤ 10% · macro-F1 ảnh lab ≥ 0,95 · độ trễ P95 trên Pi ≤ 1 s · RAM ≤ 1 GB · ghi năng lượng mỗi lần suy luận · mất internet 24 h không mất kết quả · tắt Pi 2 h node vẫn tưới · bơm không vượt giới hạn · ≤ 1 thông báo/luống/ngày khi bình thường.

## 3. Dữ liệu
| Cây | Đã có | Cần tải thêm |
|---|---|---|
| Cà chua | PlantDoc đã lọc: 34 khỏe / 501 bệnh (train), 5 / 47 (test). Tomato-Village: 216 khỏe + 299 bệnh (đã tải về `20_Step2_DuLieu\data\external`) | FieldPlant `Tomato_healthy` (không bắt buộc) |
| Dưa leo — lá | Nhà kính (Mendeley) 244 khỏe / 237 bệnh; ruộng (Sultana) 160 / 639 (đã có) | — |
| Dưa leo — quả | Sultana: 160 quả khỏe / 320 quả bệnh (Belly Rot, Pythium Fruit Rot) (đã có) | — |
| Cà chua — lá (bổ sung) | Mendeley ảnh vườn 482 khỏe / 546 bệnh (đã có) | — |
| Ớt cay — lá | PlantDoc ớt chuông 48 / 46 (tạm) | **Cần tải:** Mendeley wzc6r6w5w5 (Bangladesh, ảnh điện thoại ngoài ruộng: Fresh Leaf 432, Anthracnose 347, Cercospora 367, Leaf Curl 369) |
| Ớt — quả (nếu kịp) | — | Mendeley w9mr3vf56s (có lớp Green/Red/Rotten Chili) |
| Cà chua — quả (nếu kịp) | — | Mendeley swtt5wy2pr (Healthy Fruits, Target Spot Fruits) |
Vấn đề đã tìm ra (bằng chứng Step 2): lệch lớp 34 vs 501, tập test khỏe quá nhỏ, 9 cặp ảnh trùng khác nhãn bệnh, 5 ảnh test trùng train (đã loại), PlantDoc không có dưa leo, Tomato-Village là lá hái rời trên nền giấy.

## 4. Mô hình
Baseline màu · SVM (tuần 11) · A: phân lớp cả ảnh · **B: 2 tầng** (YOLOv8n tìm lá → phân lớp Khỏe/Bệnh mỗi cây). Tối ưu FP32 → FP16 → INT8, NCNN/TFLite, đo trên Pi.
Tổng số mô hình (bản 4.1): 1 mô hình tìm lá (tầng 1) + 3 mô hình lá Khỏe/Bệnh (cà chua có thêm tên bệnh, dưa leo, ớt) + 1 mô hình quả dưa leo (phân lớp cả ảnh, ảnh chụp tay). Mỗi mô hình nhỏ dùng chung một kiến trúc tầng 2 để train bằng cùng một script.

## 5. Kiến trúc
Trạm Pi 4 + camera + pan-tilt; Mosquitto, SQLite, FastAPI. Node ESP32 trên PCB: SHT30/DHT22, độ ẩm đất điện dung, quang trở, pH (tham khảo), relay → bơm 5 V nguồn riêng. MQTT có Last Will, node đệm số đo khi mất Pi. Firmware giới hạn bơm.

## 6. App
PWA trên iPhone qua Tailscale Funnel (HTTPS miễn phí), đăng nhập, thông báo đẩy. Màn hình: Vườn của tôi · Chi tiết luống · **Chụp quả** (chọn cây → chụp/chọn ảnh → Pi trả kết quả + lời khuyên "nhờ người có chuyên môn xác nhận") · Cài đặt. Giao diện thẻ kiểu Airtable + xanh lá kiểu Supabase.

## 7. Lịch mới
| Ngày | Việc | Ai |
|---|---|---|
| 20–21/11 | **M0**: Pi chạy model có sẵn + đo độ trễ. Sáng 21/11 mang KIT đi tư vấn Step 5 & 6 | Quang |
| 21/11 | **Mua linh kiện** (mục 10). Đồ cần gấp mua tại tiệm ở Đà Nẵng, pan-tilt đặt Shopee | Hải |
| 21–23/11 | **M1**: chuẩn bị + chia dữ liệu; vẽ PCB, **gửi Gerber 23/11** | Quang; Nguyên tải dữ liệu |
| 22–25/11 | **M2**: train 2 tầng cho 3 cây + mô hình quả dưa leo, ma trận ứng viên, ma trận tối ưu trên Pi | Quang |
| 23–26/11 | **M3**: firmware node trên breadboard, trạm Pi (MQTT, SQLite, camera, pan-tilt) | Quang; Hải test cảm biến |
| 25–28/11 | **M4**: app + đăng nhập + Tailscale + thông báo đẩy + màn hình Chụp quả | Quang |
| 28–29/11 | **M5**: PCB về, hàn, ráp | Hải + Quang |
| 29–30/11 | **M6**: chạy V&V, lấy số cho báo cáo | cả nhóm |
| 30/11–01/12 | **M7**: báo cáo, slide, video dự phòng, tập demo 2 lần | Hưng chủ trì |
| 02/12 | Báo cáo | cả nhóm |
**Thứ tự cắt nếu trễ (bản 4.1):** quả cà chua/quả ớt → màn hình Cài đặt → thông báo đẩy → pan-tilt (camera cố định) → PCB (breadboard) → tên bệnh cà chua. Không cắt: lá 3 cây + quả dưa leo chạy trên Pi có số đo, 1 node chạy thật, app tối thiểu, tài liệu Step.

## 8. Bằng chứng theo Step
1 Requirements + KPI · 2 Data Protocol (nguồn, nhãn, quy tắc lọc, chia tập chống rò rỉ, domain gap) · 3 Candidate Model Matrix · 4 Optimization Experiment Matrix · 5 Deployment Architecture + bảng tài nguyên + hành vi khi lỗi · 6 V&V Matrix có ngưỡng · 7 Lifecycle (Đúng/Sai, phiên bản, cập nhật/rollback, hiệu chuẩn) · 8 Responsible AI (an toàn bơm, nước/điện, ảnh có người, bảo mật app, giới hạn mô hình, rác điện tử).

## 9. Phân việc (đề xuất, nhóm tự đổi)
- **Quang:** toàn bộ code (Pi, AI, app, firmware), vẽ PCB, tích hợp.
- **Hải — phần cứng:** mua linh kiện 21/11; test từng cảm biến trên breadboard bằng code nhóm viết; nhận PCB, hàn 28–29/11; ráp trạm camera + pan-tilt.
- **Nguyên — dữ liệu + khách hàng:** tải tập lá ớt Mendeley wzc6r6w5w5 (bắt buộc), w9mr3vf56s và swtt5wy2pr (nếu kịp) vào `20_Step2_DuLieu\data\external`; xem lại 19 tấm ảnh ghép lọc PlantDoc, báo số id lọc sai; hỏi 2–3 người trồng (5 câu ở dưới) làm bằng chứng Step 1; bảng giá 1 node + 1 trạm.
- **Hưng — trưởng nhóm, tài liệu:** khung báo cáo + slide theo Step 1–8; đưa số từ các thư mục `ketqua` của từng Step vào bảng; V&V Matrix; kịch bản demo, video dự phòng, tập nói.

5 câu hỏi người trồng: (1) trồng cây gì, diện tích bao nhiêu? (2) mỗi vụ mất khoảng bao nhiêu vì bệnh lá? (3) hiện phát hiện bệnh bằng cách nào, mất bao lâu mỗi ngày? (4) một thiết bị chụp lá + báo qua điện thoại + tưới theo độ ẩm, giá bao nhiêu thì chịu mua? (5) điều gì ở các thiết bị/app nông nghiệp làm anh/chị thấy phiền?

## 10. Mua linh kiện (chưa mua gì, mua 21/11)
Giá chỉ là ước lượng để tính ngân sách, kiểm lại khi đặt. Tổng khoảng **1–1,3 triệu**.
| Món | SL | Ghi chú | Giá ước lượng |
|---|---|---|---|
| Bộ pan-tilt + 2 servo SG90 (Gói A đã chọn) | 1 | | 50–90k |
| Cáp camera Pi 50 cm (15 chân) | 1 | | 15–30k |
| Adapter 5 V 3 A + đầu DC cái | 2 | 1 cho servo, 1 cho bơm | 60–100k/cái |
| Đồng hồ đo USB (đo V, A, Wh) | 1 | cho KPI năng lượng | 50–150k |
| SHT30 (loại có vỏ càng tốt) hoặc DHT22 | 2 | thay DHT11 | 50–120k/cái |
| Cảm biến độ ẩm đất **điện dung** v1.2/v2.0 | 3 | thay loại điện trở chữ U (bị ăn mòn) | 15–30k |
| Module quang trở có chân **AO** (4 chân) | 2 | loại 3 chân đang có thường chỉ có DO | 8–15k |
| Relay 1 kênh 5 V có opto, kích được bằng 3,3 V | 3 | | 15–30k |
| Bơm chìm mini 3–6 V | 2 | | 15–30k |
| Ống silicon vừa đầu bơm | 2 m | | 10–20k/m |
| ESP32 **DOIT DevKit V1 30 chân** (hàng chân 25,4 mm, giống bo đang có) | 1 | dự phòng — **không mua loại 38 chân, không cắm vừa PCB** | 90–130k |
| Adapter **12 V** (≥ 1 A, jack 5,5×2,1) cho node | 2 | PCB hạ áp 12–24 V → 5 V bằng K7805-1000R3 | 60–100k |
| Linh kiện PCB node (K7805-1000R3, TVS 1.5KE30CA, 1N5822, 2 polyfuse 1,1 A ≥ 30 V, jack DC, domino 5,08 mm, hàng chân cái 1×15 ×2, nút 6×6 cao 13 mm ×4, 1N5819…) | theo file | **Danh sách đầy đủ: `90_Code/hardware/kicad/node_esp32/out/BOM_mua_linh_kien_SubModule.xlsx`** (nhóm lập, đã đối chiếu mạch) | điền giá vào file |
| Hàng rào cái 2,54 mm 1×40 | 4 thanh | cắm ESP32 lên PCB | 3–5k |
| Hàng rào đực 1×40 | 2 thanh | | 2–4k |
| Domino KF301 2P và 3P | 6 mỗi loại | cổng cảm biến, nguồn, bơm | 2–3k |
| Vỉ điện trở các loại (có 10 k, 20 k) | 1 | chia áp pH, kéo lên | 15–30k |
| Tụ 100 nF, 10 µF, 100 µF | vài cái mỗi loại | lọc nguồn | 10–20k |
| Breadboard 830 lỗ | 2 | chạy trước khi có PCB | 20–35k |
| Dây jumper đực-đực, đực-cái, cái-cái | 1 bộ mỗi loại | | 15–25k/bộ |
| Cáp micro-USB **có truyền dữ liệu** | 2 | nạp code ESP32 | 15–30k |
| Chậu cây con cà chua + dưa leo + **ớt cay** (vườn ươm) | 3 | để camera thấy lá thật khi demo | 20–50k/chậu |
| Quả dưa leo tươi (chợ, mua sát ngày demo) | 2–3 | demo "Chụp quả" → Quả khỏe; quả bệnh dùng ảnh in từ tập test | 10–20k |
Đã có: Pi 4 4GB đủ bộ, Pi Camera, ESP32 ×2, DHT11, pH PH0-14, cảm biến đất chữ U, cảm biến ánh sáng 3 chân (dùng tạm trên breadboard trong lúc chờ hàng).

## 11. Future plan
Nhận diện quả/thân bằng camera trạm (cần tự thu và đánh khung dữ liệu); van điện từ + phao báo hết nước; đèn LED chụp đêm; ESP32-CAM mỗi luống; cài Wi-Fi node qua app; thêm cây (dưa lưới); tự chụp ảnh vườn Đà Nẵng để train lại; đo pH đúng chuẩn.

## 12. Giới hạn phải nói thật
Camera là điểm canh, không quét toàn luống · chỉ dataset nên chưa chứng minh độ chính xác ở vườn Đà Nẵng · pH là số tham khảo · dữ liệu ớt cay và dưa leo chủ yếu từ Bangladesh, dưa leo nhà kính bị ám vàng do đèn · quả chỉ nhận diện qua ảnh người trồng tự chụp, chỉ 2 bệnh quả dưa leo có trong dữ liệu · app công khai qua Funnel cần mật khẩu mạnh.
