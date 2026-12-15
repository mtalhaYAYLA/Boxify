"""Doğruluk Kıyası uçtan uca testi: sahte YOLO.val + gerçek pencere.

    python testler/test_dogruluk_kiyasi.py
"""

import csv
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import yolu_kur, Rapor, gecici   # noqa: E402

yolu_kur(sahte_ultralytics=True)

from PyQt5.QtWidgets import QApplication   # noqa: E402


def saf_yardimcilar(r, SP):
    from boxify.araclar.dogruluk_kiyasi import (
        veri_siniflari, sinif_uyumu, etiketler_uret, en_iyiler)

    y = os.path.join(SP, "liste.yaml")
    with open(y, "w", encoding="utf-8") as f:
        f.write("path: .\nval: images\nnames: [kamyon, tir]\n")
    r.kontrol(veri_siniflari(y) == {0: "kamyon", 1: "tir"}, "names listesi okunuyor")
    y2 = os.path.join(SP, "sozluk.yaml")
    with open(y2, "w", encoding="utf-8") as f:
        f.write("names:\n  0: a\n  1: b\n")
    r.kontrol(veri_siniflari(y2) == {0: "a", 1: "b"}, "names sözlüğü okunuyor")
    r.kontrol(veri_siniflari(os.path.join(SP, "yok.yaml")) == {}, "olmayan yaml boş döner")

    v = {0: "kamyon", 1: "tir"}
    r.kontrol(sinif_uyumu({0: "kamyon", 1: "tir"}, v) == "", "aynı sınıflar uyumlu")
    r.kontrol("sıra" in sinif_uyumu({0: "tir", 1: "kamyon"}, v), "sıra farkı yakalanıyor")
    r.kontrol("sayısı" in sinif_uyumu({0: "kamyon"}, v), "sayı farkı yakalanıyor")

    et = etiketler_uret(["/a/egitim1/weights/best.pt", "/a/egitim2/weights/best.pt",
                         "/b/yolo11n.pt"])
    r.kontrol(et == ["egitim1/best", "egitim2/best", "yolo11n"],
              "aynı adlı best.pt'ler koşu klasörüyle ayrılıyor", str(et))
    et2 = etiketler_uret(["/x/m.pt", "/x/m.pt"])
    r.kontrol(len(set(et2)) == 2, "tamamen aynı yollar da ayrı etiket alıyor", str(et2))

    en = en_iyiler([{"etiket": "A", "map": 0.5, "cikarim_ms": 3.0},
                    {"etiket": "B", "map": 0.6, "cikarim_ms": 9.0},
                    {"etiket": "C", "hata": "x"}])
    r.kontrol(en.get("map") == "B" and en.get("cikarim_ms") == "A",
              "en iyi: mAP'de büyük, süre de küçük kazanıyor", str(en))


def pencere(r, SP):
    app = QApplication.instance() or QApplication([])
    from boxify.araclar import dogruluk_kiyasi as dk

    # mlflow kurulu olsa da bu test depoya yazmasın
    yazilan = []
    dk.mlflow_kaydet = lambda *a, **k: (yazilan.append((a, k)), "MLflow: sahte")[1]

    y = os.path.join(SP, "data.yaml")
    with open(y, "w", encoding="utf-8") as f:
        f.write("path: .\nval: images\nnames: [kamyon, tir, dorse]\n")
    modeller = []
    for ad in ("model_uc.pt", "model_iki.pt", "model_bozuk.pt"):
        p = os.path.join(SP, ad)
        open(p, "wb").close()
        modeller.append(p)

    w = dk.MainWindow()
    r.kontrol(not w.start_btn.isEnabled(), "veri/model yokken Başlat kapalı")
    w._veri_ayarla(y)
    r.kontrol(w._out_dir.endswith("dogruluk_kiyasi"), "çıktı klasörü veriden öneriliyor")
    w.modelleri_ekle(modeller + [modeller[0]])
    r.kontrol(w.model_list.count() == 3, "aynı model iki kez eklenmiyor")
    r.kontrol(w.start_btn.isEnabled(), "veri + model varken Başlat açık")
    w.mlflow_chk.setEnabled(True)
    w.mlflow_chk.setChecked(True)

    w._baslat()
    t0 = time.time()
    while w._worker is not None and time.time() - t0 < 30:
        app.processEvents()
        time.sleep(0.02)
    app.processEvents()

    r.kontrol(len(w._sonuclar) == 3, "üç model de sonuç üretti", str(len(w._sonuclar)))
    t = w.ozet_tablo
    r.kontrol(t.rowCount() == 3, "özet tablosunda 3 satır")
    r.kontrol(t.item(0, 0).text() == "model_iki", "en yüksek mAP50-95 en üstte",
              t.item(0, 0).text())
    r.kontrol(t.item(2, 0).text() == "model_bozuk" and "✗" in t.item(2, t.columnCount() - 1).text(),
              "hatalı model en altta ve notu var")
    # model_iki 2 sınıflı, veri 3 sınıflı → uyarı
    r.kontrol("⚠" in t.item(0, t.columnCount() - 1).text(), "sınıf uyumsuzluğu tabloda uyarı")
    r.kontrol(t.item(0, 2).font().bold(), "mAP50-95 sütununun en iyisi vurgulu")

    st = w.sinif_tablo
    r.kontrol(st.columnCount() == 3 and st.rowCount() == 3,
              "sınıf tablosu: 3 sınıf × 2 geçerli model",
              f"{st.rowCount()}×{st.columnCount()}")

    rapor = w.rapor_kutu.toPlainText()
    r.kontrol("DOĞRULUK KIYASI" in rapor and "En iyi (mAP50-95): model_iki" in rapor,
              "rapor en iyi modeli söylüyor")
    r.kontrol("tir: model_uc" in rapor, "rapor geride kalınan sınıfı söylüyor")

    csvler = [f for f in os.listdir(w._out_dir) if f.endswith(".csv")]
    r.kontrol(len(csvler) == 1, "CSV yazıldı")
    if csvler:
        with open(os.path.join(w._out_dir, csvler[0]), encoding="utf-8") as f:
            satirlar = list(csv.DictReader(f))
        r.kontrol(any(s["sinif"] == "(tümü)" and s["model"] == "model_iki" for s in satirlar),
                  "CSV özet satırı içeriyor")

    r.kontrol(len(yazilan) == 2, "MLflow'a hatasız her model için bir tur", str(len(yazilan)))
    if yazilan:
        a, k = yazilan[0]
        r.kontrol(a[1] == dk.DENEY and "kiyas_id" in k.get("etiketler", {}),
                  "turlar ortak deney ve kiyas_id taşıyor")
        r.kontrol("map50_95" in k.get("metrikler", {}), "metrikler MLflow'a gidiyor")
    w.close()


def main() -> int:
    r = Rapor("Doğruluk Kıyası")
    SP = gecici("kiyas")
    try:
        saf_yardimcilar(r, SP)
        pencere(r, SP)
    finally:
        shutil.rmtree(SP, ignore_errors=True)
    return r.bitir()


if __name__ == "__main__":
    sys.exit(main())
