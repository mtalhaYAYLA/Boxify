"""Doğruluk Kıyası'nın Qt'den bağımsız kısmı: okuma, eşleme, ölçüm, rapor.

Pencere ve iş parçacığı `dogruluk_kiyasi.py`'de; burada yalnızca veriyle
uğraşan fonksiyonlar var, böylece arayüz açmadan sınanabiliyorlar.

İki kip:

* **ölçüm** — data.yaml verildi: her model aynı veride `val()` ile ölçülür.
* **eğitim kaydı** — data.yaml yok: ultralytics her `.pt`'nin içine eğitimin
  son doğrulama sonuçlarını (`train_metrics`) ve epoch epoch eğrilerini
  (`train_results`) yazar. Veri elde olmasa da bunlar kıyaslanabilir; ancak
  her model *kendi* eğitim setinin val bölümünde ölçülmüştür, bu yüzden
  rapor bunu açıkça söyler.
"""
import base64
import csv
import html
import os
import shutil
import time
from datetime import datetime

# (anahtar, başlık, büyük-olan-iyi-mi)
SUTUNLAR = [
    ("map50", "mAP50", True),
    ("map", "mAP50-95", True),
    ("kesinlik", "Kesinlik", True),
    ("duyarlilik", "Duyarlılık", True),
    ("f1", "F1", True),
    ("cikarim_ms", "Çıkarım (ms/görsel)", False),
]
# (anahtar, başlık) — vurgulanmayan, bilgi amaçlı sütunlar
KUNYE = [
    ("imgsz", "imgsz"),
    ("param_m", "Param. (M)"),
    ("boyut_mb", "Boyut (MB)"),
]
# Eğitim eğrisinde çizilen/MLflow'a giden seriler: (results.csv sütunu, ad)
EGITIM_SERILERI = [
    ("metrics/mAP50-95(B)", "egitim/map50_95"),
    ("metrics/mAP50(B)", "egitim/map50"),
    ("metrics/precision(B)", "egitim/kesinlik"),
    ("metrics/recall(B)", "egitim/duyarlilik"),
    ("train/box_loss", "egitim/box_kaybi"),
    ("val/box_loss", "egitim/val_box_kaybi"),
]
GRAFIK_ONCELIK = ("confusion_matrix_normalized.png", "BoxPR_curve.png",
                  "BoxF1_curve.png", "confusion_matrix.png")
RENKLER = ["#2e6da4", "#d9a62e", "#8e6bbf", "#3a9d8f", "#c4534a", "#6b7686",
           "#5b8fd1", "#a07a2c"]


# ─────────────────────────────────────────────── küçük yardımcılar

def _f1(p: float, r: float) -> float:
    return 2 * p * r / (p + r) if (p + r) > 0 else 0.0


def guvenli_ad(metin: str) -> str:
    ad = "".join(c if c.isalnum() or c in "-_." else "_" for c in str(metin))
    return ad.strip("._") or "model"


def _imgsz_sayi(deger, varsayilan=640) -> int:
    if isinstance(deger, (list, tuple)) and deger:
        deger = max(deger)
    try:
        return int(deger)
    except (TypeError, ValueError):
        return varsayilan


def veri_siniflari(yaml_yolu: str) -> dict:
    """data.yaml'daki sınıf adları → {id: ad}. Okunamazsa boş sözlük."""
    veri = _yaml_oku(yaml_yolu)
    adlar = veri.get("names") or {}
    if isinstance(adlar, list):
        return {i: str(a) for i, a in enumerate(adlar)}
    if isinstance(adlar, dict):
        try:
            return {int(k): str(v) for k, v in adlar.items()}
        except (TypeError, ValueError):
            return {}
    return {}


def _yaml_oku(yol: str) -> dict:
    try:
        import yaml
        with open(yol, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}


def sinif_uyumu(model_siniflari: dict, veri_siniflari_: dict) -> str:
    """Boş metin = birebir aynı. Değilse farkı anlatan kısa metin."""
    if not model_siniflari or not veri_siniflari_:
        return ""
    m = [model_siniflari[k] for k in sorted(model_siniflari)]
    v = [veri_siniflari_[k] for k in sorted(veri_siniflari_)]
    if m == v:
        return ""
    if sorted(m) == sorted(v):
        return "sınıf sırası veriden farklı"
    if len(m) != len(v):
        return f"sınıf sayısı farklı (model {len(m)}, veri {len(v)})"
    return "sınıf adları veriden farklı"


def etiketler_uret(yollar: list) -> list:
    """Model yollarından okunur, birbirinden ayrılan etiketler üretir.

    Eğitim çıktıları hep `…/<koşu>/weights/best.pt` adını taşıdığından
    yalnızca dosya adı ("best") kıyasta işe yaramaz; aynı ad tekrar ederse
    koşu klasörünün adı da eklenir ("egitim3/best").
    """
    kok = [os.path.splitext(os.path.basename(y))[0] for y in yollar]
    out = []
    for y, ad in zip(yollar, kok):
        if kok.count(ad) > 1:
            ust = os.path.dirname(os.path.abspath(y))
            if os.path.basename(ust) == "weights":
                ust = os.path.dirname(ust)
            ad = f"{os.path.basename(ust)}/{ad}"
        out.append(ad)
    gorulen, sonuc = {}, []
    for ad in out:
        gorulen[ad] = gorulen.get(ad, 0) + 1
        sonuc.append(ad if gorulen[ad] == 1 else f"{ad} ({gorulen[ad]})")
    return sonuc


# ─────────────────────────────────────────────── modelden okunanlar

def _mimari(model, args: dict):
    """Ağın tanım dosyasından mimari adı (yolo26n, yolov8s…).

    Eğitim argümanındaki "model" yanıltıcı olabiliyor: kaldığı yerden devam
    eden ya da kendi ağırlığından ince ayar yapılan eğitimde "last"/"best"
    yazıyor.
    """
    try:
        yaml_dosya = (getattr(model.model, "yaml", None) or {}).get("yaml_file")
        if yaml_dosya:
            return os.path.splitext(os.path.basename(str(yaml_dosya)))[0]
    except Exception:
        pass
    ad = os.path.splitext(os.path.basename(str(args.get("model") or "")))[0]
    return ad if ad and ad not in ("last", "best") else None


def model_kunyesi(model, yol: str) -> dict:
    """Boyut, parametre sayısı, eğitim boyutu ve eğitim verisi gibi bilgiler."""
    ckpt = getattr(model, "ckpt", None) or {}
    args = ckpt.get("train_args") or {}
    k = {
        "boyut_mb": os.path.getsize(yol) / 1e6 if os.path.exists(yol) else None,
        "imgsz_egitim": _imgsz_sayi(args.get("imgsz"), 0) or None,
        "mimari": _mimari(model, args),
        "egitim_verisi": args.get("data"),
        "epoch": args.get("epochs"),
        "tarih": str(ckpt.get("date") or "")[:10] or None,
        "param_m": None,
    }
    try:
        k["param_m"] = sum(p.numel() for p in model.model.parameters()) / 1e6
    except Exception:
        pass
    return k


def egitim_kaydi(ckpt: dict) -> dict:
    """`.pt` içindeki eğitim sonuçları: son metrikler + epoch serileri.

    Kayıt yoksa (ör. hazır COCO ağırlıkları) boş sözlük döner.
    """
    ckpt = ckpt or {}
    tm = ckpt.get("train_metrics") or {}
    tr = ckpt.get("train_results") or {}
    out = {}
    if tm.get("metrics/mAP50-95(B)") is not None:
        p = float(tm.get("metrics/precision(B)", 0.0))
        r = float(tm.get("metrics/recall(B)", 0.0))
        out["son"] = {
            "map50": float(tm.get("metrics/mAP50(B)", 0.0)),
            "map": float(tm["metrics/mAP50-95(B)"]),
            "kesinlik": p, "duyarlilik": r, "f1": _f1(p, r),
        }
    seriler = {}
    for sutun, ad in EGITIM_SERILERI:
        degerler = tr.get(sutun)
        if degerler:
            try:
                seriler[ad] = [float(x) for x in degerler]
            except (TypeError, ValueError):
                continue
    if seriler:
        out["seriler"] = seriler
    return out


def metrikleri_cikar(metrics) -> dict:
    """ultralytics DetMetrics → düz sözlük (Qt ve MLflow için)."""
    box = metrics.box
    p, r = float(box.mp), float(box.mr)
    hiz = dict(getattr(metrics, "speed", None) or {})
    names = dict(getattr(metrics, "names", None) or {})
    adetler = getattr(metrics, "nt_per_class", None)
    sinif = {}
    indeksler = getattr(box, "ap_class_index", None)   # numpy dizisi: `or` kullanma
    for j, c in enumerate([] if indeksler is None else list(indeksler)):
        cp, cr, ap50, ap = (float(x) for x in box.class_result(j))
        ad = str(names.get(int(c), int(c)))
        sinif[ad] = {"kesinlik": cp, "duyarlilik": cr, "map50": ap50, "map": ap}
        if adetler is not None and int(c) < len(adetler):
            sinif[ad]["ornek"] = int(adetler[int(c)])
    return {
        "map50": float(box.map50),
        "map": float(box.map),
        "kesinlik": p,
        "duyarlilik": r,
        "f1": _f1(p, r),
        "onisleme_ms": float(hiz.get("preprocess", 0.0)),
        "cikarim_ms": float(hiz.get("inference", 0.0)),
        "sonislem_ms": float(hiz.get("postprocess", 0.0)),
        "sinif": sinif,
    }


def hiz_olc(model, imgsz: int, cihaz=None, half=False, isinma=5, tekrar=20) -> float:
    """Tek görsel çıkarım süresi (ms, medyan). Veri gerektirmez.

    Her model kendi ısınmasını yapar; böylece listedeki sıra süreyi etkilemez.
    ultralytics sonucunda `speed` varsa onun "inference" değeri, yoksa duvar
    saati kullanılır.
    """
    import numpy as np
    bos = np.zeros((imgsz, imgsz, 3), dtype=np.uint8)
    kw = dict(imgsz=imgsz, verbose=False)
    if cihaz is not None:
        kw["device"] = cihaz
    if half:
        kw["half"] = True
    for _ in range(isinma):
        model.predict(source=bos, **kw)
    sureler = []
    for _ in range(tekrar):
        t0 = time.perf_counter()
        sonuc = model.predict(source=bos, **kw)
        gecen = (time.perf_counter() - t0) * 1000
        hiz = getattr(sonuc[0], "speed", None) if sonuc else None
        sureler.append(float(hiz["inference"]) if isinstance(hiz, dict) and "inference" in hiz
                       else gecen)
    sureler.sort()
    return sureler[len(sureler) // 2]


# ─────────────────────────────────────────────── sınıf eşleme

def _veri_coz(yaml_yolu: str) -> dict:
    """data.yaml'ı mutlak yollu bölümlere çöz.

    Mümkünse ultralytics'in kendi çözücüsü kullanılır (göreli `path`'i aynı
    kurallarla yorumlasın diye); yoksa yaml'ın klasörüne göre çözülür.
    """
    try:
        from ultralytics.data.utils import check_det_dataset
        return dict(check_det_dataset(yaml_yolu, autodownload=False))
    except Exception:
        pass
    veri = dict(_yaml_oku(yaml_yolu))
    kok = veri.get("path") or "."
    if not os.path.isabs(kok):
        kok = os.path.join(os.path.dirname(os.path.abspath(yaml_yolu)), kok)
    for bolum in ("train", "val", "test"):
        deger = veri.get(bolum)
        if deger is None:
            continue
        liste = deger if isinstance(deger, list) else [deger]
        cozulen = [x if os.path.isabs(x) else os.path.normpath(os.path.join(kok, x))
                   for x in map(str, liste)]
        veri[bolum] = cozulen if isinstance(deger, list) else cozulen[0]
    veri["path"] = kok
    return veri


def _etiket_klasoru(goruntu_klasoru: str) -> str:
    """ultralytics kuralı: yoldaki son /images/ → /labels/."""
    sa, sb = f"{os.sep}images{os.sep}", f"{os.sep}labels{os.sep}"
    yol = goruntu_klasoru.rstrip(os.sep) + os.sep
    if sa not in yol:
        raise ValueError(f"'{goruntu_klasoru}' yolunda 'images' klasörü yok")
    return sb.join(yol.rsplit(sa, 1)).rstrip(os.sep)


def eslemeli_veri_kur(yaml_yolu: str, bolum: str, model_adlari: dict,
                      hedef: str) -> tuple:
    """Etiketleri modelin sınıf sırasına çevrilmiş geçici bir veri görünümü kur.

    Neden: ultralytics tahmin edilen sınıf numarasını veri setindeki numarayla
    doğrudan karşılaştırır. Model "Leke"yi 1 numara, veri "Makine_1"i 1 numara
    biliyorsa ölçüm sessizce yanlış çıkar. Burada her etiket adı üzerinden
    modelin numarasına çevrilir; modelin bilmediği sınıfların kutuları
    değerlendirmeden çıkarılır (o sınıflar zaten tahmin edilemez).

    Görseller kopyalanmaz: bölüm klasörüne sembolik bağ verilir, yalnızca
    küçük etiket dosyaları yeniden yazılır.

    Dönen: (yeni_yaml_yolu, dışarıda_kalan_sınıf_adları)
    """
    veri_adlari = veri_siniflari(yaml_yolu)
    ad_to_model = {ad: i for i, ad in model_adlari.items()}
    ortak = [ad for ad in veri_adlari.values() if ad in ad_to_model]
    if not ortak:
        raise ValueError("model ile veri arasında ortak sınıf adı yok")
    disarida = [ad for ad in veri_adlari.values() if ad not in ad_to_model]

    veri = _veri_coz(yaml_yolu)
    kaynak = veri.get(bolum)
    if kaynak is None:
        raise ValueError(f"data.yaml'da '{bolum}' bölümü yok")
    kaynaklar = kaynak if isinstance(kaynak, list) else [kaynak]
    os.makedirs(hedef, exist_ok=True)
    yeni_bolumler = []
    for k, gor in enumerate(map(str, kaynaklar)):
        if not os.path.isdir(gor):
            raise ValueError(f"görsel listesi dosyası desteklenmiyor: {os.path.basename(gor)}")
        etk_kaynak = _etiket_klasoru(gor)
        parca = os.path.join(hedef, str(k))
        os.makedirs(os.path.join(parca, "labels"), exist_ok=True)
        os.symlink(os.path.abspath(gor), os.path.join(parca, "images"),
                   target_is_directory=True)
        for kok, _d, dosyalar in os.walk(etk_kaynak):
            for ad in dosyalar:
                if not ad.endswith(".txt"):
                    continue
                kaynak_dosya = os.path.join(kok, ad)
                goreli = os.path.relpath(kaynak_dosya, etk_kaynak)
                hedef_dosya = os.path.join(parca, "labels", goreli)
                os.makedirs(os.path.dirname(hedef_dosya), exist_ok=True)
                with open(kaynak_dosya, encoding="utf-8", errors="replace") as f, \
                        open(hedef_dosya, "w", encoding="utf-8") as g:
                    for satir in f:
                        p = satir.split()
                        if not p:
                            continue
                        try:
                            sinif_adi = veri_adlari[int(float(p[0]))]
                        except (ValueError, KeyError):
                            continue
                        if sinif_adi in ad_to_model:
                            g.write(" ".join([str(ad_to_model[sinif_adi])] + p[1:]) + "\n")
        yeni_bolumler.append(f"{k}/images")

    import yaml
    yeni = {"path": os.path.abspath(hedef), "train": yeni_bolumler, "val": yeni_bolumler,
            bolum: yeni_bolumler,
            "names": {int(i): str(a) for i, a in model_adlari.items()}}
    yeni_yaml = os.path.join(hedef, "data.yaml")
    with open(yeni_yaml, "w", encoding="utf-8") as f:
        yaml.safe_dump(yeni, f, allow_unicode=True, sort_keys=False)
    return yeni_yaml, disarida


def grafikleri_kopyala(kaynak: str, hedef: str) -> list:
    """val'in ürettiği grafikleri kalıcı klasöre al (geçici klasör silinir)."""
    if not kaynak or not os.path.isdir(kaynak):
        return []
    os.makedirs(hedef, exist_ok=True)
    out = []
    for ad in sorted(os.listdir(kaynak)):
        if ad.lower().endswith((".png", ".jpg")):
            shutil.copy2(os.path.join(kaynak, ad), os.path.join(hedef, ad))
            out.append(os.path.join(hedef, ad))
    return out


# ─────────────────────────────────────────────── değerlendirme ve rapor

def en_iyiler(sonuclar: list) -> dict:
    """Her sütun için en iyi modelin etiketi. Hatalı sonuçlar sayılmaz."""
    gecerli = [s for s in sonuclar if not s.get("hata")]
    out = {}
    for anahtar, _b, buyuk_iyi in SUTUNLAR:
        adaylar = [s for s in gecerli if s.get(anahtar) is not None]
        if len(adaylar) < 2:
            continue
        sec = max if buyuk_iyi else min
        out[anahtar] = sec(adaylar, key=lambda s: s[anahtar])["etiket"]
    return out


def _sirali(sonuclar: list) -> list:
    return sorted([s for s in sonuclar if not s.get("hata")], key=lambda s: -s["map"])


def kip_aciklamasi(kip: str) -> str:
    if kip == "kayit":
        return ("Veri seçilmedi: sayılar her modelin eğitim sonunda KENDİ val setinde "
                "ölçülüp .pt içine yazılan değerlerdir. Modeller farklı verilerle "
                "eğitildiyse bu birebir kıyas değildir; kesin karar için ortak bir "
                "test setiyle ölç.")
    return "Tüm modeller aynı veride, aynı ayarla ölçüldü."


def csv_yaz(sonuclar: list, yol: str):
    """Özet + sınıf bazında satırlar tek CSV'de (Excel'de süzülebilsin diye)."""
    with open(yol, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "sinif", "map50", "map50_95", "kesinlik", "duyarlilik",
                    "f1", "cikarim_ms", "imgsz", "param_m", "boyut_mb", "kaynak",
                    "not", "yol"])
        for s in sonuclar:
            if s.get("hata"):
                w.writerow([s["etiket"]] + [""] * 11 + ["HATA: " + s["hata"], s["yol"]])
                continue
            w.writerow([s["etiket"], "(tümü)", f"{s['map50']:.4f}", f"{s['map']:.4f}",
                        f"{s['kesinlik']:.4f}", f"{s['duyarlilik']:.4f}", f"{s['f1']:.4f}",
                        f"{s.get('cikarim_ms') or 0:.2f}", s.get("imgsz", ""),
                        f"{s['param_m']:.2f}" if s.get("param_m") else "",
                        f"{s['boyut_mb']:.1f}" if s.get("boyut_mb") else "",
                        s.get("kaynak", ""), s.get("not", ""), s["yol"]])
            for ad, d in s.get("sinif", {}).items():
                w.writerow([s["etiket"], ad, f"{d['map50']:.4f}", f"{d['map']:.4f}",
                            f"{d['kesinlik']:.4f}", f"{d['duyarlilik']:.4f}",
                            f"{_f1(d['kesinlik'], d['duyarlilik']):.4f}"] + [""] * 7)


def rapor_metni(sonuclar: list, cfg: dict) -> str:
    kip = cfg.get("kip", "olcum")
    L = ["═══ DOĞRULUK KIYASI RAPORU ═══"]
    if kip == "olcum":
        L.append(f"Veri: {cfg['veri']}   bölüm: {cfg['bolum']}")
        boyut = "her model kendi eğitim boyutunda" if cfg.get("model_imgsz") else f"imgsz={cfg['imgsz']}"
        L.append(f"Ayar: {boyut}  batch={cfg['batch']}  conf={cfg['conf']:g}  "
                 f"iou={cfg['iou']:g}  cihaz={cfg['cihaz_metin']}" + ("  FP16" if cfg.get("half") else ""))
    else:
        L.append("Kaynak: modellerin içindeki eğitim kaydı (veri seçilmedi)")
    L += [kip_aciklamasi(kip), ""]
    gecerli = _sirali(sonuclar)
    L.append(f"{'sıra':<5s}{'model':<24s}{'mAP50':>8s}{'mAP50-95':>10s}{'P':>8s}"
             f"{'R':>8s}{'F1':>8s}{'ms/görsel':>11s}{'imgsz':>7s}")
    for i, s in enumerate(gecerli, 1):
        L.append(f"{i:<5d}{s['etiket'][:23]:<24s}{s['map50']:>8.3f}{s['map']:>10.3f}"
                 f"{s['kesinlik']:>8.3f}{s['duyarlilik']:>8.3f}{s['f1']:>8.3f}"
                 f"{s.get('cikarim_ms') or 0:>11.1f}{str(s.get('imgsz', '')):>7s}")
    if len(gecerli) >= 2:
        bas, iki = gecerli[0], gecerli[1]
        L += ["", f"En iyi (mAP50-95): {bas['etiket']} — ikinciden "
                  f"{(bas['map'] - iki['map']) * 100:+.1f} puan önde."]
        if abs(bas["map"] - iki["map"]) < 0.005:
            L.append("Fark 0.5 puanın altında: gürültü sayılabilir; hız, sınıf "
                     "kapsamı ya da sınıf bazındaki farka göre seç.")
        hizlilar = [s for s in gecerli if s.get("cikarim_ms")]
        if hizlilar:
            hizli = min(hizlilar, key=lambda s: s["cikarim_ms"])
            if hizli is not bas and bas.get("cikarim_ms"):
                L.append(f"En hızlı: {hizli['etiket']} ({hizli['cikarim_ms']:.1f} ms/görsel, "
                         f"en iyiden {bas['cikarim_ms'] / hizli['cikarim_ms']:.1f}× hızlı).")

        # Sınıf kapsamı: bir modelin bilip ötekinin bilmediği sınıflar
        kumeler = {s["etiket"]: set(s.get("siniflar") or []) for s in gecerli}
        ortak = set.intersection(*kumeler.values()) if kumeler else set()
        for et, kume in kumeler.items():
            fazla = sorted(kume - ortak)
            if fazla:
                L.append(f"{et} şu sınıfları da tanıyor: {', '.join(fazla)}")

        siniflar = sorted({ad for s in gecerli for ad in s.get("sinif", {})})
        celisen = []
        for ad in siniflar:
            olan = [s for s in gecerli if ad in s.get("sinif", {})]
            if len(olan) < 2:
                continue
            kaz = max(olan, key=lambda s: s["sinif"][ad]["map"])
            if kaz is not bas:
                celisen.append(f"  {ad}: {kaz['etiket']} "
                               f"({kaz['sinif'][ad]['map']:.3f} > "
                               f"{bas['sinif'].get(ad, {}).get('map', 0):.3f})")
        if celisen:
            L += ["", "En iyi modelin geride kaldığı sınıflar (mAP50-95):"] + celisen

    notlar = [s for s in sonuclar if s.get("not") or s.get("uyari")]
    hatalar = [s for s in sonuclar if s.get("hata")]
    if notlar or hatalar:
        L += ["", "Notlar:"]
        for s in notlar:
            if s.get("not"):
                L.append(f"  • {s['etiket']}: {s['not']}")
            if s.get("uyari"):
                L.append(f"  ⚠ {s['etiket']}: {s['uyari']}")
        L += [f"  ✗ {s['etiket']}: {s['hata']}" for s in hatalar]
    return "\n".join(L)


# ─────────────────────────────────────────────── HTML rapor (tek dosya)

def _svg_cubuk(baslik: str, ogeler: list, bicim="{:.3f}", buyuk_iyi=True) -> str:
    """Yatay çubuk grafiği. ogeler: [(etiket, değer, renk)]."""
    ogeler = [o for o in ogeler if o[1] is not None]
    if not ogeler:
        return ""
    en_buyuk = max(v for _e, v, _r in ogeler) or 1.0
    en_iyi = (max if buyuk_iyi else min)(v for _e, v, _r in ogeler)
    sat, sol, gen = 30, 190, 360
    yuk = sat * len(ogeler) + 10
    p = [f'<svg viewBox="0 0 {sol + gen + 80} {yuk}" role="img" aria-label="{html.escape(baslik)}">']
    for i, (et, v, renk) in enumerate(ogeler):
        y = 5 + i * sat
        w = max(2.0, gen * v / en_buyuk)
        kalin = ' font-weight="700"' if v == en_iyi and len(ogeler) > 1 else ""
        p.append(f'<text x="{sol - 8}" y="{y + 17}" text-anchor="end" font-size="13"{kalin}>'
                 f'{html.escape(et[:26])}</text>')
        p.append(f'<rect x="{sol}" y="{y + 4}" width="{w:.1f}" height="18" rx="3" fill="{renk}"/>')
        p.append(f'<text x="{sol + w + 6:.1f}" y="{y + 17}" font-size="13"{kalin}>'
                 f'{bicim.format(v)}</text>')
    p.append("</svg>")
    return f'<div class="grafik"><h3>{html.escape(baslik)}</h3>{"".join(p)}</div>'


def _svg_cizgi(baslik: str, seriler: list) -> str:
    """Epoch eğrisi. seriler: [(etiket, [değerler], renk)]."""
    seriler = [s for s in seriler if s[1]]
    if not seriler:
        return ""
    W, H, sol, alt, ust, sag = 640, 260, 46, 28, 10, 12
    en_uzun = max(len(v) for _e, v, _r in seriler)
    tum = [x for _e, v, _r in seriler for x in v]
    lo, hi = min(tum), max(tum)
    if hi - lo < 1e-9:
        hi = lo + 1
    def xy(i, v):
        x = sol + (W - sol - sag) * (i / max(1, en_uzun - 1))
        y = ust + (H - ust - alt) * (1 - (v - lo) / (hi - lo))
        return f"{x:.1f},{y:.1f}"
    p = [f'<svg viewBox="0 0 {W} {H + 24 * len(seriler)}" role="img" aria-label="{html.escape(baslik)}">',
         f'<line x1="{sol}" y1="{H - alt}" x2="{W - sag}" y2="{H - alt}" stroke="#aab4c0"/>',
         f'<line x1="{sol}" y1="{ust}" x2="{sol}" y2="{H - alt}" stroke="#aab4c0"/>',
         f'<text x="{sol - 6}" y="{ust + 10}" text-anchor="end" font-size="11">{hi:.2f}</text>',
         f'<text x="{sol - 6}" y="{H - alt}" text-anchor="end" font-size="11">{lo:.2f}</text>',
         f'<text x="{W - sag}" y="{H - 8}" text-anchor="end" font-size="11">epoch {en_uzun}</text>']
    for k, (et, v, renk) in enumerate(seriler):
        noktalar = " ".join(xy(i, x) for i, x in enumerate(v))
        p.append(f'<polyline points="{noktalar}" fill="none" stroke="{renk}" stroke-width="2"/>')
        y = H + 16 + k * 24
        p.append(f'<rect x="{sol}" y="{y - 10}" width="14" height="4" fill="{renk}"/>'
                 f'<text x="{sol + 20}" y="{y - 4}" font-size="12">{html.escape(et)} '
                 f'(en iyi {max(v):.3f})</text>')
    p.append("</svg>")
    return f'<div class="grafik"><h3>{html.escape(baslik)}</h3>{"".join(p)}</div>'


def _gomulu_resim(yol: str, alt: str) -> str:
    try:
        with open(yol, "rb") as f:
            veri = base64.b64encode(f.read()).decode("ascii")
    except OSError:
        return ""
    tur = "jpeg" if yol.lower().endswith(".jpg") else "png"
    return (f'<figure><img alt="{html.escape(alt)}" src="data:image/{tur};base64,{veri}">'
            f'<figcaption>{html.escape(alt)}</figcaption></figure>')


def html_rapor(sonuclar: list, cfg: dict, yol: str) -> str:
    """Tek dosyalık sunum raporu: grafikler gömülü, e-postayla gönderilebilir."""
    kip = cfg.get("kip", "olcum")
    gecerli = _sirali(sonuclar)
    renk = {s["etiket"]: RENKLER[i % len(RENKLER)]
            for i, s in enumerate([s for s in sonuclar if not s.get("hata")])}
    en = en_iyiler(sonuclar)
    e = html.escape

    satirlar = []
    for s in gecerli:
        hucreler = [f'<td><span class="nokta" style="background:{renk[s["etiket"]]}"></span>'
                    f'{e(s["etiket"])}</td>']
        for anahtar, _b, _i in SUTUNLAR:
            v = s.get(anahtar)
            metin = "—" if v is None else (f"{v:.1f}" if anahtar.endswith("_ms") else f"{v:.3f}")
            sinif = ' class="eniyi"' if en.get(anahtar) == s["etiket"] else ""
            hucreler.append(f"<td{sinif}>{metin}</td>")
        hucreler.append(f"<td>{e(str(s.get('imgsz', '—')))}</td>")
        hucreler.append(f"<td>{s['param_m']:.2f}</td>" if s.get("param_m") else "<td>—</td>")
        hucreler.append(f"<td>{len(s.get('siniflar') or [])}</td>")
        satirlar.append("<tr>" + "".join(hucreler) + "</tr>")
    for s in sonuclar:
        if s.get("hata"):
            satirlar.append(f'<tr class="hata"><td>{e(s["etiket"])}</td>'
                            f'<td colspan="{len(SUTUNLAR) + 3}">✗ {e(s["hata"])}</td></tr>')
    bas = "".join(f"<th>{e(b)}</th>" for _a, b, _i in SUTUNLAR)
    tablo = (f"<table><tr><th>Model</th>{bas}<th>imgsz</th><th>Param. (M)</th>"
             f"<th>Sınıf</th></tr>{''.join(satirlar)}</table>")

    grafikler = [
        _svg_cubuk("mAP50-95 (yüksek iyi)", [(s["etiket"], s["map"], renk[s["etiket"]]) for s in gecerli]),
        _svg_cubuk("mAP50 (yüksek iyi)", [(s["etiket"], s["map50"], renk[s["etiket"]]) for s in gecerli]),
        _svg_cubuk("Çıkarım süresi, ms/görsel (düşük iyi)",
                   [(s["etiket"], s.get("cikarim_ms"), renk[s["etiket"]]) for s in gecerli],
                   "{:.1f} ms", buyuk_iyi=False),
        _svg_cizgi("Eğitim boyunca mAP50-95 (kendi val setinde)",
                   [(s["etiket"], (s.get("seriler") or {}).get("egitim/map50_95"), renk[s["etiket"]])
                    for s in gecerli]),
    ]

    sinif_html = ""
    siniflar = sorted({ad for s in gecerli for ad in s.get("sinif", {})})
    if siniflar and len(gecerli) >= 1:
        sat = []
        for ad in siniflar:
            degerler = [s["sinif"].get(ad, {}).get("map") for s in gecerli]
            mevcut = [d for d in degerler if d is not None]
            enb = max(mevcut) if len(mevcut) >= 2 else None
            hucre = "".join("<td>—</td>" if d is None else
                            f'<td{" class=eniyi" if d == enb else ""}>{d:.3f}</td>' for d in degerler)
            sat.append(f"<tr><td>{e(ad)}</td>{hucre}</tr>")
        sinif_html = ("<h2>Sınıf bazında mAP50-95</h2><table><tr><th>Sınıf</th>"
                      + "".join(f"<th>{e(s['etiket'])}</th>" for s in gecerli)
                      + "</tr>" + "".join(sat) + "</table>")

    kunye = []
    for s in gecerli:
        k = [("Dosya", os.path.basename(s["yol"])), ("Mimari", s.get("mimari")),
             ("Eğitim tarihi", s.get("tarih")), ("Epoch", s.get("epoch")),
             ("Eğitim imgsz", s.get("imgsz_egitim")),
             ("Boyut", f"{s['boyut_mb']:.1f} MB" if s.get("boyut_mb") else None),
             ("Eğitim verisi", s.get("egitim_verisi")),
             ("Sınıflar", ", ".join(s.get("siniflar") or []))]
        kunye.append(f'<div class="kart"><h3><span class="nokta" style="background:'
                     f'{renk[s["etiket"]]}"></span>{e(s["etiket"])}</h3><dl>'
                     + "".join(f"<dt>{e(a)}</dt><dd>{e(str(b))}</dd>" for a, b in k if b)
                     + "</dl></div>")

    resimler = []
    for s in gecerli:
        dosyalar = {os.path.basename(p): p for p in s.get("grafikler") or []}
        secilen = [dosyalar[a] for a in GRAFIK_ONCELIK if a in dosyalar][:2]
        if secilen:
            resimler.append(f"<h3>{e(s['etiket'])}</h3><div class='resimler'>"
                            + "".join(_gomulu_resim(p, f"{s['etiket']} — {os.path.basename(p)}")
                                      for p in secilen) + "</div>")

    metin = rapor_metni(sonuclar, cfg)
    ozet_satirlari = [l for l in metin.splitlines()
                      if l.startswith(("En iyi", "En hızlı", "Fark")) or "tanıyor" in l]
    belge = f"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Model Doğruluk Kıyası — {e(datetime.now().strftime('%d.%m.%Y %H:%M'))}</title>
<style>
body{{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#1f2733;max-width:1080px;
margin:24px auto;padding:0 20px;line-height:1.45;background:#fafbfc}}
h1{{font-size:24px;margin:0 0 4px}} h2{{font-size:18px;margin:28px 0 10px;border-bottom:1px solid #dde3ea;padding-bottom:4px}}
h3{{font-size:14px;margin:14px 0 6px}} .alt{{color:#6b7686;font-size:13px}}
.kutu{{background:#eef4fa;border-left:4px solid #2e6da4;padding:10px 14px;margin:14px 0;border-radius:4px}}
.uyari{{background:#fff6e0;border-left-color:#d9a62e}}
table{{border-collapse:collapse;width:100%;font-size:13px;background:#fff}}
th,td{{border:1px solid #dde3ea;padding:6px 8px;text-align:right}} th{{background:#f1f4f8}}
td:first-child,th:first-child{{text-align:left}} td.eniyi{{background:#dbe8f5;font-weight:700}}
tr.hata td{{color:#a33}} .nokta{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}}
.grafikler{{display:grid;grid-template-columns:1fr 1fr;gap:8px 28px}} svg{{width:100%;height:auto}}
svg text{{fill:#1f2733;font-family:inherit}}
.kartlar{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}}
.kart{{background:#fff;border:1px solid #dde3ea;border-radius:6px;padding:4px 14px 10px}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:2px 10px;font-size:12px;margin:0}}
dt{{color:#6b7686}} dd{{margin:0;word-break:break-all}}
.resimler{{display:grid;grid-template-columns:1fr 1fr;gap:12px}} img{{width:100%;border:1px solid #dde3ea}}
figure{{margin:0}} figcaption{{font-size:11px;color:#6b7686}}
pre{{background:#fff;border:1px solid #dde3ea;padding:10px;font-size:12px;overflow:auto;white-space:pre-wrap}}
@media (max-width:760px){{.grafikler,.resimler{{grid-template-columns:1fr}}}}
@media print{{body{{background:#fff}} h2{{break-after:avoid}}}}
</style></head><body>
<h1>Model Doğruluk Kıyası</h1>
<div class="alt">{e(datetime.now().strftime('%d.%m.%Y %H:%M'))} · {len(gecerli)} model ·
{"veri: " + e(os.path.basename(os.path.dirname(cfg['veri']) or cfg['veri'])) + " / " + e(cfg['bolum']) if kip == "olcum" else "eğitim kayıtlarından"} · Boxify</div>
<div class="kutu{' uyari' if kip == 'kayit' else ''}">{e(kip_aciklamasi(kip))}</div>
{"<div class='kutu'>" + "<br>".join(e(l) for l in ozet_satirlari) + "</div>" if ozet_satirlari else ""}
<h2>Özet</h2>{tablo}
<p class="alt">Vurgulu hücre: o sütunun en iyisi. Satırlar mAP50-95'e göre sıralı.</p>
<h2>Grafikler</h2><div class="grafikler">{''.join(g for g in grafikler if g)}</div>
{sinif_html}
<h2>Model künyeleri</h2><div class="kartlar">{''.join(kunye)}</div>
{"<h2>Doğrulama grafikleri</h2>" + "".join(resimler) if resimler else ""}
<h2>Ayrıntılı rapor</h2><pre>{e(metin)}</pre>
</body></html>"""
    with open(yol, "w", encoding="utf-8") as f:
        f.write(belge)
    return yol
