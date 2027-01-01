# MQTT ve CoAP karşılaştırması

Aynı 128 baytlık sensör verisini MQTT ve CoAP ile gönderip teslim oranını, onay gecikmesini, ağ trafiğini ve enerji tüketimini karşılaştıran IoT projesi. SENG 423, Grup 20, O33.

## Dashboard

![Dashboard Özet ekranı, yüzde 20 paket kaybında simülasyon sonuçları](docs/dashboard.png)

**Özet** kayıtlı simülasyon sonuçlarını gösterir. **Simülasyon** paket kaybı, gecikme, bant genişliği, veri boyutu ve gönderim aralığıyla yeni model koşuları çalıştırır. **Canlı ESP32** donanım provasını yönetir ve kayıtlı gerçek ölçümleri açar. **Devre** bağlantıları adım adım gösterir.

## Fiziksel düzenek

![Breadboard üzerindeki ESP32 ve INA219 ile USB üzerinden bağlı Arduino Uno](docs/devre-fotografi.jpg)

Adaptör ESP32’yi INA219 üzerinden besler. Arduino Uno sensörün akım ve gerilim ölçümlerini USB üzerinden bilgisayara aktarır. ESP32, Wi-Fi üzerinden MQTT için Mosquitto’ya, CoAP için aiocoap sunucusuna mesaj gönderir. Panel anlık gücü mW, teslim edilen mesaj başına enerjiyi mJ/mesaj olarak gösterir. [Bağlantı şeması](docs/devre-esp32.png) ve [devre raporu](docs/devre-raporu.pdf) montajı ayrıntılandırır.

## Deneyler

- **Simülasyon:** Altı protokol ayarı, 24 ağ koşulu, koşul ve ayar başına 10 tekrar. [Sonuçlar](sonuclar/simulasyon.csv)
- **ESP32:** MQTT QoS 1 ve ayarlı CoAP CON, %0 ve %20 paket kaybı, koşul başına 5 tekrar ve her koşuda 300 mesaj. [Ölçümler](sonuclar/esp32.csv)
- **Kayıtlı %20 koşulunda** onay p95 medyanı MQTT için yaklaşık 6.020 ms, CoAP için 931 ms. Enerji medyanı sırasıyla 89,16 ve 64,85 mJ/mesaj. %0 koşulunda enerji değerleri birbirine yakındı. Bu sonuçlar uygulanan ağ ayarlarına ve ölçüm düzeneğine aittir.

## Yerel çalıştırma

Windows PowerShell’de, depo kökünde ve Python 3.12 ile:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m dashboard
```

Panel adresi [localhost:8501](http://localhost:8501). Simülasyon ve kayıtlı ölçümler için devre bağlamak gerekmez. Canlı deney kurulumu için [ESP32 yazılımı](hardware/esp32_deney/README.md), [enerji ölçümü](hardware/README.md) ve [WSL sunucuları](sunucu/README.md) belgelerini izle.

[Deney planı](docs/PLAN.md) · [Veri biçimi](docs/VERI_BICIMI.md) · [Dashboard](dashboard/README.md)
