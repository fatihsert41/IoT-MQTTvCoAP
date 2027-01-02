// Devrenin kuş bakışı görünümü ve şeması. Bağlantılar devre.json'dan gelir; burada yalnızca çizim var.
const RENK = {mor: '#b46bff', siyah: '#1a2030', sarı: '#ffd23f', yeşil: '#38c172', turuncu: '#ff9a3c', kırmızı: '#ff4057', direnç: '#c9a26b'};
const KENAR = {siyah: '#b4c0d8'};
const R = (x, y, w, h, renk, r = 4, ek = '') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${renk}" ${ek}/>`;
const T = (x, y, m, sinif = '', ek = '') => `<text x="${x}" y="${y}" class="${sinif}" ${ek}>${m}</text>`;
const dizi = n => Array.from({length: n}, (_, i) => i);

// Kuş bakışı ölçeği: 1 mm = 6 birim, delik aralığı 2,54 mm.
const ADIM = 15.24, UNO = [70, 40], BB = [520, 420], ESP = [920, 300];
const delik = ad => {
  const s = 'abcdefghij'.indexOf(ad[0]);
  return [BB[0] + 19 + (+ad.slice(1) - 1) * ADIM, BB[1] + 20 + (s + (s > 4 ? 2 : 0)) * ADIM];
};
const UNO_ALT = {'5V': 38.1, GND: 40.64, A4: 60.96, A5: 63.5};
const uc = ad => {
  const [k, p] = ad.split(':');
  if (!p) return delik(ad);
  if (k === 'uno') return [UNO[0] + UNO_ALT[p] * 6, UNO[1] + 305];
  if (k === 'esp') return [ESP[0] + 9, ESP[1] + (p === 'VIN' ? 275 : 275 - ADIM)];
  return [300, p === '-' ? delik('i4')[1] : 655];
};
// Kabloların dönüş noktaları.
const YOL = {
  vcc: (a, b) => [a, [a[0], b[1]], b], scl: (a, b) => [a, [a[0], b[1]], b], sda: (a, b) => [a, [a[0], b[1]], b],
  uno_gnd: (a, b) => [a, [a[0], b[1]], b], kaynak_arti: (a, b) => [a, [b[0], a[1]], b],
  esp_vin: (a, b) => [a, [a[0], 524], [872, 524], [872, b[1]], b], esp_gnd: (a, b) => [a, [846, a[1]], [846, b[1]], b],
};
// Üst üste binen numaraların kaydırılması.
const KAY = {ina_gnd: [-24, 0], scl: [-45, 0], sda: [-18, 0], kaynak_eksi: [-55, 0]};
const SEMA = {
  vcc: [[470, 300], [470, 210]], sda: [[525, 300], [525, 210]], scl: [[580, 300], [580, 210]], ina_gnd: [[655, 210], [655, 455]],
  uno_gnd: [[525, 390], [525, 455]], direnc: [[690, 125], [975, 125], [975, 455]], esp_vin: [[690, 125], [880, 125]],
  esp_gnd: [[975, 190], [975, 455]], kaynak_eksi: [[125, 190], [125, 455]], kaynak_arti: [[210, 125], [430, 125]],
};

/** Köşeleri yuvarlatılmış kırık çizgi. */
function cizgi(n, r = 12) {
  let d = `M${n[0]}`;
  for (let i = 1; i < n.length; i++) {
    const [x, y] = n[i], z = n[i + 1];
    if (!z) { d += `L${x},${y}`; break; }
    const git = ([a, b]) => { const u = Math.hypot(a - x, b - y), k = Math.min(r, u / 2) / u; return `${x + (a - x) * k},${y + (b - y) * k}`; };
    d += `L${git(n[i - 1])}Q${x},${y} ${git(z)}`;
  }
  return d;
}
function rozetYeri(n) {
  let en = -1, yer;
  for (let i = 1; i < n.length; i++) {
    const [[a, b], [c, d]] = [n[i - 1], n[i]], u = Math.hypot(c - a, d - b);
    if (u > en) { en = u; yer = [(a + c) / 2, (b + d) / 2]; }
  }
  return yer;
}

function parcalar(V, kurulum) {
  const [ux, uy] = UNO, [bx, by] = BB, [ex, ey] = ESP;
  let s = '';
  // Uno
  s += `<path d="M-54,125H${ux - 10}" stroke="#3b4a6d" stroke-width="13"/>` + T(-54, 106, 'USB', 'b') + T(-54, 154, 'Bilgisayar', 'b');
  s += R(ux, uy, 412, 320, '#0b6470', 10, 'stroke="#2a93a1"') + R(ux - 26, uy + 52, 92, 70, '#aab4c4', 4) + R(ux - 12, uy + 232, 82, 56, '#12161f', 4);
  s += R(ux + 98, uy + 9, 300, 13, '#10141c', 2) + R(ux + 160, uy + 298, 125, 14, '#10141c', 2) + R(ux + 297, uy + 298, 93, 14, '#10141c', 2);
  s += R(ux + 215, uy + 196, 172, 44, '#161b26', 3) + dizi(14).map(i => R(ux + 222 + i * 12, uy + 190, 5, 6, '#aab4c4', 0) + R(ux + 222 + i * 12, uy + 240, 5, 6, '#aab4c4', 0)).join('');
  s += T(ux + 95, uy + 160, 'Arduino Uno', 'ad') + T(ux + 95, uy + 180, 'Yalnızca INA219\'u okur', 'acik');
  for (const p in UNO_ALT) { const [x, y] = uc('uno:' + p); s += `<circle cx="${x}" cy="${y}" r="4.5" fill="#e8c35a"/>` + T(x + 4, y - 14, p, 'pin', `transform="rotate(-90 ${x + 4} ${y - 14})"`); }
  // Breadboard
  s += R(bx, by, 282, 210, '#e9e7df', 6) + R(bx + 6, delik('e1')[1] + 15, 270, 16, '#d3d0c5', 2);
  for (const r of 'abcdefghij') { const y = delik(r + 1)[1]; s += dizi(17).map(c => { const [x] = delik(r + (c + 1)); return R(x - 2.5, y - 2.5, 5, 5, '#6a6d74', 1); }).join('') + T(bx + 5, y + 3.5, r, 'bb'); }
  // Kullanılan sütunların içten bağlı delikleri
  const [gx, gy] = delik('f4'); s += R(gx - 7, gy - 7, 14, 4 * ADIM + 14, 'none', 6, 'stroke="#1a2030" stroke-width="1.5" stroke-dasharray="3 3"');
  for (const c of [3, 4, 5, 6, 7, 8, 12, 17]) s += T(delik('j' + c)[0], by + 206, c, 'bb', 'text-anchor="middle"');
  s += T(bx + 282, by + 232, 'Breadboard', 'ad', 'text-anchor="end"');
  // INA219
  const ix = 531, iy = 312;
  s += R(ix, iy, 153, 138, '#4a3a9c', 6, 'stroke="#8575dc"') + R(ix + 45, iy + 5, 62, 34, '#2f7fd0', 3) + `<circle cx="${ix + 61}" cy="${iy + 22}" r="9" fill="#c3cad6"/><circle cx="${ix + 91}" cy="${iy + 22}" r="9" fill="#c3cad6"/>`;
  s += T(ix + 76, iy + 58, 'INA219', 'ad', 'text-anchor="middle"') + R(ix + 113, iy + 48, 32, 15, '#12161f', 2) + T(ix + 129, iy + 59.5, 'R100', 'minik', 'text-anchor="middle"');
  for (const [d, p] of Object.entries(V.ina219)) { const [x, y] = delik(d); s += `<circle cx="${x}" cy="${y}" r="4.5" fill="#e8c35a"/>` + T(x + 4, y - 9, p.replace('-', '−'), 'pin', `transform="rotate(-90 ${x + 4} ${y - 9})"`); }
  // Kaynak
  s += R(80, 560, 220, 128, '#1b2438', 10, 'stroke="#45587f"') + T(98, 600, 'Ayrı 5V kaynak', 'ad') + T(98, 622, 'En az 1 A', 'acik');
  for (const p of '-+') { const [x, y] = uc('kaynak:' + p); s += R(x - 26, y - 11, 28, 22, '#0c111d', 3, 'stroke="#45587f"') + T(x - 12, y + 5, p === '-' ? '−' : '+', 'ad', 'text-anchor="middle"'); }
  if (kurulum === 'esp32') {
    s += R(ex, ey, 170, 310, '#151a26', 8, 'stroke="#56688f"') + R(ex + 34, ey + 8, 102, 28, '#0c111d', 2) + `<path d="M${ex + 42},${ey + 30}v-16h14v12h14v-12h14v12h14v-12h14v12h14" fill="none" stroke="#c9a24a" stroke-width="2.5"/>`;
    s += R(ex + 34, ey + 38, 102, 96, '#aab4c4', 4) + T(ex + 85, ey + 92, 'ESP32', 'koyu', 'text-anchor="middle"') + R(ex + 62, ey + 284, 46, 34, '#aab4c4', 3);
    for (const i of dizi(15)) for (const k of [0, 1]) s += `<circle cx="${ex + 9 + k * 152}" cy="${ey + 275 - i * ADIM}" r="4" fill="#8f7a3b"/>`;
    for (const p of ['VIN', 'GND']) { const [x, y] = uc('esp:' + p); s += `<circle cx="${x}" cy="${y}" r="4.5" fill="#e8c35a"/>` + T(x + 10, y + 4, p, 'pin'); }
    s += T(ex + 145, ey + 279, '3V3', 'yasak', 'text-anchor="end"');
    s += T(ex + 85, ey + 340, 'USB kablosu takılı olmaz', 'b', 'text-anchor="middle"') + T(ex + 85, ey - 38, 'Wi-Fi ile bilgisayara', 'b', 'text-anchor="middle"') + dizi(3).map(i => `<path d="M${ex + 85 - 8 * (i + 1)},${ey - 8 - 6 * i}a${10 * (i + 1)},${8 * (i + 1)} 0 0 1 ${16 * (i + 1)},0" fill="none" stroke="#3d9bff" stroke-width="2"/>`).join('');
  }
  return s;
}

const zikzak = 'M975,235l-10,8 20,14-20,14 20,14-20,14 20,14-10,8';
function semaParca(kurulum) {
  const kutu = (x, y, w, h, ad, alt = '') => R(x, y, w, h, '#0f1930', 10, 'stroke="#45587f" stroke-width="1.5"') + T(x + w / 2, y + h / 2 + (alt ? -2 : 5), ad, 'ad', 'text-anchor="middle"') + (alt ? T(x + w / 2, y + h / 2 + 18, alt, 'b', 'text-anchor="middle"') : '');
  const p = (x, y, m, y2 = 'start') => T(x, y, m, 'pin2', `text-anchor="${y2}"`);
  let s = `<path d="M90,455H1010" stroke="#b4c0d8" stroke-width="3"/>` + T(90, 482, 'Ortak GND', 'ad');
  s += kutu(40, 60, 170, 130, 'Ayrı 5V kaynak', 'En az 1 A') + p(202, 120, '+', 'end') + p(135, 183, '−');
  s += R(430, 60, 260, 150, '#0f1930', 10, 'stroke="#8575dc" stroke-width="1.5"') + T(560, 172, 'INA219', 'ad', 'text-anchor="middle"');
  s += `<path d="M430,125H515M605,125H690" stroke="#eef3fc" stroke-width="2"/>` + R(515, 114, 90, 22, '#0a1122', 2, 'stroke="#eef3fc" stroke-width="2"') + T(560, 104, '0,1 Ω', 'b', 'text-anchor="middle"') + p(438, 116, 'VIN+') + p(682, 116, 'VIN−', 'end');
  for (const [x, m] of [[470, 'VCC'], [525, 'SDA'], [580, 'SCL'], [655, 'GND']]) s += p(x, 202, m, 'middle');
  s += kutu(430, 300, 190, 90, 'Arduino Uno') + p(470, 318, '5V', 'middle') + p(525, 318, 'A4', 'middle') + p(580, 318, 'A5', 'middle') + p(533, 383, 'GND');
  s += `<path d="M430,362H350" stroke="#5f7199" stroke-width="2" stroke-dasharray="5 5"/>` + T(342, 366, 'USB, bilgisayar', 'b', 'text-anchor="end"');
  if (kurulum === 'esp32') s += kutu(880, 60, 190, 130, 'ESP32', 'Wi-Fi ile bilgisayara') + p(888, 118, 'VIN') + p(985, 183, 'GND');
  return s;
}

// ?kurulum=esp32#devre doğrudan ikinci devreyi açar.
const D = {kurulum: new URLSearchParams(globalThis.location?.search).get('kurulum') === 'esp32' ? 'esp32' : 'direnc', gorunum: 'kus', adim: 0, akim: false};

export function devreCiz(V, D) {
  const k = V.kurulumlar[D.kurulum], kus = D.gorunum === 'kus';
  const kablo = k.baglantilar.map((id, i) => {
    const b = V.baglantilar[id], [a, z] = b.uclar.map(uc), n = kus ? (YOL[id] || ((a, z) => [a, z]))(a, z) : SEMA[id];
    const renk = RENK[b.renk], d = cizgi(n), durum = !D.adim ? '' : i + 1 === D.adim ? 'simdi' : i + 1 < D.adim ? '' : 'sonra';
    let [rx, ry] = rozetYeri(n), cizim = `<path d="${d}" class="dis" stroke="${KENAR[b.renk] || '#04070f'}"/><path d="${d}" class="ic" stroke="${renk}"/>`;
    if (id === 'direnc' && kus) {
      const aci = Math.atan2(z[1] - a[1], z[0] - a[0]) * 180 / Math.PI;
      cizim = `<path d="${d}" stroke="#8d97a8" stroke-width="2.5" fill="none"/><g transform="translate(${rx},${ry}) rotate(${aci})">${R(-19, -7, 38, 14, '#d9b98a', 6)}${[['#ff8a1f', -13], ['#ff8a1f', -6], ['#6b3f1d', 1], ['#c9a24a', 11]].map(([c, x]) => R(x, -7, 4, 14, c, 0)).join('')}</g>`;
      ry -= 28;
    } else if (id === 'direnc') {
      cizim = `<path d="M690,125H975V235M975,321V455" stroke="${renk}" stroke-width="3" fill="none"/><path d="${zikzak}" stroke="${renk}" stroke-width="3" fill="none"/>` + T(1002, 283, '330 Ω', 'ad');
      [rx, ry] = [830, 125];
    } else if (kus && KAY[id]) { rx += KAY[id][0]; ry += KAY[id][1]; }
    const uclar = kus ? [a, z].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="4" fill="${renk}" stroke="#fff" stroke-width="1"/>`).join('') : '';
    return `<g class="kablo ${durum}" data-i="${i}"><title>${i + 1}. ${b.ad.join(' ile ')}</title>${cizim}${uclar}<g class="rozet"><circle cx="${rx}" cy="${ry}" r="11"/><text x="${rx}" y="${ry + 4.5}" text-anchor="middle">${i + 1}</text></g></g>`;
  }).join('');
  let akim = '';
  if (D.akim) {
    const n = id => kus ? (YOL[id] || ((a, z) => [a, z]))(...V.baglantilar[id].uclar.map(uc)) : SEMA[id], ters = id => [...n(id)].reverse();
    // Akımın gidiş ve dönüş yolu, sırayla.
    const y = kus ? [...n('kaynak_arti'), delik('a8'), delik('a7'), ...(D.kurulum === 'direnc' ? n('direnc') : [...n('esp_vin'), ...ters('esp_gnd')]), ...ters('kaynak_eksi')]
      : [...n('kaynak_arti'), ...(D.kurulum === 'direnc' ? n('direnc') : [...n('esp_vin'), null, ...n('esp_gnd')]), ...ters('kaynak_eksi')];
    akim = `<path class="akim" d="M${y.join('L').replace('LL', 'M')}"/>`;
  }
  return `<svg viewBox="${kus ? '-60 20 1170 685' : '20 35 1090 460'}" role="img" aria-label="${k.ad}, ${kus ? 'kuş bakışı' : 'şema'}">${kus ? parcalar(V, D.kurulum) : semaParca(D.kurulum)}${kablo}${akim}</svg>`;
}

export async function devreVerisi() {
  const y = await fetch('devre.json');
  if (!y.ok) throw Error('Bağlantı listesi okunamadı.');
  return y.json();
}

export async function devreEkrani(ekran, {dugmeler, bagla}) {
  const V = await devreVerisi();
  if (location.hash !== '#devre') return;
  const $ = s => ekran.querySelector(s);
  ekran.innerHTML = `<div class="sayfa"><h1>Devre</h1><p id="amac"></p></div>
    <div class="arac"><div><span class="etiket" id="dk">Kurulum</span><div class="secim" id="kur" role="group" aria-labelledby="dk">${dugmeler(Object.keys(V.kurulumlar), D.kurulum, k => V.kurulumlar[k].ad)}</div></div>
    <div><span class="etiket" id="dg">Görünüm</span><div class="secim" id="gor" role="group" aria-labelledby="dg">${dugmeler(['kus', 'sema'], D.gorunum, k => ({kus: 'Kuş bakışı', sema: 'Şema'}[k]))}</div></div>
    <label class="anahtar"><input type="checkbox"${D.akim ? ' checked' : ''}>Akımın yolunu göster</label>
    <a class="dugme ikincil" href="rapor.html">Raporu aç</a></div>
    <section class="kart devre"><div class="adimcubuk"><button class="dugme ikincil" data-git="-1">Önceki</button><button class="dugme" data-git="1">Sonraki</button><p id="simdi" aria-live="polite"></p><button class="dugme ikincil" data-git="0">Hepsi</button></div><div class="tuval"></div>
    <p class="not">Prototip çizimdir, devre henüz kurulmadı. Pin sırası karttan karta değişebilir: <b>kartın üstündeki yazıya göre bağla</b>, çizimdeki sıraya göre değil.</p></section>
    <div class="izgara iki"><section class="kart"><h2>Bağlantı sırası</h2><p class="not">Kablolar enerji kesikken takılır. Satıra tıklayınca çizimde o kablo öne çıkar.</p><ol class="adimlar"></ol></section>
    <section class="kart"><h2>Enerji vermeden önce</h2><div class="metin"><p><b>Kısa devre.</b> Kaynak kapalıyken multimetreyle 5V ile GND arasına bak. Ötmemeli.</p><p><b>İki 5V ayrı.</b> Uno'nun 5V'u yalnızca INA219'un VCC'sine gider. ESP32'yi ayrı kaynak besler.</p><p><b>VIN+ ve VIN− ayrı sütunda.</b> Aynı noktaya bağlanırsa akım ölçülmez.</p><p><b>ESP32'nin USB'si.</b> Ölçümde çıkarılır. Kod yüklerken de 5V kaynak ayrılır; ikisi aynı anda bağlı kalmaz.</p><p><b>Kaynak.</b> Çıkışını bağlamadan önce ölç, yaklaşık 5 V olmalı.</p></div></section></div>`;
  const yenile = () => {
    const k = V.kurulumlar[D.kurulum], b = V.baglantilar[k.baglantilar[D.adim - 1]];
    $('#amac').textContent = k.amac;
    $('.tuval').innerHTML = devreCiz(V, D);
    $('#simdi').innerHTML = b ? `<b>${D.adim} / ${k.baglantilar.length}: ${b.ad.join(' → ')}</b> <span>${b.not}</span>` : `<b>Bütün bağlantılar</b> <span>Adım adım kurmak için "Sonraki"ye bas.</span>`;
    $('.adimlar').innerHTML = k.baglantilar.map((id, i) => { const c = V.baglantilar[id]; const yer = c.uclar.filter(u => !u.includes(':')).join(' ve ');
      return `<li><button type="button" data-i="${i}" aria-pressed="${i + 1 === D.adim}"><i style="background:${RENK[c.renk]};border-color:${KENAR[c.renk] || RENK[c.renk]}"></i><span>${i + 1}. ${c.ad.join(' → ')}</span><small>${c.renk}, ${yer}</small></button></li>`; }).join('');
  };
  const sec = i => { D.adim = i; yenile(); };
  bagla($('#kur'), v => { D.kurulum = v; D.adim = 0; yenile(); });
  bagla($('#gor'), v => { D.gorunum = v; yenile(); });
  $('.anahtar input').onchange = o => { D.akim = o.target.checked; yenile(); };
  $('.adimcubuk').onclick = o => { const g = o.target.dataset.git; if (g === undefined) return; const n = V.kurulumlar[D.kurulum].baglantilar.length; sec(+g ? Math.min(n, Math.max(0, D.adim + +g)) : 0); };
  $('.adimlar').onclick = o => { const b = o.target.closest('button'); if (!b) return; const i = +b.dataset.i; sec(i + 1); $(`.adimlar [data-i="${i}"]`).focus(); };
  $('.tuval').onclick = o => { const g = o.target.closest('.kablo'); if (g) sec(+g.dataset.i + 1); };
  yenile();
}
