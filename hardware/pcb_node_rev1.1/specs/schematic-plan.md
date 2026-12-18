# Schematic plan: node_esp32

Schematic: `node_esp32.kicad_sch` (1 trang, không phân cấp). Tọa độ theo mm, gốc trên-trái, trục y hướng xuống, mọi số là bội của 2,54 mm.
Nối dây bằng **nhãn net** (`wire_pins_to_net`) cho gần như mọi net, để không phải kéo dây dài giữa các khối.

## Page size
- 61 symbol (57 linh kiện + 4 lỗ bắt vít) chia 7 khối. Mỗi linh kiện ~12,7 × 12,7 mm, cộng nhãn net dài ~15 mm ở chân ESP32.
- A4 dùng được 179 × 168 mm = ~14 × 13 ô = 182 ô. 57 linh kiện + nhãn + 6 khoảng cách giữa khối (25,4 mm) cần ~300 × 220 mm → **không vừa A4**.
- A3 dùng được 302 × 255 mm (cộng phần trên khung tên tới x = 410 khi y < 265) → **chọn A3 ngang (420 × 297)**.
- Kiểm tra biên: x lớn nhất 325,12 < 410; y lớn nhất ~255 (J14, R6, C11) ở x < 302 nên không đè khung tên (x 302–410, y 255–287), < 287 (lề dưới).

## Stage Layout
| Stage | Bounding Box | Components |
|-------|-------------|------------|
| Nguồn vào + hạ áp + nguồn bơm | (15, 25) → (230, 85) | J3, J4, F1, F2, J5, D1, D2, C1, C2, U1, C3, C4, C5, R1, D3 |
| ESP32 | (55, 100) → (180, 150) | J1, J2, C6, C7 |
| Relay | (190, 95) → (260, 135) | J6, R10, R11 |
| I2C + DHT | (190, 147) → (260, 222) | J7, J13, R7, R8, R16, R17, J8, R9, R18 |
| Analog | (15, 172) → (95, 256) | J9, J10, J11, J12, R2–R6, C8–C11 |
| Nút | (115, 172) → (175, 252) | SW1–SW4, R12–R15, C12–C15 |
| Mở rộng | (190, 238) → (240, 258) | J14 |
| Cơ khí | (280, 45) → (330, 60) | H1–H4 |

## Placement
| Ref | lib_id | x | y | rotation | Stage |
|-----|--------|---|---|----------|-------|
| J4 | Connector:Barrel_Jack | 25.4 | 43.18 | 0 | Nguồn |
| J3 | Connector:Screw_Terminal_01x02 | 25.4 | 63.5 | 180 | Nguồn |
| F1 | Device:Polyfuse | 50.8 | 50.8 | 90 | Nguồn |
| D1 | Diode:1N5822 | 76.2 | 50.8 | 180 | Nguồn |
| D2 | Diode:1.5KExxCA | 101.6 | 63.5 | 90 | Nguồn |
| C1 | Device:C_Polarized | 114.3 | 63.5 | 0 | Nguồn |
| C2 | Device:C | 139.7 | 63.5 | 0 | Nguồn |
| U1 | Regulator_Linear:LM7805_TO220 | 152.4 | 50.8 | 0 | Nguồn |
| C3 | Device:C_Polarized | 172.72 | 63.5 | 0 | Nguồn |
| C4 | Device:C | 160.02 | 63.5 | 0 | Nguồn |
| C5 | Device:C_Polarized | 198.12 | 63.5 | 0 | Nguồn |
| R1 | Device:R | 215.9 | 55.88 | 0 | Nguồn |
| D3 | Device:LED | 215.9 | 71.12 | 90 | Nguồn |
| F2 | Device:Polyfuse | 50.8 | 33.02 | 90 | Nguồn bơm |
| J5 | Connector:Screw_Terminal_01x02 | 76.2 | 33.02 | 0 | Nguồn bơm |
| J1 | Connector:Conn_01x15_Socket | 71.12 | 127 | 0 | ESP32 |
| J2 | Connector:Conn_01x15_Socket | 139.7 | 127 | 0 | ESP32 |
| C6 | Device:C_Polarized | 160.02 | 114.3 | 0 | ESP32 |
| C7 | Device:C | 172.72 | 114.3 | 0 | ESP32 |
| J6 | Connector:Screw_Terminal_01x04 | 213.36 | 109.22 | 0 | Relay |
| R10 | Device:R | 233.68 | 124.46 | 0 | Relay |
| R11 | Device:R | 246.38 | 124.46 | 0 | Relay |
| J7 | Connector:Screw_Terminal_01x04 | 213.36 | 160.02 | 0 | I2C |
| R7 | Device:R | 238.76 | 160.02 | 0 | I2C |
| R8 | Device:R | 251.46 | 160.02 | 0 | I2C |
| R16 | Device:R | 226.06 | 172.72 | 0 | I2C |
| R17 | Device:R | 238.76 | 172.72 | 0 | I2C |
| J13 | Connector:Conn_01x04_Socket | 213.36 | 185.42 | 0 | I2C |
| J8 | Connector:Screw_Terminal_01x03 | 213.36 | 210.82 | 0 | DHT |
| R9 | Device:R | 238.76 | 210.82 | 0 | DHT |
| R18 | Device:R | 251.46 | 210.82 | 0 | DHT |
| J9 | Connector:Screw_Terminal_01x03 | 25.4 | 177.8 | 180 | Analog |
| R2 | Device:R | 50.8 | 177.8 | 90 | Analog |
| C8 | Device:C | 66.04 | 185.42 | 0 | Analog |
| J10 | Connector:Screw_Terminal_01x03 | 25.4 | 198.12 | 180 | Analog |
| R3 | Device:R | 50.8 | 198.12 | 90 | Analog |
| C9 | Device:C | 66.04 | 205.74 | 0 | Analog |
| J11 | Connector:Screw_Terminal_01x03 | 25.4 | 218.44 | 180 | Analog |
| R4 | Device:R | 50.8 | 218.44 | 90 | Analog |
| C10 | Device:C | 66.04 | 226.06 | 0 | Analog |
| J12 | Connector:Screw_Terminal_01x03 | 25.4 | 238.76 | 180 | Analog |
| R5 | Device:R | 50.8 | 238.76 | 90 | Analog |
| R6 | Device:R | 66.04 | 248.92 | 0 | Analog |
| C11 | Device:C | 78.74 | 248.92 | 0 | Analog |
| SW1 | Switch:SW_Push | 127 | 177.8 | 0 | Nút |
| R12 | Device:R | 149.86 | 177.8 | 0 | Nút |
| C12 | Device:C | 162.56 | 185.42 | 0 | Nút |
| SW2 | Switch:SW_Push | 127 | 198.12 | 0 | Nút |
| R13 | Device:R | 149.86 | 198.12 | 0 | Nút |
| C13 | Device:C | 162.56 | 205.74 | 0 | Nút |
| SW3 | Switch:SW_Push | 127 | 218.44 | 0 | Nút |
| R14 | Device:R | 149.86 | 218.44 | 0 | Nút |
| C14 | Device:C | 162.56 | 226.06 | 0 | Nút |
| SW4 | Switch:SW_Push | 127 | 238.76 | 0 | Nút |
| R15 | Device:R | 149.86 | 238.76 | 0 | Nút |
| C15 | Device:C | 162.56 | 246.38 | 0 | Nút |
| J14 | Connector:Conn_01x06_Pin | 213.36 | 246.38 | 0 | Mở rộng |
| H1 | Mechanical:MountingHole | 287.02 | 50.8 | 0 | Cơ khí |
| H2 | Mechanical:MountingHole | 299.72 | 50.8 | 0 | Cơ khí |
| H3 | Mechanical:MountingHole | 312.42 | 50.8 | 0 | Cơ khí |
| H4 | Mechanical:MountingHole | 325.12 | 50.8 | 0 | Cơ khí |

Footprint và Value của từng linh kiện lấy đúng cột tương ứng trong `specs/bom.md` (đặt bằng `set_component_property` ngay sau khi đặt).

## Pin names (từ get_symbol_info)
- Barrel_Jack: 1 (lõi, +), 2 (vỏ). LM7805_TO220: 1 VI, 2 GND, 3 VO. 1N5822: 1 K, 2 A. 1.5KExxCA: 1 A1, 2 A2. LED: 1 K, 2 A.
- R, C, C_Polarized, Polyfuse: 1, 2 (C_Polarized: 1 = +). SW_Push: 1, 2. Screw_Terminal_01xNN / Conn_01xNN_Socket / Conn_01x06_Pin: Pin_1…Pin_N (số chân 1…N).

## Wiring
| Order | Net | Tool | Pins |
|-------|-----|------|------|
| 1 | GND | wire_pins_to_net | J3:2, J4:2, D2:2, C1:2, C2:2, U1:2, C3:2, C4:2, C5:2, D3:1, J5:2, J1:2, J2:2, C6:2, C7:2, J6:2, R10:2, R11:2, J7:2, J13:1, J8:3, J9:3, J10:3, J11:3, J12:3, R6:2, C8:2, C9:2, C10:2, C11:2, SW1:2, SW2:2, SW3:2, SW4:2, C12:2, C13:2, C14:2, C15:2, J14:2 |
| 2 | VIN_RAW | wire_pins_to_net | J3:1, J4:1, F1:1, F2:1 |
| 3 | VIN_F | wire_pins_to_net | F1:2, D1:2 |
| 4 | VIN_P | wire_pins_to_net | D1:1, D2:1, C1:1, C2:1, U1:1 |
| 4b | PUMP_V | wire_pins_to_net | F2:2, J5:1 |
| 5 | +5V | wire_pins_to_net | U1:3, C3:1, C4:1, C5:1, R1:1, J2:1, J6:1, J12:1 |
| 6 | +3V3 | wire_pins_to_net | J1:1, C6:1, C7:1, R7:1, R8:1, J7:1, J13:2, R9:1, J8:1, J9:1, J10:1, J11:1, R12:1, R13:1, R14:1, R15:1, J14:1 |
| 7 | LED_A | wire_pins_to_net | R1:2, D3:2 |
| 8 | RELAY_PUMP | wire_pins_to_net | J2:7, J6:3, R10:1 |
| 9 | RELAY_ROOF | wire_pins_to_net | J2:6, J6:4, R11:1 |
| 10 | I2C_SDA | wire_pins_to_net | J1:11, J13:4, R7:2, R16:1 |
| 10b | SDA_EXT | wire_pins_to_net | R16:2, J7:4 |
| 11 | I2C_SCL | wire_pins_to_net | J1:14, J13:3, R8:2, R17:1 |
| 11b | SCL_EXT | wire_pins_to_net | R17:2, J7:3 |
| 12 | DHT_DATA | wire_pins_to_net | J1:5, R9:2, R18:1 |
| 12b | DHT_EXT | wire_pins_to_net | R18:2, J8:2 |
| 13 | SOIL1_IN | wire_pins_to_net | J9:2, R2:1 |
| 14 | SOIL1_ADC | wire_pins_to_net | R2:2, C8:1, J2:12 |
| 15 | SOIL2_IN | wire_pins_to_net | J10:2, R3:1 |
| 16 | SOIL2_ADC | wire_pins_to_net | R3:2, C9:1, J2:9 |
| 17 | LIGHT_IN | wire_pins_to_net | J11:2, R4:1 |
| 18 | LIGHT_ADC | wire_pins_to_net | R4:2, C10:1, J2:11 |
| 19 | PH_IN | wire_pins_to_net | J12:2, R5:1 |
| 20 | PH_ADC | wire_pins_to_net | R5:2, R6:1, C11:1, J2:10 |
| 21 | BTN_PUMP | wire_pins_to_net | SW1:1, R12:2, C12:1, J2:8 |
| 22 | BTN_ROOF | wire_pins_to_net | SW2:1, R13:2, C13:1, J2:3 |
| 23 | BTN_PAGE | wire_pins_to_net | SW3:1, R14:2, C14:1, J2:5 |
| 24 | BTN_TEST | wire_pins_to_net | SW4:1, R15:2, C15:1, J1:9 |
| 25 | EXP_IO36 | wire_pins_to_net | J14:3, J2:14 |
| 26 | EXP_IO39 | wire_pins_to_net | J14:4, J2:13 |
| 27 | EXP_IO23 | wire_pins_to_net | J14:5, J1:15 |
| 28 | EXP_IO19 | wire_pins_to_net | J14:6, J1:10 |

Mỗi chân nằm đúng 1 dòng. Kiểm tra số chân: J1 = 15 (8 nối + 7 NC), J2 = 15 (13 nối + 2 NC).

## No-Connect Pins
| Ref | Pin | Reason |
|-----|-----|--------|
| J1 | 3 | GPIO15 strapping, để trống |
| J1 | 4 | GPIO2 strapping + LED trên DevKit |
| J1 | 6 | GPIO16 (RX2) chưa dùng |
| J1 | 7 | GPIO17 (TX2) chưa dùng |
| J1 | 8 | GPIO5 strapping |
| J1 | 12 | RX0, cổng nạp code qua USB |
| J1 | 13 | TX0, cổng nạp code qua USB |
| J2 | 4 | GPIO12 strapping (phải LOW lúc khởi động) |
| J2 | 15 | EN, nút reset có sẵn trên DevKit |

## Power Flags
| Net | Reason |
|-----|--------|
| GND | Chỉ có chân passive và chân power_in (U1:2); nguồn thật đến từ đầu nối |
| VIN_P | U1:1 là power_in, net được cấp qua D1 (passive) |
| +3V3 | Cấp từ chân 3V3 của DevKit (J1:1 passive), KiCad không nhận là nguồn |

+5V không cần cờ: U1:3 (VO) là power_out.

## Hierarchical Sheets
Không dùng (1 trang).
