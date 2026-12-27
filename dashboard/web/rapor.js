import {devreCiz, devreVerisi} from './devre.js';

export function raporBolumleri(V) {
  return Object.entries(V.kurulumlar).map(([kurulum, k]) => {
    const ciz = gorunum => devreCiz(V, {kurulum, gorunum, adim: 0, akim: false});
    const satirlar = k.baglantilar.map((id, i) => {
      const b = V.baglantilar[id], delikler = b.uclar.filter(u => !u.includes(':')).join(' → ');
      return `<tr><td>${i + 1}</td><td>${b.ad[0]}</td><td>${b.ad[1]}</td><td>${delikler || '—'}</td><td>${b.renk}</td></tr>`;
    }).join('');
    return `<section class="rapor-devre"><h2>${k.ad}</h2><p>${k.amac}${kurulum === 'esp32' ? ' İlk devredeki direncin yerini ESP32 alır.' : ''}</p>
      <figure class="devre"><figcaption>Kuş bakışı</figcaption>${ciz('kus')}</figure>
      <figure class="devre"><figcaption>Şema</figcaption>${ciz('sema')}</figure>
      <table><thead><tr><th scope="col">No</th><th scope="col">Nereden</th><th scope="col">Nereye</th><th scope="col">Breadboard deliği</th><th scope="col">Kablo rengi</th></tr></thead>
      <tbody>${satirlar}</tbody></table></section>`;
  }).join('');
}

const kutu = globalThis.document?.getElementById('rapor-devreler');
if (kutu) {
  const dugme = document.getElementById('yazdir');
  dugme.onclick = () => print();
  try {
    kutu.innerHTML = raporBolumleri(await devreVerisi());
    dugme.disabled = false;
  } catch {
    kutu.textContent = 'Devre çizimleri yüklenemedi. Sayfayı yeniden aç.';
  }
}
