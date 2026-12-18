# Vỏ hộp v3 (bản mỏng) cho PCB SubModule

Ngoài 114,5 × 101,0 × 38,6 mm (v2 cao 73,1 mm). Mô hình 3D tương tác: artifact "Vỏ hộp SubModule v3 và cột treo Pi", tab "Vỏ hộp PCB".

## Khác v2

- **Chiều cao:** trên mặt PCB còn 28 mm trống, gồm tản nhiệt 25 mm + 3 mm khe hở. Chân đế PCB 4 mm, đáy hộp 2 mm.
- **Linh kiện cao nhất theo file STEP:** 7805 dựng đứng 18,8 mm, domino 13,8 mm, nút bấm 13 mm. ESP32 DevKit cắm đế khoảng 16 mm.
- **Đã sửa lệch nút:** v2 đặt trụ tại chân 1 của footprint nút, lệch tâm 3,25 × 2,25 mm. v3 đặt đúng tâm nút, tọa độ lấy từ file KiCad.
- **Nút nối:** dài 19,2 mm, thân Ø7 chạy trong lỗ Ø7,5. Đáy có hốc Ø3,9 sâu 3,1 mm ôm đầu nút để tự căn tâm. Vành Ø8,6 giữ nút không tuột ra ngoài. Ống dẫn dừng cách đỉnh nút 2 mm.
- **Chữ khắc:** "SmartFarming" và "Submodule 1 - Group 2".
- **Khe hút gió:** 9 khe trên tường mép trên PCB (bên trái cửa dây relay). Bỏ các khe tường trái để tránh đè lên cửa dây.
- **Kiểm tra va chạm:** đã dò với mô hình STEP. Nắp, hộp và nút nối không chạm linh kiện nào.

## Phải đo trước khi in (sửa phần THONG SO trong `vo_hop_v3.py`)

- `HEATSINK_H`: đỉnh tản nhiệt 7805 tính từ mặt PCB. Đang để 25 mm. Tản nhiệt cao hơn thì tăng số này; hộp sẽ cao thêm đúng bấy nhiêu.
- `OLED_HOLES`: khoảng cách lỗ vít của module OLED thật.
- Dây OLED: nắp chỉ cách mặt PCB 28 mm, nên hàn dây thẳng vào OLED hoặc dùng đầu Dupont bẻ góc. Đầu Dupont thẳng có thể đè lên các điện trở bên dưới.

## In

PLA hoặc PETG, lớp 0,2 mm, không cần support.

- Hộp đáy: in đáy nằm bàn.
- Nắp: `v3_nap.stl` đã lật sẵn, in mặt trên úp bàn.
- 4 nút nối: in đứng.

## Vít

- PCB: 4 × M3×6 tự ren.
- Nắp: 4 × M3×10 đầu bằng.
- OLED: 4 × M2×5.
