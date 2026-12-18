# Đặt mạch SubModule Rev 1.1 (đọc 2 phút)

**Gửi xưởng đúng 1 file:** `node_esp32_gerber_Rev1.1_DAT_HANG.zip`. Để nguyên file zip, **không giải nén**.
(File `..._Rev1.0_...zip` là bản cũ dùng K7805, giữ lại để đối chiếu, **không gửi**.)

Rev 1.1 khác Rev 1.0 (23/11/2026):
- U1 đổi sang **IC ổn áp L7805CV** (vỏ TO-220) có tản nhiệt nhôm nhỏ, vì Đà Nẵng không có K7805-1000R3. Lỗ chân giữ nguyên chỗ cũ. Trên mạch có khung in chữ **HEATSINK** là chỗ đặt tản nhiệt.
- D2 đổi sang **1.5KE33CA**.
- Nguồn vào chỉ còn **12 V** (chữ in đổi từ 12-24V thành 12V). 7805 sẽ quá nóng nếu cấp 24 V.

## 1. Đặt mạch (ví dụ trên JLCPCB, xưởng khác chọn tương tự)

1. Vào jlcpcb.com → **Order now** → **Add gerber file** → chọn file zip. Web tự nhận ra mạch 2 lớp, 100 × 80 mm.
2. Chọn như bảng dưới. Thường chỉ phải đổi **màu mạch sang Black**, các mục khác để mặc định là đúng.
3. **PCB Assembly: không chọn** (nhóm tự hàn).
4. Xem ảnh xem trước trên web: mạch màu đen, có chữ **SubModule** và **Rev 1.1** → đặt hàng.

| Mục trên web | Chọn |
|---|---|
| Layers | 2 |
| PCB Thickness | 1.6 mm |
| **PCB Color** | **Black (đen)** |
| Silkscreen | White (trắng) |
| Surface Finish | HASL lead-free |
| Outer Copper Weight | 1 oz |
| Via Covering | Tented |
| PCB Qty | 5 |

Nếu có ô ghi chú (Remark), dán dòng này:

```
Black solder mask, white silkscreen. Through-hole parts only, no assembly.
```

## 2. Linh kiện mua riêng

Danh sách đầy đủ, có số lượng, đơn giá và link shop Đà Nẵng: **`BOM_mua_linh_kien_SubModule.xlsx`** (mở bằng Excel). Những thứ hay mua nhầm:

- 4 nút bấm **6×6 mm, cao 12–13 mm**, loại 4 chân.
- ESP32 **DOIT DevKit V1 30 chân** (hai hàng chân cách nhau 25,4 mm) và 2 thanh header cái 1×15 chân.
- **L7805CV** (vỏ TO-220) + **nhôm tản nhiệt 11×17×5 mm** + 1 bộ ốc vít M3 (vít + đai ốc) để bắt IC vào tản nhiệt.
- Adapter **12 V** (2–3 A), jack tròn 5,5 × 2,1 mm.

## 3. Khi hàn

1. Hàn đồ thấp trước (điện trở, tụ gốm), đồ cao sau (domino, tụ hóa, header, nút, 7805).
2. Điện trở R7 đến R15 nằm dưới ESP32: hàn xong hết rồi mới cắm ESP32.
3. Linh kiện có chiều, phải cắm đúng:
   - tụ hóa C1, C3, C5, C6: chân dài vào lỗ có dấu "+";
   - LED D3: chân dài là chân dương;
   - diode D1: vạch trên thân trùng vạch in trên mạch;
   - **U1 (7805)**: chân IN vào lỗ vuông. **Mặt kim loại (tab) quay về phía khung HEATSINK**, mặt có chữ quay ra ngoài. Bắt tản nhiệt vào tab bằng ốc M3 trước khi hàn, để tản nhiệt nằm gọn trong khung.

   D2 (1.5KE33CA) không có chiều. Nếu phải dùng loại dự phòng 1.5KE30A (1 chiều) thì vạch trên thân quay về lỗ số 1 (lỗ nối nguồn vào).
4. ESP32 cắm **cổng USB quay xuống**, chân VIN và 3V3 của ESP32 trùng chữ **VIN** và **3V3** in trên mạch.
5. Thử trước khi cắm ESP32: cấp nguồn **12 V** vào cổng POWER IN, đèn POWER ON phải sáng. Đo giữa VIN và GND phải được khoảng 5 V rồi mới cắm ESP32. Để vài phút, sờ tản nhiệt: ấm là bình thường.

## 4. Chữ trên mạch nghĩa là gì

- **POWER IN 12V**: nguồn vào. Jack tròn và domino J3 nối chung với nhau, dùng một trong hai.
- **5V 7805**: khối ổn áp 5 V; **HEATSINK** là chỗ đặt tản nhiệt.
- **PUMP POWER OUT**: nguồn ra cho bơm, bằng điện áp adapter (12 V), tối đa 0,8 A.
- **RELAY**: nối module relay 2 kênh. +5V, GND, PUMP (IN1), ROOF (IN2).
- **... SENSOR**: cổng cắm cảm biến.
- Chữ **+3V3 / +5V / +12V** trên mỗi cổng là chân cấp nguồn nuôi thiết bị cắm vào cổng đó.
- Mặt dưới mạch cũng in tên chân ở mọi cổng, để đo bằng đồng hồ.

## 5. Các file trong thư mục `out/` (tham khảo)

| File | Dùng để |
|---|---|
| `node_esp32_gerber_Rev1.1_DAT_HANG.zip` | Gửi xưởng |
| `BOM_mua_linh_kien_SubModule.xlsx` | Danh sách linh kiện cần mua (Excel) |
| `MUA_LINH_KIEN_DA_NANG.md` | Shop ở Đà Nẵng và hàng thay thế |
| `node_esp32-3d-top.png`, `node_esp32-3d-bottom.png` | Ảnh 3D xem trước (ảnh màu xanh do phần mềm, mạch thật màu đen) |
| `node_esp32-pcb-mat-tren.pdf` | Bản in mặt trên, soi khi hàn |
| `node_esp32.pdf` | Sơ đồ nguyên lý |
| `gerber/`, `node_esp32-bom.csv`, `node_esp32-pos.csv`, `node_esp32.step` | File kỹ thuật, không cần đụng tới |

Rev 1.1, kiểm tra bằng KiCad 10.0.8: DRC 0 lỗi, 0 chỗ chưa nối; ERC 0 lỗi.
