# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Arayüz bakışta anlaşılıyor mu — görünen her denetim işini gösteriyor mu.

Temada liste oku unutulduğu için açılır listeler düz yazı alanı gibi duruyor,
içindeki 60 model "yok" sanılıyordu. Çalışma testleri bunu göremez: liste dolu,
kod doğru, ama kullanıcı ulaşamıyor.

    python testler/test_arayuz.py
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import yolu_kur, gecici_ayar, bekle, Rapor   # noqa: E402

yolu_kur(sahte_ultralytics=True)

TURKCE = re.compile("[çğışöüÇĞİŞÖÜ]")


def tema_testi(r):
    from boxify import tema
    from PyQt5.QtGui import QPixmap
    for ad, stil in (("açık", tema.STYLE), ("koyu", tema.STYLE_KOYU)):
        yollar = re.findall(r'url\("([^"]+)"\)', stil)
        r.kontrol(len(yollar) >= 4 and all(not QPixmap(y).isNull() for y in yollar),
                  f"{ad} temada ok ve onay işareti görselleri yükleniyor", str(yollar))


def isaret_testi(r, app):
    """Seçili olmayan kutu ve yuvarlak da çerçevesiyle görünüyor."""
    from PyQt5.QtWidgets import QCheckBox, QRadioButton
    for sinif in (QCheckBox, QRadioButton):
        w = sinif("")
        w.resize(24, 24)
        w.show()
        app.processEvents()
        im = w.grab().toImage()
        renkler = {im.pixel(x, y) for x in range(im.width()) for y in range(im.height())}
        r.kontrol(len(renkler) > 2, f"boş {sinif.__name__} görünüyor", str(len(renkler)))
        w.close()


def liste_testi(r, app):
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    from boxify.araclar.ortak.model_secici import ModelSecici
    s = ModelSecici()
    s.resize(340, 32)
    s.show()
    i = s.aile_combo.findData("yolo26")
    s.aile_combo.setCurrentIndex(i)
    n = s.surum_combo.count()
    r.kontrol(f"({n} model)" in s.aile_combo.itemText(i),
              "ailede yazan sayı, yandaki listedeki model sayısı",
              s.aile_combo.itemText(i))
    app.processEvents()
    QTest.mouseClick(s.surum_combo.lineEdit(), Qt.LeftButton)
    app.processEvents()
    gorunum = s.surum_combo.view()
    r.kontrol(gorunum.isVisible(), "yazılabilir listede metne tıklayınca liste açılıyor")
    r.kontrol(gorunum.width() >= gorunum.sizeHintForColumn(0),
              "açılan listede uzun model adı kesilmiyor")
    s.surum_combo.hidePopup()
    s.surum_combo.setCurrentIndex(3)
    r.kontrol(s.model_adi() == s.surum_combo.itemData(3), "listeden seçilen model alınıyor")
    s.close()


def sigma_testi(r, app):
    """Hiçbir düğmenin yazısı kesik değil, hiçbir panel yana kaymıyor."""
    from PyQt5.QtWidgets import QPushButton
    from boxify.ana_pencere import AnaPencere
    from boxify.araclar import ARACLAR
    w = AnaPencere()
    w.resize(1300, 800)
    w.show()
    for arac in ARACLAR:
        w.arac_ac(arac["anahtar"])
        bekle(app, 30, lambda: w._arac_sayfalari.get(arac["anahtar"]) is not None)
        app.processEvents()
        p = w._arac_sayfalari[arac["anahtar"]]
        kesik = [b.text() for b in p.findChildren(QPushButton)
                 if b.isVisible() and b.width() < b.sizeHint().width()]
        r.kontrol(not kesik, f"{arac['ad']}: düğme yazıları tam", str(kesik))
    w.close()


def ingilizce_testi(r, app):
    """İpuçları ve listeler dahil, İngilizcede Türkçe metin kalmıyor."""
    from boxify import dil
    dil._dil = "en"
    dil.yamalari_kur()
    import importlib
    from PyQt5.QtWidgets import QComboBox, QWidget
    from boxify.araclar import ARACLAR
    for arac in ARACLAR:
        w = importlib.import_module(arac["modul"]).MainWindow()
        kalan = set()
        for c in w.findChildren(QWidget):
            metinler = [getattr(c, g)() for g in ("text", "title", "toolTip", "placeholderText")
                        if callable(getattr(c, g, None))]
            if isinstance(c, QComboBox):
                metinler += [c.itemText(i) for i in range(c.count())]
            kalan |= {m[:60] for m in metinler if isinstance(m, str) and TURKCE.search(m)}
        r.kontrol(not kalan, f"{arac['ad']}: İngilizcesi eksiksiz", str(sorted(kalan)))
        w.close()


def main() -> int:
    from PyQt5.QtWidgets import QApplication
    r = Rapor("Arayüz")
    app = QApplication.instance() or QApplication([])
    from boxify import tema
    app.setStyleSheet(tema.STYLE)
    _dosya, geri_al = gecici_ayar()
    try:
        tema_testi(r)
        isaret_testi(r, app)
        liste_testi(r, app)
        sigma_testi(r, app)
        ingilizce_testi(r, app)      # en sonda: dil yaması geri alınmıyor
    finally:
        geri_al()
    return r.bitir()


if __name__ == "__main__":
    sys.exit(main())
