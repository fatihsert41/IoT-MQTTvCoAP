# Ortak veri biçimi

Simülasyon ve ESP32 sonuçları aynı sütunları kullanır. Bir satır, bir protokolün bir koşuldaki **tek tekrarıdır**. Dosyalar UTF-8 ve virgülle ayrılmış CSV'dir. Ondalık ayırıcı noktadır.

| Sütun | Birim | Açıklama |
|---|---|---|
| `kaynak` | | `simulasyon` veya `esp32` |
| `deney` | | `kayip`, `rtt`, `boyut`, `aralik`, `zor` |
| `protokol` | | [PLAN.md](PLAN.md) içindeki anahtarlar |
| `veri_bayt` | B | Uygulama verisi |
| `kayip_yuzde` | % | Her yönde ayarlanan paket kaybı |
| `rtt_ms` | ms | Ayarlanan gidiş dönüş süresi |
| `bant_kbps` | kbps | Ayarlanan bant genişliği |
| `aralik_ms` | ms | İki mesaj arası |
| `tekrar` | | 1'den başlar |
| `gonderilen`, `teslim`, `onaylanan` | adet | Onaysız ayarlarda `onaylanan` boş |
| `teslim_p50_ms`, `teslim_p95_ms` | ms | Teslim gecikmesi |
| `islem_p50_ms`, `islem_p95_ms` | ms | İşlem gecikmesi |
| `bayt_mesaj` | B | Teslim edilen mesaj başına trafik |
| `enerji_mj_mesaj` | mJ | Simülasyonda boş |

**Ölçülmeyen değer boş bırakılır.** 0 yazılmaz, tahmin edilmez.
