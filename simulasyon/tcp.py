"""Sadeleştirilmiş TCP Reno ucu.

Sıralı teslim, birikimli ACK, RFC 6298 zamanlayıcısı, üç tekrarlı ACK ile hızlı
yeniden gönderme ve tıkanıklık penceresi vardır. Mesaj beklemeden gönderilir;
pencere kapalıysa biriken küçük mesajlar tek segmentte birleşir. SACK, gecikmeli
ACK ve TCP seçenekleri yoktur.
"""
from collections import deque

BASLIK = 40  # IPv4 + TCP
MSS = 1460
RTO_EN_AZ = 200.0
RTO_EN_COK = 60_000.0


class TcpUcu:
    def __init__(self, olaylar, hat, ilk_rtt_ms):
        self.o, self.hat = olaylar, hat
        self.karsi = None
        self.uygulama = None  # sıralı gelen her mesaj için çağrılır
        # gönderen
        self.kuyruk = deque()  # henüz gönderilmemiş (bayt, mesaj)
        self.segmentler = []  # gönderilmiş (bayt, [mesajlar])
        self.onaylanan = 0
        self.siradaki = 0
        self.zaman = {}  # RTT ölçümü süren segmentler
        self.pencere, self.esik = 10.0, float("inf")
        self.tekrarli_ack = 0
        self.toparlanma = 0
        self.srtt, self.rttvar = ilk_rtt_ms, ilk_rtt_ms / 2
        self.rto = max(RTO_EN_AZ, self.srtt + 4 * self.rttvar)
        self.zamanlayici = 0
        # alan
        self.beklenen = 0
        self.erken = {}
        self.ack_gitti = False

    # --- gönderen
    def gonder(self, bayt, mesaj):
        self.kuyruk.append((bayt, mesaj))
        self._yeni_gonder()

    def _yeni_gonder(self):
        while self.kuyruk and self.siradaki - self.onaylanan < int(self.pencere):
            bayt, mesaj = self.kuyruk.popleft()
            mesajlar = [mesaj]
            while self.kuyruk and bayt + self.kuyruk[0][0] <= MSS:
                ek, mesaj = self.kuyruk.popleft()
                bayt += ek
                mesajlar.append(mesaj)
            self.segmentler.append((bayt, mesajlar))
            self.zaman[self.siradaki] = self.o.simdi
            self._yolla(self.siradaki)
            self.siradaki += 1
            if self.siradaki - self.onaylanan == 1:
                self._kur()

    def _yolla(self, no):
        bayt, mesajlar = self.segmentler[no]
        self.ack_gitti = True  # veri segmenti ACK'yi de taşır
        self.hat.gonder(BASLIK + bayt, self.karsi.geldi, no, mesajlar, self.beklenen)

    def _tekrar_yolla(self):
        # Karn kuralı. Arkada bekleyenlerin süresi de kayıp beklemesini içerir,
        # bu yüzden süren bütün RTT ölçümleri iptal edilir.
        self.zaman.clear()
        self._yolla(self.onaylanan)

    def _kur(self):
        self.zamanlayici += 1
        if self.onaylanan < self.siradaki:
            self.o.ekle(self.o.simdi + self.rto, self._sure_doldu, self.zamanlayici)

    def _sure_doldu(self, kurulum):
        if kurulum != self.zamanlayici:
            return
        self.esik = max((self.siradaki - self.onaylanan) / 2, 2.0)
        self.pencere = 1.0
        self.toparlanma, self.tekrarli_ack = self.siradaki, 0
        self.rto = min(self.rto * 2, RTO_EN_COK)
        self._tekrar_yolla()
        self._kur()

    def _ack(self, ack, saf):
        if ack > self.onaylanan:
            yeni = ack - self.onaylanan
            ornek = self.zaman.get(ack - 1)
            for no in range(self.onaylanan, ack):
                self.zaman.pop(no, None)
            self.onaylanan, self.tekrarli_ack = ack, 0
            if ornek is not None:
                olcum = self.o.simdi - ornek
                self.rttvar = 0.75 * self.rttvar + 0.25 * abs(self.srtt - olcum)
                self.srtt = 0.875 * self.srtt + 0.125 * olcum
            # Linux ve lwIP gibi: ilerleme olunca üstel bekleme sıfırlanır.
            self.rto = max(RTO_EN_AZ, self.srtt + 4 * self.rttvar)
            self.pencere += yeni if self.pencere < self.esik else yeni / self.pencere
            if ack < self.toparlanma:
                self._tekrar_yolla()  # NewReno: sıradaki boşluğu da doldur
            self._kur()
            self._yeni_gonder()
        elif saf and ack == self.onaylanan < self.siradaki:
            self.tekrarli_ack += 1
            if self.tekrarli_ack == 3 and ack >= self.toparlanma:
                self.esik = max((self.siradaki - self.onaylanan) / 2, 2.0)
                self.pencere = self.esik
                self.toparlanma = self.siradaki
                self._tekrar_yolla()
                self._kur()

    # --- alan
    def geldi(self, no, mesajlar, ack):
        self.ack_gitti = False
        self._ack(ack, saf=False)
        if no >= self.beklenen:
            self.erken[no] = mesajlar
            while self.beklenen in self.erken:
                gelenler = self.erken.pop(self.beklenen)
                self.beklenen += 1
                self.ack_gitti = False
                for m in gelenler:
                    self.uygulama(m)
        if not self.ack_gitti:
            self.hat.gonder(BASLIK, self.karsi.ack_geldi, self.beklenen)

    def ack_geldi(self, ack):
        self._ack(ack, saf=True)
