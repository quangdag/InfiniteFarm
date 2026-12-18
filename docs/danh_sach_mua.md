# Đồ cần mua thêm (17/12): nguồn servo lấy từ adapter 12 V + lắp hộp in đợt 2

Món nào đã mua rồi thì gạch đi. Danh sách đầy đủ của cả cột treo vẫn ở `DanhSach_Mua.md`.

## Điện tử Spider (16 Ngô Sĩ Liên, Đà Nẵng · dientuspider.com)

| ☐ | Món | SL | Giá web 17/12 | Dùng cho |
|---|---|---|---|---|
| ☐ | [Output 5V] Mạch nguồn ổn áp DC 5V 3A LM2596S | 1 | 20.000 đ | Hạ 12 V → 5 V cho 2 servo, nằm trong hộp hạ áp |
| ☐ | Dây chia nguồn DC 1 ra 2 (jack 5,5 × 2,1) | 1 | hỏi tại tiệm | Lấy chung adapter 12 V của node |
| ☐ | Jack DC cái 5,5 × 2,1 có domino vặn vít | 1 | hỏi tại tiệm | Nối dây 12 V vào IN mạch hạ áp, không cần hàn |
| ☐ | Dây nối dài DC 5,5 × 2,1, dài 1–2 m | 1 | hỏi tại tiệm | Chỉ mua nếu hộp node đặt xa cột treo |
| ☐ | Tụ hóa 470 µF 16 V | 1 | hỏi tại tiệm | Hàn ngang ngõ ra 5 V của servo |
| ☐ | Servo SG90 | 2 (+1) | hỏi tại tiệm | Pan và tilt (bỏ qua nếu đã có) |
| ☐ | Dây Dupont cái–cái 20 cm | 10 sợi | hỏi tại tiệm | Servo vào GPIO Pi, GND chung |

Adapter 12 V của node nên ≥ 2 A (xem nhãn adapter) vì bơm 12 V cũng lấy từ đó. Nhỏ hơn 2 A thì mua thêm 1 adapter 12 V 1 A riêng cho servo, bỏ dây chia.

## Tạp hóa / văn phòng phẩm

| ☐ | Món | SL | Dùng cho |
|---|---|---|---|
| ☐ | Dây rút nhựa 2,5 mm, dài ≥ 100 mm | 1 túi | 2 sợi giữ hộp hạ áp trên tay cột, kẹp dây 12 V và dây servo dọc ống |
| ☐ | Băng keo xốp 2 mặt dày 1–2 mm | 1 cuộn nhỏ | Dán mạch hạ áp xuống đáy hộp, dán nêm vào chân kẹp |

## Không cần mua

- Pin 18650, mạch bảo vệ 2S, sạc pin, đế pin, công tắc: đã bỏ phương án pin (17/12).
- Ốc vít cho hộp hạ áp, nêm: không dùng ốc (dây rút, khớp bấm, băng keo).

## Đồ in gửi tiệm (đợt 2)

File `_GuiTiemIn/GuiTiem_Dot2_17-12.zip`: 4 file STL + ghi chú in (thêm bộ 4 nút nối dài hơn 15 mm).
- Hộp hạ áp + nắp.
- Nêm chêm kẹp miệng chậu.
