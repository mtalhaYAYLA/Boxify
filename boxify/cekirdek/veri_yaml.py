# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""data.yaml ve sınıf adları — okuma ve yazmanın tek yeri.

Dosya elle birleştirilmez, PyYAML ile yazılır: `a: b`, `# no` ya da `no` gibi
bir sınıf adı elle yazılınca dosya bozuluyor ya da ad başka bir şeye
dönüşüyordu (`no` → False).
"""

import os
import re

import yaml

from .dosya import gorselleri_listele, guvenli_yaz

SINIF_DOSYALARI = ("classes.txt", "obj.names", "_darknet.labels")


def oku(yol: str) -> dict:
    """data.yaml → sözlük. Okunamazsa boş sözlük."""
    try:
        with open(yol, encoding="utf-8") as f:
            veri = yaml.safe_load(f)
        return veri if isinstance(veri, dict) else {}
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return {}


def adlar_sozluk(adlar) -> dict:
    """`names` alanı liste de sözlük de olabilir → {id: ad}"""
    try:
        if isinstance(adlar, dict):
            return {int(k): str(adlar[k]) for k in sorted(adlar, key=int)}
        if isinstance(adlar, (list, tuple)):
            return {i: str(a) for i, a in enumerate(adlar)}
    except (TypeError, ValueError):
        pass
    return {}


def siniflar(yol: str) -> dict:
    """data.yaml'daki sınıf adları → {id: ad}"""
    try:
        with open(yol, encoding="utf-8") as f:
            metin = f.read()
    except (OSError, UnicodeDecodeError):
        return {}
    try:
        # BaseLoader her değeri metin olarak verir; `no`, `1.0` ad olarak kalır
        veri = yaml.load(metin, Loader=yaml.BaseLoader)
        if isinstance(veri, dict):
            return adlar_sozluk(veri.get("names"))
    except yaml.YAMLError:
        pass
    return _satir_satir(metin)


def _yol_listesi(deger) -> list:
    return [str(d) for d in deger] if isinstance(deger, (list, tuple)) else [str(deger)]


def kok(yol: str) -> str:
    """Veri setinin kökü. Klasör taşınmışsa data.yaml'ın şimdiki yeri.

    `path` alanı mutlak yazılır; set başka bilgisayara ya da diske kopyalanınca
    eski yeri göstermeye devam eder.
    """
    cfg = oku(yol)
    burasi = os.path.dirname(os.path.abspath(yol))
    yazili = os.path.normpath(os.path.join(burasi, str(cfg.get("path") or ".")))
    if os.path.isdir(yazili):
        return yazili
    train = _yol_listesi(cfg.get("train") or "")[0]
    return burasi if train and os.path.exists(os.path.join(burasi, train)) else yazili


def bolum_gorselleri(yol: str, bolum: str) -> list:
    """train/val/test bölümünün görselleri. Alan klasör, .txt ya da liste olabilir."""
    deger = oku(yol).get(bolum)
    if not deger:
        return []
    taban, cikan = kok(yol), []
    for d in _yol_listesi(deger):
        p = os.path.join(taban, d)
        if os.path.isdir(p):
            cikan += gorselleri_listele(p)
        elif os.path.isfile(p):
            ust = os.path.dirname(p)
            with open(p, encoding="utf-8") as f:
                cikan += [os.path.normpath(os.path.join(ust, s)) if s.startswith("./")
                          else s for s in map(str.strip, f) if s]
    return cikan


def egitime_hazirla(yol: str, hedef: str) -> str:
    """Eğitimin kullanacağı data.yaml. Kökü doğruysa dosyanın kendisi.

    ultralytics göreli `path`'i kendi veri klasörüne göre çözer, taşınmış setin
    eski yerini de arar. İkisinde de `hedef`e kökü düzeltilmiş kopya yazılır;
    kullanıcının dosyasına dokunulmaz.
    """
    cfg = oku(yol)
    if cfg.get("path") and os.path.normpath(str(cfg["path"])) == kok(yol):
        return yol
    cfg["path"], cfg["names"] = kok(yol), siniflar(yol)
    guvenli_yaz(hedef, yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False))
    return hedef


def _satir_satir(metin: str) -> dict:
    """Bozuk YAML için yedek. 5.0 ve öncesi, içinde `: ` geçen sınıf adında
    geçersiz dosya yazıyordu; o dosyalar hâlâ açılabilsin."""
    adlar, blokta = {}, False
    for satir in metin.splitlines():
        if not blokta:
            blokta = bool(re.match(r"^names:\s*$", satir))
            continue
        if not satir.startswith((" ", "\t", "-")):
            break
        m = re.match(r"^\s*(?:(\d+)\s*:|-)\s*(.+?)\s*$", satir)
        if m:
            adlar[int(m.group(1)) if m.group(1) else len(adlar)] = \
                m.group(2).strip("'\"")
    return adlar


def sinif_dosyasi_oku(yol: str) -> dict:
    """classes.txt (her satır bir sınıf) → {id: ad}"""
    try:
        with open(yol, encoding="utf-8") as f:
            return dict(enumerate(ln.strip() for ln in f if ln.strip()))
    except (OSError, UnicodeDecodeError):
        return {}


def siniflari_bul(*klasorler, ust_seviye: int = 1) -> dict:
    """Klasörlerde ve `ust_seviye` kadar üstlerinde sınıf adlarını ara."""
    for klasor in klasorler:
        if not klasor or not os.path.isdir(klasor):
            continue
        d = os.path.normpath(klasor)
        for _ in range(ust_seviye + 1):
            for ad in ("data.yaml", "data.yml"):
                bulunan = siniflar(os.path.join(d, ad))
                if bulunan:
                    return bulunan
            for ad in SINIF_DOSYALARI:
                bulunan = sinif_dosyasi_oku(os.path.join(d, ad))
                if bulunan:
                    return bulunan
            ust = os.path.dirname(d)
            if ust == d:
                break
            d = ust
    return {}


def yaz(yol: str, adlar, train="images", val="images", test=None,
        kok: str = None, sinif_dosyasi: bool = False) -> str:
    """data.yaml yaz; `sinif_dosyasi` verilirse yanına classes.txt da konur.

    adlar: {id: ad} ya da ad listesi. kok verilmezse yaml'ın klasörü.
    """
    adlar = adlar_sozluk(adlar)
    veri = {"path": os.path.abspath(kok or os.path.dirname(os.path.abspath(yol))),
            "train": train, "val": val}
    if test:
        veri["test"] = test
    veri["nc"] = len(adlar)
    veri["names"] = adlar
    guvenli_yaz(yol, yaml.safe_dump(veri, allow_unicode=True, sort_keys=False,
                                    default_flow_style=False, width=1000))
    if sinif_dosyasi:
        guvenli_yaz(os.path.join(os.path.dirname(yol), "classes.txt"),
                    "".join(f"{adlar[i]}\n" for i in sorted(adlar)))
    return yol
