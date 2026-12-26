"""Bir koşunun sunucu tarafı: ağ koşulu, sunucular, varış kaydı ve trafik sayımı.

WSL'de root olarak çalışır. Her koşuda sunucular yeniden başlar; aiocoap aynı
adresten gelen aynı mesaj kimliğini dakikalarca tekrar saydığı için bu gereklidir.
"""
import json
import os
import signal
import struct
import subprocess
import sys
import time
from pathlib import Path

BURASI = Path(__file__).parent
MQTT_PORT, COAP_PORT = 1883, 5683


def varislar(yol):
    """Mesaj sırası -> ilk varış zamanı. Aynı mesaj birden çok gelirse bir kez sayılır."""
    ilk = {}
    for satir in Path(yol).read_text(encoding="utf-8").splitlines():
        zaman, veri = satir.split("\t", 1)
        ilk.setdefault(json.loads(veri)["s"], float(zaman))
    return ilk


def pcap_say(ham):
    """Klasik pcap (Ethernet) içindeki deney paketleri: protokol başına paket ve IP baytı."""
    if len(ham) < 24:
        raise ValueError("pcap başlığı yok")
    sira = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">"}.get(ham[:4])
    if sira is None or struct.unpack(sira + "I", ham[20:24])[0] != 1:
        raise ValueError("Klasik Ethernet pcap dosyası bekleniyordu")
    say = {p: {"paket": 0, "bayt": 0} for p in ("mqtt", "coap")}
    i = 24
    while i < len(ham):
        if i + 16 > len(ham):
            raise ValueError("pcap yarıda kesilmiş")
        uzunluk = struct.unpack(sira + "I", ham[i + 8:i + 12])[0]
        p = ham[i + 16:i + 16 + uzunluk]
        if len(p) < uzunluk:
            raise ValueError("pcap yarıda kesilmiş")
        i += 16 + uzunluk
        if len(p) < 38 or p[12:14] != b"\x08\x00":
            continue
        ip = p[14:]
        portlar = struct.unpack("!HH", ip[(ip[0] & 15) * 4:][:4])
        ad = "mqtt" if ip[9] == 6 and MQTT_PORT in portlar else \
             "coap" if ip[9] == 17 and COAP_PORT in portlar else None
        if ad:
            say[ad]["paket"] += 1
            say[ad]["bayt"] += struct.unpack("!H", ip[2:4])[0]
    return say


def netem_say(metin):
    """`tc -s -j qdisc` çıktısındaki netem sayaçları: geçen ve düşürülen paket."""
    n = [q for q in json.loads(metin) if q["kind"] == "netem"]
    if len(n) != 1:
        raise ValueError(f"Tek netem bekleniyordu, bulunan {len(n)}")
    return {"gecen": n[0]["packets"], "dusen": n[0]["drops"]}


class Olcum:
    """with Olcum("eth0", kayip, klasor) as o: gönderim ...; sonra o.sonuc"""

    def __init__(self, arayuz, kayip, klasor, rtt=40, bant=250, ns=None):
        self.arayuz, self.kosul = arayuz, (kayip, rtt, bant)
        self.klasor = Path(klasor)
        self.on = ["ip", "netns", "exec", ns] if ns else []
        self.surecler = []
        self.sonuc = None

    def _calistir(self, *k):
        return subprocess.run([*self.on, *map(str, k)], check=True, capture_output=True,
                              text=True).stdout

    def _baslat(self, *k, cikti, hazir):
        """Süreci başlatır, günlüğünde `hazir` görünene kadar bekler."""
        gunluk = self.klasor / cikti
        f = gunluk.open("w")
        s = subprocess.Popen([*self.on, *map(str, k)], stdout=f, stderr=subprocess.STDOUT)
        f.close()
        self.surecler.append(s)
        bitis = time.monotonic() + 10
        while hazir not in gunluk.read_text(errors="replace"):
            if s.poll() is not None or time.monotonic() > bitis:
                raise RuntimeError(f"{k[0]} başlamadı: {gunluk.read_text(errors='replace')}")
            time.sleep(0.05)

    def __enter__(self):
        self.klasor.mkdir(parents=True, exist_ok=True)
        os.chmod(self.klasor, 0o755)
        try:
            self._calistir("bash", BURASI / "ag.sh", "kur", self.arayuz, *self.kosul)
            self._baslat("tcpdump", "-i", "o33kayit", "-U", "--immediate-mode", "-s", "128", "-Z", "root", "-w",
                         self.klasor / "trafik.pcap", cikti="tcpdump.log", hazir="listening on")
            self._baslat("mosquitto", "-v", "-c", BURASI / "mosquitto.conf",
                         cikti="mosquitto.log", hazir="running")
            # Abone aynı makinede, lo üzerinden dinler; netem'e ve sayıma girmez.
            self._abone()
            self._baslat(sys.executable, "-u", BURASI / "coap_sunucu.py",
                         self.klasor / "coap.tsv", cikti="coap.log", hazir="HAZIR")
        except BaseException:
            self._kapat()
            raise
        return self

    def _abone(self):
        with (self.klasor / "mqtt.tsv").open("w") as f:
            self.surecler.append(subprocess.Popen(
                [*self.on, "mosquitto_sub", "-h", "127.0.0.1", "-i", "kayit", "-q", "1",
                 "-t", "s/env/t", "-F", "%U\t%p"], stdout=f))
        bitis = time.monotonic() + 10
        while "Sending SUBACK to kayit" not in (self.klasor / "mosquitto.log").read_text():
            if time.monotonic() > bitis:
                raise RuntimeError("MQTT kaydı başlamadı")
            time.sleep(0.05)

    def _kapat(self):
        for s in reversed(self.surecler):
            if s.poll() is None:
                s.send_signal(signal.SIGINT)
        for s in reversed(self.surecler):
            try:
                s.wait(5)
            except subprocess.TimeoutExpired:
                s.kill()
                s.wait()
        self.surecler = []
        subprocess.run([*self.on, "bash", str(BURASI / "ag.sh"), "sil", self.arayuz], check=False)

    def __exit__(self, tur, *_):
        try:
            if tur is None:
                time.sleep(0.5)  # yoldaki son paketler
                olen = [s.args for s in self.surecler if s.poll() is not None]
                if olen:
                    raise RuntimeError(f"Koşu sırasında kapanan süreç: {olen}")
                netem = {yon: netem_say(self._calistir("tc", "-s", "-j", "qdisc", "show", "dev", d))
                         for yon, d in (("giden", "o33gelen"), ("gelen", self.arayuz))}
        finally:
            self._kapat()
        if tur is None:
            gunluk = (self.klasor / "tcpdump.log").read_text()
            if "0 packets dropped by kernel" not in gunluk:
                raise RuntimeError(f"Trafik kaydı eksik: {gunluk}")
            trafik = pcap_say((self.klasor / "trafik.pcap").read_bytes())
            sayilan = sum(t["paket"] for t in trafik.values())
            gecmesi_gereken = sum(n["gecen"] + n["dusen"] for n in netem.values())
            if sayilan != gecmesi_gereken:
                raise RuntimeError(f"Trafik kaydı eksik: {sayilan} / {gecmesi_gereken} paket")
            self.sonuc = {
                "varis": {p: varislar(self.klasor / f"{p}.tsv") for p in ("mqtt", "coap")},
                "trafik": trafik, "netem": netem}
