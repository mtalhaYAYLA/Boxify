#!/usr/bin/env python
# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Boxify başlatıcı.

Kullanım (üç işletim sisteminde de aynı):
    python boxify.py
    python boxify.py --denetle     bu bilgisayar hazır mı?

Linux'ta gereken GStreamer/glib düzeltmesi PyQt yüklenmeden önce uygulanır;
macOS ve Windows'ta bu adım kendiliğinden atlanır (bkz. boxify/gstreamer_yardim.py).
Kapatmak için: VK_NO_GLIB_FIX=1 python boxify.py
"""

import os
import sys

KOK = os.path.dirname(os.path.abspath(__file__))
if KOK not in sys.path:
    sys.path.insert(0, KOK)

# PyQt/gstreamer yüklenmeden ÖNCE çalışmalı — bu yüzden import'ların başında.
# Linux dışında hiçbir şey yapmaz.
if "--surum" in sys.argv[1:]:
    from boxify import SURUM
    print(SURUM)
    sys.exit(0)
if "--denetle" in sys.argv[1:]:
    # Arayüz açılmıyorsa da çalışsın: PyQt yüklenmeden önce
    from boxify.adaptorler import sistem
    _maddeler = sistem.denetle()
    print(sistem.metin(_maddeler))
    sys.exit(any(m.durum == sistem.HATA for m in _maddeler))

from boxify import gstreamer_yardim              # noqa: E402
gstreamer_yardim.hazirla()

from PyQt5.QtWidgets import QApplication          # noqa: E402
from PyQt5.QtGui import QIcon                     # noqa: E402

from boxify import SURUM, YAZAR                   # noqa: E402
from boxify import dil                            # noqa: E402
from boxify import hata_yakala                    # noqa: E402
from boxify import tema                           # noqa: E402
from boxify import proje                          # noqa: E402

# Yamalar her pencereden önce kurulmalı; üçü de Qt API'lerini sarmalıyor:
# dil metinleri, tema stil renklerini, proje ise dosya diyaloglarının
# başlangıç klasörünü. Dil ve tema varsayılan durumda (Türkçe + açık tema)
# hiç yama kurmaz; yol hafızası her zaman etkindir.
dil.dil_yukle()
dil.yamalari_kur()
tema.tema_yukle()
tema.yamalari_kur()
proje.yukle()
proje.yamalari_kur()

from boxify.ana_pencere import AnaPencere         # noqa: E402


def main():
    app = QApplication(sys.argv)
    hata_yakala.kur()
    app.setApplicationName("Boxify")
    app.setApplicationVersion(SURUM)
    app.setOrganizationName(YAZAR)
    app.setStyleSheet(tema.stil())

    ikon = os.path.join(KOK, "ikon.png")
    if os.path.exists(ikon):
        app.setWindowIcon(QIcon(ikon))

    pencere = AnaPencere()
    pencere.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
