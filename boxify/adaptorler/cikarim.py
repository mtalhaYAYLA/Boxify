# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Çıkarım motoru adaptörleri — modele açılan tek kapı.

Tespit isteyen araç `motor_ac(...)` ile bir `CikarimMotoru` alır ve hangi
motorun çalıştığını bilmez. Eğitim, `val()` ile ölçüm ve biçim dönüştürme ise
ultralytics'in kendi işleri; başka bir kütüphanede karşılıkları yok. Onları
portun arkasına saklamak hiçbir şeyi değiştirilebilir yapmazdı, o yüzden o üç
araç ham modeli `yolo_ac(...)` ile buradan açar.

ultralytics ve torch ilk kullanımda import edilir: saniyeler sürüyorlar.
"""

import os
from typing import Dict, List

from .. import proje
from ..cekirdek import Kare, Tespit, CikarimMotoru


def kullanim_bildirimini_kapat():
    """ultralytics'in kullanım istatistiği göndermesini bu süreçte kapat.

    Açıkken her eğitim ve çıkarımda model dosyasının adı, donanım ve sürüm
    bilgisi Google Analytics'e gider. Müşteri adı taşıyan bir model dosyası
    için bu kabul edilemez. Kullanıcının genel ultralytics ayarı değişmez.
    """
    try:
        from ultralytics.utils.events import events
        events.enabled = False
    except Exception:
        pass


def _agirlik_yeri(ad: str) -> str:
    """Hazır ağırlık adı ('yolo11n.pt') → indirileceği sabit yer.

    ultralytics çalışma klasörüne indirir: menüden açılınca orası rastgele,
    kurumsal bilgisayarda çoğu zaman yazılamaz bir yer.
    """
    if os.path.dirname(ad) or os.path.exists(ad) or ad not in indirilebilir_agirliklar():
        return ad
    klasor = os.path.join(proje.AYAR_DIZIN, "modeller")
    os.makedirs(klasor, exist_ok=True)
    return os.path.join(klasor, ad)


def bellek_bosalt():
    """Biten eğitimin ekran kartında tuttuğu belleği geri ver."""
    import gc
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def yolo_ac(model_yolu: str, istem: List[str] = None):
    """Ham ultralytics modeli. `istem` verilirse metinle tespit eden model.

    Metinle tespitte sınıf adlarını gömmek için CLIP gerekiyor; ultralytics onu
    ilk kullanımda kendisi kuruyor (~340 MB). Aynı işi yapan Grounding DINO
    transformers ve ayrı bir çeviri modeli getirirdi.
    """
    kullanim_bildirimini_kapat()
    model_yolu = _agirlik_yeri(model_yolu)
    if not istem:
        from ultralytics import YOLO
        return YOLO(model_yolu)
    if "yoloe" in os.path.basename(model_yolu).lower():
        from ultralytics import YOLOE
        model = YOLOE(model_yolu)
        try:
            model.set_classes(istem, model.get_text_pe(istem))
        except Exception:
            model.set_classes(istem)
    else:
        from ultralytics import YOLOWorld
        model = YOLOWorld(model_yolu)
        model.set_classes(istem)
    return model


def sinif_adlari(model) -> Dict[int, str]:
    """Ham modelin sınıf adları → {id: ad}"""
    return {int(k): str(v) for k, v in dict(model.names or {}).items()}


def indirilebilir_agirliklar() -> List[str]:
    """ultralytics'in adından indirebildiği .pt dosyaları; kurulu değilse []."""
    try:
        from ultralytics.utils.downloads import GITHUB_ASSETS_NAMES
        return [a for a in GITHUB_ASSETS_NAMES if a.endswith(".pt")]
    except Exception:
        return []


def veri_cozumle(yaml_yolu: str):
    """data.yaml'ı ultralytics'in kendi kurallarıyla çöz; olmazsa None."""
    try:
        from ultralytics.data.utils import check_det_dataset
        return dict(check_det_dataset(yaml_yolu, autodownload=False))
    except Exception:
        return None


def cpu_is_parcacigi(sayi: int):
    """Çıkarımın kullanacağı CPU iş parçacığı sayısı."""
    import torch
    torch.set_num_threads(sayi)


class UltralyticsMotoru(CikarimMotoru):
    """Her platformda çalışan varsayılan motor."""

    def __init__(self, model_yolu: str, conf: float = 0.25, iou: float = 0.45,
                 imgsz: int = 640, cihaz=None, istem: List[str] = None,
                 en_fazla: int = 300, sinif_suzgeci: List[int] = None,
                 sinifsiz_nms: bool = False, half: bool = False):
        self.model_yolu = model_yolu
        self.istem = list(istem or [])
        self.sinif_suzgeci = list(sinif_suzgeci or [])
        self._ayar = dict(conf=conf, iou=iou, imgsz=imgsz, device=cihaz,
                          max_det=en_fazla)
        # Yalnızca istenince gönderilir: ultralytics 8.4 `half` için kapalıyken
        # bile her çağrıda "deprecated" uyarısı basıyor.
        if sinifsiz_nms:
            self._ayar["agnostic_nms"] = True
        if half:
            self._ayar["half"] = True
        self._model = None
        self._adlar: Dict[int, str] = {}
        self.siniflar: List[str] = []
        self.son_hiz = {}

    @property
    def adlar(self) -> Dict[int, str]:
        return dict(self._adlar)

    def yukle(self) -> List[str]:
        self._model = yolo_ac(self.model_yolu, self.istem)
        self._adlar = (dict(enumerate(self.istem)) if self.istem
                       else sinif_adlari(self._model))
        self.siniflar = [self._adlar[i] for i in sorted(self._adlar)]
        return self.siniflar

    def calistir(self, kare: Kare) -> List[Tespit]:
        if self._model is None:
            self.yukle()
        sonuc = self._model.predict(
            source=kare.goruntu, classes=self.sinif_suzgeci or None,
            verbose=False, **self._ayar)[0]
        self.son_hiz = dict(getattr(sonuc, "speed", None) or {})
        kutular = sonuc.boxes
        if kutular is None or not len(kutular):
            return []
        xyxy = kutular.xyxy.cpu().numpy()
        sinif = kutular.cls.cpu().numpy().astype(int)
        guven = kutular.conf.cpu().numpy()
        return [Tespit(float(a), float(b), float(c), float(d), int(s), float(g),
                       self._adlar.get(int(s), str(s)))
                for (a, b, c, d), s, g in zip(xyxy, sinif, guven)]

    def kapat(self) -> None:
        self._model = None


class TensorRTMotoru(CikarimMotoru):
    """Ham TensorRT motoru — ultralytics katmanı olmadan.

    Bütün GPU tamponları bir kez ayrılır, döngüde yeni ayırma yapılmaz;
    execute_async_v3 + tek stream ile çalışır. Gecikme dalgalanmasını (jitter)
    düşük tutmanın yolu bu.

    DENEYSEL, kendiliğinden seçilmez (`motor_ac(..., ham_tensorrt=True)`).
    Gerçek kartta doğrulanmadı ve iki eksiği biliniyor: üst üste binen
    kutuları elemiyor (NMS yok; motor NMS'siz dışa aktarıldıysa aynı nesne
    defalarca çıkar) ve kareyi oranını korumadan sıkıştırıyor. Kullanmadan önce
    çıktısını ultralytics motoruyla kıyaslayın.
    """

    def __init__(self, motor_yolu: str, imgsz: int = 640, conf: float = 0.25,
                 cihaz: int = 0, siniflar: List[str] = None):
        self.motor_yolu = motor_yolu
        self.imgsz = imgsz
        self.conf = conf
        self.cihaz = cihaz
        self.siniflar = list(siniflar or [])
        self._motor = None
        self._torch = None

    @staticmethod
    def kullanilabilir() -> bool:
        import importlib.util
        return (importlib.util.find_spec("tensorrt") is not None
                and importlib.util.find_spec("torch") is not None)

    def yukle(self) -> List[str]:
        if not self.kullanilabilir():
            raise RuntimeError(
                "TensorRT motoru için tensorrt ve torch gerekiyor.\n"
                "Bu yol yalnızca NVIDIA donanımında kullanılabilir; diğer "
                "platformlarda ultralytics motorunu kullanın.")
        import tensorrt as trt
        import torch

        self._torch = torch
        cihaz = torch.device(f"cuda:{self.cihaz}")
        torch.cuda.init()

        kayitci = trt.Logger(trt.Logger.WARNING)
        with open(self.motor_yolu, "rb") as f, trt.Runtime(kayitci) as runtime:
            # ultralytics .engine biçimi: [4B meta uzunluğu][JSON meta][motor]
            meta_uzunluk = int.from_bytes(f.read(4), byteorder="little")
            meta_ham = f.read(meta_uzunluk)
            motor = runtime.deserialize_cuda_engine(f.read())
        if motor is None:
            raise RuntimeError(f"Motor çözülemedi: {self.motor_yolu}")

        if not self.siniflar:
            try:
                import json
                meta = json.loads(meta_ham.decode("utf-8"))
                adlar = meta.get("names") or {}
                self.siniflar = [adlar[k] for k in sorted(adlar, key=int)]
            except Exception:
                self.siniflar = []

        tip_esleme = {
            trt.DataType.FLOAT: torch.float32, trt.DataType.HALF: torch.float16,
            trt.DataType.INT8: torch.int8, trt.DataType.INT32: torch.int32,
        }
        baglam = motor.create_execution_context()
        tamponlar, girdi_adi, cikti_adi = {}, None, None
        for i in range(motor.num_io_tensors):
            ad = motor.get_tensor_name(i)
            tip = tip_esleme[motor.get_tensor_dtype(ad)]
            bicim = tuple(motor.get_tensor_shape(ad))
            if motor.get_tensor_mode(ad) == trt.TensorIOMode.INPUT:
                baglam.set_input_shape(ad, bicim)
                girdi_adi = ad
            else:
                cikti_adi = ad
            t = torch.empty(bicim, dtype=tip, device=cihaz)
            tamponlar[ad] = t
            baglam.set_tensor_address(ad, t.data_ptr())

        self._motor = {
            "motor": motor, "baglam": baglam, "tamponlar": tamponlar,
            "girdi": girdi_adi, "cikti": cikti_adi, "cihaz": cihaz,
            "stream": torch.cuda.Stream(device=cihaz),
        }
        return self.siniflar

    def calistir(self, kare: Kare) -> List[Tespit]:
        if self._motor is None:
            self.yukle()
        import cv2
        torch = self._torch
        m = self._motor

        y0, g0 = kare.goruntu.shape[:2]
        girdi = m["tamponlar"][m["girdi"]]
        _b, _c, yh, gh = girdi.shape
        kucuk = cv2.resize(kare.goruntu, (gh, yh))
        rgb = cv2.cvtColor(kucuk, cv2.COLOR_BGR2RGB)
        t = torch.from_numpy(rgb).to(m["cihaz"]).permute(2, 0, 1).float() / 255.0
        girdi.copy_(t.unsqueeze(0).to(girdi.dtype))

        with torch.cuda.stream(m["stream"]):
            m["baglam"].execute_async_v3(m["stream"].cuda_stream)
        m["stream"].synchronize()

        ham = m["tamponlar"][m["cikti"]]
        return self._coz(ham, g0 / gh, y0 / yh)

    def _coz(self, ham, olcek_x: float, olcek_y: float) -> List[Tespit]:
        """(1, 4+sınıf, N) biçimindeki YOLO çıktısını tespitlere çevir."""
        t = ham[0] if ham.ndim == 3 else ham
        if t.shape[0] < t.shape[1]:
            t = t.transpose(0, 1)          # (N, 4+sınıf)
        kutu = t[:, :4]
        skor = t[:, 4:]
        en_iyi = skor.max(dim=1)
        secim = en_iyi.values > self.conf
        kutu = kutu[secim].float().cpu().numpy()
        guven = en_iyi.values[secim].float().cpu().numpy()
        sinif = en_iyi.indices[secim].cpu().numpy()
        tespitler = []
        for (cx, cy, g, y), s, c in zip(kutu, sinif, guven):
            tespitler.append(Tespit(
                float((cx - g / 2) * olcek_x), float((cy - y / 2) * olcek_y),
                float((cx + g / 2) * olcek_x), float((cy + y / 2) * olcek_y),
                int(s), float(c),
                self.siniflar[int(s)] if int(s) < len(self.siniflar) else str(int(s))))
        return tespitler

    def kapat(self) -> None:
        self._motor = None


def motor_ac(model_yolu: str, ham_tensorrt: bool = False, **ayar) -> CikarimMotoru:
    """Model dosyası için çıkarım motoru.

    ayar: `UltralyticsMotoru`nun kurucu parametreleri. `.engine` dosyasını da
    ultralytics açar; ham TensorRT yolu denenmediği için bilerek istenmeli.
    """
    if ham_tensorrt and os.path.splitext(model_yolu)[1].lower() == ".engine" \
            and TensorRTMotoru.kullanilabilir():
        return TensorRTMotoru(model_yolu, imgsz=ayar.get("imgsz", 640),
                              conf=ayar.get("conf", 0.25))
    return UltralyticsMotoru(model_yolu, **ayar)
