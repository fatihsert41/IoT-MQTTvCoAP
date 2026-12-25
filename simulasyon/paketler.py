"""MQTT 3.1.1 ve CoAP (RFC 7252) mesajlarını bayt bayt kurar."""
import struct

KONU = "s/env/t"


def veri(boyut, sira):
    """Tam `boyut` baytlık geçerli JSON sensör verisi."""
    ham = f'{{"n":1,"s":{sira},"t":23.4}}'.encode()
    eksik = boyut - len(ham)
    if eksik < 0:
        raise ValueError(f"{boyut} bayt bu mesaj için küçük")
    if eksik >= 7:
        return ham[:-1] + b',"p":"' + b"x" * (eksik - 7) + b'"}'
    return ham[:-1] + b" " * eksik + b"}"


def _kalan_uzunluk(n):
    cikti = bytearray()
    while True:
        n, bayt = divmod(n, 128)
        cikti.append(bayt | (0x80 if n else 0))
        if not n:
            return bytes(cikti)


def _metin(s):
    s = s.encode()
    return struct.pack("!H", len(s)) + s


def mqtt_connect(istemci="node01"):
    govde = _metin("MQTT") + b"\x04\x02" + struct.pack("!H", 60) + _metin(istemci)
    return b"\x10" + _kalan_uzunluk(len(govde)) + govde


def mqtt_connack():
    return b"\x20\x02\x00\x00"


def mqtt_publish(yuk, qos, kimlik=1, konu=KONU):
    govde = _metin(konu) + (struct.pack("!H", kimlik) if qos else b"") + yuk
    return bytes([0x30 | qos << 1]) + _kalan_uzunluk(len(govde)) + govde


def mqtt_onay(tur, kimlik=1):
    """tur: PUBACK, PUBREC, PUBREL veya PUBCOMP."""
    ilk = {"PUBACK": 0x40, "PUBREC": 0x50, "PUBREL": 0x62, "PUBCOMP": 0x70}[tur]
    return struct.pack("!BBH", ilk, 2, kimlik)


def coap_post(yuk, onayli, kimlik=1, belirtec=b"\x4a\x1b", yol=KONU):
    baslik = struct.pack("!BBH", 0x40 | (0 if onayli else 0x10) | len(belirtec), 0x02, kimlik)
    secenek, onceki = b"", 0
    for parca in yol.split("/"):  # Uri-Path seçeneği 11 numaradır
        p = parca.encode()
        if len(p) > 12:
            raise ValueError("Yol parçası en fazla 12 bayt olabilir")
        secenek += bytes([(11 - onceki) << 4 | len(p)]) + p
        onceki = 11
    return baslik + belirtec + secenek + b"\xff" + yuk


def coap_onay(kimlik=1, belirtec=b"\x4a\x1b"):
    """2.04 Changed yanıtını taşıyan ACK."""
    return struct.pack("!BBH", 0x60 | len(belirtec), 0x44, kimlik) + belirtec
