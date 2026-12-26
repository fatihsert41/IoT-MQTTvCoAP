"""Bilgisayardan deneme gönderimi: MQTT QoS 1 ve ayarlı CoAP CON.

ESP32 yazılımından önce sunucu tarafını sınamak içindir. Mesajları simülasyonun
`paketler.py` dosyası kurar; böylece modeldeki baytların gerçek sunucularca kabul
edildiği de görülür. Sonuçları ESP32 ölçümü değildir.

Kullanım: python -m sunucu.gonderici mqtt|coap ADRES MESAJ ARALIK_MS   (JSON yazar)
"""
import heapq
import json
import random
import select
import socket
import struct
import sys
import time

from simulasyon import paketler as p

VERI, ILK_MS, TEKRAR = 128, 200, 4
SON_BEKLEME_S = 30


def mqtt(adres, adet, aralik_s, port=1883):
    s = socket.create_connection((adres, port), timeout=30)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    s.sendall(p.mqtt_connect())
    yanit = b""
    while len(yanit) < 4 and (parca := s.recv(4 - len(yanit))):
        yanit += parca
    if yanit != p.mqtt_connack():
        raise RuntimeError("Mosquitto bağlantıyı kabul etmedi")
    bas = time.monotonic()
    gitti, onay, tampon, i = {}, {}, b"", 0
    son = bas + adet * aralik_s + SON_BEKLEME_S
    while len(onay) < adet and (simdi := time.monotonic()) < son:
        if i < adet and simdi >= bas + i * aralik_s:
            gitti[i] = simdi
            s.sendall(p.mqtt_publish(p.veri(VERI, i), 1, i + 1))
            i += 1
            continue
        bekle = (bas + i * aralik_s if i < adet else son) - simdi
        if select.select([s], [], [], max(0, bekle))[0]:
            parca = s.recv(4096)
            if not parca:
                raise RuntimeError("Mosquitto bağlantıyı kapattı")
            tampon += parca
            while len(tampon) >= 4:
                k = struct.unpack("!H", tampon[2:4])[0]
                if tampon[:4] != p.mqtt_onay("PUBACK", k):
                    raise RuntimeError(f"Beklenmeyen MQTT mesajı: {tampon[:4].hex()}")
                onay.setdefault(k - 1, 1000 * (time.monotonic() - gitti[k - 1]))
                tampon = tampon[4:]
    s.close()
    return onay


def coap(adres, adet, aralik_s, port=5683, tohum=None):
    r = random.Random(tohum)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect((adres, port))
    bas = time.monotonic()
    # (zaman, mesaj, deneme, bekleme); aynı anda birden çok açık istek olabilir
    isler = [(bas + i * aralik_s, i, 0, ILK_MS / 1000 * r.uniform(1, 1.5)) for i in range(adet)]
    gitti, onay = {}, {}
    son = bas + adet * aralik_s + SON_BEKLEME_S
    while len(onay) < adet and (simdi := time.monotonic()) < son:
        if isler and simdi >= isler[0][0]:
            _, i, deneme, bekle = heapq.heappop(isler)
            if i not in onay:
                gitti.setdefault(i, simdi)
                s.send(p.coap_post(p.veri(VERI, i), True, i + 1, struct.pack("!H", i + 1)))
                if deneme < TEKRAR:
                    heapq.heappush(isler, (simdi + bekle, i, deneme + 1, bekle * 2))
                elif not isler:
                    son = min(son, simdi + 2)
            continue
        bitis = isler[0][0] if isler else son
        if select.select([s], [], [], max(0, bitis - simdi))[0]:
            m = s.recv(2048)
            k = struct.unpack("!H", m[2:4])[0]
            if m != p.coap_onay(k, struct.pack("!H", k)):
                raise RuntimeError(f"Beklenmeyen CoAP mesajı: {m.hex()}")
            onay.setdefault(k - 1, 1000 * (time.monotonic() - gitti[k - 1]))
    s.close()
    return onay


if __name__ == "__main__":
    ad, adres, adet, aralik = sys.argv[1:]
    print(json.dumps({"mqtt": mqtt, "coap": coap}[ad](adres, int(adet), float(aralik) / 1000)))
