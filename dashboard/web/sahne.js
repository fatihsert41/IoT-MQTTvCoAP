// Açılıştaki temsili canlandırma. Ölçüm değildir; yalnızca davranışı gösterir:
// TCP'de kaybolan mesaj arkadakileri bekletir, UDP'de mesajlar birbirini beklemez.
export function sahne(tuval, kayipAl) {
  const c = tuval.getContext('2d'), az = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const YOL = 2.1, ARA = .42, TEKRAR = 1.5;
  let w, h, dpr, t = 0, son = 0, uretim = 0, paketler = [], tikali = 0, halka = [0, 0];
  const M = '#ec7a30', C = '#3d9bff';
  const boyut = () => { dpr = devicePixelRatio || 1; w = tuval.clientWidth; h = tuval.clientHeight; tuval.width = w * dpr; tuval.height = h * dpr; };
  const uc = () => ({bas: [44, h / 2], son: [[w - 118, 62], [w - 118, h - 62]]});
  const yer = (k, u) => {
    const {bas: [x0, y0], son} = uc(), [x1, y1] = son[k], a = 1 - u, mx = (x0 + x1) / 2;
    return [a ** 3 * x0 + 3 * a * a * u * mx + 3 * a * u * u * mx + u ** 3 * x1, a ** 3 * y0 + 3 * a * a * u * y0 + 3 * a * u * u * y1 + u ** 3 * y1];
  };
  function adim(dt) {
    t += dt; uretim += dt;
    if (uretim > ARA) {
      uretim = 0;
      for (const k of [0, 1]) paketler.push({k, u: 0, dus: Math.random() * 100 < kayipAl() ? .3 + Math.random() * .4 : 0, bekle: 0});
    }
    tikali = Math.max(0, tikali - dt);
    let onde = 9;
    for (const p of paketler) {
      if (p.kayip) { p.kayip += dt; if (p.kayip > TEKRAR && !p.tekrar) { p.tekrar = 1; p.kayip = 0; p.u = 0; p.dus = 0; p.yeni = 1; } if (p.k === 0) onde = Math.min(onde, .9); if (p.kayip) continue; }
      let yeni = p.u + dt / YOL * (p.yeni ? 1.5 : 1);
      // MQTT: öndeki eksikken sunucuya varan mesaj uygulamaya geçemez, kapıda bekler.
      if (p.k === 0 && onde < 9) { yeni = Math.min(yeni, onde); if (yeni === onde) onde -= .035; }
      p.u = Math.max(p.u, yeni);
      if (p.yeni && p.k === 0) onde = Math.min(onde, .9);
      if (p.dus && p.u >= p.dus) { p.kayip = .001; p.yer = yer(p.k, p.u); if (p.k === 0) onde = Math.min(onde, .9); }
      if (p.u >= 1) { p.bitti = 1; halka[p.k] = 1; }
    }
    paketler = paketler.filter(p => !p.bitti);
    halka = halka.map(v => Math.max(0, v - dt * 3));
  }
  function ciz() {
    c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, w, h);
    const {bas, son} = uc();
    for (const k of [0, 1]) {
      c.beginPath(); for (let i = 0; i <= 50; i++) c[i ? 'lineTo' : 'moveTo'](...yer(k, i / 50));
      c.strokeStyle = '#25375c'; c.lineWidth = 1.5; c.setLineDash([3, 6]); c.stroke(); c.setLineDash([]);
    }
    for (const p of paketler) {
      if (p.kayip) {
        const o = Math.max(0, 1 - p.kayip * 1.3), [x, y] = p.yer; if (!o) continue;
        c.globalAlpha = o; c.strokeStyle = '#ff5b6e'; c.lineWidth = 2.5; c.beginPath();
        c.moveTo(x - 6, y - 6); c.lineTo(x + 6, y + 6); c.moveTo(x + 6, y - 6); c.lineTo(x - 6, y + 6); c.stroke(); c.globalAlpha = 1; continue;
      }
      const [x, y] = yer(p.k, p.u); c.beginPath(); c.arc(x, y, 5, 0, 7); c.fillStyle = p.k ? C : M; c.fill();
      if (p.yeni) { c.beginPath(); c.arc(x, y, 9, 0, 7); c.strokeStyle = c.fillStyle; c.lineWidth = 1.5; c.stroke(); }
    }
    const dugum = ([x, y], renk, r, ad, alt, yan) => {
      c.beginPath(); c.arc(x, y, 17 + r * 5, 0, 7); c.fillStyle = '#0a1122'; c.fill(); c.strokeStyle = renk; c.lineWidth = 2; c.stroke();
      c.beginPath(); c.arc(x, y, 5, 0, 7); c.fillStyle = renk; c.fill();
      c.textAlign = yan ? 'left' : 'center'; const tx = yan ? x + 30 : x, ty = yan ? y : y + 40;
      c.fillStyle = '#eef3fc'; c.font = "600 15px 'Space Grotesk',sans-serif"; c.fillText(ad, tx, ty);
      c.fillStyle = '#7f8dab'; c.font = '12.5px Inter,sans-serif'; c.fillText(alt, tx, ty + 18);
    };
    dugum(bas, '#eef3fc', 0, 'Sensör', `%${kayipAl()} kayıp`);
    dugum(son[0], M, halka[0], 'MQTT', 'TCP, sıralı', 1); dugum(son[1], C, halka[1], 'CoAP', 'UDP, bağımsız', 1);
  }
  function kare(z) {
    if (!tuval.isConnected) return;
    if (tuval.clientWidth !== w || tuval.clientHeight !== h) boyut();
    adim(Math.min(.05, (z - son) / 1000 || 0)); son = z; ciz(); requestAnimationFrame(kare);
  }
  boyut();
  if (az) { for (let i = 0; i < 90; i++) adim(.05); ciz(); document.fonts.ready.then(ciz); return ciz; }
  requestAnimationFrame(kare);
}
