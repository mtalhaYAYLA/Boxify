"""Testler icin sahte ultralytics: gercek YOLO API'sinin kullanilan kismi."""
import os
import numpy as np

__version__ = "0.0-fake"


class _Tensor:
    def __init__(self, arr): self._a = np.asarray(arr)
    def cpu(self): return self
    def numpy(self): return self._a
    def tolist(self): return self._a.tolist()
    def argsort(self): return self._a.argsort()
    def __len__(self): return len(self._a)
    def __getitem__(self, i): return self._a[i]


class _Boxes:
    def __init__(self, cls, conf, xyxy):
        self.cls = _Tensor(cls); self.conf = _Tensor(conf); self.xyxy = _Tensor(xyxy)
    def __len__(self): return len(self.cls)


class _Results:
    def __init__(self, frame, boxes, names):
        self._frame = frame; self.boxes = boxes; self.names = names
        self.orig_shape = frame.shape[:2]
    def plot(self, labels=True, conf=True, **kw):
        out = self._frame.copy()
        out[0:4, 0:4] = (0, 255, 0)   # ciziim yapildigini belli eden iz
        return out


class YOLO:
    """Model dosyasinin adina gore farkli sinif kumesi ve tespit sayisi uretir."""

    def __init__(self, path):
        self.path = path
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        taban = os.path.basename(path)
        if "iki" in taban:
            self.names = {0: "kamyon", 1: "tir"}
        elif "bos" in taban:
            self.names = {}
        else:
            self.names = {0: "kamyon", 1: "tir", 2: "dorse"}
        self._sayac = 0

    def predict(self, source=None, conf=0.25, iou=0.45, imgsz=640, device=None,
                max_det=300, classes=None, half=False, agnostic_nms=False,
                verbose=False, **kw):
        frame = source
        h, w = frame.shape[:2]
        self._sayac += 1
        mevcut = sorted(self.names) or [0]
        izin = [c for c in mevcut if classes is None or c in classes]
        n = 0 if not izin else (self._sayac % 3) + 1
        cls, cfs, xyxy = [], [], []
        for k in range(n):
            c = izin[k % len(izin)]
            skor = 0.4 + 0.1 * (k % 5)
            if skor < conf:
                continue
            cls.append(c); cfs.append(skor)
            xyxy.append([10 + k * 5, 10, 10 + k * 5 + w // 4, 10 + h // 4])
        return [_Results(frame, _Boxes(np.array(cls, dtype=float),
                                       np.array(cfs, dtype=float),
                                       np.array(xyxy, dtype=float).reshape(-1, 4)),
                         self.names)]

    def val(self, data=None, split="val", project=None, name=None, **kw):
        """Doğrulama: dosya adına göre sabit, birbirinden farklı skorlar.

        "iki" adlı model genelde daha iyi ama "tir" sınıfında geride; "bozuk"
        adlı model hata fırlatır. Gerçek val gibi project/name klasörü açar.
        """
        if "bozuk" in os.path.basename(self.path):
            raise RuntimeError("bozuk model")
        if project:
            os.makedirs(os.path.join(project, name or "val"), exist_ok=True)
        self.son_val = dict(data=data, split=split, **kw)
        iyi = "iki" in os.path.basename(self.path)
        return _DetMetrics(self.names, iyi)


class _Metric:
    def __init__(self, siniflar, iyi):
        # sınıf başına (p, r, ap50, ap)
        self._satirlar = []
        for c in siniflar:
            taban = 0.8 if iyi else 0.5
            if c == 1:               # "tir": zayıf modelde daha iyi
                taban = 0.4 if iyi else 0.7
            self._satirlar.append((taban + 0.1, taban, taban + 0.2, taban))
        self.ap_class_index = np.array(siniflar, dtype=int)
        arr = np.array(self._satirlar) if self._satirlar else np.zeros((1, 4))
        self.mp, self.mr, self.map50, self.map = (float(x) for x in arr.mean(0))

    def class_result(self, i):
        return self._satirlar[i]


class _DetMetrics:
    def __init__(self, names, iyi):
        self.names = dict(names)
        self.box = _Metric(sorted(names), iyi)
        self.speed = {"preprocess": 0.5, "inference": 8.0 if iyi else 4.0,
                      "loss": 0.0, "postprocess": 1.0}
        self.nt_per_class = np.array([10 * (i + 1) for i in range(len(names))])


class _AcikSozluk(YOLO):
    """Metinle tespit eden modellerin sahtesi (YOLO-World / YOLOE).

    Gercek karsiliklari agirligi adindan indirebildigi icin, dosyanin diskte
    olmasi sart degil — sahte de ayni davraniyor.
    """

    def __init__(self, path):
        self.path = path
        self.names = {}
        self.verilen_siniflar = None
        self._sayac = 0

    def set_classes(self, classes, embeddings=None):
        self.verilen_siniflar = list(classes)
        self.names = {i: ad for i, ad in enumerate(classes)}
        self.verilen_gomme = embeddings


class YOLOWorld(_AcikSozluk):
    pass


class YOLOE(_AcikSozluk):
    def get_text_pe(self, classes):
        return [[0.0] * 4 for _ in classes]
