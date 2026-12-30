"""Windows'tan gerçek ESP32, Uno ve WSL koşularını yönetir."""

import argparse
import csv
import io
import json
import re
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from statistics import median, quantiles

import serial

from hardware.enerji import SUTUNLAR, satirlar
from .esp32_http import ESP32_HTTP
from .olcum import varislar

ARALIK_MS = 100
SONUCLAR = Path("sonuclar")
CANLI_YOL = SONUCLAR / "esp32_canli.json"


def csv_yaz(yol, alanlar, satirlar_):
    gecici = yol.with_suffix(yol.suffix + ".tmp")
    with gecici.open("w", newline="", encoding="utf-8") as f:
        yazici = csv.DictWriter(f, fieldnames=alanlar)
        yazici.writeheader()
        yazici.writerows(satirlar_)
    gecici.replace(yol)


def json_yaz(yol, veri):
    yol.write_text(json.dumps(veri, indent=2, ensure_ascii=False), encoding="utf-8")


def onay_istatistikleri(onay):
    if not onay:
        return "", ""
    p95 = quantiles(onay, n=20, method="inclusive")[-1] if len(onay) > 1 else onay[0]
    return round(median(onay), 3), round(p95, 3)


class SunumKaydi:
    """Panelin okuyacağı anlık durum, resmi sonuç tablosundan ayrı tutulur."""

    def __init__(self, a, yol=CANLI_YOL):
        self.yol = yol
        self.veri = dict(durum="hazirlaniyor", adet=a.adet, tekrar=a.tekrar,
                         kayip_yuzde=a.kayip, kosu=None, sonuc=[], grafikler={})
        self.guncelle()

    def guncelle(self, **alanlar):
        self.veri.update(alanlar, zaman_ms=time.time_ns() // 1_000_000)
        gecici = self.yol.with_suffix(".json.tmp")
        json_yaz(gecici, self.veri)
        for _ in range(4):
            try:
                gecici.replace(self.yol)
                return
            except PermissionError:
                time.sleep(.03)
        gecici.replace(self.yol)

    def baslat(self, protokol, tekrar, deneme):
        kosu = dict(protokol=protokol, tekrar=tekrar, deneme=deneme, teslim=0,
                    guc_mw=None, akim_ma=None, gecen_s=None)
        self.guncelle(durum="hazirlaniyor", kosu=kosu, grafik=None)

    def tamamla(self, sonuc):
        grafik = self.veri["grafik"]
        if grafik:
            self.veri["grafikler"][grafik["protokol"]] = grafik
        self.guncelle(durum="dogrulaniyor", kosu=None, grafik=None, sonuc=sonuc)

    def olcum(self, klasor, uno, bas):
        kosu = self.veri["kosu"]
        simdi = time.monotonic()
        try:
            teslim = len(varislar(klasor / f"{kosu['protokol']}.tsv"))
        except (ValueError, OSError):
            teslim = kosu["teslim"]
        satirlar_ = [r for r in uno.satirlar[-15:] if r["bilgisayar_s"] > max(bas, simdi - 1)]
        sure = sum(r["sure_us"] for r in satirlar_)
        kosu.update(teslim=teslim, gecen_s=round(simdi - bas, 1),
                    guc_mw=round(sum(r["enerji_nJ"] for r in satirlar_) / sure, 1) if sure else None,
                    akim_ma=round(sum(r["akim_uA"] * r["sure_us"] for r in satirlar_) / sure / 1000, 1)
                    if sure else None)
        if satirlar_:
            self.grafik(uno.satirlar, bas, simdi)
        self.guncelle(durum="olculuyor")

    def grafik(self, satirlar_, bas, son):
        kosu = self.veri["kosu"]
        if not kosu:
            return
        p = [[round(r["bilgisayar_s"] - bas, 2), round(r["enerji_nJ"] / r["sure_us"], 1)]
             for r in satirlar_ if bas <= r["bilgisayar_s"] <= son and r["sure_us"] > 0]
        if p:
            self.veri["grafik"] = {"protokol": kosu["protokol"], "tekrar": kosu["tekrar"],
                                   "bas_s": max(0, p[-1][0] - 30),
                                   "noktalar": p[-320:]}


def wsl(*komut, yonetici=False):
    temel = ["wsl", "-d", "Ubuntu"]
    if yonetici:
        temel += ["-u", "root"]
    return temel + ["--exec", *komut]


def wsl_yol(yol):
    return subprocess.check_output(
        wsl("wslpath", "-a", str(yol.resolve())), text=True, encoding="utf-8"
    ).strip()


class UnoKaydi:
    def __init__(self, port):
        self.port = port
        self.satirlar = []
        self.hazir = threading.Event()
        self.dur = threading.Event()
        self.hata = None

    def _oku(self):
        try:
            with serial.Serial(self.port, 115200, timeout=4) as seri:
                # CH340 bazı açılışlarda DTR seviyesini korur.
                seri.dtr = False
                time.sleep(.15)
                seri.reset_input_buffer()
                seri.dtr = True
                for satir in satirlar(seri, 7200, saat=time.monotonic):
                    self.satirlar.append(satir)
                    self.hazir.set()
                    if self.dur.is_set():
                        break
        except (RuntimeError, ValueError, OSError) as hata:
            self.hata = hata
            self.hazir.set()

    def __enter__(self):
        self.isparcasi = threading.Thread(target=self._oku, daemon=True)
        self.isparcasi.start()
        if not self.hazir.wait(12):
            self.dur.set()
            raise RuntimeError("Uno başlangıç satırı alınamadı")
        self.kontrol()
        return self

    def __exit__(self, *_):
        self.dur.set()
        self.isparcasi.join(6)

    def kontrol(self):
        if self.hata is not None:
            raise RuntimeError(f"Uno kaydı kesildi: {self.hata}")


def enerji_penceresi(rows, bas, son):
    """Kesintisiz Uno sürelerini pencerenin çevresindeki seri varışlarına hizala."""
    yakin = [r for r in rows if bas - 1 <= r["bilgisayar_s"] <= son + 1]
    gecen = 0
    farklar = []
    for r in yakin:
        gecen += r["sure_us"] / 1e6
        farklar.append(r["bilgisayar_s"] - gecen)
    if not farklar:
        raise RuntimeError("Enerji penceresinde Uno verisi yok")
    ilk = median(farklar)
    sure = enerji_nj = 0.0
    tepe_ua = None
    for r in yakin:
        bir_sure = r["sure_us"] / 1e6
        bitis = ilk + bir_sure
        pay = max(0, min(bitis, son) - max(ilk, bas))
        if pay:
            sure += pay
            enerji_nj += r["enerji_nJ"] * pay / bir_sure
            tepe_ua = max(tepe_ua or 0, r["en_yuksek_uA"])
        ilk = bitis
    kapsama = sure / (son - bas)
    if kapsama < 0.98:
        raise RuntimeError(f"Enerji kaydı pencerenin yalnızca %{100*kapsama:.1f} bölümünü kapsıyor")
    return {"enerji_mj": enerji_nj / 1e6, "guc_mw": enerji_nj / 1e6 / sure,
            "kapsama": kapsama, "tepe_ma": tepe_ua / 1000}


class Deney:
    def __init__(self, a):
        self.a = a
        ayar = Path("hardware/esp32_deney/gizli.h").read_text(encoding="utf-8")
        self.anahtar = re.search(r'KONTROL_ANAHTARI\[\]\s*=\s*"([^"]+)"', ayar)[1]
        try:
            ag_modu = subprocess.check_output(wsl("wslinfo", "--networking-mode"), text=True).strip()
            if ag_modu != "mirrored":
                raise RuntimeError(f"WSL yansıtılmış ağı hazır değil (mod: {ag_modu}). Koşu başlatılmadı.")
            rota = subprocess.check_output(wsl("ip", "-4", "route", "get", a.esp32), text=True)
        except subprocess.CalledProcessError as hata:
            raise RuntimeError("WSL, ESP32’ye ağ rotası bulamadı. Koşu başlatılmadı.") from hata
        self.arayuz = re.search(r"\bdev (\S+)", rota)[1]
        self.sunucu = re.search(r"\bsrc (\S+)", rota)[1]
        self.wsl_repo = wsl_yol(Path.cwd())
        self.wsl_python = subprocess.check_output(
            wsl("sh", "-c", 'realpath ~/iot-venv/bin/../'), text=True
        ).strip() + "/bin/python"

    def http(self, yol, post=False, timeout=4):
        istek = urllib.request.Request(
            f"http://{self.a.esp32}:8080/{yol}", method="POST" if post else "GET",
            headers={"X-Deney-Anahtari": self.anahtar})
        return ESP32_HTTP.open(istek, timeout=timeout)

    def saat(self):
        olcumler = []
        for _ in range(6):
            once = time.monotonic()
            with self.http("saat") as cevap:
                cihaz = int(cevap.read()) / 1e6
            sonra = time.monotonic()
            olcumler.append((sonra - once, (once + sonra) / 2 - cihaz, cihaz))
        rtt, fark, cihaz = min(olcumler)
        return {"rtt_s": rtt, "fark_s": fark, "cihaz_s": cihaz}

    def wsl_kosu(self, klasor, kayip):
        komut = ["wsl", "-d", "Ubuntu", "-u", "root", "--cd", self.wsl_repo, "--exec",
                 "env", "PYTHONDONTWRITEBYTECODE=1", self.wsl_python, "-m",
                 "sunucu.esp32_wsl", self.arayuz, str(kayip), wsl_yol(klasor)]
        with (klasor / "wsl.log").open("wb") as gunluk:
            return subprocess.Popen(komut, stdout=gunluk, stderr=subprocess.STDOUT)

    def kosu(self, protokol, kayip, tekrar, klasor, uno=None, sunum=None):
        klasor.mkdir()
        ilk_satir = len(uno.satirlar) if uno else 0
        is_ = self.wsl_kosu(klasor, kayip)
        try:
            for _ in range(100):
                if (klasor / "hazir").exists():
                    break
                if is_.poll() is not None:
                    raise RuntimeError((klasor / "wsl.log").read_text(errors="replace"))
                time.sleep(.2)
            else:
                raise RuntimeError("WSL sunucuları zamanında başlamadı")

            bos_sure = 2 if sunum else 10
            if uno:
                time.sleep(bos_sure + 1)
                uno.kontrol()
                once = self.saat()
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as dinle:
                dinle.bind((self.sunucu, 0))
                port = dinle.getsockname()[1]
                kosu = f"kosu?protokol={protokol}&hedef={self.sunucu}&adet={self.a.adet}"
                now = time.monotonic()
                with self.http(f"{kosu}&bildirim_portu={port}", post=True):
                    pass
                if sunum:
                    sunum.olcum(klasor, uno, now)
                sure = (38 if protokol == "mqtt" else 7) + self.a.adet * .1
                if protokol == "mqtt":
                    sure += 30
                bitis = now + sure
                while time.monotonic() < bitis:
                    dinle.settimeout(min(1 if sunum else 2, max(.01, bitis - time.monotonic())))
                    try:
                        veri, adres = dinle.recvfrom(64)
                        if adres[0] == self.a.esp32 and veri == b"O33 BITTI":
                            break
                    except TimeoutError:
                        if sunum:
                            sunum.olcum(klasor, uno, now)
                    if uno:
                        uno.kontrol()

            if sunum:
                sunum.guncelle(durum="dogrulaniyor")
            with self.http("sonuc") as cevap:
                metin = cevap.read().decode("utf-8")
                durum = cevap.headers["X-Deney-Durum"]
                bas_us = int(cevap.headers["X-Deney-Baslangic-Us"])
                son_us = int(cevap.headers["X-Deney-Bitis-Us"])
            (klasor / "istemci.csv").write_text(metin, encoding="utf-8")
            json_yaz(klasor / "istemci_durum.json", {
                "durum": durum, "esp32_bas_us": bas_us, "esp32_son_us": son_us})
            (klasor / "bitir").touch()
            if uno:
                sonra = self.saat()
                time.sleep(0.4)
                uno.kontrol()
                if sonra["cihaz_s"] <= once["cihaz_s"]:
                    raise RuntimeError("ESP32 saati koşu sırasında sıfırlandı")

                def esle(us):
                    saniye = us / 1e6
                    oran = (saniye - once["cihaz_s"]) / (sonra["cihaz_s"] - once["cihaz_s"])
                    return saniye + once["fark_s"] + oran * (sonra["fark_s"] - once["fark_s"])

                bas, son = esle(bas_us), esle(son_us)
                if not now <= bas < son <= time.monotonic():
                    raise RuntimeError("ESP32 zaman damgaları koşu sınırlarıyla uyuşmuyor")
                kayit = uno.satirlar[ilk_satir:]
                aktif = enerji_penceresi(kayit, bas, son)
                if sunum:
                    sunum.grafik(kayit, bas, son)
                    sunum.guncelle(durum="dogrulaniyor")
                bos = enerji_penceresi(kayit, now - bos_sure - .5, now - .5)
                json_yaz(klasor / "enerji.json", {
                    "bos": bos, "aktif": aktif, "bas_monotonic": bas, "son_monotonic": son,
                    "esp32_bas_us": bas_us, "esp32_son_us": son_us,
                    "saat_once": once, "saat_sonra": sonra})
            if is_.wait(18):
                raise RuntimeError((klasor / "wsl.log").read_text(errors="replace"))
            sunucu = json.loads((klasor / "sunucu.json").read_text(encoding="utf-8"))
            satir = list(csv.DictReader(io.StringIO(metin)))
            teslim = len(sunucu["varis"][protokol])
            gonderilen = sum(int(s["gonderim_sayisi"]) > 0 for s in satir)
            onay = [int(s["onay_us"]) / 1000 for s in satir if s["onay_us"]]
            p50, p95 = onay_istatistikleri(onay)
            if gonderilen != self.a.adet or durum not in ("tamam", f"{protokol}_eksik_onay"):
                raise RuntimeError(f"ESP32 koşusu eksik: {durum}, {gonderilen}/{self.a.adet}")
            if len(onay) > teslim or (kayip == 0 and teslim != self.a.adet):
                raise RuntimeError(f"Sunucu sayımı uyuşmuyor: teslim={teslim}, onay={len(onay)}")
            if kayip == 20 and not sum(s["dusen"] for s in sunucu["netem"].values()):
                raise RuntimeError("Kayıplı koşuda netem hiç paket düşürmedi")
            return dict(kaynak="esp32", deney="kayip",
                        protokol="MQTT_QOS1" if protokol == "mqtt" else "COAP_CON_AYARLI",
                        veri_bayt=128, kayip_yuzde=kayip, rtt_ms=40, bant_kbps=250,
                        aralik_ms=ARALIK_MS, tekrar=tekrar, gonderilen=gonderilen,
                        teslim=teslim, onaylanan=len(onay), teslim_p50_ms="", teslim_p95_ms="",
                        islem_p50_ms=p50, islem_p95_ms=p95,
                        bayt_mesaj=round(sunucu["trafik"][protokol]["bayt"] / teslim, 3) if teslim else "",
                        enerji_mj_mesaj=round(aktif["enerji_mj"] / teslim, 5) if uno and teslim else "")
        finally:
            if uno:
                csv_yaz(klasor / "uno.csv", SUTUNLAR, uno.satirlar[ilk_satir:])
            if is_.poll() is None:
                (klasor / "iptal").touch()
                is_.wait(20)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("esp32")
    p.add_argument("ham", type=Path)
    p.add_argument("--port", default="COM13")
    p.add_argument("--adet", type=int, choices=range(1, 301), metavar="1..300")
    p.add_argument("--tekrar", type=int, default=5)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--devam", action="store_true", help="Mevcut ham klasördeki tamamlanan koşuları kullan")
    p.add_argument("--deneme-siniri", type=int, default=3)
    p.add_argument("--sunum", action="store_true", help="Kısa karşılaştırmaları panelde canlı göster")
    p.add_argument("--kayip", type=int, choices=(0, 20), default=0, help="Sunum ağ kaybı")
    a = p.parse_args()
    if a.tekrar < 1 or a.deneme_siniri < 1 or (a.pilot and (a.devam or a.sunum)) or (a.sunum and a.devam):
        p.error("Geçersiz tekrar, deneme sınırı veya çalışma modu bileşimi")
    a.adet = a.adet or (20 if a.sunum else 300)
    a.ham.mkdir(parents=True, exist_ok=a.devam)
    if a.devam and not (a.ham / "esp32.csv").is_file():
        p.error("Devam etmek için ham klasörde esp32.csv gerekli")
    if a.pilot:
        deney = Deney(a)
        print(f"WSL {deney.arayuz} {deney.sunucu} → ESP32 {a.esp32}", flush=True)
        for protokol in ("mqtt", "coap"):
            print(deney.kosu(protokol, 0, 1, a.ham / protokol), flush=True)
        return
    plan = a.ham / "esp32.csv"
    if a.devam:
        with plan.open(newline="", encoding="utf-8") as f:
            tablo = list(csv.DictReader(f))
    else:
        tablo = []
    tamamlanan = {
        (int(s["tekrar"]), int(s["kayip_yuzde"]), s["protokol"]) for s in tablo
    }
    if any(int(s["gonderilen"]) != a.adet or not 1 <= int(s["tekrar"]) <= a.tekrar for s in tablo):
        p.error("Devam dosyası istenen mesaj veya tekrar sayısıyla uyuşmuyor")
    sunum = SunumKaydi(a) if a.sunum else None
    try:
        deney = Deney(a)
        print(f"WSL {deney.arayuz} {deney.sunucu} → ESP32 {a.esp32}", flush=True)
        with UnoKaydi(a.port) as uno:
            if sunum:
                try:
                    with deney.http("saat") as cevap:
                        int(cevap.read())
                except (OSError, ValueError) as hata:
                    raise RuntimeError(
                        "ESP32 yanıt vermiyor. Adaptörü, hotspot bağlantısını ve ESP32’nin IP adresini kontrol et."
                    ) from hata
                uno.kontrol()
                son = uno.satirlar[-10:]
                if median(s["gerilim_mV"] for s in son) < 4500 or median(s["akim_uA"] for s in son) < 5000:
                    raise RuntimeError(
                        "INA219, ESP32’nin 5 V besleme hattında yük görmüyor. Adaptör ve VIN bağlantısını kontrol et."
                    )
            deneyleri_calistir(a, deney, uno, tablo, tamamlanan, plan, sunum)
    except (Exception, KeyboardInterrupt) as hata:
        if sunum:
            sunum.guncelle(durum="hata", hata=str(hata) or "Ölçüm durduruldu")
        raise
    if sunum:
        sunum.guncelle(durum="tamamlandi", kosu=None)
    elif a.adet == 300 and a.tekrar == 5:
        csv_yaz(SONUCLAR / "esp32.csv", tablo[0].keys(), tablo)


def deneyleri_calistir(a, deney, uno, tablo, tamamlanan, plan, sunum):
    toplam = (2 if sunum else 4) * a.tekrar
    for tekrar in range(1, a.tekrar + 1):
        protokoller = ("mqtt", "coap") if tekrar % 2 else ("coap", "mqtt")
        kayiplar = (a.kayip,) if sunum else (0, 20) if tekrar % 2 else (20, 0)
        for kayip in kayiplar:
            for protokol in protokoller:
                ad = "MQTT_QOS1" if protokol == "mqtt" else "COAP_CON_AYARLI"
                if (tekrar, kayip, ad) in tamamlanan:
                    continue
                etiket = f"{tekrar:02d}-{kayip:02d}-{protokol}"
                ilk = max((int(y.name.rsplit("-", 1)[-1]) for y in a.ham.glob(etiket + "-*")),
                          default=0) + 1
                for deneme in range(ilk, ilk + a.deneme_siniri):
                    print(f"{etiket} başlıyor, deneme {deneme}", flush=True)
                    if sunum:
                        sunum.baslat(protokol, tekrar, deneme)
                    try:
                        sonuc = deney.kosu(protokol, kayip, tekrar,
                                           a.ham / f"{etiket}-{deneme}", uno, sunum)
                        break
                    except (RuntimeError, OSError, ValueError) as hata:
                        print(f"{etiket}: {hata}", flush=True)
                        uno.kontrol()
                        if deneme == ilk + a.deneme_siniri - 1:
                            raise
                tablo.append(sonuc)
                csv_yaz(plan, sonuc.keys(), tablo)
                if sunum:
                    sunum.tamamla(tablo)
                print(f"{len(tablo)}/{toplam} {sonuc}", flush=True)


if __name__ == "__main__":
    main()
