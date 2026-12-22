# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Video Kırpıcı ve Kare Alıcı, gerçek ffmpeg ile.

ffmpeg sistem paketi olduğu için geliştirme makinesinde olmayabilir; o zaman
test kendini atlar. CI'da kurulu, yani her itmede gerçekten koşuyor.

    python testler/test_video.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import yolu_kur, gecici, sil, video_uret, Rapor   # noqa: E402

yolu_kur(sahte_ultralytics=True)


def main() -> int:
    from boxify.adaptorler import ffmpeg
    if ffmpeg.eksik_olanlar():
        print("ATLANDI — ffmpeg kurulu değil")
        return 0
    from PyQt5.QtWidgets import QApplication
    from boxify.adaptorler import gorsel
    from boxify.araclar.kare_alici import ExtractWorker
    from boxify.araclar.video_kirpici import ClipWorker, probe_video
    app = QApplication.instance() or QApplication([])   # noqa: F841
    r = Rapor("Video araçları (gerçek ffmpeg)")
    kok = gecici("video")
    try:
        # Boşluk ve Türkçe harf: gerçek klasör adları böyle
        d = os.path.join(kok, "Çekim günü 1")
        os.makedirs(d)
        kaynak = video_uret(os.path.join(d, "kayıt ığü.mp4"), saniye=6)
        bilgi = probe_video(kaynak)
        r.kontrol(abs(bilgi.get("duration_ms", 0) - 6000) < 100
                  and abs(bilgi.get("fps", 0) - 25) < .1, "video bilgisi okunuyor", str(bilgi))

        for hassas, ad, pay in ((True, "hassas", 80), (False, "kopya", 1500)):
            hedef, biten, hata = os.path.join(d, f"{ad}.mp4"), [], []
            w = ClipWorker(kaynak, hedef, 1000, 3000, hassas)
            w.done.connect(lambda y, ms: biten.append(ms))
            w.error.connect(hata.append)
            w.run()
            r.kontrol(biten and abs(biten[0] - 2000) <= pay and probe_video(hedef)["has_video"],
                      f"{ad} kesim: 2 saniyelik klip çıkıyor", str((biten, hata)))

        hedef, hata = os.path.join(d, "yok.mp4"), []
        w = ClipWorker(os.path.join(d, "olmayan.mp4"), hedef, 0, 1000, True)
        w.error.connect(hata.append)
        w.run()
        r.kontrol(hata and not os.path.exists(hedef),
                  "okunamayan videoda hata söyleniyor, yarım dosya kalmıyor")

        for aralik, beklenen in ((False, 12), (True, 4)):
            cikti, biten, hata = os.path.join(d, f"kareler {aralik}"), [], []
            w = ExtractWorker(kaynak, cikti, 2.0, aralik, 1000, 3000, "jpg")
            w.finished.connect(lambda _d, n: biten.append(n))
            w.error.connect(hata.append)
            w.run()
            r.kontrol(biten and abs(biten[0] - beklenen) <= 1,
                      f"{'aralıktan' if aralik else 'bütün videodan'} saniyede 2 kare çıkıyor",
                      str((biten, hata)))
            ilk = os.path.join(cikti, sorted(os.listdir(cikti))[0]) if biten else ""
            r.kontrol(bool(ilk) and gorsel.oku(ilk).shape[:2] == (240, 320), "çıkan kare açılıyor")
    finally:
        sil(kok)
    return r.bitir()


if __name__ == "__main__":
    sys.exit(main())
