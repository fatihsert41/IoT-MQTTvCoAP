import {kacis, sayi} from './grafik.js';

const PROTOKOLLER = [
  {id: 'MQTT_QOS1', anahtar: 'mqtt', ad: 'MQTT QoS 1'},
  {id: 'COAP_CON_AYARLI', anahtar: 'coap', ad: 'CoAP CON'},
];
const DURUM = {
  baslatiliyor: 'Başlatılıyor',
  hazirlaniyor: 'Hazırlanıyor',
  olculuyor: 'Ölçülüyor',
  dogrulaniyor: 'Sonuç doğrulanıyor',
  tamamlandi: 'Tamamlandı',
  hata: 'Ölçüm durdu',
};

function medyan(degerler) {
  const d = degerler.filter(Number.isFinite).sort((a, b) => a - b);
  if (!d.length) return null;
  return (d[Math.floor((d.length - 1) / 2)] + d[Math.floor(d.length / 2)]) / 2;
}

function sonucKarti(protokol, sonuc, tekrar) {
  const R = sonuc.filter(r => r.protokol === protokol.id);
  const teslim = R.reduce((n, r) => n + r.teslim, 0);
  const gonderilen = R.reduce((n, r) => n + r.gonderilen, 0);
  return `<div class="kart esp-protokol ${protokol.anahtar}">
    <h3>${protokol.ad}</h3><p class="not">${R.length}/${tekrar} koşu tamamlandı</p>
    <dl class="esp-sayaclar"><div><dt>Teslim</dt><dd>${gonderilen ? `${teslim} / ${gonderilen}` : '—'}</dd></div>
    <div><dt>Onay p95</dt><dd>${sayi(medyan(R.map(r => r.islem_p95_ms)), 1, 'ms')}</dd></div>
    <div><dt>Enerji / mesaj</dt><dd>${sayi(medyan(R.map(r => r.enerji_mj_mesaj)), 2, 'mJ')}</dd></div></dl></div>`;
}

function satirlar(sonuc) {
  if (!sonuc.length) return '';
  return `<div class="tablo"><table aria-label="Canlı koşu sonuçları">
    <thead><tr><th scope="col">Tekrar</th><th scope="col">Protokol</th><th scope="col">Teslim</th>
    <th scope="col">Onay</th><th scope="col">Onay p95</th><th scope="col">Enerji / mesaj</th></tr></thead>
    <tbody>${sonuc.map(r => `<tr><td>${sayi(r.tekrar)}</td><td>${PROTOKOLLER.find(p => p.id === r.protokol)?.ad ?? '—'}</td>
      <td>${sayi(r.teslim)} / ${sayi(r.gonderilen)}</td><td>${sayi(r.onaylanan)}</td>
      <td>${sayi(Number.isFinite(r.islem_p95_ms) ? r.islem_p95_ms : null, 1, 'ms')}</td>
      <td>${sayi(Number.isFinite(r.enerji_mj_mesaj) ? r.enerji_mj_mesaj : null, 2, 'mJ')}</td></tr>`).join('')}</tbody>
    </table></div>`;
}

function gucGrafigi(v) {
  const seriler = PROTOKOLLER.flatMap(protokol => {
    const canli = v.grafik?.protokol === protokol.anahtar;
    const g = canli ? v.grafik : v.grafikler?.[protokol.anahtar];
    const p = Array.isArray(g?.noktalar) ? g.noktalar.filter(n => Array.isArray(n) &&
      Number.isFinite(n[0]) && Number.isFinite(n[1])) : [];
    return p.length ? [{...protokol, p, tekrar: g.tekrar, canli}] : [];
  });
  if (!seriler.length) return '<section class="kart esp-grafik"><h3>MQTT ve CoAP güç grafiği</h3><p class="not">Uno ölçüm gönderdiğinde çizilir.</p></section>';
  const noktalar = seriler.flatMap(s => s.p);
  const bas = Math.floor(Math.min(...noktalar.map(p => p[0])));
  const son = Math.max(bas + 1, Math.ceil(Math.max(...noktalar.map(p => p[0]))));
  const degerler = noktalar.map(([, y]) => y);
  const alt = Math.floor((Math.min(...degerler) - 5) / 10) * 10;
  const ust = Math.ceil((Math.max(...degerler) + 5) / 10) * 10;
  const x = t => 62 + 768 * (t - bas) / (son - bas);
  const y = w => 170 - 144 * (w - alt) / (ust - alt);
  const izgara = [alt, (alt + ust) / 2, ust].map(w =>
    `<line x1="62" x2="830" y1="${y(w)}" y2="${y(w)}"/><text x="50" y="${y(w) + 4}" text-anchor="end">${sayi(w)}</text>`).join('');
  return `<section class="kart esp-grafik"><h3>MQTT ve CoAP güç grafiği</h3>
    <div class="esp-grafik-lejant">${seriler.map(s => `<span class="${s.anahtar}"><i></i>${s.ad} · tekrar ${sayi(s.tekrar)}${s.canli && v.kosu ? ' · son ölçüm' : ''}</span>`).join('')}</div>
    <svg viewBox="0 0 860 226" role="img" aria-label="MQTT ve CoAP için aynı eksende Uno güç ölçümleri">
      <text x="12" y="14">Güç (mW)</text>${izgara}
      ${seriler.map(s => {
        const renk = s.anahtar === 'mqtt' ? 'var(--turuncu)' : 'var(--mavi)';
        return `<polyline stroke="${renk}" points="${s.p.map(([t, w]) => `${x(t)},${y(w)}`).join(' ')}"/>
          <circle cx="${x(s.p.at(-1)[0])}" cy="${y(s.p.at(-1)[1])}" r="3" fill="${renk}"/>`;
      }).join('')}
      ${Array.from({length: 5}, (_, i) => {
        const t = bas + (son - bas) * i / 4;
        return `<text x="${x(t)}" y="194" text-anchor="middle">${sayi(t, 1)}</text>`;
      }).join('')}
      <text x="446" y="218" text-anchor="middle">Koşu başlangıcından itibaren (s)</text>
    </svg>
    <p class="not">${seriler.length === 2 ? 'Çizgiler iki protokolün son ölçümlerini aynı ölçekte gösterir.' : 'Diğer protokol ölçüm verdiğinde ikinci çizgi eklenir.'} Grafik anlık gücü, sonuç kartları ise koşu boyunca teslim edilen mesaj başına enerjiyi gösterir.</p></section>`;
}

function yorum(sonuc) {
  const mqtt = sonuc.filter(r => r.protokol === 'MQTT_QOS1');
  const coap = sonuc.filter(r => r.protokol === 'COAP_CON_AYARLI');
  const ortak = new Set(mqtt.map(r => r.tekrar).filter(t => coap.some(r => r.tekrar === t)));
  if (!ortak.size) return 'İlk MQTT–CoAP çifti tamamlanınca sonuçlar karşılaştırılır.';
  const gruplar = [mqtt, coap].map(R => R.filter(r => ortak.has(r.tekrar)));
  const cumle = (alan, ad, birim, ondalik) => {
    const [m, c] = gruplar.map(R => medyan(R.map(r => r[alan])));
    if (m == null || c == null) return '';
    const fark = Math.abs(m - c);
    return fark < 10 ** -ondalik / 2 ? `${ad} iki protokolde aynı yuvarlandı.`
      : `${m < c ? 'MQTT QoS 1' : 'CoAP CON'} için ${ad.toLocaleLowerCase('tr-TR')} medyanı ${sayi(fark, ondalik, birim)} daha düşük.`;
  };
  return [
    `${ortak.size} tamamlanmış çiftin karşılaştırması.`,
    cumle('enerji_mj_mesaj', 'Enerji / mesaj', 'mJ', 2),
    cumle('islem_p95_ms', 'Onay p95', 'ms', 1),
  ].filter(Boolean).join(' ');
}

function ciz(v) {
  if (v.durum === 'baslatiliyor') {
    return '<p class="uyari" role="status">Uno ve WSL bağlantısı hazırlanıyor…</p>';
  }
  if (v.durum === 'bekliyor') {
    return '<section class="kart esp-canli"><h2>Canlı karşılaştırma</h2><p class="not">Sunum koşusu başlatıldığında teslim ve Uno ölçümleri burada görünür.</p></section>';
  }
  const aktif = ['hazirlaniyor', 'olculuyor', 'dogrulaniyor'].includes(v.durum);
  const eski = aktif && Date.now() - v.zaman_ms > 15_000;
  const sonuc = v.sonuc ?? [];
  const k = aktif ? v.kosu : null;
  const p = PROTOKOLLER.find(a => a.anahtar === k?.protokol);
  const canli = v.durum === 'olculuyor' && !eski;
  return `<section class="esp-canli">
    <div class="kart esp-oturum"><div><h2>Canlı karşılaştırma</h2>
    <p class="not">${sayi(v.tekrar)} karşılaştırma · protokol başına ${sayi(v.adet)} mesaj · %${sayi(v.kayip_yuzde)} kayıp · ${sonuc.length}/${v.tekrar * 2} koşu</p></div>
    <strong class="esp-durum" role="status">${eski ? 'Son veri 15 saniyeden eski' : DURUM[v.durum] ?? 'Bekliyor'}</strong></div>
    ${k && p ? `<div class="kart esp-protokol ${p.anahtar}"><h3>${p.ad} · tekrar ${sayi(k.tekrar)}${k.deneme > 1 ? `, girişim ${sayi(k.deneme)}` : ''}</h3>
      <progress aria-label="Sunucuya ulaşan mesajlar" value="${Number(k.teslim)}" max="${Number(v.adet)}"></progress>
      <dl class="esp-sayaclar"><div><dt>Sunucuda teslim</dt><dd>${sayi(k.teslim)} / ${sayi(v.adet)}</dd></div>
      <div><dt>Anlık akım</dt><dd>${sayi(canli ? k.akim_ma : null, 1, 'mA')}</dd></div>
      <div><dt>Anlık güç</dt><dd>${sayi(canli ? k.guc_mw : null, 1, 'mW')}</dd></div></dl></div>` : ''}
    ${v.hata ? `<p class="uyari" role="alert">${kacis(v.hata)}</p>` : ''}
    <div class="izgara iki">${PROTOKOLLER.map(p => sonucKarti(p, sonuc, v.tekrar)).join('')}</div>
    <p class="not esp-yorum">${yorum(sonuc)}</p>
    ${gucGrafigi(v)}
    ${sonuc.length ? `<details class="kart esp-ayrinti"><summary>Koşu ayrıntıları</summary>${satirlar(sonuc)}</details>` : ''}
    </section>`;
}

export function espCanliEkrani(kap) {
  kap.innerHTML = `<form class="kart esp-ayar">
    <label><span class="etiket">ESP32 IP adresi</span><input name="esp32" placeholder="172.20.10.2" required autocomplete="off" spellcheck="false"></label>
    <label><span class="etiket">Uno portu</span><input name="port" value="COM13" required autocomplete="off" spellcheck="false"></label>
    <label><span class="etiket">Ağ kaybı</span><select name="kayip"><option value="0">%0</option><option value="20">%20</option></select></label>
    <button type="submit" name="islem" value="bul" class="dugme ikincil" formnovalidate
      title="ESP32’yi yeniden ara ve IP adresini doldur" aria-label="Yenile, ESP32’yi yeniden ara">Yenile</button>
    <button type="submit" name="islem" value="kontrol" class="dugme ikincil">Devreyi kontrol et</button>
    <button type="submit" name="islem" value="baslat" class="dugme">5 karşılaştırmayı başlat</button>
    <p class="not esp-kosul" role="status"></p>
  </form><div class="esp-gorunum"></div>`;
  const form = kap.querySelector('form');
  const gosterim = kap.querySelector('.esp-gorunum');
  const mesaj = kap.querySelector('.esp-kosul');
  const dugmeler = [...form.querySelectorAll('button')];
  const bulDugmesi = form.querySelector('[value="bul"]');
  form.elements.esp32.value = sessionStorage.getItem('esp32-adres') ?? '';
  form.elements.port.value = sessionStorage.getItem('esp32-port') ?? 'COM13';
  let zaman, son, istek, kapali = false, gonderiliyor = false, otomatikArandi = false;
  const aktifMi = v => ['baslatiliyor', 'hazirlaniyor', 'olculuyor', 'dogrulaniyor'].includes(v.durum) &&
    (!v.zaman_ms || Date.now() - v.zaman_ms < 20_000);
  function durumCiz(v) {
    const html = ciz(v);
    if (html !== son) {
      const acik = gosterim.querySelector('.esp-ayrinti')?.open;
      gosterim.innerHTML = son = html;
      if (acik && gosterim.querySelector('.esp-ayrinti')) gosterim.querySelector('.esp-ayrinti').open = true;
    }
    for (const b of dugmeler) b.disabled = gonderiliyor || aktifMi(v);
  }
  form.onsubmit = async event => {
    event.preventDefault();
    if (dugmeler.some(b => b.disabled)) return;
    const islem = event.submitter?.value ?? 'kontrol';
    gonderiliyor = true;
    for (const b of dugmeler) b.disabled = true;
    mesaj.textContent = {
      bul: 'ESP32 yerel ağda aranıyor…',
      kontrol: 'USB ve Wi-Fi kontrol ediliyor…',
      baslat: 'Başlatma isteği gönderiliyor…',
    }[islem];
    const f = new FormData(form);
    const esp32 = f.get('esp32').trim(), port = f.get('port').trim().toUpperCase();
    sessionStorage.setItem('esp32-adres', esp32);
    sessionStorage.setItem('esp32-port', port);
    try {
      const yol = {bul: 'api/esp32-bul', kontrol: 'api/esp32-hazirlik', baslat: 'api/esp32-canli'}[islem];
      const r = await fetch(yol, {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(islem === 'bul' ? {son_adres: esp32} : {esp32, port, kayip: Number(f.get('kayip'))}),
      });
      const v = await r.json();
      if (!r.ok) throw Error(v.hata || 'Başlatılamadı.');
      if (kapali) return;
      if (islem === 'bul') {
        form.elements.esp32.value = v.esp32;
        sessionStorage.setItem('esp32-adres', v.esp32);
        mesaj.textContent = `ESP32 bulundu: ${v.esp32}.`;
        for (const b of dugmeler) b.disabled = false;
      } else if (islem === 'kontrol') {
        mesaj.textContent = [
          v.uno ? `Uno ${port} algılandı.` : `Uno ${port} görünmüyor.`,
          v.esp32 ? 'ESP32 Wi-Fi üzerinden yanıt verdi.' : 'ESP32 yanıt vermedi. Hotspot’u ve IP adresini kontrol et.',
          v.esp32_usb ? 'ESP32’nin USB kablosunu çıkar.' : '',
          v.uno && v.esp32 && !v.esp32_usb ? 'INA219 ölçümü koşu başında doğrulanacak.' : '',
        ].filter(Boolean).join(' ');
        for (const b of dugmeler) b.disabled = false;
      } else {
        mesaj.textContent = '';
        durumCiz(v);
      }
    } catch (hata) {
      if (!kapali) {
        mesaj.textContent = hata instanceof TypeError ? 'Panele ulaşılamadı. Bağlantıyı kontrol edip tekrar dene.' : hata.message;
        for (const b of dugmeler) b.disabled = false;
      }
    } finally {
      gonderiliyor = false;
    }
  };
  async function oku() {
    if (kapali) return;
    if (!document.hidden && !gonderiliyor) {
      istek = new AbortController();
      try {
        const cevap = await fetch('api/esp32-canli', {signal: istek.signal});
        if (!cevap.ok) throw Error(cevap.status);
        const v = await cevap.json();
        if (kapali) return;
        durumCiz(v);
        if (!otomatikArandi && !aktifMi(v) && !form.elements.esp32.value) {
          otomatikArandi = true;
          form.requestSubmit(bulDugmesi);
        }
      } catch {
        if (!kapali && !son) gosterim.innerHTML = '<p class="uyari">Canlı ölçüm durumu okunamadı.</p>';
      }
    }
    if (!kapali) zaman = setTimeout(oku, 1000);
  }
  oku();
  return () => { kapali = true; clearTimeout(zaman); istek?.abort(); };
}
