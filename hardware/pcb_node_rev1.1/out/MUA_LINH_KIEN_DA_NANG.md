# Mua linh kiện node ESP32 (SubModule Rev 1.1) tại Đà Nẵng


## 1. Các shop điện tử ở Đà Nẵng

| Shop | Địa chỉ | Web | Ghi chú |
|---|---|---|---|
| Điện tử Nguyễn Hiền | 24/2 Ngô Sĩ Liên (Liên Chiểu) | dientunguyenhien.vn | Nhiều linh kiện rời, có PTC, cầu chì |
| Vietnic | 816 Tôn Đức Thắng (Hòa Khánh), 0964 230 278 | vietnic.vn | Nhiều linh kiện chân cắm, diode, IC, module |
| Điện tử Đức Huy | 29A Bùi Xuân Phái | dientuduchuy.com | Nhiều module, domino, ESP32, relay |
| Điện tử Việt Đức | 698 Tôn Đức Thắng | dientuvietduc.com | Cảm biến, module |
| Điện tử Spider | Lô 26, 60 Ngô Sĩ Liên | dientuspider.com | Cảm biến, linh kiện cơ bản |
| BKChip | K368/40 Hoàng Diệu | — | Gọi hỏi |
| Bách Việt | Trần Cao Vân (số 9 hoặc 67, cần hỏi lại) | — | Gọi hỏi |
| Chip Việt | 173 Triệu Nữ Vương | — | Gọi hỏi |
| Bshop | 232 Đồng Kè | — | Gọi hỏi |
| Rlab | 292 Bình Kỳ | — | Gọi hỏi |
| Tuấn Tĩnh | 27 Đô Đốc Lộc | — | Gọi hỏi |
| Shop Điện–Điện tử VN | 59 Lê Tấn Trung (Sơn Trà) | — | Gọi hỏi |
| Điện tử HA (dientudanang.com) | 150/4 Nguyễn Hoàng | dientudanang.com | Có thể đã đóng cửa |

Gần Bách khoa nhất: Nguyễn Hiền, Spider (Ngô Sĩ Liên), Vietnic, Việt Đức (Tôn Đức Thắng).

## 2. Món khó mua và hàng thay thế

| Món trong BOM | Thay bằng gì nếu không có | Có ở đâu (theo web) | Vừa PCB không? |
|---|---|---|---|
| K7805-1000R3 (hạ áp xung 3 chân) | (a) **L7805CV + tản nhiệt**: cắm thẳng vào lỗ cũ, cùng chân IN-GND-OUT. Chỉ dùng với adapter **12 V**, vì 7805 tỏa nhiệt nhiều (24 V sẽ quá nóng). (b) Module buck 5 V (LM2596 / mạch 8–60 V ra 5 V) nối dây vào 3 lỗ của K7805 | L7805CV: Vietnic, Đức Huy. Module buck: Vietnic, Nguyễn Hiền | (a) vừa, chân cách 2,54 mm. (b) đi dây bay, dán module bằng keo hoặc băng dính 2 mặt |
| TVS 1.5KE30CA | P6KE30CA hoặc P6KE33CA (600 W, nhỏ hơn nhưng đủ cho adapter) | Vietnic có dòng P6KE (cần hỏi mã 30CA/33CA) | Vừa: thân nhỏ hơn, chân cắm 2 lỗ, uốn chân là được |
| PTC 1.1 A 30 V (MF-R110) | **X30UF110** (1.1 A 30 V), đúng thông số | [Nguyễn Hiền](https://dientunguyenhien.vn/show/2796) | Vừa (PTC chân cắm 5 mm) |
| 1N5822 | Còn hàng phổ biến. Nếu hết: SR340 hoặc SB340 (3 A 40 V) | [Vietnic](https://www.vietnic.vn/1n5822-schottky), [Đức Huy](https://dientuduchuy.com/products/diode-1n5822-3a) | Vừa |
| Domino 5,08 mm 2P/3P/4P | KF128 hoặc EDG 5,08 (ghép 2P+3P nếu thiếu loại 4P/5P) | [Đức Huy KF128](https://dientuduchuy.com/products/domino-terminal-2-chan-kf128-2p-5-08mm), [EDG 5,08](https://dientuduchuy.com/products/domino-edg5-08-khoang-cach-chan-5-08mm-300v-16a-4p) | Vừa, đúng bước 5,08 mm |
| Nút nhấn 6×6×13 mm | Nút 6×6 cao 9, 10, 12 mm đều cắm được, chỉ thấp hơn | Shop nào cũng có (web không ghi chiều cao) | Vừa, 4 chân giống nhau |
| Jack DC-005 5,5×2,1 hàn mạch | Nếu thiếu: hàn đầu chuyển jack DC ra domino | [Đức Huy](https://dientuduchuy.com/products/dau-chuyen-domino-jack-dc-cai-5-5mm-x-2-1mm) | Jack hàn mạch: vừa |
| SHT30 | DHT22 (đã có cổng riêng trên PCB). Hoặc AHT20 (I2C, cùng 4 chân) | [Vietnic SHT30](https://www.vietnic.vn/cam-bien-nhiet-do-do-am-sht30), [Vietnic DHT22](https://www.vietnic.vn/cam-bien-nhiet-do-do-am-dht22), [Việt Đức DHT22](https://dientuvietduc.com/product/c%E1%BA%A3m-bi%E1%BA%BFn-%C4%91%E1%BB%99-%E1%BA%A9m-nhi%E1%BB%87t-%C4%91%E1%BB%99-dht22/), [Spider DHT22](https://dientuspider.com/shop/product/module-cam-bien-nhiet-do-do-am) | Kiểm tra thứ tự chân module I2C trước khi cắm |
| Cảm biến đất điện dung | Tạm dùng cảm biến điện trở đã có (dễ ăn mòn, chỉ để demo) | [Đức Huy](https://dientuduchuy.com/products/cam-bien-do-am-dat-nguyen-ly-dien-dung) | Cùng 3 dây GND-VCC-AO |
| pH PH-4502C | Không tìm thấy trên web shop ĐN: gọi hỏi. Nếu không có thì đặt Shopee **ngay hôm nay**, demo trước bằng pH PH0-14 đang có | — | — |
| Module relay 2 kênh 5 V opto, có jumper H/L | Loại 2 kênh chỉ kích mức thấp: vẫn dùng được (firmware đảo mức, relay tắt khi khởi động) | [Đức Huy 2 relay opto](https://dientuduchuy.com/products/module-2-relay-5vdc-opto-cach-ly) | Cắm qua dây |
| ESP32 DOIT DevKit V1 30 chân | Bản DevKitC V1 30 chân (CP2102 hoặc CH340C). **Đo hàng chân trước khi mua: phải cách 25,4 mm** | [Đức Huy CP2102](https://dientuduchuy.com/products/esp32-wroom-32-30p-devkitc-v1-cp2102-usb-type-c-wifi-bluetooth), [Đức Huy CH340C](https://dientuduchuy.com/products/esp32-wroom-32-30pin-devkitc-v1-ch340c-usb-type-c-wifi-bluetooth) | Chỉ vừa nếu đúng 30 chân, 25,4 mm |
| OLED 0.96" I2C | Còn hàng phổ biến. Kiểm tra thứ tự chân là **GND VCC SCL SDA** (có loại đảo VCC/GND) | Đức Huy, Vietnic | Cắm qua header 1×4 |

Điện trở, tụ gốm 104, tụ hóa, LED 3 mm, header đực/cái, trụ đồng M3: shop nào cũng có, không cần thay.

## 2b. Cập nhật 23/11 tối
- TVS: **1.5KE30A** còn hàng ở Việt Đức (2.000đ), cùng thân DO-201, cắm vừa D2. Vạch trên thân về lỗ số 1 (VIN). Web VN (Thế Giới IC, Linh Kiện Chất Lượng) không có loại 30CA.
- K7805-1000R3: Đà Nẵng và các web VN không có (Thế Giới IC chỉ có K7805-500R3, 0,5 A, không đủ dòng). Tạm thay bằng MP1584 ra 5V (Nguyễn Hiền, 18.000đ) hàn dây vào 3 lỗ U1. Shopee cần đăng nhập mới tìm được.
- Giá và link từng món đã điền vào cột J và M phần 1 của `BOM_mua_linh_kien_SubModule.xlsx`.

## 2c. Chốt cho mạch Rev 1.1 (23/11 tối, thay cho mục 2b)
- **U1 = L7805CV** (Nguyễn Hiền, show/598) + **nhôm tản nhiệt 11×17×5 mm** (show/743, 2.500đ) + vít M3 10 mm (show/956) + đai ốc M3 (gói 50 cái, show/612). Không lấy tản nhiệt 15×25×10: chạm diode D2. Không dùng MP1584 nữa.
- **D2 = 1.5KE33CA**, túi 10 con trên Shopee, shop Điện tử Khải Định gửi từ Đà Nẵng. Gấp thì 1.5KE30A ở Việt Đức (loại 1 chiều, vạch về lỗ số 1).
- **Adapter 12 V 3 A** (Nguyễn Hiền show/3544, 65.000đ). Không dùng adapter 19–24 V.
- Phần 2 của Excel đã có link: ESP32 30 chân (Nguyễn Hiền show/1815), OLED I2C (show/290), DHT22 (show/258), cảm biến đất điện dung (Đức Huy), SHT30 (Vietnic), diode bơm 1N4007 (show/575). pH: nhóm đã có.

## 3. Việc nên làm
1. Trước khi đi, gọi Nguyễn Hiền hỏi còn hàng: L7805CV, tản nhiệt 11×17×5, ESP32 30 chân (đo 2 hàng chân cách 25,4 mm).
2. Chỉ cấp **12 V** cho mạch Rev 1.1.
3. Đặt túi 1.5KE33CA trên Shopee sớm (giao 2–4 ngày).
