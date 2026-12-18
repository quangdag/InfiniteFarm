# InfiniteFarm

A small greenhouse that grows bed by bed: plug in another ESP32 node, tap **Add bed** in the app, done.
A **Raspberry Pi 4** hangs over the plants with a pan-tilt camera and runs the leaf-disease AI **on the Pi itself**
(no cloud). Every bed gets an **ESP32 node on our own PCB** that measures air, soil, light and pH and drives the pump
and the roof. Everything shows up in a web app you can pin to an iPhone home screen.

The name is the idea: a smart farm you can keep extending, one node at a time.

> 🇻🇳 **Tiếng Việt:** đọc [README.vi.md](README.vi.md).

![Node PCB Rev 1.1](hardware/pcb_node_rev1.1/out/node_esp32-3d-top.png)

Built for two courses at the University of Science and Technology – The University of Danang (DUT), Dec 2026:
**Edge AI** and **Embedded Systems & IoT Design**. I'm leaving it here so the next students can pick it up
for their own project instead of starting from zero.

## What's inside

| Part | What it does | Where |
|---|---|---|
| **Node firmware** (ESP32, PlatformIO) | DHT22, soil moisture, light, pH, pump relay, roof relay, OLED, 4 buttons. MQTT with Last Will, buffers data when Wi-Fi drops, takes its clock from the Pi | [`firmware/node`](firmware/node) |
| **Node PCB Rev 1.1** (KiCad) | 12 V in, L7805 + TVS + polyfuse, sockets for a 30-pin ESP32 DevKit, sensor ports, 2 relay outputs. Gerber, BOM, STEP, schematic PDF | [`hardware/pcb_node_rev1.1`](hardware/pcb_node_rev1.1) |
| **3D prints** (CadQuery → STL) | Thin node enclosure v3, Pi mast that clamps onto the pot, 2-servo pan-tilt, 5 V buck box | [`hardware/3d_print`](hardware/3d_print) |
| **Pi station** (Python) | Mosquitto broker + ACL, MQTT → SQLite logger, camera that scans 6 zones and zooms in, AI pipeline, customer web app (port 8003), internal dashboard (port 8005) | [`station`](station) |
| **AI** | 2-stage pipeline: YOLOv8n finds leaves (512 px), then a YOLOv8n-cls per crop says *Healthy / Diseased / Not sure* (tomato, chili, cucumber leaf and fruit), plus a tomato disease-name model. Training and Pi-benchmark scripts | [`ai`](ai) |
| **Docs** | Course steps 1–8 (KPI, models, edge optimization, deployment, testing, lifecycle, responsible AI), assembly guide, test report, demo script, system diagram | [`docs`](docs) |

## How it fits together

```
[sensors] → ESP32 node (PCB Rev 1.1) ──MQTT over the Pi's own Wi-Fi "SmartFarm"──► Raspberry Pi 4
  DHT22, soil, light, pH      pump relay, roof relay, OLED          Mosquitto + SQLite
                                                                    camera + AI (NCNN FP16 on CPU)
                                                                    web app :8003 · dashboard :8005
```

MQTT topics: `farm/<node>/telemetry` (every 10 s), `status` (online/offline via Last Will), `event`,
`cmd/pump`, `cmd/profile` (plant profile per bed), `cfg`.

## Safety rules I didn't bend

- **The AI never turns the pump on.** The pump only runs from the soil rule on the node or a manual command.
- The firmware caps every run at **20 s**, **180 s per day**, 60 s cooldown, stops when soil hits **65 %**,
  and the off-timer is a hardware `esp_timer`, not the main loop. Commands carry an id and a TTL.
- Relays are **OFF at boot**. No leaf, dark or blurry photo → the AI says *Not sure*, never guesses.

## Numbers (measured on the real hardware)

| What | Result |
|---|---|
| 2-stage AI on the Pi 4, 8 MP photo | P95 **422 ms** (1 leaf) / **555 ms** (5 leaves), peak RAM **275 MB** |
| Leaf finder, NCNN FP16 | 6.3 MB, mAP50 **0.936**, P95 258 ms |
| Tomato leaf classifier v5, NCNN FP16 | 2.9 MB, val F1 **0.853**, P95 51 ms |
| INT8 / pruning / distillation | Ran all three, kept none: barely faster on a Pi 4 and more false alarms on healthy leaves |
| Camera scan | 6 zones in about **55 s**, auto zoom ×2 on small leaves; live view 640×480 at ~12 fps over Wi-Fi |
| Embedded & IoT tests | **31 tests: 27 pass, 2 pass (qualitative), 1 partial, 1 fail**, all logged in [`docs/testing`](docs/testing) |

Full tables: [`docs/steps/step4_toi_uu_edge`](docs/steps/step4_toi_uu_edge) and [`docs/testing/Step6_Testing_IoT.md`](docs/testing/Step6_Testing_IoT.md).

## Getting started

**Node firmware**
1. Install [PlatformIO](https://platformio.org/) (VS Code extension or CLI).
2. Copy `firmware/node/include/secrets.h.example` to `secrets.h` and fill in your Wi-Fi and MQTT password
   (or run `python tools/fw_secrets.py`). `secrets.h` is git-ignored.
3. `make fw` to build, `make flash` to upload, `make mon` for the serial log.
   Env `bed1` logs in with a password; env `node` names itself from the MAC (`n-xxxxxx`) for plug-and-add beds.

**Pi station**
- Raspberry Pi OS (64-bit), Pi Camera, Python 3. Copy `station/` to `~/smartfarm` on the Pi.
  `tools/pi_setup.sh` makes a venv with NCNN and OpenCV from wheels in `~/smartfarm/wheels`
  (my Pi had no internet; drop `--no-index` to install from PyPI instead).
- Mosquitto config and ACL: `station/mqtt/`. Services: `station/systemd/` and `station/pi/smartfarm-demo.service`.
- Camera zones and zoom: `station/pi/camera_cai_dat.json`.
- Models: `ai/models/` (`.pt`), convert with `ai/training/export_ncnn.py`. The list of which model runs where is
  in `ai/models/danh_sach_model.csv`.

**PCB and prints**
- Open `hardware/pcb_node_rev1.1/node_esp32.kicad_pro` in KiCad 10. Ready-to-order Gerber:
  `out/node_esp32_gerber_Rev1.1_DAT_HANG.zip`.
- STL files are print-ready; the `.py` next to them are the CadQuery sources if you want to change sizes.

The step-by-step build guide (in Vietnamese) is [`docs/02_lap_rap_pcb_firmware_wifi.md`](docs/02_lap_rap_pcb_firmware_wifi.md).
Most docs are in Vietnamese, and some drafts still mention the old folder layout of my working copy; the table above
tells you where each part lives now.

## Not included

- The training images (~22 GB). Sources: PlantDoc and public Kaggle leaf sets, listed in
  `ai/training/data_manifest.csv` and the Step 3 docs.
- Course slides and anything with passwords, IPs of my home network or student IDs.

## Ideas if you take it further

- Capacitive soil sensors instead of the resistive ones (they corrode).
- Calibrate pH with 6.86 / 4.00 buffer solutions (the one test still marked partial).
- More crops: each crop is just another stage-2 classifier and a plant profile.
- Battery + solar node, or ESP-NOW for beds out of Wi-Fi range.

## Team

Nguyễn Đăng Quang (that's me) with Trần Khánh Hưng, Trần Thanh Hải and Võ Phạm Quốc Nguyên.

## License

MIT, see [LICENSE](LICENSE). Use it, change it, hand it in as your starting point, just keep the credit.
