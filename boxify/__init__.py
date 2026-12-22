# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Boxify — YOLO veri hazırlama ve model yaşam döngüsü atölyesi.

Kendi nesnelerin için (balon, araç, ürün, kusur… ne olursa) veri seti
hazırlamanın dokuz aracını tek çatı altında toplar: video kırpma, kare alma,
oto etiket, elle etiket, veri denetimi, eğitim, hata analizi, model
karşılaştırma ve model export.

4.3.0: COCO / Pascal VOC içe aktarma + Labelapp'te takip destekli etiketleme
       (kutuyu sonraki karelere taşıma).
4.2.0: Dosya diyaloglarında yol hafızası + kurulum betiklerinin ortamı da
       kurabilmesi (conda öncelikli).
4.1.0: Açık/koyu tema seçimi (kenar çubuğundan, dil ile aynı yerde) +
       platform desteğinin üç sistemde eşitlenmesi.
4.0.0: Döngü uygulamanın içinde kapandı. Eğitim aracı (kendi modelinden ince
       ayar, cihaz seçimi, erken durdurma, canlı kayıp/mAP eğrisi, eğitim
       öncesi sızıntı denetimi) + veri seti birleştirme ve sınıf eşleme +
       Labelapp'in sızıntılı bölmesinin düzeltilmesi + platforma göre kurulum
       (macOS .app, Linux, Windows).
3.0.0: Model Karşılaştır aracı (aynı videoda 1-3 model, model başına sınıf ve
       çıkarım ayarı) + araç geçişlerindeki donmaların giderilmesi.
2.0.2: TR/EN arayüz dili desteği (boxify/dil.py eklentisi).
5.0.0: Çekirdek/adaptör (hexagonal) mimarisi — kare kaynağı ve çıkarım motoru
       port hâline geldi; canlı kamera (USB/RTSP/Hikrobot MVS) girişi, ilgi
       alanı (ROI), MLflow kaydı, dayanıklılık koşusu, Labelapp editörü.
"""

SURUM = "5.0.0"
UYGULAMA_ADI = "Boxify"
YAZAR = "Talha Yayla"


def _qt_eklenti_yolu():
    """PyQt5'in eklenti klasörünü QT_PLUGIN_PATH'e ekle (yalnızca ortam değişkeni).

    PyQt5 tekerleği kendi Qt kurulumunun yerini (QLibraryInfo) Latin-1 ile
    çözüyor: proje "01 Yardımcı Uygulamalar" gibi ASCII dışı harf içeren bir
    klasöre taşınınca yol "Yard?mc?" olarak bozuluyor, Qt platform
    eklentisini (xcb/offscreen/cocoa/windows) bulamıyor ve uygulama hiç
    açılmıyordu ("Could not find the Qt platform plugin"). Ortam değişkeni
    yerel kodlamayla (UTF-8) doğru çözüldüğü için yol buradan veriliyor.

    PyQt5 import EDİLMEZ — çekirdek arayüzden bağımsız kalmalı; yer yalnızca
    paket aranarak bulunur. Kullanıcının kendi QT_PLUGIN_PATH'i korunur.
    """
    import importlib.util
    import os

    try:
        spec = importlib.util.find_spec("PyQt5")
    except (ImportError, ValueError):
        return
    if spec is None or not spec.submodule_search_locations:
        return
    for kok in spec.submodule_search_locations:
        for ara in (("Qt5", "plugins"), ("Qt", "plugins")):
            yol = os.path.join(kok, *ara)
            if os.path.isdir(os.path.join(yol, "platforms")):
                mevcut = [p for p in os.environ.get("QT_PLUGIN_PATH", "").split(os.pathsep) if p]
                if yol not in mevcut:
                    os.environ["QT_PLUGIN_PATH"] = os.pathsep.join([yol] + mevcut)
                return


_qt_eklenti_yolu()
