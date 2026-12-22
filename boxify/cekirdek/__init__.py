# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Boxify çekirdeği — arayüzden ve donanımdan bağımsız sözleşmeler.

Buraya yalnızca standart kütüphane, numpy ve PyYAML girer; PyQt5, OpenCV,
ultralytics, torch, tensorrt ya da kamera SDK'sı **import edilmez** (kuralı
`testler/test_mimari.py` denetler). Böylece kurallar ekransız ve donanımsız
sınanabiliyor, yeni bir kaynak/motor eklemek de mevcut kodu değiştirmiyor.

    tipler     katmanlar arasında gezen veri (Kare, Tespit, KaynakBilgi)
    portlar    dış dünyadan beklenen sözleşmeler (kaynak, motor, takipçi)
    dosya      görsel ↔ etiket eşlemesi, çakışmayan çıktı adları
    etiket     YOLO .txt okuma, denetleme, yazma
    veri_yaml  data.yaml ve sınıf adları
    on_denetim     veri eğitime hazır mı
    egitim_plani   hazır ayarlar, skor okuma, hatayı açıklama
    bolme      sızıntısız train/val/test dağıtımı
    roi        ilgi alanı süzgeci
    geometri   kutu örtüşmesi ve eşleştirme
    metin      süre, boyut ve çubuk biçimleri

Portların karşılıkları `boxify/adaptorler/` altında. Bütün resim:
`docs/MIMARI.md`.
"""

from .tipler import Kare, Tespit, KaynakBilgi
from .portlar import KareKaynagi, CikarimMotoru, Takipci

__all__ = ["Kare", "Tespit", "KaynakBilgi", "KareKaynagi", "CikarimMotoru",
           "Takipci"]
