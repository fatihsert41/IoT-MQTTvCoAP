import {sayi} from './grafik.js';

const OLCUM = [
  ['Akım', 'mA', 2, r => r.akim_uA / 1000, '#c49aff'],
  ['Gerilim', 'V', 3, r => r.gerilim_mV / 1000, '#62d9ad'],
  ['Güç', 'mW', 2, r => r.enerji_nJ / r.sure_us, '#e6d374'],
  ['En yüksek akım', 'mA', 2, (_, v) => v.en_yuksek_uA / 1000, '#c49aff'],
  ['Toplanan enerji', 'mJ', 2, (_, v) => v.enerji_nJ / 1e6],
  ['Örnek hızı', 'örnek/s', 0, r => r.ornek * 1e6 / r.sure_us],
];
const api = 'api/arduino', baslik = {'Content-Type': 'application/json'};
const json = async (istek, birak = false) => {
  const y = await fetch(api, {method: 'POST', headers: baslik, body: JSON.stringify(istek),
    ...(birak ? {keepalive: true} : {signal: AbortSignal.timeout(1600)})});
  const v = await y.json();
  if (!y.ok) throw Error(v.hata);
  return v;
};

function grafik(kutu, [ad, birim, ondalik, deger, renk]) {
  kutu.innerHTML = `<h2>${ad} (${birim})</h2><svg viewBox="0 0 360 128" role="img" aria-label="${ad}, son 60 saniye">
    <path d="M54 16H348M54 54H348M54 92H348" stroke="var(--cizgi2)" fill="none"/>
    <text x="54" y="114" text-anchor="middle">−60 s</text><text x="201" y="114" text-anchor="middle">−30 s</text><text x="348" y="114" text-anchor="end">0 s</text>
    <text x="48" y="20" text-anchor="end"></text><text x="48" y="96" text-anchor="end"></text>
    <path class="iz" fill="none" stroke="${renk}" stroke-width="2" stroke-linecap="round"/>
    <line class="cetvel" y1="16" y2="92" stroke="var(--yazi3)" visibility="hidden"/>
    </svg><p class="not" aria-hidden="true">Değer için grafiğin üzerine gel.</p>`;
  const svg = kutu.querySelector('svg'), iz = svg.querySelector('.iz'), cetvel = svg.querySelector('.cetvel');
  const [ust, alt] = [...svg.querySelectorAll('text')].slice(-2);
  const ipucu = kutu.querySelector('p');
  let noktalar = [], imlec;
  const goster = () => {
    const p = imlec == null ? null : noktalar.reduce((en, n) => {
      const uzaklik = Math.abs(n.x - imlec);
      return uzaklik <= 3 && (!en || uzaklik < Math.abs(en.x - imlec)) ? n : en;
    }, null);
    cetvel.setAttribute('visibility', p ? 'visible' : 'hidden');
    if (p) for (const x of ['x1', 'x2']) cetvel.setAttribute(x, p.x);
    ipucu.textContent = p ? `${sayi(p.v, ondalik, birim)} · ${sayi(p.yas, 1, 's önce')}`
      : imlec == null ? 'Değer için grafiğin üzerine gel.' : 'Bu aralıkta veri yok.';
  };
  svg.onpointermove = o => {
    const r = svg.getBoundingClientRect();
    imlec = 360 * (o.clientX - r.left) / r.width;
    goster();
  };
  svg.onpointerleave = () => { imlec = undefined; goster(); };
  return (satirlar, son) => {
    noktalar = satirlar.map(r => ({sira: r.sira, yas: Math.max(0, son - r.bilgisayar_s), v: deger(r)}))
      .filter(p => p.yas <= 60).map(p => ({...p, x: 348 - 294 * p.yas / 60}));
    const degerler = noktalar.map(p => p.v), min = Math.min(...degerler), max = Math.max(...degerler);
    const pay = (max - min) * .08 || 10 ** -ondalik;
    const a = min - pay, b = max + pay;
    ust.textContent = noktalar.length ? sayi(b, ondalik) : '—';
    alt.textContent = noktalar.length ? sayi(a, ondalik) : '—';
    iz.setAttribute('d', noktalar.map((p, i) => {
      const once = noktalar[i - 1], y = (92 - 76 * (p.v - a) / (b - a)).toFixed(2);
      const yer = `${p.x.toFixed(2)},${y}`;
      return once && p.sira === once.sira + 1 && once.yas - p.yas <= .5 ? `L${yer}` : `M${yer}h.01`;
    }).join(''));
    goster();
  };
}

export function arduinoEkrani(ekran) {
  ekran.innerHTML = `<div class="sayfa"><h1>Canlı Arduino</h1><p>Uno ve INA219 ölçümleri</p></div>
    <section class="kart arduino-durum">
      <p id="arduino-durum" role="status"></p>
      <p id="arduino-port" class="not"></p><p id="arduino-yas" class="not"></p>
      <div class="arac">
        <label hidden><span class="etiket">Uno portu</span><select id="arduino-sec"></select></label>
        <button type="button" class="dugme" id="arduino-bag">Bağlan</button>
        <button type="button" class="dugme ikincil" id="arduino-don" disabled>Görüntüyü dondur</button>
        <button type="button" class="dugme ikincil" id="arduino-csv" disabled>CSV indir</button>
      </div>
      <p class="not">Resmî deney kaydı için <code>hardware.enerji kaydet</code> kullan. Bu CSV önizleme içindir.</p>
    </section>
    <div id="arduino-veri"><div class="izgara uc arduino-olcum">${OLCUM.map(([ad, birim, , , renk]) =>
      `<section class="kart rakam"><h3>${ad}</h3><strong${renk ? ` style="color:${renk}"` : ''}><span>—</span><small>${birim}</small></strong></section>`).join('')}</div>
    <p id="arduino-sayac" class="not"></p>
    <div class="izgara arduino-grafikler">${OLCUM.slice(0, 3).map(() => '<section class="kart"></section>').join('')}</div></div>`;
  const $ = s => ekran.querySelector(s), bag = $('#arduino-bag'), don = $('#arduino-don'), csv = $('#arduino-csv'), sec = $('#arduino-sec');
  const gostergeler = [...ekran.querySelectorAll('.arduino-olcum strong span')];
  const grafikler = [...ekran.querySelectorAll('.arduino-grafikler section')].map((k, i) => grafik(k, OLCUM[i]));
  const durum = $('#arduino-durum'), port = $('#arduino-port'), yas = $('#arduino-yas'), veri = $('#arduino-veri');
  let v, satirlar = [], donuk, aktif, secilen, gizliBirak;
  let isteniyor = true, kapandi = false, birakiliyor = false;
  const metin = (e, s) => { if (e.textContent !== s) e.textContent = s; };
  const dugme = () => {
    bag.disabled = birakiliyor;
    bag.textContent = birakiliyor ? 'Bırakılıyor' : isteniyor ? 'Bağlantıyı bırak' : 'Bağlan';
  };
  function yasCiz() {
    const r = (donuk?.satirlar || satirlar).at(-1);
    const yasS = r ? Math.max(0, Date.now() / 1000 - r.bilgisayar_s) : null;
    const canli = !donuk && v?.durum === 'canli' && yasS < 1.5;
    veri.classList.toggle('arduino-eski', !!r && !canli);
    metin(yas, r ? `${canli ? 'Son satır' : 'Son değer'}, ${sayi(yasS, 1, 's önce')}` : 'Son satır —');
  }
  function ciz() {
    const g = donuk?.v || v, sat = donuk?.satirlar || satirlar, r = sat.at(-1);
    yasCiz();
    metin($('#arduino-sayac'), `Kayıp satır ${g?.kayip ?? '—'} · Bozuk satır ${g?.bozuk ?? '—'}`);
    gostergeler.forEach((e, i) => metin(e, r ? sayi(OLCUM[i][3](r, g), OLCUM[i][2]) : '—'));
    don.disabled = csv.disabled = !r;
    // Dondurulunca grafik zamanı da durur.
    for (let i = 0; i < grafikler.length; i++) grafikler[i](sat, donuk?.son || Date.now() / 1000);
  }
  function guncelle(s) {
    if (s.oturum !== v?.oturum || s.durum === 'diger') satirlar = [];
    satirlar = [...satirlar, ...s.satirlar].slice(-600);
    v = s;
    metin(durum, `${s.ad}. ${s.hata ? s.hata + ' · ' : ''}${s.mesaj}`);
    metin(port, `Port ${s.port ?? '—'}`);
    const secenekler = ['cok', 'yok'].includes(s.durum) ? s.portlar : [];
    sec.parentElement.hidden = !secenekler.length;
    if (secenekler.join('\n') !== sec.dataset.portlar) {
      sec.replaceChildren(new Option('Port seç', ''), ...secenekler.map(p => new Option(p, p)));
      sec.dataset.portlar = secenekler.join('\n');
    }
    ciz();
  }
  // Oturum ve sıra gitmezse sunucu bütün satırları yeniden yollar, ekranda ikişer olurlar.
  const birak = a => json({islem: 'birak', istemci: a.kim, oturum: v?.oturum, sira: satirlar.at(-1)?.sira}, true);
  async function yokla(a, islem, secili) {
    if (a !== aktif) return;
    try {
      const s = await json({islem, istemci: a.kim, oturum: v?.oturum, sira: satirlar.at(-1)?.sira,
        ...(secili ? {port: secili} : {})});
      if (a !== aktif) {
        if (islem === 'baglan') birak(a).catch(() => {});
        return;
      }
      guncelle(s);
      if (s.durum === 'diger') { aktif = null; isteniyor = false; dugme(); return; }
      a.zaman = setTimeout(() => yokla(a, s.durum === 'kapali' ? 'baglan' : 'izle',
        s.durum === 'kapali' ? secilen : undefined), 500);
    } catch (h) {
      if (a !== aktif) return;
      if (v) v = {...v, durum: 'kesildi'};
      if (h.message === 'Listeden bir USB portu seç.') secilen = undefined;
      metin(durum, h.message === 'Listeden bir USB portu seç.' ? h.message : 'Panelden yanıt alınamadı. Bağlantı yeniden deneniyor.');
      ciz();
      a.zaman = setTimeout(() => yokla(a, islem, islem === 'baglan' ? secilen : undefined), 500);
    }
  }
  function basla(p) {
    if (document.hidden || kapandi) return;
    aktif = {kim: crypto.randomUUID()};
    metin(durum, 'Bağlanıyor. Uno bekleniyor.');
    yokla(aktif, 'baglan', p);
  }
  async function durdur(beacon = false) {
    const a = aktif;
    if (!a) return;
    aktif = null;
    clearTimeout(a.zaman);
    if (beacon && navigator.sendBeacon(api, new Blob([JSON.stringify({islem: 'birak', istemci: a.kim})], {type: 'application/json'}))) return;
    try {
      const s = await birak(a);
      if (!kapandi && !aktif) guncelle(s);
    } catch {
      if (!kapandi && !aktif) {
        if (v) v = {...v, durum: 'kesildi'};
        metin(durum, 'Panelden yanıt alınamadı. Port birkaç saniye içinde bırakılır.');
        ciz();
      }
    }
  }
  bag.onclick = async () => {
    if (!isteniyor) { isteniyor = true; dugme(); basla(secilen); return; }
    isteniyor = false; birakiliyor = true; dugme();
    await durdur();
    birakiliyor = false; dugme();
  };
  sec.onchange = async () => {
    const p = sec.value;
    if (!p || !isteniyor) return;
    secilen = p;
    sec.disabled = true;
    await durdur();
    if (isteniyor && !aktif) basla(p);
    sec.disabled = false;
  };
  don.onclick = () => {
    donuk = donuk ? null : {v, satirlar, son: Date.now() / 1000};
    don.textContent = donuk ? 'Görüntüyü sürdür' : 'Görüntüyü dondur';
    ciz();
  };
  csv.onclick = () => {
    const g = donuk?.v || v, sat = donuk?.satirlar || satirlar, sutunlar = g.sutunlar;
    const icerik = [sutunlar.join(','), ...sat.map(r => sutunlar.map(k => r[k]).join(','))].join('\r\n') + '\r\n';
    const url = URL.createObjectURL(new Blob([icerik], {type: 'text/csv;charset=utf-8'}));
    const a = document.createElement('a');
    a.href = url; a.download = 'arduino-canli.csv'; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const gizlilik = async () => {
    if (document.hidden) gizliBirak = durdur();
    else {
      await gizliBirak;
      if (isteniyor && !aktif) basla(secilen);
    }
  };
  const ayril = () => durdur(true);
  const donus = o => { if (o.persisted && isteniyor && !aktif) basla(secilen); };
  document.addEventListener('visibilitychange', gizlilik);
  addEventListener('pagehide', ayril);
  addEventListener('pageshow', donus);
  const yasSaati = setInterval(() => { if (!document.hidden) yasCiz(); }, 500);
  ciz(); dugme(); basla();
  return () => {
    kapandi = true;
    clearInterval(yasSaati);
    document.removeEventListener('visibilitychange', gizlilik);
    removeEventListener('pagehide', ayril);
    removeEventListener('pageshow', donus);
    ayril();
  };
}
