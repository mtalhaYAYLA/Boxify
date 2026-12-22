# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Adaptörler — çekirdekteki portların somut karşılıkları.

Her adaptör kendi ağır bağımlılığını **kendi içinde, geç** import eder:
tensorrt kurulu olmayan bir makinede Boxify'ın açılmaması ya da Hikvision
SDK'sı yokken kamera listesinin patlaması kabul edilemez. Kurulu olmayan
adaptör "yok" der, uygulama çalışmaya devam eder.

    kaynak         klasör, video, USB/RTSP kamera, Hikrobot   → KareKaynagi
    cikarim        ultralytics, ham TensorRT (deneysel)       → CikarimMotoru
    takip_akis     optik akış                                 → Takipci
    takip_sam      SAM 2                                      → Takipci
    gorsel         görsel dosyası okuma/yazma, kutu çizimi
    mlflow_kayit   ölçümleri MLflow'a yazma
    ffmpeg         ffmpeg var mı, nasıl kurulur
    dayaniklilik   uzun koşuda bellek ve sıcaklık

Buradan arayüz (PyQt5, `araclar`) import edilmez.
"""

from .kaynak import kaynak_ac, kaynak_turleri, ADRES_YARDIMI
from .cikarim import motor_ac, yolo_ac

__all__ = ["kaynak_ac", "kaynak_turleri", "ADRES_YARDIMI", "motor_ac", "yolo_ac"]
