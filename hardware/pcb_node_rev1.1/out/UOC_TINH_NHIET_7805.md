# Ước tính nhiệt IC ổn áp U1 (L7805CV) – SubModule Rev 1.1


## Giả định
- Công thức: nhiệt tỏa P = (Vin − 5 V) × I + Vin × 6 mA. Nhiệt độ lõi IC = nhiệt độ quanh mạch + P × (5 + 1,5 + 35) °C/W.
  - 5 °C/W: từ lõi IC ra mặt kim loại (datasheet L7805CV).
  - 1,5 °C/W: từ IC sang tản nhiệt, bắt vít M3, không bôi keo tản nhiệt.
  - 35 °C/W: tản nhiệt nhôm 11×17×5 mm. Không có datasheet; loại nhỏ cỡ này thường 30–40 °C/W.
  - Nếu không gắn tản nhiệt: 50 °C/W (datasheet).
- Dòng 5 V ước tính:
  - ESP32 bật Wi-Fi (trung bình) khoảng 120 mA.
  - OLED, cảm biến, LED khoảng 50 mA.
  - Mỗi relay đang đóng khoảng 75 mA.
- IC tự ngắt khi lõi khoảng 150 °C; nên giữ dưới 125 °C.

## Kết quả (adapter 12 V, trong nhà màng 35 °C)

| Tình huống | Dòng 5 V | Nhiệt tỏa | Tản nhiệt | Lõi IC | Không tản nhiệt |
|---|---|---|---|---|---|
| Chạy thường | 170 mA | 1,26 W | 79 °C | 87 °C | 98 °C |
| Bật relay bơm | 245 mA | 1,79 W | 98 °C | 109 °C | 124 °C |
| Bật cả 2 relay | 320 mA | 2,31 W | 116 °C | 131 °C (nóng) | 151 °C (tự ngắt) |
| Xấu nhất: Wi-Fi phát liên tục + 2 relay | 450 mA | 3,22 W | 148 °C | 169 °C (tự ngắt) | 196 °C |

Nếu trời 45 °C thì mỗi ô cộng thêm 10 °C. Nếu dùng adapter 9 V: chạy thường 65 °C, 2 relay 90 °C.

## Đọc kết quả
- Bảng trên là nhiệt **khi chạy đều thật lâu**. Tản nhiệt cần vài phút mới nóng lên hết. Bơm mỗi lần chạy tối đa 20 s nên không kịp nóng đến mức trong bảng.
- Lúc chạy thường IC không hỏng, nhưng tản nhiệt khoảng 80 °C: **không chạm tay được**, phải để xa dây điện và vỏ nhựa.
- Đáng lo là relay **mái che** đóng lâu (vài giờ) cùng lúc với bơm, hoặc nhà màng nóng 45 °C.
- 7805 có mạch tự ngắt nên không cháy. Nếu quá nóng nó ngắt, ESP32 khởi động lại liên tục.

## Cách giảm nhiệt (theo thứ tự dễ làm)
1. Bôi keo tản nhiệt giữa IC và tản nhiệt: giảm khoảng 1 °C/W, ít tác dụng nhưng gần như không tốn gì.
2. Firmware: không để relay mái che đóng liên tục. Chỉ đóng đủ thời gian để mở/đóng mái rồi nhả. Tắt OLED sau 30 s không bấm nút.
3. Dùng adapter 9 V: nhiệt giảm gần một nửa. Chỉ làm được nếu bơm chạy được ở 9 V, vì cổng PUMP POWER OUT ra đúng điện áp adapter.
4. Nếu đo thật thấy quá nóng: thay U1 bằng module hạ áp MP1584 ra 5 V. Hàn 3 dây vào 3 lỗ U1: IN, GND, OUT. Module này gần như không nóng.

## Cách đo khi có mạch
1. Cấp 12 V. Cắm ESP32 chạy firmware thật.
2. Đo nhiệt tản nhiệt sau 15 phút với 3 tình huống: chạy thường, bật 1 relay, bật 2 relay.
3. Ghi vào `50_Step5_TrienKhai_LenThietBi/ketqua/` (CSV: tình huống, dòng 5 V, nhiệt độ tản nhiệt, nhiệt độ phòng).
