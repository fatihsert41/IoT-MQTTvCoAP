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
| 5 | Canlı deney | Kullanıcının seçtiği koşulda simülasyonu o anda çalıştırır |
| 6 | Devre | Kuş bakışı prototip, şema, bağlantı sırası ve yazdırılabilir A4 rapor |
| 7 | ESP32 | Aynı koşulda simülasyon ve ölçüm, enerji dahil |
| 8 | Yol haritası | İşler, günler ve durumları |
| 9 | Yöntem | Ölçüm tanımları ve modelin sınırları |
| 0 | Canlı Arduino | Arduino Uno ve INA219 ölçümleri |
| F | | Tam ekran |

`sonuclar/esp32.csv` eklenince ESP32 ekranı kendiliğinden dolar. Panel, sekme görünürken sonuç dosyalarını birkaç saniyede bir kontrol eder. Yazımı süren dosya için son gösterilen veri kalır. Köşedeki **Veri** saati ekrandaki dosyaların son değişim zamanıdır. Biçim [VERI_BICIMI.md](../docs/VERI_BICIMI.md) dosyasında.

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
