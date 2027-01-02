// INA219 ile ESP32'nin gerilimini ve akımını ölçer, enerjiyi kartta toplar.
// Yaklaşık 100 ms'de bir satır gönderir:
//   sira,sure_us,gerilim_mV,akim_uA,en_yuksek_uA,enerji_nJ,ornek
// Gerilim VIN- ile GND arasında ölçülür, yani enerji yükün aldığı enerjidir.
#include <Wire.h>

const byte ADRES = 0x40;
const unsigned int AYAR = 0x399F;  // 32 V, ±320 mV, 12 bit, gerilim ve akım sürekli
const unsigned long PENCERE_US = 100000;
const unsigned long EN_UZUN_BOSLUK_US = 20000;
const int DOYUM = 31990;  // ±320 mV sınırı
// Bu INA219 modülünde 3,30–5,04 V arasında ölçülen sabit sapma.
const int GERILIM_DUZELTME_MV = 622;

unsigned long sira, onceki, sure;
long gerilimTop, akimTop;
long long enerjiTop;
int enYuksek;
unsigned int ornek;

bool oku(byte yazmac, unsigned int &deger) {
  Wire.beginTransmission(ADRES);
  Wire.write(yazmac);
  if (Wire.endTransmission(false) || Wire.requestFrom(ADRES, (byte)2) != 2) return false;
  deger = (unsigned int)Wire.read() << 8;
  deger |= Wire.read();
  return true;
}

bool kur() {
  Wire.beginTransmission(ADRES);
  Wire.write(0);
  Wire.write(highByte(AYAR));
  Wire.write(lowByte(AYAR));
  unsigned int geri;
  return Wire.endTransmission() == 0 && oku(0, geri) && geri == AYAR;
}

void sifirla() {
  sure = 0;
  gerilimTop = akimTop = 0;
  enerjiTop = 0;
  enYuksek = -32768;
  ornek = 0;
}

// Hatalı ölçüm sessizce sürmez: bildirir ve kart sıfırlanana kadar durur.
void dur(const __FlashStringHelper *neden) {
  Serial.print(F("# HATA "));
  Serial.println(neden);
  while (true) {}
}

void setup() {
  Serial.begin(115200);
  Wire.begin();
  Wire.setClock(400000);
  Wire.setWireTimeout(5000, true);
  if (!kur()) dur(F("INA219 bulunamadi"));
  delay(5);
  Serial.println(F("# HAZIR enerji-1"));
  sifirla();
  onceki = micros();
}

void loop() {
  unsigned int v, s, bos;
  if (!oku(2, v)) dur(F("I2C"));
  if (!(v & 2)) {  // yeni ölçüm hazır değil
    if (micros() - onceki > EN_UZUN_BOSLUK_US) dur(F("olcum boslugu"));
    return;
  }
  if (!oku(1, s) || !oku(3, bos)) dur(F("I2C"));  // 3'ü okumak hazır bitini temizler
  unsigned long simdi = micros(), dt = simdi - onceki;
  onceki = simdi;
  if (dt > EN_UZUN_BOSLUK_US) dur(F("olcum boslugu"));

  int akim = (int)s;           // 10 uV / 0,1 ohm = 0,1 mA
  int gerilim_mV = (v >> 3) * 4 + GERILIM_DUZELTME_MV;
  if (akim > DOYUM || akim < -DOYUM) dur(F("akim siniri asildi"));
  gerilimTop += gerilim_mV;
  akimTop += akim;
  if (akim > enYuksek) enYuksek = akim;
  enerjiTop += (long long)((long)akim * gerilim_mV) * (long)dt;  // birim 0,1 pJ
  sure += dt;
  ornek++;
  if (sure < PENCERE_US) return;

  Serial.print(sira++);
  Serial.print(',');
  Serial.print(sure);
  Serial.print(',');
  Serial.print(gerilimTop / (long)ornek);
  Serial.print(',');
  Serial.print(akimTop * 100 / (long)ornek);
  Serial.print(',');
  Serial.print(enYuksek * 100L);
  Serial.print(',');
  Serial.print((long)(enerjiTop / 10000));
  Serial.print(',');
  Serial.println(ornek);
  sifirla();
}
