# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Kutu geometrisi — örtüşme ve eşleştirme.

Kutular burada hep (x1, y1, x2, y2) biçiminde; piksel ya da normalize olması
fark etmez, yeter ki karşılaştırılan ikisi aynı birimde olsun.
"""


def iou(a, b) -> float:
    """İki kutunun örtüşme oranı (0-1)."""
    kw = min(a[2], b[2]) - max(a[0], b[0])
    kh = min(a[3], b[3]) - max(a[1], b[1])
    if kw <= 0 or kh <= 0:
        return 0.0
    kesisim = kw * kh
    birlesim = ((a[2] - a[0]) * (a[3] - a[1])
                + (b[2] - b[0]) * (b[3] - b[1]) - kesisim)
    return kesisim / birlesim if birlesim > 0 else 0.0


def yolo_xyxy(kutu, genislik: float, yukseklik: float):
    """(sınıf, cx, cy, w, h) normalize → (x1, y1, x2, y2) piksel."""
    _s, x, y, w, h = kutu
    return ((x - w / 2) * genislik, (y - h / 2) * yukseklik,
            (x + w / 2) * genislik, (y + h / 2) * yukseklik)


def eslestir(gercek: list, tahmin: list, esik: float):
    """Tahminleri gerçek kutularla eşleştir; sınıf farkını ayrıca bildir.

    gercek : [(sınıf, x1, y1, x2, y2)]
    tahmin : [(sınıf, güven, x1, y1, x2, y2)], güvene göre azalan sıralı

    Eşleştirme bilerek sınıfa bakmaz: "kamyonu tır sandı" ile "hiç görmedi"
    farklı hatalardır ve farklı çözülür.

    → ([("tp" | "conf" | "fp", gerçek_indeksi | None, iou)], [kaçırılan indeks])
    """
    kullanilan, sonuc = set(), []
    for t in tahmin:
        en_i, en_v = -1, 0.0
        for i, g in enumerate(gercek):
            if i in kullanilan:
                continue
            v = iou(t[2:], g[1:])
            if v > en_v:
                en_i, en_v = i, v
        if en_i >= 0 and en_v >= esik:
            kullanilan.add(en_i)
            sonuc.append(("tp" if gercek[en_i][0] == t[0] else "conf", en_i, en_v))
        else:
            sonuc.append(("fp", None, en_v))
    return sonuc, [i for i in range(len(gercek)) if i not in kullanilan]
