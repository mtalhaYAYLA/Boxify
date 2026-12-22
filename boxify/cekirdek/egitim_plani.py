# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Eğitim kararları: hazır ayarlar, görev türü, skor okuma, hatayı açıklama.

Hiçbiri modeli çalıştırmaz; hepsi "ne seçilmeli, çıkan ne demek" sorusunun
cevabıdır ve ekran kartı olmadan sınanabilir.
"""

import os

# Hız ile doğruluk arasındaki üç makul nokta. Batch ve görsel boyutu burada
# yok: biri ekran kartına, öteki nesnenin karedeki büyüklüğüne bağlı.
HAZIR_AYARLAR = {
    "hizli": {"ad": "Hızlı deneme", "boy": "n", "epochs": 30, "patience": 10},
    "dengeli": {"ad": "Dengeli (önerilen)", "boy": "s", "epochs": 100, "patience": 30},
    "en_iyi": {"ad": "En yüksek doğruluk", "boy": "m", "epochs": 300, "patience": 60},
}

# Veri çeşitlendirme: yalnızca yanlış seçimi modeli bozan ayar soruluyor.
# Aynalama, yazıyı ya da sağ/sol ayrımı olan nesneyi yanlış öğretir.
CESITLENDIRME = {
    "standart": ("Standart", {}),
    "yon_onemli": ("Yön önemli: aynalama yok", {"fliplr": 0.0}),
    "tepeden": ("Tepeden: dikey de çevir", {"flipud": 0.5}),
}

GOREVLER = {
    "detect": "nesne tespiti", "segment": "segmentasyon",
    "classify": "sınıflandırma", "pose": "poz", "obb": "yönlü kutu",
}


def addan_gorev(model_adi: str) -> str:
    """'yolo11n-seg.pt' → 'segment'. Ek yoksa 'detect'."""
    g = os.path.basename(model_adi).lower()
    for ek, gorev in (("-cls", "classify"), ("-seg", "segment"),
                      ("-pose", "pose"), ("-obb", "obb")):
        if ek in g:
            return gorev
    return "detect"


def skor_sutunlari(anahtarlar) -> tuple:
    """Ölçüm adlarından (ana skor, ikinci skor) anahtarlarını seç.

    Segmentasyon ve pozda kutunun yanında asıl işin skoru da gelir (M, P);
    ana skor odur. Bulunamayan None olur.
    """
    adlar = list(anahtarlar)

    def bul(*parcalar):
        return next((a for a in adlar if all(p in a for p in parcalar)), None)

    if bul("accuracy_top1"):
        return bul("accuracy_top1"), bul("accuracy_top5")
    for ek in ("(M)", "(P)", "(B)", ""):
        ana = bul("mAP50-95" + ek)
        if ana:
            return ana, bul("mAP50" + ek if ek else "mAP50(")
    return None, bul("mAP50")


def skor_adlari(gorev: str) -> tuple:
    if gorev == "classify":
        return "doğruluk (ilk 1)", "doğruluk (ilk 5)"
    return "mAP50-95", "mAP50"


def hata_acikla(metin: str) -> str:
    """Eğitim hatasının sade açıklaması ve çözümü; tanınmıyorsa ''."""
    m = metin.lower()
    tablo = (
        (("out of memory",),
         "Ekran kartının belleği yetmedi. Batch'i yarıya indir; yine olmazsa görsel "
         "boyutunu düşür ya da daha küçük model seç (n ya da s)."),
        (("no space left",),
         "Disk doldu. Yer aç ya da çıktı klasörünü başka bir diske al."),
        (("no kernel image", "not compatible with the current pytorch"),
         "Kurulu PyTorch bu ekran kartını tanımıyor. Sistem Denetimi sayfası "
         "gereken kurulum komutunu gösterir."),
        (("invalid cuda", "cuda is not available", "no cuda gpus",
          "torch not compiled with cuda"),
         "PyTorch ekran kartını göremiyor. Cihazı CPU yap ya da Sistem Denetimi "
         "sayfasındaki kurulum komutunu uygula."),
        (("shared memory", "bus error", "dataloader worker",
          "connectionreseterror", "brokenpipeerror", "eoferror"),
         "Veri yükleyici süreçleri çöktü. 'Yükleyici süreci' değerini 0 yap."),
        (("urlopen", "download failure", "connectionerror", "connection error",
          "connection refused", "max retries", "name resolution",
          "getaddrinfo", "curl return"),
         "Hazır ağırlık indirilemedi. İnternet yoksa ağırlığı başka bir "
         "bilgisayardan indirip 'Kendi modelimden devam et' ile seç."),
        (("permission denied", "permissionerror"),
         "Klasöre yazma izni yok. Başka bir çıktı klasörü seç."),
        (("nothing to resume", "training to", "is finished"),
         "Bu eğitim zaten tamamlanmış. 'Yarım kalan eğitimi sürdür' kutusunu kapat."),
    )
    for izler, aciklama in tablo:
        if any(iz in m for iz in izler):
            return aciklama
    return ""
