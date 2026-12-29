#include <WiFi.h>
#include <WiFiUdp.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <esp_timer.h>
#include <esp_random.h>

#if __has_include("gizli.h")
#include "gizli.h"
#else
constexpr char WIFI_ADI[] = "";
constexpr char WIFI_SIFRE[] = "";
constexpr char KONTROL_ANAHTARI[] = "";
#endif

constexpr uint16_t UST_SINIR = 300;
constexpr size_t YUK_BOYUTU = 128;
constexpr int64_t ARALIK_US = 100000;
constexpr uint16_t MQTT_PORT = 1883;
constexpr uint16_t COAP_PORT = 5683;
constexpr char KONU[] = "s/env/t";
constexpr char CIHAZ_ADI[] = "esp32-o33";

struct Mesaj {
  int64_t gonderim;
  int64_t sonraki;
  int32_t onay;
  uint32_t bekleme;
  uint8_t gonderimSayisi;
};

Mesaj mesajlar[UST_SINIR];
WebServer kontrol(8080);
IPAddress hedef;
IPAddress bildirimAdresi;
uint16_t bildirimPortu;
uint16_t adet;
bool mqttSecildi, sirada, sonucVar;
bool mdnsBasladi;
unsigned long mdnsSonraki;
int64_t baslamaZamani;
int64_t kosuBaslangicUs, kosuBitisUs;
const char *hata;

void yukYaz(uint8_t *tampon, uint16_t sira) {
  char bas[48];
  int n = snprintf(bas, sizeof(bas), "{\"n\":1,\"s\":%u,\"t\":23.4,\"p\":\"", unsigned(sira));
  memcpy(tampon, bas, n);
  memset(tampon + n, 'x', YUK_BOYUTU - n - 2);
  tampon[YUK_BOYUTU - 2] = '"';
  tampon[YUK_BOYUTU - 1] = '}';
}

size_t mqttYaz(uint8_t *paket, uint16_t kimlik) {
  // Kalan uzunluk 139: iki baytlık MQTT varint.
  paket[0] = 0x32;
  paket[1] = 0x8b;
  paket[2] = 1;
  paket[3] = 0;
  paket[4] = sizeof(KONU) - 1;
  memcpy(paket + 5, KONU, sizeof(KONU) - 1);
  paket[12] = kimlik >> 8;
  paket[13] = kimlik;
  yukYaz(paket + 14, kimlik - 1);
  return 14 + YUK_BOYUTU;
}

size_t coapYaz(uint8_t *paket, uint16_t kimlik) {
  // CON POST, iki bayt token ve Uri-Path seçenekleri s/env/t.
  const uint8_t bas[] = {0x42, 2, uint8_t(kimlik >> 8), uint8_t(kimlik),
    uint8_t(kimlik >> 8), uint8_t(kimlik), 0xb1, 's', 3, 'e', 'n', 'v', 1, 't', 0xff};
  memcpy(paket, bas, sizeof(bas));
  yukYaz(paket + sizeof(bas), kimlik - 1);
  return sizeof(bas) + YUK_BOYUTU;
}

bool onayKaydet(uint16_t kimlik) {
  if (!kimlik || kimlik > adet) return false;
  Mesaj &m = mesajlar[kimlik - 1];
  if (!m.gonderimSayisi || m.onay >= 0) return false;
  m.onay = esp_timer_get_time() - m.gonderim;
  return true;
}

const char *mqttKos() {
  WiFiClient istemci;
  if (!istemci.connect(hedef, MQTT_PORT, 20000)) return "mqtt_tcp";
  istemci.setNoDelay(true);
  const uint8_t baglan[] = {0x10, 17, 0, 4, 'M', 'Q', 'T', 'T', 4, 2, 0, 60,
    0, 5, 'e', 's', 'p', '3', '2'};
  const uint8_t kabul[] = {0x20, 2, 0, 0};
  if (istemci.write(baglan, sizeof(baglan)) != sizeof(baglan)) return "mqtt_connect";
  unsigned okunan = 0;
  int64_t son = esp_timer_get_time() + 15000000;
  while (okunan < sizeof(kabul) && istemci.connected() && esp_timer_get_time() < son) {
    int b = istemci.read();
    if (b < 0) {
      delay(1);
    } else if (b != kabul[okunan++]) {
      return "mqtt_connack";
    }
  }
  if (okunan != sizeof(kabul)) return "mqtt_connack_zaman_asimi";

  int64_t bas = esp_timer_get_time();
  son = bas + adet * ARALIK_US + 30000000;
  uint16_t sira = 0, onay = 0;
  uint8_t paket[14 + YUK_BOYUTU], yanit[4];
  size_t yanitBoyu = 0;
  while (onay < adet && esp_timer_get_time() < son) {
    while (istemci.available() > 0) {
      int b = istemci.read();
      if (b < 0) break;
      yanit[yanitBoyu++] = b;
      if (yanitBoyu != sizeof(yanit)) continue;
      yanitBoyu = 0;
      if (yanit[0] != 0x40 || yanit[1] != 2) return "mqtt_puback_bicim";
      onay += onayKaydet((uint16_t(yanit[2]) << 8) | yanit[3]);
    }
    if (onay == adet) break;
    if (!istemci.connected()) return "mqtt_baglanti_kapandi";
    int64_t simdi = esp_timer_get_time();
    if (sira < adet && simdi >= bas + sira * ARALIK_US) {
      size_t boyut = mqttYaz(paket, sira + 1);
      mesajlar[sira].gonderim = esp_timer_get_time();
      if (istemci.write(paket, boyut) != boyut) return "mqtt_publish";
      mesajlar[sira++].gonderimSayisi = 1;
    }
    delay(1);
  }
  return onay == adet ? nullptr : "mqtt_eksik_onay";
}

const char *coapKos() {
  WiFiUDP udp;
  if (!udp.begin(0)) return "coap_udp";
  uint8_t paket[15 + YUK_BOYUTU], yanit[8];
  int64_t bas = esp_timer_get_time();
  uint16_t sira = 0, onay = 0;
  while (onay < adet && esp_timer_get_time() < bas + adet * ARALIK_US + 5000000) {
    int boyut;
    while ((boyut = udp.parsePacket()) > 0) {
      int n = udp.read(yanit, sizeof(yanit));
      if (boyut == 6 && n == 6 && udp.remoteIP() == hedef && udp.remotePort() == COAP_PORT &&
          yanit[0] == 0x62 && yanit[1] == 0x44 && yanit[2] == yanit[4] && yanit[3] == yanit[5]) {
        onay += onayKaydet((uint16_t(yanit[2]) << 8) | yanit[3]);
      }
      while (udp.available() > 0) udp.read();
    }
    int64_t simdi = esp_timer_get_time();
    if (sira < adet && simdi >= bas + sira * ARALIK_US) {
      mesajlar[sira].sonraki = simdi;
      mesajlar[sira].bekleme = 200000 + esp_random() % 100001;
      sira++;
    }
    for (uint16_t i = 0; i < sira; i++) {
      Mesaj &m = mesajlar[i];
      if (m.onay >= 0 || m.gonderimSayisi >= 5 || m.sonraki > simdi) continue;
      size_t n = coapYaz(paket, i + 1);
      int64_t gonderim = esp_timer_get_time();
      if (!m.gonderimSayisi) m.gonderim = gonderim;
      if (!udp.beginPacket(hedef, COAP_PORT) || udp.write(paket, n) != n || !udp.endPacket()) {
        return "coap_gonderim";
      }
      m.gonderimSayisi++;
      m.sonraki = gonderim + m.bekleme;
      m.bekleme *= 2;
    }
    delay(1);
  }
  return onay == adet ? nullptr : "coap_eksik_onay";
}

bool yetki() {
  if (kontrol.header("X-Deney-Anahtari") == KONTROL_ANAHTARI) return true;
  kontrol.send(403, "text/plain", "yetki");
  return false;
}

void kosuIstegi() {
  if (!yetki()) return;
  if (sirada) {
    kontrol.send(409, "text/plain", "kosu zaten bekliyor");
    return;
  }
  IPAddress adres;
  String protokol = kontrol.arg("protokol");
  long sayi = kontrol.hasArg("adet") ? kontrol.arg("adet").toInt() : UST_SINIR;
  if (!(protokol == "mqtt" || protokol == "coap") || sayi < 1 || sayi > UST_SINIR ||
      !adres.fromString(kontrol.arg("hedef")) || adres == IPAddress(0, 0, 0, 0)) {
    kontrol.send(400, "text/plain", "protokol=mqtt|coap, hedef=IPv4, adet=1..300");
    return;
  }
  hedef = adres;
  long port = kontrol.arg("bildirim_portu").toInt();
  bildirimPortu = port > 0 && port <= 65535 ? port : 0;
  bildirimAdresi = kontrol.client().remoteIP();
  adet = sayi;
  mqttSecildi = protokol == "mqtt";
  sonucVar = false;
  sirada = true;
  baslamaZamani = esp_timer_get_time() + 1000000;
  kontrol.send(202, "text/plain", "kosu kabul edildi");
}

void sonucIstegi() {
  if (!yetki()) return;
  if (!sonucVar) {
    kontrol.send(409, "text/plain", "tamamlanmis kosu yok");
    return;
  }
  String csv = "sira,gonderim_sayisi,onay_us\n";
  csv.reserve(40 + adet * 22);
  for (uint16_t i = 0; i < adet; i++) {
    Mesaj &m = mesajlar[i];
    csv += String(i) + ',' + String(m.gonderimSayisi) + ',';
    if (m.onay >= 0) csv += String(m.onay);
    csv += '\n';
  }
  kontrol.sendHeader("X-Deney-Protokol", mqttSecildi ? "MQTT_QOS1" : "COAP_CON_AYARLI");
  kontrol.sendHeader("X-Deney-Durum", hata ? hata : "tamam");
  kontrol.sendHeader("X-Deney-Baslangic-Us", String(static_cast<long long>(kosuBaslangicUs)));
  kontrol.sendHeader("X-Deney-Bitis-Us", String(static_cast<long long>(kosuBitisUs)));
  kontrol.send(200, "text/csv", csv);
}

void saatIstegi() {
  if (yetki()) kontrol.send(200, "text/plain", String(static_cast<long long>(esp_timer_get_time())));
}

void kosuBittiBildir() {
  if (!bildirimPortu) return;
  WiFiUDP udp;
  if (udp.beginPacket(bildirimAdresi, bildirimPortu)) {
    udp.print("O33 BITTI");
    udp.endPacket();
  }
}

void paketOrnegi(bool mqtt, uint16_t kimlik) {
  uint8_t paket[15 + YUK_BOYUTU];
  size_t n = mqtt ? mqttYaz(paket, kimlik) : coapYaz(paket, kimlik);
  Serial.printf("%s %u ", mqtt ? "MQTT" : "COAP", unsigned(kimlik));
  for (size_t i = 0; i < n; i++) Serial.printf("%02x", paket[i]);
  Serial.println();
}

void setup() {
  Serial.begin(115200);
  Serial.println("# HAZIR esp32-deney-1; P=paket ornekleri");
  if (!WIFI_ADI[0] || !KONTROL_ANAHTARI[0]) {
    Serial.println("# WIFI_AYARI_YOK");
    return;
  }
  WiFi.mode(WIFI_STA);
  WiFi.setHostname(CIHAZ_ADI);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_ADI, WIFI_SIFRE);
  while (WiFi.status() != WL_CONNECTED && millis() < 20000) delay(100);
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("# IP ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("# WIFI_BAGLANMADI");
  }
  const char *basliklar[] = {"X-Deney-Anahtari"};
  kontrol.collectHeaders(basliklar, 1);
  kontrol.on("/kosu", HTTP_POST, kosuIstegi);
  kontrol.on("/sonuc", HTTP_GET, sonucIstegi);
  kontrol.on("/saat", HTTP_GET, saatIstegi);
  kontrol.on("/kimlik", HTTP_GET, []() { kontrol.send(200, "text/plain", CIHAZ_ADI); });
  kontrol.begin();
}

void loop() {
  if (Serial.available() && Serial.read() == 'P') {
    for (uint16_t kimlik : {1, 300}) {
      paketOrnegi(true, kimlik);
      paketOrnegi(false, kimlik);
    }
  }
  if (WiFi.status() == WL_CONNECTED) {
    if (!mdnsBasladi && millis() - mdnsSonraki < 0x80000000UL) {
      mdnsBasladi = MDNS.begin(CIHAZ_ADI);
      mdnsSonraki = millis() + 5000;
    }
    kontrol.handleClient();
  }
  if (sirada && esp_timer_get_time() >= baslamaZamani) {
    for (uint16_t i = 0; i < adet; i++) mesajlar[i] = {0, 0, -1, 0, 0};
    kosuBaslangicUs = esp_timer_get_time();
    hata = mqttSecildi ? mqttKos() : coapKos();
    kosuBitisUs = esp_timer_get_time();
    sonucVar = true;
    sirada = false;
    kosuBittiBildir();
  }
  delay(2);
}
