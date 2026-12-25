# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Boxify dil eklentisi — TR/EN arayüz dili desteği.

Eklenti yaklaşımı: araç modüllerinin koduna dokunulmaz. İngilizce seçiliyken
PyQt'nin metin API'leri (QLabel/QPushButton kurucuları, setText, setToolTip,
QMessageBox, dosya diyaloğu başlıkları…) bir kez yamalanır ve her metin
SOZLUK'ten geçirilir. Sözlükte karşılığı olmayan metin olduğu gibi kalır,
bu yüzden yamalar veri taşıyan metinlere (dosya yolları, sınıf adları…)
zarar veremez. Sayaç ve durum mesajları gibi çalışma anında üretilen
metinler KALIPLAR'daki desenlerle çevrilir.

Dil ayarı ~/.config/boxify4/ayarlar.json dosyasında saklanır; değişiklik
uygulama yeniden başlatılınca bütünüyle etkinleşir (kenar çubuğundaki
TR/EN düğmeleri yeniden başlatmayı kendisi yapar).
"""

import json
import os
import re

AYAR_DIZIN = os.path.join(os.path.expanduser("~"), ".config", "boxify4")
AYAR_DOSYA = os.path.join(AYAR_DIZIN, "ayarlar.json")
DILLER = ("tr", "en")

_dil = "tr"
_yamalar_kuruldu = False


def dil_yukle() -> str:
    """Kayıtlı dili oku (yoksa/bozuksa tr)."""
    global _dil
    _dil = "tr"
    try:
        with open(AYAR_DOSYA, encoding="utf-8") as f:
            kod = json.load(f).get("dil", "tr")
        if kod in DILLER:
            _dil = kod
    except Exception:
        pass
    return _dil


def dil_kaydet(kod: str):
    if kod not in DILLER:
        raise ValueError(kod)
    os.makedirs(AYAR_DIZIN, exist_ok=True)
    ayar = {}
    try:
        with open(AYAR_DOSYA, encoding="utf-8") as f:
            ayar = json.load(f)
    except Exception:
        pass
    ayar["dil"] = kod
    with open(AYAR_DOSYA, "w", encoding="utf-8") as f:
        json.dump(ayar, f, ensure_ascii=False, indent=2)


def aktif_dil() -> str:
    return _dil


def tr(metin):
    """Metni aktif dile çevir; karşılığı yoksa olduğu gibi döndür."""
    if _dil == "tr" or not isinstance(metin, str) or not metin:
        return metin
    ceviri = SOZLUK.get(metin)
    if ceviri is not None:
        return ceviri
    for desen, kalip in KALIPLAR:
        m = desen.match(metin)
        if m:
            parcalar = tuple(tr(g) for g in m.groups())
            return kalip(m, parcalar) if callable(kalip) else kalip.format(*parcalar)
    return metin


def _cogul(sayi: str, tekil: str, cogul: str) -> str:
    return tekil if sayi == "1" else cogul


# ── Çalışma anı desenleri ────────────────────────────────────────────────────
# Sayaçlar ve durum mesajları f-string'le üretilir; birebir sözlük eşleşmesi
# tutmaz. Yakalanan gruplar tr()'den tekrar geçer (araç adları da çevrilir).
KALIPLAR = [(re.compile(d), k) for d, k in [
    (r"^(yolo\S+\.pt)   \((.+)\)$", "{}   ({})"),
    # Eğitim ön denetimi
    (r"^train ve val aynı sınıf klasörlerini içermeli\. Farklı olanlar: (.+)$",
     "train and val must contain the same class folders. Different ones: {}"),
    (r"^Eğitim görseli olmayan sınıf: (.+)$", "Classes without training images: {}"),
    (r"^Çok az örnekli sınıf \(en az (\d+) (.+) önerilir\): (.+)$",
     "Classes with very few examples (at least {} {} recommended): {}"),
    (r"^(.+) listesindeki (\d+) görsel diskte yok \(toplam (\d+)\)\. Veri taşındıysa yeniden böl\.$",
     "{} lists {} images that are not on disk (of {}). If the data was moved, split it again."),
    (r"^(.+): (\d+) bozuk etiket satırı var\. .+$",
     "{}: {} broken label lines. ultralytics skips every image that has one; "
     "Data Inspector shows where they are."),
    (r"^(.+): (\d+)/(\d+) görselin etiket dosyası yok\. .+$",
     "{}: {}/{} images have no label file. If they contain objects, the model "
     "learns to ignore those objects."),
    (r"^Eğitimde hiç örneği olmayan sınıf: (.+)$", "Classes with no training example: {}"),
    (r"^Doğrulamada örneği olmayan sınıf \(skoru ölçülemez\): (.+)$",
     "Classes with no validation example (score cannot be measured): {}"),
    (r"^Etiketlerde poligonla düz kutu karışık \((\d+) düz kutu\); .+$",
     "Labels mix polygons and plain boxes ({} plain boxes); segmentation training "
     "may ignore the polygons."),
    (r"^(.+) etiketlerinde data\.yaml'da olmayan sınıf numarası var: (.+)\. Sınıf sayısı (\d+)\.$",
     "{} labels use class ids that are not in data.yaml: {}. Class count: {}."),
    (r"^(\d+) grup hem train hem val tarafında: .+$",
     "{} groups are in both train and val: validation contains near copies of "
     "training frames, so the score will look better than it really is."),
    (r"^sınıflandırma  \|  (\d+) sınıf  \|  (.+)$", "classification  |  {} classes  |  {}"),
    (r"^Sınıf klasörleri bulundu ama train/val ayrımı yok\. [^\n]+\n\n(.+)$",
     "Class folders found, but no train/val split. Copy the images as 80% train and "
     "20% val? Near-identical frames stay on the same side.\n\n{}"),
    # Sistem Denetimi
    (r"^kurulu değil — (.+)$", "not installed — {}"),
    (r"^(\d+) GB boş$", "{} GB free"),
    (r"^Eğitim için en az (\d+) GB yer aç$", "Free at least {} GB for training"),
    (r"^(.+) var ama PyTorch onu kullanmıyor; .+$",
     "{} is present but PyTorch does not use it; training on the CPU is very slow"),
    (r"^(.*): kurulu PyTorch bu kartı çalıştıramıyor$",
     "{}: the installed PyTorch cannot run this card"),
    (r"^PyTorch açılamadı \((.+)\)$", "PyTorch failed to load ({})"),
    (r"^yazılamıyor \((.+)\)$", "not writable ({})"),
    (r"^•  (.+)$", "•  {}"),
    (r"^— (.+)$", "— {}"),
    # kenar çubuğu: "amblem + iki boşluk + araç adı" (ör. "✂  Video Kırpıcı")
    (r"^([✂▣⚡✎☰◔⇥⚖◈⚙◎])  (.+)$", "{}  {}"),
    (r"^sürüm (.+)$", "version {}"),
    # Model Karşılaştır: yuva adı ipucu ve sınıf/kare sayaçları
    (r"^Panelde görünecek ad \(ör\. YOLOv8n\) — boşsa Model (.+)$",
     "Name shown on the panel (e.g. YOLOv8n) — Model {} if empty"),
    (r"^Tahmini işlenecek kare: ~(\d+)  \((\d+) çıkarım\)$",
     "Estimated frames to process: ~{}  ({} inferences)"),
    (r"^Tüm sınıflar açık \((\d+)\)$", "All classes on ({})"),
    (r"^(\d+)/(\d+) sınıf açık: (.+)$", "{}/{} classes on: {}"),
    (r"^(yolo\S*|rtdetr|diger)  \((\d+) model\)$", "{}  ({} models)"),
    (r"^Model (.+) seç$", "Choose model {}"),
    (r"^(.+) yükleniyor…$", "Loading {}…"),
    # ffmpeg eksik uyarısı: "Eksik: ffmpeg, ffprobe — kırpma devre dışı. Kurulum: …"
    (r"^Eksik: (.+) — kırpma devre dışı\. Kurulum: (.+)$",
     "Missing: {} — trimming disabled. Install with: {}"),
    (r"^Eksik: (.+) — kare çıkarma devre dışı\. Kurulum: (.+)$",
     "Missing: {} — frame extraction disabled. Install with: {}"),
    (r"^ffmpeg bulunamadı\. Kurulum: (.+)$",
     "ffmpeg not found. Install with: {}"),
    (r"^(.+) açılamadı$", "{} could not be opened"),
    (r"^(\d+) görsel$",
     lambda m, p: f"{p[0]} {_cogul(p[0], 'image', 'images')}"),
    (r"^(\d+) kayıt$",
     lambda m, p: f"{p[0]} {_cogul(p[0], 'record', 'records')}"),
    (r"^(\d+) klip$",
     lambda m, p: f"{p[0]} {_cogul(p[0], 'clip', 'clips')}"),
    (r"^(\d+) model$",
     lambda m, p: f"{p[0]} {_cogul(p[0], 'model', 'models')}"),
    (r"^(\d+) klip  →  (.+)$", "{} clips  →  {}"),
    (r"^(\d+) video eklendi: (.+)$", "{} videos added: {}"),
    (r"^(\d+) görsel bulundu\.$", "{} images found."),
    (r"^(\d+) görsel bulundu: (.+)$", "{} images found: {}"),
    (r"^(\d+) kare kaydedildi: (.+)$", "{} frames saved: {}"),
    (r"^✅ (\d+) kare kaydedildi\n(.+)$", "✅ {} frames saved\n{}"),
    (r"^(\d+) görsel kopyalandı → (.+)$", "{} images copied → {}"),
    (r"^(\d+) kareye kutu taşındı\.$", "Boxes propagated to {} frames."),
    (r"^Durma sebebi: (.+)$", "Stopped because: {}"),
    (r"^(\d+)\. karede zaten kutu var, üstüne yazılmadı$",
     "frame {} already has boxes, not overwritten"),
    (r"^(\d+)\. kare okunamadı$", "frame {} could not be read"),
    (r"^nesne (\d+) karedir görünmüyor$", "object not visible for {} frames"),
    (r"^kutu nesneden kaydı \(görünüm benzerliği (.+)\)$",
     "box drifted off the object (appearance similarity {})"),
    (r"^(\d+) kare şüpheli: kutu ani değişti ya da bir nesne görünmedi\. "
     r"Önce onlara bak\.$",
     "{} suspicious frames: the box changed abruptly or an object was not "
     "visible. Check those first."),
    (r"^Gözden geçirilecek (\d+) şüpheli kare var$",
     "{} suspicious frames left to review"),
    (r"^(\d+) kayıt karantinaya taşındı → (.+)$",
     "{} records moved to quarantine → {}"),
    (r"^(\d+) kayıt taşındı — denetim tazeleniyor…$",
     "{} records moved — re-running inspection…"),
    (r"^(\d+) / (\d+) kayıt$", "{} / {} records"),
    (r"^Etiketli: (\d+) / (\d+)$", "Labeled: {} / {}"),
    (r"^Test: (\d+)%$", "Test: {}%"),
    (r"^(\d+) sınıf: (.+)$", "{} classes: {}"),
    (r"^Model hazır — (\d+) sınıf: (.+)$", "Model ready — {} classes: {}"),
    (r"^Sınıflar: (.+)$", "Classes: {}"),
    (r"^Model: (.+)$", "Model: {}"),
    (r"^Kaydedildi: (.+)$", "Saved: {}"),
    (r"^✔ Kaydedildi: (.+)$", "✔ Saved: {}"),
    (r"^Yüklendi: (.+)$", "Loaded: {}"),
    (r"^Aktarıldı: (.+)$", "Exported: {}"),
    (r"^Silindi: (.+)$", "Deleted: {}"),
    (r"^Gidildi: (.+)$", "Jumped to: {}"),
    (r"^İşleniyor: (\d+)/(\d+)$", "Processing: {}/{}"),
    (r"^Seçili aralık: (.+)$", "Selected range: {}"),
    (r"^Hedef klasör: (.+)$", "Target folder: {}"),
    (r"^Aralık sonu: (.+)$", "End of range: {}"),
    (r"^ÖNİZLEME: (.+)$", "PREVIEW: {}"),
    (r"^Kareler çıkarılıyor → (.+)$", "Extracting frames → {}"),
    (r"^HATA: (.+)$", "ERROR: {}"),
    (r"^klasör açılamadı — (.+)$", "folder could not be opened — {}"),
    (r"^klip bulunamadı — (.+)$", "clip not found — {}"),
    (r"^kırpma başarısız — (.+)$", "trim failed — {}"),
    (r"^Oynatıcı — (.+)$", "Player — {}"),
    (r"^'(.+)' sınıfı ve (\d+) kutusu silinecek; sonraki sınıfların numarası etiket "
     r"dosyalarında bir azaltılacak\. Geri alınamaz — devam edilsin mi\?$",
     "Class '{}' and its {} boxes will be deleted; later classes move down by one in the "
     "label files. This cannot be undone — continue?"),
    (r"^(.+  \|  .+ bbox)  \|  (\d+) poligon/bozuk satır korunuyor$",
     "{}  |  {} polygon/invalid lines kept"),
    (r"^Çıktı klasörü oluşturulamadı: (.+)$", "Could not create the output folder: {}"),
    (r"^Video açılamadı\.\n(.+)$", "Could not open the video.\n{}"),
]]


# ── Sözlük (TR → EN) ─────────────────────────────────────────────────────────
SOZLUK = {
    # ── Kabuk: kenar çubuğu, durum çubuğu ──
    "Nesne Tespiti Veri ve Model Atölyesi":
        "Object Detection Data & Model Workshop",
    "⌂  Ana Sayfa": "⌂  Home",
    "✦  İpuçları": "✦  Tips",
    "ARAÇLAR": "TOOLS",
    "Ana sayfa": "Home",
    "İpuçları": "Tips",
    "İpuçları — genel akış ve araç püf noktaları":
        "Tips — overall workflow and tool pointers",
    "Genel akış ve her aracın püf noktaları":
        "Overall workflow and each tool's key pointers",
    "Hoş geldin — soldaki çubuktan ya da kartlardan bir araç seç.":
        "Welcome — pick a tool from the sidebar or the cards.",
    "Nesne tespiti için veri seti,\netiketleme ve model atölyesi":
        "Dataset, labeling and model\nworkshop for object detection",
    "Araç yüklenirken hata oluştu (eksik bağımlılık olabilir):":
        "An error occurred while loading the tool (a dependency may be missing):",
    "Arayüz dili":
        "Interface language",
    "Dil değişikliği için uygulama yeniden başlatılacak. Devam edilsin mi?":
        "The application will restart to apply the language change. Continue?",
    "Dil değişikliği": "Language change",
    "Tema": "Theme",
    "Açık tema": "Light theme",
    "Koyu tema": "Dark theme",
    "Tema değişikliği": "Theme change",
    "Tema değişikliği için uygulama yeniden başlatılacak. Devam edilsin mi?":
        "The app will restart to apply the theme change. Continue?",

    # ── Ana sayfa ──
    "Nesne tespiti için veri seti ve model atölyesi":
        "Dataset and model workshop for object detection",
    "Hangi nesneyle çalışırsan çalış — balon, araç, ürün, kusur — "
    "videodan hazır modele giden her adım tek çatı altında.":
        "Whatever object you work with — balloon, vehicle, product, defect — "
        "every step from video to a ready model, under one roof.",
    "Nereden başlayacağını bilmiyorsan soldaki İpuçları sayfasına göz at: "
    "genel akış ve her aracın püf noktaları orada anlatılıyor.":
        "Not sure where to start? Have a look at the Tips page on the left: "
        "the overall workflow and each tool's key pointers are explained there.",

    # ── Araç kaydı: adlar ──
    "Video Kırpıcı": "Video Trimmer",
    "Kare Alıcı": "Frame Grabber",
    "Oto Label": "Auto Label",
    "Veri Denetçi": "Data Inspector",
    "Eğitim": "Training",
    "Hata Analizi": "Error Analysis",
    "Model Karşılaştır": "Model Comparison",
    "Doğruluk Kıyası": "Accuracy Comparison",

    # ── Araç kaydı: özetler ──
    "Videodan işe yarayan zaman aralıklarını kes":
        "Cut the useful time ranges out of your videos",
    "Kliplerden kare (fotoğraf) çıkar":
        "Extract frames (photos) from clips",
    "Mevcut modelle kareleri ön etiketle":
        "Pre-label frames with an existing model",
    "Etiketleri elle düzelt / tamamla":
        "Fix / complete labels by hand",
    "Veriyi denetle, kopyaları ayıkla, sızıntısız böl":
        "Inspect data, weed out duplicates, split without leakage",
    "Veri setini modele dönüştür, kendi modelinin üstüne devam et":
        "Turn the dataset into a model, continue from your own model",
    "Model nerede yanılıyor + sırada ne etiketlenmeli":
        "Where the model fails + what to label next",
    "Aynı videoda 1-3 modeli ve seçilen sınıfları kıyasla":
        "Compare 1-3 models and the selected classes on the same video",
    "Dağıtım biçimine çevir, hız ve sapmayı ölç":
        "Convert to deployment format, measure speed and drift",

    # ── Araç kaydı: açıklamalar ──
    "Uzun video kayıtlarını oynatıp ilgilendiğin zaman aralıklarını "
    "işaretler, ffmpeg ile kayıpsız klipler olarak dışa aktarır.":
        "Play long recordings, mark the time ranges you care about and "
        "export them as lossless clips with ffmpeg.",
    "Klipleri izleyip tek tek kare yakalar ya da belirli fps ile "
    "toplu kare çıkarır; eğitim verisinin ham fotoğrafları burada doğar.":
        "Watch clips and capture single frames, or batch-extract at a given "
        "fps; the raw photos of your training data are born here.",
    "Eldeki YOLO modeliyle kareleri tarar, YOLO txt etiketleri üretir. "
    "Düşük güven eşiğiyle çalıştırıp elle düzeltmek en hızlı yoldur.":
        "Scans frames with your existing YOLO model and produces YOLO txt "
        "labels. Running at a low confidence threshold and fixing by hand "
        "is the fastest route.",
    "Kutu çizme, taşıma ve sınıf atama arayüzü. Oto Label'ın "
    "ürettiklerini düzeltmek ve eksikleri tamamlamak için.":
        "An interface for drawing, moving and classifying boxes. For fixing "
        "what Auto Label produced and filling in the gaps.",
    "Bozuk etiketleri bulur, dHash ile yakın kopyaları gruplar, "
    "karantinaya taşır ve sahne sızıntısı olmayan train/val bölmesi üretir.":
        "Finds broken labels, groups near-duplicates with dHash, moves them "
        "to quarantine and produces a train/val split free of scene leakage.",
    "Modeli etiketli sette koşturup kaçırma/uydurma/karışıklık döker; "
    "aktif öğrenme sekmesi etiketlenecek en öğretici kareleri seçer.":
        "Runs the model on a labeled set and reports misses, hallucinations "
        "and confusions; the active-learning tab picks the most instructive "
        "frames to label next.",
    "Aynı video üzerinde 1-3 YOLO modelini çalıştırır; her modelin "
    "bir veya birden fazla sınıfını ayrı ayrı açıp kapatır, "
    "tespitleri yan yana bindirip karşılaştırma videosu üretir; model başına "
    "tespit sayısı, ortalama güven ve hız özetini raporlar.":
        "Runs 1-3 YOLO models on the same video; turns one or more classes of "
        "each model on and off individually, overlays the detections side by "
        "side into a comparison video, and reports per-model detection count, "
        "average confidence and speed.",
    "ONNX / TensorRT / OpenVINO'ya aktarır, ısınmalı hız ölçümü yapar "
    "(ortalama-medyan-p95), çalıştırma kapasitesini ve dönüşüm sapmasını raporlar.":
        "Exports to ONNX / TensorRT / OpenVINO, benchmarks with warm-up "
        "(mean-median-p95), reports serving capacity and conversion drift.",

    # ── Araç kaydı: ipuçları ──
    "Kaydın tamamını değil, nesnenin gerçekten göründüğü bölümleri kes; "
    "boş sahneler eğitime katkı sağlamaz.":
        "Cut the parts where the object actually appears, not the whole "
        "recording; empty scenes add nothing to training.",
    "Kesim kayıpsızdır (yeniden kodlama yok), bu yüzden uzun videolarda "
    "bile saniyeler sürer — çekinmeden bol parça al.":
        "Cutting is lossless (no re-encoding), so even long videos take "
        "seconds — don't hesitate to grab plenty of segments.",
    "Farklı ışık, açı ve arka plan içeren bölümleri özellikle dahil et; "
    "çeşitlilik modelin genellemesini doğrudan belirler.":
        "Deliberately include segments with different lighting, angles and "
        "backgrounds; variety directly determines how well the model "
        "generalizes.",
    "Toplu çıkarımda fps'i düşük tut (ör. 1-2 fps): ardışık kareler "
    "birbirinin neredeyse kopyasıdır ve veri setini şişirir.":
        "Keep the fps low in batch extraction (e.g. 1-2 fps): consecutive "
        "frames are near-copies of each other and bloat the dataset.",
    "Nadir görülen anlar (kısmi görünme, kesişme, bulanıklık) için tek "
    "kare yakalamayı kullan — bunlar en öğretici örneklerdir.":
        "Use single-frame capture for rare moments (partial visibility, "
        "overlap, blur) — these are the most instructive examples.",
    "Kareleri klip adıyla ilişkili klasörlerde tut; Veri Denetçi'nin "
    "sahne sızıntısız bölmesi bu gruplamadan yararlanır.":
        "Keep frames in folders tied to the clip name; Data Inspector's "
        "leak-free split takes advantage of this grouping.",
    "Güven eşiğini düşük tut (ör. 0.25): fazladan kutuyu silmek, "
    "kaçırılmış nesneyi sıfırdan çizmekten çok daha hızlıdır.":
        "Keep the confidence threshold low (e.g. 0.25): deleting an extra "
        "box is much faster than drawing a missed object from scratch.",
    "İlk turda hazır bir COCO modeli bile işe yarar; kendi modelin "
    "eğitildikçe ön etiketleme her turda daha isabetli olur.":
        "Even an off-the-shelf COCO model helps in the first round; as your "
        "own model trains, pre-labeling gets more accurate every round.",
    "Ön etiketler taslaktır — mutlaka Labelapp'te gözden geçir; "
    "denetlenmemiş oto etiketle eğitmek hataları kalıcılaştırır.":
        "Pre-labels are drafts — always review them in Labelapp; training "
        "on unreviewed auto labels makes the mistakes permanent.",
    "Kutuyu nesneye sıkıca oturt: bol pay bırakılmış kutular modelin "
    "konum hassasiyetini düşürür.":
        "Fit the box tightly to the object: boxes with generous margins "
        "reduce the model's localization accuracy.",
    "Sınıf tanımlarını baştan netleştir ve hep aynı kurala göre "
    "etiketle; tutarsız etiket, az etiketten daha zararlıdır.":
        "Pin down class definitions up front and always label by the same "
        "rule; inconsistent labels hurt more than few labels.",
    "Kısmen görünen nesneyi de etiketle — gerçek kullanımda nesneler "
    "çoğu zaman tam görünmez.":
        "Label partially visible objects too — in real use, objects are "
        "rarely fully visible.",
    "Eğitime başlamadan önce mutlaka buradan geç: bozuk tek bir etiket "
    "dosyası bütün eğitimi düşürebilir.":
        "Always pass through here before training: a single broken label "
        "file can crash the whole run.",
    "Yakın kopyaların aynı anda train ve val'e düşmesi başarıyı yapay "
    "olarak şişirir — sızıntısız bölme bunu engeller.":
        "Near-duplicates landing in both train and val artificially "
        "inflates the score — the leak-free split prevents this.",
    "Hiçbir dosya silinmez, sorunlular karantina klasörüne taşınır; "
    "yanlış ayıklandığını düşündüğünü geri alabilirsin.":
        "No file is ever deleted; problem records are moved to the "
        "quarantine folder, so you can restore anything weeded out by "
        "mistake.",
    "Skora değil hata dökümüne bak: 'hangi sınıf, hangi koşulda "
    "kaçıyor' sorusunun cevabı bir sonraki veri turunu belirler.":
        "Look at the error breakdown, not the score: the answer to 'which "
        "class is missed under which condition' decides the next data "
        "round.",
    "Aktif öğrenme sekmesi, modelin en kararsız kaldığı kareleri öne "
    "çıkarır — rastgele kare etiketlemekten çok daha verimlidir.":
        "The active-learning tab surfaces the frames the model is least "
        "sure about — far more efficient than labeling random frames.",
    "Az örnekli sınıfın hatası yüksekse çözüm çoğu zaman ayar değil, "
    "o sınıfa yeni örnek eklemektir.":
        "If a low-sample class has high error, the fix is usually not "
        "tuning but adding new examples of that class.",
    "Tüm modeller adil kıyaslansın diye kare önce ortak bir yüksekliğe "
    "küçültülür — panel yüksekliğini değiştirmek kıyası etkiler, imgsz'i değil.":
        "So every model is compared fairly, the frame is first downscaled to "
        "a shared height — changing the panel height affects the comparison, "
        "not imgsz.",
    "Uzun videoda örnekleme fps'ini düşük tut (ör. 2-5 fps): N model × "
    "her kare işlemek, tek modelli Oto Label'dan N kat daha yavaştır.":
        "Keep the sampling fps low on long videos (e.g. 2-5 fps): processing "
        "N models × every frame is N times slower than single-model Auto Label.",
    "Rapor sekmesindeki hız rakamları kabaca fikir verir; kesin ölçüm için "
    "Model Export'taki Hız Ölçümü'nü kullan.":
        "The speed numbers in the Report tab are a rough guide; use Model "
        "Export's Benchmark for a precise measurement.",
    "Modeller ortak ayarla koşarsa kıyas adil olur; 'bu modele özel ayar' "
    "sadece her modeli kendi en iyi ayarıyla görmek istediğinde açılmalı — "
    "açtığında rapor bunu ayrıca not eder.":
        "The comparison is fair when the models run with the common settings; "
        "turn on 'settings specific to this model' only when you want to see "
        "each model at its own best settings — the report notes it when you do.",
    "Hedef donanımda ölçüm yap: TensorRT ölçümü ancak dağıtım "
    "yapılacak GPU'da anlamlıdır, OpenVINO CPU'da öne geçer.":
        "Benchmark on the target hardware: a TensorRT measurement is only "
        "meaningful on the deployment GPU, while OpenVINO wins on CPU.",
    "Ortalama yerine p95 süresine bak — gerçek kullanımda seni "
    "yavaşlatan, en kötü kareler olur.":
        "Look at the p95 time rather than the mean — in real use it's the "
        "worst frames that slow you down.",
    "Dönüşüm sapması raporunu atlamadan oku: hız kazancı, çıktılar "
    "orijinal modelden saparsa pahalıya mal olur.":
        "Don't skip the conversion-drift report: the speed gain costs "
        "dearly if outputs drift from the original model.",

    # ── İpuçları sayfası ──
    "Sistemin genel işleyişi ve her aracın püf noktaları.":
        "How the system works overall, plus each tool's key pointers.",
    "Sistem nasıl çalışır?": "How does the system work?",
    "Boxify, bir nesne tespit modelini sıfırdan üretime taşıyan döngünün "
    "araç kutusudur. Akış tipik olarak şöyle işler: videolarından işe yarayan "
    "bölümleri kesersin (Video Kırpıcı), bu kliplerden fotoğraf karesi "
    "çıkarırsın (Kare Alıcı), kareleri mevcut bir modelle ön etiketlersin "
    "(Oto Label), etiketleri elle düzeltip tamamlarsın (Labelapp), veri setini "
    "denetleyip train/val olarak bölersin (Veri Denetçi), YOLO ile eğitirsin, "
    "eğitilen modelin nerede yanıldığına bakarsın (Hata Analizi) ve hazır "
    "olduğunda dağıtım biçimine çevirirsin (Model Export).":
        "Boxify is the toolbox for the loop that takes an object detection "
        "model from zero to production. The flow typically goes like this: "
        "you cut the useful parts out of your videos (Video Trimmer), "
        "extract photo frames from those clips (Frame Grabber), pre-label "
        "the frames with an existing model (Auto Label), fix and complete "
        "the labels by hand (Labelapp), inspect the dataset and split it "
        "into train/val (Data Inspector), train with YOLO, see where the "
        "trained model fails (Error Analysis), and when it's ready, convert "
        "it to a deployment format (Model Export).",
    "Bu bir döngüdür, tek seferlik bir hat değil: Hata Analizi'nin gösterdiği "
    "zayıf noktalara göre yeni veri toplayıp tekrar eğitmek, en büyük sıçramayı "
    "getirir. İyi modeller genellikle 3-4 turda olgunlaşır.":
        "This is a loop, not a one-shot pipeline: collecting new data for "
        "the weak spots Error Analysis reveals and retraining brings the "
        "biggest jump. Good models usually mature in 3-4 rounds.",
    "Her adımı kullanmak zorunda değilsin. Elinde hazır fotoğraflar varsa "
    "doğrudan Oto Label veya Labelapp'ten başlayabilirsin; videoyla "
    "çalışmıyorsan ilk iki araca hiç girmezsin.":
        "You don't have to use every step. If you already have photos, you "
        "can start directly from Auto Label or Labelapp; if you're not "
        "working from video, you never touch the first two tools.",
    "Az ama temiz veri, çok ama kirli veriden iyidir: tutarlı etiketlenmiş "
    "birkaç yüz kare, özensiz binlerce kareden daha iyi model çıkarır.":
        "Less but clean data beats more but dirty data: a few hundred "
        "consistently labeled frames produce a better model than thousands "
        "of sloppy ones.",
    "Her araç ilk tıklamada yüklenir ve sekme değişse bile arka planda "
    "çalışmaya devam eder; uzun bir işlem sürerken başka araca geçebilirsin.":
        "Each tool loads on first click and keeps working in the background "
        "even when you switch tabs; you can move to another tool while a "
        "long job runs.",
    "Hiçbir araç dosya silmez — temizlik daima karantina klasörüne taşımadır, "
    "yanlışlıkla veri kaybetmezsin.":
        "No tool ever deletes files — cleanup always means moving to the "
        "quarantine folder, so you can't lose data by accident.",
    # ── Eğitim denetimi, hazır ayarlar, Sistem Denetimi ──
    "Klasör…":
        "Folder…",
    "Elle ayarla":
        "Set manually",
    "Hazır ayar":
        "Preset",
    "Veri çeşitlendirme":
        "Augmentation",
    "data.yaml ya da sınıflandırma klasörü":
        "data.yaml or a classification folder",
    "Sınıflandırma için: her sınıfın görselleri kendi klasöründe\n(saglam/, kusurlu/ …). Bölünmemişse Boxify train/val diye ayırır.":
        "For classification: each class keeps its images in its own folder\n(good/, faulty/ …). If it is not split yet, Boxify makes train/val.",
    "Model boyutunu, epoch'u ve sabrı birlikte ayarlar.\nKendi modelinden devam ediyorsan model değişmez.":
        "Sets model size, epochs and patience together.\nIf you continue from your own model, the model stays.",
    "Eğitimde görseller rastgele aynalanır. Üzerinde yazı olan ya da\nsağı/solu farklı anlama gelen nesnede bu yanlış öğretir; kapat.":
        "Training mirrors images at random. For objects with text, or where\nleft and right mean different things, that teaches the wrong thing; turn it off.",
    "Sınıflandırma klasörü":
        "Classification folder",
    "Sınıf klasörleri train/val olarak bölünüyor…":
        "Splitting the class folders into train/val…",
    "Veri denetleniyor…":
        "Checking the data…",
    "Kıyasla":
        "Compare",
    "Eğitilen modeli bu araçta aç":
        "Open the trained model in this tool",
    "En iyi skor":
        "Best score",
    "Önce bir data.yaml ya da sınıflandırma klasörü seç.":
        "Choose a data.yaml or a classification folder first.",
    "Veri eğitime hazır değil":
        "The data is not ready for training",
    "Eğitim başlatılmadı; önce veriyi düzelt.":
        "Training was not started; fix the data first.",
    "Eğitim sürüyor; veri seti değiştirilmedi.":
        "Training is running; the dataset was not changed.",
    "Klasör tanınmadı":
        "Folder not recognised",
    "Her sınıfın görselleri kendi klasöründe olmalı; en az iki sınıf klasörü gerekir (ör. saglam/ ve kusurlu/).":
        "Each class needs its images in its own folder, with at least two class folders (e.g. good/ and faulty/).",
    "Veride dikkat edilecekler":
        "Things to check in the data",
    "Klasör bölünmemiş":
        "Folder is not split",
    "Yine de eğitilsin mi?":
        "Train anyway?",
    "Hızlı deneme":
        "Quick trial",
    "Dengeli (önerilen)":
        "Balanced (recommended)",
    "En yüksek doğruluk":
        "Highest accuracy",
    "Yön önemli: aynalama yok":
        "Directional: no mirroring",
    "Tepeden: dikey de çevir":
        "Top-down: flip vertically",
    "Test bölümü ölçülüyor…":
        "Measuring the test split…",
    "İptal edildi.":
        "Cancelled.",
    "Sınıflandırma klasöründe train/ ve val/ olmalı; ikisinin içinde de her sınıf için bir klasör.":
        "A classification folder needs train/ and val/, each with one folder per class.",
    "Sınıflandırma için en az iki sınıf klasörü gerekir.":
        "Classification needs at least two class folders.",
    "Doğrulama bölümü (val) boş; skor ölçülemez.":
        "The validation split (val) is empty; no score can be measured.",
    "data.yaml içinde sınıf adı (names) yok.":
        "data.yaml has no class names (names).",
    "Poz modeli için data.yaml içinde kpt_shape alanı gerekir.":
        "A pose model needs the kpt_shape field in data.yaml.",
    "Eğitim bölümünde (train) görsel bulunamadı. Klasör taşındıysa data.yaml'ı yeni yerinden seç.":
        "No images found in the training split (train). If the folder was moved, choose data.yaml from its new place.",
    "Doğrulama bölümünde (val) görsel bulunamadı; skor ölçülemez.":
        "No images found in the validation split (val); no score can be measured.",
    "Eğitim görsellerinin hiçbirinde etiket bulunamadı. Etiketler, images/ klasörünün yanındaki labels/ içinde olmalı.":
        "None of the training images has a label. Labels belong in labels/, next to the images/ folder.",
    "Yönlü kutu modeli seçildi ama etiketler düz kutu. Dört köşeli etiket gerekir ya da adında -obb olmayan bir model seç.":
        "An oriented-box model is selected but the labels are plain boxes. Use four-corner labels, or choose a model without -obb in its name.",
    "Segmentasyon modeli seçildi ama etiketler düz kutu. Tespit modeli seç (adında -seg olmayan) ya da poligon etiketi hazırla.":
        "A segmentation model is selected but the labels are plain boxes. Choose a detection model (without -seg in its name) or prepare polygon labels.",
    "Sınıflandırma klasörü seçildi; başlangıç ağırlığı da -cls olmalı (ör. yolo11n-cls.pt).":
        "A classification folder is selected; the starting weights must be -cls too (e.g. yolo11n-cls.pt).",
    "Sınıflandırma modeli data.yaml ile değil, sınıf klasörleriyle eğitilir. 'Klasör…' düğmesiyle klasörü seç ya da tespit modeli kullan.":
        "A classification model trains on class folders, not data.yaml. Choose the folder with 'Folder…' or use a detection model.",
    "Sistem Denetimi":
        "System Check",
    "Raporu Kopyala":
        "Copy Report",
    "Destek isterken bu metni gönder; içinde dosya yolu ve kullanıcı adı yok":
        "Send this text when asking for support; it holds no file paths or user name",
    "Yeniden Denetle":
        "Check Again",
    "Bu bilgisayarın eğitime ve etiketlemeye hazır olup olmadığını gösterir.":
        "Shows whether this computer is ready for training and labelling.",
    "Denetleniyor…":
        "Checking…",
    "Düzeltilmesi gereken bir şey var; komutu terminalde çalıştırıp Boxify'ı yeniden aç.":
        "Something needs fixing; run the command in a terminal and reopen Boxify.",
    "Rapor panoya kopyalandı.":
        "Report copied to the clipboard.",
    "Boxify çalışır; işaretli maddeler bazı işleri kısıtlar.":
        "Boxify will work; the marked items limit some tasks.",
    "Her şey hazır.":
        "Everything is ready.",
    "Ekran kartı":
        "Graphics card",
    "NVIDIA kart yok; etiketleme çalışır, eğitim yavaş olur":
        "No NVIDIA card; labelling works, training will be slow",
    "Ayar klasörü":
        "Settings folder",
    "yazılabiliyor":
        "writable",
    "PyTorch kurulu değil":
        "PyTorch is not installed",
    "MPS yok; işlemci kullanılacak, eğitim yavaş olur":
        "No MPS; the CPU will be used and training will be slow",
    "yok — Video Kırpıcı ve Kare Alıcı kapalı":
        "missing — Video Trimmer and Frame Grabber are disabled",
    "arayüz açılmaz":
        "the interface will not open",
    "eğitim ve otomatik etiketleme çalışmaz":
        "training and auto-labelling will not work",
    "MLflow (isteğe bağlı)":
        "MLflow (optional)",
    "Ev klasöründeki .config/boxify4 için yazma izni ver":
        "Give write permission to .config/boxify4 in your home folder",
    "Python 3.9 ya da üstünü kur":
        "Install Python 3.9 or newer",
    "kurulu değil":
        "not installed",
    "kurulu":
        "installed",
    "Ekran kartı, PyTorch ve ffmpeg hazır mı; eksikse çözümü":
        "Are the graphics card, PyTorch and ffmpeg ready, and how to fix what is missing",
    "Bu veriyle eğit →":
        "Train on this data →",
    "Oluşan data.yaml'ı Eğitim aracında aç":
        "Open the new data.yaml in the Training tool",
    "  Çözüm: Veri Denetçi'de 'Yakın-kopya grubu' ile yeniden böl.":
        "  Fix: split again in Data Inspector with 'Near-duplicate group'.",
    "Eğitim aracı koşudan önce veriyi denetler: olmayan sınıf numarası, eksik etiket ve train/val sızıntısı saatler sonra değil, başlarken söylenir.":
        "The Training tool checks the data before a run: unknown class ids, missing labels and train/val leakage are reported at the start, not hours later.",

    "sürüm": "version",
    "Epoch Sayısı:": "Epochs:",
    "YOLO Modeli:": "YOLO model:",
    "Görüntü Boyutu:": "Image size:",
    "Batch Size:": "Batch size:",
    "Önce aile, sonra sürüm. Sağdaki alana listede olmayan bir ad ya da\ndosya yolu da yazılabilir.": "Family first, then version. You can also type another name or a\nfile path on the right.",
    "Soldaki listeden bir görsel seç": "Pick an image from the list on the left",
    "Klasör aç ve resim seç\n(Dosya > Klasör Aç)":
        "Open a folder and pick an image\n(File > Open Folder)",
    "düz mavi: doğru":
        "solid blue: correct",
    "noktalı sarı: uydurma":
        "dotted yellow: false",
    "kalın kesikli: kaçırılan":
        "thick dashed: missed",
    "En güçlü takip (SAM 3)":
        "Strongest tracking (SAM 3)",
    "Dosyayı Seç…":
        "Pick File…",
    "SAM 3 dosyasını seç":
        "Pick the SAM 3 file",
    "Dosya uygun değil":
        "File not suitable",
    "Dosya okunamadı; indirme yarım kalmış olabilir.":
        "The file could not be read; the download may be incomplete.",
    "Bu SAM 3.1 dosyası; video takibi henüz desteklenmiyor. sam3.pt dosyasını seç.":
        "This is a SAM 3.1 file; video tracking is not supported yet. Pick sam3.pt.",
    "Bu dosya SAM 3 ağırlığı değil. sam3.pt dosyasını seç.":
        "This is not a SAM 3 weight file. Pick sam3.pt.",
    "Kalabalık sahnede ve benzer nesnelerde daha güçlü; ekran kartı ister. Meta, dosyayı (sam3.pt) izin isteyene veriyor: <a href=\"https://huggingface.co/facebook/sam3\">huggingface.co/facebook/sam3</a>":
        "Stronger in crowded scenes and with look-alike objects; needs a graphics card. Meta gives the file (sam3.pt) on request: <a href=\"https://huggingface.co/facebook/sam3\">huggingface.co/facebook/sam3</a>",
    # ── Arayüz taramasında çevirisiz bulunanlar ──
    "Bir klasördeki tüm videoları listeye ekle":
        "Add every video in a folder to the list",
    "Klip önizlemesinden kaynak videoya geri dön":
        "Go back from the clip preview to the source video",
    "1 saniye geri (←)":
        "1 second back (←)",
    "1 kare geri (,)":
        "1 frame back (,)",
    "1 kare ileri (.)":
        "1 frame forward (.)",
    "1 saniye ileri (→)":
        "1 second forward (→)",
    "Kare kaynağı adresi.\nKlasör yolu · video dosyası · kamera:0 (USB) · rtsp://… · hik:192.168.1.64 (Hikrobot MVS)\n\nKaynak türü adresten anlaşılır; yeni bir kamera türü eklemek bu\nalanı değiştirmez.":
        "Address of the frame source.\nFolder path · video file · kamera:0 (USB) · rtsp://… · hik:192.168.1.64 (Hikrobot MVS)\n\nThe source type is worked out from the address.",
    "Eğitilmiş bir modelin yokken kullan: aradığın nesneleri yazarsın,\naçık sözlüklü model (YOLO-World / YOLOE) onları kutular.\nİlk kullanımda ağırlık ve metin gömme modeli inilir (~340 MB) ve\nultralytics 'clip' paketini kendisi kurar — internet gerekir.\nSonuç taslaktır — Labelapp'te gözden geçir.":
        "Use it when you have no trained model: type the objects you want\nand an open-vocabulary model (YOLO-World / YOLOE) boxes them.\nThe first run downloads the weights and a text model (~340 MB) and\nultralytics installs the 'clip' package itself — internet needed.\nThe result is a draft — review it in Labelapp.",
    "Yukarıdaki model kutusundaki dosyayı kullan":
        "Use the file in the model box above",
    "Maks tespit":
        "Max detections",
    "◀  Önceki":
        "◀  Previous",
    "Sonraki  ▶":
        "Next  ▶",
    "  Eğitimi Başlat  ":
        "  Start Training  ",
    "Dışarıdan gelen COCO (JSON) ya da Pascal VOC (XML) veri setini\nYOLO txt biçimine çevirir; sınıf eşlemesini sen belirlersin.":
        "Converts a COCO (JSON) or Pascal VOC (XML) dataset to\nYOLO txt; you decide the class mapping.",
    "Birden çok veri setini tek sete indirger. Sınıf id'leri setler arasında\nfarklıysa hangisinin neye denk geleceğini tek tek seçersin — üst üste\nkopyalamak etiketleri sessizce bozar.":
        "Merges several datasets into one. If class ids differ between sets,\nyou choose what each one maps to — copying them on top of each\nother silently corrupts the labels.",
    "Rastgelelik tohumu":
        "Random seed",
    "Hepsi":
        "All",
    "Bozuk (!)":
        "Broken (!)",
    "Etiketsiz (○)":
        "Unlabelled (○)",
    "Temiz (✓)":
        "Clean (✓)",
    "Önce aile, sonra sürüm. ultralytics'in indirebildiği bütün\nağırlıklar burada; kurulu değilse ilk eğitimde kendiliğinden iner.\nSağdaki alana listede olmayan bir ad ya da dosya yolu da yazılabilir.":
        "Family first, then version. Every weight ultralytics can download\nis here; a missing one is fetched on the first training.\nYou can also type another name or a file path on the right.",
    "Veri yükleyici süreç sayısı. macOS ve Windows'ta 0 önerilir:\no sistemler alt süreci spawn ile açtığı için arayüzden başlatılan\neğitimde takılmaya yol açabiliyor. Linux'ta 8 iyi bir başlangıç.":
        "Number of data loader processes. 0 is recommended on macOS and\nWindows, where starting them from the interface can hang training.\nOn Linux, 8 is a good start.",
    "Standart":
        "Standard",
    "Tarih":
        "Date",
    "Kapat":
        "Off",
    "Eğitim bitince özet buraya gelir.\n\nAkış: Veri Denetçi ile sızıntısız böl → burada eğit → çıkan best.pt'yi\nHata Analizi'ne ver → eksik kalan kareleri etiketle → aynı best.pt'den\ndevam ederek yeniden eğit.":
        "The summary appears here when training ends.\n\nFlow: split without leakage in Data Inspector → train here → give best.pt\nto Error Analysis → label the missing frames → train again from the\nsame best.pt.",
    "Uydurma var (FP)":
        "Has false positives (FP)",
    "Veri Denetçi'nin ürettiği data.yaml'ı eğitir. Hazır bir ağırlıktan ya da kendi best.pt'nden devam eder; cihaz, erken durdurma ve katman dondurma ayarlanabilir, kayıp ve mAP eğrisi epoch epoch çizilir. Başlamadan önce train/val sızıntısını denetler.":
        "Trains on the data.yaml from Data Inspector. Starts from ready-made weights or your own best.pt; device, early stopping and layer freezing are adjustable, and loss and mAP are plotted every epoch. Checks for train/val leakage before starting.",
    "Birden çok veri setini tek sete indirger. Sınıf id'leri setler arasında farklı olabilir; aşağıdaki tabloda her kaynağın her sınıfının hedefte neye denk geleceğini belirlersin. Aynı isimli sınıflar kendiliğinden eşlenir.":
        "Merges several datasets into one. Class ids may differ between sets; in the table below you choose what each source class maps to. Classes with the same name are matched automatically.",
    "Sınıfları '(atla)' seçilince bazı görsellerde hiç kutu kalmaz.\nİşaretliyse bunlar hiç kopyalanmaz; kapalıysa arka plan örneği olarak kalır.":
        "Choosing '(skip)' for classes can leave some images with no box.\nIf ticked they are not copied; otherwise they stay as background examples.",
    "Dışarıdan gelen COCO (JSON) ya da Pascal VOC (XML) veri setini YOLO txt biçimine çevirir. Kutu biçimleri ve sınıf id'leri farklı olduğu için her kaynak sınıfının hedefte neye denk geleceğini aşağıda belirlersin.":
        "Converts a COCO (JSON) or Pascal VOC (XML) dataset to YOLO txt. Box formats and class ids differ, so choose below what each source class maps to.",
    "kaynaktan otomatik doldurulur":
        "filled in from the source",
    "COCO'da iscrowd=1, VOC'ta difficult=1 olan nesneler belirsiz ya da\nyığın hâlindedir; eğitimde gürültü yapabilirler.":
        "Objects with iscrowd=1 in COCO or difficult=1 in VOC are unclear or\nin a crowd; they can add noise to training.",
    "İkinci turdan itibaren 'kendi modelimden devam et' ile önceki turun best.pt'sini seç; sıfırdan eğitmek hem zaman kaybı hem de öğrenileni atmaktır.":
        "From the second round on, use 'continue from my own model' with the previous best.pt; training from scratch wastes time and throws away what was learned.",
    "Sızıntı uyarısını ciddiye al: train ve val aynı sahnenin karelerini paylaşıyorsa mAP gerçekte olduğundan yüksek çıkar ve model sahada seni yanıltır.":
        "Take the leakage warning seriously: if train and val share frames of one scene, mAP looks better than it is and the model lets you down in the field.",
    "Az veriyle ince ayarda ilk katmanları dondurmayı dene (10 civarı) — hazır modelin öğrendiği genel özellikler korunur.":
        "When fine-tuning on little data, try freezing the first layers (around 10) — the general features of the ready-made model are kept.",
    "Erken durdurma açıkken epoch'u cömert ver: eğitim iyileşme durunca kendiliğinden biter, boşuna beklemezsin.":
        "With early stopping on, set epochs generously: training ends by itself once it stops improving.",
    "Eğitilmiş modelin yokken kullan; sonucu Labelapp'te gözden geçir. İlk kullanımda internetten ~340 MB indirir.":
        "Use it when you have no trained model; review the result in Labelapp. Downloads ~340 MB on first use.",
    "sınıflandırma":
        "classification",
    "yönlü kutu":
        "oriented boxes",
    "poz":
        "pose",
    "segmentasyon":
        "segmentation",
    "gri tonlama":
        "grayscale",
    "derinlik":
        "depth",
    "anlamsal":
        "semantic",
    "metinle tespit":
        "detection from text",

    # ── Ortak / menüler ──
    "Dosya": "File",
    "Düzen": "Edit",
    "Çıkış": "Exit",
    "Kaydet": "Save",
    "Tümünü Kaydet": "Save All",
    "Geri Al": "Undo",
    "Yinele": "Redo",
    "Yakınlaştır": "Zoom In",
    "Uzaklaştır": "Zoom Out",
    "Sığdır": "Fit",
    "Geri alınacak bir değişiklik yok.": "Nothing to undo.",
    "Yinelenecek bir değişiklik yok.": "Nothing to redo.",
    "Hata": "Error",
    "Uyarı": "Warning",
    "Bilgi": "Info",
    "İptal": "Cancel",
    "Sil": "Delete",
    "Seç…": "Pick…",
    "Klasör Seç": "Choose Folder",
    "Klasör Seç…": "Choose Folder…",
    "Klasörü Aç": "Open Folder",
    "Klasör Aç": "Open Folder",
    "Log": "Log",
    "Rapor": "Report",
    "Sonuç": "Result",
    "Model": "Model",
    "Model seç": "Choose model",
    "Otomatik": "Automatic",
    "GPU (cuda:0)": "GPU (cuda:0)",
    "CPU": "CPU",
    "Hedef klasör": "Target folder",
    "Hedef Klasör": "Target Folder",
    "Varsayılan": "Default",
    "İşlem sürüyor.": "A job is already running.",
    "İşlem sürüyor — bitmesini bekle.":
        "A job is running — wait for it to finish.",
    "İptal isteniyor…": "Cancelling…",
    "Kaydedildi.": "Saved.",
    "Tüm Dosyalar (*)": "All Files (*)",

    # ── Video Kırpıcı ──
    "Dosya > Video Aç ile başlayın   |   Boşluk: oynat/durdur, ←/→: 1 sn, "
    ",/.: 1 kare, S/E: nokta ayarla, Shift+S / Shift+E: noktaya git":
        "Start with File > Open Video   |   Space: play/pause, ←/→: 1 s, "
        ",/.: 1 frame, S/E: set point, Shift+S / Shift+E: go to point",
    "Video Aç": "Open Video",
    "Klasörden Ekle": "Add from Folder",
    "Videolar": "Videos",
    "▶  Oynat": "▶  Play",
    "⏸  Duraklat": "⏸  Pause",
    "Kırpma Noktaları": "Trim Points",
    "Şimdiki An": "Current Time",
    "Oynatıcının şimdiki konumunu başlangıç yap (S)":
        "Use the player's current position as the start (S)",
    "Oynatıcının şimdiki konumunu bitiş yap (E)":
        "Use the player's current position as the end (E)",
    "Başa Git": "To Start",
    "Oynatıcıyı başlangıç noktasına al (Shift+S)":
        "Move the player to the start point (Shift+S)",
    "Sona Git": "To End",
    "Oynatıcıyı bitiş noktasına al (Shift+E)":
        "Move the player to the end point (Shift+E)",
    "Seçili aralık: —": "Selected range: —",
    "Sadece seçili aralığı oynat": "Play only the selected range",
    "Açıkken oynatma başlangıç noktasından başlar ve bitişte durur.\n"
    "Noktaları sonradan değiştirirsen yeni aralık hemen geçerli olur.\n"
    "Kapatınca video normal, baştan sona oynar.":
        "When on, playback starts at the start point and stops at the end.\n"
        "If you change the points later, the new range takes effect "
        "immediately.\nWhen off, the video plays normally from start to end.",
    "Hassas (yeniden kodla)": "Precise (re-encode)",
    "Hızlı (kopyala)": "Fast (copy)",
    "✂  Kırp ve Kaydet": "✂  Trim and Save",
    "Kırpma Hatası": "Trim Error",
    "ffmpeg eksik": "ffmpeg missing",
    "ffmpeg bulunamadı": "ffmpeg not found",
    "Kurulum: brew install ffmpeg": "Install with: brew install ffmpeg",
    "Kurulum: winget install ffmpeg": "Install with: winget install ffmpeg",
    "Kurulum: sudo apt install ffmpeg": "Install with: sudo apt install ffmpeg",
    "ffmpeg hatası oluştu.": "ffmpeg reported an error.",
    "Başlangıç (dd:ss.ms)": "Start (mm:ss.ms)",
    "Bitiş (dd:ss.ms)": "End (mm:ss.ms)",
    "Kesim modu": "Cut mode",
    "Tam olarak istenen ms aralığı kesilir (H.264 yeniden kodlama, biraz yavaş).":
        "Cuts exactly the requested ms range (H.264 re-encode, a bit slow).",
    "Yeniden kodlama yok, çok hızlı; ama kesim en yakın keyframe'e kayar — "
    "klip istenenden uzun olabilir.":
        "No re-encoding, very fast; but the cut snaps to the nearest "
        "keyframe — the clip may be longer than requested.",
    "(video seçilince belirlenir)": "(set when a video is chosen)",
    "Kliplerin kaydedileceği klasörü seç":
        "Choose the folder where clips will be saved",
    "Videonun yanında, video adıyla klasör kullan":
        "Use a folder named after the video, next to it",
    "Kaydedilen Klipler": "Saved Clips",
    "Çift tıkla → klibi oynat": "Double-click → play the clip",
    "Seçili klibi diskten sil": "Delete the selected clip from disk",
    "0 klip": "0 clips",
    "Video Seç": "Choose Video",
    "Video Dosyaları (*.mp4 *.avi *.mov *.mkv *.webm *.flv *.wmv *.m4v);;"
    "Tüm Dosyalar (*)":
        "Video Files (*.mp4 *.avi *.mov *.mkv *.webm *.flv *.wmv *.m4v);;"
        "All Files (*)",
    "Kliplerin kaydedileceği klasör": "Folder where clips will be saved",
    "Hedef klasör varsayılana döndü (video adıyla klasör).":
        "Target folder reset to default (folder named after the video).",
    "Dosya yok": "No file",
    "Video akışı yok": "No video stream",
    "Aralık kısıtlaması kapalı — video baştan sona oynar.":
        "Range restriction off — the video plays start to end.",
    "Aralık kısıtlaması açık (geçerli aralık girilince etkin).":
        "Range restriction on (takes effect once a valid range is entered).",
    "Klip önizlemesindesiniz — zaman almak için 'Kaynak Videoya Dön'.":
        "You are in clip preview — use 'Back to Source Video' to take times.",
    "Klip önizlemesindesiniz. Kırpmak için 'Kaynak Videoya Dön'.":
        "You are in clip preview. Use 'Back to Source Video' to trim.",
    "HATA: geçersiz zaman — format dd:ss.ms (örn 00:13.500)":
        "ERROR: invalid time — format mm:ss.ms (e.g. 00:13.500)",
    "Seçili aralık: geçersiz zaman": "Selected range: invalid time",
    "Seçili aralık: bitiş > başlangıç olmalı":
        "Selected range: end must be > start",
    "geçersiz zaman": "invalid time",
    "Önizleme modu": "Preview mode",
    "Başlangıç zamanı geçersiz.\nFormat: dd:ss.ms (örn: 00:13.500)":
        "Start time is invalid.\nFormat: mm:ss.ms (e.g. 00:13.500)",
    "Bitiş zamanı geçersiz.\nFormat: dd:ss.ms (örn: 00:22.000)":
        "End time is invalid.\nFormat: mm:ss.ms (e.g. 00:22.000)",
    "Bitiş zamanı başlangıçtan büyük olmalı.":
        "End time must be greater than the start.",
    "Aralık çok kısa (en az 50 ms).": "Range too short (at least 50 ms).",
    "Silmek için listeden bir klip seçin.":
        "Select a clip from the list to delete.",
    "Klibi sil": "Delete clip",
    "Bitiş, video süresine kısaltıldı.":
        "End was clamped to the video duration.",

    # ── Kare Alıcı ──
    "Kare Alıcı — Video → Dataset": "Frame Grabber — Video → Dataset",
    "Dosya > Video Aç ile başlayın": "Start with File > Open Video",
    "Kare Çıkarma Ayarları": "Frame Extraction Settings",
    "Belirli bir aralık kullan": "Use a specific range",
    "Kareleri Çıkar": "Extract Frames",
    "Son Çıkarma": "Last Extraction",
    "Hazır ağırlık (aile, sürüm)": "Ready-made weights (family, version)",
    "   (istemsiz — yazdığın metni yok sayar)": "   (no prompt — ignores your text)",
    "Yeniden Adla": "Rename",
    "Video Dosyaları (*.mp4 *.avi *.mov *.mkv *.webm *.flv *.wmv);;"
    "Tüm Dosyalar (*)":
        "Video Files (*.mp4 *.avi *.mov *.mkv *.webm *.flv *.wmv);;"
        "All Files (*)",
    "Çıkarma başarısız.": "Extraction failed.",
    "Kaç saniyede bir kare?": "Seconds between frames",
    "saniye": "seconds",
    "Görüntü formatı": "Image format",
    "Zaman formatı hatalı. Örnek: 00:13.500":
        "Time format is wrong. Example: 00:13.500",

    # ── Oto Label ──
    "Oto Label — YOLO ile otomatik etiketleme":
        "Auto Label — automatic labeling with YOLO",
    "Model, fotoğraf klasörü ve çıktı klasörünü seçip Başlat'a bas":
        "Choose the model, photo folder and output folder, then press Start",
    "Önizleme — soldaki listeden bir görsel seç":
        "Preview — pick an image from the list on the left",
    "Fotoğraflar": "Photos",
    "0 görsel": "0 images",
    "model.pt seç": "choose model.pt",
    "Sınıflar: —": "Classes: —",
    "Fotoğraf Klasörü": "Photo Folder",
    "Fotoğraf Klasörü…": "Photo Folder…",
    "fotoğrafların olduğu klasör": "folder containing the photos",
    "Alt klasörleri de tara": "Scan subfolders too",
    "Çıktı Klasörü": "Output Folder",
    "Çıktı Klasörü…": "Output Folder…",
    "Çıktı Klasörünü Aç": "Open Output Folder",
    "etiketlerin kaydedileceği klasör": "folder where labels will be saved",
    "Görselleri de kopyala (images/)": "Copy the images too (images/)",
    "Eğitime hazır yapı: images/ + labels/":
        "Training-ready layout: images/ + labels/",
    "data.yaml + classes.txt yaz": "Write data.yaml + classes.txt",
    "Tespit yoksa boş .txt yaz": "Write an empty .txt if nothing is found",
    "Negatif örnek olarak eğitimde kullanılır":
        "Used in training as a negative example",
    "Çizimli önizlemeleri kaydet (predictions/)":
        "Save annotated previews (predictions/)",
    "Kontrol için kutuları çizili kopyalar":
        "Copies with boxes drawn, for checking",
    "Zaten etiketlenmişleri atla": "Skip already-labeled images",
    "Yarıda kalan işi kaldığı yerden sürdürür":
        "Resumes an interrupted job where it left off",
    "txt'ye güven değerini de yaz": "Also write the confidence to the txt",
    "6. kolon olarak güven; ultralytics eğitimi bunu beklemez, "
    "sadece inceleme için":
        "Confidence as a 6th column; ultralytics training doesn't expect "
        "it, for inspection only",
    "Çıkarım Ayarları": "Inference Settings",
    "İşlerken önizleme göster": "Show preview while processing",
    "Kapatmak işlemi hızlandırır": "Turning it off speeds things up",
    "Kutucuğu işaretlenen sınıflar etiketlenir; hiçbiri işaretli değilse hepsi":
        "Checked classes get labeled; if none is checked, all of them",
    "▶  Etiketlemeyi Başlat": "▶  Start Labeling",
    "Model Seç…": "Choose Model…",
    "YOLO modeli seç": "Choose YOLO model",
    "YOLO modeli (*.pt *.engine *.onnx);;Tüm Dosyalar (*)":
        "YOLO model (*.pt *.engine *.onnx);;All Files (*)",
    "Fotoğrafların olduğu klasör": "Folder containing the photos",
    "Etiketlerin kaydedileceği klasör": "Folder where labels will be saved",
    "Sınıf filtresi (boş = hepsi)": "Class filter (empty = all)",
    "Model yok": "No model",
    "Geçerli bir model (.pt) seç.": "Choose a valid model (.pt).",
    "Fotoğraf yok": "No photos",
    "Fotoğraf klasörü seç (klasörde desteklenen görsel bulunamadı).":
        "Choose a photo folder (no supported images found in the folder).",
    "Çıktı klasörü yok": "No output folder",
    "Etiketlerin kaydedileceği klasörü seç.":
        "Choose the folder where labels will be saved.",
    "İptal isteniyor… (işlenen görsel bitince duracak)":
        "Cancelling… (will stop after the current image)",
    "Sınıflar okunamadı (Başlat'ta tekrar denenecek)":
        "Classes could not be read (will retry on Start)",
    "Aynı klasör": "Same folder",
    "Çıktı klasörü fotoğraf klasörüyle aynı.\n"
    "Görseller images/ altına kopyalanacak. Devam edilsin mi?":
        "The output folder is the same as the photo folder.\n"
        "Images will be copied under images/. Continue?",

    # ── Veri Denetçi ──
    "Veri Denetçi — YOLO veri seti kontrolü ve bölme":
        "Data Inspector — YOLO dataset checking and splitting",
    "Veri seti klasörünü seç → Denetle":
        "Choose the dataset folder → Inspect",
    "0 kayıt": "0 records",
    "Denetle": "Inspect",
    "Seçilenleri Karantinaya Al": "Quarantine Selected",
    "Görsel + etiketi _karantina/ klasörüne taşır (silmez)":
        "Moves image + label to the _karantina/ folder (does not delete)",
    "Kopya Fazlalıklarını Karantinaya Al": "Quarantine Duplicate Extras",
    "Her kopya grubunda ilk görsel kalır, gerisi taşınır":
        "The first image of each duplicate group stays, the rest are moved",
    "Seçili Dosya": "Selected File",
    "Veri Seti": "Dataset",
    "Veri Seti Kökü…": "Dataset Root…",
    "veri seti kökü (images/ + labels/)": "dataset root (images/ + labels/)",
    "görseller": "images",
    "etiketler (.txt)": "labels (.txt)",
    "Denetim": "Inspection",
    "Bundan küçük alanlı kutular şüpheli işaretlenir":
        "Boxes with a smaller area are flagged as suspicious",
    "Görselleri açıp bozuk olanları bul":
        "Open the images and find corrupt ones",
    "Yakın-kopyaları tara": "Scan for near-duplicates",
    "Hamming mesafesi: 0 = birebir aynı, 5 = çok benzer, 10+ = gevşek":
        "Hamming distance: 0 = identical, 5 = very similar, 10+ = loose",
    "🔍  Denetle": "🔍  Inspect",
    "Train / Val / Test Bölmesi": "Train / Val / Test Split",
    "Yakın-kopya grubu (önerilen)": "Near-duplicate group (recommended)",
    "Alt klasör adı": "Subfolder name",
    "Dosya adı: ilk _ öncesi": "File name: before the first _",
    "Gruplama yok (rastgele)": "No grouping (random)",
    "Aynı gruptaki görseller aynı bölüme gider.\nVideo karelerinde bu, "
    "val sızıntısını (aynı sahnenin hem train hem val'de olması) engeller.":
        "Images in the same group go to the same split.\nFor video frames "
        "this prevents val leakage (the same scene in both train and val).",
    "Kopya fazlalıklarını bölmeye alma":
        "Keep duplicate extras out of the split",
    "Her kopya grubundan sadece bir temsilci kullanılır":
        "Only one representative per duplicate group is used",
    "Sadece etiketi olan görseller": "Only images that have a label",
    "Liste dosyaları (train.txt/val.txt)": "List files (train.txt/val.txt)",
    "Klasöre kopyala": "Copy into folders",
    "Sembolik bağ (symlink)": "Symbolic link (symlink)",
    "Liste modu veriyi çoğaltmaz; ultralytics txt listeyi doğrudan okur":
        "List mode doesn't duplicate data; ultralytics reads the txt list "
        "directly",
    "bölme çıktı klasörü": "split output folder",
    "✂  Bölmeyi Oluştur": "✂  Create Split",
    "Raporu Kaydet…": "Save Report…",
    "Veri seti kökü": "Dataset root",
    "Görsel klasörü": "Image folder",
    "Etiket klasörü": "Label folder",
    "Bölme çıktı klasörü": "Split output folder",
    "Raporu kaydet": "Save report",
    "Metin (*.txt)": "Text (*.txt)",
    "Bölme tamam.": "Split done.",
    "Sınıflar: data.yaml/classes.txt bulunamadı (id'ler sayı olarak gösterilir)":
        "Classes: data.yaml/classes.txt not found (ids shown as numbers)",
    "Klasör yok": "No folder",
    "Görsel klasörünü seç.": "Choose the image folder.",
    "Önce denetle.": "Inspect first.",
    "Taşınacak kayıt yok.": "No records to move.",
    "Hiçbir kayıt taşınamadı (loga bak).":
        "No record could be moved (check the log).",
    "Veri yok": "No data",
    "Oran hatası": "Ratio error",
    "Oranların toplamı 0 olamaz.": "The ratios cannot sum to 0.",
    "Bölme çıktı klasörünü seç.": "Choose the split output folder.",
    "Boş": "Empty",
    "Bölünecek görsel kalmadı (filtreler çok sıkı).":
        "No images left to split (filters too strict).",

    # ── Hata Analizi ──
    "Hata Analizi — model nerede yanılıyor?":
        "Error Analysis — where does the model fail?",
    "Model seç → Değerlendirme veya Aktif Öğrenme sekmesinden başlat":
        "Choose a model → start from the Evaluation or Active Learning tab",
    "Referans etiketleri göster": "Show reference labels",
    "Seçilenleri Klasöre Kopyala…": "Copy Selected to Folder…",
    "Düzeltilecek / etiketlenecek görselleri ayrı klasöre çıkarır "
    "(varsa etiketiyle birlikte)":
        "Exports the images to fix / label into a separate folder "
        "(with their labels if present)",
    "İlk N Kaydı Kopyala…": "Copy First N Records…",
    "Listedeki en öncelikli N görseli çıkarır":
        "Exports the N highest-priority images in the list",
    "Seçili Görsel": "Selected Image",
    "eğitilmiş model.pt": "trained model.pt",
    "Çıkarım": "Inference",
    "Değerlendirme": "Evaluation",
    "Aktif Öğrenme": "Active Learning",
    "Bu eşikteki tahminler değerlendirilir (hattaki çalışma eşiğini kullan)":
        "Predictions at this threshold are evaluated (use your production "
        "threshold)",
    "Tahmin ile referansın 'aynı nesne' sayılması için gereken örtüşme":
        "Overlap required for a prediction and a reference to count as "
        "'the same object'",
    "🔍  Değerlendir": "🔍  Evaluate",
    "Tarama eşiği: düşük tut, zayıf tespitleri de görelim":
        "Scan threshold: keep it low so weak detections show up too",
    "Hiç tespit çıkmayan kareye eklenen öncelik puanı (olası kaçırma)":
        "Priority bonus added to frames with no detections (possible miss)",
    "⚡  Havuzu Sırala": "⚡  Rank the Pool",
    "En üstteki kareleri etiketle → yeniden eğit → tekrar sırala. "
    "Rastgele etiketlemeye göre aynı emekle daha çok kazanç.":
        "Label the top frames → retrain → rank again. More gain for the "
        "same effort than random labeling.",
    "Etiketli görsel klasörü": "Labeled image folder",
    "Etiketsiz havuz": "Unlabeled pool",
    "Görseller (etiketli set — genelde val)":
        "Images (labeled set — usually val)",
    "Etiketler": "Labels",
    "Etiketsiz havuz (kare klasörü)": "Unlabeled pool (frame folder)",
    "Geçerli bir model seç.": "Choose a valid model.",
    "Etiketli görsel klasörünü seç.": "Choose the labeled image folder.",
    "Etiket klasörünü seç.": "Choose the label folder.",
    "Görsel yok": "No images",
    "Klasörde görsel bulunamadı.": "No images found in the folder.",
    "Etiketsiz havuz klasörünü seç.": "Choose the unlabeled pool folder.",
    "Havuzda görsel bulunamadı.": "No images found in the pool.",
    "Bant hatası": "Band error",
    "Bandın altı üstünden küçük olmalı.":
        "The band's lower bound must be below its upper bound.",
    "Önce çalıştır.": "Run first.",
    "Kopyalanacak kayıt yok.": "No records to copy.",
    "Liste boş.": "The list is empty.",
    "Sınıflar okunamadı (çalıştırırken tekrar denenecek)":
        "Classes could not be read (will retry when running)",

    # ── Araçlar arası ortak ayar etiketleri ──
    "Güven eşiği (conf)": "Confidence threshold (conf)",
    "Güven eşiği": "Confidence threshold",
    "Görsel boyutu": "Image size",
    "Tahmini işlenecek kare: — (video/aralık seçilince hesaplanır)":
        "Estimated frames to process: — (computed once a video/range is chosen)",

    # ── Video Kırpıcı ──
    "⟵ Kaynak Videoya Dön": "⟵ Back to Source Video",

    # ── Veri Denetçi ──
    "Şüpheli (?)": "Suspicious (?)",
    "Yakın-kopya (»)": "Near-duplicate (»)",
    "Kopya eşiği": "Duplicate threshold",
    "Küçük kutu eşiği": "Small-box threshold",

    # ── Hata Analizi ──
    "En kötüden iyiye": "Worst to best",
    "Kaçırılan var (FN)": "Has misses (FN)",
    "Sınıf karışıklığı": "Class confusion",
    "Hatasız": "No errors",
    "Belirsizlik bandı alt": "Uncertainty band low",
    "Belirsizlik bandı üst": "Uncertainty band high",
    "Boş kare önceliği": "Empty-frame priority",
    "Eşleştirme IoU": "Matching IoU",
    "Tarama eşiği": "Scan threshold",

    # ── Model Export ──
    "Biçim": "Format",
    "CPU iş parçacığı": "CPU threads",
    "Isınma": "Warm-up",
    "Kamera başına fps": "fps per camera",
    "Sapma için kare": "Frames for drift",
    "Ölçüm tekrarı": "Benchmark repeats",

    # ── Model Karşılaştır ──
    "Model Karşılaştır — aynı videoda birden çok YOLO modeli":
        "Model Comparison — multiple YOLO models on the same video",
    "Video seç, 1-3 model ekle, sınıfları ve ayarları düzenleyip Başlat'a bas.":
        "Choose a video, add 1-3 models, adjust the classes and settings and "
        "press Start.",
    "Video ve 1-3 model seçip Başlat'a bas":
        "Choose a video and 1-3 models, then press Start",
    "Video": "Video",
    "karşılaştırılacak video": "video to compare",
    "Süre / fps: —": "Duration / fps: —",
    "Belirli bir aralık kullan (yoksa tüm video)":
        "Use a specific range (otherwise the whole video)",
    "Başl.": "Start",
    "Bitiş": "End",
    "Örnekleme (fps)": "Sampling (fps)",
    "Videonun tamamı yerine saniyede bu kadar kare işlenir; N model × "
    "her kare çok yavaş olacağından uzun videolarda düşük tutmak iyidir":
        "This many frames per second are processed instead of the whole "
        "video; keep it low on long videos since N models × every frame "
        "gets slow fast",
    "Panel yüksekliği (px)": "Panel height (px)",
    "Tüm modeller aynı ölçekteki kareyi görsün diye kare önce bu "
    "yüksekliğe küçültülür (adil kıyas için)":
        "The frame is first downscaled to this height so every model sees "
        "the same scale (for a fair comparison)",
    "Tahmini işlenecek kare: —": "Estimated frames to process: —",
    "+ Model Ekle": "+ Add Model",
    "Karşılaştırmaya bir model daha kat (en fazla 3)":
        "Add one more model to the comparison (3 max)",
    "Bu modeli kaldır": "Remove this model",
    "Sınıflar: —": "Classes: —",
    "Ortak Çıkarım Ayarları": "Common Inference Settings",
    "Kendine özel ayarı olmayan modeller bunları kullanır.":
        "Models without their own settings use these.",
    "Görsel boyutu (imgsz)": "Image size (imgsz)",
    "Yarı hassasiyet (FP16)": "Half precision (FP16)",
    "Sadece GPU'da işe yarar; CPU'da yok sayılır":
        "Only helps on GPU; ignored on CPU",
    "Sınıftan bağımsız NMS": "Class-agnostic NMS",
    "Üst üste binen kutular sınıf farkı gözetmeden elenir":
        "Overlapping boxes are suppressed regardless of class",

    # ── Model Karşılaştır: modele özel ayarlar ve sınıf filtresi ──
    "İşaretli sınıflar çıkarıma katılır; işareti kaldırılan sınıflar bu "
    "model için kapatılır. Bir modelde birden fazla sınıf seçilebilir.":
        "Checked classes take part in inference; unchecked classes are turned "
        "off for this model. More than one class can be selected per model.",
    "Tüm sınıflar": "All classes",
    "Hiçbiri": "None",
    "Model seçilince sınıflar buraya gelir":
        "Classes appear here once a model is chosen",
    "Model açılıyor, lütfen bekle…": "Opening the model, please wait…",
    "Sınıflar okunuyor…": "Reading classes…",
    "Filtre uygulanamaz — tüm sınıflar açık sayılır":
        "No filter can be applied — all classes count as on",
    "Hiçbir sınıf açık değil — bu model hiçbir şey tespit etmez":
        "No class is on — this model will detect nothing",
    "Bu modele özel çıkarım ayarı kullan":
        "Use inference settings specific to this model",
    "Kapalıyken ortak ayarlar geçerlidir (adil kıyas). Açmak, her modeli "
    "kendi en iyi ayarıyla kıyaslamak istediğinde anlamlıdır; seçim "
    "rapora da yazılır.":
        "While off, the common settings apply (fair comparison). Turning it "
        "on makes sense when you want to compare each model at its own best "
        "settings; the choice is written into the report too.",
    "Sınıf seçilmedi": "No class selected",
    "GPU (Apple MPS)": "GPU (Apple MPS)",
    "Model çalışmadı": "Model did not run",
    "Görünüm ve Ek Çıktılar": "Appearance and Extra Outputs",
    "Çıktı klasörü": "Output folder",
    "Bu modeli karşılaştırmadan çıkar": "Drop this model from the comparison",
    "Kaldır": "Remove",
    "Mozaik düzeni": "Mosaic layout",
    "Yan yana (yatay)": "Side by side (horizontal)",
    "Alt alta (dikey)": "Stacked (vertical)",
    "Dikey video ya da 3 model kıyaslarken alt alta daha okunaklı olur":
        "Stacked reads better for portrait video or when comparing 3 models",
    "Kutu üstünde sınıf adı göster": "Show class name on the box",
    "Kutu üstünde güven değeri göster": "Show confidence on the box",
    "Karşılaştırma videosunu yaz": "Write the comparison video",
    "Kapatırsan sadece canlı önizleme ve rapor üretilir (daha hızlı)":
        "Turn it off to produce only the live preview and the report (faster)",
    "Çıktı": "Output",
    "karşılaştırma videosunun kaydedileceği klasör":
        "folder where the comparison video will be saved",
    "Model başına ayrı video da kaydet": "Also save a separate video per model",
    "karsilastirma.mp4 dışında her model için ayrı bir mp4 yazılır":
        "Besides karsilastirma.mp4, a separate mp4 is written per model",
    "▶ Sonucu Aç": "▶ Open Result",
    "karsilastirma.mp4'ü sistem oynatıcısında açar":
        "Opens karsilastirma.mp4 in the system player",
    "Karşılaştırma Raporu": "Comparison Report",
    "Raporu Kaydet…": "Save Report…",
    "▶  Karşılaştırmayı Başlat": "▶  Start Comparison",
    "Video Seç…": "Choose Video…",
    "Video yok": "No video",
    "Geçerli bir video seç.": "Choose a valid video.",
    "Yetersiz model": "Not enough models",
    "En az bir geçerli model seçmelisin.":
        "You must choose at least one valid model.",
    "Model eksik": "Model missing",
    "Çıktı klasörü yok": "No output folder",
    "Karşılaştırmanın kaydedileceği klasörü seç.":
        "Choose the folder where the comparison will be saved.",
    "Aralık hatalı": "Invalid range",
    "Başlangıç/bitiş zamanı geçersiz (format dd:ss.ms).":
        "The start/end time is invalid (format mm:ss.ms).",
    "Karşılaştırmanın kaydedileceği klasör":
        "Folder where the comparison will be saved",
    "Sonuç videosu henüz yok.": "The result video doesn't exist yet.",
    "Önce çıktı klasörü seç.": "Choose the output folder first.",
    "Önce bir karşılaştırma çalıştır.": "Run a comparison first.",
    "İptal isteniyor… (işlenen kare bitince duracak)":
        "Cancelling… (will stop after the current frame)",

    # ── Model Export ──
    "Model Export & Hız Ölçümü": "Model Export & Benchmark",
    "Model ekle → Dışa Aktar veya Hız Ölçümü":
        "Add a model → Export or Benchmark",
    "Modeller": "Models",
    "Kutucuğu işaretli modeller ölçüme girer.\nListedeki İLK işaretli model "
    "sapma karşılaştırmasında referanstır (genelde .pt).":
        "Checked models enter the benchmark.\nThe FIRST checked model in "
        "the list is the reference for drift comparison (usually the .pt).",
    "Model Ekle…": "Add Model…",
    "Çıkar": "Remove",
    "0 model": "0 models",
    "Ortak": "Common",
    "Eğitimdeki değeri kullan; export ile ölçüm aynı olmalı":
        "Use the training value; export and benchmark must match",
    "Dışa Aktar": "Export",
    "Hız Ölçümü": "Benchmark",
    "Sonucu Kaydet…": "Save Result…",
    "FP16 (half) — GPU'da ~2× hız": "FP16 (half) — ~2× speed on GPU",
    "INT8 — en hızlı, doğruluk düşebilir":
        "INT8 — fastest, accuracy may drop",
    "Dinamik giriş boyutu": "Dynamic input size",
    "ONNX sadeleştir (simplify)": "Simplify ONNX (simplify)",
    "Sadece TensorRT: derleme çalışma alanı":
        "TensorRT only: build workspace",
    "⇩  Dışa Aktar": "⇩  Export",
    "Aktarılan dosya bitince listeye kendiliğinden eklenir; sonra "
    "Hız Ölçümü'nde .pt ile yan yana karşılaştır.":
        "The exported file is added to the list automatically when done; "
        "then compare it side by side with the .pt in Benchmark.",
    "İlk çağrılar yavaştır, ölçüme katılmaz":
        "The first calls are slow and excluded from measurement",
    "0 = dokunma. CPU'da çok kameralı senaryoyu taklit etmek için 1-2 yap":
        "0 = leave as is. Set 1-2 on CPU to mimic a multi-camera scenario",
    "Kamera başına saniyede kaç kare işlenecek? Kapasite tahmini bundan "
    "hesaplanır":
        "How many frames per second per camera? Capacity is estimated "
        "from this",
    "Referansla sapmayı ölç (ilk model referans)": "Measure drift against the first model",
    "FP16/INT8 dönüşümü tahminleri bozdu mu? Etiket gerektirmez":
        "Did the FP16/INT8 conversion corrupt predictions? Needs no labels",
    "⏱  Hızı Ölç": "⏱  Measure Speed",
    "Model dosyaları": "Model files",
    "Modeller (*.pt *.onnx *.engine *.torchscript *.xml);;Tüm Dosyalar (*)":
        "Models (*.pt *.onnx *.engine *.torchscript *.xml);;All Files (*)",
    "data.yaml seç": "Choose data.yaml",
    "YAML (*.yaml *.yml)": "YAML (*.yaml *.yml)",
    "Ölçüm görselleri klasörü": "Benchmark images folder",
    "Sonucu kaydet": "Save result",
    "Listedeki seçili model dışa aktarılır":
        "The model selected in the list gets exported",
    "INT8 kalibrasyon verisi (data.yaml)":
        "INT8 calibration data (data.yaml)",
    "Ölçüm görselleri (klasör)": "Benchmark images (folder)",
    "Listeden dışa aktarılacak modeli seç.":
        "Select the model to export from the list.",
    "Kaynak biçim": "Source format",
    "Dışa aktarma kaynağı .pt olmalı.": "The export source must be a .pt.",
    "Dışa aktarma başarısız (loga bak).":
        "Export failed (check the log).",
    "Ölçülecek modelleri işaretle.": "Check the models to benchmark.",
    "Ölçüm görselleri klasörünü seç.":
        "Choose the benchmark images folder.",
    "Ölçüm sonucu yok (loga bak).": "No benchmark result (check the log).",
    "Önce ölçüm yap.": "Run a benchmark first.",
    "INT8 kalibrasyonu": "INT8 calibration",
    "INT8 için kalibrasyon verisi (data.yaml) seçilmedi.\nUltralytics kendi "
    "varsayılanını dener ve doğruluk daha çok düşebilir. Devam?":
        "No calibration data (data.yaml) chosen for INT8.\nUltralytics "
        "will try its own default and accuracy may drop further. Continue?",

    # ── Labelapp ──
    "Hoş geldiniz — Dosya > Klasör Aç ile başlayın":
        "Welcome — start with File > Open Folder",
    "Resimler": "Images",
    "Etiketli: 0 / 0": "Labeled: 0 / 0",
    "Resim Klasörü Seç": "Choose Image Folder",
    "Önce bir klasör açın.": "Open a folder first.",
    "Sağ panelden önce bir etiket sınıfı ekleyin.":
        "Add a label class from the right panel first.",
    "Etiket Sınıfları": "Label Classes",
    "+ Ekle": "+ Add",
    "Adını Değiştir": "Rename",
    "Renk": "Color",
    "Sol tık: bbox çiz\nSağ tık: menü (sil/sınıf)\n"
    "Sağ tık + sürükle: kaydır\nTekerlek: yakınlaştır\nCtrl+0: sığdır\n"
    "Del: seçili sil\nCtrl+Z / Ctrl+Y: geri al / yinele\n"
    "2× tık: adını değiştir\nA / ◀ : önceki\nD / ▶ : sonraki":
        "Left click: draw bbox\nRight click: menu (delete/class)\n"
        "Right drag: pan\nWheel: zoom\nCtrl+0: fit\n"
        "Del: delete selected\nCtrl+Z / Ctrl+Y: undo / redo\n"
        "Double click: rename\nA / ◀ : previous\nD / ▶ : next",
    "Geri al (Ctrl+Z)": "Undo (Ctrl+Z)",
    "Yinele (Ctrl+Y)": "Redo (Ctrl+Y)",
    "Yakınlaştır (Ctrl++ veya fare tekerleği)":
        "Zoom in (Ctrl++ or mouse wheel)",
    "Uzaklaştır (Ctrl+- veya fare tekerleği)":
        "Zoom out (Ctrl+- or mouse wheel)",
    "Sığdır (Ctrl+0). Yakınlaşmışken sağ tuşla sürükleyerek kaydır.":
        "Fit (Ctrl+0). When zoomed in, right-drag to pan.",
    "Yeni Sınıf": "New Class",
    "Sınıf adı:": "Class name:",
    "Yeni ad:": "New name:",
    "Eğitim Başlat...": "Start Training...",
    # ── Oto Label: metinle sıfır-atış ──
    "Metinle Ara (sıfır-atış)": "Search by Text (zero-shot)",
    "Sınıfları yazdığım metinden al": "Take classes from my text",
    "aranacak nesneler, virgülle: forklift, baret, palet":
        "objects to find, comma separated: forklift, helmet, pallet",
    "Ağırlık": "Weights",
    "Dayanıklılık koşusu": "Endurance run",
    # ── Canlı kaynak (kamera / RTSP / SDK) ──
    "Canlı Kaynaktan Yakala": "Capture from a Live Source",
    "Canlı kaynaktan etiketlemek için Kare Alıcı'da kareleri yakalayıp "
    "buraya o klasörü ver — böylece etiketlediğin kareler diskte kalır.":
        "To label from a live source, capture the frames in Frame Grabber and "
        "point this at that folder — that way the frames you label stay on disk.",
    "Yalnızca ilgi alanı (ROI) içi": "Region of interest (ROI) only",
    "Görsel klasörünün yanındaki roi.json kullanılır.\n"
    "Hem tahminler hem referans kutular elenir: yalnızca tahminleri\n"
    "elemek, ROI dışındaki her nesneyi 'kaçırıldı' sayardı.":
        "The roi.json next to the image folder is used.\n"
        "Both predictions and ground-truth boxes are filtered: filtering only\n"
        "predictions would count every object outside the ROI as a miss.",
    "Video dosyasının yanındaki roi.json kullanılır.\n"
    "Komşu hattaki tespitler modelleri kıyaslarken gürültü olur.":
        "The roi.json next to the video file is used.\n"
        "Detections on the neighbouring line are noise when comparing models.",
    "● Canlı Yakala": "● Capture Live",
    "■ Durdur": "■ Stop",
    "Adet": "Count",
    "Aralık": "Interval",
    "Kamera, ağ akışı ya da SDK'dan doğrudan veri seti üret.":
        "Build a dataset straight from a camera, a network stream or an SDK.",
    "Kaynak yok": "No source",
    "Kaynak açılamadı": "Source could not be opened",
    "Bir kaynak adresi yaz: kamera:0, rtsp://… ya da hik:192.168.1.64":
        "Type a source address: kamera:0, rtsp://… or hik:192.168.1.64",
    "Karelerin kaydedileceği klasör": "Folder to save the frames in",
    "Kaynak açılıyor…": "Opening the source…",
    "Durduruluyor…": "Stopping…",
    "Açılamadı.": "Could not open.",
    # ── İlgi alanı (ROI) ──
    "Yalnızca ilgi alanı (ROI) içi": "Region of interest (ROI) only",
    "Çiz…": "Draw…",
    "İlgi Alanı (ROI)": "Region of Interest (ROI)",
    "Bölgeyi Kapat": "Close Region",
    "Hepsini Temizle": "Clear All",
    "ROI yok — bütün kare kullanılıyor": "No ROI — the whole frame is used",
    "Önce fotoğraf klasörü seç.": "Choose a photo folder first.",
    "Görsel yok": "No image",
    "Kare açılamadı": "Frame could not be opened",
    "Kaydedilemedi": "Could not save",
    "Açıkken merkezi ROI dışında kalan tespitler yazılmaz.\n"
    "Kameranın gördüğü alanın çoğu zaman yarısı alakasızdır (komşu hat,\n"
    "koridor); oradaki tespitler veri setine gürültü olarak girer.":
        "When on, detections whose centre falls outside the ROI are not written.\n"
        "Half of what the camera sees is often irrelevant (the neighbouring line,\n"
        "a corridor); detections there enter the dataset as noise.",
    "Sol tık nokta koyar · çift tık ya da Enter bölgeyi kapatır · "
    "sağ tık son noktayı geri alır · Esc çizimi bırakır\n"
    "Karartılan alan ROI dışıdır: oradaki tespitler kullanılmaz.":
        "Left click adds a point · double click or Enter closes the region · "
        "right click undoes the last point · Esc abandons the drawing\n"
        "The darkened area is outside the ROI: detections there are unused.",
    "Örnek kare yok — önce bir görsel klasörü seç":
        "No sample frame — choose an image folder first",
    "Önce fotoğraf klasörünü seç — ROI bir örnek karenin üstüne çizilir.":
        "Choose the photo folder first — the ROI is drawn on a sample frame.",
    "ROI dosyası yazılamadı — klasör yazılabilir mi?":
        "The ROI file could not be written — is the folder writable?",
    "Son noktayı ya da son bölgeyi geri alır":
        "Undoes the last point, or the last region",
    "Enter ile aynı": "Same as Enter",
    "0 = normal hız ölçümü (tekrar sayısı kadar koşar).\n\n"
    "0'dan büyükse dayanıklılık koşusu: model bu süre boyunca aralıksız\n"
    "çalışır, bellek/takas/sıcaklık örneklenir ve sonunda bir\n"
    "GEÇTİ/UYARI/KALDI değerlendirmesi çıkar.\n\n"
    "Hız ölçümü 'ne kadar hızlı' sorusunu cevaplar; bu, 'uzun koşuda\n"
    "ayakta mı' sorusunu. Sahaya giden bir sistemde ikincisi belirleyici.":
        "0 = normal speed measurement (runs for the iteration count).\n\n"
        "Above 0 it becomes an endurance run: the model runs continuously for\n"
        "this long, memory/swap/temperature are sampled, and a PASS/WARN/FAIL\n"
        "verdict is produced at the end.\n\n"
        "Speed measurement answers 'how fast'; this answers 'does it hold up\n"
        "over a long run'. For a system going to the field, the latter decides.",
    "%d ağırlık listede — süzmek için yaz (ör. yolo26); listede "
    "olmayan bir ad ya da yol da yazılabilir.":
        "%d weights listed — type to filter (e.g. yolo26); you can also enter "
        "a name or path that is not in the list.",
    "Metinle tespit edebilen ağırlıklar (YOLO-World / YOLOE).\n"
    "Listede olmayan bir ad ya da dosya yolu da yazabilirsin.":
        "Weights that can detect from text (YOLO-World / YOLOE).\n"
        "You can also type a name or file path that is not in the list.",
    "ultralytics'in indirebildiği bütün ağırlıklar listede. Kurulu\n"
    "değilse ilk eğitimde kendiliğinden iner. Listede olmayan bir ad\n"
    "ya da dosya yolu da yazabilirsin.\n\n"
    "Parantezli olanlar tespit dışı görevler içindir (poz, segmentasyon,\n"
    "sınıflandırma); Boxify'ın veri biçimi tespit kutusudur.":
        "Every weight ultralytics can download is in the list. If it is not\n"
        "installed it is fetched on the first training run. You can also type\n"
        "a name or file path that is not in the list.\n\n"
        "The ones in parentheses are for non-detection tasks (pose, segmentation,\n"
        "classification); Boxify's data format is detection boxes.",
    "Parametreler, epoch metrikleri ve ağırlıklar çıktı klasörünün\n"
    "altındaki mlflow/ dizinine yazılır. Sunucu gerekmez; incelemek\n"
    "için:  mlflow ui --backend-store-uri <çıktı>/mlflow\n\n"
    "Geçmiş sekmesi buna bağlı değildir — o, ultralytics'in kendi\n"
    "results.csv dosyalarını okur ve MLflow kurulu olmasa da çalışır.":
        "Parameters, per-epoch metrics and weights are written to the mlflow/\n"
        "folder under the output directory. No server needed; to inspect:\n"
        "  mlflow ui --backend-store-uri <output>/mlflow\n\n"
        "The History tab does not depend on this — it reads ultralytics' own\n"
        "results.csv files and works without MLflow installed.",
    "MLflow kurulu değil. Kurmak için:  pip install mlflow\n"
    "Kurulu olmaması hiçbir şeyi engellemez; Geçmiş sekmesi yine çalışır.":
        "MLflow is not installed. To install:  pip install mlflow\n"
        "Nothing is blocked without it; the History tab still works.",
    "Sınıflar metinden alınacak — modelin kendi listesi kullanılmıyor.":
        "Classes will come from the text — the model's own list is unused.",
    "Metin boş": "Text is empty",
    # ── Labelapp: sınıf paneli, araç rayı, görsel silme ──
    "Sınıf": "Class",
    "Uygula": "Apply",
    "sınıf seç ya da yaz": "pick or type a class",
    "ARAÇLAR": "TOOLS",
    "Geri Al": "Undo",
    "Kutuları Taşı": "Carry Boxes",
    "Görseli Sil": "Delete Image",
    "Görseli sil": "Delete image",
    "Bu görseli ve etiketini veri setinden siler":
        "Deletes this image and its label from the dataset",
    "Izgara / liste görünümü": "Grid / list view",
    # ── Eğitim: geçmiş turlar + MLflow ──
    "Geçmiş": "History",
    "Tazele": "Refresh",
    "Tur": "Run",
    "Epoch": "Epoch",
    "En iyi mAP50-95": "Best mAP50-95",
    "Başlangıç": "Start weight",
    "MLflow'a da kaydet": "Also log to MLflow",
    "Ölçüm sonuçları çıktı klasörünün altındaki mlflow/ dizinine\n"
    "yazılır. Sunucu gerekmez; incelemek için:\n"
    "  mlflow ui --backend-store-uri sqlite:///<çıktı>/mlflow/mlflow.db":
        "Measurements are written to the mlflow/ folder under the output\n"
        "directory. No server needed; to inspect:\n"
        "  mlflow ui --backend-store-uri sqlite:///<output>/mlflow/mlflow.db",
    "MLflow kurulu değil. Kurmak için:  pip install mlflow\n"
    "Kurulu olmaması hiçbir aracı engellemez.":
        "MLflow is not installed. To install:  pip install mlflow\n"
        "No tool is blocked without it.",
    "Çıktı klasöründeki turlar. Kıyaslamak için birden fazla satır seç.":
        "Runs in the output folder. Select more than one row to compare.",
    "Kıyaslamak için listeden bir ya da birkaç tur seç":
        "Select one or more runs from the list to compare",
    "Çıktı klasöründe tamamlanmış tur bulunamadı.":
        "No completed run found in the output folder.",
    "Önce bir data.yaml seç — çıktı klasörü ondan belirleniyor.":
        "Choose a data.yaml first — the output folder is derived from it.",
    "Model Eğitimi": "Model Training",
    "Eğitim Ayarları": "Training Settings",
    "Veri Bölümü (export modunda)": "Data Split (in export mode)",
    "Test: 10%": "Test: 10%",
    "Çıktı klasörü seçilmedi": "No output folder chosen",
    "Eğitimi Başlat": "Start Training",
    "Durdur": "Stop",
    "Çıktı Klasörü Seç": "Choose Output Folder",
    "Hazır Veri Seti Tespit Edildi": "Existing Dataset Detected",
    "Bu veri setini direkt kullan (yeniden export etme)":
        "Use this dataset directly (don't re-export)",
    "Train:": "Train:",
    "Val:": "Val:",
    "Çıktı:": "Output:",

    # ── Eğitim ──
    "Eğitim — veri setinden model": "Training — dataset to model",
    "data.yaml Seç…": "Choose data.yaml…",
    "Model (.pt) Seç…": "Choose Model (.pt)…",
    "Çıktı Klasörü Seç…": "Choose Output Folder…",
    "data.yaml seç → başlangıç ağırlığını seç → Eğitimi Başlat":
        "Choose data.yaml → choose the starting weights → Start Training",
    "Veri seti": "Dataset",
    "data.yaml (Veri Denetçi ya da Labelapp çıktısı)":
        "data.yaml (output of Data Inspector or Labelapp)",
    "data.yaml seç": "choose data.yaml",
    "Eğitimden önce sızıntı denetimi yap": "Check for leakage before training",
    "train ve val aynı sahnenin karelerini paylaşıyorsa doğrulama skoru\n"
    "gerçekte olduğundan yüksek çıkar. Denetim bunu eğitim başlamadan söyler.":
        "If train and val share frames of the same scene, the validation score\n"
        "comes out higher than it really is. This check says so before training.",
    "Başlangıç ağırlığı": "Starting weights",
    "Hazır ağırlık": "Stock weights",
    "Kendi modelimden devam et (.pt)": "Continue from my own model (.pt)",
    "Önceki turun best.pt'sini seçersen eğitim sıfırdan değil, o modelin\n"
    "üstüne devam eder — ince ayar döngüsünün çalışma biçimi budur.":
        "If you pick the previous round's best.pt, training continues on top of\n"
        "that model instead of starting over — this is how the fine-tune loop works.",
    "Başlangıç ağırlığı seç": "Choose starting weights",
    "Eğitim ayarları": "Training settings",
    "Epoch": "Epochs",
    "Batch": "Batch",
    "Bellek yetmezse düşür (ör. 8 ya da 4)":
        "Lower it if you run out of memory (e.g. 8 or 4)",
    "Sabır (erken durdurma)": "Patience (early stopping)",
    "Erken durdurma: bu kadar epoch boyunca doğrulama skoru\n"
    "iyileşmezse eğitim kendiliğinden biter. 0 = kapalı.":
        "Early stopping: if the validation score does not improve for this many\n"
        "epochs, training ends by itself. 0 = off.",
    "Yükleyici süreci": "Loader processes",
    "Veri yükleyici süreç sayısı. macOS'ta 0 önerilir: fazlası\n"
    "arayüzden başlatılan eğitimde takılmaya yol açabiliyor.":
        "Number of data loader processes. 0 is recommended on macOS: more than\n"
        "that can hang training started from the GUI.",
    "İleri ayarlar": "Advanced settings",
    "Optimizer": "Optimizer",
    "Başlangıç lr": "Initial lr",
    "optimizer=auto iken ultralytics bunu kendisi seçebilir":
        "with optimizer=auto, ultralytics may pick this itself",
    "Dondurulacak katman": "Layers to freeze",
    "İlk N katmanı dondur. Az veriyle ince ayarda 10 civarı işe yarar;\n"
    "0 = hiçbir katman donmaz.":
        "Freeze the first N layers. Around 10 helps when fine-tuning with little\n"
        "data; 0 = nothing is frozen.",
    "Tohum": "Seed",
    "Ara kayıt sıklığı": "Checkpoint interval",
    "Her N epoch'ta ara ağırlık kaydet. 0 = kapalı.":
        "Save intermediate weights every N epochs. 0 = off.",
    "Yarım kalan eğitimi sürdür (resume)": "Resume an unfinished run",
    "Kendi modelin olarak bir çalışmanın last.pt'sini seçtiysen, eğitim\n"
    "o çalışmanın kaldığı epoch'tan devam eder.":
        "If you picked a run's last.pt as your own model, training continues from\n"
        "the epoch that run stopped at.",
    "ultralytics grafiklerini de üret": "Also produce ultralytics plots",
    "runs klasörü seç (boşsa data.yaml yanına)":
        "choose a runs folder (defaults to next to data.yaml)",
    "best.pt Yolunu Kopyala": "Copy best.pt Path",
    "▶  Eğitimi Başlat": "▶  Start Training",
    "Sıradaki epoch sınırında durur; o ana kadarki en iyi ağırlık korunur":
        "Stops at the next epoch boundary; the best weights so far are kept",
    "Eğitim başlayınca kayıp ve mAP eğrisi burada çizilir":
        "The loss and mAP curves are drawn here once training starts",
    "Eğitim sürüyor…": "Training in progress…",
    "Eğitim sürüyor": "Training in progress",
    "İş sürüyor": "Work in progress",
    "İş henüz durmadı; bitince pencere kendiliğinden kapanacak.\n"
    "Beklemeden kapatılsın mı? (Çıktı yarım kalabilir.)":
        "The job has not stopped yet; the window will close by itself when it does.\n"
        "Close without waiting? (The output may be incomplete.)",
    "İş durduruluyor; bitince pencere kapanacak…":
        "Stopping the job; the window will close when it finishes…",
    "Kare alma sürüyor": "Frame capture in progress",
    "Kareler hâlâ kaydediliyor. Durdurulup kapatılsın mı?\n"
    "(O ana kadar kaydedilen kareler diskte kalır.)":
        "Frames are still being saved. Stop and close?\n"
        "(Frames saved so far stay on disk.)",
    "Durduruluyor; birkaç saniye sonra yeniden kapatmayı dene.":
        "Stopping; try closing again in a few seconds.",
    "Eğitim başarısız": "Training failed",
    "Eğitim başarısız.": "Training failed.",
    "Sızıntı bulundu": "Leakage found",
    "Denetim yapılamadı": "Check could not be run",
    "Sızıntı denetimi: train ve val aynı kareleri paylaşıyor mu?":
        "Leakage check: do train and val share the same frames?",
    "Sızıntı yok — train ve val ayrı sahnelerden.":
        "No leakage — train and val come from separate scenes.",
    "Denetim iptal edildi.": "Check cancelled.",
    "Eğitim başlatılmadı; önce bölmeyi düzelt.":
        "Training not started; fix the split first.",
    "Sızıntıya rağmen devam edildi — skorları buna göre oku.":
        "Continued despite leakage — read the scores accordingly.",
    "Veri yok": "No data",
    "Önce bir data.yaml seç.": "Choose a data.yaml first.",
    "Kendi modelinden devam etmek için bir .pt seç.":
        "Choose a .pt to continue from your own model.",

    # ── COCO / VOC İçe Aktar ──
    "⇩  COCO / VOC İçe Aktar…": "⇩  Import COCO / VOC…",
    "COCO / Pascal VOC İçe Aktar": "Import COCO / Pascal VOC",
    "Kaynak": "Source",
    "COCO (tek .json)": "COCO (single .json)",
    "Pascal VOC (.xml klasörü)": "Pascal VOC (.xml folder)",
    "annotations.json ya da xml klasörü": "annotations.json or xml folder",
    "Görseller:": "Images:",
    "görsellerin bulunduğu klasör": "folder containing the images",
    "Henüz kaynak seçilmedi": "No source chosen yet",
    "Kutu": "Boxes",
    "YOLO veri setinin yazılacağı klasör": "folder the YOLO dataset is written to",
    "iscrowd / difficult kutuları alma": "Leave out iscrowd / difficult boxes",
    "Kutusuz görselleri alma": "Leave out images without boxes",
    "⇩  İçe Aktar": "⇩  Import",
    "İçe aktarma bitti": "Import finished",
    "COCO açıklama dosyası": "COCO annotation file",
    "VOC XML klasörü": "VOC XML folder",
    "Görsellerin bulunduğu klasör": "Folder containing the images",
    "İçe aktarılan veri seti": "Imported dataset",
    "Birleştirilen veri seti": "Merged dataset",

    # ── Labelapp: kutuları taşı ──
    "⇥ Kutuları Taşı": "⇥ Propagate Boxes",
    "Kutuları Taşı": "Propagate Boxes",
    "Kutu yok": "No box",
    "Önce bu karede en az bir kutu çiz; taşınacak kutu yok.":
        "Draw at least one box on this frame first; there is nothing to propagate.",
    "Sonraki kare yok": "No next frame",
    "Bu son kare; taşınacak yer yok.": "This is the last frame; nowhere to propagate.",
    "Taşıma bitti": "Propagation finished",
    "opencv gerekli": "opencv required",
    "Bu karedeki kutuları sonraki karelere taşır (yapay zekâ takibiyle)":
        "Propagates this frame's boxes to the following frames (AI tracking)",
    "Şüpheliler": "Suspicious",
    "Kutu taşımada şüpheli bulunan karelere sırayla gider":
        "Steps through the frames flagged as suspicious during propagation",
    "Akıllı takip (SAM 2) — önerilen": "Smart tracking (SAM 2) — recommended",
    "Nesneyi tanır: dönse, elle kapansa ya da kaybolup geri gelse "
    "de izler. Ekran kartı varsa hızlıdır, yoksa yavaş çalışır.":
        "Recognizes the object: follows it through rotation, occlusion by "
        "hands, or leaving and returning. Fast with a GPU, slow without one.",
    "Bunun için ultralytics kurulu olmalı.": "This requires ultralytics.",
    "İlk kullanımda model bir kez indirilir (162 MB).":
        "The model is downloaded once on first use (162 MB).",
    "Hızlı takip (optik akış)": "Quick tracking (optical flow)",
    "Model gerektirmez. Az hareketli nesnede birkaç kare için uygun.":
        "Needs no model. Suits a few frames of a slow-moving object.",
    "Kaç kareye taşınsın?": "Propagate to how many frames?",
    "Sonraki kare sayısı:": "Frames after this one:",
    "Yalnızca kutusu olmayan karelere yazılır; kutusu olan kareye "
    "gelince durur.":
        "Only frames without boxes are written; stops at a frame that has some.",
    "Taşı": "Propagate",
    "Kutular taşınıyor": "Propagating boxes",
    "Kutular taşınıyor…": "Propagating boxes…",
    "Hazırlanıyor…": "Preparing…",
    "Model indiriliyor (yalnızca bir kez)…": "Downloading model (one time only)…",
    "Model yükleniyor…": "Loading model…",
    "Durduruluyor…": "Stopping…",
    "Taşınacak yer yok": "Nowhere to propagate",
    "Sonraki karede zaten kutu var; üstüne yazılmaz.":
        "The next frame already has boxes; they are not overwritten.",
    "Taşıma yarıda kaldı": "Propagation was interrupted",
    "Takip bir tahmindir — taşınan kutuları gözden geçir.":
        "Tracking is an estimate — review the propagated boxes.",
    "Tamam": "OK",
    "Vazgeç": "Cancel",
    "Şüphelilere bak": "Review suspicious",
    "Taşımayı geri al": "Undo propagation",
    "Taşıma geri alındı.": "Propagation undone.",
    "kullanıcı durdurdu": "stopped by user",
    "takip kayboldu": "track lost",
    "kare boyutu değişti": "frame size changed",
    "çizilen kutudaki nesne ayırt edilemedi":
        "the object in the drawn box could not be isolated",

    # ── Veri Birleştir ──
    "⇉  Veri Setlerini Birleştir…": "⇉  Merge Datasets…",
    # ── Doğruluk Kıyası ──
    "İki veya daha fazla modeli kıyasla, sunum raporu ve MLflow'a yaz":
        "Compare two or more models, write a presentation report and log to MLflow",
    "Sınırsız sayıda .pt modelini kıyaslar: data.yaml verilirse aynı "
    "veride ölçer (sınıflar adla eşlenir), verilmezse modellerin içindeki "
    "eğitim kayıtlarını kıyaslar. mAP, kesinlik, duyarlılık, hız ve "
    "model künyesini tek dosyalık HTML rapora ve MLflow'a yazar.":
        "Compares any number of .pt models: with a data.yaml it measures them on "
        "the same data (classes matched by name), without one it compares the "
        "training records stored inside the models. Writes mAP, precision, "
        "recall, speed and model details to a single-file HTML report and MLflow.",
    "Veri elinde değilse data.yaml'ı boş bırak: modellerin eğitimde "
    "kaydettiği sonuçlar kıyaslanır — hızlı bir ön bakış, ama her model "
    "kendi val setinde ölçüldüğünden kesin karar için ortak veriyle ölç.":
        "No data at hand? Leave data.yaml empty: the results the models recorded "
        "during training are compared — a quick first look, but each model was "
        "measured on its own val set, so measure on shared data for a final call.",
    "Son kararı 'test' bölümüyle ver: eğitimde erken durdurma 'val'e "
    "baktığı için 'val' skoru eğitilen modelin lehine hafifçe şişer.":
        "Make the final call on the 'test' split: early stopping watches "
        "'val' during training, so the 'val' score is slightly inflated in "
        "the trained model's favor.",
    "conf'u 0.001'de bırak — mAP bütün eşiklerin ortalamasıdır, "
    "yüksek conf bu ortalamayı yapay olarak düşürür.":
        "Leave conf at 0.001 — mAP averages over all thresholds, and a high "
        "conf artificially lowers that average.",
    "Genel mAP farkı küçükse 'Sınıf bazında' sekmesine bak: senin için "
    "önemli olan sınıfta öndeki model daha doğru seçimdir.":
        "If the overall mAP gap is small, check the 'Per class' tab: the "
        "model that leads on the class you care about is the better pick.",
    "MLflow'da Aç ile turları seçip Compare'e bas; aynı koşunun turları "
    "ortak kiyas_id etiketini taşır.":
        "Use Open in MLflow, select the runs and press Compare; runs from "
        "the same comparison share the kiyas_id tag.",
    "Doğruluk Kıyası — birden çok modeli kıyasla":
        "Accuracy Comparison — compare multiple models",
    "Model ekle ve Başlat'a bas. data.yaml seçersen modeller aynı veride ölçülür.":
        "Add models and press Start. With a data.yaml the models are measured on the same data.",
    "Etiketli veri (isteğe bağlı)": "Labeled data (optional)",
    "data.yaml — boşsa eğitim kayıtları kıyaslanır":
        "data.yaml — if empty, training records are compared",
    "data.yaml seçimini kaldır": "Clear the data.yaml selection",
    "Veri seçilmedi: modellerin içine eğitimde yazılmış sonuçlar ve epoch "
    "eğrileri kıyaslanır, hız ölçülür. Her model kendi val setinde "
    "ölçüldüğü için birebir kıyas değildir.":
        "No data selected: the results and epoch curves written into the models "
        "during training are compared and speed is measured. Each model was "
        "measured on its own val set, so this is not a like-for-like comparison.",
    "Her modeli kendi eğitim boyutunda ölç": "Measure each model at its training size",
    "Açıkken her model eğitildiği imgsz ile ölçülür — sahada nasıl\n"
    "çalışacaksa öyle. 1280 ile eğitilmiş modeli 640'ta ölçmek onu\n"
    "haksız yere kötü gösterir. Kapalıyken aşağıdaki ortak imgsz kullanılır.":
        "When on, each model is measured at the imgsz it was trained with — the\n"
        "way it will run in the field. Measuring a model trained at 1280 at 640\n"
        "makes it look unfairly bad. When off, the shared imgsz below is used.",
    "Raporu Aç": "Open Report",
    "Tek dosyalık sunum raporunu (rapor.html) tarayıcıda açar.\n"
    "Grafikler dosyanın içinde; e-postayla gönderilebilir.":
        "Opens the single-file presentation report (rapor.html) in the browser.\n"
        "The charts are embedded; it can be sent by e-mail.",
    "Klasör": "Folder",
    "Çıktı klasörünü dosya yöneticisinde açar": "Opens the output folder in the file manager",
    "Eğitim kayıtları okunuyor, hız ölçülüyor…": "Reading training records, measuring speed…",
    "Bitti. Sunum raporu için 'Raporu Aç'.": "Done. Use 'Open Report' for the presentation report.",
    "Param. (M)": "Params (M)",
    "Boyut (MB)": "Size (MB)",
    "Özet": "Summary",
    "Sınıf bazında": "Per class",
    "Günlük": "Log",
    "Kesinlik": "Precision",
    "Duyarlılık": "Recall",
    "Çıkarım (ms/görsel)": "Inference (ms/image)",
    "Not": "Note",
    "Etiketli veri": "Labeled data",
    "Bölüm": "Split",
    "Modellerin hiçbirinin eğitimde görmediği bölümü seç. Eğitimde\n"
    "erken durdurma 'val' bölümüne bakar; son karar için 'test' daha dürüsttür.":
        "Pick the split none of the models saw in training. Early stopping\n"
        "watches 'val' during training; 'test' is more honest for the final call.",
    "Sayı sınırı yok. Etiket, dosya adından üretilir.":
        "No limit on the count. The label is derived from the file name.",
    "+ Model Ekle…": "+ Add Model…",
    "Ölçüm ayarları": "Measurement settings",
    "mAP için düşük tutulmalı (0.001): eğri bütün eşiklerde çizilir.\n"
    "Yükseltmek mAP'i yapay olarak düşürür.":
        "Keep it low for mAP (0.001): the curve is drawn over all thresholds.\n"
        "Raising it artificially lowers mAP.",
    "Cihaz": "Device",
    "FP16 (yalnız GPU)": "FP16 (GPU only)",
    "raporun ve MLflow deposunun yazılacağı klasör":
        "folder the report and the MLflow store are written to",
    "MLflow'da Aç": "Open in MLflow",
    "Çıktı klasöründeki MLflow deposuyla yerel bir 'mlflow ui' başlatır\n"
    "ve tarayıcıda açar. Kıyas için turları seçip 'Compare'e bas.":
        "Starts a local 'mlflow ui' on the MLflow store in the output folder\n"
        "and opens it in the browser. Select runs and press 'Compare'.",
    "▶  Kıyası Başlat": "▶  Start Comparison",
    "Ölçülmekte olan model bitince durur":
        "Stops once the model being measured finishes",
    "Kıyas çıktı klasörü": "Comparison output folder",
    "Tek model": "Single model",
    "Tek model seçili: sonuç bir kıyas değil, o modelin ölçümü olur. "
    "Yine de devam edilsin mi?":
        "Only one model selected: the result is a measurement of that model, "
        "not a comparison. Continue anyway?",
    "Ölçülüyor…": "Measuring…",
    "Şu anki model bitince durulacak…": "Will stop after the current model…",
    "Bitti.": "Done.",
    "Sınıf (mAP50-95)": "Class (mAP50-95)",
    "MLflow açılamadı": "Could not open MLflow",
    "MLflow arayüzü açılıyor…": "Opening the MLflow UI…",
    "data.yaml'da sınıf listesi (names) bulunamadı":
        "No class list (names) found in data.yaml",

    "Veri Setlerini Birleştir — sınıf eşlemeli":
        "Merge Datasets — with class mapping",
    "Kaynak veri setleri": "Source datasets",
    "+ Veri Seti Ekle…": "+ Add Dataset…",
    "Seçileni Kaldır": "Remove Selected",
    "Henüz veri seti eklenmedi": "No dataset added yet",
    "Sınıf eşleme": "Class mapping",
    "Hedef sınıflar (virgülle, sıra = id):":
        "Target classes (comma separated, order = id):",
    "kaynaklardan otomatik doldurulur": "filled in automatically from the sources",
    "Otomatik Eşle": "Auto Map",
    "Aynı isimli sınıfları eşleştirir, kalanları hedefe ekler":
        "Maps classes with the same name, appends the rest to the target",
    "(atla — bu sınıfı alma)": "(skip — leave this class out)",
    "birleştirilmiş setin yazılacağı klasör":
        "folder the merged dataset is written to",
    "Görseller:": "Images:",
    "Kopyala (güvenli)": "Copy (safe)",
    "Sembolik bağ (yer kaplamaz)": "Symlink (takes no space)",
    "Kutusu kalmayan görselleri alma": "Leave out images with no boxes left",
    "⇉  Birleştir": "⇉  Merge",
    "Birleştirme bitti": "Merge finished",
    "Birleşik seti denetle": "Inspect the merged set",
    "Birleştirilen veri seti denetime yüklensin mi?":
        "Load the merged dataset into the inspector?",
    "Kaynak yok": "No source",
    "En az bir veri seti ekle.": "Add at least one dataset.",
    "Hedef sınıf yok": "No target class",
    "Hiç sınıf seçilmedi": "No class selected",
    "Klasör dolu": "Folder not empty",
    "Geçersiz klasör": "Invalid folder",
    "Ad (dosya ön eki)": "Name (file prefix)",
    "Görsel klasörü": "Image folder",
    "Görsel": "Images",
    "Sınıf": "Classes",
    "Kaynak": "Source",
    "Kaynak sınıfı": "Source class",
    "id": "id",
    "Hedef sınıfı": "Target class",
    "Veri setinin görsel klasörü": "The dataset's image folder",
    "Boş klasör": "Empty folder",
    "Bu klasörde görsel bulunamadı.": "No images found in this folder.",
    # ortak hata ve onay pencereleri
    "Beklenmeyen hata": "Unexpected error",
    "Bir şey ters gitti ama Boxify açık kaldı. Son yaptığın işin sonucunu kontrol et.":
        "Something went wrong, but Boxify is still running. Check the result of your last action.",
    "Kaydedilemedi": "Could not save",
    "Sınıfı sil": "Delete class",
    "Bu klasörde önceki bir bölme var. Üstüne yazılırsa aynı görsel hem train hem val "
    "tarafında kalabilir ve doğrulama skoru şişer.\nYine de devam edilsin mi?":
        "This folder already holds an earlier split. Writing over it can leave the same image "
        "in both train and val and inflate the validation score.\nContinue anyway?",
    "Okunamadı: data.yaml boş ya da bozuk": "Could not read: data.yaml is empty or damaged",
    "data.yaml okunamadı ya da boş.": "data.yaml could not be read or is empty.",
    # etiket denetimi
    "sayıya çevrilemedi": "not a number",
    "koordinat 0-1 dışında": "coordinate outside 0-1",
    "sıfır/negatif kutu boyutu": "zero/negative box size",
    "kutu görsel kenarından taşıyor": "box extends past the image edge",
    "aynı kutu tekrar ediyor": "duplicate box",
    "6. kolon (güven) var — eğitim bunu beklemez":
        "has a 6th column (confidence) — training does not expect it",
    "poligon (segmentasyon) — kutu olarak sayıldı":
        "polygon (segmentation) — counted as a box",
}


# ── PyQt yamaları ────────────────────────────────────────────────────────────
def yamalari_kur():
    """İngilizce modda Qt metin API'lerini tr() süzgecinden geçirir.

    QApplication oluşturulmadan ve herhangi bir pencere kurulmadan ÖNCE
    çağrılmalıdır. Türkçe modda hiçbir şey yapmaz (sıfır maliyet).
    """
    global _yamalar_kuruldu
    if _dil == "tr" or _yamalar_kuruldu:
        return
    _yamalar_kuruldu = True

    from PyQt5 import QtWidgets

    def suz(deger):
        if isinstance(deger, str):
            return tr(deger)
        if isinstance(deger, (list, tuple)):
            return [tr(x) if isinstance(x, str) else x for x in deger]
        return deger

    def metot_sar(snf, ad):
        orijinal = getattr(snf, ad, None)
        if orijinal is None:
            return
        def sarilmis(self, *args, **kw):
            return orijinal(self, *(suz(a) for a in args), **kw)
        setattr(snf, ad, sarilmis)

    def kurucu_sar(snf):
        orijinal = snf.__init__
        def sarilmis(self, *args, **kw):
            # QAction(ikon, metin, üst) gibi aşırı yüklemeler için tüm
            # string argümanlar süzülür; string olmayanlara dokunulmaz
            orijinal(self, *(tr(a) if isinstance(a, str) else a
                             for a in args), **kw)
        snf.__init__ = sarilmis

    def statik_sar(snf, ad):
        orijinal = getattr(snf, ad, None)
        if orijinal is None:
            return
        def sarilmis(*args, **kw):
            return orijinal(*(suz(a) for a in args), **kw)
        setattr(snf, ad, staticmethod(sarilmis))

    W = QtWidgets
    # Kurucusuna metin alan yaygın öğeler
    for snf in (W.QLabel, W.QPushButton, W.QCheckBox, W.QRadioButton,
                W.QGroupBox, W.QToolButton, W.QMenu, W.QAction):
        kurucu_sar(snf)

    # Metin ayarlayan metotlar (veri taşıyanlar — QLineEdit.setText gibi —
    # bilerek yamalanmaz; sözlük eşleşmese bile onlara hiç dokunulmasın)
    metot_sar(W.QWidget, "setWindowTitle")
    metot_sar(W.QWidget, "setToolTip")
    metot_sar(W.QWidget, "setStatusTip")
    metot_sar(W.QWidget, "setWhatsThis")
    metot_sar(W.QLabel, "setText")
    metot_sar(W.QAbstractButton, "setText")
    metot_sar(W.QAction, "setText")
    metot_sar(W.QGroupBox, "setTitle")
    metot_sar(W.QStatusBar, "showMessage")
    metot_sar(W.QTabWidget, "addTab")
    metot_sar(W.QTabWidget, "setTabText")
    metot_sar(W.QTabWidget, "setTabToolTip")
    metot_sar(W.QComboBox, "addItem")
    metot_sar(W.QComboBox, "addItems")
    metot_sar(W.QComboBox, "setItemText")
    metot_sar(W.QLineEdit, "setPlaceholderText")
    metot_sar(W.QTextEdit, "setPlaceholderText")
    metot_sar(W.QPlainTextEdit, "setPlaceholderText")
    metot_sar(W.QMenu, "addMenu")
    metot_sar(W.QMenu, "addAction")
    metot_sar(W.QMenuBar, "addMenu")
    metot_sar(W.QTableWidget, "setHorizontalHeaderLabels")
    metot_sar(W.QTableWidget, "setVerticalHeaderLabels")
    metot_sar(W.QTreeWidget, "setHeaderLabels")
    metot_sar(W.QProgressBar, "setFormat")
    metot_sar(W.QProgressDialog, "setLabelText")
    metot_sar(W.QProgressDialog, "setCancelButtonText")
    metot_sar(W.QMessageBox, "setText")
    metot_sar(W.QMessageBox, "setInformativeText")
    metot_sar(W.QMessageBox, "setDetailedText")
    metot_sar(W.QDockWidget, "setWindowTitle")

    # Statik diyaloglar (başlık + metin/filtre argümanları)
    for ad in ("information", "warning", "critical", "question", "about"):
        statik_sar(W.QMessageBox, ad)
    for ad in ("getOpenFileName", "getOpenFileNames", "getSaveFileName",
               "getExistingDirectory"):
        statik_sar(W.QFileDialog, ad)
    for ad in ("getText", "getItem", "getInt", "getDouble"):
        statik_sar(W.QInputDialog, ad)
