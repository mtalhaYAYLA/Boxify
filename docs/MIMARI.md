# Boxify mimarisi

Koda yeni bakan biri için: neresi nerede, hangi parça hangisini tanır, yeni bir şey nereye eklenir.

## Katmanlar

```text
  boxify/araclar/        Kullanıcının gördüğü: PyQt5 pencereleri ve arka plan işçileri
        │ kullanır
        ▼
  boxify/adaptorler/     Dış dünya: ultralytics, OpenCV, kamera SDK'sı, SAM 2, MLflow, ffmpeg
        │ uygular
        ▼
  boxify/cekirdek/       Kurallar ve sözleşmeler: yalnız standart kütüphane, numpy, PyYAML
```

Ok hep aşağı bakar. `testler/test_mimari.py` her import satırını okur ve kural bozulursa dosyayı ve
satırı söyler:

| Kural | Neden |
|---|---|
| `cekirdek` yalnız standart kütüphane, numpy ve PyYAML kullanır | Kurallar ekransız, ekran kartsız sınanır |
| `adaptorler` PyQt5'i ve `araclar`ı tanımaz | Aynı motor arayüzsüz bir betikten de çalışır |
| `araclar` ultralytics, torch, mlflow, tensorrt import etmez | Kütüphane değişince tek dosya değişir |
| `araclar` içinde `cv2.imread` / `imwrite` / `VideoCapture` yok | Windows'ta Türkçe karakterli yolda sessizce başarısız oluyorlar |
| Bir araç başka bir aracı import etmez | Ortak kod `araclar/ortak/` ya da `cekirdek/` içine girer |

Son kuralın üç istisnası var: Veri Denetçi, içinden açtığı Birleştir ve İçe Aktar pencerelerini;
Doğruluk Kıyası da kendi hesap modülü `kiyas_cekirdek`i tanır.

## Portlar

Port, çekirdeğin dışarıdan beklediği sözleşmedir (`cekirdek/portlar.py`).

| Port | Ne yapar | Adaptörler | Seçen |
|---|---|---|---|
| `KareKaynagi` | Kare üretir | Klasör, video, USB/RTSP kamera, Hikrobot | `kaynak_ac(adres)` |
| `CikarimMotoru` | Kare alır, `Tespit` listesi verir | ultralytics, ham TensorRT (deneysel) | `motor_ac(yol, …)` |
| `Takipci` | Kutuları sonraki kareye taşır | Optik akış, SAM 2 | Labelapp'teki seçim penceresi |

Katmanlar arasında gezen veriler `cekirdek/tipler.py` içinde: `Kare`, `Tespit`, `KaynakBilgi`.

### Port dışında kalan iş: eğitim, export, doğrulama

Bu üçü ultralytics'in kendi işidir ve seçeneklerin çoğu ona özgüdür. Karşısına ikinci bir
uygulama konmayacak bir port yalnızca dolambaç olurdu. Bu araçlar modeli `yolo_ac()` ile açar;
ultralytics nesnesini bilerek kullanırlar, ama import eden yer yine tek dosyadır
(`adaptorler/cikarim.py`).

## Ortak kurallar nerede

| Soru | Cevap |
|---|---|
| Bu görselin etiketi hangi dosya? | `cekirdek/dosya.py` → `etiket_bul` |
| Çıktıda aynı adlı iki dosya olursa? | `cekirdek/dosya.py` → `AdUretici` |
| Etiket satırı geçerli mi, nasıl yazılır? | `cekirdek/etiket.py` |
| data.yaml ve sınıf adları | `cekirdek/veri_yaml.py` |
| Aynı sahne train ve val'e düşmesin | `cekirdek/bolme.py` |
| İki kutu aynı nesne mi? | `cekirdek/geometri.py` → `iou`, `eslestir` |
| İlgi alanı | `cekirdek/roi.py` |
| Görsel dosyası oku/yaz, kutu çiz | `adaptorler/gorsel.py` |
| Görseli ekrana getir | `araclar/ortak/gorsel_qt.py` |

Bir araçta bunlardan birini yeniden yazmak gerekiyorsa önce buradaki işleve bak. Eskiden her araç
kendi cevabını yazıyordu; biri `labels/train/a.txt` dosyasını bulurken öteki "etiketsiz" diyordu.

## Nasıl eklenir

### Yeni kare kaynağı

1. `adaptorler/kaynak.py` içinde `KareKaynagi`dan türet: `ac`, `kareler`, `kapat`.
2. `kaynak_ac` içine adres ön ekini ekle (ör. `basler:`), `kaynak_turleri` listesine de satırını.

SDK'yı dosyanın başında değil `ac()` içinde import et; kurulu olmayan makinede Boxify açılabilmeli.

```python
class BaslerKaynagi(KareKaynagi):
    def ac(self):
        from pypylon import pylon          # geç import
        ...
        return KaynakBilgi(ad="Basler", adres=self.adres, canli=True)

    def kareler(self):
        while self._acik:
            yield Kare(goruntu=self._oku(), indeks=self._no, kaynak=self.adres)

    def kapat(self):
        ...
```

### Yeni çıkarım motoru

`CikarimMotoru`dan türet (`yukle`, `calistir`) ve `motor_ac` içinde hangi dosyada seçileceğini
yaz. Oto Label, Hata Analizi, Model Karşılaştır ve hız ölçümü başka değişiklik istemeden kullanır.

### Yeni takip yöntemi

`Takipci`den türet (`adim`, `birak`), sonra `labelapp/ui/tasima.py` içindeki seçime ekle.

### Yeni araç

1. `araclar/yeni_arac.py` içinde `MainWindow` adlı bir pencere yaz.
2. `araclar/__init__.py` içindeki `ARACLAR` listesine kaydını ekle. Kenar çubuğu, ana sayfa ve
   ipuçları oradan beslenir.
3. Metinlerin İngilizcesini `dil.py` içine ekle (`SOZLUK`; içinde sayı ya da ad geçenler `KALIPLAR`).

Uzun iş arayüz iş parçacığında yapılmaz: `QThread` işçisi yaz, sonucu sinyalle gönder. İşçinin
`run()` metodu hata fırlatmasın; yakalayıp kendi hata sinyaliyle söylesin.

## Hata olursa

Beklenen hatayı (dosya yok, disk dolu) araç yakalar ve söyler. Beklenmeyeni `boxify/hata_yakala.py`
yakalar: pencerede gösterir, `~/.config/boxify4/hatalar.log` dosyasına yazar, uygulama açık kalır.

## Testler

```bash
./testler/calistir.sh hizli
```

`test_mimari.py` katmanları, `test_cekirdek.py` ortak kuralları ve yaşanmış veri kayıplarını korur.
Hangi testin neyi koruduğu [`testler/README.md`](../testler/README.md) içinde.

## Araçlar arası geçiş

Araçlar birbirini import etmez. Bir araç çıktısını başka araca verecekse
`arac_istegi = pyqtSignal(str, dict)` sinyalini yayar (`"hata_analizi"`,
`{"model": …, "veri": …}`); kabuk (`ana_pencere.py`) hedefi açar ve
`disaridan_al(veri)` metodunu çağırır. Yeni bir aracı zincire katmak için bu
metodu yazmak yeter.

## Eğitim

| Dosya | Sorumluluk |
|---|---|
| `cekirdek/on_denetim.py` | Veri eğitime uygun mu — hatalar ve uyarılar |
| `cekirdek/egitim_plani.py` | Hazır ayarlar, görev/skor adları, hatanın sade anlatımı |
| `araclar/egitim_iscileri.py` | Arka planda denetim, sınıf klasörü bölme, eğitim |
| `araclar/egitim.py` | Pencere |
| `adaptorler/sistem.py` | Bilgisayar hazır mı (`--denetle` ve Sistem Denetimi sayfası) |
