# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Çekirdek kuralları ve bir kez yaşanmış hataların nöbetçisi.

Buradaki maddelerin çoğu gerçekten olmuş veri kayıplarıdır: Labelapp'te kareye
yalnızca bakmak poligon etiketini siliyordu, veri seti dışa aktarımı aynı adlı
kareleri birbirinin üstüne yazıyordu, Veri Denetçi alt klasörlü seti etiketsiz
sanıyordu. Hepsi sessizdi; bu yüzden her biri burada sınanıyor.

    python testler/test_cekirdek.py
"""

import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import yolu_kur, gecici, gecici_ayar, bekle, sil, Rapor   # noqa: E402

yolu_kur(sahte_ultralytics=True)

import cv2              # noqa: E402
import numpy as np      # noqa: E402


def gorsel_yaz(yol, tohum=0, boyut=(80, 60)):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    g = np.random.default_rng(tohum).integers(0, 255, (boyut[1], boyut[0], 3), np.uint8)
    cv2.imwrite(yol, g)


def metin_yaz(yol, metin):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)


def metin_oku(yol):
    with open(yol, encoding="utf-8") as f:
        return f.read()


def dosyalar(kok):
    return sorted(f for _d, _k, ff in os.walk(kok) for f in ff)


def etiket_testi(r, kok):
    from boxify.cekirdek import etiket

    s = etiket.satir_coz("0.0 .5 .5 .1 .1")
    r.kontrol(s.sinif == 0 and not s.hata, "'0.0' yazılmış sınıf numarası okunuyor")
    r.kontrol(etiket.satir_coz("1 .1 .1 .3 .1 .3 .3").poligon, "poligon satırı tanınıyor")
    for bozuk in ("0 .5 .5", "a .5 .5 .1 .1", "-1 .5 .5 .1 .1", "0 nan .5 .1 .1"):
        r.kontrol(etiket.satir_coz(bozuk).hata, f"bozuk satır yakalanıyor: {bozuk}")
    s = etiket.satir_coz("3 0.123456789 .5 .1 .1 .87")
    r.kontrol(etiket.sinif_degistir(s, 7) == "7 0.123456789 .5 .1 .1 .87",
              "sınıf değişirken koordinat ve güven aynen kalıyor")

    asil, bag = os.path.join(kok, "asil.txt"), os.path.join(kok, "bag.txt")
    metin_yaz(asil, "eski\n")
    try:
        os.symlink(asil, bag)
    except OSError:
        return              # Windows'ta yetki ister
    etiket.yaz(bag, ["0 .5 .5 .1 .1"])
    r.kontrol(os.path.islink(bag) and metin_oku(asil).startswith("0 "),
              "sembolik bağ üzerinden yazınca bağ bozulmuyor")


def metin_testi(r):
    from boxify.cekirdek.metin import metin_ms, ms_metin
    r.kontrol(metin_ms("1:02:03") == 3723000 and metin_ms("13,5") == 13500,
              "saatli ve virgüllü süre okunuyor")
    r.kontrol(metin_ms(ms_metin(83450)) == 83450, "süre yazılıp geri okununca aynı")


def yaml_testi(r, kok):
    from boxify.cekirdek import veri_yaml
    adlar = {0: "no", 1: "a: b", 5: "ı'ş\"", 6: "12"}
    yol = veri_yaml.yaz(os.path.join(kok, "y", "data.yaml"), adlar, "images", "images")
    r.kontrol(veri_yaml.siniflar(yol) == adlar,
              "özel karakterli ve aralıklı sınıf adları data.yaml'dan aynen dönüyor",
              str(veri_yaml.siniflar(yol)))


def ad_testi(r):
    from boxify.cekirdek.dosya import AdUretici
    a = AdUretici()
    r.kontrol(len({a.al("a").lower(), a.al("A").lower(), a.al("a", "k_a").lower()}) == 3,
              "çakışan adlar büyük/küçük harfe bakmadan ayrılıyor")


def labelapp_testi(r, kok):
    from PyQt5.QtWidgets import QFileDialog
    from boxify.araclar.labelapp.core.annotation import BBox
    from boxify.araclar.labelapp.core.dataset import Dataset
    from boxify.araclar.labelapp.ui.main_window import MainWindow

    d = os.path.join(kok, "la")
    ICERIK = ["1 0.123456789 0.5 0.1 0.1\n",                 # uzun ondalık
              "0 0.5 0.5 0.1 0.1 0.87\n",                    # güvenli
              "2 0.1 0.1 0.3 0.1 0.3 0.3\n",                 # poligon
              None]                                          # etiketsiz
    for i, ic in enumerate(ICERIK):
        gorsel_yaz(f"{d}/images/k{i}.jpg", i)
        if ic:
            metin_yaz(f"{d}/labels/k{i}.txt", ic)
    metin_yaz(f"{d}/classes.txt", "a\nb\nc\n")

    w = MainWindow()
    eski, QFileDialog.getExistingDirectory = (
        QFileDialog.getExistingDirectory, staticmethod(lambda *a, **k: d))
    try:
        w._open_folder()
    finally:
        QFileDialog.getExistingDirectory = eski
    for i in (0, 1, 2, 3, 0):
        w._load(i)
    r.kontrol(all(metin_oku(f"{d}/labels/k{i}.txt") == ICERIK[i] for i in range(3)),
              "karelere yalnızca bakmak etiket dosyasını değiştirmiyor")
    r.kontrol(not os.path.exists(f"{d}/labels/k3.txt"),
              "etiketsiz kareye bakmak boş etiket üretmiyor")

    w._load(2)
    w.dataset.current_image.bboxes.append(BBox(5, 5, 30, 30, 0))
    w._load(0)
    r.kontrol(ICERIK[2].strip() in metin_oku(f"{d}/labels/k2.txt")
              and len(metin_oku(f"{d}/labels/k2.txt").splitlines()) == 2,
              "poligonlu kareye kutu eklenince poligon korunuyor")

    w.dataset.remove_class(0)
    r.kontrol(metin_oku(f"{d}/labels/k0.txt") == "0 0.123456789 0.5 0.1 0.1\n"
              and metin_oku(f"{d}/labels/k1.txt") == "",
              "sınıf silinince dosyalardaki numaralar da kayıyor")
    w.close()

    # dışa aktarım: aynı adlı kareler, ikinci kez aktarma
    d2 = os.path.join(kok, "cok")
    for k in ("kam1", "kam2"):
        for i in range(5):
            gorsel_yaz(f"{d2}/{k}/f{i}.jpg", i + 10 * len(k) + (k == "kam2") * 50)
    ds = Dataset()
    ds.load_folder(d2)
    for a in ds.images:
        a.img_width, a.img_height = 80, 60
        a.bboxes = [BBox(5, 5, 30, 30, 0)]
    c = os.path.join(kok, "cikti")
    ds.export(c, .8, .2, 0, False)
    r.kontrol(len(dosyalar(c + "/images")) == 10, "dışa aktarımda aynı adlı kare kaybolmuyor",
              str(len(dosyalar(c + "/images"))))
    ds.export(c, .5, .5, 0, False)
    r.kontrol(len(dosyalar(c + "/images")) == 10 and os.path.isdir(c + "/veri_2/images"),
              "ikinci dışa aktarım eskisine karışmıyor, yeni klasöre yazıyor")


def donuk_gorsel_testi(r, kok):
    """Telefon fotoğrafı yan duruyor diye kutular yanlış yöne çizilmesin."""
    from boxify.adaptorler import gorsel
    from boxify.araclar.ortak.gorsel_qt import pixmap_oku

    ok, buf = cv2.imencode(".jpg", np.zeros((100, 200, 3), np.uint8))
    ham = buf.tobytes()
    exif = (b"Exif\x00\x00II*\x00\x08\x00\x00\x00\x01\x00"
            b"\x12\x01\x03\x00\x01\x00\x00\x00\x06\x00\x00\x00\x00\x00\x00\x00")
    yol = os.path.join(kok, "dönük.jpg")
    with open(yol, "wb") as f:
        f.write(ham[:2] + b"\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif + ham[2:])
    p, m = pixmap_oku(yol), gorsel.oku(yol)
    r.kontrol((p.width(), p.height()) == (100, 200) == gorsel.boyut(yol) == m.shape[1::-1],
              "yan çekilmiş fotoğraf ekranda ve modelde aynı yönde",
              f"ekran {p.width()}x{p.height()}, model {m.shape[1::-1]}, boyut {gorsel.boyut(yol)}")


def denetci_testi(r, kok):
    from boxify.araclar.veri_denetci import AuditWorker, SplitWorker
    from boxify.cekirdek import veri_yaml

    d, ciftler = os.path.join(kok, "ic"), []
    for b in ("train", "val"):
        for i in range(2):
            g, e = f"{d}/images/{b}/f{i}.jpg", f"{d}/labels/{b}/f{i}.txt"
            gorsel_yaz(g, i + 5 * (b == "val"))
            metin_yaz(e, "0 .5 .5 .1 .1\n")
            ciftler.append((g, e, f"{b}{i}"))
    sonuc = {}
    w = AuditWorker(dict(img_dir=d + "/images", lbl_dir=d + "/labels", do_hash=False,
                         check_readable=True, nc=1, min_area=0))
    w.result.connect(sonuc.update)
    w.run()
    r.kontrol(all(x["lbl"] for x in sonuc["items"]) and not sonuc["orphans"],
              "denetçi train/val alt klasörlerindeki etiketleri buluyor")

    c = os.path.join(kok, "bolme")
    SplitWorker(dict(pairs=ciftler, out_dir=c, ratios=(1, 0, 0), seed=1, nc=2,
                     img_dir=d + "/images", names={0: "no", 1: "a: b"},
                     group_desc="", mode="copy")).run()
    r.kontrol(len(dosyalar(c + "/images")) == len(dosyalar(c + "/labels")) == 4,
              "bölmede aynı adlı kareler kaybolmuyor")
    r.kontrol(veri_yaml.siniflar(c + "/data.yaml") == {0: "no", 1: "a: b"},
              "bölmenin data.yaml'ı özel karakterli adla bozulmuyor")


def cakisan_uzanti_testi(r, kok):
    """a.jpg ile a.png aynı etiket dosyasını paylaşmasın."""
    from boxify.araclar.veri_birlestir import BirlestirIscisi
    d = os.path.join(kok, "uz")
    gorsel_yaz(d + "/images/a.jpg", 1)
    gorsel_yaz(d + "/images/b.png", 2)
    os.replace(d + "/images/b.png", d + "/images/a.png")
    metin_yaz(d + "/labels/a.txt", "0 .5 .5 .1 .1\n")
    c = os.path.join(kok, "uz_cikti")
    BirlestirIscisi({
        "out_dir": c, "mode": "copy", "hedef_adlar": ["x"], "bos_atla": False,
        "kaynaklar": [{"ad": "uz", "onek": "", "esleme": {0: 0},
                       "img_dir": d + "/images", "lbl_dir": d + "/labels",
                       "gorseller": [d + "/images/a.jpg", d + "/images/a.png"]}]}).run()
    r.kontrol(len(dosyalar(c + "/images")) == len(dosyalar(c + "/labels")) == 2,
              "aynı adlı jpg ve png ayrı etiket alıyor",
              str(dosyalar(c)))


def bilinmeyen_sinif_testi(r, kok):
    from boxify.araclar.hata_analizi import EvalWorker
    d = os.path.join(kok, "bs")
    gorsel_yaz(d + "/images/a.jpg", 1, (160, 120))
    metin_yaz(d + "/labels/a.txt", "99 .5 .5 .1 .1\n")
    metin_yaz(d + "/m.pt", "")
    cikan, satirlar, hatalar = {}, [], []
    w = EvalWorker({
        "model_path": d + "/m.pt", "conf": .25, "iou_nms": .5,
        "iou_match": .5, "imgsz": 640, "device": "", "max_det": 100,
        "img_dir": d + "/images", "lbl_dir": d + "/labels",
        "images": [d + "/images/a.jpg"]})
    w.result.connect(cikan.update)
    w.log.connect(satirlar.append)
    w.failed.connect(hatalar.append)
    w.run()
    r.kontrol(bool(cikan) and any("bilmediği sınıf" in s for s in satirlar),
              "modelde olmayan sınıf çökertmiyor, açıkça söyleniyor",
              str(hatalar or satirlar[-3:]))


def hata_yakala_testi(r, app):
    from boxify import hata_yakala
    from PyQt5.QtWidgets import QMessageBox

    eski_exec, eski_kanca, eski_err = QMessageBox.exec_, sys.excepthook, sys.stderr
    gorulen = []
    QMessageBox.exec_ = lambda k: gorulen.append(
        (k.informativeText(), threading.current_thread() is threading.main_thread()))
    try:
        hata_yakala.kur()
        sys.stderr = None                       # Windows'ta penceresiz açılış

        def patla():
            try:
                raise ValueError("deneme")
            except ValueError:
                sys.excepthook(*sys.exc_info())
        t = threading.Thread(target=patla)
        t.start()
        t.join()
        sys.stderr = eski_err
        bekle(app, 2, lambda: gorulen)
        r.kontrol(gorulen and "deneme" in gorulen[0][0] and gorulen[0][1],
                  "başka iş parçacığındaki hata arayüzde gösteriliyor")
        r.kontrol("ValueError: deneme" in metin_oku(hata_yakala.gunluk_yolu()),
                  "hata günlüğe yazılıyor")
    finally:
        QMessageBox.exec_, sys.excepthook, sys.stderr = eski_exec, eski_kanca, eski_err


def main() -> int:
    from PyQt5.QtWidgets import QApplication
    r = Rapor("Çekirdek kuralları ve eski hatalar")
    app = QApplication.instance() or QApplication([])
    _dosya, geri_al = gecici_ayar()
    kok = gecici("cekirdek")
    try:
        etiket_testi(r, kok)
        metin_testi(r)
        yaml_testi(r, kok)
        ad_testi(r)
        labelapp_testi(r, kok)
        donuk_gorsel_testi(r, kok)
        denetci_testi(r, kok)
        cakisan_uzanti_testi(r, kok)
        bilinmeyen_sinif_testi(r, kok)
        hata_yakala_testi(r, app)
    finally:
        sil(kok)
        geri_al()
    return r.bitir()


if __name__ == "__main__":
    sys.exit(main())
