# Giá treo Raspberry Pi trên chậu cây + pan-tilt camera (2 servo SG90)

Demo trên 1 chậu ớt xen cà chua: chậu cao 28 cm, miệng Ø20 cm.

- Cột là ống nhựa PVC Ø21 mua sẵn, cắt dài 60 cm.
- Chỉ phải in 4 chi tiết.
- Pi (trong vỏ nhôm 94 × 59 × 31 mm) **đứng dọc**, tựa lưng vào vách treo dưới tay. Đầu cổng USB/LAN (có khe cáp camera) chĩa xuống, nên **cáp ribbon 15 cm đi kèm camera là đủ**.
- Cụm 2 servo SG90 nằm đúng tâm chậu.
- Camera cao hơn miệng chậu khoảng 51 cm.

Mô hình 3D tương tác: artifact "Vỏ hộp SubModule v3 và cột treo Pi", tab "Cột treo Pi". Danh sách mua: `../DanhSach_Mua.md`.

## File in

| File | Số lượng | Hướng in | Ghi chú |
|---|---|---|---|
| `c_kep_mieng_chau.stl` | 1 | đứng như khi lắp | 4 tường, infill 40%; bật support (chỉ cần dưới chân trong) |
| `c_dau_cot_tay.stl` | 1 | như file (mặt trên tấm úp xuống bàn) | tấm dày 8 mm, ổ ống và vách treo Pi quay lên; không cần support (2 móc nhỏ 4,5 mm ở đỉnh vách in nhô được); cần bàn in ≥ 165 × 70 mm, cao 105 mm |
| `c_khung_pan.stl` | 1 | như file | |
| `c_noi_tilt_camera.stl` | 1 | như file | |

PLA hoặc PETG, lớp 0,2 mm, 3 tường. Tổng thời gian in khoảng 5–6 giờ, tùy máy in.

## Kích thước dùng trong thiết kế

**Ống PVC Bình Minh 21**
- Ổ cắm ống trên kẹp và đầu cột có lòng Ø21,9, sâu 35 mm.
- Ống được khóa bằng vít M4 vặn qua đai ốc chìm trong vấu. Không phải khoan ống.
- Phiếu thử nghiệm của Bình Minh ghi đường kính ngoài trung bình 21,4 mm. Đo ống mua về; khác nhiều thì sửa `PIPE_OD`.

**SG90** (theo datasheet: thân 22,2 × 11,8 mm, cao tổng khoảng 31 mm tính cả trục, tai dài 32,2 mm)
- Mặt dưới tai cách đáy thân 16 mm, hai lỗ tai cách nhau khoảng 27,5–28 mm.
- Hốc thân trong bản in là 22,6 × 12,2 mm. Lỗ tai làm dạng rãnh để bù sai số giữa các lô.
- Tâm trục cách đầu thân 5,9 mm là số ước lượng; đo con servo thật, lệch nhiều thì sửa `SG_SHAFT_FROM_END`.

**Cáp camera 15 cm**
- Cáp ra ở đầu cổng USB/LAN của Pi (phía dưới), cách cổng cáp camera khoảng 7 cm theo đường thẳng.
- Phần dư cuộn thành 1 vòng chùng, đủ để camera xoay.
- Mặt vỏ Pi gần servo nhất cách trục pan 45 mm.

**Góc quay**
- Đã dò va chạm trong mô hình: pan ±90°, tilt −45° đến +25°, khe hở tới vỏ Pi ít nhất 2 mm.
- Khi tilt hết góc về phía Pi, mép ảnh có thể dính góc dưới vỏ Pi hoặc USB Wi-Fi. Nên cắm USB Wi-Fi vào cổng USB xa camera hơn.
- `pan_tilt.py` đã đặt sẵn giới hạn này.

**Vùng ảnh**
- Camera V2 nhìn 62,2° × 48,8°.
- Ngọn cây cao 30 cm trên miệng chậu: camera cách lá khoảng 21 cm, ảnh phủ khoảng 25 × 19 cm.
- Muốn phủ rộng hơn thì cắt ống dài hơn và sửa `PIPE_L`; mỗi 10 cm ống thêm khoảng 9 cm bề rộng ảnh.
- Lá ở gần, nên vặn ống kính V2 để lấy nét gần (dùng dụng cụ đi kèm camera).

## Lắp ráp

1. **Ống:** cắt ống PVC Ø21 dài 60 cm, mài phẳng 2 đầu.
2. **Kẹp chậu:** thả đai ốc M4 vào khe ở chân trong (khe mở phía trên). Úp kẹp lên miệng chậu, vặn vít M4 từ phía trong chậu cho tới khi chặt.
3. Cắm ống vào ổ của kẹp. Thả đai ốc M4 vào vấu, vặn vít M4 cho mũi vít ép vào ống.
4. **Đầu cột:** lồng đầu cột lên đỉnh ống, xoay cho tay chĩa vào tâm chậu, khóa vít M4 như bước 3.
5. **Pi:** dựng vỏ nhôm Pi đứng dọc, đầu cổng USB/LAN chĩa xuống, tì lên 2 móc ở chân vách. Đầu kia (khe thẻ SD) chạm mặt dưới tấm. Một mặt lớn của vỏ áp vào vách.
   - Quấn 2 dây velcro vòng quanh cả vỏ lẫn vách, nằm trong 2 rãnh định vị trên vách, rồi siết chặt.
   - Chọn mặt áp vào vách sao cho cổng USB-C và chân GPIO quay ra ngoài, không bị vách che.
6. **Servo pan:** đặt lộn ngược vào lỗ cuối tay, trục chĩa xuống, tai tì lên mặt tấm. Bắt 2 vít tai đi kèm servo.
7. **Khung pan:** chạy `sudo python3 pan_tilt.py 0 0` để đưa servo về góc giữa. Bắt horn đôi vào rãnh trên khung pan bằng 2 vít nhỏ, ấn khung lên trục, bắt vít tâm.
8. **Servo tilt:** luồn vào vách khung pan từ phía có tai chốt, bắt 2 vít tai. Bắt horn đôi vào càng tilt, ấn càng lên trục.
9. **Chốt tilt:** phía đối diện, xỏ vít M3×20 qua càng và tai chốt, chèn long đền vào khe, siết đai ốc khóa vừa đủ để càng xoay trơn.
10. **Camera:** đặt camera lên đế càng, mặt có ống kính úp xuống, ống kính lọt lỗ vuông, cổng cáp quay về phía Pi. Bắt 4 vít M2×8 và đai ốc.
11. **Cáp camera:** cắm cáp 15 cm từ Pi xuống camera, phần dư cuộn thành 1 vòng chùng. Quay thử pan/tilt hết góc để chắc cáp không căng.

## Nối dây (Pi 4)

| Servo | Dây cam (tín hiệu) | Dây đỏ | Dây nâu |
|---|---|---|---|
| Pan | GPIO12, chân 32 | +5 V từ mạch hạ áp riêng | GND chung (chân 34) |
| Tilt | GPIO13, chân 33 | +5 V từ mạch hạ áp riêng | GND chung |

- Pi đứng dọc: cắm dây Dupont vào chân GPIO từ bên hông, đi dây theo mép tay tới servo.
- Đặt tụ 470 µF ngang nguồn 5 V của servo.
- Không lấy 5 V từ chân Pi cho 2 servo: lúc servo khởi động có thể làm Pi khởi động lại.
- Đường nguồn servo (chốt 17/12):
  1. Adapter 12 V của node → dây chia DC 1 ra 2 → (dây nối dài DC nếu cần) → jack DC cái có domino → IN+ / IN− mạch hạ áp.
  2. OUT+ / OUT− mạch hạ áp → dây đỏ / nâu của 2 servo + tụ 470 µF.
  3. Nối OUT− với GND Pi (chân 34). Thiếu dây GND chung này thì servo giật hoặc không chạy.
- Đo OUT bằng đồng hồ phải được 4,9–5,1 V trước khi cắm servo.

## Nêm chêm kẹp miệng chậu (sửa cột nghiêng)

Chậu thật thuôn vào phía dưới. Khi siết vít M4, chân ngoài của kẹp áp theo thành chậu nên cột ngả ra ngoài.
- Đo 17/12: giữ cột thẳng đứng thì khe giữa đáy chân ngoài và thành chậu là 12 mm.
- `n_nem_kep.stl` (script `nem_kep.py`): nêm rộng 31,2 mm, cao 37 mm. Dày 12 mm ở đáy, mỏng dần còn 2 mm ở đỉnh (đỉnh nêm thấp hơn miệng chậu 8 mm, chừa gờ viền).
- Có gờ nhỏ móc dưới đáy chân kẹp để nêm không trượt lên.
- In nằm nghiêng như file, không cần support.
- Lắp: dán nêm vào mặt trong chân ngoài (mặt hướng vào chậu) bằng băng keo xốp, gờ móc dưới đáy chân. Kẹp lên chậu, siết vít M4, kiểm lại bằng thước thủy trên điện thoại.
- Còn nghiêng ít thì chêm thêm 1 lớp băng keo xốp, hoặc sửa `NEM_DAY` trong script rồi in lại.

## Hộp mạch hạ áp 5 V cho servo

Mạch: **"[Output 5V] Mạch nguồn ổn áp DC 5V 3A LM2596S"** của Điện tử Spider (dientuspider.com, 20.000 đ).
- Mạch ra cố định 5 V, không phải vặn biến trở.
- Vẫn đo bằng đồng hồ trước khi nối servo.
- Nguồn vào 7–30 V: **chốt 17/12 lấy chung adapter 12 V của node bằng dây chia DC** (bỏ phương án pin). Adapter nên ≥ 2 A nếu bơm 12 V cũng chạy từ J5; adapter nhỏ hơn thì dùng 1 adapter 12 V 1 A riêng.

| File in | Số lượng | Hướng in | Ghi chú |
|---|---|---|---|
| `h_hop_ha_ap.stl` | 1 | đứng, đáy xuống bàn | 2 đường hầm ngang trong đáy in cầu được, không cần support |
| `h_nap_ha_ap.stl` | 1 | như file (mặt trên úp xuống bàn) | vành có 2 gai khóa nhẹ |

Thiết kế:
- Hộp đặt trên mặt tấm tay, đoạn nằm giữa vách treo Pi và servo pan.
- Hộp dài 51 mm, rộng 27 mm, cao 27 mm.
- Lòng hộp 47 × 23 mm, vừa module 43–45 × 20–21 mm.
- Script: `hop_ha_ap.py`. Hai file `h_*_lap.stl` là hộp và nắp ở đúng vị trí lắp, chỉ để xem cùng cột treo, không in.

Lắp:
1. **Dán mạch:** dán module xuống đáy hộp bằng băng keo xốp 2 mặt.
   - Đầu IN quay về phía Pi, đầu OUT quay về phía servo.
   - Dây đi ra qua 2 khe chữ U ở 2 đầu hộp.
2. **Bắt hộp lên tấm tay:**
   - Đặt hộp sát servo pan, cách tai servo khoảng 2 mm.
   - Luồn 2 dây rút (dài ≥ 100 mm) qua 2 đường hầm trong đáy hộp.
   - Vòng dây rút xuống dưới tấm, rồi siết lại.
   - Xoay đầu khóa dây rút ra mép tấm. Không để đầu khóa nằm dưới tấm, vì khung pan quay sát mặt dưới tấm (cách 5,5 mm).
3. **Đậy nắp:** ấn nắp xuống cho 2 gai khóa ăn vào vách. Nắp có khe thoát nhiệt.

### Máng giữ jack DC cái (thêm 17/12, nguồn 12 V)

- Máng in liền với hộp hạ áp, ở đầu phía ống (X 16–54), nên hộp in giờ dài 89 mm.
- Lòng máng 36 × 16 mm, vách cao 8 mm. Vừa jack DC cái 5,5 × 2,1 có domino vặn vít (cỡ phổ biến 30–35 × 14–15 × 11–12 mm).
- Miệng cắm quay ra phía ống, đầu domino quay vào hộp. Gờ 2 mm ở miệng máng chặn jack trượt ra khi rút dây.
- Giữ jack: 1 dây rút luồn qua hầm ở đáy máng, vòng qua lưng jack.
- Dây từ domino đi vào hộp qua khe U ở đầu hộp, nối vào IN+ / IN− mạch hạ áp.
- Kiểm trên mô hình: máng × đầu cột, jack × hộp, jack × nắp đều 0.

## Hộp pin 2 cell (KHÔNG dùng nữa: 17/12 người dùng bỏ pin, chuyển sang nguồn 12 V; giữ lại để tham khảo, không in)

Mua ở Điện tử Spider:
- 2 viên "Pin lithium 18650 2000mah dòng xả 10C".
- "Mạch bảo vệ pin 2S dòng xả 8A".
- Đế pin 2 cell 18650 nối tiếp, loại có dây ra.

Pin 2S cho 7,4 V (6,0–8,4 V), mạch hạ áp đổi ra khoảng 5 V.
- Khi pin gần cạn, điện ra hơi dưới 5 V; SG90 vẫn chạy ở 4,8 V.
- Mạch bảo vệ 2S tự ngắt khi pin quá cạn.
- Sạc: mở nắp, tháo 2 viên ra, sạc bằng "Sạc 2 pin 18650 loại tốt".

| File in | Số lượng | Hướng in |
|---|---|---|
| `p_hop_pin.stl` | 1 | đứng, đáy xuống bàn, không cần support |
| `p_nap_pin.stl` | 1 | như file |

(18/12: đã xóa 2 file STL này vì bỏ phương án pin; cần thì chạy lại `python hop_pin.py`.)

Thiết kế:
- Hộp 31 × 47 × 88 mm, lòng hộp 27 × 43 × 84 mm. Vừa đế pin 77–78 × 40–41 × 20–21 mm, với mạch bảo vệ dán sau lưng đế.
- Hộp kẹp dọc ống PVC, ở phía đối diện tay cột, nên làm luôn đối trọng. Đỉnh hộp cách miệng dưới ổ cắm ống 5 mm.
- Lưng hộp có 2 yên cong ôm ống, mỗi yên có đường hầm cho dây rút (dài ≥ 100 mm) vòng quanh ống.
- Dây pin ra qua khe trên nắp, đi lên đầu IN của hộp hạ áp.
- Script: `hop_pin.py`.

**Xem 3D cả cụm:**
- Trang xoay được: artifact "Cột treo Pi với hộp hạ áp" (đã bỏ hộp pin, có jack DC). Bản trong máy: `xem3d/index.html` + `xem3d/model.json`.
- Dựng lại và kiểm va chạm: trong thư mục này chạy `../../.build/venv-cq/Scripts/python.exe xem3d/lap3d.py xem3d`.
- Kết quả 17/12: không phần nào chạm nhau, kể cả khi khung pan quay hết góc.

## Phần mềm

1. Thêm dòng sau vào `/boot/firmware/config.txt`, rồi khởi động lại Pi:
   ```
   dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4
   ```
   Hoặc trên laptop chạy `mingw32-make pi-servo-setup` (tự gõ sudo).
2. Chạy thử, không cần sudo: `mingw32-make servo PAN=0 TILT=0`, rồi `mingw32-make servo PAN=40 TILT=20`, rồi `mingw32-make servo-off`.

**Lưu ý:** hướng ảnh do camera quyết định, không phụ thuộc Pi. Camera đặt mép trên quay về phía +X (xa cột), nên ảnh có thể bị xoay 90°. Xoay lại trong code AI (`cv2.rotate`) cho đúng chiều chậu.

Bản cũ không dùng nữa: `_cu_cam_dat/` (cột in 3 đoạn, cắm đất).
