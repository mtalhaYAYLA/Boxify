# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Doğruluk Kıyası uçtan uca testi: sahte YOLO + gerçek pencere.

İki kip sınanıyor: data.yaml ile ölçüm (sınıf eşleme dahil) ve data.yaml
olmadan, modellerin içindeki eğitim kaydının kıyası.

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
    from boxify.araclar.kiyas_cekirdek import (
        veri_siniflari, sinif_uyumu, etiketler_uret, en_iyiler, egitim_kaydi,
        eslemeli_veri_kur, html_rapor)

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

    k = egitim_kaydi({"train_metrics": {"metrics/mAP50-95(B)": 0.8, "metrics/mAP50(B)": 0.9,
                                        "metrics/precision(B)": 0.9, "metrics/recall(B)": 0.6},
                      "train_results": {"metrics/mAP50-95(B)": [0.1, 0.8]}})
    r.kontrol(abs(k["son"]["f1"] - 0.72) < 1e-9 and k["seriler"]["egitim/map50_95"] == [0.1, 0.8],
              "eğitim kaydı: son metrikler, F1 ve epoch serisi okunuyor")
    r.kontrol(egitim_kaydi({}) == {}, "kayıtsız modelde eğitim kaydı boş")

    # ── sınıf eşleme: veri [kamyon, tir, dorse, leke], model [tir, kamyon, dorse]
    kok = os.path.join(SP, "veri_esleme")
    os.makedirs(os.path.join(kok, "images", "val", "alt"))
    os.makedirs(os.path.join(kok, "labels", "val", "alt"))
    open(os.path.join(kok, "images", "val", "alt", "a.jpg"), "wb").close()
    with open(os.path.join(kok, "labels", "val", "alt", "a.txt"), "w") as f:
        f.write("0 0.5 0.5 0.1 0.1\n1 0.2 0.2 0.1 0.1\n3 0.3 0.3 0.1 0.1\n")
    ey = os.path.join(kok, "data.yaml")
    with open(ey, "w", encoding="utf-8") as f:
        f.write(f"path: {kok}\ntrain: images/val\nval: images/val\n"
                "names: [kamyon, tir, dorse, leke]\n")
    yeni, disarida = eslemeli_veri_kur(ey, "val", {0: "tir", 1: "kamyon", 2: "dorse"},
                                       os.path.join(SP, "esleme_cikti"))
    r.kontrol(disarida == ["leke"], "modelin bilmediği sınıf dışarıda bırakılıyor", str(disarida))
    r.kontrol(veri_siniflari(yeni) == {0: "tir", 1: "kamyon", 2: "dorse"},
              "eşlenmiş veri modelin sınıf sırasını taşıyor")
    etk = os.path.join(SP, "esleme_cikti", "0", "labels", "alt", "a.txt")
    satirlar = open(etk).read().split("\n") if os.path.exists(etk) else []
    r.kontrol(satirlar[:2] == ["1 0.5 0.5 0.1 0.1", "0 0.2 0.2 0.1 0.1"] and len(
        [s for s in satirlar if s]) == 2, "etiketler adla yeniden numaralanıyor", str(satirlar))
    r.kontrol(os.path.exists(os.path.join(SP, "esleme_cikti", "0", "images", "alt", "a.jpg")),
              "görseller kopyalanmadan bağla erişiliyor")

    h = html_rapor([{"etiket": "A", "yol": "/a.pt", "map": 0.5, "map50": 0.7, "kesinlik": 0.6,
                     "duyarlilik": 0.6, "f1": 0.6, "cikarim_ms": 2.0,
                     "seriler": {"egitim/map50_95": [0.1, 0.5]}}],
                   {"kip": "kayit"}, os.path.join(SP, "r.html"))
    icerik = open(h, encoding="utf-8").read()
    r.kontrol("<svg" in icerik and "polyline" in icerik and "KENDİ val" in icerik,
              "HTML rapor: grafikler ve kip uyarısı var")


def calistir(app, w, saniye=30):
    w._baslat()
    t0 = time.time()
    while w._worker is not None and time.time() - t0 < saniye:
        app.processEvents()
        time.sleep(0.02)
    app.processEvents()


def olcum_kipi(r, SP, app, dk, yazilan):
    import ultralytics
    kok = os.path.join(SP, "veri")
    os.makedirs(os.path.join(kok, "images", "val"))
    os.makedirs(os.path.join(kok, "labels", "val"))
    open(os.path.join(kok, "images", "val", "a.jpg"), "wb").close()
    with open(os.path.join(kok, "labels", "val", "a.txt"), "w") as f:
        f.write("0 0.5 0.5 0.1 0.1\n2 0.2 0.2 0.1 0.1\n")
    y = os.path.join(kok, "data.yaml")
    with open(y, "w", encoding="utf-8") as f:
        f.write(f"path: {kok}\ntrain: images/val\nval: images/val\n"
                "names: [kamyon, tir, dorse]\n")
    modeller = []
    for ad in ("model_uc.pt", "model_iki.pt", "model_bozuk.pt", "model_ters.pt"):
        p = os.path.join(SP, ad)
        open(p, "wb").close()
        modeller.append(p)

    w = dk.MainWindow()
    r.kontrol(not w.start_btn.isEnabled(), "model yokken Başlat kapalı")
    w._veri_ayarla(y)
    r.kontrol(w._out_dir.endswith("dogruluk_kiyasi"), "çıktı klasörü öneriliyor")
    w.modelleri_ekle(modeller + [modeller[0]])
    r.kontrol(w.model_list.count() == 4, "aynı model iki kez eklenmiyor")
    r.kontrol(w.start_btn.isEnabled(), "veri + model varken Başlat açık")
    w.mlflow_chk.setEnabled(True)
    w.mlflow_chk.setChecked(True)
    ultralytics.VAL_CAGRILARI.clear()
    calistir(app, w)

    r.kontrol(len(w._sonuclar) == 4, "dört model de sonuç üretti", str(len(w._sonuclar)))
    t = w.ozet_tablo
    son = t.columnCount() - 1
    r.kontrol(t.item(0, 0).text() == "model_iki", "en yüksek mAP50-95 en üstte",
              t.item(0, 0).text())
    r.kontrol(t.item(t.rowCount() - 1, 0).text() == "model_bozuk"
              and "✗" in t.item(t.rowCount() - 1, son).text(),
              "hatalı model en altta ve notu var")
    r.kontrol("eşlendi" in t.item(0, son).text(), "sınıf farkı adla eşleniyor (not sütunu)",
              t.item(0, son).text())
    r.kontrol(t.item(0, 2).font().bold(), "mAP50-95 sütununun en iyisi vurgulu")

    cagri = {c["model"]: c for c in ultralytics.VAL_CAGRILARI if c.get("name", "") != "isinma"}
    r.kontrol(cagri.get("model_uc.pt", {}).get("data") == y,
              "sınıfları aynı olan model asıl veriyle ölçülüyor")
    ters_veri = cagri.get("model_ters.pt", {}).get("data", "")
    r.kontrol(ters_veri != y and ters_veri.endswith("data.yaml"),
              "sınıf sırası farklı model eşlenmiş veriyle ölçülüyor", ters_veri)
    r.kontrol(cagri.get("model_iki.pt", {}).get("imgsz") == 1280
              and cagri.get("model_uc.pt", {}).get("imgsz") == 640,
              "her model kendi eğitim imgsz'iyle ölçülüyor")
    r.kontrol(any(c.get("name") == "isinma" for c in ultralytics.VAL_CAGRILARI),
              "hız için ısınma turu atılıyor")

    st = w.sinif_tablo
    r.kontrol(st.rowCount() == 3 and st.columnCount() == 4,
              "sınıf tablosu: 3 sınıf × 3 geçerli model", f"{st.rowCount()}×{st.columnCount()}")
    rapor = w.rapor_kutu.toPlainText()
    r.kontrol("En iyi (mAP50-95): model_iki" in rapor, "rapor en iyi modeli söylüyor")

    klasor = w._raporlar.get("klasor", "")
    r.kontrol(os.path.isdir(klasor) and os.path.basename(klasor).startswith("kiyas_"),
              "koşu kendi klasörüne yazılıyor")
    for ad in ("rapor.csv", "rapor.txt", "rapor.html"):
        r.kontrol(os.path.exists(os.path.join(klasor, ad)), f"{ad} yazıldı")
    r.kontrol(os.path.exists(os.path.join(klasor, "model_iki", "confusion_matrix_normalized.png")),
              "doğrulama grafikleri model klasörüne kopyalandı")
    r.kontrol(w.rapor_btn.isEnabled(), "Raporu Aç düğmesi açıldı")
    with open(os.path.join(klasor, "rapor.csv"), encoding="utf-8") as f:
        satirlar = list(csv.DictReader(f))
    r.kontrol(any(s["sinif"] == "(tümü)" and s["model"] == "model_iki" for s in satirlar),
              "CSV özet satırı içeriyor")

    turlar = [k for a, k in yazilan]
    model_turlari = [k for k in turlar if k.get("etiketler", {}).get("tur") != "ozet"]
    ozet = [k for k in turlar if k.get("etiketler", {}).get("tur") == "ozet"]
    r.kontrol(len(model_turlari) == 3, "MLflow'a hatasız her model için bir tur",
              str(len(model_turlari)))
    r.kontrol(len(ozet) == 1 and any(str(d).endswith("rapor.html")
                                     for d in ozet[0].get("dosyalar") or []),
              "MLflow ÖZET turu HTML raporu taşıyor")
    if model_turlari:
        k = model_turlari[0]
        r.kontrol("kiyas_id" in k.get("etiketler", {}) and "map50_95" in k.get("metrikler", {}),
                  "turlar kiyas_id ve metrik taşıyor")
        r.kontrol(bool(k.get("seriler")) and bool(k.get("dosyalar")),
                  "MLflow'a epoch serileri ve grafik dosyaları gidiyor")
    w.close()


def kayit_kipi(r, SP, app, dk, yazilan):
    import ultralytics
    modeller = []
    for ad in ("kayit_uc.pt", "kayit_iki.pt", "kayit_kayitsiz.pt"):
        p = os.path.join(SP, "modeller", ad)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").close()
        modeller.append(p)
    yazilan.clear()
    ultralytics.VAL_CAGRILARI.clear()

    w = dk.MainWindow()
    w.modelleri_ekle(modeller)
    r.kontrol(w.start_btn.isEnabled(), "data.yaml olmadan da Başlat açık")
    r.kontrol(w._out_dir == os.path.join(SP, "modeller", "dogruluk_kiyasi"),
              "çıktı klasörü model klasöründen öneriliyor", w._out_dir)
    r.kontrol(not w.conf_spin.isEnabled(), "veri yokken ölçüm-özel ayarlar kapalı")
    w.mlflow_chk.setEnabled(True)
    w.mlflow_chk.setChecked(True)
    calistir(app, w)

    r.kontrol(not ultralytics.VAL_CAGRILARI, "veri yokken val çağrılmıyor")
    gecerli = [s for s in w._sonuclar if not s.get("hata")]
    r.kontrol(len(gecerli) == 2, "iki kayıtlı model kıyaslandı", str(len(gecerli)))
    iki = next((s for s in gecerli if s["etiket"] == "kayit_iki"), {})
    r.kontrol(iki.get("map") == 0.85 and iki.get("kaynak") == "egitim_kaydi",
              "mAP modelin içindeki eğitim kaydından geliyor")
    r.kontrol(iki.get("cikarim_ms", 0) > 0 and iki.get("imgsz") == 1280,
              "hız modelin kendi boyutunda ölçüldü")
    r.kontrol(abs((iki.get("param_m") or 0) - 3.0) < 1e-9, "parametre sayısı okunuyor")
    r.kontrol("veri_b" in iki.get("not", ""), "not sütunu eğitim verisini söylüyor")
    kayitsiz = next((s for s in w._sonuclar if s["etiket"] == "kayit_kayitsiz"), {})
    r.kontrol("eğitim kaydı yok" in kayitsiz.get("hata", ""),
              "kayıtsız model anlaşılır hata veriyor")
    rapor = w.rapor_kutu.toPlainText()
    r.kontrol("KENDİ val" in rapor, "rapor bunun birebir kıyas olmadığını söylüyor")
    html = os.path.join(w._raporlar.get("klasor", ""), "rapor.html")
    r.kontrol(os.path.exists(html) and "polyline" in open(html, encoding="utf-8").read(),
              "HTML raporda eğitim eğrisi var")
    model_turlari = [k for _a, k in yazilan if k.get("etiketler", {}).get("tur") != "ozet"]
    r.kontrol(len(model_turlari) == 2 and all(k.get("seriler") for k in model_turlari),
              "MLflow'a iki tur ve epoch serileri yazıldı")
    w.close()


def main() -> int:
    r = Rapor("Doğruluk Kıyası")
    SP = gecici("kiyas")
    app = QApplication.instance() or QApplication([])
    from boxify.araclar import dogruluk_kiyasi as dk
    # mlflow kurulu olsa da bu test depoya yazmasın
    yazilan = []
    dk.mlflow_kaydet = lambda *a, **k: (yazilan.append((a, k)), "MLflow: sahte")[1]
    try:
        saf_yardimcilar(r, SP)
        olcum_kipi(r, SP, app, dk, yazilan)
        kayit_kipi(r, SP, app, dk, yazilan)
    finally:
        shutil.rmtree(SP, ignore_errors=True)
    return r.bitir()


if __name__ == "__main__":
    sys.exit(main())
