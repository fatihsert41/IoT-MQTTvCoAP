# Sunucu tarafı

Mosquitto ve aiocoap mesajları alır, `netem` gecikme, bant genişliği ve kaybı ekler, tcpdump trafiği kaydeder. Hepsi WSL Ubuntu içinde çalışır.

| Dosya | Görevi |
|---|---|
| `olcum.py` | Bir koşuyu yönetir: ağ koşulu, sunucular, varış kaydı, trafik sayımı |
| `ag.sh` | `netem` koşulunu iki yönde kurar ve kaldırır |
| `coap_sunucu.py` | CoAP isteklerini yanıtlar ve kaydeder |
| `mosquitto.conf` | MQTT ayarı |
| `gonderici.py` | ESP32 olmadan deneme gönderimi |
| `dene.py` | Dört koşuluk deneme |

## Kurulum

Ubuntu içinde:

```bash
sudo apt install mosquitto mosquitto-clients tcpdump python3-venv
sudo systemctl disable --now mosquitto
python3 -m venv ~/iot-venv && ~/iot-venv/bin/pip install aiocoap numpy
```

## Deneme

Ubuntu içinde, repo klasöründe:

```bash
sudo ~/iot-venv/bin/python -m sunucu.dene --mesaj 400
```

Her koşu kendi yalıtılmış ağındadır; bilgisayarın ağına dokunmaz. 26 Aralık 2026 sonucu, 128 B veri, 40 ms RTT, 250 kbps, 100 ms aralık, **tek tekrar**:

| Ayar | Kayıp | Teslim | Onay | İşlem p95 | Bayt/mesaj | netem'in düşürdüğü |
|---|---|---:|---:|---:|---:|---|
| MQTT QoS 1 | %0 | 400/400 | 400 | 51 ms | 303 | 0 / 1.210 |
| CoAP CON ayarlı | %0 | 400/400 | 400 | 51 ms | 205 | 0 / 800 |
| MQTT QoS 1 | %20 | 400/400 | 400 | 6.890 ms | 333 | 217 / 1.152 = %18,8 |
| CoAP CON ayarlı | %20 | 400/400 | 397 | 1.572 ms | 322 | 257 / 1.156 = %22,2 |

Kayıplı iki koşunun toplamında kayıp **%20,5**. Bu tablo yalnızca sunucu tarafının çalıştığını gösterir. Linux'un TCP'si kullanıldı, ESP32 ölçümü değildir ve tek tekrarın p95 değeri çok oynaktır.

## Ölçüm yöntemi

- Trafik **netem'den önce** sayılır, düşürülen paketler de sayıma girer. Sayılan paket netem'in sayaçlarıyla tutmazsa koşu hata verir.
- Bayt, IP paketinin tam boyudur. MQTT'de bağlantı kurma ve kapatma da sayılır.
- Gerçek TCP başlığında zaman damgası gibi seçenekler olabilir. Kayıpsız MQTT'nin simülasyondaki 266 bayttan yüksek çıkmasının başlıca nedeni budur.
- netem'de düşen paket bant genişliğini kullanmaz, simülasyonda kullanır. Simülasyondaki ±4 ms'lik gecikme oynaması da eklenmez.
- ESP32 ile sunucu arasındaki Wi-Fi kaybı ve radyo tekrarları burada görünmez.
- Yalnızca IPv4 desteklenir.

## Açık konu: ESP32'nin WSL'e ulaşması

WSL varsayılan ayarda yerel ağdan erişime kapalıdır. `.wslconfig` ile `networkingMode=mirrored` 26 Aralık'ta iki kez denendi, `0x8007054f` hatasıyla açılmadı ve geri alındı.

Windows'ta TCP aktarıcısı (`netsh portproxy`) çözüm **değildir**: ESP32'nin TCP bağlantısı Windows'ta biter, kayıp ESP32'ye hiç ulaşmaz ve MQTT ölçümü geçersiz olur.

## Fiziksel deney kaydı

Windows'tan, repo klasöründe, yansıtılmış ağ WSL'de başladıktan ve geçerli
port erişimi doğrulandıktan sonra:

```powershell
.\.venv\Scripts\python.exe -m sunucu.esp32_deney ESP32_IPV4 HAM_KLASOR --pilot --adet 5
.\.venv\Scripts\python.exe -m sunucu.esp32_deney ESP32_IPV4 YENI_HAM_KLASOR --port COM13
```

Pilot USB ile beslenen ESP32'yle yapılabilir. Asıl koşuda yalnızca Uno USB'ye
bağlı kalır. ESP32, INA219 üzerinden ayrı 5 V kaynaktan beslenir. Varsayılan
koşu 300 mesaj, %0 ve %20 kayıp, koşul başına beş tekrardır.

Linux süreci Mosquitto, aiocoap, tcpdump ve netem'i başlatıp her koşudan sonra
kapatır. Ölçüm, ESP32'nin başlangıç ve bitiş zaman damgalarını Uno kaydıyla
eşleştirir. Her koşudan önce 10 saniyelik boşta güç ayrı kaydedilir. Mesaj
başına enerji aktif koşunun toplam enerjisinin benzersiz teslim sayısına
bölümüdür. Tüm koşular tamamlandığında ortak sonuç tablosu
`sonuclar/esp32.csv` olarak yazılır. Hatalı girişimler de ham klasörde kalır.
