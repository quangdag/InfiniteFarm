# BOM: node_esp32 (node cảm biến + relay cho đồ án Edge AI nhóm 4)

## Constraints
- Input: DC **9–24 V** từ adapter màn hình (người dùng xác nhận 12–24 V; jack DC 5.5×2.1 mm hoặc domino). K7805 cho phép 8–36 V, chịu xung 40 V/1 s.
- TVS **1.5KE30CA**: chịu liên tục 25,6 V (> 24 V × 1,05 = 25,2 V), bắt đầu dẫn 28,5–31,5 V, kẹp 41,4 V **ở dòng xung đỉnh 36 A**. Adapter xung đã ổn áp không tạo được xung 36 A; với xung nhỏ (vài A) điện áp kẹp ~32–35 V < 36 V. **Giới hạn ghi trong báo cáo:** xung cực lớn (sét lan truyền) có thể vượt 40 V của U1. Nếu chắc chắn chỉ dùng adapter ≤ 19 V thì lắp 1.5KE24CA (kẹp 33,2 V, cùng footprint)
- Bơm (nếu lấy nguồn ở J5): điện áp = adapter, dòng chạy ≤ 0,8 A (F2 giữ 1,1 A còn ~0,9 A ở 40 °C). Bơm đi đường riêng qua F2, không qua F1/D1/U1, để dòng khởi động bơm không làm sụt nguồn 5 V. **Diode chống ngược (1N5819/1N4007) hàn ngay tại 2 cực bơm** (catốt về cực +), ngoài PCB
- ESP32 30 chân: đã xác nhận bằng ảnh bo thật người dùng gửi 23/11 (ghi chú cũ ghi "38 chân" là thông tin cũ, đã ghi HANDOFF mục 15)
- Board size: ~95 × 75 mm (dưới 100 × 100 mm để JLCPCB tính giá rẻ), 4 lỗ M3
- Layers: 2
- IPC class: 2
- Manufacturer min trace: 0.25 mm tín hiệu, 1.0 mm nguồn (JLCPCB cho phép 0.127 mm, chọn rộng để hàn tay/ăn mòn dễ)
- Lắp ráp: **toàn bộ linh kiện chân cắm (THT), hàn tay**. Không đặt hàng lắp ráp SMT.
- Thermal: trong nhà màng nhỏ, 20–40 °C, hộp nhựa không quạt. K7805 là bộ hạ áp xung (~90 %) nên tỏa nhiệt < 0,3 W
- EMI/EMC: không có yêu cầu riêng. Không đổ đồng dưới anten ESP32 (đầu anten quay ra mép bo)
- ESP32: bo **DOIT ESP32 DevKit V1 30 chân**, 2 hàng × 15 chân, hai hàng cách **25,4 mm**, cắm lên 2 hàng chân cái (bo có sẵn AMS1117 3,3 V, CP2102, nút EN/BOOT)
- Relay: **module relay 2 kênh 5 V có opto, jumper H/L đặt ở H** (kích mức cao). Tiếp điểm relay và dây bơm nằm trên module, không đi qua PCB này.

## Block Diagram
```
[J3 domino VIN] ─┐
[J4 jack DC]  ───┴─ VIN_RAW ─┬─ F2 polyfuse 1,1 A ─ PUMP_V ─ J5 domino "NGUỒN BƠM" (PUMP_V, GND)
                             └─ F1 polyfuse 1,1 A ─ VIN_F ─ D1 1N5822 ─ VIN_P ─┬─ D2 TVS 1.5KE30CA ─ GND
                                                                             ├─ C1 100 µF/50 V + C2 100 nF
                                                                             └─ U1 K7805-1000R3 ─ +5V
+5V ─┬─ C3 22 µF + C4 100 nF (tại U1), C5 100 µF (bulk gần ESP32/relay)
     ├─ ESP32 VIN (J2.1) ─> AMS1117 trên DevKit ─> +3V3 (J1.1)
     ├─ J6 module relay (5V, GND, IN1, IN2)
     ├─ J12 pH (5V, PO, GND)
     └─ R1 + LED D3 báo nguồn
+3V3 ─┬─ C6 10 µF + C7 100 nF
      ├─ cảm biến: J7 SHT30 (I2C), J13 OLED (I2C), J8 DHT, J9/J10 đất, J11 ánh sáng, J14 mở rộng
      └─ điện trở kéo lên I2C, DHT, 4 nút
Tín hiệu: analog vào ADC1 (GPIO32–36/39) qua RC 1 k/100 nF; pH qua cầu chia 10 k/15 k;
          relay IN1/IN2 = GPIO26/27 có 10 k kéo xuống (TẮT khi khởi động); 4 nút xuống GND.
```

## Gán chân ESP32 (DevKit V1 30 chân, nhìn từ trên, USB quay lên)
| J1 (hàng trái) | Net | | J2 (hàng phải) | Net |
|---|---|---|---|---|
| 1 3V3 | +3V3 | | 1 VIN | +5V |
| 2 GND | GND | | 2 GND | GND |
| 3 D15 | NC (strapping) | | 3 D13 | BTN_ROOF |
| 4 D2 | NC (strapping, LED trên bo) | | 4 D12 | NC (strapping, phải LOW lúc khởi động) |
| 5 D4 | DHT_DATA | | 5 D14 | BTN_PAGE |
| 6 RX2 (16) | NC | | 6 D27 | RELAY_ROOF (IN2) |
| 7 TX2 (17) | NC | | 7 D26 | RELAY_PUMP (IN1) |
| 8 D5 | NC (strapping) | | 8 D25 | BTN_PUMP |
| 9 D18 | BTN_TEST | | 9 D33 | SOIL2_ADC (ADC1_CH5) |
| 10 D19 | EXP_IO19 | | 10 D32 | PH_ADC (ADC1_CH4) |
| 11 D21 | I2C_SDA | | 11 D35 | LIGHT_ADC (ADC1_CH7) |
| 12 RX0 (3) | NC (UART nạp code) | | 12 D34 | SOIL1_ADC (ADC1_CH6) |
| 13 TX0 (1) | NC (UART nạp code) | | 13 VN (39) | EXP_IO39 |
| 14 D22 | I2C_SCL | | 14 VP (36) | EXP_IO36 |
| 15 D23 | EXP_IO23 | | 15 EN | NC |

Không dùng chân flash (6–11, không ra chân trên bo 30 chân). Strapping 0/2/5/12/15 để trống.

## Tính giá trị
- **Cầu chia pH:** Vout = 5 V × 15 k / (10 k + 15 k) = **3,00 V** ≤ 3,1 V (vùng ADC 11 dB tuyến tính). Trở kháng nguồn 6 k × 100 nF → τ = 0,6 ms.
- **Lọc RC analog:** 1 k × 100 nF → fc = 1/(2π·1 k·100 nF) ≈ **1,6 kHz**, đủ cho tín hiệu thay đổi chậm, chặn nhiễu do Wi-Fi phát.
- **LED nguồn:** I = (5 − 2,0) / 1 k ≈ **3 mA**.
- **Nút chống dội:** 10 k × 100 nF → τ = **1 ms** (firmware chống dội thêm 50 ms).
- **I2C kéo lên:** 4,7 k ở 3,3 V → 0,7 mA. Module SHT30/OLED thường có sẵn 4,7–10 k, mắc song song còn ≥ 1,9 k → 1,7 mA < 3 mA (giới hạn I2C).
- **Relay kéo xuống:** 10 k giữ IN = 0 V khi GPIO chưa cấu hình (lúc reset/khởi động) → relay TẮT. ESP32 kéo 3,3 V qua 10 k chỉ tốn 0,33 mA.
- **Ngân sách nguồn 5 V:** ESP32 (qua AMS1117) TB 120 mA, đỉnh Wi-Fi 500 mA; cảm biến 3,3 V ~40 mA; 2 cuộn relay 2 × 75 mA = 150 mA; pH 10 mA; LED 3 mA → **TB ~330 mA, đỉnh ~710 mA** ≤ 1 A của K7805 (71 %).
- **Dòng vào:** ở 12 V: 0,71 A × 5 V / (12 V × 0,9) ≈ 0,33 A; ở 9 V ≈ 0,44 A qua F1. Bơm đi riêng qua F2 (≤ 0,8 A). Polyfuse giữ 1,1 A (~0,95 A ở 40 °C), ngắt 2,2 A.
- **Hạ định mức:** C1 50 V ở 24 V (48 %); D1 40 V / 3 A ở 24 V / ≤ 1,1 A (60 % / 37 %); D2 chịu liên tục 25,6 V > 25,2 V (24 V + 5 %); K7805 vào 24 V / tối đa 36 V (67 %); C3, C5 16 V ở 5 V (31 %); C6 16 V ở 3,3 V.

## Components
| Ref | lib_id (verified) | Value | Rating | Package | Stage | Footprint (verified) | Notes |
|-----|-------------------|-------|--------|---------|-------|---------------------|-------|
| J1 | Connector:Conn_01x15_Socket | ESP32_L | 2,54 mm | 1×15 cái | ESP32 | Connector_PinSocket_2.54mm:PinSocket_1x15_P2.54mm_Vertical | Hàng trái DevKit |
| J2 | Connector:Conn_01x15_Socket | ESP32_R | 2,54 mm | 1×15 cái | ESP32 | Connector_PinSocket_2.54mm:PinSocket_1x15_P2.54mm_Vertical | Hàng phải, cách J1 **25,4 mm** |
| J3 | Connector:Screw_Terminal_01x02 | VIN 9-24V | 5,08 mm, 300 V 10 A | domino 2P | Nguồn vào | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal | Song song với J4 |
| J4 | Connector:Barrel_Jack | DC 5.5x2.1 | 24 V 2 A | DC-005 | Nguồn vào | Connector_BarrelJack:BarrelJack_Horizontal | Pin 1 = lõi (+), pin 2 = vỏ (GND) |
| F1 | Device:Polyfuse | 1.1A (MF-R110) | giữ 1,1 A, ngắt 2,2 A, ≥ 30 V | chân cắm, bước 5,1 mm | Bảo vệ | Fuse:Fuse_Bourns_MF-RHT100 | Nhánh điện tử: tối đa 0,44 A ở 9 V = 46 % của ~0,95 A (giữ ở 40 °C). PTC 1,1 A ≥ 30 V loại nào cũng được |
| F2 | Device:Polyfuse | 1.1A (MF-R110) | giữ 1,1 A, ngắt 2,2 A, ≥ 30 V | chân cắm, bước 5,1 mm | Nguồn bơm | Fuse:Fuse_Bourns_MF-RHT100 | Nhánh bơm riêng, bơm ≤ 0,8 A |
| D1 | Diode:1N5822 | 1N5822 | 40 V 3 A Schottky | DO-201AD | Chống cắm ngược | Diode_THT:D_DO-201AD_P15.24mm_Horizontal | Sụt ~0,4 V |
| D2 | Diode:1.5KExxCA | 1.5KE30CA | chịu 25,6 V, đánh thủng 28,5–31,5 V, kẹp 41,4 V @ 36 A, 1500 W | DO-201AE | Chống xung | Diode_THT:D_DO-201AE_P15.24mm_Horizontal | 2 chiều. Phù hợp adapter đến 24 V. Adapter ≤ 19 V → có thể lắp 1.5KE24CA |
| C1 | Device:C_Polarized | 100uF | 50 V | hóa Ø8 mm | Nguồn vào | Capacitor_THT:CP_Radial_D8.0mm_P3.50mm | Tụ bulk đầu vào K7805 |
| C2 | Device:C | 100nF | 50 V gốm | đĩa | Nguồn vào | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Sát chân 1 U1 |
| U1 | Regulator_Linear:LM7805_TO220 | K7805-1000R3 | vào 8–36 V, ra 5 V 1 A | SIP-3, bước 2,54 mm | Hạ áp | Converter_DCDC:Converter_DCDC_RECOM_R-78E-0.5_THT | Chân 1 Vin, 2 GND, 3 Vout (giống 7805). Mornsun K7805-1000R3 hoặc tương đương. **Không lắp LM7805 thường khi vào 24 V** |
| C3 | Device:C_Polarized | 22uF | 16 V | hóa Ø5 mm | 5 V | Capacitor_THT:CP_Radial_D5.0mm_P2.00mm | Tụ ra theo datasheet K78 |
| C4 | Device:C | 100nF | 50 V gốm | đĩa | 5 V | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Sát chân 3 U1 |
| C5 | Device:C_Polarized | 100uF | 16 V | hóa Ø5 mm | 5 V | Capacitor_THT:CP_Radial_D5.0mm_P2.00mm | Bulk gần chân VIN ESP32 / cổng relay |
| C6 | Device:C_Polarized | 10uF | 16 V | hóa Ø5 mm | 3,3 V | Capacitor_THT:CP_Radial_D5.0mm_P2.00mm | Gần các cổng cảm biến |
| C7 | Device:C | 100nF | 50 V gốm | đĩa | 3,3 V | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Gần chân 3V3 ESP32 |
| R1 | Device:R | 1k | 1/4 W | DIN0207 | LED nguồn | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | 3 mA |
| D3 | Device:LED | LED xanh 3mm | 20 mA | Ø3 mm | LED nguồn | LED_THT:LED_D3.0mm | Pin 1 K, pin 2 A |
| J6 | Connector:Screw_Terminal_01x04 | RELAY | 5,08 mm | domino 4P | Relay | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal | 1 +5V, 2 GND, 3 IN1 (bơm, GPIO26), 4 IN2 (mái che, GPIO27) → khớp DC+ DC- IN1 IN2 của module |
| R10 | Device:R | 10k | 1/4 W | DIN0207 | Relay | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Kéo xuống IN1 → TẮT khi khởi động |
| R11 | Device:R | 10k | 1/4 W | DIN0207 | Relay | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Kéo xuống IN2 |
| J5 | Connector:Screw_Terminal_01x02 | NGUON BOM | 5,08 mm | domino 2P | Nguồn bơm | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal | PUMP_V (sau F2) + GND, nối sang COM relay nếu bơm dùng điện áp adapter |
| J7 | Connector:Screw_Terminal_01x04 | SHT30 | 5,08 mm | domino 4P | I2C | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal | 1 +3V3, 2 GND, 3 SCL_EXT, 4 SDA_EXT. Dây ra ngoài hộp ≤ 2 m |
| R16 | Device:R | 100 | 1/4 W | DIN0207 | I2C | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Nối tiếp SDA tại J7 (hạn dòng ESD/xung trên dây dài) |
| R17 | Device:R | 100 | 1/4 W | DIN0207 | I2C | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Nối tiếp SCL tại J7 |
| J13 | Connector:Conn_01x04_Socket | OLED | 2,54 mm | 1×4 cái | I2C | Connector_PinSocket_2.54mm:PinSocket_1x04_P2.54mm_Vertical | 1 GND, 2 VCC (+3V3), 3 SCL, 4 SDA — cắm thẳng OLED 0,96" |
| R7 | Device:R | 4.7k | 1/4 W | DIN0207 | I2C | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Kéo lên SDA |
| R8 | Device:R | 4.7k | 1/4 W | DIN0207 | I2C | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Kéo lên SCL |
| J8 | Connector:Screw_Terminal_01x03 | DHT | 5,08 mm | domino 3P | DHT | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal | 1 +3V3, 2 DHT_EXT, 3 GND. Dây ≤ 2 m |
| R18 | Device:R | 100 | 1/4 W | DIN0207 | DHT | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Nối tiếp DATA tại J8 |
| R9 | Device:R | 10k | 1/4 W | DIN0207 | DHT | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Kéo lên DATA |
| J9 | Connector:Screw_Terminal_01x03 | DAT1 | 5,08 mm | domino 3P | Analog | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal | 1 +3V3, 2 SIG, 3 GND |
| J10 | Connector:Screw_Terminal_01x03 | DAT2 | 5,08 mm | domino 3P | Analog | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal | 1 +3V3, 2 SIG, 3 GND |
| J11 | Connector:Screw_Terminal_01x03 | ANH SANG | 5,08 mm | domino 3P | Analog | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal | 1 +3V3, 2 AO, 3 GND |
| J12 | Connector:Screw_Terminal_01x03 | PH | 5,08 mm | domino 3P | Analog | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal | 1 +5V, 2 PO, 3 GND |
| R2 | Device:R | 1k | 1/4 W | DIN0207 | Analog | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Nối tiếp đất 1 → GPIO34 |
| R3 | Device:R | 1k | 1/4 W | DIN0207 | Analog | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Nối tiếp đất 2 → GPIO33 |
| R4 | Device:R | 1k | 1/4 W | DIN0207 | Analog | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Nối tiếp ánh sáng → GPIO35 |
| R5 | Device:R | 10k | 1/4 W | DIN0207 | Analog | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Chia áp pH, phía trên |
| R6 | Device:R | 15k | 1/4 W | DIN0207 | Analog | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Chia áp pH, phía dưới |
| C8 | Device:C | 100nF | 50 V gốm | đĩa | Analog | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Lọc GPIO34 |
| C9 | Device:C | 100nF | 50 V gốm | đĩa | Analog | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Lọc GPIO33 |
| C10 | Device:C | 100nF | 50 V gốm | đĩa | Analog | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Lọc GPIO35 |
| C11 | Device:C | 100nF | 50 V gốm | đĩa | Analog | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Lọc GPIO32 (pH) |
| SW1 | Switch:SW_Push | BOM | 12 V 50 mA | 6×6×13 mm (nút cao, dễ bấm) | Nút | Button_Switch_THT:SW_PUSH_6mm_H13mm | GPIO25 |
| SW2 | Switch:SW_Push | MAI | 12 V 50 mA | 6×6×13 mm (nút cao, dễ bấm) | Nút | Button_Switch_THT:SW_PUSH_6mm_H13mm | GPIO13 |
| SW3 | Switch:SW_Push | TRANG | 12 V 50 mA | 6×6×13 mm (nút cao, dễ bấm) | Nút | Button_Switch_THT:SW_PUSH_6mm_H13mm | GPIO14 |
| SW4 | Switch:SW_Push | TEST | 12 V 50 mA | 6×6×13 mm (nút cao, dễ bấm) | Nút | Button_Switch_THT:SW_PUSH_6mm_H13mm | GPIO18, không được bật bơm |
| R12 | Device:R | 10k | 1/4 W | DIN0207 | Nút | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Kéo lên BTN_PUMP |
| R13 | Device:R | 10k | 1/4 W | DIN0207 | Nút | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Kéo lên BTN_ROOF |
| R14 | Device:R | 10k | 1/4 W | DIN0207 | Nút | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Kéo lên BTN_PAGE |
| R15 | Device:R | 10k | 1/4 W | DIN0207 | Nút | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal | Kéo lên BTN_TEST |
| C12 | Device:C | 100nF | 50 V gốm | đĩa | Nút | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Chống dội BTN_PUMP |
| C13 | Device:C | 100nF | 50 V gốm | đĩa | Nút | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Chống dội BTN_ROOF |
| C14 | Device:C | 100nF | 50 V gốm | đĩa | Nút | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Chống dội BTN_PAGE |
| C15 | Device:C | 100nF | 50 V gốm | đĩa | Nút | Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm | Chống dội BTN_TEST |
| J14 | Connector:Conn_01x06_Pin | MO RONG | 2,54 mm | 1×6 đực | Mở rộng | Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical | 1 +3V3, 2 GND, 3 IO36, 4 IO39, 5 IO23, 6 IO19. **Chỉ dùng trong hộp** (dây ≤ 20 cm, thử nghiệm) |
| H1 | Mechanical:MountingHole | M3 | — | lỗ 3,2 mm | Cơ khí | MountingHole:MountingHole_3.2mm_M3 | Góc trên-trái |
| H2 | Mechanical:MountingHole | M3 | — | lỗ 3,2 mm | Cơ khí | MountingHole:MountingHole_3.2mm_M3 | Góc trên-phải |
| H3 | Mechanical:MountingHole | M3 | — | lỗ 3,2 mm | Cơ khí | MountingHole:MountingHole_3.2mm_M3 | Góc dưới-trái |
| H4 | Mechanical:MountingHole | M3 | — | lỗ 3,2 mm | Cơ khí | MountingHole:MountingHole_3.2mm_M3 | Góc dưới-phải |

## Bảo vệ ở các cổng ra ngoài
- Nguồn vào (J3/J4): polyfuse F1 → Schottky D1 chống cắm ngược → TVS D2 1.5KE30CA (dẫn từ 28,5 V; xung cực lớn vẫn có thể vượt 40 V của U1, đã nêu ở Constraints) → tụ bulk C1.
- Nguồn bơm (J5): polyfuse F2 riêng; diode chống ngược đặt ngay tại cực bơm (ngoài PCB), vì diode trên module relay chỉ nằm ở cuộn relay.
- Cổng SHT30/DHT (J7, J8): điện trở nối tiếp 100 Ω (R16, R17, R18) ngay tại domino. Dây cảm biến ≤ 2 m.
- J14 mở rộng: chỉ dùng trong hộp, không đi dây ra ngoài.
- Cổng analog (J9–J12): điện trở nối tiếp 1 k (pH: 10 k) + tụ 100 nF hạn dòng vào chân ADC khi có xung trên dây dài.
- Cổng relay (J6): opto trên module cách ly cuộn relay; flyback diode nằm sẵn trên module. Kéo xuống 10 k trên PCB.
- OLED (J13): cắm thẳng lên bo, không có dây ra ngoài.
- Không có IC nào trên PCB ngoài U1. U1 có tụ vào (C1, C2) và tụ ra (C3, C4). ESP32 DevKit có sẵn tụ cho AMS1117; PCB thêm C5 (5 V) và C6, C7 (3,3 V).
