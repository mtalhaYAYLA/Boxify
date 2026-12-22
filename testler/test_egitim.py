# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Eğitim akışı — saatler süren koşu boşa gitmesin.

ultralytics bozuk etiketi, modelde olmayan sınıfı ve taşınmış veri setini ya
sessizce geçer ya da anlaşılmaz bir hatayla söyler. Bu test ön denetimin
bunları eğitimden ÖNCE ve sade cümleyle yakaladığını sınar.

    python testler/test_egitim.py
"""

import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import (yolu_kur, gecici, gecici_ayar, bekle, sahne_kareleri, sil,   # noqa: E402
                   veri_seti, Rapor)

yolu_kur(sahte_ultralytics=True)

BOX = "0 .5 .5 .2 .2\n1 .3 .3 .1 .1\n"


def yaz(yol, metin):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)


def set_kur(kok, etiketler, adlar=("kamyon", "tir"), val=None):
    """train/ ve val/ bölümlü küçük set; görsel içeriği önemsiz."""
    for b, liste in (("train", etiketler), ("val", val or etiketler)):
        for i, e in enumerate(liste):
            yaz(f"{kok}/images/{b}/{b}{i}.jpg", "")
            if e is not None:
                yaz(f"{kok}/labels/{b}/{b}{i}.txt", e)
    from boxify.cekirdek import veri_yaml
    return veri_yaml.yaz(f"{kok}/data.yaml", list(adlar), "images/train", "images/val")


def denetim_testi(r, kok):
    from boxify.cekirdek.on_denetim import denetle

    def bak(ad, gorev, ara, *a, tur="hatalar", **k):
        s = denetle(set_kur(os.path.join(kok, ad), *a, **k), gorev)
        r.kontrol(any(ara in h for h in s[tur]), f"yakalanıyor: {ad}",
                  str(s["hatalar"] + s["uyarilar"]))

    s = denetle(set_kur(kok + "/temiz", [BOX] * 25))
    r.kontrol(not s["hatalar"] and not s["uyarilar"] and s["train"] == 25,
              "temiz veri setinde yanlış alarm yok", str(s))
    bak("olmayan sınıf numarası", "detect", "olmayan sınıf numarası", [BOX, "7 .5 .5 .1 .1\n"])
    bak("hiç etiket yok", "detect", "hiçbirinde etiket bulunamadı", [None, None])
    bak("bozuk satır", "detect", "bozuk etiket satırı", [BOX, "0 .5\n"], tur="uyarilar")
    bak("etiketsiz görsel", "detect", "etiket dosyası yok", [BOX, None], tur="uyarilar")
    bak("az örnekli sınıf", "detect", "az örnekli", [BOX], tur="uyarilar")
    bak("valde olmayan sınıf", "detect", "Doğrulamada örneği olmayan", [BOX] * 20,
        val=["0 .5 .5 .1 .1\n"], tur="uyarilar")
    bak("segmentasyona düz kutu", "segment", "düz kutu", [BOX] * 3)
    bak("sınıflandırmaya data.yaml", "classify", "sınıf klasörleriyle", [BOX])
    r.kontrol(not denetle(set_kur(kok + "/seg", ["0 .1 .1 .3 .1 .3 .3\n"] * 25,
                                  adlar=("a",)), "segment")["hatalar"],
              "poligonlu set segmentasyona uygun bulunuyor")
    r.kontrol(denetle(kok + "/yok.yaml")["hatalar"], "olmayan data.yaml çökertmiyor")


def tasinmis_testi(r, kok):
    from boxify.cekirdek import on_denetim, veri_yaml
    yol = set_kur(kok + "/eski", [BOX] * 25, adlar=("no", "a: b"))
    r.kontrol(veri_yaml.egitime_hazirla(yol, kok + "/x.yaml") == yol,
              "yerinde duran setin data.yaml'ı aynen kullanılıyor")
    shutil.move(kok + "/eski", kok + "/yeni")
    yol = kok + "/yeni/data.yaml"
    once = open(yol, encoding="utf-8").read()
    r.kontrol(not on_denetim.denetle(yol)["hatalar"], "taşınmış veri seti bulunuyor")
    yeni = veri_yaml.egitime_hazirla(yol, kok + "/x.yaml")
    r.kontrol(veri_yaml.oku(yeni)["path"] == os.path.normpath(kok + "/yeni")
              and veri_yaml.siniflar(yeni) == {0: "no", 1: "a: b"}
              and open(yol, encoding="utf-8").read() == once,
              "eğitime düzeltilmiş kopya veriliyor, asıl dosya değişmiyor")


def plan_testi(r):
    from boxify.cekirdek import egitim_plani as p
    r.kontrol([p.addan_gorev(a) for a in ("yolo11n.pt", "/x/yolo26s-cls.pt", "yolo11n-seg.pt")]
              == ["detect", "classify", "segment"], "ağırlık adından görev anlaşılıyor")
    r.kontrol("Batch" in p.hata_acikla("torch.OutOfMemoryError: CUDA out of memory. Tried"),
              "bellek hatası sade anlatılıyor")
    r.kontrol("Yükleyici" in p.hata_acikla("ConnectionResetError: [Errno 104] Connection reset"),
              "çöken yükleyici, internet sorunu diye anlatılmıyor")
    r.kontrol(p.hata_acikla("KeyError: 'abc'") == "", "bilinmeyen hataya uydurma açıklama yok")
    r.kontrol(p.skor_sutunlari(["metrics/mAP50(B)", "metrics/mAP50-95(B)", "metrics/mAP50(M)",
                                "metrics/mAP50-95(M)"])
              == ("metrics/mAP50-95(M)", "metrics/mAP50(M)"),
              "segmentasyonda ana skor maske skoru")
    r.kontrol(p.skor_sutunlari(["metrics/accuracy_top1", "metrics/accuracy_top5"])[0]
              == "metrics/accuracy_top1", "sınıflandırma skoru okunuyor")


def siniflandirma_testi(r, kok, app):
    from boxify.araclar.egitim_iscileri import SinifBolIscisi
    from boxify.cekirdek import on_denetim
    d = kok + "/sinif"
    for i, ad in enumerate(("saglam", "kusurlu")):
        sahne_kareleri(f"{d}/{ad}", sahne=4, kare=6)
    r.kontrol(on_denetim.siniflandirma_duzeni(d) == "duz", "bölünmemiş sınıf klasörü tanınıyor")
    sonuc = []
    w = SinifBolIscisi(d, d + "_b")
    w.done.connect(lambda k, h: sonuc.append((k, h)))
    w.run()
    s = on_denetim.denetle(d + "_b", "classify")
    r.kontrol(sonuc == [(d + "_b", "")] and not s["hatalar"]
              and s["train"] + s["val"] == 48, "sınıf klasörleri kayıpsız bölünüyor",
              str((sonuc, s)))
    sahneler = {b: {(ad, g.split("s", 2)[-1]) for ad in ("saglam", "kusurlu")
                    for g in {os.path.basename(y).split("_")[0]
                              for y in on_denetim.siniflandirma_bolumu(d + "_b", b)[ad]}}
                for b in ("train", "val")}
    r.kontrol(not sahneler["train"] & sahneler["val"], "aynı sahne iki tarafa düşmüyor",
              str(sahneler))
    w.run()
    r.kontrol(sonuc[-1][0] == "" and sonuc[-1][1], "var olan bölmenin üstüne yazılmıyor")


def pencere_testi(r, kok, app):
    """Veri seç → denetle → eğit → sonucu sıradaki araca ver."""
    from PyQt5.QtWidgets import QMessageBox
    from boxify.araclar.egitim import MainWindow
    from boxify.araclar.hata_analizi import MainWindow as HataAnalizi

    mesajlar = []
    eski = QMessageBox.critical, QMessageBox.question
    QMessageBox.critical = staticmethod(lambda *a, **k: mesajlar.append(a[2]))
    QMessageBox.question = staticmethod(
        lambda *a, **k: mesajlar.append(a[2]) or QMessageBox.Yes)
    try:
        w = MainWindow()
        model = kok + "/model.pt"
        yaz(model, "")
        r.kontrol(w.hazir_combo.minimumSizeHint().width() < 330,
                  "model seçici sağ paneli taşırmıyor (Klasör… düğmesi görünür)")
        w._baslangic = model
        w.kendi_chk.setChecked(True)
        w.epochs_spin.setValue(2)

        def kostur():
            w._start()
            bekle(app, 20, lambda: not w._denetim and not w._worker
                  and w.start_btn.isEnabled())

        w._veri_ayarla(set_kur(kok + "/kotu", ["9 .5 .5 .1 .1\n"]))
        kostur()
        r.kontrol(mesajlar and "olmayan sınıf numarası" in mesajlar[0] and not w._son_best,
                  "bozuk veriyle eğitim başlamıyor, nedeni söyleniyor", str(mesajlar))

        yol = veri_seti(kok + "/iyi", ["kamyon", "tir"], gorsel=12)
        w._veri_ayarla(yol)
        r.kontrol(w._proje == os.path.join(kok, "iyi", "runs"),
                  "veri değişince çıktı klasörü de yeni setin yanına geçiyor")
        w.cesit_combo.setCurrentIndex(w.cesit_combo.findData("yon_onemli"))
        kostur()
        rapor = w.report_box.toPlainText()
        r.kontrol(os.path.exists(w._son_best), "eğitim bitti, best.pt yazıldı",
                  str(mesajlar[-1:]))
        r.kontrol("tir" in rapor and "sınıf bazında" in rapor,
                  "raporda sınıf bazında sonuç var")
        import ultralytics
        r.kontrol(ultralytics.EGITIM_CAGRILARI[-1].get("fliplr") == 0.0,
                  "yön önemliyse aynalama kapatılıyor")

        gelen = []
        w.arac_istegi.connect(lambda a, v: gelen.append((a, v)))
        w.sonraki_btnler["hata_analizi"].click()
        h = HataAnalizi()
        h.disaridan_al(gelen[0][1])
        r.kontrol(gelen[0][0] == "hata_analizi" and h._model_path == w._son_best
                  and h.eval_img_edit.text() == os.path.join(kok, "iyi", "images")
                  and h.eval_lbl_edit.text() == os.path.join(kok, "iyi", "labels"),
                  "eğitilen model ve val klasörü Hata Analizi'ne hazır gidiyor",
                  h.eval_img_edit.text())
        bekle(app, 5, lambda: h._sinif_yukleyici is None)
        h.close()
        w.close()
    finally:
        QMessageBox.critical, QMessageBox.question = eski


def kabuk_testi(r, app):
    from boxify.ana_pencere import AnaPencere
    w = AnaPencere()
    w._araca_gonder("model_export", {"model": __file__})
    bekle(app, 30, lambda: "model_export" in w._arac_sayfalari)
    p = w._arac_sayfalari.get("model_export")
    r.kontrol(p is not None and p.model_list.count() == 1 and not w._bekleyen,
              "kabuk istenen aracı açıp veriyi teslim ediyor")
    w.close()


def sistem_testi(r):
    from boxify.adaptorler import sistem
    maddeler = sistem.denetle()
    metin = sistem.metin(maddeler)
    r.kontrol(len(maddeler) >= 7 and all(m.cozum for m in maddeler if m.durum == sistem.HATA),
              "sistem denetimi her hataya çözüm yazıyor", metin)
    r.kontrol(os.path.expanduser("~") not in metin, "raporda kullanıcı yolu yok")
    r.kontrol("cu130" in sistem.torch_komutu("13.2") and "cu126" in sistem.torch_komutu("12.4")
              and "cu126" in sistem.torch_komutu(""),
              "PyTorch komutu sürücünün desteklediği sürümü seçiyor")


def main() -> int:
    from PyQt5.QtWidgets import QApplication
    r = Rapor("Eğitim akışı")
    app = QApplication.instance() or QApplication([])
    _dosya, geri_al = gecici_ayar()
    kok = gecici("egitim")
    try:
        denetim_testi(r, kok)
        tasinmis_testi(r, kok)
        plan_testi(r)
        siniflandirma_testi(r, kok, app)
        pencere_testi(r, kok, app)
        kabuk_testi(r, app)
        sistem_testi(r)
    finally:
        sil(kok)
        geri_al()
    return r.bitir()


if __name__ == "__main__":
    sys.exit(main())
