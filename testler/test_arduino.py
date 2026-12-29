from collections import deque
from types import SimpleNamespace

import pytest

from dashboard.arduino import Arduino
from hardware.enerji import SUTUNLAR

HAZIR = "# HAZIR enerji-1"


class Port:
    def __init__(self, *satirlar):
        self.satirlar = deque(satirlar)
        self.kapali = False

    @property
    def in_waiting(self):
        return 0

    def read(self, boyut):
        s = self.satirlar.popleft() if self.satirlar else b""
        if isinstance(s, OSError):
            raise s
        return s if isinstance(s, bytes) else s.encode() + b"\r\n"

    def close(self):
        self.kapali = True


def satir(sira):
    return f"{sira},100000,5000,15000,15500,7500000,94"


@pytest.fixture
def ortam():
    o = SimpleNamespace(saat=100, usb=[], port=Port(), istekler=[], mesgul=False)

    def ac(ad, hiz, timeout):
        o.istekler.append((ad, hiz, timeout))
        if o.mesgul:
            raise OSError("Port meşgul")
        o.port.kapali = False
        return o.port

    o.a = Arduino(ac, lambda: o.usb, lambda: o.saat, lambda: 1000 + o.saat)
    o.kart = lambda ad="COM3": o.usb.append(SimpleNamespace(device=ad, vid=1))
    o.istek = lambda islem="izle", **ek: o.a.istek({"istemci": "test", "islem": islem} | ek)
    yield o
    o.a.kapat()


def test_tak_cikar_ve_yeniden_baglan(ortam):
    o = ortam
    assert o.istek()["durum"] == "kapali"
    o.kart()
    o.a.adim()
    assert not o.istekler
    o.usb.clear()
    o.istek("baglan")
    o.a.adim()
    assert o.istek()["durum"] == "yok"
    o.kart()
    o.saat += .5
    o.a.adim()
    assert o.istek()["durum"] == "baglaniyor"
    o.port.satirlar.extend([HAZIR, satir(0)])
    o.a.adim()
    o.a.adim()
    r = o.istek()
    assert r["durum"] == "canli" and r["yas"] == 0
    assert r["sutunlar"] == SUTUNLAR and r["enerji_nJ"] == 7_500_000
    o.usb.clear()
    o.saat += .5
    o.a.adim()
    assert o.port.kapali and o.istek()["durum"] == "yok"
    o.port = Port(HAZIR, satir(0))
    o.kart()
    o.saat += .5
    o.a.adim()
    o.a.adim()
    s = o.istek(oturum=r["oturum"], sira=0)
    assert s["durum"] == "canli" and s["oturum"] != r["oturum"]
    assert s["satirlar"][0]["sira"] == 0
    assert o.istekler == [("COM3", 115200, .1)] * 2


@pytest.mark.parametrize("yontem", ["birak", "kapanis", "zaman"])
def test_port_birakilir(ortam, yontem):
    o = ortam
    o.kart()
    o.istek("baglan")
    o.a.adim()
    assert not o.port.kapali
    if yontem == "birak":
        o.istek("birak")
        assert o.istek("baglan")["durum"] == "kapali"  # gecikmiş açma isteği
    elif yontem == "zaman":
        o.saat += 2
        o.istek()
        o.saat += 2
        o.a.adim()
        assert not o.port.kapali
        o.saat += 1
        o.a.adim()
    else:
        o.a.kapat()
    assert o.port.kapali
    o.a.adim()
    assert o.istek()["durum"] == "kapali" and len(o.istekler) == 1


def test_port_secimi_ve_mesgul_port(ortam):
    o = ortam
    o.kart()
    o.kart("COM4")
    o.usb.append(SimpleNamespace(device="COM9", vid=None))
    o.istek("baglan")
    o.a.adim()
    r = o.istek()
    assert r["durum"] == "cok" and r["portlar"] == ["COM3", "COM4"] and not o.istekler
    for port in ("COM9", "COM12", 3, None):
        with pytest.raises(ValueError):
            o.istek("baglan", port=port)
    o.mesgul = True
    o.istek("baglan", port="COM4")
    o.a.adim()
    assert o.istek()["durum"] == "mesgul"
    assert o.istek("baglan", istemci="diger")["durum"] == "diger"
    o.mesgul = False
    o.saat += 1
    o.port.satirlar.extend([HAZIR, satir(0)])
    o.a.adim()
    o.a.adim()
    assert o.istek()["durum"] == "canli"
    assert [p[0] for p in o.istekler] == ["COM4", "COM4"]


def test_sira_sayaclari_parcali_satir_ve_yeniden_baslama(ortam):
    o = ortam
    o.kart()
    o.istek("baglan")
    o.port = Port(HAZIR, satir(0), "bozuk", satir(3)[:10].encode(), satir(3)[10:], satir(2))
    for _ in range(6):
        o.a.adim()
    r = o.istek()
    assert [s["sira"] for s in r["satirlar"]] == [0, 3]
    assert (r["kayip"], r["bozuk"], r["en_yuksek_uA"], r["enerji_nJ"]) == (2, 2, 15500, 15_000_000)
    assert not o.istek(sira=3, oturum=r["oturum"])["satirlar"]
    o.port.satirlar.append(satir(0))
    o.a.adim()
    s = o.istek(sira=3, oturum=r["oturum"])
    assert s["oturum"] != r["oturum"] and s["satirlar"][0]["sira"] == 0
    assert (s["kayip"], s["bozuk"], s["enerji_nJ"]) == (0, 0, 7_500_000)
    o.port.satirlar.extend(satir(i) for i in range(1, 605))
    for _ in range(604):
        o.a.adim()
    s = o.istek()
    assert len(s["satirlar"]) == 600 and s["satirlar"][0]["sira"] == 5
    assert s["enerji_nJ"] == 605 * 7_500_000


def test_zaman_asimi_kart_hatasi_ve_veri_kesilmesi(ortam):
    o = ortam
    o.kart()
    o.istek("baglan")
    o.a.adim()
    for _ in range(3):
        o.saat += 2
        o.a.adim()
        r = o.istek()
    assert r["durum"] == "yazilim" and o.port.kapali
    o.port = Port("# HATA INA219 bulunamadi")
    o.istek("baglan")
    o.a.adim()
    assert o.istek()["hata"] == "# HATA INA219 bulunamadi"
    assert o.istek()["durum"] == "hata" and o.port.kapali
    o.port = Port(HAZIR, satir(0))
    o.istek("baglan")
    o.a.adim()
    o.a.adim()
    o.saat += 2
    o.a.adim()
    r = o.istek()
    assert r["durum"] == "kesildi" and r["yas"] == 2
    o.port.satirlar.append(satir(1))
    o.a.adim()
    assert o.istek()["durum"] == "canli"
    o.port.satirlar.append(OSError("USB çıkarıldı"))
    o.a.adim()
    assert o.port.kapali and o.istek()["durum"] == "kesildi"


def canli(o):
    o.kart()
    o.istek("baglan")
    o.port.satirlar.extend([HAZIR, satir(0), satir(1)])
    for _ in range(4):
        o.a.adim()
    r = o.istek()
    assert [s["sira"] for s in r["satirlar"]] == [0, 1]
    return r


def test_birakinca_gorulen_satirlar_yeniden_gelmez(ortam):
    r = canli(ortam)
    assert ortam.istek("birak", oturum=r["oturum"], sira=1)["satirlar"] == []


def test_birakan_sekme_yeni_sahibin_verisini_gormez(ortam):
    ortam.istek("birak")
    ortam.istek = lambda islem="izle", **ek: ortam.a.istek({"istemci": "yeni", "islem": islem} | ek)
    canli(ortam)
    r = ortam.a.istek({"istemci": "test", "islem": "izle"})
    assert (r["durum"], r["port"], r["satirlar"]) == ("diger", None, [])
