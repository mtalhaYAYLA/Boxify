# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Görsel dosyaları — okuma, yazma, boyut, parmak izi ve kutu çizimi.

`cv2.imread` / `cv2.imwrite` burada bilerek kullanılmıyor: Windows'ta yolunda
Türkçe karakter olan dosyada hata vermeden `None` / `False` dönüyorlar. Dosya
numpy ile okunup bellekten çözülüyor.

Telefon fotoğrafındaki EXIF dönüşü **uygulanır**, çünkü ultralytics de eğitimde
ve çıkarımda uyguluyor. Etiket hangi yöne göre çizildiyse eğitim de görseli o
yönde görmeli; Qt tarafının karşılığı `araclar/ortak/gorsel_qt.py`.
"""

import os

import numpy as np


def _coz(yol: str, bayrak_adi: str):
    import cv2
    try:
        return cv2.imdecode(np.fromfile(yol, dtype=np.uint8), getattr(cv2, bayrak_adi))
    except (OSError, cv2.error):
        return None


def oku(yol: str):
    """BGR kare; okunamazsa None."""
    return _coz(yol, "IMREAD_COLOR")


def gri_oku(yol: str):
    """Gri tonlu kare; okunamazsa None."""
    return _coz(yol, "IMREAD_GRAYSCALE")


def yaz(yol: str, goruntu) -> bool:
    """Kareyi uzantısının biçiminde yaz. Olmazsa False."""
    import cv2
    try:
        ok, tampon = cv2.imencode(os.path.splitext(yol)[1] or ".jpg", goruntu)
        if ok:
            tampon.tofile(yol)
        return bool(ok)
    except (OSError, cv2.error):
        return False


def boyut(yol: str):
    """(genişlik, yükseklik) — okunamazsa (0, 0)."""
    im = oku(yol)
    return (0, 0) if im is None else (im.shape[1], im.shape[0])


# ── yakın-kopya parmak izi ──────────────────────────────────────────────────

def dhash64(gri) -> int:
    """8x8 fark hash'i (dHash) — yakın-kopya karşılaştırması için."""
    import cv2
    kucuk = cv2.resize(gri, (9, 8), interpolation=cv2.INTER_AREA)
    fark = (kucuk[:, 1:] > kucuk[:, :-1]).flatten().astype(np.uint8)
    return int.from_bytes(np.packbits(fark).tobytes(), "big")


def parmak_izi(yol: str):
    """Dosyanın dHash'i; okunamazsa None."""
    gri = gri_oku(yol)
    return None if gri is None else dhash64(gri)


# ── kutu çizimi ─────────────────────────────────────────────────────────────

def kutulari_ciz(goruntu, tespitler, ad: bool = True, guven: bool = True):
    """Tespitleri karenin bir kopyasına çiz.

    Çizilen, araca verilen listedir. Eskiden modelin ham sonucu çiziliyordu;
    ROI dışında kaldığı için sayılmayan kutular önizlemede görünüyordu.
    """
    def etiket(t):
        parcalar = ([t.sinif_adi or str(t.sinif)] if ad else []) \
            + ([f"{t.guven:.2f}"] if guven else [])
        return " ".join(parcalar)

    kare = np.ascontiguousarray(goruntu).copy()
    try:
        # Renkler ve yazı tipi ultralytics'inkiyle aynı kalsın; Türkçe
        # karakterli adı da o doğru yazıyor (cv2 yazamıyor).
        from ultralytics.utils.plotting import Annotator, colors
    except ImportError:
        return _sade_ciz(kare, tespitler, etiket)
    a = Annotator(kare, example="".join(t.sinif_adi for t in tespitler) or "abc")
    for t in reversed(tespitler):
        a.box_label((t.x1, t.y1, t.x2, t.y2), etiket(t), color=colors(t.sinif, True))
    return np.asarray(a.result())


_RENKLER = [(164, 109, 46), (24, 197, 245), (191, 107, 142), (143, 157, 58)]
_HARF = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _sade_ciz(kare, tespitler, etiket):
    import cv2
    for t in reversed(tespitler):
        renk = _RENKLER[t.sinif % len(_RENKLER)]
        x, y = int(t.x1), int(t.y1)
        cv2.rectangle(kare, (x, y), (int(t.x2), int(t.y2)), renk, 2)
        cv2.putText(kare, etiket(t).translate(_HARF), (x, max(12, y - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, renk, 1, cv2.LINE_AA)
    return kare
