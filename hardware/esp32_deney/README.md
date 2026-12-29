# ESP32 deney yazılımı

Arduino IDE'de kart olarak **ESP32 Dev Module** seçilir. Ağ testi için bu
klasörde yerel ve Git tarafından yok sayılan bir `gizli.h` oluşturulur:

```cpp
constexpr char WIFI_ADI[] = "2,4 GHz ağ adı";
constexpr char WIFI_SIFRE[] = "ağ parolası";
constexpr char KONTROL_ANAHTARI[] = "bu deney için rastgele bir anahtar";
```

Dosya olmadan da derlenir ve USB üzerinden paket biçimi doğrulanabilir.
Seri port 115200 baud kullanır. `P` komutu MQTT ve CoAP için ilk ve son
mesajı hex olarak döndürür. Wi-Fi bağlandığında kart adresini `# IP` ile bildirir.
Kart yerel ağda `esp32-o33.local` adını duyurur. Panel bu adı veya son
bilinen adresi kullanır ve kartın salt okunur kimlik yanıtını kontrol eder.

Güvenilen yerel ağda cihazın 8080 numaralı portunu kullanın. Aşağıdaki
`ESPCIHAZI` ve `SUNUCU_IPV4` yerlerine ilgili IPv4 adreslerini yazın.
PowerShell oturumundaki `IOT_DENEY_ANAHTARI` değişkeni cihazla aynı anahtarı içermeli.

```powershell
curl.exe -X POST -H "X-Deney-Anahtari: $env:IOT_DENEY_ANAHTARI" "http://ESPCIHAZI:8080/kosu?protokol=mqtt&hedef=SUNUCU_IPV4&adet=300"
curl.exe -i -H "X-Deney-Anahtari: $env:IOT_DENEY_ANAHTARI" "http://ESPCIHAZI:8080/sonuc"
```

CoAP için `protokol=coap` kullanın. İlk bağlantı testinde her protokolü
10 mesajla deneyin. Kart bir koşuyu tamamladıktan sonra son koşunun
CSV çıktısını verir. Eksik onaylar boş kalır. `X-Deney-Durum` başlığı
tamamlanma durumunu gösterir. Koşu sırasında kart HTTP isteklerini işlemez.
Sonuçları bir sonraki koşuyu başlatmadan önce alın.

MQTT, **TCP 1883** üzerinden QoS 1 kullanır ve PUBACK'i ölçer. CoAP,
**UDP 5683** üzerinden CON POST ve sunucunun aynı pakette taşıdığı
2.04 ACK yanıtını kullanır. 200–300 ms ilk bekleme, üstel geri çekilme ve
en fazla dört yeniden gönderim uygulanır. Birden fazla CoAP isteği açık
kalabilir. İki protokol de aynı 128 bayt JSON'u aynı hedefe 100 ms
aralıkla gönderir.

CSV'deki `onay_us`, kartın ilk gönderiminden onaya kadar geçen süredir.
Teslim oranı, ağ trafiği ve enerji için sunucu ve Uno kayıtları gerekir.
Enerji koşusundan önce ESP32'nin USB bağlantısı çıkarılır ve kart INA219
üzerinden beslenir. Adaptörle beslenen kartın IP adresi yönlendiriciden de
öğrenilebilir.
