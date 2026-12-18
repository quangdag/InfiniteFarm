// Firmware node - Do an Edge AI nhom 4 / mon He thong nhung & IoT. Ban 0.2: chay tren PCB SubModule Rev 1.x.
// ESP32 DOIT DevKit V1 30 chan. Cam bien theo logbook Step 5: DHT22 (J8, D4), dat dien dung (J9, D34),
// BH1750 I2C (J7, SDA D21 / SCL D22; khong co thi doc anh sang analog J11, D35), pH PH-4502C (J12, D32 qua cau chia 10k/15k).
// Relay bom IN1 (J6, D26), relay mai che IN2 (D27, giu TAT), nut BOM (SW1, D25) tuoi tai cho 10 s.
// MQTT theo HANDOFF 7.2: farm/<node>/telemetry (10 s, co seq), status (LWT online/offline, retained),
// event (bom bat/tat/tu choi + ly do), cmd/pump (lenh {"id","on_s","ttl_s","ts"}).
//
// AN TOAN BOM (sua 3 loi nang cua firmware nam ngoai, xem 90_Code/TAI_SU_DUNG_SmartGarden_nam_ngoai.md):
//  1. Moi lan bat (ke ca lenh tay) bi cat o PUMP_MAX_S = 20 s bang hen gio phan cung (esp_timer),
//     khong phu thuoc vong lap/ket noi lai. Vong lap con kiem tra du phong.
//  2. Gioi han trong ngay + so lan khoi dong luu NVS: khoi dong lai khong xoa gioi han.
//  3. Lenh co id + TTL theo gio Pi (node lay gio Pi qua NTP/chrony); chua co gio / qua han / trung id -> tu choi.
//     MQTT bat buoc mat khau, node chi doc lenh cua chinh no (ACL tren Pi). Lenh DUNG (on_s = 0) luon duoc nhan.
//  4. (0.2, logbook 5C) Tu choi bat bom khi do am dat >= 65% hoac doc dat loi; dang tuoi ma dat >= 65% -> tat ngay.
//  Relay TAT ngay dong dau setup(). AI tren Pi KHONG bao gio ra lenh bom; bom chi bat bang lenh tay (app/nut).
#include <Arduino.h>
#include <Adafruit_SSD1306.h>
#include <BH1750.h>
#include <Wire.h>
#include <ArduinoJson.h>
#include <DHT.h>
#include <PubSubClient.h>
#include <Preferences.h>
#include <WiFi.h>
#include <esp_sntp.h>
#include <esp_task_wdt.h>
#include <esp_timer.h>
#include <time.h>

#include "secrets.h"
// RoboEyes de cuoi: thu vien #define ten ngan (N, S, E, W, ON, OFF, DEFAULT...) de trung ten trong header khac
#include <FluxGarage_RoboEyes.h>

// Ten node: env bed1 dat san NODE_ID (dang nhap MQTT bang mat khau). Env "node" (-DNODE_AUTO=1, 17/12): ten tu dat theo
// MAC "n-xxxxxx", vao MQTT KHONG mat khau (client id = ten, ACL chi topic cua chinh no); cam dien roi bam "Them luong" tren app.
#ifndef NODE_ID
#define NODE_ID "bed1"
#endif
static char nodeId[16] = NODE_ID;
#define FW_VERSION "0.4.4-pcb"

// ---- Chan (HANDOFF 7.1) ----
static const int PIN_PUMP = 26;            // relay bom (breadboard: LED + 220 ohm). Relay jumper H: HIGH = bat
#ifndef PIN_DHT_GPIO
#define PIN_DHT_GPIO 4  // D4 (HANDOFF 7.1)
#endif
static const int PIN_DHT = PIN_DHT_GPIO;
static const int PIN_SOIL = 34;            // ADC1, chi vao (J9 DAT1)
static const int PIN_PH = 32;              // J12 qua cau chia 10k/15k: V_chan = V_PO x 15/25
static const int PIN_LIGHT = 35;           // J11 analog, chi dung khi khong thay BH1750
static const int PIN_ROOF = 27;            // relay mai che (IN2): nut MAI hoac lenh app bat/tat, khoi dong = TAT
static const int PIN_BTN_ROOF = 13;        // SW2 "MAI", keo len 10k tren PCB, bam = LOW
static const int PIN_BTN_MODE = 18;        // SW4 "TEST": doi che do THU CONG <-> TU DONG (nut nay khong tu bat bom)
static const int PIN_BTN_PUMP = 25;        // SW1, keo len 10k tren PCB, bam = LOW
static const int PIN_BTN_PAGE = 14;        // nut BTN_PAGE (PCB): lat trang OLED, bam = LOW
static const int PUMP_ON_LEVEL = HIGH;

// ---- Gioi han an toan ----
static const uint32_t PUMP_MAX_S = 20;      // moi lan, ke ca lenh tay
static const uint32_t PUMP_COOLDOWN_S = 60; // nghi toi thieu giua 2 lan
static const uint32_t PUMP_DAY_MAX_S = 180; // tong moi ngay (luu NVS)
static const int32_t CMD_TTL_MAX_S = 300;   // ttl lon hon bi kep
static const int32_t CMD_FUTURE_TOL_S = 30; // lenh "o tuong lai" qua 30 s -> tu choi
static const time_t TIME_VALID = 1700000000;

static const float SOIL_WET_CUTOFF = 65.0f;  // logbook 5C: dat >= 65% -> khong tuoi / dung tuoi
static const uint32_t LOCAL_ON_S = 10;         // nut BOM / che do tu dong: tuoi 10 s
static float AUTO_DRY_PCT = 30.0f;             // TU DONG: dat duoi muc nay thi tuoi. Doi theo ho so cay (farm/<node>/cmd/profile)
static const uint32_t BTN_STOP_GUARD_MS = 1500; // vua bat bom: bo qua bam DUNG trong 1,5 s (chong bam dup)
// Luat 17/12 (Quang duyet). Chi chay o che do TU DONG, tru luat "khong am len" ap cho moi lan tuoi.
static float AUTO_WET_PCT = 50.0f;             // TU DONG: dat < 30 % thi tuoi, tuoi toi khi dat 50 % thi ngung (co tre)
static const uint32_t NO_RISE_MS = 10000;      // bom chay 10 s ma dat tang < 2 % -> ngung (het nuoc, tuot ong, que ngoai dat)
static const float NO_RISE_PCT = 2.0f;
static const uint8_t NO_RISE_LOCK = 2;         // 2 lan lien tiep khong am len -> tat che do TU DONG
static const int AUTO_HOUR_FROM = 5, AUTO_HOUR_TO = 18;  // TU DONG chi tuoi 5:00-18:00 gio VN (tuoi dem la uot lau, de nam)
static float ROOF_HOT_C = 35.0f, ROOF_COOL_C = 31.0f;  // mai che tu bat khi >= 35 C, tu tat khi < 31 C (doi theo ho so cay)
static char cropName[12] = "macdinh";   // ho so cay dang dung (app gui), luu NVS
static const int LIGHT_GLARE_RAW = 600, LIGHT_CLEAR_RAW = 1200;  // LDR raw thap = sang: flash 0-182, phong 2600-3700
static const uint32_t ROOF_HOLD_MS = 60000;    // giu mai it nhat 60 s giua 2 lan tu doi (may bay qua khong lam relay nhay)
#ifndef SOIL_REQUIRED
#define SOIL_REQUIRED 1  // 1: doc dat loi -> tu choi tuoi (dung logbook). Demo khong cam cam bien dat: build -DSOIL_REQUIRED=0
#endif

static const uint32_t TELEMETRY_MS = 10000;  // logbook 5D: gui moi 10 s
static const uint32_t RECONNECT_MS = 5000;
static const int WDT_S = 15;

// Hieu chuan dat: module MH (dien tro) cap 3,3 V, do 17/12/2026 tren PCB Rev 1.1: ngoai khong khi 4095 -> SOIL_DRY,
// nhung nuoc 2340-2350 -> SOIL_WET. Doi cam bien (dien dung v2.0 khoang 3000/1300) thi doc lai "soil_raw" roi sua 2 so nay.
static const int SOIL_DRY = 4095, SOIL_WET = 2345;
// Hieu chuan pH (PH-4502C cap 5 V): nhung dung dich chuan pH 6,86 -> ghi "ph_v" = PH_V7 (gan dung pH 7);
// nhung pH 4,00 -> PH_SLOPE = (V_4 - V_7) / 3. Mac dinh la gia tri dien hinh, chua hieu chuan.
static const float PH_V7 = 2.50f, PH_SLOPE = 0.18f;  // V tai pH 7, V giam moi 1 pH
static const int SOIL_MIN_VALID = 300;  // raw duoi muc nay = day dut/ro chan (PCB nen co tro keo xuong 100k o D34)

DHT dht(PIN_DHT, DHT22);    // logbook: DHT22; giai ma kieu DHT22 truoc
DHT dht11(PIN_DHT, DHT11);  // doc lai theo kieu DHT11 neu DHT22 ra NaN
BH1750 lightMeter;
static bool bhOk = false;
Adafruit_SSD1306 oled(128, 64, &Wire, -1);  // OLED 0.96" I2C 0x3C, chung bus voi BH1750
static bool oledOk = false, oledDirty = true, oledNow = false;  // oledNow: bam nut -> ve ngay, bo gioi han 1 s
static uint8_t oledPage = 0;
RoboEyes<Adafruit_SSD1306> eyes(oled);  // trang 4: mat hoat hinh, tam trang theo trang thai node
// So do lan gui telemetry gan nhat, chi de ve OLED (NAN / < 0 = khong co)
static float shT = NAN, shH = NAN, shLux = -1, shPh = NAN;
static int shSoilRaw = 0, shLightRaw = -1;
static float lastSoilPct = NAN;  // NAN = doc dat loi
static const char* dhtKind = "?";
WiFiClient net;
PubSubClient mqtt(net);
Preferences prefs;

static char T_TEL[48], T_STATUS[48], T_EVENT[48], T_CMD[48], T_CFG[48], T_PROF[48];
static char aiText[22] = "--";  // ket qua AI la moi nhat Pi gui qua farm/<node>/cfg {"ai":"Khoe"} (chi de hien OLED)
static uint32_t bootCount = 0, seq = 0;

// ---------------- Hang doi gui (dem khi mat Pi, gui bu) ----------------
struct OutMsg { uint8_t kind; char payload[384]; };  // kind 0 = telemetry, 1 = event
static const int OUT_N = 30;
static OutMsg outbox[OUT_N];
static int outHead = 0, outCount = 0;

static void enqueue(uint8_t kind, const char* payload) {
  if (outCount == OUT_N) {  // day: bo ban ghi cu nhat
    outHead = (outHead + 1) % OUT_N;
    outCount--;
  }
  OutMsg& m = outbox[(outHead + outCount) % OUT_N];
  m.kind = kind;
  strlcpy(m.payload, payload, sizeof(m.payload));
  outCount++;
}

static void flushOutbox() {
  while (outCount > 0 && mqtt.connected()) {
    OutMsg& m = outbox[outHead];
    if (!mqtt.publish(m.kind == 0 ? T_TEL : T_EVENT, m.payload)) break;
    outHead = (outHead + 1) % OUT_N;
    outCount--;
    mqtt.loop();
  }
}

// ---------------- Gio ----------------
static bool timeOk() { return time(nullptr) > TIME_VALID; }
static uint32_t dayKey() {  // ngay theo gio VN (UTC+7)
  return (uint32_t)((time(nullptr) + 7 * 3600) / 86400);
}

// ---------------- Bom ----------------
static esp_timer_handle_t pumpTimer = nullptr;
static portMUX_TYPE pumpMux = portMUX_INITIALIZER_UNLOCKED;
static volatile bool pumpOn = false;
static volatile bool pumpTimerFired = false;
static uint32_t pumpStartMs = 0, pumpPlannedS = 0, pumpReqS = 0, lastOffMs = 0;
static bool everRan = false;
static bool roofOn = false, autoMode = false;  // khoi dong: mai TAT, che do THU CONG (an toan)
static bool pumpAuto = false, autoFill = false, roofByAuto = false, riseChecked = false;
static float soilAtStart = NAN;
static uint8_t noRiseCount = 0;
static uint32_t roofChangedMs = 0;
static uint32_t lastTel = 0;  // gan 0 lai de gui telemetry ngay (app thay trang thai moi)
static char pumpCmdId[33] = "";
static char recentIds[8][33];
static int recentIdx = 0;

static inline void pumpWrite(bool on) { digitalWrite(PIN_PUMP, on ? PUMP_ON_LEVEL : !PUMP_ON_LEVEL); }

static void pumpTimerCb(void*) {  // chay trong task esp_timer: tat ngay, khong cho vong lap
  pumpWrite(false);
  portENTER_CRITICAL(&pumpMux);
  pumpOn = false;
  pumpTimerFired = true;
  portEXIT_CRITICAL(&pumpMux);
}

static void sendEvent(const char* id, const char* action, const char* reason, int onS = -1, int reqS = -1,
                      long ranMs = -1) {
  JsonDocument d;
  d["id"] = id;
  d["action"] = action;
  d["reason"] = reason;
  if (onS >= 0) d["on_s"] = onS;
  if (reqS >= 0) d["req_s"] = reqS;
  if (ranMs >= 0) d["ran_ms"] = ranMs;
  if (timeOk()) d["ts"] = (long long)time(nullptr); else d["ts"] = nullptr;
  d["boot"] = bootCount;
  char buf[300];
  serializeJson(d, buf, sizeof(buf));
  Serial.printf("[EVENT] %s\n", buf);
  enqueue(1, buf);
  flushOutbox();
}

static uint32_t dayUsedS() {
  if (prefs.getUInt("day", 0) != dayKey()) return 0;
  return prefs.getUInt("used", 0);
}

static void addDayUsed(uint32_t s) {  // ghi truoc khi bat (bao thu): mat dien giua chung van tinh
  uint32_t k = dayKey();
  uint32_t used = (prefs.getUInt("day", 0) == k) ? prefs.getUInt("used", 0) : 0;
  prefs.putUInt("day", k);
  prefs.putUInt("used", used + s);
}

static void pumpStop(const char* reason) {
  esp_timer_stop(pumpTimer);  // loi neu timer khong chay: bo qua
  pumpWrite(false);
  bool wasOn;
  portENTER_CRITICAL(&pumpMux);
  wasOn = pumpOn;
  pumpOn = false;
  pumpTimerFired = false;
  portEXIT_CRITICAL(&pumpMux);
  if (wasOn) {
    lastOffMs = millis();
    sendEvent(pumpCmdId, "off", reason, pumpPlannedS, pumpReqS, (long)(millis() - pumpStartMs));
  }
}

static bool idSeen(const char* id) {
  for (auto& r : recentIds)
    if (strcmp(r, id) == 0) return true;
  return false;
}

static void startPump(const char* id, int onS, const char* source);
static void setRoof(bool on, const char* id, const char* source);
static void setAuto(bool on, const char* id, const char* source);

// Lenh moi (bat bom / mai / che do): chong lap id, can gio + TTL. Tra false neu da gui reject.
static bool cmdFresh(JsonDocument& d, const char* id) {
  if (idSeen(id)) { sendEvent(id, "reject", "duplicate"); return false; }
  strlcpy(recentIds[recentIdx], id, sizeof(recentIds[0]));
  recentIdx = (recentIdx + 1) % 8;
  if (!timeOk()) { sendEvent(id, "reject", "no_time"); return false; }
  if (!d["ts"].is<long long>() || !d["ttl_s"].is<int>()) { sendEvent(id, "reject", "no_ttl"); return false; }
  long long ts = d["ts"].as<long long>();
  int ttl = d["ttl_s"].as<int>();
  if (ttl <= 0) { sendEvent(id, "reject", "no_ttl"); return false; }
  if (ttl > CMD_TTL_MAX_S) ttl = CMD_TTL_MAX_S;
  long long age = (long long)time(nullptr) - ts;
  if (age < -CMD_FUTURE_TOL_S) {  // lenh "o tuong lai": dong ho node lech voi Pi (vd Pi vua chinh gio) -> lay gio lai ngay
    sntp_restart();
    sendEvent(id, "reject", "clock_skew");
    return false;
  }
  if (age > ttl) {  // qua han: co the Pi vua cam lai va gio Pi lui -> lay gio Pi lai ngay, app gui lai se khop
    sntp_restart();
    sendEvent(id, "reject", "expired");
    return false;
  }
  return true;
}

static void handlePumpCmd(const char* payload) {
  JsonDocument d;
  if (deserializeJson(d, payload)) { sendEvent("", "reject", "bad_json"); return; }
  const char* id = d["id"] | "";
  if (strlen(id) == 0 || strlen(id) > 32) { sendEvent("", "reject", "bad_id"); return; }
  if (d["roof"].is<int>() || d["mode"].is<const char*>()) {  // lenh mai che / che do (app)
    if (!cmdFresh(d, id)) return;
    if (d["roof"].is<int>()) setRoof(d["roof"].as<int>() != 0, id, "app");
    if (d["mode"].is<const char*>()) setAuto(strcmp(d["mode"].as<const char*>(), "auto") == 0, id, "app");
    return;
  }
  if (!d["on_s"].is<int>()) { sendEvent(id, "reject", "bad_on_s"); return; }
  int onS = d["on_s"].as<int>();

  if (onS <= 0) {  // lenh DUNG: luon nhan, khong can gio/TTL
    if (pumpOn) pumpStop("manual_stop");
    else sendEvent(id, "reject", "already_off");
    return;
  }
  if (!cmdFresh(d, id)) return;
  startPump(id, onS, "manual");
}

// Chung cho lenh app (da qua kiem tra id/TTL) va nut BOM tai cho: cung moi gioi han an toan.
static void startPump(const char* id, int onS, const char* source) {
  if (pumpOn) { sendEvent(id, "reject", "busy"); return; }
  if (SOIL_REQUIRED && isnan(lastSoilPct)) { sendEvent(id, "reject", "soil_err"); return; }
  if (!isnan(lastSoilPct) && lastSoilPct >= SOIL_WET_CUTOFF) { sendEvent(id, "reject", "soil_wet"); return; }
  if (everRan && millis() - lastOffMs < PUMP_COOLDOWN_S * 1000UL) { sendEvent(id, "reject", "cooldown"); return; }
  uint32_t left = PUMP_DAY_MAX_S > dayUsedS() ? PUMP_DAY_MAX_S - dayUsedS() : 0;
  if (left == 0) { sendEvent(id, "reject", "day_limit"); return; }

  uint32_t planned = (uint32_t)onS;
  if (planned > PUMP_MAX_S) planned = PUMP_MAX_S;
  if (planned > left) planned = left;
  addDayUsed(planned);

  strlcpy(pumpCmdId, id, sizeof(pumpCmdId));
  pumpPlannedS = planned;
  pumpReqS = (uint32_t)onS;
  pumpStartMs = millis();
  everRan = true;
  pumpAuto = strcmp(source, "auto") == 0;
  soilAtStart = lastSoilPct;
  riseChecked = false;
  portENTER_CRITICAL(&pumpMux);
  pumpTimerFired = false;
  pumpOn = true;
  portEXIT_CRITICAL(&pumpMux);
  pumpWrite(true);
  esp_timer_start_once(pumpTimer, (uint64_t)planned * 1000000ULL);
  sendEvent(id, "on", source, planned, onS);
}

static void pumpService() {
  bool fired;
  portENTER_CRITICAL(&pumpMux);
  fired = pumpTimerFired;
  pumpTimerFired = false;
  portEXIT_CRITICAL(&pumpMux);
  if (fired) {  // timer da tat relay; chi bao su kien
    lastOffMs = millis();
    const char* reason = (pumpReqS > pumpPlannedS) ? "timeout" : "done";
    sendEvent(pumpCmdId, "off", reason, pumpPlannedS, pumpReqS, (long)(millis() - pumpStartMs));
  }
  // Du phong: timer hong van khong de bom chay qua gioi han
  if (pumpOn && millis() - pumpStartMs > (PUMP_MAX_S + 2) * 1000UL) pumpStop("watchdog");
}

static void setRoof(bool on, const char* id, const char* source) {
  roofOn = on;
  roofByAuto = on && strcmp(source, "auto") == 0;  // mai bat tay (che mua) thi luat tu dong khong tu tat
  roofChangedMs = millis();
  digitalWrite(PIN_ROOF, on ? PUMP_ON_LEVEL : !PUMP_ON_LEVEL);  // cung module relay, cung jumper H
  sendEvent(id, on ? "roof_on" : "roof_off", source);
  lastTel = 0;  // gui telemetry ngay
  oledDirty = oledNow = true;
}

static void setAuto(bool on, const char* id, const char* source) {
  autoMode = on;
  autoFill = false;
  if (on) noRiseCount = 0;
  sendEvent(id, on ? "mode_auto" : "mode_manual", source);
  lastTel = 0;
  oledDirty = oledNow = true;
}

static uint32_t coolLeftS() {  // giay nghi con lai truoc khi duoc bat bom lan nua
  if (!everRan || pumpOn) return 0;
  uint32_t since = millis() - lastOffMs;
  return since >= PUMP_COOLDOWN_S * 1000UL ? 0 : (PUMP_COOLDOWN_S * 1000UL - since + 999) / 1000;
}

static bool dayTime() {  // 5:00-18:00 gio VN; chua co gio thi coi nhu dem (khong tu tuoi)
  if (!timeOk()) return false;
  int h = (int)(((time(nullptr) + 7 * 3600) % 86400) / 3600);
  return h >= AUTO_HOUR_FROM && h < AUTO_HOUR_TO;
}

// Mai che TU DONG: nong >= 35 C hoac nang gat -> bat; mat < 31 C va het nang gat -> tat (chi khi chinh luat nay da bat).
static void roofAuto() {
  if (roofChangedMs && millis() - roofChangedMs < ROOF_HOLD_MS) return;
  bool hot = (!isnan(shT) && shT >= ROOF_HOT_C) || (shLightRaw >= 0 && shLightRaw <= LIGHT_GLARE_RAW);
  bool cool = (isnan(shT) || shT < ROOF_COOL_C) && (shLightRaw < 0 || shLightRaw >= LIGHT_CLEAR_RAW);
  if (hot && !roofOn) setRoof(true, "auto-mai", "auto");
  else if (cool && roofOn && roofByAuto) setRoof(false, "auto-mai", "auto");
}

// Che do TU DONG (luat do am tren node, KHONG phai AI): dat < 30 % -> tuoi tung dot 20 s toi khi dat 50 %,
// chi 5:00-18:00, cung moi gioi han an toan (nghi 60 s, 180 s/ngay). Goi ngay sau khi doc dat (moi 10 s).
// Dang nghi / het quota / ban dem thi im lang cho lan sau, khong gui reject lien tuc.
static void autoService() {
  static uint32_t n = 0;
  if (!autoMode) return;
  roofAuto();
  if (isnan(lastSoilPct)) return;
  if (lastSoilPct < AUTO_DRY_PCT) autoFill = true;
  else if (lastSoilPct >= AUTO_WET_PCT) autoFill = false;
  if (!autoFill || pumpOn || !dayTime()) return;
  if (coolLeftS() > 0 || dayUsedS() >= PUMP_DAY_MAX_S) return;
  char id[33];
  snprintf(id, sizeof(id), "auto-%u-%u", bootCount, ++n);
  startPump(id, PUMP_MAX_S, "auto");
}

static int readSoilMedian() {
  int v[11];
  for (int i = 0; i < 11; i++) { v[i] = analogRead(PIN_SOIL); delay(2); }
  for (int i = 1; i < 11; i++) {  // sap xep chen
    int x = v[i], j = i - 1;
    while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; j--; }
    v[j + 1] = x;
  }
  return v[5];
}

// Doc dat, cap nhat lastSoilPct (NAN = loi). Dung cho telemetry va kiem tra an toan bom.
static int readSoil() {
  int soil = readSoilMedian();
  // Rut/dut day: chan troi gan 0 -> truoc day bao nham "uot 100%". Duoi nguong = loi, gui null.
  if (soil < SOIL_MIN_VALID) { lastSoilPct = NAN; return soil; }
  float pct = 100.0f * (SOIL_DRY - soil) / (float)(SOIL_DRY - SOIL_WET);
  lastSoilPct = constrain(pct, 0.0f, 100.0f);
  return soil;
}

static float readPhVolt() {  // dien ap chan PO cua module (truoc cau chia), V
  uint32_t mv = 0;
  for (int i = 0; i < 10; i++) { mv += analogReadMilliVolts(PIN_PH); delay(2); }
  return (mv / 10.0f) / 1000.0f * 25.0f / 15.0f;
}

static void sendTelemetry() {
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  const char* prevKind = dhtKind;
  dhtKind = "22";
  static uint32_t lastTry11 = 0;
  // Khong co DHT: chi thu kieu DHT11 (phai cho 2,1 s) moi phut, de nut/OLED khong bi dung 2 s moi 10 s
  if ((isnan(t) || isnan(h)) && strcmp(prevKind, "11") != 0 && lastTry11 != 0 && millis() - lastTry11 < 60000) {
    dhtKind = "none";
  } else if (isnan(t) || isnan(h)) {  // thu giai ma kieu DHT11 (cam bien can >= 2 s giua 2 lan doc)
    lastTry11 = millis();
    delay(2100);
    esp_task_wdt_reset();
    t = dht11.readTemperature();
    h = dht11.readHumidity();
    dhtKind = (isnan(t) || isnan(h)) ? "none" : "11";
  }
  int soil = readSoil();
  bool soilErr = isnan(lastSoilPct);

  float lux = bhOk ? lightMeter.readLightLevel() : -1;  // < 0 = loi
  int lightRaw = bhOk ? -1 : analogRead(PIN_LIGHT);

  float phV = readPhVolt();
  float ph = 7.0f + (PH_V7 - phV) / PH_SLOPE;
  // Rut day: ADC ESP32 khong doc sat 0 (do 18/12: 0,24 V, pH 19,6) -> nguong 0,5 V + pH ngoai 0-14 la loi
  bool phErr = phV < 0.5f || phV > 4.8f || ph < 0.0f || ph > 14.0f;

  JsonDocument d;
  if (timeOk()) d["ts"] = (long long)time(nullptr); else d["ts"] = nullptr;
  bool dhtErr = isnan(t) || isnan(h);
  if (dhtErr) { d["temp_c"] = nullptr; d["rh"] = nullptr; }
  else { d["temp_c"] = roundf(t * 10) / 10; d["rh"] = roundf(h * 10) / 10; }
  d["soil_raw"] = soil;
  if (soilErr) d["soil_pct"] = nullptr; else d["soil_pct"] = roundf(lastSoilPct * 10) / 10;
  if (bhOk && lux >= 0) d["lux"] = roundf(lux); else d["lux"] = nullptr;
  if (!bhOk) d["light_raw"] = lightRaw;
  d["ph_v"] = roundf(phV * 100) / 100;
  if (phErr) d["ph"] = nullptr; else d["ph"] = roundf(ph * 10) / 10;
  d["pump"] = pumpOn ? 1 : 0;
  d["roof"] = roofOn ? 1 : 0;
  d["mode"] = autoMode ? "auto" : "manual";
  d["crop"] = cropName;
  d["rssi"] = WiFi.isConnected() ? WiFi.RSSI() : 0;
  d["fw"] = FW_VERSION;
  d["seq"] = seq++;
  d["boot"] = bootCount;
  d["up_s"] = millis() / 1000;
  d["dht"] = dhtKind;
  if (dhtErr) d["err"].add("dht");
  if (soilErr) d["err"].add("soil");
  if (bhOk && lux < 0) d["err"].add("lux");
  if (phErr) d["err"].add("ph");
  if (!timeOk()) d["err"].add("no_time");
  shT = dhtErr ? NAN : t; shH = dhtErr ? NAN : h; shSoilRaw = soil;
  shLux = (bhOk && lux >= 0) ? lux : -1; shLightRaw = lightRaw; shPh = phErr ? NAN : ph;
  oledDirty = true;
  char buf[384];
  serializeJson(d, buf, sizeof(buf));
  Serial.printf("[TEL] %s\n", buf);
  enqueue(0, buf);
  flushOutbox();
}

// Nut tren PCB (keo len, bam = LOW): tra true dung 1 lan luc nhan xuong, chong doi 50 ms.
struct Btn { int pin; bool last, stable; uint32_t changedMs; };
static bool pressed(Btn& b) {
  bool r = digitalRead(b.pin);
  if (r != b.last) { b.last = r; b.changedMs = millis(); }
  if (millis() - b.changedMs < 50 || r == b.stable) return false;
  b.stable = r;
  return r == LOW;
}
static Btn btnPump{PIN_BTN_PUMP, HIGH, HIGH, 0}, btnPage{PIN_BTN_PAGE, HIGH, HIGH, 0},
           btnRoof{PIN_BTN_ROOF, HIGH, HIGH, 0}, btnMode{PIN_BTN_MODE, HIGH, HIGH, 0};

// Nut BOM (SW1): bam = tuoi tai cho 10 s (cung gioi han an toan); dang tuoi thi bam = dung.
// Nut MAI (SW2): bat/tat relay mai che. Nut TEST (SW4): doi che do thu cong / tu dong.
static void buttonService() {
  static uint32_t n = 0;
  char id[33];
  if (pressed(btnRoof)) { snprintf(id, sizeof(id), "mai-%u-%u", bootCount, ++n); setRoof(!roofOn, id, "button"); }
  if (pressed(btnMode)) { snprintf(id, sizeof(id), "mode-%u-%u", bootCount, ++n); setAuto(!autoMode, id, "button"); }
  if (!pressed(btnPump)) return;
  if (pumpOn) {
    if (millis() - pumpStartMs >= BTN_STOP_GUARD_MS) pumpStop("button_stop");
    return;
  }
  snprintf(id, sizeof(id), "btn-%u-%u", bootCount, ++n);
  readSoil();  // so moi nhat truoc khi quyet dinh
  startPump(id, LOCAL_ON_S, "button");
}

// Dang tuoi: doc dat moi 1 s. Dat >= 65 % thi dung ngay; lan TU DONG dung o 50 %;
// sau 10 s dat tang < 2 % thi dung (het nuoc / tuot ong / que ngoai dat), 2 lan lien tiep thi tat TU DONG.
static void soilGuard() {
  static uint32_t lastMs = 0;
  if (!pumpOn || millis() - lastMs < 1000) return;
  lastMs = millis();
  readSoil();
  if (isnan(lastSoilPct)) return;
  if (lastSoilPct >= SOIL_WET_CUTOFF) { pumpStop("soil_wet"); return; }
  if (pumpAuto && lastSoilPct >= AUTO_WET_PCT) { pumpStop("soil_ok"); return; }
  if (riseChecked || millis() - pumpStartMs < NO_RISE_MS) return;
  riseChecked = true;
  if (isnan(soilAtStart) || lastSoilPct >= soilAtStart + NO_RISE_PCT) { noRiseCount = 0; return; }
  pumpStop("no_rise");
  if (++noRiseCount >= NO_RISE_LOCK && autoMode) setAuto(false, "no_rise", "no_rise");
}

// ---------------- Wi-Fi / MQTT ----------------
static void handleProfile(const char* payload);
static void onMqtt(char* topic, byte* payload, unsigned int len) {
  char buf[256];
  unsigned int n = len < sizeof(buf) - 1 ? len : sizeof(buf) - 1;
  memcpy(buf, payload, n);
  buf[n] = 0;
  Serial.printf("[CMD] %s %s\n", topic, buf);
  if (strcmp(topic, T_CMD) == 0) handlePumpCmd(buf);
  if (strcmp(topic, T_PROF) == 0) handleProfile(buf);
  if (strcmp(topic, T_CFG) == 0) {  // chi hien thi, KHONG dieu khien gi
    JsonDocument d;
    if (!deserializeJson(d, buf)) { strlcpy(aiText, d["ai"] | "--", sizeof(aiText)); oledDirty = true; }
  }
}

// Ho so cay (app gui, giu lai): chi doi NGUONG cua luat tu dong; gioi han an toan (20 s/lan, 180 s/ngay,
// 65 % dat, chi tuoi 5:00-18:00) giu nguyen. So ngoai khoang hop ly -> tu choi ca goi, giu ho so cu.
static bool applyProfile(const char* crop, float dry, float wet, float hot, float cool) {
  if (!(dry >= 10 && dry <= 55 && wet >= dry + 10 && wet < SOIL_WET_CUTOFF &&
        hot >= 28 && hot <= 40 && cool >= hot - 8 && cool <= hot - 2) || strlen(crop) == 0 || strlen(crop) >= sizeof(cropName))
    return false;
  AUTO_DRY_PCT = dry; AUTO_WET_PCT = wet; ROOF_HOT_C = hot; ROOF_COOL_C = cool;
  strlcpy(cropName, crop, sizeof(cropName));
  return true;
}

static void handleProfile(const char* payload) {
  JsonDocument d;
  if (deserializeJson(d, payload) || !d["crop"].is<const char*>()) { sendEvent("profile", "reject", "bad_json"); return; }
  const char* crop = d["crop"];
  if (!applyProfile(crop, d["dry"] | -1.0f, d["wet"] | -1.0f, d["hot"] | -1.0f, d["cool"] | -1.0f)) {
    sendEvent("profile", "reject", "bad_range"); return;
  }
  prefs.putString("crop", cropName);
  prefs.putFloat("dry", AUTO_DRY_PCT); prefs.putFloat("wet", AUTO_WET_PCT);
  prefs.putFloat("hot", ROOF_HOT_C); prefs.putFloat("cool", ROOF_COOL_C);
  oledDirty = true;
  sendEvent("profile", "profile", cropName);
}

static uint32_t lastTry = 0;
static void ensureConnected() {
  if (WiFi.status() != WL_CONNECTED) return;  // WiFi tu ket noi lai (setAutoReconnect)
  if (mqtt.connected()) return;
  if (millis() - lastTry < RECONNECT_MS && lastTry != 0) return;
  lastTry = millis();
  char cid[40];
#ifdef NODE_AUTO
  strlcpy(cid, nodeId, sizeof(cid));  // broker dung client id lam ten node (ACL %c)
  const char *user = nullptr, *pass = nullptr;
#else
  snprintf(cid, sizeof(cid), "%s-%06llx", NODE_ID, ESP.getEfuseMac() & 0xFFFFFF);
  const char *user = NODE_ID, *pass = MQTT_PASS;
#endif
  Serial.printf("[MQTT] ket noi %s ...\n", MQTT_HOST);
  if (mqtt.connect(cid, user, pass, T_STATUS, 1, true, "offline", true)) {
    mqtt.publish(T_STATUS, "online", true);
    mqtt.subscribe(T_CMD, 1);
    mqtt.subscribe(T_CFG, 1);
    mqtt.subscribe(T_PROF, 1);
    Serial.println("[MQTT] OK");
    flushOutbox();
  } else {
    Serial.printf("[MQTT] loi state=%d (4/5 = sai mat khau / khong co quyen)\n", mqtt.state());
  }
}

// ---------------- OLED: 4 trang (trang 4 = mat RoboEyes), nut BTN_PAGE lat trang ----------------
static void pageButtonService() {
  if (pressed(btnPage)) { oledPage = (oledPage + 1) % 4; oledDirty = true; oledNow = true; }
}

static void oledService() {
  static uint32_t lastDraw = 0;
  static bool lastPump = false, lastMqtt = false;
  if (!oledOk) return;
  bool mq = mqtt.connected();
  if (pumpOn != lastPump || mq != lastMqtt) { lastPump = pumpOn; lastMqtt = mq; oledDirty = true; }
  if (oledPage == 3) {  // mat: ve lien tuc (gioi han 20 fps trong thu vien), khong dung oledDirty
    if (!mq || isnan(lastSoilPct)) eyes.setMood(ANGRY);   // mat MQTT / loi cam bien dat
    else if (lastSoilPct < 30) eyes.setMood(TIRED);       // dat kho
    else eyes.setMood(HAPPY);
    eyes.setSweat(pumpOn);                                 // dang tuoi -> do mo hoi
    eyes.update();
    return;
  }
  if ((pumpOn || coolLeftS() > 0) && oledPage == 2) oledDirty = true;  // dem nguoc giay bom / giay nghi
  if (!oledDirty || (!oledNow && millis() - lastDraw < 1000)) return;   // ve toi da 1 lan/giay, tru khi vua bam nut
  oledDirty = false;
  oledNow = false;
  lastDraw = millis();

  static const char* title[] = {"KHONG KHI", "DAT", "TRANG THAI"};
  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(1);
  oled.setCursor(0, 0);
  oled.printf("%s %u/4", title[oledPage], oledPage + 1);
  oled.setCursor(104, 0);
  oled.print(mq ? "OK" : "NO");
  oled.drawLine(0, 10, 127, 10, SSD1306_WHITE);

  if (oledPage == 0) {
    oled.setTextSize(2);
    oled.setCursor(0, 18);
    if (isnan(shT)) oled.print("T: --"); else oled.printf("T: %.1fC", shT);
    oled.setCursor(0, 42);
    if (isnan(shH)) oled.print("H: --"); else oled.printf("H: %.0f%%", shH);
  } else if (oledPage == 1) {
    oled.setTextSize(3);
    oled.setCursor(10, 18);
    if (isnan(lastSoilPct)) oled.print("--"); else oled.printf("%.0f%%", lastSoilPct);
    oled.setTextSize(1);
    oled.setCursor(0, 54);
    oled.printf("raw %d", shSoilRaw);
  } else {
    oled.setCursor(0, 16);
    if (pumpOn) {
      long left = (long)pumpPlannedS - (long)((millis() - pumpStartMs) / 1000);
      oled.printf("BOM: BAT (con %lds)", left < 0 ? 0 : left);
    } else if (coolLeftS() > 0) {
      oled.printf("BOM: TAT (nghi %lus)", (unsigned long)coolLeftS());
    } else {
      oled.print("BOM: TAT");
    }
    oled.setCursor(0, 28);
    oled.printf("%s  MAI:%s", autoMode ? "TU DONG" : "THU CONG", roofOn ? "BAT" : "TAT");
    oled.setCursor(0, 40);
    if (shLux >= 0) oled.printf("Sang:%.0flx ", shLux);
    else if (shLightRaw >= 0) oled.printf("Sang:%d ", shLightRaw);
    else oled.print("Sang:-- ");
    if (isnan(shPh)) oled.print("pH:--"); else oled.printf("pH:%.1f", shPh);
    oled.setCursor(0, 52);
    oled.printf("AI la: %s", aiText);
  }
  oled.display();
}

void setup() {
  // AN TOAN: bom TAT truoc moi thu khac
  pinMode(PIN_PUMP, OUTPUT);
  pumpWrite(false);
  pinMode(PIN_ROOF, OUTPUT);
  digitalWrite(PIN_ROOF, LOW);
  pinMode(PIN_BTN_PUMP, INPUT_PULLUP);
  pinMode(PIN_BTN_ROOF, INPUT_PULLUP);
  pinMode(PIN_BTN_MODE, INPUT_PULLUP);

  Serial.begin(115200);
  delay(200);
  prefs.begin("node", false);
  bootCount = prefs.getUInt("boot", 0) + 1;
  prefs.putUInt("boot", bootCount);
  {  // ho so cay da luu (NVS); hong / chua co -> giu mac dinh trong code
    String c = prefs.getString("crop", "");
    if (c.length()) applyProfile(c.c_str(), prefs.getFloat("dry", -1), prefs.getFloat("wet", -1), prefs.getFloat("hot", -1), prefs.getFloat("cool", -1));
  }
#ifdef NODE_AUTO
  snprintf(nodeId, sizeof(nodeId), "n-%06llx", ESP.getEfuseMac() >> 24 & 0xFFFFFF);  // 3 byte cuoi cua MAC
#endif
  Serial.printf("\n[BOOT] node %s fw %s boot #%u\n", nodeId, FW_VERSION, bootCount);

  esp_task_wdt_init(WDT_S, true);
  esp_task_wdt_add(nullptr);

  const esp_timer_create_args_t ta = {.callback = &pumpTimerCb, .arg = nullptr,
                                      .dispatch_method = ESP_TIMER_TASK, .name = "pump_off"};
  esp_timer_create(&ta, &pumpTimer);

  snprintf(T_TEL, sizeof(T_TEL), "farm/%s/telemetry", nodeId);
  snprintf(T_STATUS, sizeof(T_STATUS), "farm/%s/status", nodeId);
  snprintf(T_EVENT, sizeof(T_EVENT), "farm/%s/event", nodeId);
  snprintf(T_CMD, sizeof(T_CMD), "farm/%s/cmd/pump", nodeId);
  snprintf(T_CFG, sizeof(T_CFG), "farm/%s/cfg", nodeId);
  snprintf(T_PROF, sizeof(T_PROF), "farm/%s/cmd/profile", nodeId);  // nam trong cmd/# de khong phai sua ACL broker

  dht.begin();
  dht11.begin();
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_SOIL, ADC_11db);
  analogSetPinAttenuation(PIN_PH, ADC_11db);
  analogSetPinAttenuation(PIN_LIGHT, ADC_11db);
  Wire.begin(21, 22);
  Wire.setTimeOut(50);  // long day OLED/BH1750 khong treo vong lap (firmware nam ngoai)
  bhOk = lightMeter.begin(BH1750::CONTINUOUS_HIGH_RES_MODE);
  Serial.printf("[BOOT] BH1750 %s\n", bhOk ? "OK (0x23)" : "khong thay -> doc anh sang analog D35");
  pinMode(PIN_BTN_PAGE, INPUT_PULLUP);
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  Serial.printf("[BOOT] OLED %s\n", oledOk ? "OK (0x3C)" : "khong thay");
  if (oledOk) {
    eyes.begin(128, 64, 20);  // 20 fps: moi khung ~25 ms I2C 400 kHz, chi ve khi dang o trang mat
    eyes.setAutoblinker(ON, 3, 2);
    eyes.setIdleMode(ON, 2, 2);
    oled.clearDisplay();
    oled.setTextColor(SSD1306_WHITE);
    oled.setCursor(0, 0);
    oled.printf("SmartFarm %s\nfw %s\nDang khoi dong...", nodeId, FW_VERSION);
    oled.display();
  }
  readSoil();

  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  sntp_set_sync_interval(5 * 60 * 1000);  // lay gio Pi moi 5 phut (mac dinh 1 gio qua lau khi Pi doi gio)
  configTime(0, 0, MQTT_HOST);  // gio UTC tu Pi (chrony); ngay VN tinh +7 trong dayKey()

  mqtt.setServer(MQTT_HOST, 1883);
  mqtt.setCallback(onMqtt);
  mqtt.setKeepAlive(15);      // Pi bao offline sau ~1,5 x 15 s khi mat node
  mqtt.setSocketTimeout(5);   // khong treo lau hon watchdog
  mqtt.setBufferSize(512);
}

static bool firstTel = true;
static wl_status_t lastWifi = WL_IDLE_STATUS;

// Wi-Fi cua Pi (AP brcmfmac) giu ket noi cu cua node khi node reset nhanh; node xin vao lien tuc moi giay
// (AUTH_EXPIRE) lam AP khong bao gio xoa ket noi cu (do 23/11: ket 25 phut). Cach sua: 20 s khong vao duoc
// -> tat Wi-Fi 45 s (AP tu xoa sau ~37 s im lang) roi thu lai. Hen gio tat bom chay doc lap, khong anh huong.
static const uint32_t WIFI_STUCK_MS = 20000, WIFI_OFF_MS = 45000;
static uint32_t wifiDownSince = 0, wifiOffAt = 0;
static bool wifiOff = false;

static void wifiWatch(wl_status_t ws) {
  if (ws == WL_CONNECTED) { wifiDownSince = 0; return; }
  if (wifiOff) {
    if (millis() - wifiOffAt >= WIFI_OFF_MS) {
      Serial.println("[WIFI] bat lai Wi-Fi");
      wifiOff = false;
      WiFi.mode(WIFI_STA);
      WiFi.begin(WIFI_SSID, WIFI_PASS);
      wifiDownSince = millis();
    }
    return;
  }
  if (wifiDownSince == 0) { wifiDownSince = millis(); return; }
  if (millis() - wifiDownSince >= WIFI_STUCK_MS) {
    Serial.println("[WIFI] 20 s khong vao duoc -> tat Wi-Fi 45 s cho Pi xoa ket noi cu");
    WiFi.disconnect(true);
    WiFi.mode(WIFI_OFF);
    wifiOff = true;
    wifiOffAt = millis();
  }
}

void loop() {
  esp_task_wdt_reset();
  pumpService();
  buttonService();
  pageButtonService();
  soilGuard();
  oledService();

  wl_status_t ws = WiFi.status();
  if (ws != lastWifi) {
    Serial.printf("[WIFI] %s (status %d) %s\n", ws == WL_CONNECTED ? "OK" : "mat", (int)ws, ws == WL_CONNECTED ? WiFi.localIP().toString().c_str() : "");
    lastWifi = ws;
  }
  wifiWatch(ws);
  ensureConnected();
  mqtt.loop();

  // Gui ban dau sau 10 s (cho NTP), sau do moi 10 s
  if ((firstTel && millis() > 10000) || (!firstTel && millis() - lastTel >= TELEMETRY_MS)) {
    firstTel = false;
    lastTel = millis();
    sendTelemetry();
    autoService();
  }
  delay(10);
}
