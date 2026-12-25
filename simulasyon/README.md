# Simülasyon

Altı protokol ayarı aynı ağ koşullarında, olay tabanlı bir modelle çalıştırılır.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m simulasyon.calistir
.\.venv\Scripts\python.exe -m pytest
```

Tam çalıştırma 24 koşul × 6 ayar × 10 tekrar × 1.500 mesaj = **2,16 milyon mesajdır** ve dört işlemciyle yaklaşık 15 saniye sürer. Aynı kod her seferinde aynı sonucu üretir.

| Dosya | Görevi |
|---|---|
| `paketler.py` | MQTT ve CoAP mesajlarını bayt bayt kurar |
| `ag.py` | Olay sırası, bant genişliği, gecikme ve kayıp |
| `tcp.py` | Sıralı teslim, ACK, yeniden gönderme, tıkanıklık penceresi |
| `protokoller.py` | Altı ayarın mesaj akışı |
| `calistir.py` | Deneyleri çalıştırıp `sonuclar/` klasörüne yazar |

## İlk sonuçlar

128 B veri, 40 ms RTT, 250 kbps, saniyede 10 mesaj. On tekrarın medyanı; teslim oranı bütün mesajlar üzerinden:

| Ayar | Bayt/mesaj, %0 kayıp | İşlem p95, %0 | Teslim, %20 kayıp | İşlem p95, %20 (en düşük - en yüksek) |
|---|---:|---:|---:|---:|
| CoAP NON | 171 | 32 ms | %79,9 | 32 ms (32 - 33) |
| CoAP CON ayarlı | 205 | 56 ms | %99,96 | 918 ms (889 - 933) |
| CoAP CON RFC | 205 | 56 ms | %99,95 | 8.654 ms (8.424 - 11.283) |
| MQTT QoS 0 | 220 | 32 ms | %100 | 7.228 ms (2.350 - 18.922) |
| MQTT QoS 1 | 266 | 56 ms | %100 | 1.911 ms (1.455 - 9.513) |
| MQTT QoS 2 | 354 | 103 ms | %100 | 3.430 ms (2.443 - 22.729) |

- **Tek kazanan yok.** %5 kayıpta MQTT QoS 1'in p95 değeri (255 ms) ayarlı CoAP CON'dan (302 ms) düşük. %10 ve üstünde saniyede 10 mesajla sıralama tersine dönüyor.
- %10 kayıpta mesaj aralığı 500 ms ve üstüne çıkınca MQTT QoS 1 yeniden öne geçiyor (254 ms, CoAP 335 ms).
- Yüksek kayıpta MQTT tekrarları arasında büyük fark var. Üst üste kayıplar TCP'nin bekleme süresini katlıyor ve arkadaki mesajlar da bekliyor.

## Modelin sınırları

- Kayıplar birbirinden bağımsızdır. Gerçek kablosuz ağda kayıplar gruplaşabilir.
- Her yönün k'ıncı paketi bütün ayarlarda aynı kaderi yaşar. Ayarlar farklı sayıda paket gönderdiği için eşleşme kısmidir.
- TCP bağlantısı deneyden önce kayıpsız kurulur, baytları sonuca eklenir. SACK, gecikmeli ACK ve TCP seçenekleri yoktur; bunlar MQTT sonuçlarını değiştirebilir.
- CoAP CON aynı anda birden çok açık istek gönderebilir. RFC 7252'nin varsayılan `NSTART = 1` sınırı uygulanmaz. Bu, yüksek kayıpta CoAP lehinedir.
- İşlem gecikmesi yalnızca onaylanan mesajlardan hesaplanır. Kaybolanlar teslim oranında görünür.
- Şifreleme (TLS, DTLS) ve enerji modellenmez.
