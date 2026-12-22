# 🦉 Boxify — Nesne Tespiti Veri ve Model Atölyesi

Boxify, bir **nesne tespit (object detection) modeli** üretmenin bütün adımlarını tek çatı altında
toplayan, PyQt5 ile yazılmış bir masaüstü uygulamasıdır: videodan kare çıkarma, otomatik ve elle
etiketleme, veri seti denetimi, **eğitim**, hata analizi, model karşılaştırma ve model export.

Belirli bir alana bağlı değildir — balon, araç, ürün, kusur… hangi nesneyi tanımak istersen aynı
akış geçerlidir. Etiket biçimi YOLO txt'dir ve araçlar Ultralytics YOLO modelleriyle çalışır.

![Boxify ana sayfa](gorseller/anasayfa.png)

## Öne çıkanlar

- 🎯 **Bir kez çiz, onlarca kareye taşı.** SAM 2 (istersen SAM 3) nesnenin kendisini hatırlar: dönse, elle
  kapansa, kaybolup geri gelse de izler. Emin olmadığı kareleri işaretler, tek tıkla geri alınır.
- 🧠 **Eğitim boşa gitmez.** Bozuk etiketi, eksik sınıfı ve train/val sızıntısını saatler sonra değil,
  başlamadan önce söyler. Tespit, segmentasyon ve sınıflandırma; YOLO11, YOLO12, YOLO26, RT-DETR…
- 🔁 **Baştan sona tek uygulama.** Video → kare → etiket → denetim → eğitim → hata analizi → export.
  Bir aracın çıktısı tek düğmeyle ötekine geçer.
- 🏷️ **Modelin yokken bile etiketler.** Aradığın nesneyi yaz ("forklift, baret"); YOLO-World / YOLOE bulur.
- 📊 **Patrona gösterilecek kıyas.** İstediğin kadar modeli aynı veride ölçer, tek dosyalık rapor üretir ve
  MLflow'a yazar.
- 🔍 **Modelin nerede yanıldığını gösterir** ve sıradaki en öğretici kareleri seçer.
- 📷 **Canlı kamera:** USB, RTSP ve Hikrobot endüstriyel kameralar.
- 🔒 **Verin bilgisayarında kalır.** Görseller buluta gitmez, kullanım istatistiği gönderilmez.
- 🖥️ Türkçe / İngilizce, açık / koyu tema; Linux, macOS ve Windows.

---

## Kurulum ve çalıştırma

Boxify **macOS, Linux ve Windows'ta** aynı şekilde çalışır: `boxify.py` ve `boxify/` paketi
platform bağımsızdır, işletim sistemine göre değişen her şey (klasör açma, ffmpeg kurulum
ipucu, GPU seçeneği, kısayol kurulumu) kodun içinde zaten ayrılmıştır. Aşağıdaki üç adım
her sistemde geçerli; sadece komutların yazımı değişir.

### 1) Bağımlılıkları kur

Conda gerekmez — sade bir Python sanal ortamı (`venv`) yeterli.

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows** (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Başlıca bağımlılıklar: `PyQt5`, `numpy`, `opencv-python`, `ultralytics>=8.4`, `PyYAML`.
TensorRT ve OpenVINO isteğe bağlıdır (yalnızca o export biçimleri için).

> **Windows + NVIDIA:** `pip`'in varsayılan PyTorch'u Windows'ta ekran kartını kullanmaz. `.\kur.bat ortam`
> doğrusunu kurar; elle kurduysan `python boxify.py --denetle` gereken komutu yazar.

> **Şirkette ya da satarak kullanacaksan** önce [`docs/LISANSLAR.md`](docs/LISANSLAR.md) sayfasını oku:
> Boxify ve ultralytics AGPL-3.0, PyQt5 GPL-3.0 lisanslıdır; kapalı kaynak için [`TICARI-LISANS.md`](TICARI-LISANS.md). Bütün bileşenler:
> [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md), tam metinler: [`LICENSES/`](LICENSES/).

Ayrıca sistemde **ffmpeg** kurulu olmalı — Video Kırpıcı ve Kare Alıcı işi ona yaptırır.
ffmpeg bir Python paketi değil, sistem paketidir; `pip` onu kuramaz:

| Sistem | Komut |
|---|---|
| **macOS** | `brew install ffmpeg` |
| **Linux** | `sudo apt install ffmpeg` (Debian/Ubuntu) · `sudo dnf install ffmpeg` (Fedora) |
| **Windows** | `winget install ffmpeg` — ya da [ffmpeg.org](https://ffmpeg.org/download.html)'dan indirip PATH'e ekle |

ffmpeg yoksa uygulama açılır ve diğer yedi araç normal çalışır; bu iki araç kendi düğmesini
kapatıp durum çubuğunda **platformuna uygun** kurulum komutunu gösterir.

#### conda ile kurulum (önerilen)

`ultralytics` ve `torch` gibi paketlerin ikili bağımlılıklarını — özellikle CUDA'lı
kurulumlarda — conda daha temiz çözer. Zaten conda kullanıyorsan bunu tercih et; komutlar üç
sistemde de aynıdır:

```bash
conda create -n boxify python=3.11
conda activate boxify
pip install -r requirements.txt
```

PyQt5 + ultralytics içeren bir ortamın zaten varsa doğrudan onu aktive edip devam edebilirsin —
`pip install` adımı gerekmez.

### 2) Uygulamayı çalıştır

Üç sistemde de aynı komut:

```bash
python boxify.py
```

#### Sistemler arasında ne değişiyor?

Hiçbiri elle ayar istemez — uygulama çalıştığı sistemi tanıyıp doğrusunu seçer:

| Konu | macOS | Linux | Windows |
|---|---|---|---|
| **GPU seçeneği** | GPU (Apple MPS) | GPU (cuda:0) | GPU (cuda:0) |
| **Klasör açma** | `open` | `xdg-open` | `os.startfile` |
| **ffmpeg kurulum ipucu** | `brew install` | `sudo apt install` | `winget install` |
| **Eğitimde yükleyici süreci** | 0 (varsayılan) | 8 (varsayılan) | 0 (varsayılan) |
| **Uygulama kısayolu** | `kur.sh` → `Boxify.app` | `kur.sh` → `.desktop` | `kur.bat` → `.lnk` |
| **GStreamer/glib düzeltmesi** | gerekmez | otomatik | gerekmez |

Birkaç ayrıntı:

- **GPU:** Apple donanımında CUDA yoktur, yerine Metal (MPS) vardır; listede `cuda:0` sunmak
  her karede `Invalid CUDA device` ile patlayan sessiz bir koşuya yol açıyordu. Seçenekler
  artık platforma göre üretilir (`boxify/araclar/ortak/model_bilgi.py`).
- **Eğitimde yükleyici süreci:** macOS ve Windows alt süreçleri `spawn` ile açar — her işçi
  yorumlayıcıyı sıfırdan kurar. Eğitim bir arka plan iş parçacığından başlatıldığı için bu,
  o iki sistemde takılmaya yol açabiliyor; varsayılan 0. Linux `fork` kullandığından 8 ile
  başlar. İstersen her sistemde değiştirebilirsin.
- **GStreamer/glib düzeltmesi:** yalnızca Linux'ta anlamlıdır (conda glib'i ile sistem
  eklentileri çakışınca oynatıcı hiç açılmaz). `boxify/gstreamer_yardim.py` bunu Linux'ta
  otomatik uygular, diğer sistemlerde hiçbir şey yapmaz. Kapatmak için `VK_NO_GLIB_FIX=1`.

> **Kısayol:** Bu adımı elle yapmak yerine kurulum betiğine de yaptırabilirsin —
> conda varsa onu tercih eder:
>
> ```bash
> ./kur.sh ortam          # macOS / Linux  (conda varsa conda, yoksa venv)
> ./kur.sh ortam conda    # zorla conda
> ./kur.sh ortam venv     # zorla venv
> ```
> ```powershell
> .\kur.bat ortam         # Windows
> ```
>
> Ortam adı varsayılan olarak `boxify`, Python sürümü `3.11`; değiştirmek için
> `BOXIFY_ENV` ve `BOXIFY_PY` ortam değişkenlerini kullan. Betik ortamı kurduktan
> sonra hangi yorumlayıcıyı kurduğunu `.boxify_python` dosyasına yazar, böylece
> bir sonraki adımdaki uygulama kaydı doğru ortamı kendiliğinden bulur.
>
> Ortam + uygulama kaydını tek komutta yapmak için: `./kur.sh tam` (`kur.bat tam`).

### 3) (İsteğe bağlı) Uygulama listesine ekle

Her seferinde terminalden `python boxify.py` yazmak yerine Boxify'ı işletim sisteminin uygulama
listesine kaydedebilirsin. **macOS ve Linux'ta `kur.sh`, Windows'ta `kur.bat`** — ikisi de
sistemi kendi tanır ve o sisteme uygun kurulumu yapar.

```bash
./kur.sh            # macOS ve Linux
./kur.sh kaldir     # geri al
```

```powershell
.\kur.bat           # Windows
.\kur.bat kaldir    # geri al
```

Sisteme göre ne ürettiği:

| Sistem | Ürettiği | Nerede görünür |
|---|---|---|
| **macOS** | `~/Applications/Boxify.app` (Info.plist + `.icns` ikon) | Launchpad, Spotlight; Dock'a sabitlenebilir |
| **Linux** | `~/.local/share/applications/boxify.desktop` + hicolor ikonu | Uygulama menüsü / Show Apps |
| **Windows** | Masaüstünde ve Başlat Menüsü'nde `Boxify.lnk` (`ikon.ico` ile) | Masaüstü, Başlat Menüsü |

Her üçü de python'u aynı mantıkla arar: önce **PyQt5 *ve* ultralytics'in birlikte bulunduğu**
bir yorumlayıcı; yoksa PyQt5 yeten biri seçilir ama eksik paket açıkça söylenir. Sıra
`BOXIFY_PYTHON` → etkin sanal ortam → `.venv` → conda ortamları → sistem python'u şeklindedir.
Kullanmak istediğini elle de gösterebilirsin:

```bash
# macOS / Linux
BOXIFY_PYTHON=/opt/anaconda3/envs/boxify/bin/python ./kur.sh
```

```powershell
# Windows
$env:BOXIFY_PYTHON = "C:\Users\ad\anaconda3\envs\boxify\python.exe"; .\kur.bat
```

> Neden ultralytics de aranıyor? conda kullananlarda `base` ortamında PyQt5 hazır gelir ama
> ultralytics gelmez. Sadece PyQt5'e bakan bir kurulum tam da o ortamı seçer; uygulama açılır,
> ama dokuz araçtan beşi ilk tıklamada "eksik bağımlılık" der.

Beklenen çıktı şuna benzer:

![Kurulum terminali](gorseller/kurulum_terminal.png)

Klasörün adı ya da yeri değişirse betiği bir kez daha çalıştır — kısayolu yeni yola göre
kendisi yeniden yazar. Linux'ta menüde görünmezse oturumu yenilemek genelde yeterlidir.

---

## Sürüm geçmişi

Her sürüm bir **git tag'i** olarak işaretlidir; eski bir sürümü çalışır hâlde görmek için o tag'e
geçmen yeterli:

```bash
git checkout v2.0.2      # o sürümün tam ağacı
git checkout main        # güncele dön
```

| Sürüm | Ne oldu? |
|---|---|
| [`v1.0.0`](../../releases/tag/v1.0.0) | Başlangıç: **7 bağımsız araç**, her biri ayrı çalıştırılan ayrı program, koyu tema |
| [`v2.0.0`](../../releases/tag/v2.0.0) | 7 araç **tek uygulamada** birleşti: kenar çubuklu kabuk, tembel yükleme, "araç zinciri" anlatımı |
| [`v2.0.1`](../../releases/tag/v2.0.1) | Ürünleştirme: **açık beyaz-mavi tema**, İpuçları sayfası, zincir/adım numaraları kaldırıldı, metinler alan-bağımsız hâle getirildi |
| [`v2.0.2`](../../releases/tag/v2.0.2) | **TR/EN arayüz dili**: çeviri, araç kodlarına dokunmayan bir dil eklentisiyle (`dil.py`) yapıldı |
| [`v3.0.0`](../../releases/tag/v3.0.0) | **⚖ Model Karşılaştır** (sekizinci araç) + arayüz akıcılığı düzeltmeleri; depo tek kod tabanına düzleştirildi |
| [`v4.0.0`](../../releases/tag/v4.0.0) | **Döngü uygulamanın içinde kapandı:** ◈ Eğitim (dokuzuncu araç) + ⇉ veri seti birleştirme/sınıf eşleme + sızıntılı bölme hatasının düzeltilmesi + platforma göre kurulum (macOS `.app`) |
| [`v4.1.0`](../../releases/tag/v4.1.0) | **☀/☾ Açık ve koyu tema** + platform desteğinin macOS/Linux/Windows'ta eşitlenmesi (GStreamer düzeltmesi ARM Linux'ta da çalışıyor) |
| [`v4.2.0`](../../releases/tag/v4.2.0) | **Yol hafızası** (33 diyalog son kullanılan klasörü hatırlıyor) + kurulum betikleri artık ortamı da kuruyor (`kur.sh ortam`, conda öncelikli) |
| [`v4.3.0`](../../releases/tag/v4.3.0) | **⇩ COCO / Pascal VOC içe aktarma** + **⇥ takip destekli etiketleme** (kutuyu sonraki karelere taşıma) |
| [`v5.0.0`](../../releases/tag/v5.0.0) | **Çekirdek/adaptör mimarisi**, **canlı kamera girişi**, **ilgi alanı (ROI)**, **MLflow**, **dayanıklılık koşusu**, yeniden yazılmış **Labelapp editörü** — **güncel sürüm** |

### Sıradaki sürüm

- **Lisans AGPL-3.0 oldu**, kapalı kaynak kullanım için ticari lisans seçeneği eklendi. `v5.0.0` ve öncesi MIT kalır.
- **◈ Eğitim artık koşudan önce veriyi denetliyor.** Olmayan sınıf numarası, eksik ya da bozuk etiket,
  val'de hiç örneği olmayan sınıf ve sızıntı baştan söyleniyor. Hazır ayarlar (hızlı / dengeli / en iyi),
  yön önemliyse aynalamayı kapatma, sınıf bazında sonuç ve varsa test bölümü skoru eklendi. Bellek
  yetmemesi gibi hatalar ne yapılacağıyla birlikte anlatılıyor.
- **⇥ SAM 3 desteği** — Kutuları Taşı'da SAM 2'nin yanında üçüncü seçenek; ağırlığı kendin indirip
  seçiyorsun.
- **Arayüz.** Açılır listelerde ok görünmüyor, model listesi boş sanılıyordu; düzeltildi, metne tıklamak da
  listeyi açıyor. Kesik düğme yazıları, sayı kutusu okları ve İngilizcede çevrilmemiş metinler tamamlandı.
- **Sınıflandırma eğitimi.** Sınıf klasörlerini seç; bölünmemişse Boxify benzer kareleri ayırmadan böler.
- **Araçlar birbirine bağlandı.** Veri Denetçi → Eğitim → Hata Analizi / Doğruluk Kıyası / Export, dosya
  aramadan tek düğmeyle.
- **⚙ Sistem Denetimi** — ekran kartı, PyTorch ve ffmpeg hazır mı, değilse hangi komut gerekli. Arayüz
  açılmıyorsa: `python boxify.py --denetle`.
- **Windows kurulumu** NVIDIA kart varsa ekran kartını kullanan PyTorch'u kuruyor.
- **Taşınmış veri seti** (başka klasör ya da bilgisayar) eğitimde kendiliğinden bulunuyor.
- **Gizlilik.** ultralytics'in kullanım istatistiği göndermesi kapatıldı.
- **⚖ Doğruluk Kıyası** — etiketli veride çok modelli kıyas, sunum raporu ve MLflow kaydı.
- **⇥ Akıllı takip (SAM 2)** — Kutuları Taşı artık dönen ve kapanan nesneyi de izliyor, şüpheli
  kareleri işaretliyor, tek tıkla geri alınıyor.
- **Mimari toparlandı** — etiket okuma, data.yaml yazma, dosya adı üretme gibi kurallar her araçta
  ayrı ayrı yazılmıştı; tek yere alındı. Rehber: [`docs/MIMARI.md`](docs/MIMARI.md).
- **Labelapp** — kareye bakmak artık etiket dosyasına dokunmuyor. Eskiden poligon ve güvenli (6
  kolonlu) etiketler kareler arasında gezerken siliniyordu. Sınıf silince kalan sınıfların numarası
  dosyalarda da düzeltiliyor; önce onay isteniyor.
- **Etiketsiz kare** — gezinirken boş etiket dosyası oluşmuyor. "Bu karede nesne yok" demek için
  kareyi açıp **Kaydet**e bas.
- **Veri Denetçi** — `labels/train`, `labels/val` düzenini tanıyor; bölme ve karantina aynı adlı
  dosyaların üstüne yazmıyor.
- **Dışa aktarma** — klasörde önceki bir bölme varsa Labelapp yeni `veri_2` klasörüne yazıyor.
- **Yan çekilmiş telefon fotoğrafları** Labelapp ve önizlemelerde eğitimin gördüğü yönde açılıyor.
- **Beklenmeyen hata** uygulamayı kapatmıyor; pencerede gösterilip
  `~/.config/boxify4/hatalar.log` dosyasına yazılıyor.

### 5.0.0'da neler değişti

**Mimari.** Boxify dışarıya iki yerden bağlanıyor: kareyi nereden aldığı ve çıkarımı neyin
yaptığı. İkisi de port oldu (`boxify/cekirdek/`), somut karşılıkları adaptör (`boxify/adaptorler/`).
Çekirdek PyQt5, ultralytics, tensorrt ve cv2 import etmiyor — bu kural yorumda değil testte duruyor.

**Canlı kamera girişi.** Kare Alıcı artık dosyadan başka kaynak da okuyor: `kamera:0` (USB),
`rtsp://…` ve `hik:192.168.1.64` (Hikrobot MVS SDK). Kaynak türü adresten anlaşılıyor.

**İlgi alanı (ROI).** Poligon çizilip Oto Label, Hata Analizi ve Model Karşılaştır'da
uygulanıyor. Hata Analizi'nde referans kutular da eleniyor — yalnızca tahminleri elemek,
ROI dışındaki her nesneyi "kaçırıldı" saymak olurdu.

**MLflow.** Ölçüm üreten dört araçta da isteğe bağlı kayıt. Kutu kapalıyken ultralytics'in
varsayılan açık gelen kaydı da kapatılıyor.

**Dayanıklılık koşusu.** "Ne kadar hızlı" değil "uzun koşuda ayakta mı": bellek, takas ve
sıcaklık örneklenip GEÇTİ/UYARI/KALDI değerlendirmesi çıkıyor. Hız ölçümüne p99, sivrilme
ve sürüklenme eklendi.

**Labelapp editörü.** Yakınlaştırma/kaydırma, kılavuz çizgileri, geri al/yinele, kutunun
üstünde sınıf paneli, küçük resim ızgarası, araç rayı, 1-9 kısayolları, görseli silme.
İndirilen YOLO veri setleri (`images/<bölüm>` ↔ `labels/<bölüm>`) artık açılabiliyor.

**Model seçimi.** 165 ağırlık, iki kademeli (aile → sürüm) seçici; liste ultralytics'in kendi
listesinden geliyor ve alan yazılabilir.

### 4.3.0'da neler değişti

- **⇩ COCO / Pascal VOC içe aktarma** (Veri Denetçi'den açılır). Dışarıdan gelen veri setlerini
  YOLO txt'ye çevirir. Üç biçimin kutu tanımı farklı; dönüşümdeki bir bölme hatası kutuları
  sessizce kaydırır ve etiket dosyası geçerli görünür. Sınıf eşlemesi tek tek seçilir, taşan
  kutular kırpılır, `iscrowd`/`difficult` işaretliler elenebilir, hepsi raporlanır.
- **⇥ Takip destekli etiketleme** (Labelapp). Bir karede çizdiğin kutuları sonraki karelere
  taşır — 40 karelik klipte aynı nesneyi 40 kez çizmek yerine bir kez çizip sapanları düzeltirsin.
  Lucas-Kanade optik akışı; saf `opencv-python` ile çalışır. Var olan kutunun üstüne yazmaz,
  takip kaybolursa zorlamaz.

### 4.2.0'da neler değişti

- **Yol hafızası.** Dokuz araçta 33 dosya/klasör seçim diyalogu var ve hiçbiri son kullanılan
  yeri hatırlamıyordu; her tur aynı üç beş klasöre onlarca kez elle gidiliyordu. Artık her
  diyalog kendi son klasörünü hatırlıyor. Araç kodlarına dokunulmadı — dil ve temada olduğu
  gibi `QFileDialog` yamalandı.
- **Kurulum betikleri ortamı da kuruyor.** Önceden yalnızca var olan bir python'u buluyorlardı;
  ortamı sen kurmak zorundaydın. `./kur.sh ortam` (Windows'ta `kur.bat ortam`) artık ortamı
  sıfırdan kuruyor — **conda varsa conda ile**, yoksa venv ile — ve `requirements.txt`'i
  yüklüyor. `./kur.sh tam` ikisini birden yapar.

### 4.1.0'da neler değişti

- **Açık/koyu tema.** Kenar çubuğunun dibinde, dil düğmelerinin altında. Seçim dil ile aynı
  dosyada saklanır ve dokuz aracın tamamına işler. Araç kodlarına hiç dokunulmadı; `setStyleSheet`
  yamalanıp koyu temada renkler çevriliyor — dil desteğindeki desenin aynısı. Veri renkleri
  (tespit kutuları, eğri renkleri) bilerek değişmiyor.
- **Platform desteği eşitlendi.** README'de "Windows'ta çalıştırma" diye ayrı bir bölüm vardı;
  sanki uygulama Windows'ta ek şartlarla çalışıyormuş gibi okunuyordu. Kaldırıldı, yerine üç
  sistemi yan yana veren bir yapı kondu. Kodda da asimetri vardı: GStreamer/glib düzeltmesi
  kütüphane yolunu sabit yazdığı için **ARM Linux'ta hiç çalışmıyordu**; artık çoklu-mimari
  dizinleri taranıyor. Eğitimdeki yükleyici süreci varsayılanı Windows'ta da 0 oldu (o da
  macOS gibi `spawn` kullanıyor).

### 4.0.0'da neler değişti

- **◈ Eğitim — dokuzuncu araç.** Döngünün kapandığı yer. Eğitim daha önce Labelapp'in içinde bir
  diyalogdu ve yalnızca hazır ağırlıklardan (`yolo11m` gibi) başlayabiliyordu; **kendi `best.pt`'nin
  üstüne devam etmek mümkün değildi**, yani ince ayar döngüsü aslında hiç kapanmıyordu. Yeni araçta
  başlangıç ağırlığı herhangi bir `.pt` olabilir; cihaz (MPS/CUDA/CPU), erken durdurma, katman
  dondurma, resume ve ara kayıt ayarlanır, kayıp ve mAP eğrisi epoch epoch çizilir.
- **Sızıntılı bölme hatası kapatıldı.** Labelapp'in veri seti dışa aktarımı `random.shuffle` ile
  bölüyordu — oysa bu uygulamada görseller ardışık video karelerinden gelir ve komşu kareler
  birbirinin neredeyse aynısıdır. Aynı an hem train'e hem val'e düşünce doğrulama skoru şişiyor,
  model ezberlediği hâlde iyi görünüyordu. Gerçek karelerle ölçüldüğünde **4 sahnenin 3'ü ikiye
  bölünüyordu; gruplama sonrası sıfır.** Bölme artık Veri Denetçi ile aynı koddan geliyor
  (`boxify/cekirdek/bolme.py`) ve ikinci bir bölme kodu yok.
- **Eğitim öncesi sızıntı denetimi.** Eğitim başlamadan `data.yaml`'daki train ve val bölümleri
  yakın-kopya için taranır; ortak sahne bulunursa örnekleriyle birlikte söylenir ve eğitim
  kullanıcı onaylamadan başlamaz.
- **⇉ Veri seti birleştirme + sınıf eşleme** (Veri Denetçi'den açılır). Farklı setlerde sınıf
  id'leri çakışır — birinde `0=kamyon`, ötekinde `0=tır` olabilir; üst üste kopyalamak etiketleri
  sessizce bozar. Artık her kaynağın her sınıfının hedefte neye denk geleceği tek tek seçilir,
  aynı isimliler kendiliğinden eşlenir, istenmeyen sınıf `(atla)` ile düşürülür. Dosya adı
  çakışması kaynak ön ekiyle çözülür.
- **Kurulum işletim sistemine göre.** `kur.sh` yalnızca Linux'a `.desktop` yazıyordu; macOS'ta
  hiçbir işe yaramadığı hâlde "kuruldu" diyordu. Artık macOS'ta gerçek bir `Boxify.app` paketi
  (`Info.plist` + `sips`/`iconutil` ile `.icns`) üretiyor. Üç betik de python'u ararken PyQt5'in
  yanında **ultralytics'i de** arıyor — conda `base` ortamı bu yüzden yanlışlıkla seçiliyordu.
- **Kare Alıcı ffmpeg yokken sessizce ölüyordu** — `Popen` iş parçacığının içinde patlıyor, hiçbir
  sinyal çıkmıyor ve arayüz ilerlemeyen bir çubukta asılı kalıyordu. Artık hata kurulum komutuyla
  birlikte bildiriliyor ve denetim açılışta yapılıyor.

### 3.0.0'da neler değişti

- **⚖ Model Karşılaştır** — aynı video üzerinde 1–3 YOLO modelini kıyaslayan yeni araç.
  Her modelin **sınıfları tek tek açılıp kapatılabilir** ve istenirse her model **kendi conf /
  IoU / imgsz / maks-tespit ayarıyla** koşturulabilir. Tek modelle de çalışır.
- **Araç geçişlerindeki donmalar giderildi** — üç ayrı kaynak vardı: ana iş parçacığında yapılan
  `YOLO()` çağrısı, gömülü sayfaların ana pencereye taşan alt boyut sınırı ve kurucu içinde
  açılan modal diyalog. Ayrıntı: [Teknik notlar](#teknik-notlar).
- **Araç içindeki düğmeler tıklanamıyordu** — araçlar kendi modüllerinde üst düzey birer
  `QMainWindow` olarak doğuyor; macOS'ta buna yerel bir pencere atanıyor ve `setWindowFlags`
  gömmeden *önce* çağrılırsa o pencere ayakta kalıp konumunu eski koordinatlarından bildiriyordu.
  Araç doğru yerde çiziliyor ama fare isabeti yüzlerce piksel ötede aranıyordu (çok monitörlü
  kurulumda çok belirgin). Artık önce reparent, sonra bayrak. Bkz. [Teknik notlar](#teknik-notlar).
- **Önizlemede tek panel görünüyordu** — `QLabel` kendisine pixmap atanınca boyut talebini
  pixmap kadar yapar. Önizleme kaydırma alanı içindeyken bu bir geri besleme döngüsü kuruyordu
  (büyük pixmap → araç genişler → daha büyük pixmap); araç görünür alanı aşıp yatay kaydırmaya
  düşüyor ve mozaiğin sağ yarısı, yani ikinci/üçüncü model, ekran dışında kalıyordu. Önizlemenin
  boyut talebi artık pixmap'ten bağımsız.
- **Sol panel erişilebilirliği** — Model Karşılaştır'da en çok kullanılan denetimler kıvrımın
  altında kalıyordu. Çıktı klasörü, Klasörü Aç / Sonucu Aç, Başlat ve İptal artık kaydırmayan bir
  şeritte sabit duruyor.
- **Depo düzleştirildi** — kod artık kökte tek bir ağaçta (`boxify.py` + `boxify/`); eski sürüm
  klasörleri kaldırıldı, geçmiş yukarıdaki tag'lerde duruyor.
- **Cihaz seçimi platforma göre** — Apple donanımında artık `cuda:0` yerine **GPU (Apple MPS)**
  sunuluyor. Önceden macOS'ta CUDA seçilebiliyordu ve her kare `Invalid CUDA device` ile patlayıp
  sessizce boş bir rapor üretiyordu; artık bir model hiçbir karede çalışamazsa bu açıkça bildirilir.
- **Çeviri boşlukları kapatıldı** — Hata Analizi, Model Export, Veri Denetçi ve Video Kırpıcı'da
  İngilizce moda düşmeyen 26 etiket tamamlandı.

---

## Genel akış

Ham videodan dağıtıma hazır modele giden yol:

```mermaid
flowchart LR
    A["🎬 Ham video"] --> B["✂ Video Kırpıcı"]
    B --> C["▣ Kare Alıcı"]
    C --> D["⚡ Oto Label"]
    D --> E["✎ Labelapp"]
    E --> F["☰ Veri Denetçi"]
    F --> G["◈ Eğitim"]
    G --> H["◔ Hata Analizi"]
    H -->|"yeni veri turu"| D
    G -->|"best.pt üstüne devam"| G
    G --> J["⚖ Model Karşılaştır"]
    G --> I["⇥ Model Export"]
    J -->|"kazanan model"| I
```

Zincirin tamamı uygulamanın içindedir — eğitim dahil. Hata Analizi'nin çıktısı yeni bir
etiketleme turunu besler ve Eğitim aynı `best.pt`'nin üstünden devam eder; döngü, model hedef
başarıya ulaşana kadar döner.

---

## Araçlar

Dokuz araç, sol kenar çubuğundan ya da ana sayfadaki kartlardan açılır. Her araç ilk tıklamada
yüklenir (tembel yükleme) ve sekme değişse bile arka plandaki işleri — çıkarım, eğitim, export,
kopyalama — çalışmaya devam eder.

### ✂ Video Kırpıcı — videodan işe yarayan zaman aralıklarını kes

Uzun video kayıtlarını oynatıp ilgilendiğin zaman aralıklarını işaretler, **ffmpeg ile kayıpsız**
(yeniden kodlamasız) klipler olarak dışa aktarır. Kesim saniyeler sürer; farklı ışık, açı ve arka
plan içeren bölümleri bol bol almak modelin genellemesini doğrudan iyileştirir.

![Video Kırpıcı](gorseller/video_kirpici.png)

### ▣ Kare Alıcı — kliplerden kare (fotoğraf) çıkar

Klipleri izleyip tek tek kare yakalar ya da belirli fps ile toplu kare çıkarır; eğitim verisinin
ham fotoğrafları burada doğar. Toplu çıkarımda düşük fps (1–2) önerilir — ardışık kareler
birbirinin kopyasıdır ve veri setini şişirir.

![Kare Alıcı](gorseller/kare_alici.png)

**Canlı kaynaktan yakala** — kare yalnızca dosyadan gelmek zorunda değil. Sağ paneldeki adres
alanına `kamera:0` (USB), `rtsp://kullanici:sifre@ip/stream` ya da `hik:192.168.1.64` yazıp
doğrudan veri seti üretebilirsin: verilen aralıkla verilen sayıda kare yakalanır. Canlı kaynakta
aralık **zamana** göre işler (kamera fps'i değişince sıklık kaymasın diye), dosyada kare
sayısına göre.

### ⚡ Oto Label — mevcut modelle kareleri ön etiketle

Eldeki YOLO modeliyle kareleri tarar, YOLO txt etiketleri üretir. Düşük güven eşiğiyle (örn. 0.25)
çalıştırıp elle düzeltmek, sıfırdan etiketlemekten çok daha hızlıdır: fazladan kutuyu silmek,
kaçırılmış nesneyi çizmekten kolaydır. İlk turda hazır bir COCO modeli bile işe yarar.

**Metinle Ara (sıfır-atış)** — hiç modelin yokken de ön etiketleme yapılabilir: aradığın nesneleri
virgülle yazarsın (`forklift, baret, palet`), açık sözlüklü model onları kutular. Ağırlık listeden
seçilir; kurulu değilse ilk çalıştırmada inilir.

Bunun için `requirements.txt`'ye bir şey **eklemek** gerekmiyor: YOLO-World ve YOLOE zaten
`ultralytics`'in içinde. Ama bedava da değil — sınıf adlarını gömmek için CLIP kullanılıyor ve
ultralytics ilk çalıştırmada `clip` paketini **kendiliğinden kurar**, ayrıca ağırlık + metin
gömme modeli olarak ~340 MB iner. Yani ilk kullanımda internet gerekir ve ortamına birkaç paket
eklenir. Yine de Grounding DINO yolundan hafiftir: `transformers`, `sentencepiece` ve ayrı bir
çeviri modeli gelmez.

Çıkan etiketler taslaktır, Labelapp'te gözden geçirilmelidir.

**İlgi alanı (ROI)** — kameranın gördüğü alanın çoğu zaman yarısı alakasızdır: komşu hat, koridor,
tavan. "Çiz…" ile örnek karenin üstüne poligon çizilir; merkezi ROI dışında kalan tespitler
yazılmaz. Poligon, dikdörtgen değil — hat çoğu zaman çapraz geçer ve dikdörtgen ya komşu hattı
içeri alır ya kendi hattının ucunu keser. Koordinatlar 0-1 normalize saklanır, yani ROI 1080p
önizlemede çizilip 4K kayıtta kullanılabilir. Dosya (`roi.json`) veri setinin yanında durur.

![Oto Label](gorseller/oto_label.png)

### ✎ Labelapp — etiketleri elle düzelt / tamamla

Kutu çizme, taşıma ve sınıf atama arayüzü. Oto Label'ın ürettiklerini gözden geçirmek ve eksikleri
tamamlamak için. Klavye kısayollarıyla hızlı gezinme (A/D ile önceki/sonraki kare), sınıf yönetimi
ve uygulama içinden eğitim başlatma da burada.

- **Yakınlaştırma ve kaydırma** — fare tekerleği imlecin altındaki pikseli sabit tutarak
  yakınlaştırır, sağ tuşla sürükleyerek kaydırılır, `Ctrl+0` sığdırır. 1080p bir karede 30
  piksellik bir nesneye sıkı kutu çizmek bunsuz mümkün değildi.
- **Kılavuz çizgileri** — imleci takip eden hizalama çizgileri; kutunun uzak kenarının nereye
  denk geldiği tahmine kalmıyor.
- **Geri al / yinele** — `Ctrl+Z` / `Ctrl+Y`, kare başına 100 adım.
- **Sınıf paneli kutunun üstünde** — kutu çizince sınıf oracıkta yazılır; olmayan bir ad
  yazılırsa sınıf o anda yaratılır. Son kullanılan sınıf yapışkandır, sonraki kutular onunla
  gelir. `1`–`9` tuşları sınıfı seçer, bir kutu seçiliyse onun sınıfını değiştirir.
- **Küçük resim ızgarası** — kareler arka planda üretilen küçük resimlerle listelenir;
  etiketlisi yeşil, etiketsizi soluk. Düz liste görünümüne geçilebilir.
- **Araç rayı** — geri al, yakınlaştırma ve Kutuları Taşı sağdaki dikey rayda; yıkıcı olan
  **Görseli Sil** en altta, ayrı durur.

![Labelapp](gorseller/labelapp.png)

**⇥ Kutuları Taşı** — bu karede çizdiğin kutuları sonraki karelere taşır. Veri ardışık video
karelerinden geldiği için 40 karelik bir klipte aynı nesneyi 40 kez çizmek gerekiyordu; bir kez
çizip taşımak, sonra sapanları düzeltmek çok daha hızlı.

Üç yöntem var; pencere açılınca seçilir:

- **Akıllı takip (SAM 2)** — varsayılan. Nesnenin kendisini hatırlar; dönse, elle kapansa ya da
  kaybolup geri gelse de izler. Model (162 MB) ilk kullanımda bir kez iner. Ekran kartı önerilir.
- **En güçlü takip (SAM 3)** — isteğe bağlı. Ultralytics'e göre takibi SAM 2'den belirgin biçimde güçlü.
  Meta ağırlığı kendiliğinden indirmeye izin vermiyor: [SAM 3 sayfasından](https://huggingface.co/facebook/sam3)
  erişim iste, `sam3.pt` dosyasını indir, pencerede **Dosyayı Seç…** ile göster. Bir kez seçmek yeter;
  yanlış dosya baştan reddedilir. Aşağıdaki ölçüm SAM 3'ü içermiyor.
- **Hızlı takip (optik akış)** — model gerektirmez. Az hareketli nesnede birkaç kare için uygun.

![Takip yöntemi seçimi](gorseller/tasima.png)

Yedi gerçek paketleme videosunda, videonun 15 saniyesinden saniyede 4 kare alınarak ölçüldü.
Referans, elle çizilmiş etiket değil, o iş için eğitilmiş YOLO modelinin güvenli tespitleri:

| | Optik akış | SAM 2 |
|---|---|---|
| Referanslı 156 kutudan doğru taşınan (IoU ≥ 0.5) | 58 | **150** |
| Referansla karşılaştırılabilen kutularda ortalama IoU | 0.86 | **0.90** |
| Kare başına süre (RTX 5090, 2688×1520) | 43 ms | 74 ms |

![Takip destekli etiketleme](gorseller/takip.png)

Takip bir tahmindir, o yüzden güvenlik kuralları var:

- **Var olan kutunun üstüne yazılmaz.** Kutusu olan bir kareye gelinince durur.
- **Nesne görünmüyorsa o kareye yazılmaz.** SAM 2 takibi sürdürür, nesne dönünce devam eder;
  15 kare üst üste görünmezse bırakır.
- **Şüpheli kareler işaretlenir.** Kutu bir karede 1.6 kattan çok büyür ya da küçülürse, model
  kararsızsa ya da nesnelerden biri eksikse kare şüpheli sayılır. **⚑ Şüpheliler** bunlara
  sırayla götürür. Tipik durum: ürün kâğıda sarılınca kutunun kâğıda geçmesi.
- **Geri alınabilir.** Taşıma bitince açılan pencereden hepsi tek tıkla geri alınır.
- **Optik akışta kayma zinciri keser.** Akış güveni kaymayı göremiyor (kutu nesneden tamamen
  ayrıldığında bile 0.99), bu yüzden kutunun içi ilk çizdiğin kareyle karşılaştırılıyor.

Şüpheli işareti her hatayı yakalamaz; taşınanları yine de gözden geçir.

### ☰ Veri Denetçi — denetle, kopyaları ayıkla, sızıntısız böl

Eğitimden önceki kalite kapısı: bozuk/eksik etiketleri bulur, **dHash** ile yakın kopyaları
gruplar, sorunluları karantinaya taşır ve **sahne sızıntısı olmayan** train/val bölmesi üretir
(yakın kopyaların aynı anda train ve val'e düşmesi başarıyı yapay şişirir — bölme bunu engeller).
Hiçbir dosya silinmez; her şey karantina klasörüne taşınır, geri alınabilir.

Buradaki **⇉ Veri Setlerini Birleştir** düğmesi birden çok veri setini tek sete indirger. Setler
arasında sınıf id'leri çakışabilir — birinde `0=kamyon`, ötekinde `0=tır` olabilir; düpedüz üst
üste kopyalamak etiketleri sessizce bozar, model `kamyon` diye `tır` öğrenir. Diyalogda her
kaynağın her sınıfının hedefte neye denk geleceği tek tek seçilir; aynı isimliler kendiliğinden
eşlenir, istemediğin sınıf `(atla)` ile düşürülür (kutusu kalmayan görsel istenirse hiç
alınmaz), dosya adı çakışması kaynak ön ekiyle çözülür. Çıktı doğrudan denetime yüklenebilir.

![Veri Denetçi](gorseller/veri_denetci.png)

**⇩ COCO / VOC İçe Aktar** düğmesi dışarıdan gelen veri setlerini YOLO txt'ye çevirir. Üç biçimin
kutu tanımı farklıdır — COCO `[x, y, w, h]` sol-üst köşeden mutlak, VOC `xmin, ymin, xmax, ymax`
iki köşe, YOLO ise merkez tabanlı ve normalize; dönüşümdeki bir bölme hatası kutuları sessizce
kaydırır, etiket dosyası geçerli görünür ama nesneler yanlış yerdedir. Sınıf eşlemesi
birleştirmedeki gibi tek tek seçilir. Görsel boyutu üstveride yoksa ya da sıfırsa diskten okunur;
sınırları taşan kutular kırpılır, `iscrowd`/`difficult` işaretliler istenirse elenir — hepsi
raporlanır.

Aşağıda tam olarak o tehlikeli durum var: `saha_2024`'te `1 = tir`, `saha_2025`'te `0 = tir`.
Aynı sayı iki sette farklı anlama geliyor; eşleme tablosu ikisini de hedefteki tek `tir` sınıfına
bağlıyor.

![Veri Setlerini Birleştir](gorseller/veri_birlestir.png)

### ◈ Eğitim — veri setini modele dönüştür

Döngünün kapandığı yer: Veri Denetçi'nin ürettiği `data.yaml` burada eğitilir, çıkan `best.pt`
Hata Analizi ve Model Karşılaştır'a girer, oradan gelen bilgiyle veri büyür ve **aynı modelin
üstüne** yeniden eğitilir.

- **Kendi modelinden devam** — başlangıç ağırlığı hazır bir isim ya da senin herhangi bir
  `.pt`'n olabilir. İkinci turdan itibaren doğrusu, önceki turun `best.pt`'sini seçmektir;
  sıfırdan eğitmek öğrenileni atmaktır.
- **Ağırlık seçimi iki kademeli ve kısıtsız** — önce **aile** (yolo11, yolo12, yolo26, yolov8,
  yolov10, yolov9, yolov5, yolov3, RT-DETR, YOLO-NAS, YOLOE), sonra o ailenin **sürümü**.
  165 ağırlığı tek bir açılır listeye sığdırmak kaydırarak aramak demekti.

  Liste elle yazılmıyor: **ultralytics'in kendi indirilebilir ağırlık listesinden** gelir, yani
  yeni bir aile çıktığında kendiliğinden güncellenir. Her ailede sade model başta, özel türevler
  ve tespit dışı görevler (poz, segmentasyon, sınıflandırma, yönlü kutu) parantezle işaretlenip
  sonra gelir. Sürüm alanı **yazılabilir**: listede olmayan bir ad ya da doğrudan bir dosya yolu
  da verilebilir.

  Aynı seçici Labelapp'in eğitim penceresinde de kullanılır — orada ayrı bir on isimlik liste
  vardı ve kullanıcı aynı uygulamada iki farklı model listesi görüyordu.
- **Cihaz seçimi** — Apple donanımında MPS, NVIDIA'da CUDA, ya da CPU.
- **Erken durdurma, katman dondurma, resume, ara kayıt, optimizer, lr, tohum.**
- **Canlı eğri** — kayıp (mavi, düz) ve mAP50-95 (kehribar, kesikli) epoch epoch çizilir; son
  değerler ayrıca sayı olarak yazılır.
- **Eğitimden önce sızıntı denetimi** — `data.yaml`'daki train ve val bölümleri yakın-kopya için
  taranır. Ortak sahne bulunursa örnekleriyle söylenir ve eğitim sen onaylamadan başlamaz; bu
  denetim olmadan şişik bir mAP'ye bakıp modeli iyi sanmak çok kolaydır.
- **Durdurma** — sıradaki epoch sınırında durur, o ana kadarki en iyi ağırlık diskte kalır.
- **Geçmiş sekmesi** — çıktı klasöründeki bütün turlar tabloda listelenir (tarih, epoch, en iyi
  mAP50-95, başlangıç ağırlığı); birden fazla tur seçilince mAP eğrileri üst üste çizilir. Tek
  turun eğrisi "eğitim iyi gitti mi" sorusunu cevaplıyor, asıl karar sorusu ise "bu tur bir
  öncekinden iyi mi" — o da ancak turlar aynı eksene konunca görülüyor. Yanında **hiperparametre
  kıyası** var: seçili turların `args.yaml`'ları yan yana dizilir ve **turlar arasında değişen
  ayarlar işaretlenir**. Skorun neden değiştiğini cevaplayan şey eğrinin kendisi değil, ayarların
  ne değiştiğidir. Kaynağı ultralytics'in her turda yazdığı `results.csv` ve `args.yaml`'dır;
  ek paket gerektirmez.
- **MLflow'a da kaydet** (isteğe bağlı) — açıkken parametreler, epoch metrikleri ve ağırlıklar
  çıktı klasörünün altındaki `mlflow/` dizinine yazılır; sunucu gerekmez, incelemek için
  `mlflow ui --backend-store-uri sqlite:///<çıktı>/mlflow/mlflow.db` yeter. Kutu **kapalıyken
  kayıt da kapatılır**: ultralytics'in MLflow geri çağrımı varsayılan olarak açıktır ve mlflow
  kurulu bir makinede kimse istemeden kayıt tutmaya başlar.

  Aynı kutu **Model Karşılaştır, Hata Analizi ve Model Export**'ta da var — ölçüm üreten her
  araçta. Model Karşılaştır her modeli, Model Export her ölçülen dosyayı ayrı tur olarak yazar
  (MLflow'un kıyas ekranı turları yan yana koyduğu için hepsini tek tura tıkmak o ekranı işe
  yaramaz yapardı); Hata Analizi tek bir skoru değil kaçırma/uydurma/karışıklık dökümünü kaydeder.

  Depo SQLite'tır (`mlflow/mlflow.db`): dosya tabanlı depo MLflow 3.x'te bakım moduna alındı ve
  `file:` adresiyle kayıt açmak istisna fırlatıyor.

Eğitim ayrı bir süreçte değil, ayrı bir **iş parçacığında** koşar ve ilerleme stdout ayrıştırarak
değil ultralytics'in `add_callback`'iyle alınır.

![Eğitim](gorseller/egitim.png)

### ◔ Hata Analizi — model nerede yanılıyor + sırada ne etiketlenmeli

Modeli etiketli sette koşturup kaçırma / uydurma / sınıf karışıklığı dökümü çıkarır. **Aktif
öğrenme** sekmesi, modelin en kararsız kaldığı kareleri öne çıkarır — bir sonraki etiketleme
turunda rastgele kare seçmekten çok daha verimlidir.

![Hata Analizi](gorseller/hata_analizi.png)

### ⚖ Model Karşılaştır — aynı videoda 1–3 modeli ve seçilen sınıfları kıyasla

Aynı video üzerinde **1–3 YOLO modelini** aynı anda koşturur; her kare önce ortak bir panel
yüksekliğine ölçeklenir (tüm modeller **birebir aynı pikselleri** görsün diye), sonra sırayla her
modelden geçirilir. Tespitler model adı/renk etiketiyle yan yana — dikey videoda alt alta —
bindirilip tek bir karşılaştırma videosuna yazılır; istersen model başına ayrı video da çıkar.

Her modelin **sınıfları tek tek açılıp kapatılabilir** (ör. A'da yalnızca `tir`, B'de hepsi) ve
istenirse her model **kendi conf / IoU / imgsz / maks-tespit ayarıyla** koşturulabilir. Varsayılan
ortak ayardır — kıyası adil tutan budur; özel ayar açıldığında rapor bunu ayrıca not eder.

Rapor; model başına tespit sayısı, kare başına tespit, ortalama güven, boş kare oranı ve hız
(ort. ms / fps) verir. Modellerin sınıf kümeleri farklıysa "toplam tespit sayılarını doğrudan
kıyaslamak yanıltıcı olabilir" uyarısını da basar. Tek model seçilirse çıktı bir kıyas değil,
o modelin video üzerindeki davranış dökümüdür.

> Hız rakamları kabaca fikir verir; kesin ölçüm için Model Export'taki Hız Ölçümü'nü kullan.

![Model Karşılaştır](gorseller/model_karsilastir.png)

### ◎ Doğruluk Kıyası — iki veya daha fazla modeli kıyasla, sunum raporu ve MLflow'a yaz

Model Karşılaştır "hangisi daha çok tespit etti" sorusunu cevaplar; bu araç "hangisi **doğru**
tespit etti" sorusunu. **Sayı sınırı olmadan** istenen kadar `.pt` eklenir; iki kipte çalışır:

| | `data.yaml` seçili | `data.yaml` boş |
|---|---|---|
| Kaynak | Her model aynı veride, aynı ayarla ultralytics `val()` ile ölçülür | Ultralytics'in her `.pt` içine yazdığı eğitim sonucu (`train_metrics`) ve epoch eğrileri (`train_results`) |
| Ne kadar adil | Birebir kıyas | Her model **kendi** val setinde ölçülmüştür — hızlı ön bakış; rapor bunu açıkça yazar |
| Ek çıktı | Sınıf bazında mAP, karışıklık matrisi ve PR eğrisi | — |

Her iki kipte:

- **Özet** — mAP50, mAP50-95, kesinlik, duyarlılık, F1, ms/görsel, imgsz, parametre sayısı ve
  dosya boyutu; her sütunun en iyisi vurgulu, satırlar mAP50-95'e göre sıralı.
- **Her model kendi eğitim boyutunda** ölçülür (varsayılan) — 1280 ile eğitilmiş modeli 640'ta
  ölçmek onu haksız yere kötü gösterir. Kapatılırsa ortak imgsz kullanılır.
- **Adil hız** — her model ölçülmeden önce ısıtılır; listedeki sıra süreyi etkilemez.
- **Sınıf kapsamı** — bir modelin bilip ötekinin bilmediği sınıflar ("Leke") rapora yazılır.

**Sınıf eşleme.** Modelin sınıf listesi veriden farklıysa (sayı ya da sıra) ultralytics sınıf
numaralarını doğrudan karşılaştırdığı için ölçüm sessizce yanlış çıkar — modelde 1 = "Leke",
veride 1 = "Makine_1" olabilir. Araç etiketleri **adla** modelin sırasına çevirip geçici bir veri
görünümü kurar (görseller kopyalanmaz, bağ verilir); modelin bilmediği sınıflar değerlendirme
dışında kalır ve not sütununa yazılır.

**Sunum raporu.** Her koşu çıktı klasöründe `kiyas_<zaman>/` altında toplanır: `rapor.html`
(özet tablo, çubuk grafikler, epoch eğrisi, model künyeleri, doğrulama grafikleri — hepsi dosyanın
içinde; e-postayla gönderilebilir, yazdırılabilir), `rapor.csv`, `rapor.txt` ve model başına
grafik klasörleri. **Raporu Aç** düğmesi tarayıcıda açar.

**MLflow ile kıyas.** "MLflow'a da kaydet" işaretliyse her model `boxify-dogruluk-kiyasi`
deneyine ayrı bir tur olarak yazılır: parametreler (mimari, eğitim verisi, imgsz…), genel ve
sınıf bazında metrikler, **epoch eğrileri adımlı metrik olarak** (turlar seçilince üst üste
çizilir) ve doğrulama grafikleri. Koşunun tamamı ayrıca bir `…_OZET` turuna HTML raporla birlikte
yazılır. Aynı koşunun turları ortak `kiyas_id` etiketini taşır. **MLflow'da Aç** düğmesi yerel bir
`mlflow ui` başlatıp tarayıcıda açar. Elle açmak için:

```bash
mlflow ui --backend-store-uri sqlite:///<çıktı>/mlflow/mlflow.db
```

### ⇥ Model Export — dağıtım biçimine çevir, hız ve sapmayı ölç

Eğitilen modeli **ONNX / TensorRT / OpenVINO**'ya aktarır; ısınmalı hız ölçümü yapar
(ortalama – medyan – p95), çalıştırma kapasitesini ve **dönüşüm sapmasını** (dönüştürülen modelin
orijinalden ne kadar saptığını) raporlar. Ölçümü hedef donanımda yapmak esastır.

![Model Export](gorseller/model_export.png)

**Dayanıklılık koşusu** — "ne kadar hızlı" ile "uzun koşuda ayakta mı" farklı sorulardır ve
sahaya giden bir sistemde ikincisi belirleyicidir. Süre alanına 0'dan büyük bir değer verirsen
model o kadar dakika aralıksız çalışır; bellek, takas ve (okunabiliyorsa) sıcaklık beş saniyede
bir örneklenir. Sonunda eksen eksen bir **GEÇTİ / UYARI / KALDI** değerlendirmesi çıkar: bellek
sızıntısı, takas artışı, sıcaklık, hız sürüklenmesi ve arada gelen çıkarım hataları. Örnekler
ayrıca CSV olarak yazılır.

Bir kural: **okunamayan eksen GEÇTİ değil UYARI sayılır.** macOS ve Windows'ta sıcaklık sensörü
ek yazılım olmadan okunamaz; ölçemediğini geçmiş saymak raporu olduğundan güvenli gösterirdi.

**Kararlılık ölçümü** — ortalama ve p95, ısınmış ve sabit bir makinede yeterli. Gerçek dağıtım
donanımında (özellikle Jetson gibi pasif soğutmalı kartlarda) sorun ortalamada değil kuyruğunda
çıkar. Rapor bu yüzden ayrıca **p99, en kötü kare, standart sapma, sivrilme sayısı** (medyanın iki
katını aşan kare) ve **sürüklenme** verir: koşu eşit pencerelere bölünüp her birinin p50'si
çıkarılır, son pencere ilkinden %15'ten fazla yüksekse rapor ısınma/kısıtlama uyarısı basar.
Sahadaki sürekli hız ilk pencereninki değil, son pencereninkidir.

### ✦ İpuçları sayfası

Genel akışın nasıl işlediği ve her aracın püf noktaları uygulamanın içinde de anlatılır
(2.0.1 ile eklendi):

![İpuçları](gorseller/ipuclari.png)

### 🌐 TR / EN arayüz dili

2.0.2 ile kenar çubuğunun dibindeki düğmelerden arayüz dili değiştirilebilir; uygulama yeniden
başlatılarak seçim her yere işlenir:

![English UI](gorseller/anasayfa_en.png)

### ☀ / ☾ Açık ve koyu tema

Dil düğmelerinin hemen altında tema seçimi var. Seçim `~/.config/boxify4/ayarlar.json`
dosyasında dille birlikte saklanır ve dokuz aracın tamamına işler:

![Koyu tema](gorseller/anasayfa_koyu.png)

Koyu temanın vurgusu mordur — Roboflow benzeri etiketleme araçlarının görsel diline
yaklaşmak için seçildi. Açık tema bilinçli olarak mavi ve düşük parlamalı kalır; gündüz
uzun süre çalışan kullanıcı için.

Koyu tema, araç kodlarının hiçbirine dokunmadan çalışıyor. Araçlar kendi ayrıntı stillerini
`setStyleSheet` ile ve renkleri doğrudan yazarak veriyor — 119 çağrı, ~15 ayrı ton. Bunları tek
tek düzenlemek hem riskliydi hem de sonradan yazılacak her araçta aynı işi gerektirirdi. Onun
yerine dil desteğindeki desen uygulandı: `setStyleSheet` yamalanıyor ve koyu temada stil
metnindeki açık palet renkleri koyu karşılıklarıyla değiştiriliyor.

İki şey bilerek dışarıda bırakıldı:

- **Veri renkleri** (tespit kutuları, sınıf renkleri, eğri renkleri) iki temada da aynıdır.
  Renk körlüğü gözetilerek seçildiler ve koyu tuval üzerinde okunuyorlar; temaya göre
  değiştirmek o dengeyi bozardı. Zaten yalnızca `QColor`/`QPainter` ile kullanılıyorlar,
  dönüşüm ise sadece stil metinlerine bakıyor.
- **Görüntü ve video tuvalleri** kendi boyamasını `QPainter` ile yaptığı için stil yamasının
  dışında kalır; zemin rengini `tema.renk()`ten isteyerek temayı yine de izlerler. Üstlerine
  çizilen kutu ve sınıf renkleri iki temada da aynı kalır.

Kendi boyamasını yapan widget'lar (ör. Eğitim'deki kayıp/mAP eğrisi) rengi `tema.renk()`
üzerinden ister; onlar için yamalama yeterli olmaz.

---

## Testler

```bash
./testler/calistir.sh          # hepsi (21 test)
./testler/calistir.sh hizli    # ekran gerektirenleri atla
```

Testler dış veri istemez — kare, video ve etiketleri kendileri üretip geçici klasörde tutar.
Gerçek model gerektiren yerlerde `testler/sahte/ultralytics` devreye girer; amaç modelin
doğruluğunu değil, Boxify'ın modelle doğru konuşup konuşmadığını sınamak.

Çoğu, gerçekten yaşanmış bir hatanın peşinden yazıldı ve o hatanın nöbetçisi:
sızıntısız bölme, sınıf eşleme, fare isabeti, araç geçişlerindeki donma, üç platformun
eşitliği, dört dil/tema kombinasyonu, yol hafızası. Hangi testin neyi koruduğu
[`testler/README.md`](testler/README.md) içinde tek tek yazılı.

---

## Mimari — çekirdek ve adaptörler

Boxify üç katmandan oluşur; her katman yalnızca altındakini tanır:

```text
boxify/araclar/      pencereler ve arka plan işçileri (PyQt5)
      ↓
boxify/adaptorler/   dış dünya: ultralytics, OpenCV, kameralar, SAM 2, MLflow, ffmpeg
      ↓
boxify/cekirdek/     kurallar ve portlar: yalnız standart kütüphane, numpy, PyYAML
```

Portlar: `KareKaynagi` (kare nereden gelir), `CikarimMotoru` (tespiti kim yapar), `Takipci` (kutu
sonraki kareye nasıl taşınır). `testler/test_mimari.py` bütün import satırlarını okur; bir araç
doğrudan ultralytics'i ya da çekirdek PyQt5'i çağırırsa dosya ve satırıyla düşer.

Pratikte kazandırdığı: **kaynak adresi tek bir metin alanı.** Kullanıcı `kamera:0`, `rtsp://…`
ya da `hik:192.168.1.64` yazıyor; hangi adaptörün açılacağına adres karar veriyor. Yeni bir
kamera türü eklemek ne arayüzü ne araçları değiştiriyor.

Yeni araç, kamera, motor ya da takip yöntemi ekleme adımları:
**[`docs/MIMARI.md`](docs/MIMARI.md)**.

`.engine` modeller ultralytics üzerinden çalışır. Ham TensorRT motoru da depoda var ama deneysel:
kendiliğinden seçilmez, kodda `motor_ac(yol, ham_tensorrt=True)` ile istenir.

### Hikrobot kameralar ve MVS SDK

İki ayrı şey karıştırılmasın:

| Ürün | Nasıl bağlanılır |
|---|---|
| **Hikvision** güvenlik/IP kameraları | `rtsp://kullanici:sifre@ip/Streaming/Channels/101` — SDK gerekmez |
| **Hikrobot** endüstriyel (makine görüşü) kameralar | `hik:192.168.1.64` — **MVS SDK** gerekir |

**MVS SDK depoda tutulamaz**: pip paketi değil, Hikrobot'un kurulum paketidir. Boxify onu
kurulu olduğu yerde arar:

| Sistem | Aranan yol |
|---|---|
| Windows | `C:\Program Files (x86)\MVS\Development\Samples\Python\MvImport` |
| Linux / Jetson | `/opt/MVS/Samples/<mimari>/Python/MvImport` (Jetson'da `aarch64`) |

Başka bir yere kurduysan `MVCAM_SDK_PATH` ortam değişkenini ayarla. SDK bulunamazsa Boxify
hangi yollara baktığını tek tek söyler ve güvenlik kamerası için MVS gerekmediğini hatırlatır.

Adaptör iki yol dener: makinede kendi `hik_camera` sarmalayıcın varsa onu kullanır (sahada
denenmiş kod), yoksa SDK'ya doğrudan gider (cihaz tarama → aç → akış → `MV_CC_GetImageBuffer` →
BGR'ye çevir).

> **Doğrulama durumu.** Klasör, video, USB kamera ve RTSP adaptörleri bu makinede çalıştırılarak
> sınandı. Hikrobot (MVS) ve ham TensorRT adaptörleri, çalışan sürücülerin port karşılığıdır;
> sözleşmeye uydukları test edildi ama **ilgili donanım olmadan çalıştırılamadılar**. İlk kez
> gerçek kamerada/kartta koşarken çıktılarını gözle doğrulayın — TensorRT'yi ultralytics
> motoruyla karşılaştırmak en hızlı kontrol.

---

## Depo yapısı

```
Boxify/
├── README.md                 # bu dosya
├── LICENSE                   # AGPL-3.0
├── TICARI-LISANS.md          # kapalı kaynak kullanım için ikinci seçenek
├── LICENSES/                 # AGPL, GPL, LGPL, Apache tam metinleri ve eski sürümlerin MIT'si
├── THIRD-PARTY-NOTICES.md    # bileşenler ve lisansları
├── MARKA.md                  # ad ve logo kullanımı
├── CONTRIBUTING.md           # katkı kuralları
├── boxify.py                 # başlatıcı (glib düzeltmesi + dil yamaları + QApplication)
├── requirements.txt
├── ikon.png                  # uygulama ikonu
├── kur.sh                    # macOS (Boxify.app) ve Linux (boxify.desktop) kurulumu
├── kur.bat / kur.ps1         # Windows masaüstü + Başlat Menüsü kısayolu
├── gorseller/                # ekran görüntüleri
├── testler/                  # 24 test + sahte ultralytics + calistir.sh
├── docs/MIMARI.md            # mimari rehberi: katmanlar, portlar, "yeni X nasıl eklenir"
└── boxify/
    ├── __init__.py           # sürüm bilgisi (5.0.0)
    ├── ana_pencere.py        # kabuk: kenar çubuğu + sayfa yığını + dil değiştirici
    ├── dil.py                # TR/EN dil eklentisi: sözlük + PyQt çeviri yamaları
    ├── tema.py               # açık/koyu tema: palet + stil renk çevirisi
    ├── proje.py              # dosya diyaloglarının son kullandığı klasör hafızası
    ├── hata_yakala.py        # beklenmeyen hata uygulamayı kapatmasın, günlüğe yazılsın
    ├── gstreamer_yardim.py   # Linux'a özgü GStreamer/glib düzeltmesi
    ├── klasor_ac.py          # işletim sistemine göre "klasörü aç"
    ├── sayfalar/             # ana sayfa ve ipuçları
    ├── cekirdek/             # KURALLAR
    │   ├── portlar.py        # KareKaynagi · CikarimMotoru · Takipci
    │   ├── tipler.py         # Kare · Tespit · KaynakBilgi
    │   ├── dosya.py          # görsel ↔ etiket eşlemesi, çakışmayan çıktı adları
    │   ├── etiket.py         # YOLO .txt okuma, denetleme, yazma
    │   ├── veri_yaml.py      # data.yaml ve sınıf adları
    │   ├── bolme.py          # yakın-kopya gruplama + sızıntısız bölme
    │   └── roi.py · geometri.py · metin.py
    ├── adaptorler/           # DIŞ DÜNYA
    │   ├── kaynak.py         # klasör, video, USB/RTSP kamera, Hikrobot
    │   ├── cikarim.py        # ultralytics (ve deneysel ham TensorRT)
    │   ├── takip_akis.py · takip_sam.py
    │   ├── gorsel.py         # görsel oku/yaz, kutu çiz
    │   └── mlflow_kayit.py · dayaniklilik.py · ffmpeg.py
    └── araclar/              # PENCERELER
        ├── __init__.py       # araç kaydı (ad, açıklama, ipuçları, modül)
        ├── ortak/            # araçların paylaştığı Qt parçaları (model seçici, ROI, …)
        ├── video_kirpici.py · kare_alici.py · oto_label.py
        ├── labelapp/         # core/ (veri) + ui/ (arayüz)
        ├── veri_denetci.py · veri_birlestir.py · veri_ice_aktar.py
        ├── egitim.py · hata_analizi.py · model_karsilastir.py
        ├── dogruluk_kiyasi.py · kiyas_cekirdek.py
        └── model_export.py
```

Eski sürümlerin dosya düzeni farklıydı (her sürüm ayrı bir klasördü); onları görmek için ilgili
tag'e geçebilirsin — bkz. [Sürüm geçmişi](#sürüm-geçmişi).

---

## Teknik notlar

- **Tembel yükleme:** `ultralytics`/`cv2` gibi ağır bağımlılıklar açılışı yavaşlatmasın diye her
  aracın modülü ancak araç ilk kez açıldığında import edilir. Import'un kendisi de arayüz
  iş parçacığında değil, ayrı bir QThread'de yapılır — pencere yükleme boyunca yanıt verir.
- **Arka plan işleri:** Araçların QThread işçileri sekme değişince durmaz; uzun süren çıkarım ve
  export işleri arka planda sürer.
- **Model üstverisi arka planda okunur:** Model seçildiğinde sınıf adları için gereken
  `from ultralytics import YOLO` ilk çağrıda torch'u da yükler (saniyeler sürer). Bu okuma ortak
  bir yardımcıya (`araclar/ortak/model_bilgi.py`) alındı; Model Karşılaştır, Oto Label ve Hata Analizi
  bunu kullanır, dolayısıyla model seçmek arayüzü kilitlemez.
- **Sayfa geçişleri:** Araçlar tek başına çalışmak için kendilerine geniş bir alt boyut sınırı
  koyar (ör. 1360×840). Yığına doğrudan gömülseler bu sınır ana pencereye taşınır ve her yeni
  araçta pencere zorla büyür. Bu yüzden her araç sayfası bir kaydırma alanına sarılır: pencere
  küçük kalabilir, sığmayan araç kendi içinde kaydırılır.
- **Önizleme boyut talebi:** Görsel önizleyen `QLabel`'lar (Model Karşılaştır, Oto Label) boyut
  taleplerini pixmap'ten değil sabit küçük bir değerden bildirir. Aksi hâlde kaydırma alanı içinde
  pixmap ↔ genişlik geri beslemesi kurulur ve araç görünür alanı aşar.
- **Gömme sırası (fare isabeti):** Araç sayfası önce kaydırma alanına verilir, `setWindowFlags(
  Qt.Widget)` ancak ondan sonra çağrılır. Ters sırada, araç üst düzeyken aldığı yerel pencere
  ayakta kalır ve fare isabet testi widget'ları gerçekte çizildikleri yerde değil, o hayalet
  pencerenin koordinatlarında arar — araç içindeki hiçbir düğmeye basılamaz.
- **Arka planda medya:** Video Kırpıcı ve Kare Alıcı, sayfaları gizlendiğinde oynatmayı
  duraklatır — yoksa QMediaPlayer görünmeyen bir videoyu çözmeye devam eder ve öndeki aracı
  yavaşlatır.
- **Kurucuda modal diyalog yok:** Henüz gösterilmemiş bir pencereye bağlanan modal uyarı bazı
  masaüstlerinde diğer pencerelerin arkasında kalıp uygulamayı kilitlenmiş gösterir. Eksik ffmpeg
  gibi uyarılar bu yüzden durum çubuğunda verilir, modal kutu yalnızca ilgili işleme basılınca
  çıkar. Denetim ve kurulum ipucu tek yerde: `boxify/adaptorler/ffmpeg.py`.
- **İş parçacığında dış süreç:** `subprocess.Popen` bir QThread içinde `FileNotFoundError`
  atarsa hiçbir sinyal çıkmaz ve arayüz ilerlemeyen bir çubukta asılı kalır. ffmpeg çağıran
  işçiler bu yüzden `Popen`'i her zaman try/except içinde açar ve hatayı `error` sinyaliyle
  bildirir.
- **Panel düzeni her araçta aynı:** kaynak listesi (varsa) solda, önizleme ortada, **ayarlar ve
  başlat düğmesi sağda**. Bir dönem Model Karşılaştır ve Eğitim ayarları sola koyuyordu —
  kaynak listeleri olmadığı için sol boştaydı. Yedi araçta "ayarlar sağda" alışkanlığı kuran
  kullanıcı o ikisinde her seferinde gözle arıyordu. `testler/test_duzen.py` bu kuralı ölçüyor.
- **Yol hafızası:** Dokuz araçta toplam 33 dosya/klasör seçim diyalogu var ve bir tur bunların
  arasında gidip gelmekle geçiyor. Her diyalog en son nereyi açtığını hatırlar
  (`boxify/proje.py`), böylece aynı klasöre onlarca kez elle gidilmez. Anahtar diyalogun
  başlığıdır — her alan kendi hafızasını tutar, çıktı klasörü seçerken model klasörü
  önerilmez. Çağıran zaten bir başlangıç verdiyse ona dokunulmaz.
- **Tek bölme kodu:** Yakın-kopya gruplaması ve train/val/test dağıtımı yalnızca
  `boxify/cekirdek/bolme.py`'de. Bir zamanlar iki uygulama vardı — Veri Denetçi'ninki gruplu,
  Labelapp'inki `random.shuffle` — ve eğitim düğmesi yanlış olana bağlıydı. İkinci bir bölme kodu
  yazılmamalı: bir grubun ikiye ayrılması sessizce şişik bir mAP üretir.
- **Eğitim metin betiği değil:** Eğitim eskiden Python kaynağını f-string ile kurup `python -c`
  ile çalıştırıyordu; yolunda tek tırnak olan bir klasör (`Ali'nin kayitlari`) sözdizimi hatası
  veriyordu. Artık ultralytics doğrudan çağrılıyor, ilerleme de stdout ayrıştırarak değil
  `add_callback` ile alınıyor. Eğitim bitince ultralytics `best.pt`'yi bir kez daha doğrular ve
  aynı geri çağrımı tetikler; o tur eğriye ikinci kez nokta koymasın diye numarası toplam
  epoch'u aştığında elenir.
- **Tek başına çalıştırma:** Her araç modülü bağımsız da açılabilir:
  `python -m boxify.araclar.veri_denetci` (sürüm klasörünün içinde).
- **Veri güvenliği:** Hiçbir araç dosya silmez; temizlik daima karantina klasörüne taşımadır.
- **Renk körlüğü dostu tema:** Arayüz kırmızı-yeşil ayrımına dayanmaz; vurgular mavi (ikincil
  olarak koyu metinli kehribar), durumlar ayrıca metin ve çizgi deseniyle verilir. Görüntü/video
  tuvalleri kasıtlı olarak koyu kalır — kutu renkleri üzerinde daha iyi seçilir.
- **GStreamer düzeltmesi:** Conda glib'i ile sistem gstreamer eklentileri çakıştığında çıkan
  "missing a plug-in" hatası başlatıcıda `LD_PRELOAD` ile otomatik düzeltilir
  (kapatmak için `VK_NO_GLIB_FIX=1`).
- **Dil mimarisi (2.0.2):** İngilizce, araç kodlarına dokunmadan eklendi — PyQt metin API'leri
  (setText, setToolTip, QMessageBox…) monkey-patch ile bir çeviri sözlüğünden geçirilir; sözlükte
  karşılığı olmayan metin (dosya yolu, sınıf adı…) olduğu gibi kalır. Türkçe moddayken hiçbir yama
  kurulmaz. Yeni dil eklemek için `boxify/dil.py` içindeki `SOZLUK`/`KALIPLAR` yapısına bir sözlük
  eklemek ve `DILLER`'i genişletmek yeterlidir.

---

## Lisans

Copyright (c) 2026 Muhammed Talha YAYLA

Boxify [AGPL-3.0](LICENSE) lisanslıdır: kullanabilir, değiştirebilir ve dağıtabilirsin; dağıttığın ya da
değiştirip ağ üzerinden kullandırdığın sürümün kaynağını da aynı lisansla açman gerekir. Kaynağını açmak
istemeyenler için **ticari lisans** var: [`TICARI-LISANS.md`](TICARI-LISANS.md).

`v5.0.0` ve öncesi MIT lisansıyla yayımlandı ve öyle kalır.

- [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md) — kullanılan bileşenler ve lisansları
- [`LICENSES/`](LICENSES/) — lisansların tam metinleri
- [`docs/LISANSLAR.md`](docs/LISANSLAR.md) — şirkette kullanırken ya da satarken ne gerekir
- [`MARKA.md`](MARKA.md) — "Boxify" adı ve logosu AGPL kapsamında değildir
