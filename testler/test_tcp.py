"""Seçilen paketler düşürülerek TCP modelinin zamanlaması elle hesapla karşılaştırılır."""
import pytest

from simulasyon.ag import Hat, Olaylar
from simulasyon.tcp import TcpUcu


def baglanti(dusen_giden=(), dusen_gelen=()):
    """RTT 40 ms, hat süresi ihmal edilir, verilen sıradaki paketler düşer."""
    o = Olaylar()

    class Secici(Hat):
        def __init__(self, dusen):
            super().__init__(o, 0, 0, 40, 1e9, 0)
            self.dusen, self.no = set(dusen), 0

        def gonder(self, bayt, is_, *arg):
            self.kayip = 1.0 if self.no in self.dusen else 0.0
            self.no += 1
            super().gonder(bayt, is_, *arg)

    a, b = TcpUcu(o, Secici(dusen_giden), 40), TcpUcu(o, Secici(dusen_gelen), 40)
    a.karsi, b.karsi = b, a
    varis = {}
    b.uygulama = lambda m: varis.setdefault(m, o.simdi)
    a.uygulama = lambda m: None
    return o, a, b, varis


def test_tek_kayip_zamanlayiciyla_toparlanir():
    o, a, _, varis = baglanti(dusen_giden=[0])
    a.gonder(100, "ilk")
    o.calistir(10_000)
    assert varis["ilk"] == pytest.approx(200 + 20, abs=0.1)


def test_ust_uste_kayipta_bekleme_ikiye_katlanir():
    o, a, _, varis = baglanti(dusen_giden=[0, 1, 2])
    a.gonder(100, "ilk")
    o.calistir(10_000)
    assert varis["ilk"] == pytest.approx(200 + 400 + 800 + 20, abs=0.1)


def test_ilerleme_olunca_bekleme_sifirlanir():
    o, a, _, _ = baglanti(dusen_giden=[0, 1, 2])
    a.gonder(100, "ilk")
    o.calistir(10_000)
    assert a.rto == 200


def test_uc_tekrarli_ack_hizli_gonderir_ve_sira_korunur():
    o, a, _, varis = baglanti(dusen_giden=[0])
    for i in range(5):
        o.ekle(i * 5, a.gonder, 100, i)
    o.calistir(10_000)
    # Üçüncü tekrarlı ACK: 15 ms gönderim + 40 ms RTT; yeniden gönderim 20 ms sonra varır.
    assert varis[0] == pytest.approx(15 + 40 + 20, abs=0.1)
    assert list(varis) == [0, 1, 2, 3, 4]
    assert varis[1] == varis[0]  # sıra başı beklemesi


def test_kaybolan_ack_teslimi_geciktirmez():
    o, a, b, varis = baglanti(dusen_gelen=[0])
    a.gonder(100, "ilk")
    o.calistir(10_000)
    assert varis["ilk"] == pytest.approx(20, abs=0.1)
    assert a.hat.bayt == 2 * 140  # gönderici yine de bir kez tekrarlar
    assert a.onaylanan == b.beklenen == 1


def test_pencere_kapaliyken_kucuk_mesajlar_birlesir():
    o, a, _, varis = baglanti()
    a.pencere = 1.0
    for i in range(6):
        a.gonder(100, i)
    o.calistir(10_000)
    assert list(varis) == list(range(6))
    assert a.hat.bayt == (40 + 100) + (40 + 500)
