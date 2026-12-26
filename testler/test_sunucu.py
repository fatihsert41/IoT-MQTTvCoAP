"""Sunucu tarafının Linux gerektirmeyen parçaları."""
import json
import socket
import struct
import threading

import pytest

from simulasyon import paketler as p
from sunucu import gonderici, olcum


def paket(proto, kaynak, hedef, yuk):
    tasima = struct.pack("!HH", kaynak, hedef) + bytes(16 if proto == 6 else 4) + yuk
    ip = struct.pack("!BBHHHBBH8x", 0x45, 0, 20 + len(tasima), 0, 0, 64, proto, 0) + tasima
    return bytes(12) + b"\x08\x00" + ip


def pcap(*paketler, kes=128):
    ham = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, kes, 1)
    for q in paketler:
        ham += struct.pack("<IIII", 0, 0, len(q[:kes]), len(q)) + q[:kes]
    return ham


def test_pcap_kesilmis_paketin_tam_ip_boyunu_sayar():
    s = olcum.pcap_say(pcap(
        paket(6, 50000, 1883, bytes(500)), paket(6, 1883, 50000, b""),
        paket(17, 40000, 5683, bytes(100)), paket(17, 40000, 53, bytes(100)),
        bytes(12) + b"\x86\xdd" + bytes(60)))
    assert s == {"mqtt": {"paket": 2, "bayt": 580}, "coap": {"paket": 1, "bayt": 128}}


@pytest.mark.parametrize("ham", [b"", pcap(paket(17, 1, 5683, b"x" * 40))[:-5], bytes(40)])
def test_bozuk_pcap_sessizce_gecmez(ham):
    with pytest.raises(ValueError):
        olcum.pcap_say(ham)


def test_tekrar_gelen_mesaj_bir_kez_sayilir(tmp_path):
    f = tmp_path / "v.tsv"
    f.write_text("".join(f"{t}\t{p.veri(128, s).decode()}\n" for t, s in ((1.5, 0), (2.0, 1), (3.0, 0))),
                 encoding="utf-8")
    assert olcum.varislar(f) == {0: 1.5, 1: 2.0}


def test_netem_sayaclari():
    q = [{"kind": "prio"}, {"kind": "netem", "packets": 80, "drops": 20}]
    assert olcum.netem_say(json.dumps(q)) == {"gecen": 80, "dusen": 20}
    with pytest.raises(ValueError):
        olcum.netem_say("[]")


def test_coap_kaybolan_istegi_ayni_kimlikle_yeniden_yollar():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    s.settimeout(5)
    gelen = []

    def sunucu():
        while len(gelen) < 3:
            m, kim = s.recvfrom(2048)
            gelen.append(m)
            if len(gelen) > 1:  # ilk istek kaybolmuş sayılır
                s.sendto(p.coap_onay(*struct.unpack("!H", m[2:4]), m[4:6]), kim)

    t = threading.Thread(target=sunucu)
    t.start()
    onay = gonderici.coap("127.0.0.1", 2, 0.01, s.getsockname()[1], tohum=1)
    t.join()
    s.close()
    assert gelen.count(p.coap_post(p.veri(128, 0), True, 1, b"\0\1")) == 2
    assert 200 <= onay[0] < 600 and onay[1] < 200


def al(b, n):
    ham = b""
    while len(ham) < n:
        ham += b.recv(n - len(ham))
    return ham


def test_mqtt_parcali_ve_birlesik_onaylari_cozer():
    s = socket.create_server(("127.0.0.1", 0))

    def sunucu():
        b, _ = s.accept()
        with b:
            beklenen = p.mqtt_connect()
            assert al(b, len(beklenen)) == beklenen
            b.sendall(p.mqtt_connack())
            al(b, 2 * len(p.mqtt_publish(p.veri(128, 0), 1)))
            onay = p.mqtt_onay("PUBACK", 1) + p.mqtt_onay("PUBACK", 2)
            b.sendall(onay[:3])
            b.sendall(onay[3:])

    t = threading.Thread(target=sunucu)
    t.start()
    onay = gonderici.mqtt("127.0.0.1", 2, 0.01, s.getsockname()[1])
    t.join()
    s.close()
    assert sorted(onay) == [0, 1]
