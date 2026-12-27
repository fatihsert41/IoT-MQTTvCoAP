// Yol haritası. İş ilerledikçe yalnızca bu listedeki "durum" değişir: bitti, suruyor, bekliyor, istege.
const DURUM = {bitti: ['Bitti', '✓'], suruyor: ['Sürüyor', '●'], bekliyor: ['Bekliyor', '○'], istege: ['İsteğe bağlı', '+']};
const YOL = [
  {ad: 'Hazırlık', gun: '25-27 Aralık', isler: [
    ['bitti', 'Deney planı ve veri biçimi', ''],
    ['bitti', 'Simülasyon', '24 koşul, altı ayar, 10 tekrar'],
    ['bitti', 'Karşılaştırma paneli', ''],
    ['bitti', 'Bilgisayardaki araçlar', 'Arduino IDE ile Uno ve ESP32 desteği, Mosquitto, aiocoap, tcpdump'],
    ['bitti', 'Sunucular, kayıp ve trafik kaydı', 'Bilgisayar içinde iki protokolle denendi'],
    ['bitti', 'Devre tasarımı', 'Kuş bakışı prototip ve şema'],
    ['bitti', 'Yazdırılabilir devre raporu', 'İki prototipin çizimi ve kurulum adımları'],
    ['bitti', 'Canlı Arduino ekranı', 'Sahte seri portla sınandı, gerçek kartla henüz denenmedi'],
    ['bitti', 'Panelde otomatik veri yenileme', 'Sonuç dosyaları değişince grafikler yenilenir'],
  ]},
  {ad: 'Devre ve ağ', gun: '28 Aralık Pazartesi', isler: [
    ['bekliyor', '330 Ω denemesi', 'Akım, hesaptan en çok %5 saparsa geçer. Uno kodu hazır, gerçek devrede denenmedi'],
    ['bekliyor', 'ESP32\'nin bilgisayara ulaşması', 'En büyük risk. İkisi aynı 2,4 GHz ağda olmalı'],
    ['bekliyor', 'Slaytlara yeni simülasyon sayıları', 'Devreyi beklemez'],
  ]},
  {ad: 'ESP32', gun: '29 Aralık Salı', isler: [
    ['bekliyor', 'ESP32 yazılımı', 'MQTT QoS 1 ve ayarlı CoAP CON'],
    ['bekliyor', 'Kayıpsız deneme', '300 mesaj, onay süreleriyle'],
    ['bekliyor', 'ESP32\'yi enerji ölçümüne bağlama', 'USB kablosu çıkarılır'],
  ], karar: '29 Aralık akşamı ESP32 iki protokolle de mesaj gönderemiyorsa donanım "gelecek çalışma" olur. Simülasyon ve panel tek başına sunulur.'},
  {ad: 'Ölçüm ve prova', gun: '30 Aralık Çarşamba', isler: [
    ['olcum', '20 ölçüm koşusu', 'İki ayar, %0 ve %20 kayıp, beşer tekrar. Öğleye kadar'],
    ['bekliyor', 'ESP32 sonuçlarını slayta ve rapora ekleme', ''],
    ['bekliyor', 'Prova', 'Sunumun yapılacağı bilgisayarda'],
    ['istege', 'Fiziksel panel', 'Ekran, potansiyometre ve butonlar. Yalnızca zaman kalırsa'],
  ]},
  {ad: 'Sunum', gun: '31 Aralık Perşembe', isler: [['bekliyor', 'Sunum', '']]},
];

export function yolEkrani(ekran, V) {
  const durum = d => d !== 'olcum' ? d : V.meta.esp_kosu >= 20 ? 'bitti' : V.meta.esp_kosu ? 'suruyor' : 'bekliyor';
  const zorunlu = YOL.flatMap(a => a.isler).map(i => durum(i[0])).filter(d => d !== 'istege'), biten = zorunlu.filter(d => d === 'bitti').length;
  ekran.innerHTML = `<div class="sayfa"><h1>Yol haritası</h1><p>${zorunlu.length} zorunlu işin ${biten} tanesi bitti.</p>
    <div class="ilerleme" role="img" aria-label="${zorunlu.length} işin ${biten} tanesi bitti">${zorunlu.map(d => `<i class="${d}"></i>`).join('')}</div></div>
    <ol class="yol">${YOL.map(a => {
      const d = a.isler.map(i => durum(i[0])), hepsi = d.every(x => x === 'bitti');
      return `<li class="${hepsi ? 'bitti' : ''}"><div class="gun"><h2>${a.ad}</h2><p>${a.gun}</p></div><div class="kart"><ul>${a.isler.map(([, ad, alt], n) => `<li class="${d[n]}"><span class="im" aria-hidden="true">${DURUM[d[n]][1]}</span><div><b>${ad}</b>${alt ? `<p>${alt}</p>` : ''}</div><small>${DURUM[d[n]][0]}</small></li>`).join('')}</ul>${a.karar ? `<p class="uyari"><b>Karar noktası.</b> ${a.karar}</p>` : ''}</div></li>`;
    }).join('')}</ol>`;
}
