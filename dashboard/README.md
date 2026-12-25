# Panel

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

| Ekran | İçerik |
|---|---|
| Özet | Seçilen paket kaybında gecikme, teslim ve trafik |
| Simülasyon | Beş deney, protokol ve ölçüm seçimi, tekrarlar arası fark |
| Simülasyon ve ESP32 | Aynı koşulda iki kaynak ve aradaki fark |
| Enerji | ESP32'nin teslim edilen mesaj başına enerjisi |
| Yöntem | Ölçüm tanımları ve modelin sınırları |

Panel `sonuclar/simulasyon.csv` dosyasını okur. `sonuclar/esp32.csv` eklenince ESP32 ve enerji ekranları kendiliğinden dolar. Biçim: [VERI_BICIMI.md](../docs/VERI_BICIMI.md). Ölçülmeyen değerler "Ölçülmedi" görünür. Kurulumdan sonra internet gerekmez.
