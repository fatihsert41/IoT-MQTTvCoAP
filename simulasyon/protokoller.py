"""Altı protokol ayarının bir koşusu."""
import random
from dataclasses import dataclass, field

from . import paketler as p
from .ag import Hat, Olaylar
from .tcp import BASLIK as TCP_BASLIK
from .tcp import TcpUcu

UDP_BASLIK = 28  # IPv4 + UDP
COAP_TEKRAR = 4
COAP_RASTGELE = 1.5
SON_BEKLEME_MS = 600_000  # son gönderimden sonra açık işlemler için süre

PROTOKOLLER = ("COAP_NON", "COAP_CON_AYARLI", "COAP_CON_RFC",
               "MQTT_QOS0", "MQTT_QOS1", "MQTT_QOS2")
ONAYSIZ = ("COAP_NON", "MQTT_QOS0")


@dataclass(frozen=True)
class Kosul:
    veri_bayt: int = 128
    kayip_yuzde: float = 0.0
    rtt_ms: float = 40.0
    bant_kbps: float = 250.0
    aralik_ms: float = 100.0


@dataclass
class Kayit:
    adet: int
    bayt: int = 0
    teslim: dict = field(default_factory=dict)  # mesaj -> gecikme (ms)
    onay: dict = field(default_factory=dict)


def kosu(protokol, kosul, adet, tohum):
    if protokol not in PROTOKOLLER:
        raise ValueError(protokol)
    o = Olaylar()

    def hat(yon):
        # Tohumda protokol yok: her yönün k'ıncı paketi bütün protokollerde aynı kaderi yaşar.
        return Hat(o, f"{tohum}-{yon}", kosul.kayip_yuzde / 100, kosul.rtt_ms,
                   kosul.bant_kbps, kosul.rtt_ms / 10)

    giden, gelen = hat("giden"), hat("gelen")
    k = Kayit(adet)
    baslat = _coap if protokol.startswith("COAP") else _mqtt
    gonder = baslat(protokol, kosul, o, giden, gelen, k, tohum)
    for i in range(adet):
        o.ekle(i * kosul.aralik_ms, gonder, i)
    o.calistir((adet - 1) * kosul.aralik_ms + SON_BEKLEME_MS)
    k.bayt += giden.bayt + gelen.bayt
    return k


def _coap(protokol, kosul, o, giden, gelen, k, tohum):
    onayli = protokol != "COAP_NON"
    ilk = 2000.0 if protokol == "COAP_CON_RFC" else max(200.0, 3 * kosul.rtt_ms)
    r = random.Random(f"{tohum}-bekleme")
    istek = UDP_BASLIK + len(p.coap_post(p.veri(kosul.veri_bayt, 0), onayli))
    onay = UDP_BASLIK + len(p.coap_onay())

    def gonder(i):
        yolla(i, o.simdi, ilk * r.uniform(1, COAP_RASTGELE), 0)

    def yolla(i, bas, bekle, deneme):
        if i in k.onay:
            return
        giden.gonder(istek, sunucu, i, bas)
        if onayli and deneme < COAP_TEKRAR:
            o.ekle(o.simdi + bekle, yolla, i, bas, bekle * 2, deneme + 1)

    def sunucu(i, bas):
        k.teslim.setdefault(i, o.simdi - bas)
        if onayli:
            gelen.gonder(onay, istemci, i, bas)

    def istemci(i, bas):
        k.onay.setdefault(i, o.simdi - bas)

    return gonder


def _mqtt(protokol, kosul, o, giden, gelen, k, tohum):
    qos = int(protokol[-1])
    baslangic = {}
    yayin = len(p.mqtt_publish(p.veri(kosul.veri_bayt, 0), qos))
    onay = len(p.mqtt_onay("PUBACK"))
    # Bağlantı deneyden önce kayıpsız kurulur; baytları koşuya eklenir:
    # SYN, SYN-ACK, ACK, CONNECT, CONNACK ve son ACK.
    k.bayt += 6 * TCP_BASLIK + len(p.mqtt_connect()) + len(p.mqtt_connack())
    istemci = TcpUcu(o, giden, kosul.rtt_ms)
    sunucu = TcpUcu(o, gelen, kosul.rtt_ms)
    istemci.karsi, sunucu.karsi = sunucu, istemci

    def gonder(i):
        baslangic[i] = o.simdi
        istemci.gonder(yayin, ("PUBLISH", i))

    def sunucuda(mesaj):
        tur, i = mesaj
        if tur == "PUBLISH":
            k.teslim[i] = o.simdi - baslangic[i]
            if qos:
                sunucu.gonder(onay, ("PUBACK" if qos == 1 else "PUBREC", i))
        else:
            sunucu.gonder(onay, ("PUBCOMP", i))

    def istemcide(mesaj):
        tur, i = mesaj
        if tur == "PUBREC":
            istemci.gonder(onay, ("PUBREL", i))
        else:
            k.onay[i] = o.simdi - baslangic[i]

    sunucu.uygulama, istemci.uygulama = sunucuda, istemcide
    return gonder
