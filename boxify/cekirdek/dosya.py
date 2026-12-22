# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Veri seti dosya düzeni — görseller nerede, etiketi hangisi, adı ne olsun.

Bu soruların cevabı bütün araçlarda aynı olmalı. Her araç kendi cevabını
yazdığında biri `labels/train/a.txt`'yi buluyor, öteki "etiketsiz" diyordu;
aynı adlı iki kare de çıktı klasöründe birbirinin üstüne yazılıyordu.
"""

import os

GORSEL_UZANTILARI = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff")
VIDEO_UZANTILARI = (".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv",
                    ".m4v", ".mpg", ".mpeg")
# Etiket klasöründe durabilen ama etiket olmayan .txt dosyaları
ETIKET_OLMAYAN = ("classes.txt", "train.txt", "val.txt", "test.txt")


def govde(yol: str) -> str:
    """Uzantısız dosya adı: '/a/b/kare.jpg' → 'kare'"""
    return os.path.splitext(os.path.basename(yol))[0]


def gorsel_mi(yol: str) -> bool:
    return yol.lower().endswith(GORSEL_UZANTILARI)


def gorselleri_listele(kok: str, alt_klasorler: bool = True, sinir: int = 0) -> list:
    """Klasördeki görseller, sıralı. `sinir` > 0 ise ilk o kadarı."""
    bulunan = []
    if alt_klasorler:
        for dizin, altlar, dosyalar in os.walk(kok):
            altlar.sort()
            for ad in sorted(dosyalar):
                if gorsel_mi(ad):
                    bulunan.append(os.path.join(dizin, ad))
                    if sinir and len(bulunan) >= sinir:
                        return bulunan
    else:
        bulunan = [p for p in (os.path.join(kok, ad) for ad in os.listdir(kok))
                   if gorsel_mi(p) and os.path.isfile(p)]
    bulunan = sorted(bulunan)
    return bulunan[:sinir] if sinir else bulunan


# ── görsel ↔ etiket ─────────────────────────────────────────────────────────

def ayna_etiket_yolu(gorsel: str):
    """YOLO'nun aynalama düzenindeki etiket yolu.

        .../images/train/kare.jpg  →  .../labels/train/kare.txt

    Yol üzerinde `images` klasörü yoksa None.
    """
    parcalar = os.path.normpath(gorsel).split(os.sep)
    for i in range(len(parcalar) - 2, -1, -1):       # dosya adının kendisi hariç
        if parcalar[i].lower() == "images":
            yeni = parcalar[:i] + ["labels"] + parcalar[i + 1:]
            return os.path.splitext(os.sep.join(yeni))[0] + ".txt"
    return None


def etiket_yolu(gorsel: str, gorsel_kok: str, etiket_kok: str) -> str:
    """Etiketin beklenen yeri: alt klasör yapısı korunur (dosya olmayabilir)."""
    try:
        bagil = os.path.relpath(gorsel, gorsel_kok)
    except ValueError:                               # Windows'ta farklı sürücü
        bagil = os.path.basename(gorsel)
    return os.path.join(etiket_kok, os.path.splitext(bagil)[0] + ".txt")


def etiket_bul(gorsel: str, gorsel_kok: str, etiket_kok: str) -> str:
    """Görselin var olan etiketi; yoksa ''.

    Sıra önemli: önce aynı alt klasör yapısı, sonra `images`→`labels` aynası,
    en son düz klasör. Düz klasöre yalnızca o ad kökteki başka bir görsele ait
    değilse bakılır — yoksa `sag/kare.jpg`, `kare.jpg`'in etiketini alırdı.
    """
    yol = etiket_yolu(gorsel, gorsel_kok, etiket_kok)
    if os.path.exists(yol):
        return yol
    ayna = ayna_etiket_yolu(gorsel)
    if ayna and os.path.exists(ayna):
        return ayna
    duz = os.path.join(etiket_kok, govde(gorsel) + ".txt")
    if os.path.exists(duz):
        kokteki = os.path.join(gorsel_kok, govde(gorsel))
        if not any(os.path.exists(kokteki + u) for u in GORSEL_UZANTILARI):
            return duz
    return ""


def egitim_etiketi(gorsel: str) -> str:
    """ultralytics'in eğitimde bakacağı etiket: son `/images/` → `/labels/`.

    `etiket_bul` başka düzenleri de tanır; eğitim yalnız bunu tanır.
    """
    a, b = os.sep + "images" + os.sep, os.sep + "labels" + os.sep
    return b.join(os.path.splitext(gorsel)[0].rsplit(a, 1)) + ".txt"


def klasorleri_tahmin(kok: str):
    """Veri seti kökünden (görsel klasörü, etiket klasörü)."""
    def bul(*adlar):
        return next((p for p in (os.path.join(kok, a) for a in adlar)
                     if os.path.isdir(p)), kok)
    return (bul("images", "image", "img", "fotolar"),
            bul("labels", "label", "etiketler"))


def etiket_klasoru_tahmin(gorsel_klasoru: str) -> str:
    """'…/images' → '…/labels'; yoksa içindeki `labels`, o da yoksa kendisi."""
    p = gorsel_klasoru.rstrip(os.sep)
    adaylar = [os.path.join(p, "labels")]
    if os.path.basename(p).lower() == "images":
        adaylar.insert(0, os.path.join(os.path.dirname(p), "labels"))
    return next((a for a in adaylar if os.path.isdir(a)), p)


def ic_ice_mi(cikti: str, kaynak: str) -> bool:
    """Çıktı klasörü kaynağın kendisi ya da içinde mi? (veri iç içe geçer)"""
    a, b = os.path.abspath(cikti), os.path.abspath(kaynak)
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


# ── çıktı adları ────────────────────────────────────────────────────────────

def on_ekli_govde(gorsel: str, kok: str) -> str:
    """kamera1/kare_001.jpg → 'kamera1_kare_001'; kökteki dosyada ön ek yok."""
    try:
        dizin = os.path.dirname(os.path.relpath(gorsel, kok))
    except ValueError:
        dizin = ""
    if dizin and not dizin.startswith(os.pardir):
        return dizin.replace(os.sep, "_").strip("_") + "_" + govde(gorsel)
    return govde(gorsel)


class AdUretici:
    """Düz bir çıktı klasörü için çakışmayan dosya adları (uzantısız).

    Uzantı bilerek hesaba katılmaz: `a.jpg` ile `a.png` görsel olarak yan yana
    durabilir ama ikisinin de etiketi `a.txt`'dir. Büyük/küçük harf de ayırt
    edilmez; Windows ve macOS'ta `Kare` ile `kare` aynı dosyadır.
    """

    def __init__(self, dolu_mu=None):
        """dolu_mu(ad): bu ad diskte zaten kullanılıyor mu? (isteğe bağlı)"""
        self._kullanilan = set()
        self._dolu_mu = dolu_mu or (lambda ad: False)

    def al(self, *adaylar) -> str:
        """Sırayla denenen adaylardan ilk boş olan; hepsi doluysa numaralı."""
        def bos(ad):
            return ad.lower() not in self._kullanilan and not self._dolu_mu(ad)

        ad = next((a for a in adaylar if bos(a)), None)
        n = 1
        while ad is None:
            aday = f"{adaylar[-1]}__{n}"
            ad, n = (aday if bos(aday) else None), n + 1
        self._kullanilan.add(ad.lower())
        return ad


def bos_klasor(kok: str, ad: str = "veri") -> str:
    """`kok` içinde `images/` doluysa yanında yeni, boş bir alt klasör yolu.

    Bir bölme eskisinin üstüne yazılırsa eskiden train'e düşen kare bu kez
    val'e de konabilir: aynı görsel iki tarafta birden kalır ve doğrulama
    skoru şişer. Var olanı silmek yerine yeni klasöre yazılır.
    """
    if not any(gorselleri_listele(os.path.join(kok, "images"), sinir=1)):
        return kok
    n = 2
    while os.path.exists(os.path.join(kok, f"{ad}_{n}")):
        n += 1
    return os.path.join(kok, f"{ad}_{n}")


def guvenli_yaz(yol: str, metin: str):
    """Metin dosyasını yarım kalmayacak biçimde yaz.

    Önce yanına geçici dosya yazılır, sonra yerine taşınır: elektrik kesilir ya
    da disk dolarsa eski dosya olduğu gibi kalır. Sembolik bağ izlenir; bağın
    kendisi dosyaya dönüşmez.
    """
    hedef = os.path.realpath(yol)
    os.makedirs(os.path.dirname(hedef), exist_ok=True)
    gecici = hedef + ".yaziliyor"
    try:
        with open(gecici, "w", encoding="utf-8", newline="\n") as f:
            f.write(metin)
        os.replace(gecici, hedef)
    finally:
        if os.path.exists(gecici):
            os.remove(gecici)
