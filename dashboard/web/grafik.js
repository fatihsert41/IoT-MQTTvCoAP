// SVG grafikler. Dış kütüphane yok; panel internetsiz çalışır.
const NS = 'http://www.w3.org/2000/svg';
const IZGARA = '#1a2742', YUZEY = '#0a1122';

export function sayi(x, ondalik = 0, birim = '') {
  if (x === null || x === undefined) return 'Ölçülmedi';
  const s = x.toLocaleString('tr-TR', {minimumFractionDigits: ondalik, maximumFractionDigits: ondalik});
  return birim === '%' ? '%' + s : birim ? `${s} ${birim}` : s;
}
export const kacis = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

function el(ad, oz = {}, ust, metin) {
  const e = document.createElementNS(NS, ad);
  for (const k in oz) e.setAttribute(k, oz[k]);
  if (metin !== undefined) e.textContent = metin;
  ust?.append(e);
  return e;
}
const SEKIL = {
  daire: (x, y, r) => `M${x - r},${y}a${r},${r} 0 1,0 ${2 * r},0a${r},${r} 0 1,0 ${-2 * r},0`,
  kare: (x, y, r) => `M${x - r},${y - r}h${2 * r}v${2 * r}h${-2 * r}z`,
  ucgen: (x, y, r) => `M${x},${y - r * 1.15}l${r * 1.1},${r * 2}h${-r * 2.2}z`,
};
/** Protokolün çizgi örneği: renk, kesik biçimi ve işaretiyle. */
export const ornek = s => `<svg width="26" height="12" aria-hidden="true"><path d="M1 6H25" stroke="${s.renk}" stroke-width="2" stroke-dasharray="${s.kesik || ''}"/><path d="${SEKIL[s.sekil || 'daire'](13, 6, 4)}" fill="${s.renk}"/></svg>`;

const ipucu = document.getElementById('ipucu');
function goster(olay, html) {
  ipucu.innerHTML = html;
  ipucu.hidden = false;
  const {width: w, height: h} = ipucu.getBoundingClientRect();
  ipucu.style.left = Math.max(8, olay.clientX + 18 + w > innerWidth ? olay.clientX - w - 18 : olay.clientX + 18) + 'px';
  ipucu.style.top = Math.max(8, Math.min(innerHeight - h - 8, olay.clientY - h / 2)) + 'px';
}
export const gizle = () => { ipucu.hidden = true; };

function eksen(alt, ust, log, adet = 5) {
  if (log) {
    alt /= 1.25; ust *= 1.25;
    const onlu = Math.log10(ust / alt), katlar = onlu > 2.2 ? [1] : onlu > 1.2 ? [1, 3] : [1, 2, 5], t = [];
    for (let u = -2; u < 8; u++) for (const k of katlar) { const v = k * 10 ** u; if (v >= alt && v <= ust) t.push(v); }
    return {alt, ust, t, f: v => Math.log(v / alt) / Math.log(ust / alt)};
  }
  const ham = (ust - alt || 1) / adet, on = 10 ** Math.floor(Math.log10(ham));
  const adim = [1, 2, 2.5, 5, 10].map(k => k * on).find(a => a >= ham);
  alt = Math.floor(alt / adim) * adim; ust = Math.ceil(ust / adim - 1e-9) * adim || adim;
  const t = [];
  for (let v = alt; v <= ust + adim / 1e6; v += adim) t.push(+v.toFixed(6));
  return {alt, ust, t, f: v => (v - alt) / (ust - alt)};
}
const kisa = v => v.toLocaleString('tr-TR', {maximumFractionDigits: 2});

/** Kutunun genişliği değişince grafiği yeniden çizer. */
function kur(kutu, ciz, ad) {
  let son = 0;
  const g = new ResizeObserver(() => {
    if (!kutu.isConnected) return g.disconnect();
    const w = Math.round(kutu.clientWidth);
    if (!w || w === son) return;
    son = w; kutu.replaceChildren();
    const svg = el('svg', {role: 'img', 'aria-label': ad}, kutu);
    const h = ciz(svg, w);
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.setAttribute('height', h);
  });
  g.observe(kutu);
}

/**
 * Çizgi grafiği.
 * seriler: [{ad, renk, kesik, sekil, p: [[x, y, enDusuk, enYuksek]]}]; y null ise çizgi kopar.
 */
export function cizgi(kutu, {seriler, x: X, y: Y, log, xLog, noktali = true, aralik = false, xler, h = 420, ad, yEn, etiketli = true}) {
  kur(kutu, (svg, w) => {
    const dar = w < 560, sag = etiketli && !dar ? 128 : 14, m = {s: 58, u: 26, a: 46};
    const iw = w - m.s - sag, ih = h - m.u - m.a;
    const ys = seriler.flatMap(s => s.p.flatMap(p => aralik ? [p[2], p[3]] : [p[1]])).filter(v => v != null && (!log || v > 0));
    const xs = seriler.flatMap(s => s.p.map(p => p[0]));
    if (!ys.length) { el('text', {x: w / 2, y: h / 2, 'text-anchor': 'middle'}, svg, 'Gösterilecek değer yok'); return h; }
    const ey = eksen(yEn?.[0] ?? Math.min(...ys), yEn?.[1] ?? Math.max(...ys), log);
    const x0 = Math.min(...xs), x1 = Math.max(...xs);
    const ex = xler ? {t: xler, f: xLog ? v => Math.log(v / x0) / Math.log(x1 / x0) : v => (v - x0) / (x1 - x0)}
      : xLog ? eksen(x0, x1, true) : {t: eksen(x0, x1, false).t.filter(v => v >= x0 && v <= x1), f: v => (v - x0) / (x1 - x0)};
    const px = v => m.s + ex.f(v) * iw, py = v => m.u + ih - ey.f(v) * ih;
    for (const v of ey.t) {
      el('line', {x1: m.s, x2: m.s + iw, y1: py(v), y2: py(v), stroke: IZGARA}, svg);
      el('text', {x: m.s - 10, y: py(v) + 4, 'text-anchor': 'end'}, svg, kisa(v));
    }
    let sonX = -99;
    for (const v of ex.t) if (px(v) - sonX > 34) { el('text', {x: px(v), y: h - 24, 'text-anchor': 'middle'}, svg, kisa(v)); sonX = px(v); }
    el('text', {x: 0, y: 12, class: 'b'}, svg, Y.ad);
    el('text', {x: m.s + iw / 2, y: h - 4, 'text-anchor': 'middle', class: 'b'}, svg, X.ad);

    const cetvel = el('line', {y1: m.u, y2: m.u + ih, stroke: '#4a628f', visibility: 'hidden'}, svg);
    for (const s of seriler) {
      let d = '', kopuk = true;
      for (const [a, b] of s.p) {
        if (b == null || (log && b <= 0)) { kopuk = true; continue; }
        d += `${kopuk ? 'M' : 'L'}${px(a).toFixed(1)},${py(b).toFixed(1)}`; kopuk = false;
      }
      if (aralik) for (const [a, , lo, hi] of s.p) el('line', {x1: px(a), x2: px(a), y1: py(lo), y2: py(hi), stroke: s.renk, 'stroke-width': 5, opacity: .35, 'stroke-linecap': 'round'}, svg);
      el('path', {d, fill: 'none', stroke: s.renk, 'stroke-width': s.ince ? 1.5 : 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'stroke-dasharray': s.kesik || ''}, svg);
      if (noktali) for (const [a, b] of s.p) if (b != null) el('path', {d: SEKIL[s.sekil || 'daire'](px(a), py(b), 4.5), fill: s.renk, stroke: YUZEY, 'stroke-width': 2, 'paint-order': 'stroke'}, svg);
    }
    if (etiketli && !dar) {
      // Uç etiketleri çakışırsa aralarını açıp ince bir çizgiyle bağla.
      const e = seriler.map(s => { const p = s.p.findLast(p => p[1] != null); return p && {s, y0: py(p[1]), y: py(p[1]), x: px(p[0])}; }).filter(Boolean).sort((a, b) => a.y - b.y);
      for (let i = 1; i < e.length; i++) e[i].y = Math.max(e[i].y, e[i - 1].y + 17);
      const tas = e.length ? e.at(-1).y - (m.u + ih) : 0;
      if (tas > 0) for (let i = e.length - 1, sinir = m.u + ih; i >= 0; i--) { e[i].y = Math.min(e[i].y, sinir); sinir = e[i].y - 17; }
      for (const k of e) {
        el('path', {d: `M${k.x + 7},${k.y0}L${m.s + iw + 18},${k.y}`, stroke: '#3b5079', fill: 'none'}, svg);
        el('text', {x: m.s + iw + 23, y: k.y + 4, class: 'g'}, svg, k.s.ad);
      }
    }
    const tumX = [...new Set(xs)].sort((a, b) => a - b);
    const alan = el('rect', {x: m.s - 10, y: m.u, width: iw + 20, height: ih, fill: 'transparent'}, svg);
    alan.addEventListener('pointermove', o => {
      const r = svg.getBoundingClientRect(), fx = (o.clientX - r.left) * w / r.width;
      const v = tumX.reduce((a, b) => Math.abs(px(b) - fx) < Math.abs(px(a) - fx) ? b : a);
      cetvel.setAttribute('x1', px(v)); cetvel.setAttribute('x2', px(v)); cetvel.setAttribute('visibility', 'visible');
      const sat = seriler.map(s => ({s, p: s.p.find(p => p[0] === v)})).filter(k => k.p).sort((a, b) => (b.p[1] ?? -1) - (a.p[1] ?? -1));
      goster(o, `<b>${kacis(X.yaz(v))}</b>` + sat.map(({s, p}) => `<div><span class="kim">${ornek(s)}${kacis(s.ad)}</span><span>${p[1] == null ? (Y.bos || 'Ölçülmedi') : Y.yaz(p[1])}</span></div>`
        + (aralik && p[2] != null ? `<div class="bos"><span>tekrarlar</span><span>${Y.yaz(p[2])} - ${Y.yaz(p[3])}</span></div>` : '')).join(''));
    });
    alan.addEventListener('pointerleave', () => { cetvel.setAttribute('visibility', 'hidden'); gizle(); });
    return h;
  }, ad);
}

/** Yatay satırlar. tur: 'cubuk' (sıfırdan başlar) veya 'nokta' (logaritmik, tekrar aralığıyla). */
export function satirlar(kutu, {veri, tur, yaz, ad}) {
  kur(kutu, (svg, w) => {
    const sol = 122, sag = 62, sh = 42, h = veri.length * sh + 34, iw = w - sol - sag;
    const nokta = tur === 'nokta', v = veri.filter(d => d.y != null);
    if (!v.length) return h;
    const e = nokta ? eksen(Math.min(...v.map(d => d.lo)), Math.max(...v.map(d => d.hi)), true) : eksen(0, Math.max(...v.map(d => d.y)), false, 4);
    const px = a => sol + e.f(a) * iw;
    for (const t of e.t) {
      el('line', {x1: px(t), x2: px(t), y1: 0, y2: h - 30, stroke: IZGARA}, svg);
      el('text', {x: px(t), y: h - 10, 'text-anchor': 'middle'}, svg, kisa(t));
    }
    veri.forEach((d, i) => {
      const y = i * sh + sh / 2, g = el('g', {}, svg);
      el('text', {x: 0, y: y + 4, class: 'b'}, g, d.ad);
      if (d.y == null) el('text', {x: sol, y: y + 4}, g, 'Ölçülmedi');
      else if (nokta) {
        el('line', {x1: px(d.lo), x2: px(d.hi), y1: y, y2: y, stroke: d.renk, 'stroke-width': 6, opacity: .35, 'stroke-linecap': 'round'}, g);
        el('circle', {cx: px(d.y), cy: y, r: 6.5, fill: d.renk, stroke: YUZEY, 'stroke-width': 2}, g);
        el('text', {x: Math.max(px(d.hi), px(d.y)) + 13, y: y + 4, class: 'g'}, g, kisa(Math.round(d.y)));
      } else {
        const b = Math.max(2, px(d.y) - sol), r = Math.min(4, b);
        el('path', {d: `M${sol},${y - 9}h${b - r}q${r},0 ${r},${r}v${18 - 2 * r}q0,${r} ${-r},${r}h${r - b}z`, fill: d.renk}, g);
        el('text', {x: sol + b + 9, y: y + 4, class: 'g'}, g, kisa(d.y >= 10 ? Math.round(d.y) : d.y));
      }
      const alan = el('rect', {x: 0, y: y - sh / 2, width: w, height: sh, fill: 'transparent'}, g);
      alan.addEventListener('pointermove', o => goster(o, `<b>${kacis(d.ad)}</b><div><span>Değer</span><span>${yaz(d.y)}</span></div>` + (d.lo != null ? `<div class="bos"><span>Tekrarlar</span><span>${yaz(d.lo)} - ${yaz(d.hi)}</span></div>` : '')));
      alan.addEventListener('pointerleave', gizle);
    });
    return h;
  }, ad);
}

/** İki ayarın oranı. Orta çizgi eşitlik; çubuk, kazananın tarafına uzar. */
export function oran(kutu, {gruplar, a, b, yaz, ad}) {
  kur(kutu, (svg, w) => {
    const sh = 27, sol = 118, sag = 10, iw = w - sol - sag, orta = sol + iw / 2;
    const hepsi = gruplar.flatMap(g => g.sat).filter(s => s.oran);
    const en = Math.max(1, ...hepsi.map(s => Math.abs(Math.log2(s.oran)))) * 1.02, yari = iw / 2 - 50;
    const h = gruplar.reduce((t, g) => t + 34 + g.sat.length * sh, 0) + 30;
    let y = 30;
    el('text', {x: orta - 14, y: 12, 'text-anchor': 'end', class: 'g'}, svg, `${a.ad} daha iyi`);
    el('text', {x: orta + 14, y: 12, class: 'g'}, svg, `${b.ad} daha iyi`);
    for (const g of gruplar) {
      el('text', {x: 0, y: y + 14, class: 'g'}, svg, g.ad);
      y += 28;
      for (const s of g.sat) {
        el('text', {x: 0, y: y + 14, class: 'b'}, svg, s.ad);
        if (s.oran) {
          const l = Math.log2(s.oran), boy = Math.max(1, Math.abs(l) / en * yari), sagda = l > 0, r = Math.min(4, boy), yon = sagda ? 1 : -1;
          el('path', {d: `M${orta},${y + 2}h${yon * (boy - r)}q${yon * r},0 ${yon * r},${r}v${15 - 2 * r}q0,${r} ${-yon * r},${r}h${-yon * (boy - r)}z`, fill: (sagda ? b : a).renk}, svg);
          const kat = sagda ? s.oran : 1 / s.oran;
          el('text', {x: orta + yon * (boy + 8), y: y + 14, 'text-anchor': sagda ? 'start' : 'end', class: 'b'}, svg, kat < 1.05 ? 'eşit' : kisa(+kat.toFixed(1)) + ' kat');
        } else el('text', {x: orta + 10, y: y + 14}, svg, 'Ölçülmedi');
        const alan = el('rect', {x: 0, y: y - 3, width: w, height: sh, fill: 'transparent'}, svg);
        alan.addEventListener('pointermove', o => goster(o, `<b>${kacis(g.ad)}: ${kacis(s.ad)}</b><div><span>${kacis(a.ad)}</span><span>${yaz(s.a)}</span></div><div><span>${kacis(b.ad)}</span><span>${yaz(s.b)}</span></div>`));
        alan.addEventListener('pointerleave', gizle);
        y += sh;
      }
      y += 6;
    }
    el('line', {x1: orta, x2: orta, y1: 20, y2: y, stroke: '#4a628f'}, svg);
    return h;
  }, ad);
}
