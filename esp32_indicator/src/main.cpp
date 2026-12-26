/*
  SAFEWORK AI - Firmware indikator (ESP32 DevKit)

  Tiga LED (merah, kuning, hijau) dan modul buzzer aktif 3-kaki (active-LOW).
  Pola status: GREEN = LED hijau + 1x beep pendek, YELLOW = LED kuning tanpa bunyi,
  RED = LED merah + beep panjang 3 detik, FAULT = LED kuning berkedip tanpa bunyi.
  Perintah MUTE mematikan bunyi status (LED tetap menyala) sampai UNMUTE; tombol Uji (TEST)
  dan tombol manual (GREEN!/YELLOW!/RED!) selalu berbunyi meski dalam keadaan MUTE.
  Dikendalikan laptop lewat USB Serial, 115200 baud, satu perintah per baris:

      GREEN | YELLOW | RED | OFF | FAULT | TEST | PING | MUTE | UNMUTE
      GREEN! | YELLOW! | RED!   (tombol manual: set lampu + bunyi paksa)

  Balasan ke laptop: READY (saat boot), OK, PONG, ERR.

  Mode aman: bila tidak ada perintah/PING selama LINK_TIMEOUT_MS, lampu kuning berkedip supaya
  lampu hijau yang lama tidak menyesatkan. Perintah valid berikutnya memulihkan sambungan; lampu
  mati sampai laptop mengirim status baru. Perintah FAULT dari laptop (mis. kamera terputus)
  menghasilkan tampilan yang sama (kuning berkedip).

  Pengkabelan (ESP32 DevKit V1):
    GPIO25 -> resistor 220-330 ohm -> anoda LED merah,  katoda ke GND
    GPIO26 -> resistor 220-330 ohm -> anoda LED kuning, katoda ke GND
    GPIO27 -> resistor 220-330 ohm -> anoda LED hijau,  katoda ke GND
    GPIO14 -> pin S modul buzzer active-LOW (VCC ke 3V3, GND ke GND)
*/

#include <Arduino.h>
#include <ctype.h>
#include <string.h>

constexpr uint8_t PIN_RED = 25;
constexpr uint8_t PIN_YELLOW = 26;
constexpr uint8_t PIN_GREEN = 27;
constexpr uint8_t PIN_BUZZER = 14;

constexpr unsigned long LINK_TIMEOUT_MS = 5000;  // tanpa perintah selama ini => mode aman
constexpr unsigned long BLINK_MS = 500;          // kedip kuning pada mode aman
constexpr unsigned long GREEN_BEEP_MS = 200;     // hijau: 1x beep pendek
constexpr unsigned long YELLOW_BEEP_MS = 150;    // kuning: bunyi singkat (khusus tombol manual)
constexpr unsigned long RED_BEEP_MS = 3000;      // merah: beep panjang setelah hasil dikonfirmasi
constexpr unsigned long TEST_BEEP_MS = 250;      // bip singkat saat tombol Uji

enum Mode : uint8_t { MODE_OFF, MODE_GREEN, MODE_YELLOW, MODE_RED, MODE_FAULT };

Mode mode = MODE_OFF;
bool linkLost = false;
bool soundEnabled = true;       // MUTE mematikan bunyi status; TEST selalu berbunyi
unsigned long lastRxMs = 0;

bool buzzerOn = false;
unsigned long buzzerChangedMs = 0;
unsigned long buzzerOnMs = 0;

bool blinkLit = false;          // keadaan kedip lampu kuning pada MODE_FAULT
unsigned long lastBlinkMs = 0;

char lineBuf[24];
uint8_t lineLen = 0;

void setLeds(bool green, bool yellow, bool red) {
  digitalWrite(PIN_GREEN, green ? HIGH : LOW);
  digitalWrite(PIN_YELLOW, yellow ? HIGH : LOW);
  digitalWrite(PIN_RED, red ? HIGH : LOW);
}

void setBuzzer(bool on) {
  digitalWrite(PIN_BUZZER, on ? LOW : HIGH);  // modul active-LOW
  buzzerOn = on;
  buzzerChangedMs = millis();
  if (!on) buzzerOnMs = 0;
}

// Nyalakan buzzer selama `durationMs`, lalu mati otomatis tanpa menahan loop().
// durationMs = 0 membatalkan bunyi.
void startBeep(unsigned long durationMs) {
  if (durationMs == 0) {
    setBuzzer(false);
    return;
  }
  setBuzzer(true);
  buzzerOnMs = durationMs;
}

void updateBuzzer() {
  if (buzzerOn && millis() - buzzerChangedMs >= buzzerOnMs) {
    setBuzzer(false);
  }
}

void showLeds(Mode m) {
  switch (m) {
    case MODE_GREEN:  setLeds(true, false, false); break;
    case MODE_YELLOW: setLeds(false, true, false); break;
    case MODE_RED:    setLeds(false, false, true); break;
    default:          setLeds(false, false, false); break;  // OFF; FAULT dikedipkan di loop()
  }
}

// Perintah yang sama berulang tidak mengulang bunyi (idempoten).
void applyMode(Mode next) {
  if (next == mode) return;
  mode = next;
  showLeds(mode);
  if (soundEnabled && mode == MODE_GREEN) startBeep(GREEN_BEEP_MS);
  else if (soundEnabled && mode == MODE_RED) startBeep(RED_BEEP_MS);
  else startBeep(0);  // kuning, OFF, FAULT tanpa bunyi; MUTE mematikan bunyi hijau/merah
  if (mode == MODE_FAULT) {  // mulai berkedip segera: fase pertama = menyala
    blinkLit = false;
    lastBlinkMs = millis() - BLINK_MS;
  }
}

// Tombol manual cadangan demo (GREEN!/YELLOW!/RED!): set lampu + bunyi paksa sesuai warna,
// tidak terpengaruh MUTE dan tidak idempoten (setiap klik selalu berbunyi), seperti tombol Uji.
void manualMode(Mode next) {
  mode = next;
  showLeds(mode);
  if (next == MODE_GREEN) startBeep(GREEN_BEEP_MS);
  else if (next == MODE_YELLOW) startBeep(YELLOW_BEEP_MS);
  else if (next == MODE_RED) startBeep(RED_BEEP_MS);
  else startBeep(0);
}

// Uji singkat: hijau, kuning, merah + bip singkat, lalu kembali ke keadaan semula (+-1,5 detik).
// Pola ini hanya untuk memastikan LED dan buzzer bekerja; status merah normal berbunyi 3 detik.
void runTest() {
  const Mode previous = mode;
  startBeep(0);
  setLeds(true, false, false);
  delay(400);
  setLeds(false, true, false);
  delay(400);
  setLeds(false, false, true);
  startBeep(TEST_BEEP_MS);
  delay(TEST_BEEP_MS);
  startBeep(0);
  delay(400);
  showLeds(previous);
  lastRxMs = millis();
}

void handleCommand(const char *cmd) {
  lastRxMs = millis();
  if (linkLost) {  // sambungan pulih: lampu mati sampai laptop mengirim status baru
    linkLost = false;
    applyMode(MODE_OFF);
  }
  if (strcmp(cmd, "PING") == 0) {
    Serial.println("PONG");
    return;
  }
  if (strcmp(cmd, "GREEN") == 0) applyMode(MODE_GREEN);
  else if (strcmp(cmd, "YELLOW") == 0) applyMode(MODE_YELLOW);
  else if (strcmp(cmd, "RED") == 0) applyMode(MODE_RED);
  else if (strcmp(cmd, "OFF") == 0) applyMode(MODE_OFF);
  else if (strcmp(cmd, "FAULT") == 0) applyMode(MODE_FAULT);
  else if (strcmp(cmd, "GREEN!") == 0) manualMode(MODE_GREEN);   // tombol manual: bunyi paksa
  else if (strcmp(cmd, "YELLOW!") == 0) manualMode(MODE_YELLOW);
  else if (strcmp(cmd, "RED!") == 0) manualMode(MODE_RED);
  else if (strcmp(cmd, "TEST") == 0) runTest();           // TEST selalu berbunyi, meski MUTE
  else if (strcmp(cmd, "MUTE") == 0) soundEnabled = false;
  else if (strcmp(cmd, "UNMUTE") == 0) soundEnabled = true;
  else {
    Serial.println("ERR");
    return;
  }
  Serial.println("OK");
}

void readSerial() {
  while (Serial.available() > 0) {
    const char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      lineBuf[lineLen] = '\0';
      if (lineLen > 0) {
        for (uint8_t i = 0; i < lineLen; i++) lineBuf[i] = (char)toupper((unsigned char)lineBuf[i]);
        handleCommand(lineBuf);
      }
      lineLen = 0;
    } else if (lineLen < sizeof(lineBuf) - 1) {
      lineBuf[lineLen++] = c;
    } else {
      lineLen = 0;  // baris terlalu panjang: buang
    }
  }
}

void setup() {
  pinMode(PIN_GREEN, OUTPUT);
  pinMode(PIN_YELLOW, OUTPUT);
  pinMode(PIN_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  setLeds(false, false, false);
  setBuzzer(false);
  Serial.begin(115200);
  lastRxMs = millis();
  Serial.println("READY");
}

void loop() {
  readSerial();
  updateBuzzer();

  if (!linkLost && millis() - lastRxMs > LINK_TIMEOUT_MS) {
    linkLost = true;
    applyMode(MODE_FAULT);
  }

  if (mode == MODE_FAULT && millis() - lastBlinkMs >= BLINK_MS) {  // FAULT dari laptop maupun sambungan putus
    lastBlinkMs = millis();
    blinkLit = !blinkLit;
    setLeds(false, blinkLit, false);
  }
}
