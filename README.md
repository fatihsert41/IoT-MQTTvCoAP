# IoT: MQTT ve CoAP karşılaştırması

Aynı sensör verisi MQTT ve CoAP ile gönderildiğinde gecikme, teslim oranı, ağ trafiği ve enerji nasıl değişiyor? Bu soruyu önce simülasyonda, sonra ESP32 ile gerçek ağda inceliyoruz. Sonuçlar tek bir panelde yan yana gösteriliyor.

SENG 423 Nesnelerin İnterneti, 2026-2027 Güz. Grup 20, konu O33.

## Bölümler

| Bölüm | İçerik | Durum |
|---|---|---|
| [`simulasyon/`](simulasyon/README.md) | Altı protokol ayarı için olay tabanlı ağ simülasyonu | Hazır |
| [`dashboard/`](dashboard/README.md) | Simülasyon ve ESP32 karşılaştırması, canlı Uno ekranı ve A4 devre raporu | Panel hazır, gerçek devre ve ESP32 verisi bekleniyor |
| [`hardware/`](hardware/README.md) | Uno ve INA219 ile enerji ölçümü, ESP32 göndericisi | Enerji yazılımı hazır, devrede denenmedi. ESP32 sırada |
| [`sunucu/`](sunucu/README.md) | Mosquitto, aiocoap, paket kaybı ve kayıt | Bilgisayardan denendi. ESP32 erişimi açık konu |

Deney tasarımı ve ölçüm tanımları: [docs/PLAN.md](docs/PLAN.md) · Ortak dosya biçimi: [docs/VERI_BICIMI.md](docs/VERI_BICIMI.md)
