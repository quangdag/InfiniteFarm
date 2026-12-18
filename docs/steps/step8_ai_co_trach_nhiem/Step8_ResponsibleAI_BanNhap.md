# Step 8 — Ethical & Responsible Edge AI (Responsible AI Action Plan) — BẢN NHÁP

Nguồn: HANDOFF mục 1, 2, 7, 14, 15; ghi chú `80_Step8_AI_CoTrachNhiem/README.md` (21/11); kết quả Step 3–4.

## 8.1 Tác hại có thể xảy ra và cách giảm
| Tác hại cụ thể | Nguyên nhân | Biện pháp trong thiết kế | Bằng chứng |
|---|---|---|---|
| Báo bệnh sai → phun thuốc thừa, tốn tiền, hại môi trường | Mô hình báo nhầm lá khỏe (cà chua 17,4% trên test Mendeley) | Vùng "Không chắc chắn"; luật 2/3 lần chụp; chỉ **khuyên**, kèm câu "nên nhờ người có chuyên môn xác nhận"; hiện 3 bệnh nghi ngờ thay vì 1 tên | Step 3 mục 5; trạm giả lập 12/12 |
| Bỏ sót bệnh → mất mùa | Lá bệnh bị xếp "Khỏe"; camera chỉ là điểm canh | Báo riêng tỉ lệ bỏ sót im lặng; khuyên người trồng vẫn đi thăm vườn | KPI recall Step 1 |
| Ảnh xấu → kết luận bừa | Tối, chói, mờ, không có lá | Kiểm tra chất lượng ảnh → "Không kết luận" | Ca V&V ảnh tối / không lá |
| Bơm chạy mãi → ngập, cháy bơm, tốn nước/điện | Lỗi phần mềm, mất mạng, lệnh cũ | Firmware: tối đa 20 s/lần, lệnh có TTL, nghỉ ≥ 60 s, relay TẮT khi khởi động, từ chối lệnh khi chưa có giờ; **AI không bao giờ ra lệnh bơm** | Đo thật 25/11: tự tắt 20,0 s |
| Tưới mù khi cảm biến hỏng | Rút dây đất báo ướt/khô giả | Gửi `null` + mã lỗi, không tưới theo số lỗi | Firmware 25/11 |
| Quá nhiều thông báo → người trồng mệt, bỏ qua | Cảnh báo liên tục | ≤ 1 tin/luống/ngày khi bình thường, chỉ báo khi cần làm gì | HANDOFF mục 1 |

## 8.2 Con người giám sát và quyền ghi đè
- Người trồng **luôn là người quyết định**: AI chỉ hiện trạng thái và gợi ý; tưới tay cần bấm xác nhận.
- Nút **Đúng/Sai** trên mỗi kết quả (lưu kèm phiên bản mô hình) để người dùng sửa và để nhóm cải tiến (Step 7).
- Có thể tắt AI hoặc tắt bơm tự động của từng luống trong cài đặt.

## 8.3 Minh bạch giới hạn (ghi trong app và báo cáo)
- Mô hình train **chỉ bằng dataset công khai**, chưa chứng minh độ chính xác ở vườn Đà Nẵng; số chốt KPI phải đo bằng ảnh nhà màng của nhóm (Step 6).
- Cà chua báo nhầm lá khỏe chưa đạt KPI (17,4% > 10%); tên bệnh chỉ đúng 55–69% nên chỉ hiện "nghi ngờ".
- Ớt dùng dữ liệu ớt chuông/ớt Ấn Độ; pH chỉ là số tham khảo; camera là điểm canh, không quét cả luống.
- Điện năng là **ước tính** từ %CPU, không đo bằng đồng hồ.
- Demo 12/12 dùng **camera và ESP32 giả lập** (ghi rõ trên trang demo).

## 8.4 Quyền riêng tư
- Ảnh và dữ liệu **ở lại trên Pi**, không gửi lên cloud.
- Ảnh có người: chụp theo lịch, camera hướng xuống tán lá; kế hoạch: phát hiện người → **không lưu ảnh** (hoặc làm mờ). Hiện chưa làm → ghi là giới hạn.
- Xóa ảnh cũ sau 30 ngày (trừ ảnh người dùng bấm "Sai" để làm nhãn).

## 8.5 Bảo mật
- MQTT có user/mật khẩu, chỉ trong LAN; `secrets.h`, `local.mk`, `.env` không vào git.
- Trang demo không có đăng nhập → chỉ dùng trong LAN, tắt trước khi mở app ra ngoài (Tailscale Funnel); app bắt buộc đăng nhập, băm mật khẩu, giới hạn thử sai.

## 8.6 Nước, điện, rác điện tử
- Tưới theo độ ẩm đất thay vì theo giờ → tiết kiệm nước; dừng khi độ ẩm không tăng (bể cạn).
- Pi chạy CPU, không GPU/cloud: ~6 W khi chạy, ~0,9 J/ảnh phần AI (ước tính); chụp vài lần/ngày.
- Dùng lại linh kiện năm trước (`.ino` SmartGarden), PCB 1 bản Rev 1.0 không làm lại; cuối vòng đời thu hồi Pi/ESP32 để dùng lại, pin/linh kiện hỏng đưa đi thu gom rác điện tử.

## 8.7 Việc còn phải làm
| Việc | Ai | Khi |
|---|---|---|
| Đổi mật khẩu, tắt SSH bằng mật khẩu | Hải | Sau 12/12 |
| Nút Đúng/Sai, tắt AI/bơm theo luống trong app | Nhóm + nhóm | Khi làm app (M4) |
| Không lưu ảnh có người | nhóm | Sau phần mềm trạm |
| Đo báo nhầm/bỏ sót trên ảnh nhà màng thật | Nhóm | Step 6 |
