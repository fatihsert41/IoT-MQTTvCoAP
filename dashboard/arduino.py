"""Canlı ekran açıkken Uno'yu okur. Ölçümler yalnızca bellekte kalır."""
import time
from collections import deque
from threading import Event, Lock, Thread

from hardware.enerji import SUTUNLAR, comports, port_bul, satir_coz, serial

MESAJ = {
    "kapali": ("Kapalı", "Uno'yu tak ve Bağlan'a bas."),
    "yok": ("Kart yok", "Uno'yu USB ile tak."),
    "cok": ("Birden çok kart", "Uno'nun portunu seç."),
    "baglaniyor": ("Bağlanıyor", "Uno'nun hazır olmasını bekle."),
    "canli": ("Canlı", "Kayıt veya yükleme öncesi bağlantıyı bırak."),
    "yazilim": ("Yanlış veya eksik yazılım", "Bağlantıyı bırak, uno_enerji.ino'yu yükle ve yeniden bağlan."),
    "hata": ("Kart hatası", "Sensörü ve bağlantıları kontrol et. Bağlantıyı bırak ve yeniden bağlan."),
    "mesgul": ("Port meşgul", "Arduino IDE seri ekranını veya hardware.enerji kaydını kapat."),
    "kesildi": ("Veri kesildi", "USB kablosunu ve sensörü kontrol et."),
    "diger": ("Başka sekmede açık", "Diğer Canlı Arduino ekranında bağlantıyı bırak."),
}


class Arduino:
    def __init__(self, seri=serial.Serial, portlar=comports, saat=time.monotonic, duvar=time.time):
        self.seri, self.portlar, self.saat, self.duvar = seri, portlar, saat, duvar
        self.kilit, self.dur = Lock(), Event()
        self.isci = Thread(target=self._oku, name="Arduino okuyucu", daemon=True)
        self.istemci, self.secim, self.port, self.hat = None, None, None, None
        self.son_istek = self.tara = self.dene = 0
        self.usb = []
        self.durum, self.hata = "kapali", ""
        self.oturum = 0
        self.satirlar = deque(maxlen=600)
        self.birakilan = deque(maxlen=64)
        self._oturum()

    def baslat(self):
        self.isci.start()

    def kapat(self):
        self.dur.set()
        with self.kilit:
            self._birak()
        if self.isci.ident is not None:
            self.isci.join()

    def _portlar(self):
        return [p for p in self.portlar() if p.vid is not None]

    def _kapat(self):
        if self.hat is not None:
            try:
                self.hat.close()
            except OSError:
                pass
            self.hat = None
        self.hazir = False
        self.parca = b""
        self.uzun = False

    def _birak(self):
        self._kapat()
        self.istemci = self.port = self.secim = None
        self.durum, self.hata = "kapali", ""
        self.usb = []

    def _oturum(self):
        self.oturum += 1
        self.satirlar.clear()
        self.son = self.en_yuksek = None
        self.enerji = self.bozuk = self.kayip = self.beklenen = 0

    def istek(self, veri):
        if not isinstance(veri, dict):
            raise ValueError("Geçersiz istek")
        islem, kim = veri.get("islem"), veri.get("istemci")
        sira, oturum = veri.get("sira", -1), veri.get("oturum", 0)
        port = veri.get("port")
        if (islem not in ("baglan", "birak", "izle") or not isinstance(kim, str)
                or not 1 <= len(kim) <= 64 or type(sira) is not int or sira < -1
                or type(oturum) is not int or oturum < 0
                or ("port" in veri and (islem != "baglan" or not isinstance(port, str)))):
            raise ValueError("Geçersiz istek")
        with self.kilit:
            simdi = self.saat()
            self._sure_doldu(simdi)
            if self.dur.is_set():
                return self._yanit("kapali")
            if port is not None and port not in [p.device for p in self._portlar()]:
                raise ValueError("Listeden bir USB portu seç.")
            if islem == "birak":
                self.birakilan.append(kim)
            elif kim in self.birakilan:
                return self._yanit("kapali" if self.istemci is None else "diger")
            if self.istemci is not None and self.istemci != kim:
                return self._yanit("diger")
            if islem == "birak" and self.istemci == kim:
                self._birak()
            if islem == "baglan":
                self._birak()
                self.istemci, self.secim = kim, port
                self.tara = self.dene = simdi
                self.durum = "baglaniyor"
            if self.istemci == kim:
                self.son_istek = simdi
            return self._yanit(self.durum, sira if oturum == self.oturum else -1)

    def _yanit(self, durum, sira=-1):
        ad, mesaj = MESAJ[durum]
        r = {"durum": durum, "ad": ad, "mesaj": mesaj, "sutunlar": SUTUNLAR,
             "port": None, "portlar": [], "yas": None, "oturum": self.oturum,
             "satirlar": [], "en_yuksek_uA": None, "enerji_nJ": None, "kayip": None, "bozuk": None}
        if durum != "diger":
            r.update(port=self.port, portlar=self.usb[:], hata=self.hata,
                     yas=None if self.son is None else self.saat() - self.son,
                     satirlar=[s for s in self.satirlar if s["sira"] > sira],
                     en_yuksek_uA=self.en_yuksek, enerji_nJ=None if self.son is None else self.enerji,
                     kayip=self.kayip, bozuk=self.bozuk)
        return r

    def _sure_doldu(self, simdi):
        if self.istemci is not None and simdi - self.son_istek >= 3:
            self._birak()

    def _oku(self):
        while not self.dur.wait(.04):
            self.adim()

    def adim(self):
        """Bir kısa okuma yapar. Seri erişimi ve durum aynı kilitle korunur."""
        with self.kilit:
            simdi = self.saat()
            self._sure_doldu(simdi)
            if self.istemci is None or self.dur.is_set():
                return
            try:
                if simdi >= self.tara:
                    self._tara(simdi)
                if self.port is None:
                    return
                if self.hat is None:
                    if simdi < self.dene or self.durum in ("yazilim", "hata"):
                        return
                    self.durum = "baglaniyor"
                    try:
                        self.hat = self.seri(self.port, 115200, timeout=.1)
                    except OSError:
                        self.durum, self.dene = "mesgul", simdi + 1
                        return
                    self.acilis = self.saat()
                # Tek okumanın süresini sınırla. Yavaş gelen eksik bir satır
                # portu bırakma isteğini okuma zaman aşımından uzun tutmasın.
                ham = self.hat.read(max(1, min(4096, self.hat.in_waiting)))
                parcalar = ham.split(b"\n")
                for parca in parcalar[:-1]:
                    self._satir(parca, tamam=True)
                    if self.hat is None:
                        break
                else:
                    self._satir(parcalar[-1], tamam=False)
                simdi = self.saat()
                if self.hat is not None and not self.hazir and simdi - self.acilis >= 5:
                    self.durum = "yazilim"
                    self._kapat()
                elif self.hazir and simdi - (self.son if self.son is not None else self.hazir_zamani) >= 1.5:
                    self.durum = "kesildi"
            except OSError:
                self._kapat()
                self.durum, self.dene = "kesildi", simdi + 1
                self.tara = simdi

    def _tara(self, simdi):
        portlar = self._portlar()
        self.tara = simdi + .5
        self.usb = [p.device for p in portlar]
        port = self.secim if self.secim in self.usb else None
        if not self.secim and len(portlar) == 1:
            port = port_bul(portlar)
        if port != self.port:
            self._kapat()
            self.port, self.dene, self.hata = port, simdi, ""
            self.durum = "baglaniyor"
        if port is None:
            self.durum = "cok" if len(self.usb) > 1 else "yok"

    def _satir(self, ham, tamam):
        self.parca += ham
        if len(self.parca) > 256:
            self.parca = b""
            self.uzun = True
        if not tamam:
            return
        metin = self.parca.decode("ascii", "replace").strip()
        uzun = self.uzun
        self.parca, self.uzun = b"", False
        if uzun:
            self.bozuk += 1
        elif metin.startswith("# HATA"):
            self.durum, self.hata = "hata", metin
            self._kapat()
        elif metin == "# HAZIR enerji-1":
            self._oturum()
            self.hazir, self.hazir_zamani = True, self.saat()
            self.durum = "baglaniyor"
        elif self.hazir:
            try:
                r = satir_coz(metin)
                if r["sira"] < 0 or r["sure_us"] <= 0 or r["ornek"] <= 0:
                    raise ValueError
                if r["sira"] == 0 and self.beklenen:
                    self._oturum()
                if r["sira"] < self.beklenen:
                    raise ValueError
            except ValueError:
                self.bozuk += 1
                return
            self.kayip += r["sira"] - self.beklenen
            self.beklenen = r["sira"] + 1
            self.son, self.durum = self.saat(), "canli"
            self.enerji += r["enerji_nJ"]
            zirve = r["en_yuksek_uA"]
            self.en_yuksek = zirve if self.en_yuksek is None else max(zirve, self.en_yuksek)
            self.satirlar.append({"bilgisayar_s": round(self.duvar(), 3), **r})
