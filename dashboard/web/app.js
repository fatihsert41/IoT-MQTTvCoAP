import {cizgi, gizle, kacis, oran, ornek, satirlar, sayi} from './grafik.js';
import {sahne} from './sahne.js';
import {devreEkrani} from './devre.js';
import {yolEkrani} from './yol.js';
import {arduinoEkrani} from './canli.js';
import {espCanliEkrani} from './esp32-canli.js';

// CoAP mavi, MQTT turuncu. Aile içindeki ayarlar ton, kesik çizgi ve işaretle ayrılır.
const STIL = {
  COAP_NON: {renk: '#a8d6ff', kesik: '2 5', sekil: 'ucgen'},
  COAP_CON_AYARLI: {renk: '#3d9bff', kesik: '', sekil: 'daire'},
  COAP_CON_RFC: {renk: '#3565c8', kesik: '8 5', sekil: 'kare'},
  MQTT_QOS0: {renk: '#ffd3a8', kesik: '2 5', sekil: 'ucgen'},
  MQTT_QOS1: {renk: '#ec7a30', kesik: '', sekil: 'daire'},
  MQTT_QOS2: {renk: '#c0561c', kesik: '8 5', sekil: 'kare'},
};
const DENEY = {
  kayip: {ad: 'Paket kaybı', x: 'kayip_yuzde', eksen: 'Paket kaybı (%)', yaz: v => `%${sayi(v)} kayıp`},
  rtt: {ad: 'Ağ gecikmesi', x: 'rtt_ms', eksen: 'Gidiş dönüş süresi (ms)', yaz: v => `${sayi(v)} ms RTT`, log: true},
  boyut: {ad: 'Veri boyutu', x: 'veri_bayt', eksen: 'Veri boyutu (bayt)', yaz: v => `${sayi(v)} B veri`, log: true},
  aralik: {ad: 'Gönderim aralığı', x: 'aralik_ms', eksen: 'İki mesaj arası (ms)', yaz: v => `${sayi(v)} ms aralık`, log: true},
  zor: {ad: 'Kötü bağlantı'},
};
const KOSUL = {veri_bayt: v => `${sayi(v)} B veri`, kayip_yuzde: v => `%${sayi(v)} kayıp`, rtt_ms: v => `${sayi(v)} ms RTT`, bant_kbps: v => `${sayi(v)} kbps`, aralik_ms: v => `${sayi(v)} ms aralık`};
const GECIKME = ['teslim_p95_ms', 'islem_p95_ms', 'islem_p50_ms'];
const SIM_OLCUT = ['islem_p95_ms', 'teslim_p95_ms', 'islem_p50_ms', 'teslim_orani', 'bayt_mesaj'];

let V, arduinoKapat, espKapat, veriHatasi;
const D = {kayip: 20, deney: 'kayip', olcut: 'islem_p95_ms', acik: new Set(Object.keys(STIL)), aralik: false,
  a: 'COAP_CON_AYARLI', b: 'MQTT_QOS1', vsOlcut: 'islem_p95_ms', espOlcut: 'islem_p95_ms', canliSeri: new Set(['COAP_CON_AYARLI', 'MQTT_QOS1']),
  kosul: {veri_bayt: 128, kayip_yuzde: 20, rtt_ms: 40, bant_kbps: 250, aralik_ms: 100}, tohum: 0, canli: null,
  secim: {kosul: 'kayip:20', oncelik: 'islem_p95_ms', teslim: 99, onay: true}};
const ekran = document.getElementById('ekran'), $ = (s, k = ekran) => k.querySelector(s);
const proto = p => ({id: p, ad: V.adlar[p], ...STIL[p]});
const P = () => Object.keys(V.adlar);
const kim = p => `<span class="kim">${ornek(STIL[p])}${kacis(V.adlar[p])}</span>`;
const yaz = (o, v) => sayi(v, V.olcutler[o].ondalik, V.olcutler[o].birim);
const birimli = o => `${V.olcutler[o].ad} (${V.olcutler[o].birim})`;
const kosulYaz = (r, haric) => Object.entries(KOSUL).filter(([k]) => k !== haric).map(([k, f]) => f(r[k])).join(', ');
const secenek = (dizi, secili, ad) => dizi.map(k => `<option value="${k}"${k === secili ? ' selected' : ''}>${kacis(ad(k))}</option>`).join('');
const dugmeler = (dizi, secili, ad) => dizi.map(k => `<button type="button" data-v="${k}" aria-pressed="${k == secili}">${kacis(ad(k))}</button>`).join('');
const cipler = acik => P().map(p => `<button type="button" data-p="${p}" aria-pressed="${acik.has(p)}">${ornek(STIL[p])}${kacis(V.adlar[p])}</button>`).join('');
const tablo = (bas, sat) => `<div class="tablo"><table><thead><tr>${bas.map(b => `<th scope="col">${kacis(b)}</th>`).join('')}</tr></thead><tbody>${sat.map(s => `<tr>${s.map(h => `<td>${h}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;

/** Düğme grubunu bağlar; seçim değişince geri çağırır. */
function bagla(kap, geri) {
  kap.addEventListener('click', o => {
    const b = o.target.closest('button'); if (!b) return;
    if (b.dataset.v !== undefined) { for (const x of kap.children) x.setAttribute('aria-pressed', x === b); geri(b.dataset.v); }
    else geri(b.dataset.p, b);
  });
}
function cipBagla(kap, acik, geri) {
  bagla(kap, (p, b) => {
    if (acik.has(p)) { if (acik.size === 1) return; acik.delete(p); } else acik.add(p);
    b.setAttribute('aria-pressed', acik.has(p)); geri();
  });
}

const EKRAN = {
  ozet: ['Özet', () => {
    ekran.innerHTML = `<section class="kahraman"><div>
      <h1>Aynı mesaj, <em>iki yol.</em></h1>
      <p class="alt">Bir sensörün verisini MQTT veya CoAP ile gönderince ne kadar gecikir, kaçı ulaşır, ağda ne kadar yer kaplar?</p>
      <span class="etiket" id="ke">Paket kaybı</span><div class="secim" role="group" aria-labelledby="ke">${dugmeler([0, 2, 5, 10, 15, 20, 25], D.kayip, k => '%' + k)}</div></div>
      <figure class="sahne"><canvas aria-label="MQTT ve CoAP paketlerinin temsili akışı"></canvas><figcaption>Temsili canlandırma. MQTT'de kayıp mesaj arkadakileri de bekletir, CoAP'ta bekletmez.</figcaption></figure></section><div id="icerik"></div>`;
    const ciz = sahne($('canvas'), () => D.kayip);
    bagla($('.secim'), v => { D.kayip = +v; ozetCiz(); ciz?.(); });
    ozetCiz();
  }],
  deneyler: ['Deneyler', () => {
    ekran.innerHTML = `<div class="sayfa"><h1>Deneyler</h1><p>Her deneyde tek bir koşul değişir, diğerleri sabit kalır.</p></div>
      <div class="arac"><div><span class="etiket" id="de">Değişen koşul</span><div class="secim" role="group" aria-labelledby="de">${dugmeler(Object.keys(DENEY), D.deney, k => DENEY[k].ad)}</div></div>
      <label id="ol"><span class="etiket">Ölçüm</span><select>${secenek(SIM_OLCUT, D.olcut, o => V.olcutler[o].ad)}</select></label>
      <label class="anahtar"><input type="checkbox"${D.aralik ? ' checked' : ''}>Tekrarlar arasındaki fark</label></div>
      <div class="arac protokoller" role="group" aria-label="Protokoller">${cipler(D.acik)}</div><section class="kart" id="icerik"></section>`;
    bagla($('.secim'), v => { D.deney = v; deneyCiz(); });
    $('select').onchange = o => { D.olcut = o.target.value; deneyCiz(); };
    $('.anahtar input').onchange = o => { D.aralik = o.target.checked; deneyCiz(); };
    cipBagla($('.protokoller'), D.acik, deneyCiz);
    deneyCiz();
  }],
  karsi: ['Karşı karşıya', () => {
    ekran.innerHTML = `<div class="sayfa"><h1>Karşı karşıya</h1><p>İki ayar seç. Çubuk, o koşulda daha iyi olan tarafa uzar.</p></div>
      <div class="arac"><label><span class="etiket">Birinci</span><select id="sa">${secenek(P(), D.a, p => V.adlar[p])}</select></label>
      <label><span class="etiket">İkinci</span><select id="sb">${secenek(P(), D.b, p => V.adlar[p])}</select></label>
      <label><span class="etiket">Ölçüm</span><select id="so">${secenek(SIM_OLCUT.filter(o => o !== 'teslim_orani'), D.vsOlcut, o => V.olcutler[o].ad)}</select></label></div><div id="icerik"></div>`;
    for (const [id, k] of [['#sa', 'a'], ['#sb', 'b'], ['#so', 'vsOlcut']]) $(id).onchange = o => { D[k] = o.target.value; karsiCiz(); };
    karsiCiz();
  }],
  hangisi: ['Hangisi?', () => {
    const kosullar = Object.entries(DENEY).map(([id, d]) => `<optgroup label="${d.ad}">${[...new Set(V.sim.filter(r => r.deney === id).map(r => r[d.x || 'rtt_ms']))].sort((a, b) => a - b)
      .map(x => `<option value="${id}:${x}"${D.secim.kosul === `${id}:${x}` ? ' selected' : ''}>${d.x ? d.yaz(x) : 'Kötü bağlantı'}</option>`).join('')}</optgroup>`).join('');
    ekran.innerHTML = `<div class="sayfa"><h1>Hangisini seçmeli?</h1><p>Koşulu ve önceliği seç. Öneri, simülasyon sonuçlarından hesaplanır.</p></div>
      <div class="arac"><label><span class="etiket">Koşul</span><select id="hk">${kosullar}</select></label>
      <div><span class="etiket" id="ho">Öncelik</span><div class="secim" id="oncelik" role="group" aria-labelledby="ho">${dugmeler(['islem_p95_ms', 'teslim_p95_ms', 'bayt_mesaj'], D.secim.oncelik, k => ({islem_p95_ms: 'Hızlı işlem', teslim_p95_ms: 'Hızlı teslim', bayt_mesaj: 'Az trafik'}[k]))}</div></div>
      <div><span class="etiket" id="ht">En az teslim oranı</span><div class="secim" id="teslim" role="group" aria-labelledby="ht">${dugmeler([0, 90, 99, 100], D.secim.teslim, k => k ? '%' + k : 'Fark etmez')}</div></div>
      <label class="anahtar"><input type="checkbox"${D.secim.onay ? ' checked' : ''}>Uygulama onayı gerekli</label></div><div id="icerik" aria-live="polite"></div>`;
    $('#hk').onchange = o => { D.secim.kosul = o.target.value; hangisiCiz(); };
    bagla($('#oncelik'), v => { D.secim.oncelik = v; hangisiCiz(); });
    bagla($('#teslim'), v => { D.secim.teslim = +v; hangisiCiz(); });
    $('.anahtar input').onchange = o => { D.secim.onay = o.target.checked; hangisiCiz(); };
    hangisiCiz();
  }],
  canli: ['Simülasyon', () => {
    const S = {kayip_yuzde: ['Paket kaybı', 1], rtt_ms: ['Ağ gecikmesi (RTT)', 5], aralik_ms: ['İki mesaj arası', 10], veri_bayt: ['Veri boyutu', 16], bant_kbps: ['Bant genişliği', 10]};
    const b = {kayip_yuzde: v => '%' + v, rtt_ms: v => v + ' ms', aralik_ms: v => v + ' ms', veri_bayt: v => v + ' B', bant_kbps: v => v + ' kbps'};
    ekran.innerHTML = `<div class="sayfa"><h1>Simülasyon</h1><p>Koşulu değiştirip MQTT ve CoAP davranışını model üzerinde karşılaştır.</p></div>
      <div class="deney"><form class="kart surgu">${Object.entries(S).map(([k, [ad, adim]]) => `<label>${ad}<output>${b[k](D.kosul[k])}</output><input type="range" name="${k}" min="${V.sinir[k][0]}" max="${V.sinir[k][1]}" step="${adim}" value="${D.kosul[k]}"></label>`).join('')}
      <button class="dugme">Çalıştır</button><p class="not">Her çalıştırmada kayıplar yeniden rastgele seçilir.</p></form><div class="izgara" id="icerik" aria-live="polite"></div></div>`;
    const f = $('form');
    f.oninput = o => { D.kosul[o.target.name] = +o.target.value; o.target.previousElementSibling.value = b[o.target.name](+o.target.value); };
    f.onsubmit = o => { o.preventDefault(); canliCalistir(); };
    D.canli ? canliCiz() : canliCalistir();
  }],
  devre: ['Devre', () => { ekran.innerHTML = ''; devreEkrani(ekran, {dugmeler, bagla}).catch(h => { if (location.hash === '#devre') ekran.innerHTML = `<p class="uyari"><b>Devre çizilemedi.</b> ${kacis(h.message)}</p>`; }); }],
  esp32: ['Canlı ESP32', espCiz],
  yol: ['Yol haritası', () => yolEkrani(ekran, V)],
  yontem: ['Yöntem', () => {
    const m = V.meta;
    ekran.innerHTML = `<div class="sayfa"><h1>Yöntem</h1></div><div class="izgara iki">
      <section class="kart"><h2>Ölçümler</h2><div class="metin"><p><b>Teslim oranı.</b> Sunucuya en az bir kez ulaşan mesajların payı.</p><p><b>Teslim gecikmesi.</b> Gönderimden sunucudaki uygulamanın mesajı almasına kadar.</p><p><b>İşlem gecikmesi.</b> Onaylı ayarlarda son onaya, onaysızlarda teslime kadar.</p><p><b>p95.</b> Mesajların %95'i bu süreden kısa sürede tamamlanır.</p><p><b>Bayt / mesaj.</b> Başlıklar, onaylar, tekrarlar ve kaybolan paketler dahil toplam trafik.</p></div></section>
      <section class="kart"><h2>Simülasyonun sınırları</h2><div class="metin"><p>Kayıplar birbirinden bağımsızdır. Gerçek kablosuz ağda gruplaşabilir.</p><p>TCP modelinde SACK, gecikmeli ACK ve TCP seçenekleri yoktur.</p><p>CoAP CON aynı anda birden çok açık istek gönderebilir. Bu, yüksek kayıpta CoAP'ın lehinedir.</p><p>Son gönderimden 10 dakika sonra hâlâ ulaşmayan mesaj teslim edilmedi sayılır.</p><p>Şifreleme ve enerji modellenmez.</p></div></section>
      <section class="kart"><h2>Özet değerler</h2><div class="metin"><p>Gecikme ve bayt, tekrarların <b>medyanıdır</b>. Yüksek kayıpta tek bir uzun TCP beklemesi ortalamayı değiştirebilir.</p><p>Teslim oranı <b>bütün mesajlar</b> üzerinden hesaplanır, böylece birkaç kayıp mesaj gizlenmez.</p></div></section>
      <section class="kart"><h2>Veri</h2>${tablo(['Kaynak', 'Koşu', 'Mesaj'], [['Simülasyon', sayi(m.sim_kosu), sayi(m.sim_mesaj)], ['ESP32 ölçümü', sayi(m.esp_kosu), sayi(m.esp_mesaj)]])}</section></div>`;
  }],
  arduino: ['Canlı Arduino', () => { arduinoKapat = arduinoEkrani(ekran); }],
};

function ozetCiz() {
  const R = V.sim.filter(r => r.deney === 'kayip' && r.kayip_yuzde === D.kayip);
  const iyi = R.filter(r => r.teslim_orani.deger >= 99);
  const kart = ([o, bas]) => {
    const en = Math.min(...iyi.map(r => r[o].deger));
    // Aynı değere yuvarlananlar birlikte yazılır; yapay kazanan çıkmasın.
    const e = iyi.filter(r => Math.round(r[o].deger) === Math.round(en));
    return `<section class="kart rakam"><h3>${bas}</h3><strong>${sayi(en)}<small>${V.olcutler[o].birim}</small></strong><p>${e.map(r => kim(r.protokol)).join('')}</p></section>`;
  };
  const satir = o => R.map(r => ({ad: V.adlar[r.protokol], renk: STIL[r.protokol].renk, y: r[o].deger, lo: r[o].en_dusuk, hi: r[o].en_yuksek}));
  $('#icerik').innerHTML = `<p class="not" style="margin-bottom:12px">Mesajların en az %99 kadarını teslim eden ayarlar arasında. Simülasyon: ${kosulYaz(R[0])}.</p>
    <div class="izgara uc">${[['teslim_p95_ms', 'En hızlı teslim, p95'], ['islem_p95_ms', 'En hızlı işlem, p95'], ['bayt_mesaj', 'En az trafik, mesaj başına']].map(kart).join('')}</div>
    <div class="izgara iki"><section class="kart"><h2>Teslim gecikmesi, p95 (ms)</h2><p class="not">Nokta ${V.meta.sim_tekrar} tekrarın medyanı, bant en düşük ve en yüksek tekrar. Logaritmik.</p><div class="cizim" id="g1"></div></section>
    <section class="kart"><h2>Teslim edilen mesaj başına bayt</h2><p class="not">Başlıklar, onaylar, tekrarlar ve kaybolan paketler dahil.</p><div class="cizim" id="g2"></div></section></div>
    <section class="kart">${tablo(['Ayar', 'Teslim oranı', 'Teslim p95', 'İşlem p95', 'Bayt / mesaj'], R.map(r => [kim(r.protokol), ...['teslim_orani', 'teslim_p95_ms', 'islem_p95_ms', 'bayt_mesaj'].map(o => yaz(o, r[o].deger))]))}
    <p class="not" style="margin-top:12px">Onaysız ayarlarda (CoAP NON, MQTT QoS 0) işlem, teslimde biter. Onaylılarda son onayı da içerir.</p></section>`;
  satirlar($('#g1'), {veri: satir('teslim_p95_ms'), tur: 'nokta', yaz: v => yaz('teslim_p95_ms', v), ad: 'Teslim gecikmesi p95'});
  satirlar($('#g2'), {veri: satir('bayt_mesaj'), tur: 'cubuk', yaz: v => yaz('bayt_mesaj', v), ad: 'Mesaj başına bayt'});
}

function deneyCiz() {
  gizle();
  const k = $('#icerik'), d = DENEY[D.deney], acik = P().filter(p => D.acik.has(p)), R = V.sim.filter(r => r.deney === D.deney);
  $('#ol').hidden = $('.anahtar').hidden = D.deney === 'zor';
  if (D.deney === 'zor') {
    if (acik.some(p => !V.dagilim[p]?.length)) {
      k.innerHTML = '<p class="not">Seçilen ayarlar için gecikme dağılımı yok.</p>';
      return;
    }
    k.innerHTML = `<h2>İşlem gecikmesinin dağılımı</h2><p class="not">${kosulYaz(R[0])}. Sola yakın eğri daha hızlıdır. Kaybolan mesajlar dahil değildir. Yatay eksen logaritmik.</p><div class="cizim"></div>`;
    // Eğri ters çevrilir: imleç yüzdeliğe değil süreye göre gezer.
    const izgara = Array.from({length: 90}, (_, i) => 30 * 1.075 ** i), en = Math.max(...acik.map(p => V.dagilim[p].at(-1)[0]));
    const oranAt = (dz, x) => { let y = 0; for (const [ms, q] of dz) if (ms <= x) y = q; return y; };
    cizgi($('.cizim', k), {seriler: acik.map(p => ({...proto(p), p: izgara.filter(x => x <= en).map(x => [x, oranAt(V.dagilim[p], x)])})), noktali: false, etiketli: false, xLog: true, yEn: [0, 100],
      x: {ad: 'İşlem gecikmesi (ms)', yaz: v => `${sayi(v)} ms içinde tamamlanan`}, y: {ad: 'Mesajların yüzdesi', yaz: v => '%' + sayi(v)}, ad: 'Gecikme dağılımı'});
    return;
  }
  const o = D.olcut, log = GECIKME.includes(o), xler = [...new Set(R.map(r => r[d.x]))].sort((a, b) => a - b);
  k.innerHTML = `<h2>${d.ad} değişince: ${V.olcutler[o].ad}</h2><p class="not">Sabit: ${kosulYaz(R[0], d.x)}.${log ? ' Dikey eksen logaritmik.' : ''}</p><div class="cizim"></div>
    <details><summary>Tablo</summary>${tablo([d.eksen, ...acik.map(p => V.adlar[p])], xler.map(x => [sayi(x), ...acik.map(p => yaz(o, R.find(r => r.protokol === p && r[d.x] === x)?.[o]?.deger))]))}</details>`;
  cizgi($('.cizim', k), {seriler: acik.map(p => ({...proto(p), p: R.filter(r => r.protokol === p).map(r => [r[d.x], r[o].deger, r[o].en_dusuk, r[o].en_yuksek]).sort((a, b) => a[0] - b[0])})),
    log, xLog: d.log, xler, aralik: D.aralik, yEn: o === 'teslim_orani' ? [Math.min(70, ...R.map(r => r[o].en_dusuk)), 100] : null,
    x: {ad: d.eksen, yaz: d.yaz}, y: {ad: birimli(o), yaz: v => yaz(o, v)}, ad: `${d.ad} ve ${V.olcutler[o].ad}`});
}

function karsiCiz() {
  gizle();
  const k = $('#icerik'), o = D.vsOlcut, a = proto(D.a), b = proto(D.b);
  if (D.a === D.b) { k.innerHTML = '<p class="uyari">İki farklı ayar seç.</p>'; return; }
  const al = (r, p) => V.sim.find(s => s.protokol === p && s.deney === r.deney && Object.keys(KOSUL).every(q => s[q] === r[q]));
  const gruplar = Object.entries(DENEY).map(([id, d]) => ({ad: d.ad, sat: V.sim.filter(r => r.deney === id && r.protokol === D.a).map(r => {
    const x = al(r, D.a), y = al(r, D.b), g = x?.[o]?.deger, h = y?.[o]?.deger;
    return {ad: d.x ? d.yaz(r[d.x]) : '80 ms, 125 kbps', a: g, b: h, oran: g && h ? g / h : null, ta: x.teslim_orani.deger, tb: y.teslim_orani.deger};
  })}));
  const s = gruplar.flatMap(g => g.sat), es = s.filter(x => x.oran && Math.max(x.oran, 1 / x.oran) < 1.05).length;
  const ka = s.filter(x => x.oran && x.oran <= 1 / 1.05).length, kb = s.filter(x => x.oran && x.oran >= 1.05).length;
  const eksik = [[a, Math.min(...s.map(x => x.ta))], [b, Math.min(...s.map(x => x.tb))]].filter(([, t]) => t < 99);
  k.innerHTML = `${eksik.length ? `<p class="uyari">${eksik.map(([p, t]) => `<b>${kacis(p.ad)}</b> bazı koşullarda mesajların yalnızca %${sayi(Math.floor(t))} kadarını teslim ediyor.`).join(' ')} Bu ölçüm kaybolan mesajları göstermez.</p>` : ''}
    <div class="izgara uc"><section class="kart rakam"><h3>${kim(D.a)} daha iyi</h3><strong>${ka}<small>koşulda</small></strong></section><section class="kart rakam"><h3>${kim(D.b)} daha iyi</h3><strong>${kb}<small>koşulda</small></strong></section><section class="kart rakam"><h3>Fark %5'ten küçük</h3><strong>${es}<small>koşulda</small></strong></section></div>
    <section class="kart"><h2>${V.olcutler[o].ad}: kaç kat daha iyi?</h2><p class="not">24 koşul, simülasyon. Temel koşul: 128 B, 40 ms RTT, 250 kbps, 100 ms aralık. Kayıp; ağ gecikmesi ve veri boyutunda %5, gönderim aralığı ve kötü bağlantıda %10.</p><div class="cizim"></div></section>`;
  oran($('.cizim', k), {gruplar, a, b, yaz: v => yaz(o, v), ad: `${a.ad} ve ${b.ad} oranı`});
}

function hangisiCiz() {
  const {kosul, oncelik: o, teslim, onay} = D.secim, [id, x] = kosul.split(':');
  const R = V.sim.filter(r => r.deney === id && r[DENEY[id].x || 'rtt_ms'] === +x);
  const neden = r => onay && V.onaysiz.includes(r.protokol) ? 'Onayı yok' : r.teslim_orani.deger < teslim ? 'Teslim oranı düşük' : '';
  const uygun = R.filter(r => !neden(r)).sort((a, b) => a[o].deger - b[o].deger), sirali = [...uygun, ...R.filter(neden)];
  // %5'ten küçük fark kazanan sayılmaz; "Karşı karşıya" ekranıyla aynı sınır.
  const en = uygun.filter(r => r[o].deger < uygun[0][o].deger * 1.05), sonra = uygun[en.length];
  const ortusen = sonra && en.some(r => r[o].en_yuksek >= sonra[o].en_dusuk);
  $('#icerik').innerHTML = (uygun.length ? `<section class="kart oneri" style="margin-bottom:18px"><h2>${en.length > 1 ? 'Eşit sayılanlar' : 'Öneri'}</h2><strong>${en.map(r => kacis(V.adlar[r.protokol])).join(', ')}</strong>
    <p>${V.olcutler[o].ad}: ${en.map(r => yaz(o, r[o].deger)).join(', ')}. ${sonra ? `Sıradaki ${kacis(V.adlar[sonra.protokol])}: ${yaz(o, sonra[o].deger)}.` : 'Şartlara uyan başka ayar yok.'}${ortusen ? ' Tekrarların aralıkları örtüşüyor, fark her koşuda aynı çıkmayabilir.' : ''}</p></section>`
    : '<p class="uyari"><b>Bu şartlara uyan ayar yok.</b> Teslim oranını düşür veya onay şartını kaldır.</p>')
    + `<section class="kart"><h2>Bütün ayarlar</h2><p class="not">${kosulYaz(R[0])}. ${V.meta.sim_tekrar} tekrarın medyanı, parantezde en düşük ve en yüksek tekrar.</p>${tablo(['Ayar', V.olcutler[o].ad, 'Teslim oranı', 'Durum'], sirali.map(r => [kim(r.protokol), `${yaz(o, r[o].deger)} (${sayi(r[o].en_dusuk)} - ${sayi(r[o].en_yuksek)})`, sayi(Math.floor(r.teslim_orani.deger * 100) / 100, 2, '%'), neden(r) || (en.includes(r) ? 'Önerilen' : 'Uygun')]))}</section>`;
  $('#icerik').querySelectorAll('tbody tr').forEach((t, i) => t.classList.toggle('elendi', !!neden(sirali[i])));
}

async function canliCalistir() {
  const b = $('form .dugme'); b.disabled = true; b.textContent = 'Çalışıyor';
  try {
    const y = await fetch('api/kosu', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({...D.kosul, tohum: ++D.tohum})});
    const c = await y.json(); if (!y.ok) throw Error(c.hata);
    D.canli = {...c, kosul: {...D.kosul}};
    if (location.hash === '#canli') canliCiz();
  } catch (h) { if (b.isConnected) $('#icerik').innerHTML = `<p class="uyari"><b>Deney çalışmadı.</b> ${kacis(h.message)}. Panelin açık olduğu pencereyi kontrol et.</p>`; }
  b.disabled = false; b.textContent = 'Çalıştır';
}
function canliCiz() {
  const c = D.canli, k = $('#icerik'), S = D.canliSeri;
  k.innerHTML = `<section class="kart"><h2>Mesaj mesaj teslim gecikmesi</h2><p class="not">${kosulYaz(c.kosul)}. İlk tekrar, ${c.mesaj} mesaj, logaritmik. Çizginin koptuğu yerde mesaj kaybolmuştur.</p><div class="protokoller" style="margin-top:14px" role="group" aria-label="Protokoller">${cipler(S)}</div><div id="seritler"></div></section>
    <section class="kart"><h2>Sonuç</h2><p class="not">${c.tekrar} tekrar, ayar başına ${sayi(c.tekrar * c.mesaj)} mesaj.</p>${tablo(['Ayar', 'Teslim oranı', 'Teslim p95', 'İşlem p95', 'Bayt / mesaj'], c.satirlar.map(r => [kim(r.protokol), ...['teslim_orani', 'teslim_p95_ms', 'islem_p95_ms', 'bayt_mesaj'].map(o => r[o] ? yaz(o, r[o].deger) : '<span class="bos">Yok</span>')]))}</section>`;
  // Her ayar kendi şeridinde, ama hepsi aynı dikey ölçekte.
  const ciz = () => {
    gizle();
    const secili = P().filter(p => S.has(p)), hepsi = secili.flatMap(p => c.seri[p]).filter(v => v != null);
    const yEn = hepsi.length ? [Math.min(...hepsi), Math.max(...hepsi)] : null;
    $('#seritler').innerHTML = secili.map(p => `<div class="serit">${kim(p)}<div class="cizim"></div></div>`).join('');
    document.querySelectorAll('#seritler .cizim').forEach((y, n) => cizgi(y, {seriler: [{...proto(secili[n]), kesik: '', ince: true, p: c.seri[secili[n]].map((v, m) => [m + 1, v])}],
      log: true, noktali: false, etiketli: false, h: 190, yEn, x: {ad: n === secili.length - 1 ? 'Mesaj sırası' : '', yaz: v => `${v}. mesaj`}, y: {ad: 'ms', yaz: v => sayi(v) + ' ms', bos: 'Kayıp'}, ad: `${V.adlar[secili[n]]}, mesaj bazında gecikme`}));
  };
  cipBagla($('.protokoller', k), S, ciz); ciz();
}

function espCiz() {
  if (!$('#esp32-canli')) {
    ekran.innerHTML = `<div class="sayfa esp-baslik"><div><h1>MQTT ve CoAP · Canlı ESP32</h1>
      <p>Canlı bağlantı aksarsa kayıtlı gerçek ölçümlerle devam edebilirsin.</p></div>
      <button type="button" class="dugme ikincil" id="esp32-arsiv-ac">Kayıtlı ölçümleri göster</button></div>
      <div id="esp32-canli"></div><div id="esp32-arsiv" tabindex="-1"></div>`;
    $('#esp32-arsiv-ac').onclick = () => {
      const hedef = $('#esp32-arsiv');
      hedef.focus({preventScroll: true});
      hedef.scrollIntoView({block: 'start'});
    };
  }
  if (!espKapat) espKapat = espCanliEkrani($('#esp32-canli'));
  const arsiv = $('#esp32-arsiv');
  if (!V) {
    arsiv.textContent = veriHatasi ? 'Kayıtlı karşılaştırma verisi okunamadı.' : '';
    return;
  }
  if (!V.esp.length) {
    arsiv.innerHTML = '<p class="not">Kayıtlı ESP32 ölçümü henüz yok.</p>';
    return;
  }
  const O = Object.keys(V.olcutler), o = D.espOlcut, F = V.fark.filter(f => f.olcut === o), ol = V.olcutler[o];
  const degisen = Object.keys(KOSUL).filter(q => new Set(F.map(f => f[q])).size > 1);
  const ad = f => [V.adlar[f.protokol], ...degisen.map(q => KOSUL[q](f[q]))].join(', ');
  const veri = F.flatMap(f => [{ad: 'Simülasyon', renk: '#5f7199', y: f.simulasyon}, {ad: 'ESP32', renk: STIL[f.protokol].renk, y: f.esp32}]);
  const grafikNotu = f => f.esp32 == null ? 'Bu koşulda ESP32 ölçümü yok.' :
    f.simulasyon == null ? `ESP32 ölçümü ${yaz(o, f.esp32)}. Bu ölçüt için model değeri yok.` :
    `ESP32’de ${yaz(o, f.esp32)}, simülasyonda ${yaz(o, f.simulasyon)}.`;
  arsiv.innerHTML = `<div class="sayfa"><h2>Kayıtlı deney ve simülasyon</h2></div><div class="arac"><label><span class="etiket">Ölçüm</span><select>${secenek(O, o, x => V.olcutler[x].ad)}</select></label></div>
    <div class="izgara iki">${F.map((f, i) => `<section class="kart"><h2 class="kim">${ornek(STIL[f.protokol])}${kacis(ad(f))}</h2><div class="cizim" data-i="${i}"></div><p class="not">${grafikNotu(f)}</p></section>`).join('')}</div>
    <section class="kart"><h2>${ol.ad}</h2>${tablo(['Koşul', 'Simülasyon', 'ESP32', 'Fark', 'Fark (%)'], F.map(f => [kacis(ad(f)), f.simulasyon == null ? '<span class="bos">Yok</span>' : yaz(o, f.simulasyon), yaz(o, f.esp32), f.fark == null ? '-' : sayi(f.fark, ol.ondalik, ol.birim === '%' ? 'puan' : ol.birim), f.fark_yuzde == null ? '-' : sayi(f.fark_yuzde, 1, '%')]))}<p class="not" style="margin-top:12px">Fark = ESP32 - simülasyon. Simülasyon enerji hesaplamaz.</p></section>`;
  $('select', arsiv).onchange = e => { D.espOlcut = e.target.value; espCiz(); };
  for (const g of arsiv.querySelectorAll('[data-i]')) satirlar(g, {veri: veri.slice(g.dataset.i * 2, g.dataset.i * 2 + 2), tur: 'cubuk', yaz: v => yaz(o, v), ad: ol.ad});
}

const ekranId = () => Object.hasOwn(EKRAN, location.hash.slice(1)) ? location.hash.slice(1) : 'ozet';
const bagimsiz = ['devre', 'arduino'];
function ekranCiz(id) {
  if (V || id === 'esp32' || bagimsiz.includes(id)) EKRAN[id][1]();
  else ekran.innerHTML = veriHatasi ? `<p class="uyari"><b>Sonuçlar okunamadı.</b> ${kacis(veriHatasi)}</p>`
    : '<p class="yukleniyor">Sonuçlar yükleniyor</p>';
}
function git() {
  const id = ekranId();
  arduinoKapat?.();
  arduinoKapat = undefined;
  espKapat?.();
  espKapat = undefined;
  gizle();
  for (const a of document.querySelectorAll('#menu a')) {
    if (a.hash === '#' + id) {
      a.setAttribute('aria-current', 'page');
      a.scrollIntoView({block: 'nearest', inline: 'nearest'});
    } else a.removeAttribute('aria-current');
  }
  document.title = `${EKRAN[id][0]} · MQTT ve CoAP`;
  ekran.classList.remove('giris'); void ekran.offsetWidth; ekran.classList.add('giris');
  ekranCiz(id); scrollTo(0, 0);
}
const anaMenu = ['ozet', 'canli', 'esp32', 'devre'];
const menuBagi = id => {
  const tus = (Object.keys(EKRAN).indexOf(id) + 1) % 10;
  return `<a href="#${id}" aria-keyshortcuts="${tus}">${EKRAN[id][0]}</a>`;
};
document.getElementById('menu').innerHTML = anaMenu.map(menuBagi).join('') +
  `<details class="diger-menu"><summary>Diğer</summary><div>${Object.keys(EKRAN)
    .filter(id => !anaMenu.includes(id)).map(menuBagi).join('')}</div></details>`;
const digerMenu = document.querySelector('.diger-menu');
digerMenu.addEventListener('click', e => { if (e.target.closest('a')) digerMenu.open = false; });
document.addEventListener('click', e => { if (!digerMenu.contains(e.target)) digerMenu.open = false; });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && digerMenu.open) {
    digerMenu.open = false;
    digerMenu.querySelector('summary').focus();
  }
});
addEventListener('hashchange', git);
// Sunumda hızlı geçiş: 1–9 ve 0 tuşları, F tam ekran.
const tamEkran = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {});
document.getElementById('tam').onclick = tamEkran;
addEventListener('keydown', o => {
  if (o.ctrlKey || o.altKey || o.metaKey || o.target.matches('input,select')) return;
  if (o.key.toLowerCase() === 'f' && !o.repeat) return tamEkran();
  if (/^\d$/.test(o.key)) location.hash = Object.keys(EKRAN)[(+o.key + 9) % 10];
});

const guncelle = {ozet: ozetCiz, deneyler: deneyCiz, karsi: karsiCiz, hangisi: hangisiCiz, esp32: espCiz};
const damga = document.querySelector('#veri-zamani time');
const oku = async (yol, signal) => {
  const y = await fetch(yol, {signal}), v = await y.json();
  if (!y.ok) throw Error(v.hata);
  return v;
};
let zaman, istek;
async function veriIzle() {
  if (document.hidden || istek) return;
  const a = new AbortController();
  istek = a;
  try {
    if (V) {
      const s = await oku('api/veri-surumu', a.signal);
      if (JSON.stringify(s.surum) === JSON.stringify(V.surum)) return;
    }
    const v = await oku('api/veri', a.signal);
    if (a.signal.aborted) return;
    const ilk = !V, id = ekranId();
    V = v;
    if (v.zaman_ms != null) {
      const t = new Date(v.zaman_ms);
      damga.dateTime = t.toISOString();
      damga.textContent = t.toLocaleString('tr-TR');
    }
    if (bagimsiz.includes(id) || (!ilk && id === 'canli')) return;
    const x = scrollX, y = scrollY, tabloAcik = $('details')?.open, secili = document.activeElement === $('select');
    gizle();
    if (!ilk && guncelle[id]) guncelle[id]();
    else ekranCiz(id);
    if (tabloAcik && $('details')) $('details').open = true;
    if (secili && id === 'esp32') $('select')?.focus({preventScroll: true});
    scrollTo(x, y);
  } catch (h) {
    if (!a.signal.aborted && !V) {
      veriHatasi = h.message;
      const id = ekranId();
      if (!bagimsiz.includes(id)) ekranCiz(id);
    }
  } finally {
    if (istek === a) {
      istek = undefined;
      if (!document.hidden) zaman = setTimeout(veriIzle, 3000);
    }
  }
}
document.addEventListener('visibilitychange', () => {
  clearTimeout(zaman);
  if (document.hidden) { istek?.abort(); istek = undefined; }
  else veriIzle();
});
git();
veriIzle();
// Yazı tipi yüklenince menü genişler; seçili ekran yine görünür kalsın.
document.fonts.ready.then(() => document.querySelector('#menu [aria-current]')?.scrollIntoView({block: 'nearest', inline: 'nearest'}));
