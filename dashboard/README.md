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
| 4 | Canlı deney | Kullanıcının seçtiği koşulda simülasyonu o anda çalıştırır |
| 5 | ESP32 | Aynı koşulda simülasyon ve ölçüm, enerji dahil |
| 6 | Yöntem | Ölçüm tanımları ve modelin sınırları |

`sonuclar/esp32.csv` eklenince ESP32 ekranı kendiliğinden dolar. Biçim: [VERI_BICIMI.md](../docs/VERI_BICIMI.md). Ölçülmeyen değerler "Ölçülmedi" görünür.

## Dosyalar

| Dosya | Görevi |
|---|---|
| `veri.py` | Sonuç dosyalarını okur, denetler, özetler ve eşleştirir |
| `sunucu.py` | Yerel sunucu ve canlı deney |
| `web/app.js` | Ekranlar |
| `web/grafik.js` | SVG grafikler |
| `web/sahne.js` | Açılıştaki temsili canlandırma. Ölçüm verisi kullanmaz |

**Renkler:** CoAP mavi, MQTT turuncu. Aynı ailenin ayarları ton, kesik çizgi ve işaret biçimiyle ayrılır.

Yazı tipleri (Space Grotesk, Inter, JetBrains Mono, Instrument Serif) SIL Open Font License ile dağıtılır. Lisanslar `web/yazi/` içindedir.
