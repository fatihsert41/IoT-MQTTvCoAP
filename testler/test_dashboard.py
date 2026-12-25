from pathlib import Path

import pandas as pd
import pytest

from dashboard.veri import SUTUNLAR, karsilastir, oku, ozetle

KOK = Path(__file__).resolve().parents[1]


def satir(**ek):
    temel = dict(kaynak="esp32", deney="kayip", protokol="MQTT_QOS1", veri_bayt=128, kayip_yuzde=20,
                 rtt_ms=40, bant_kbps=250, aralik_ms=100, tekrar=1, gonderilen=300, teslim=300,
                 onaylanan=299, teslim_p50_ms=30, teslim_p95_ms=90, islem_p50_ms=50,
                 islem_p95_ms=100, bayt_mesaj=300, enerji_mj_mesaj=None)
    return temel | ek


def yaz(yol, *satirlar):
    pd.DataFrame(satirlar, columns=SUTUNLAR).to_csv(yol, index=False)
    return yol


def test_dosya_yoksa_bos(tmp_path):
    assert oku(tmp_path / "yok.csv", "esp32").empty


@pytest.mark.parametrize("ek", [dict(kaynak="simulasyon"), dict(protokol="HTTP"), dict(teslim=301)])
def test_bozuk_veri_reddedilir(tmp_path, ek):
    with pytest.raises(ValueError):
        oku(yaz(tmp_path / "e.csv", satir(**ek)), "esp32")


def test_ozet_medyan_ve_aralik(tmp_path):
    d = oku(yaz(tmp_path / "e.csv", *(satir(tekrar=i, islem_p95_ms=v)
                                      for i, v in enumerate((100, 110, 9000), 1))), "esp32")
    r = ozetle(d, "islem_p95_ms").iloc[0]
    assert (r.deger, r.en_dusuk, r.en_yuksek, r.tekrar) == (110, 100, 9000, 3)


def test_teslim_orani_az_kaybi_gizlemez(tmp_path):
    d = oku(yaz(tmp_path / "e.csv", satir(tekrar=1), satir(tekrar=2),
                satir(tekrar=3, teslim=297)), "esp32")
    assert ozetle(d, "teslim_orani").iloc[0].deger == pytest.approx(100 * 897 / 900)


def test_karsilastirma_ayni_kosulu_esler(tmp_path):
    esp = oku(yaz(tmp_path / "e.csv", satir(islem_p95_ms=150), satir(kayip_yuzde=3)), "esp32")
    sim = oku(yaz(tmp_path / "s.csv", satir(kaynak="simulasyon"),
                  satir(kaynak="simulasyon", kayip_yuzde=0, islem_p95_ms=5),
                  satir(kaynak="simulasyon", deney="aralik", islem_p95_ms=999)), "simulasyon")
    t = karsilastir(sim, esp, "islem_p95_ms").set_index("kayip_yuzde")
    assert t.loc[20, ["simulasyon", "esp32", "fark", "fark_yuzde"]].tolist() == [100, 150, 50, 50]
    assert pd.isna(t.loc[3, "simulasyon"]) and pd.isna(t.loc[3, "fark"])


def test_olculmeyen_enerji_sifir_olmaz(tmp_path):
    d = oku(yaz(tmp_path / "e.csv", satir()), "esp32")
    assert d["enerji_mj_mesaj"].isna().all()
    assert ozetle(d, "enerji_mj_mesaj").empty


def _panel():
    return pytest.importorskip("streamlit.testing.v1").AppTest.from_file(
        str(KOK / "dashboard" / "app.py"), default_timeout=60)


def test_panel_butun_deneylerde_hatasiz_acilir():
    at = _panel().run()
    assert not at.exception and not at.error
    for deney in ("rtt", "boyut", "aralik", "zor", "kayip"):
        at.selectbox[0].select(deney).run()
        assert not at.exception, deney
    assert any("henüz yok" in i.value for i in at.info)


def test_panel_esp32_verisiyle_acilir(tmp_path, monkeypatch):
    """Uydurma ölçüm yalnızca geçici klasörde kullanılır."""
    import dashboard.veri as v
    esp = yaz(tmp_path / "esp32.csv", satir(enerji_mj_mesaj=40), satir(kayip_yuzde=0),
              satir(protokol="COAP_CON_AYARLI", enerji_mj_mesaj=35))
    gercek = v.oku
    monkeypatch.setattr(v, "oku", lambda y, k: gercek(esp if k == "esp32" else y, k))
    import streamlit as st
    st.cache_data.clear()
    at = _panel().run()
    st.cache_data.clear()
    assert not at.exception and not at.error
    assert not any("henüz" in i.value for i in at.info)
