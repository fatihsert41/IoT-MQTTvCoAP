"""Olay sırası ve tek yönlü bağlantı."""
import heapq
import random


class Olaylar:
    def __init__(self):
        self.simdi = 0.0
        self._sira = 0
        self._yigin = []

    def ekle(self, zaman, is_, *arg):
        self._sira += 1
        heapq.heappush(self._yigin, (zaman, self._sira, is_, arg))

    def calistir(self, bitis):
        while self._yigin and self._yigin[0][0] <= bitis:
            self.simdi, _, is_, arg = heapq.heappop(self._yigin)
            is_(*arg)


class Hat:
    """Bir yön: bant genişliği kuyruğu, yayılma gecikmesi, oynama ve rastgele kayıp.

    Kayıp paket de hattı meşgul eder ve bayt sayımına girer. Paketler sırasını korur.
    """

    def __init__(self, olaylar, tohum, kayip, rtt_ms, bant_kbps, oynama_ms):
        self.o = olaylar
        self.r = random.Random(tohum)
        self.kayip = kayip
        self.gecikme = rtt_ms / 2
        self.bant = bant_kbps
        self.oynama = oynama_ms
        self.bosalma = 0.0
        self.son_varis = 0.0
        self.bayt = 0

    def gonder(self, bayt, is_, *arg):
        self.bayt += bayt
        self.bosalma = max(self.o.simdi, self.bosalma) + bayt * 8 / self.bant
        kayboldu = self.r.random() < self.kayip
        oynama = self.r.gauss(0, self.oynama)
        if kayboldu:
            return
        self.son_varis = max(self.son_varis, self.bosalma + max(0.1, self.gecikme + oynama))
        self.o.ekle(self.son_varis, is_, *arg)
