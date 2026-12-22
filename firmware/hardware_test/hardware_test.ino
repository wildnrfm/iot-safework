// Uji rakitan SAFEWORK AI (tanpa aplikasi). Sesuaikan pin dengan rakitanmu.
const int PIN_MERAH  = 25;
const int PIN_KUNING = 26;
const int PIN_HIJAU  = 27;
const int PIN_BUZZER = 14;   // modul buzzer 3-kaki active-LOW: LOW = bunyi, HIGH = diam

const int LED_PIN[] = {PIN_HIJAU, PIN_KUNING, PIN_MERAH};

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < 3; i++) {
    pinMode(LED_PIN[i], OUTPUT);
    digitalWrite(LED_PIN[i], LOW);
  }
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, HIGH);  // active-LOW: diam saat startup
  Serial.println("Uji rakitan dimulai");
}

void loop() {
  Serial.println("Hijau + buzzer beep pendek 1x");
  digitalWrite(PIN_HIJAU, HIGH);
  digitalWrite(PIN_BUZZER, LOW);     // bunyi
  delay(200);
  digitalWrite(PIN_BUZZER, HIGH);    // diam
  delay(800);
  digitalWrite(PIN_HIJAU, LOW);
  delay(300);

  Serial.println("Kuning tanpa bunyi");
  digitalWrite(PIN_KUNING, HIGH);
  delay(1000);
  digitalWrite(PIN_KUNING, LOW);
  delay(300);

  Serial.println("Merah + buzzer panjang 3 detik");
  digitalWrite(PIN_MERAH, HIGH);
  digitalWrite(PIN_BUZZER, LOW);     // bunyi
  delay(3000);
  digitalWrite(PIN_BUZZER, HIGH);    // diam
  digitalWrite(PIN_MERAH, LOW);
  delay(1500);
}
