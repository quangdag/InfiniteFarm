# Kịch bản demo cho thầy (18/12/2026, khoảng 7 phút)

Bản này thay mục 6 của `05_KeHoach_Web_Dashboard_Demo.md`: bản cũ còn bước Telegram, mà Telegram đã bỏ.
Mỗi bước có 4 cột: bấm gì, thầy thấy gì, nói một câu, và mã test làm bằng chứng (chi tiết ở `03_KiemThu/Step6_Testing_IoT.md`).

## Trước giờ demo (10 phút, làm theo thứ tự)

**Thiết bị:** app khách hàng trên **iPhone**, dashboard nội bộ trên **laptop** (chiếu lên màn hình).
**Mạng:** cả hai vào Wi-Fi **SmartFarm** do Pi tự phát. Không cần hotspot, 4G, Tailscale hay internet; địa chỉ luôn là `10.42.0.1`.

**Làm 1 lần trước buổi demo (ở nhà):**
- Laptop: chọn Wi-Fi SmartFarm trên thanh tác vụ, gõ mật khẩu một lần, Windows sẽ nhớ.
- iPhone: vào Wi-Fi SmartFarm, gõ mật khẩu một lần. Mở Safari tới `http://10.42.0.1:8003`, bấm nút Chia sẻ, chọn "Thêm vào MH chính" để có icon **Smart Farm** như một app.

**Tại buổi demo:**
1. Cắm điện Pi, node ESP32 và adapter 12 V của servo, thứ tự nào cũng được. **Chờ 3 phút**: Pi phát SmartFarm và tự bật app, dashboard, trạm chụp; node tự vào SmartFarm.
2. Laptop: bấm **`SmartFarm DEMO.bat`** ngay trên màn hình Desktop. File này cho laptop vào SmartFarm, đặt lại giờ cho Pi (Pi không có pin đồng hồ), kiểm tra trạm và app, rồi mở **dashboard 8005**.
3. iPhone: vào Wi-Fi SmartFarm, bấm icon **Smart Farm**, đăng nhập. iPhone báo "không có internet" thì cứ bỏ qua.
4. Trên app, mở Luống 1 và kiểm tra cây đang chọn là **Ớt**.
5. Bấm **Chụp ngay** 1 lần: camera quay tới vùng kế tiếp, khoảng 7 s sau có kết quả. Như vậy là trạm sẵn sàng.

## Trình tự demo

| # | Bấm gì / làm gì | Thầy thấy gì | Nói một câu | Bằng chứng |
|---|---|---|---|---|
| 1 | Chỉ vào mô hình: chậu cây, cột treo, Pi, camera pan-tilt, hộp node | Phần cứng thật lắp hoàn chỉnh | "Pi 4 chạy AI ngay tại vườn; ESP32 trên PCB nhóm tự thiết kế đo đất, khí hậu và điều khiển bơm." | `07_SoDo_HeThong/so_do_pi_esp32.html` |
| 2 | App trên iPhone, trang **Vườn** | 5 chỉ số bằng lời dễ hiểu (Nóng, Ẩm cao, Khô…) và thẻ **Sức khỏe lá** có chậu cây đổi nét mặt | "Người trồng không cần đọc số: cây cười là ổn, cây buồn là xem lá, kèm một câu nên làm gì." | IT-01, IT-07 |
| 3 | Vào **Luống 1**, vuốt sang trang **Bản đồ vùng**, bấm **Quét lại 6 vùng**; để thầy nhìn camera (khoảng 1 phút) | Servo quay sang vùng mới mỗi lần. Bản đồ tô màu từng vùng; vùng đã quét có ✓; vùng chụp tiếp theo có viền nhấp nháy | "Camera tự quét 6 vùng, vùng nào quét rồi thì bỏ qua tới lượt sau; lá ở xa thì tự zoom ×2." | IT-10, IT-11, IT-12 |
| 4 | Kéo xuống ảnh 3 khung | 3 khung chụp liền, khung quanh từng lá, kết luận bỏ phiếu 2/3 | "AI chạy trên Pi, mỗi lần khoảng 2 s; 3 khung bỏ phiếu để một ảnh mờ không gây báo sai." | AT-03, mục 6 Edge AI |
| 5 | Laptop: dashboard 8005, phần **Camera trực tiếp** | Hình động khoảng 13 khung/s, AI vẽ khung lá trực tiếp | "Không cần dây mạng: Pi và node có Wi-Fi riêng; mất internet vườn vẫn chạy." | AT-02 |
| 6 | Laptop, dashboard: bấm **Tưới 30 s (node phải cắt ở 20 s)** | Relay kêu tách, tự tắt ở 20 s; nhật ký hiện `timeout` | "Firmware tự giới hạn 20 s mỗi lần tưới, kể cả khi lệnh xin lâu hơn." | UT-01 |
| 7 | Bấm **Gửi 2 lệnh trùng id**, rồi **Lệnh hết hạn TTL** | Node từ chối: `duplicate`, `expired` | "Lệnh bị gửi lặp hay đến trễ đều bị chặn, bơm không chạy nhầm." | UT-02 |
| 8 | Nói, không cần bấm | — | "**AI không bao giờ tự bật bơm.** AI chỉ báo tình trạng lá; bơm chạy theo luật độ ẩm trên node hoặc khi người dùng bấm." | AT-05 |
| 9 | Rút điện node ESP32 (làm cuối cùng) | Khoảng 18 s sau app báo "Mất kết nối: Luống 1" | "Pi biết ngay khi node mất kết nối nhờ Last Will của MQTT." | IT-02 (18,3–18,5 s) |
| 10 | Mở bảng kết quả kiểm thử trên dashboard | 31 test: 27 Đạt, 2 Đạt (định tính), 1 Một phần, 1 Không đạt | "Kết quả không đạt cũng ghi thật, kèm nguyên nhân và cách khắc phục." | `BieuMau_KetQua_KiemThu.csv` |

Sau bước 9, node cần khoảng 3 phút mới vào lại Wi-Fi. Vì vậy bước 9 phải làm cuối.

## Chia người trình bày

| Người | Bước |
|---|---|
| Nguyễn Đăng Quang | 1, 5, 9 (kiến trúc, mạng, camera pan-tilt) |
| Trần Khánh Hưng | 6, 7, 8 (firmware, an toàn bơm) |
| Trần Thanh Hải | 3, 4 (AI, quét vùng) |
| Võ Phạm Quốc Nguyên | 2, 10 (app, đo đạc, vỏ hộp 3D) |

## Thầy hỏi thì trả lời thật

- **"Cây ớt khỏe sao AI báo Có vấn đề?"** Đây là báo nhầm đã biết: mô hình học từ ảnh mạng, chưa có nhiều ảnh lá ớt thật trong nhà. Vì vậy app luôn ghi "hỏi người có chuyên môn trước khi phun thuốc", và AI không điều khiển gì cả (mục 6 Edge AI, F1/F3).
- **"UT-03 sao Không đạt?"** Khi rút dây cảm biến đất (J9), chân ADC bị thả nổi nên đọc ra số ngẫu nhiên, node không báo lỗi. Cách sửa: thêm điện trở 100 kΩ từ SIG xuống GND ở J9; firmware đã có sẵn nhánh bắt lỗi. Nhóm giữ kết quả Không đạt và ghi đây là lỗi tìm ra khi test.
- **"pH đã hiệu chuẩn chưa?"** Chưa, vì không có dung dịch chuẩn pH 4/7. Mới kiểm được báo lỗi khi rút que đo (UT-09, Một phần).

## Nếu trục trặc

| Hiện tượng | Làm gì |
|---|---|
| App hiện giờ sai, hoặc "(giờ chưa đồng bộ)" | Bấm lại `BAT_DEMO.bat` |
| Luống 1 "Mất kết nối" ngay từ đầu | Node vừa cắm điện thì chờ đủ 3 phút. Nếu vẫn mất, rút điện node rồi cắm lại |
| Camera không quay | Kiểm tra adapter 12 V của servo. Trạm vẫn chụp được ở góc hiện tại, demo tiếp |
| Chụp ra "Không có lá" | Bấm Chụp ngay lần nữa: camera sang vùng khác, tự zoom nếu lá xa |
| iPhone không mở được `10.42.0.1` | Kiểm tra iPhone đang ở Wi-Fi SmartFarm (không phải hotspot hay Wi-Fi trường). Vẫn không được: tắt dữ liệu di động rồi mở lại icon |
| Laptop không thấy Pi | Chờ đủ 3 phút rồi bấm lại `BAT_DEMO.bat`. Hoặc cắm dây LAN laptop–Pi (Pi ở 192.168.137.50) |
| Thầy cần xem qua internet | Dự phòng: điện thoại bật điểm phát hotspot (mở sẵn màn hình đó); iPhone đang phát hotspot thì mở app qua Tailscale (link trong `HUONG_DAN_DEMO.txt`, cần 4G) |
