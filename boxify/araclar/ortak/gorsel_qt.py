# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Görseli Qt'ye, eğitimin gördüğü yönde okumak.

Telefonla çekilen fotoğrafın "yan çevir" bilgisi EXIF'te durur. Qt bunu
kendiliğinden uygulamaz (`QPixmap(yol)` fotoğrafı yan gösterir), ultralytics
ise uygular: yan duran görselin üstüne çizilen kutu eğitimde bambaşka yere
düşerdi. Ekrana görsel getiren her yer bu iki işlevi kullanmalı.
"""

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QImage, QImageReader, QPixmap


def qimage_oku(yol: str, en_buyuk: QSize = None) -> QImage:
    """Görsel; okunamazsa `isNull()`. `en_buyuk` verilirse o kutuya sığdırılır."""
    okuyucu = QImageReader(yol)
    okuyucu.setAutoTransform(True)
    okuyucu.setDecideFormatFromContent(True)
    img = okuyucu.read()
    if en_buyuk is not None and not img.isNull():
        img = img.scaled(en_buyuk, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return img


def pixmap_oku(yol: str) -> QPixmap:
    return QPixmap.fromImage(qimage_oku(yol))


def bgr_qimage(kare) -> QImage:
    """OpenCV karesi (BGR) → QImage."""
    rgb = kare[:, :, ::-1].copy()
    h, w = rgb.shape[:2]
    return QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
