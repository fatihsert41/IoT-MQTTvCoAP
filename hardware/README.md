# Enerji ölçümü

ESP32'nin harcadığı enerjiyi INA219 ölçer, Uno toplar, bilgisayar kaydeder.

| Dosya | Görevi |
|---|---|
| `uno_enerji/uno_enerji.ino` | INA219'un her yeni ölçümünü okur, gerilim × akım × süreyi kartta toplar, 100 ms'de bir satır gönderir |
| `enerji.py` | Satırları CSV'ye yazar, özetler ve bilinen dirençle doğrular |

## Bağlantı

Kabloları enerji kesikken bağla. İki devrede de INA219: VCC → Uno 5V, GND → Uno GND, SDA → A4, SCL → A5. Uno'nun GND'si 5V kaynağın eksisiyle ortaktır.

- **Doğrulama:** 5V kaynak (+) → VIN+, VIN− → 330 Ω → GND
- **ESP32:** 5V kaynak (+) → VIN+, VIN− → ESP32 5V/VIN, ESP32 GND → ortak GND. ESP32'nin USB'si takılı olmaz.

Kuş bakışı çizim ve bağlantı sırası panelin **Devre** ekranında. **Raporu aç** düğmesi A4 kurulum raporunu açar, basılmış hali: [devre-raporu.pdf](../docs/devre-raporu.pdf). Devre henüz kurulmadı. Pinleri kartın üstündeki yazıya göre bağla.

Uno'yu USB ile taktığında panelin **Canlı Arduino** ekranından gelen satırları görebilirsin. Arduino IDE ile yüklemeden veya aşağıdaki komutları çalıştırmadan önce **Bağlantıyı bırak** düğmesine bas. Panelin CSV çıktısı önizleme içindir. Resmî deney kaydını `hardware.enerji kaydet` alır.

![330 Ω denemesi](../docs/devre-330ohm.png)

![ESP32 ölçümü](../docs/devre-esp32.png)

## Doğrulama

`uno_enerji.ino` yüklendikten sonra, `IoT-MQTTvCoAP` klasöründe:

1. Direnci multimetreyle ölç.
2. 5V kaynak açık, direnç VIN−'den **ayrıyken** sıfır kaymasını kaydet:

```powershell
.\.venv\Scripts\python.exe -m hardware.enerji kaydet --cikti hardware/kayitlar/sifir.csv
```

3. Enerjiyi kes, direnci bağla, enerjiyi ver. `330` yerine ölçtüğün değeri yaz:

```powershell
.\.venv\Scripts\python.exe -m hardware.enerji dogrula --direnc 330 --sifir hardware/kayitlar/sifir.csv
```

Ölçülen akım, gerilim / direnç hesabından en çok %5 saparsa deneme geçer. **Bu deneme gerçek devrede henüz yapılmadı.**

## Bilinmesi gerekenler

- Gerilim VIN− tarafında ölçülür. Sonuç, sensördeki kayıp hariç yükün aldığı enerjidir.
- Sıfır kayması yalnızca doğrulamada çıkarılır. `kaydet` çıktısı hamdır.
- Sensör bağlantısı koparsa, akım sınırı aşılırsa veya satır kaybolursa kayıt durur. Yarım dosya `.eksik` adıyla kalır.
- `bilgisayar_s` sütunu, satırın bilgisayara ulaştığı andır. Enerji kaydını gönderim koşusuyla eşlemek içindir.
