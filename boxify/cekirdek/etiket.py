# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""YOLO etiket dosyası (.txt) — okuma, denetleme ve yazmanın tek yeri.

Bir satır üç biçimde olabilir:

    sınıf cx cy w h                 kutu
    sınıf cx cy w h güven           kutu + güven (model çıktısı)
    sınıf x1 y1 x2 y2 x3 y3 …       poligon (segmentasyon)

Hepsi 0-1 arasında, görsel boyutuna göre normalize.
"""

import math
from dataclasses import dataclass
from typing import Optional

from .dosya import guvenli_yaz


@dataclass
class Satir:
    """Dosyadaki tek satır. `hata` doluysa kutusu kullanılamaz."""
    ham: str
    no: int = 0
    sinif: int = -1
    kutu: Optional[tuple] = None      # (cx, cy, w, h); poligonda saran kutu
    guven: Optional[float] = None
    poligon: bool = False
    hata: str = ""

    @property
    def koordinat_metni(self) -> str:
        """Kutunun dosyadaki dört sayısı, yazıldığı gibi."""
        return " ".join(self.ham.split()[1:5])


def satir_coz(ham: str, no: int = 0) -> Satir:
    s = Satir(ham=ham.strip(), no=no)
    p = s.ham.split()
    if len(p) < 5 or (len(p) > 6 and len(p) % 2 == 0):
        s.hata = f"{len(p)} kolon (5 olmalı, güvenle 6)"
        return s
    try:
        sayilar = [float(v) for v in p]
    except ValueError:
        s.hata = "sayıya çevrilemedi"
        return s
    if not all(math.isfinite(v) for v in sayilar):
        s.hata = "sayıya çevrilemedi"
        return s
    if sayilar[0] < 0 or sayilar[0] != int(sayilar[0]):
        s.hata = f"geçersiz sınıf id ({p[0]})"
        return s
    s.sinif = int(sayilar[0])
    if len(p) > 6:
        xs, ys = sayilar[1::2], sayilar[2::2]
        s.poligon = True
        s.kutu = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
                  max(xs) - min(xs), max(ys) - min(ys))
    else:
        s.kutu = tuple(sayilar[1:5])
        s.guven = sayilar[5] if len(p) == 6 else None
    return s


def oku(yol: str) -> list:
    """Dosyanın dolu satırları → [Satir]. Dosya yoksa boş liste."""
    if not yol:
        return []
    try:
        with open(yol, encoding="utf-8", errors="replace") as f:
            return [satir_coz(ln, i) for i, ln in enumerate(f, 1) if ln.strip()]
    except FileNotFoundError:
        return []


def kutular(yol: str) -> list:
    """Kullanılabilir kutular → [(sınıf, cx, cy, w, h)]. Bozuk satır atlanır."""
    try:
        satirlar = oku(yol)
    except OSError:
        return []
    return [(s.sinif, *s.kutu) for s in satirlar
            if not s.hata and s.kutu[2] > 0 and s.kutu[3] > 0]


def denetle(yol: str, sinif_sayisi: int = 0, en_az_alan: float = 0.0):
    """Dosyayı oku ve sorunlarını say. → (kutular, hatalar, uyarılar)"""
    try:
        satirlar = oku(yol)
    except OSError as e:
        return [], [f"dosya okunamadı: {e}"], []

    cikan, hatalar, uyarilar, gorulen = [], [], [], set()
    for s in satirlar:
        on = f"satır {s.no}: "
        if s.hata:
            hatalar.append(on + s.hata)
            continue
        if s.guven is not None:
            uyarilar.append(on + "6. kolon (güven) var — eğitim bunu beklemez")
        if s.poligon:
            uyarilar.append(on + "poligon (segmentasyon) — kutu olarak sayıldı")
        if sinif_sayisi and s.sinif >= sinif_sayisi:
            hatalar.append(on + f"sınıf id {s.sinif}, sınıf sayısı {sinif_sayisi}")
        x, y, w, h = s.kutu
        if not all(-1e-6 <= v <= 1 + 1e-6 for v in s.kutu):
            hatalar.append(on + "koordinat 0-1 dışında")
            continue
        if w <= 0 or h <= 0:
            hatalar.append(on + "sıfır/negatif kutu boyutu")
            continue
        if min(x - w / 2, y - h / 2) < -1e-3 or max(x + w / 2, y + h / 2) > 1 + 1e-3:
            uyarilar.append(on + "kutu görsel kenarından taşıyor")
        if w * h < en_az_alan:
            uyarilar.append(on + f"çok küçük kutu (alan %{w * h * 100:.3f})")
        anahtar = (s.sinif, *(round(v, 5) for v in s.kutu))
        if anahtar in gorulen:
            uyarilar.append(on + "aynı kutu tekrar ediyor")
        gorulen.add(anahtar)
        cikan.append((s.sinif, x, y, w, h))
    return cikan, hatalar, uyarilar


def sinif_degistir(satir: Satir, yeni_sinif: int) -> str:
    """Satırı başka sınıf numarasıyla yeniden yaz; koordinatlara dokunulmaz."""
    return " ".join([str(yeni_sinif)] + satir.ham.split()[1:])


def satir_yaz(sinif: int, cx, cy, w, h, guven=None) -> str:
    s = f"{int(sinif)} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}"
    return s if guven is None else f"{s} {guven:.4f}"


def yaz(yol: str, satirlar: list):
    """Satırları dosyaya yaz. Boş liste boş dosya üretir: 'nesne yok' demektir."""
    guvenli_yaz(yol, "".join(s + "\n" for s in satirlar))
