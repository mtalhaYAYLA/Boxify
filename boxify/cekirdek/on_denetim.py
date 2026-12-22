# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Eğitimden önce veri denetimi: saatler süren koşu boşa gitmesin.

ultralytics bozuk etiketi ve modelde olmayan sınıfı hata vermeden atlar:
eğitim tamamlanır, model kötü çıkar, nedeni günlükte kaybolur. Buradaki
`hatalar` eğitimi durdurmalı, `uyarilar` kullanıcıya sorulmalı.
"""

import os

from . import etiket, veri_yaml
from .dosya import egitim_etiketi, gorselleri_listele

AZ_KUTU = 20            # bundan az örnekli sınıf güvenilir öğrenilmez
VAL_KLASORLERI = ("val", "validation", "valid")


# ── sınıflandırma klasörü ───────────────────────────────────────────────────

def _alt_klasorler(d: str) -> list:
    if not os.path.isdir(d):
        return []
    return sorted(a for a in os.listdir(d)
                  if os.path.isdir(os.path.join(d, a)) and not a.startswith("."))


def siniflandirma_duzeni(klasor: str) -> str:
    """'bolunmus' (train/ var) · 'duz' (her sınıf bir klasör) · '' (tanınmadı)"""
    if _alt_klasorler(os.path.join(klasor, "train")):
        return "bolunmus"
    dolu = [a for a in _alt_klasorler(klasor)
            if gorselleri_listele(os.path.join(klasor, a), sinir=1)]
    return "duz" if len(dolu) >= 2 else ""


def siniflandirma_bolumu(klasor: str, bolum: str) -> dict:
    """{sınıf: [görsel yolu]} — `val` için ultralytics'in kabul ettiği adlar."""
    for ad in (VAL_KLASORLERI if bolum == "val" else (bolum,)):
        kok = os.path.join(klasor, ad)
        if os.path.isdir(kok):
            return {s: gorselleri_listele(os.path.join(kok, s))
                    for s in _alt_klasorler(kok)}
    return {}


def _siniflandirma(klasor: str, sonuc: dict):
    hata, uyari = sonuc["hatalar"].append, sonuc["uyarilar"].append
    if siniflandirma_duzeni(klasor) != "bolunmus":
        hata("Sınıflandırma klasöründe train/ ve val/ olmalı; ikisinin içinde de "
             "her sınıf için bir klasör.")
        return
    train, val = (siniflandirma_bolumu(klasor, b) for b in ("train", "val"))
    sonuc["train"] = sum(map(len, train.values()))
    sonuc["val"] = sum(map(len, val.values()))
    sonuc["sinif_kutu"] = {s: len(g) for s, g in train.items()}
    if len(train) < 2:
        hata("Sınıflandırma için en az iki sınıf klasörü gerekir.")
    if not sonuc["val"]:
        hata("Doğrulama bölümü (val) boş; skor ölçülemez.")
    # Sınıf numarası klasör sırasından gelir: eksik klasör numaraları kaydırır
    if val and sorted(val) != sorted(train):
        hata("train ve val aynı sınıf klasörlerini içermeli. Farklı olanlar: "
             + ", ".join(sorted(set(train) ^ set(val))))
    bos = [s for s, g in train.items() if not g]
    if bos:
        hata("Eğitim görseli olmayan sınıf: " + ", ".join(bos))
    _az_ornek(sonuc, uyari, "görsel")


def _az_ornek(sonuc: dict, uyari, birim: str):
    az = {s: n for s, n in sonuc["sinif_kutu"].items() if 0 < n < AZ_KUTU}
    if az:
        uyari(f"Çok az örnekli sınıf (en az {AZ_KUTU} {birim} önerilir): "
              + ", ".join(f"{s} ({n})" for s, n in sorted(az.items(), key=lambda x: x[1])))


# ── data.yaml ───────────────────────────────────────────────────────────────

def _etiketleri_oku(gorseller: list, nc: int, gorev: str, iptal, ilerleme):
    s = {"etiketsiz": 0, "bos": 0, "bozuk": 0, "tasan": {}, "kutu": {},
         "poligon": 0, "duz_kutu": 0, "yok": 0}
    for i, g in enumerate(gorseller):
        if iptal():
            return s
        if i % 200 == 0:
            ilerleme(i, len(gorseller))
        if not os.path.exists(g):
            s["yok"] += 1
            continue
        yol = egitim_etiketi(g)
        if not os.path.exists(yol):
            s["etiketsiz"] += 1
            continue
        try:
            satirlar = etiket.oku(yol)
        except OSError:
            s["bozuk"] += 1
            continue
        s["bos"] += not satirlar
        for satir in satirlar:
            # Poz satırında kutudan sonra anahtar noktalar gelir; kutu
            # biçimiyle ölçülemez, yalnız sınıf numarasına bakılır.
            if gorev == "pose":
                try:
                    no = int(float(satir.ham.split()[0]))
                except ValueError:
                    s["bozuk"] += 1
                    continue
            elif satir.hata or not all(-1e-6 <= v <= 1 + 1e-6 for v in satir.kutu):
                s["bozuk"] += 1
                continue
            else:
                no = satir.sinif
                s["poligon" if satir.poligon else "duz_kutu"] += 1
            if no >= nc:
                s["tasan"][no] = s["tasan"].get(no, 0) + 1
            else:
                s["kutu"][no] = s["kutu"].get(no, 0) + 1
    return s


def _tespit(yol: str, gorev: str, sonuc: dict, iptal, ilerleme):
    hata, uyari = sonuc["hatalar"].append, sonuc["uyarilar"].append
    cfg = veri_yaml.oku(yol)
    adlar = veri_yaml.siniflar(yol)
    if not cfg:
        hata("data.yaml okunamadı ya da boş.")
        return
    if not adlar:
        hata("data.yaml içinde sınıf adı (names) yok.")
        return
    nc = max(adlar) + 1
    if gorev == "pose" and not cfg.get("kpt_shape"):
        hata("Poz modeli için data.yaml içinde kpt_shape alanı gerekir.")

    bolum = {b: veri_yaml.bolum_gorselleri(yol, b) for b in ("train", "val")}
    sonuc["train"], sonuc["val"] = len(bolum["train"]), len(bolum["val"])
    if not bolum["train"]:
        hata("Eğitim bölümünde (train) görsel bulunamadı. Klasör taşındıysa "
             "data.yaml'ı yeni yerinden seç.")
        return
    if not bolum["val"]:
        hata("Doğrulama bölümünde (val) görsel bulunamadı; skor ölçülemez.")

    t = _etiketleri_oku(bolum["train"], nc, gorev, iptal, ilerleme)
    v = _etiketleri_oku(bolum["val"], nc, gorev, iptal, ilerleme)
    if iptal():
        return
    sonuc["sinif_kutu"] = {adlar[i]: t["kutu"].get(i, 0) for i in sorted(adlar)}

    for ad, s in (("train", t), ("val", v)):
        toplam = len(bolum[ad])
        if s["yok"]:
            hata(f"{ad} listesindeki {s['yok']} görsel diskte yok "
                 f"(toplam {toplam}). Veri taşındıysa yeniden böl.")
        if s["tasan"]:
            hata(f"{ad} etiketlerinde data.yaml'da olmayan sınıf numarası var: "
                 + ", ".join(f"{no} ({n} kutu)" for no, n in sorted(s["tasan"].items()))
                 + f". Sınıf sayısı {nc}.")
        if s["bozuk"]:
            uyari(f"{ad}: {s['bozuk']} bozuk etiket satırı var. ultralytics bozuk "
                  "satırı olan görseli bütünüyle atlar; Veri Denetçi yerini gösterir.")
        etiketli = toplam - s["yok"]
        if etiketli and s["etiketsiz"] > etiketli * 0.2:
            uyari(f"{ad}: {s['etiketsiz']}/{toplam} görselin etiket dosyası yok. "
                  "İçinde nesne varsa model o nesneyi görmezden gelmeyi öğrenir.")
    if not t["kutu"] and not t["tasan"]:
        hata("Eğitim görsellerinin hiçbirinde etiket bulunamadı. Etiketler, "
             "images/ klasörünün yanındaki labels/ içinde olmalı.")
        return

    if gorev == "segment":
        if not t["poligon"]:
            hata("Segmentasyon modeli seçildi ama etiketler düz kutu. Tespit modeli "
                 "seç (adında -seg olmayan) ya da poligon etiketi hazırla.")
        elif t["duz_kutu"]:
            uyari(f"Etiketlerde poligonla düz kutu karışık ({t['duz_kutu']} düz kutu); "
                  "segmentasyon eğitimi poligonları yok sayabilir.")
    if gorev == "obb" and not t["poligon"]:
        hata("Yönlü kutu modeli seçildi ama etiketler düz kutu. Dört köşeli etiket "
             "gerekir ya da adında -obb olmayan bir model seç.")

    bos_sinif = [adlar[i] for i in sorted(adlar) if not t["kutu"].get(i)]
    if bos_sinif:
        uyari("Eğitimde hiç örneği olmayan sınıf: " + ", ".join(bos_sinif))
    olculmeyen = [adlar[i] for i in sorted(adlar)
                  if t["kutu"].get(i) and not v["kutu"].get(i)]
    if olculmeyen and bolum["val"]:
        uyari("Doğrulamada örneği olmayan sınıf (skoru ölçülemez): "
              + ", ".join(olculmeyen))
    _az_ornek(sonuc, uyari, "kutu")


def denetle(yol: str, gorev: str = "detect", iptal=None, ilerleme=None) -> dict:
    """data.yaml ya da sınıflandırma klasörü eğitime hazır mı?

    → {"hatalar": [...], "uyarilar": [...], "train": n, "val": n,
       "sinif_kutu": {ad: eğitimdeki örnek sayısı}}
    """
    sonuc = {"hatalar": [], "uyarilar": [], "train": 0, "val": 0, "sinif_kutu": {}}
    klasor = os.path.isdir(yol)
    if klasor != (gorev == "classify"):
        sonuc["hatalar"].append(
            "Sınıflandırma klasörü seçildi; başlangıç ağırlığı da -cls olmalı "
            "(ör. yolo11n-cls.pt)." if klasor else
            "Sınıflandırma modeli data.yaml ile değil, sınıf klasörleriyle eğitilir. "
            "'Klasör…' düğmesiyle klasörü seç ya da tespit modeli kullan.")
    elif klasor:
        _siniflandirma(yol, sonuc)
    else:
        _tespit(yol, gorev, sonuc, iptal or (lambda: False),
                ilerleme or (lambda a, b: None))
    return sonuc
