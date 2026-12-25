# Deney planı

## Sorular

1. Paket kaybı arttıkça hangi protokolün gecikmesi ve teslim oranı daha çok bozuluyor?
2. Teslim edilen her mesaj için ağda kaç bayt harcanıyor?
3. Veri boyutu, ağ gecikmesi ve gönderim sıklığı sonucu nasıl değiştiriyor?
4. Simülasyondaki sıralama ESP32 ile gerçek ağda da korunuyor mu?

## Karşılaştırılan ayarlar

| Anahtar | Taşıma | Davranış |
|---|---|---|
| `COAP_NON` | UDP | Onaysız, tekrar göndermez |
| `COAP_CON_AYARLI` | UDP | Onaylı. İlk bekleme `max(200 ms, 3 × RTT)` |
| `COAP_CON_RFC` | UDP | Onaylı. RFC 7252 varsayılanı, ilk bekleme 2 s |
| `MQTT_QOS0` | TCP | Uygulama onayı yok |
| `MQTT_QOS1` | TCP | PUBLISH, PUBACK |
| `MQTT_QOS2` | TCP | PUBLISH, PUBREC, PUBREL, PUBCOMP |

## Ölçüm tanımları

| Ölçüm | Tanım |
|---|---|
| Teslim oranı | Sunucuya en az bir kez ulaşan mesajların payı |
| Onay oranı | Göndericinin son onayı aldığı mesajların payı. `COAP_NON` ve `MQTT_QOS0` için yok |
| Teslim gecikmesi | Gönderimden sunucudaki uygulamanın mesajı almasına kadar. Altı ayar için de aynı tanım |
| İşlem gecikmesi | Onaylı ayarlarda son onaya, onaysızlarda teslime kadar |
| Bayt / mesaj | IP, TCP/UDP ve protokol başlıkları, onaylar, tekrarlar ve kaybolan paketler dahil toplam trafiğin teslim edilen mesaj sayısına oranı |
| Enerji / mesaj | ESP32'nin deney boyunca harcadığı enerjinin teslim edilen mesaj sayısına oranı |

## Simülasyon koşulları

Temel koşul: 128 B veri, 40 ms RTT, 250 kbps, saniyede 10 mesaj.

| Deney | Değişen | Değerler | Sabit kayıp |
|---|---|---|---|
| `kayip` | Paket kaybı | %0, 2, 5, 10, 15, 20, 25 | |
| `rtt` | RTT | 10, 25, 50, 100, 200 ms | %5 |
| `boyut` | Veri | 32, 64, 128, 256, 512, 1024 B | %5 |
| `aralik` | Gönderim aralığı | 50, 100, 200, 500, 1000 ms | %10 |
| `zor` | Kötü bağlantı | 80 ms RTT, 125 kbps | %10 |

Her koşul 10 farklı başlangıç değeriyle, tekrar başına 1.500 mesajla çalıştırılır. Tablolarda tekrarların **medyanı ile en düşük ve en yüksek değeri** verilir. Yüksek kayıpta tek bir uzun TCP beklemesi ortalamayı tek başına değiştirebildiği için ortalama kullanılmaz. Teslim oranı ise bütün tekrarlardaki toplam teslimin toplam gönderime bölümüdür; medyan birkaç kayıp mesajı gizleyebilir.

## ESP32 deneyi

İlk hedef `MQTT_QOS1` ve `COAP_CON_AYARLI`, %0 ve %20 kayıp, 5 tekrar, tekrar başına 300 mesaj. Protokol sırası tekrarlar arasında değiştirilir.

- ESP32'yi ayrı bir 5V kaynak INA219 üzerinden besler. Ölçüm sırasında ESP32'nin USB'si takılı olmaz.
- Uno yalnızca INA219'u okur.
- Bilgisayarda Mosquitto ve aiocoap çalışır. Gecikme ve kaybı Linux `netem` ekler.
- Simülasyon ile ölçüm arasında fark beklenir. Gerçek TCP zamanlayıcıları ve Wi-Fi tekrarları modelden farklıdır.
