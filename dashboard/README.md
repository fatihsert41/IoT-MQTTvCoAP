# Panel

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m dashboard
```

Tarayıcı kendiliğinden http://localhost:8501 adresini açar. Panel yalnızca bu bilgisayardan erişilebilir ve kurulumdan sonra internet gerektirmez.

| Tuş | Ekran | İçerik |
|---|---|---|
| 1 | Özet | Seçilen paket kaybında gecikme, teslim ve trafik; temsili paket akışı |
| 2 | Deneyler | Beş deney, protokol ve ölçüm seçimi, tekrarlar arası fark, tablo |
| 3 | Karşı karşıya | Seçilen iki ayarın 24 koşuldaki oranı |
| 4 | Hangisi? | Koşul ve önceliğe göre öneri. %5'ten küçük fark eşit sayılır |
| 5 | Simülasyon | Kullanıcının seçtiği koşulda modeli o anda çalıştırır |
| 6 | Devre | Kuş bakışı prototip, şema, bağlantı sırası ve yazdırılabilir A4 rapor |
| 7 | Canlı ESP32 | Gerçek devrede sınıf karşılaştırması ve kayıtlı ölçümler |
| 8 | Yol haritası | İşler, günler ve durumları |
| 9 | Yöntem | Ölçüm tanımları ve modelin sınırları |
| 0 | Canlı Arduino | Arduino Uno ve INA219 ölçümleri |
| F | | Tam ekran |

Ana menüde **Özet**, **Simülasyon**, **Canlı ESP32** ve **Devre** görünür.
Diğer ekranlar **Diğer** menüsünde ve mevcut klavye kısayollarıyla erişilebilir.

`sonuclar/esp32.csv` eklenince ESP32 ekranı kendiliğinden dolar. Panel, sekme görünürken sonuç dosyalarını birkaç saniyede bir kontrol eder. Yazımı süren dosya için son gösterilen veri kalır. Köşedeki **Veri** saati ekrandaki dosyaların son değişim zamanıdır. Biçim [VERI_BICIMI.md](../docs/VERI_BICIMI.md) dosyasında.

### Sınıfta canlı ESP32 karşılaştırması

1. Ölçüm Uno'sunu bilgisayara tak, ESP32'yi INA219 üzerinden adaptörle besle.
   Arduino IDE'nin seri monitörü ve panelin **Canlı Arduino** bağlantısı kapalı olsun.
2. Paneli aç ve **7** ile ESP32 sayfasına geç. Projektörde **F** ile tam ekran açılabilir.
3. ESP32 ile WSL'in aynı yerel deney ağında birbirine eriştiğini pilot koşuyla
   doğrula. ESP32 sayfasında **Yenile** düğmesi kartın adresini yeniden arayıp
   doldurur. Adres bulunamazsa IPv4 adresini elle gir. Uno portunu seç.
   **Devreyi kontrol et** ile Uno USB portunu ve ESP32’nin Wi-Fi yanıtını gör.
   Ardından **5 karşılaştırmayı başlat** düğmesine bas. INA219 ölçümü koşunun başında doğrulanır.

Aynı sunum modu PowerShell'den de açılabilir:

```powershell
.\.venv\Scripts\python.exe -m sunucu.esp32_deney ESP32_IPV4 sunum-kayitlari --sunum --port COM13
```

ESP32'nin o ağdaki IPv4 adresini kullan. `sunum-kayitlari` yeni bir klasör
olmalı. Varsayılan sunum modu %0 netem kaybında **beş MQTT–CoAP çifti** ve her
protokol koşusunda **20 mesaj** çalıştırır. Sunumda gerçek ağ koşullarını
göstermek için gerekiyorsa `--kayip 20` seçilebilir. Koşarken teslim sayısı ve
Uno'nun son saniyedeki ortalama akımı ve gücü görünür. Onay p95 ve enerji
değerleri koşu doğrulanınca eklenir. Aşağıdaki güç grafiği Uno örneklerinden
çizilir ve son koşunun ölçümünü korur. Ham sunum kayıtları yeni klasöre gider.
Kayıtlı 300 mesajlık sonuç dosyası sunum koşuları sırasında kullanılabilir.

**Canlı Arduino** ekranı açıkken Uno USB üzerinden bulunur. Birden çok kart varsa Uno’nun portunu seç. Son 600 satır bellekte tutulur. Görüntüyü dondurmak okumayı sürdürür. **Bağlantıyı bırak** düğmesi portu kapatır. Ekrandan çıkınca, sekme gizlenince veya yoklamalar üç saniye kesilince port bırakılır. Resmî deney kaydı `hardware.enerji kaydet` ile alınır.

**Devre → Raporu aç** üzerinden iki prototipin A4 raporu açılır. Devre henüz kurulmadı.

## Dosyalar

| Dosya | Görevi |
|---|---|
| `veri.py` | Sonuç dosyalarını okur, denetler, özetler ve eşleştirir |
| `sunucu.py` | Yerel sunucu, sonuç sürümü ve canlı deney |
| `arduino.py`, `web/canli.js` | Uno bağlantısı ve Canlı ekranı |
| `web/app.js` | Ekranlar |
| `web/grafik.js` | SVG grafikler |
| `web/devre.json` | Devrenin bağlantı listesi. Çizim ve `testler/test_devre.py` bunu kullanır |
| `web/devre.js` | Devrenin kuş bakışı görünümü ve şeması |
| `web/rapor.html` | Devre çizimlerini ve bağlantı listesini kullanan A4 rapor |
| `web/yol.js` | Yol haritası. İş bitince `durum` burada değişir |
| `web/sahne.js` | Açılıştaki temsili canlandırma. Ölçüm verisi kullanmaz |

**Renkler:** CoAP mavi, MQTT turuncu. Aynı ailenin ayarları ton, kesik çizgi ve işaret biçimiyle ayrılır.

Yazı tipleri (Space Grotesk, Inter, JetBrains Mono, Instrument Serif) SIL Open Font License ile dağıtılır. Lisanslar `web/yazi/` içindedir.
