# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""SAM 2 / SAM 3 ile video takibi — `KutuZinciri`nin güçlü karşılığı.

Optik akış (takip_akis.py) kutuyu komşu kareden komşu kareye taşır; hata birikir ve
nesne döner, biçim değiştirir ya da kısa süre kapanırsa zincir kopar. SAM 2
nesnenin kendisini hatırlar: ilk karedeki kutu ile son karelerin hafızasına
bakarak nesneyi yeniden bulur, kapanıp yeniden görünen nesneyi de tanır.

İkisi de `cekirdek.Takipci` portunu uygular, çağıran hangisinin çalıştığını
bilmek zorunda değil. Tek fark: nesne bir karede
görünmüyorsa SAM zinciri kopmaz, o kare için sonuç dönmez ve takip sürer.
`bitti` True olunca devam etmenin anlamı kalmamıştır.

ultralytics'in `SAM2VideoPredictor`ı yalnızca video dosyasından çalışıyor;
etiketlenen veri ise tek tek görsel. Burada tahminci kare kare elle sürülüyor.
"""

import os

import numpy as np

from .. import proje
from ..cekirdek import Takipci
from ..cekirdek.geometri import iou

MODEL_ADI = "sam2.1_b.pt"
MODEL_ADRESI = ("https://github.com/ultralytics/assets/releases/download/"
                "v8.4.0/" + MODEL_ADI)
MODEL_BOYUTU = 161935802          # bayt — yarım inen dosyayı ayırt etmek için

EN_FAZLA_KAYIP = 15               # üst üste bu kadar kare görünmezse takip biter
EN_AZ_GUVEN = 0.5                 # modelin "nesne bu karede var" olasılığı
SUPHE_GUVEN = 0.9                 # altı yazılır ama "gözden geçir" diye işaretlenir
SUPHE_ALAN = 1.6                  # kutu alanı bir karede bu kattan çok değişirse şüpheli
EN_AZ_ILK_ORTUSME = 0.5           # ilk karede maske ile çizilen kutu uyuşmalı


def model_yolu() -> str:
    return os.path.join(proje.AYAR_DIZIN, "modeller", MODEL_ADI)


def model_hazir() -> bool:
    try:
        return os.path.getsize(model_yolu()) == MODEL_BOYUTU
    except OSError:
        return False


# ── SAM 3 ────────────────────────────────────────────────────────────────────
# Meta ağırlığı ancak izin isteyene veriyor, bu yüzden SAM 2 gibi indirilemez:
# kullanıcı dosyayı kendisi indirir, burada yalnızca yeri hatırlanır (3 GB'lık
# dosya kopyalanmaz).

SAM3_SAYFASI = "https://huggingface.co/facebook/sam3"


def sam3_yolu() -> str:
    """Seçilmiş SAM 3 ağırlığı; yoksa ya da silinmişse ''."""
    for yol in (proje.ayar_oku("sam3_yolu", ""),
                os.path.join(proje.AYAR_DIZIN, "modeller", "sam3.pt")):
        if yol and os.path.isfile(yol):
            return yol
    return ""


def sam3_sec(yol: str):
    """Dosyayı doğrula ve hatırla; uygun değilse ValueError."""
    sam3_dogrula(yol)
    proje.ayar_yaz("sam3_yolu", os.path.abspath(yol))


def sam3_dogrula(yol: str):
    """Bu dosya video takibi yapabilen SAM 3 ağırlığı mı?

    ultralytics eksik ağırlığı sessizce geçiyor: yanlış dosya hata vermez,
    rastgele kutular üretir. O yüzden içeriğine burada bakılıyor.
    """
    import torch
    try:
        icerik = torch.load(yol, map_location="cpu", weights_only=True, mmap=True)
    except Exception as e:
        raise ValueError("Dosya okunamadı; indirme yarım kalmış olabilir.") from e
    if isinstance(icerik, dict) and isinstance(icerik.get("model"), dict):
        icerik = icerik["model"]
    adlar = [str(k) for k in icerik] if isinstance(icerik, dict) else []
    if any(a.startswith("tracker.model.") for a in adlar):
        raise ValueError("Bu SAM 3.1 dosyası; video takibi henüz desteklenmiyor. "
                         "sam3.pt dosyasını seç.")
    if not (any(a.startswith("tracker.maskmem_backbone") for a in adlar)
            and any(a.startswith("detector.") for a in adlar)):
        raise ValueError("Bu dosya SAM 3 ağırlığı değil. sam3.pt dosyasını seç.")


def zincir_ac(motor: str, ilk_kare, kutular):
    """'sam' ya da 'sam3' için takip zinciri."""
    return (Sam3Zinciri if motor == "sam3" else SamZinciri)(ilk_kare, kutular)


def kullanilabilir() -> bool:
    """ultralytics kurulu mu? (import etmeden — torch'u yüklemek saniyeler sürer)"""
    import importlib.util
    return importlib.util.find_spec("ultralytics") is not None


def model_indir(ilerleme=None, iptal=None):
    """Ağırlığı indir. ilerleme(inen, toplam) çağrılır; iptal() True ise durur.

    Önce geçici ada yazılır: yarım kalan indirme hazır model sanılmasın.
    """
    import urllib.request

    hedef = model_yolu()
    gecici = hedef + ".indiriliyor"
    os.makedirs(os.path.dirname(hedef), exist_ok=True)
    try:
        with urllib.request.urlopen(MODEL_ADRESI, timeout=30) as y, \
                open(gecici, "wb") as f:
            inen = 0
            while True:
                if iptal and iptal():
                    raise InterruptedError("indirme iptal edildi")
                parca = y.read(1 << 20)
                if not parca:
                    break
                f.write(parca)
                inen += len(parca)
                if ilerleme:
                    ilerleme(inen, MODEL_BOYUTU)
        if inen != MODEL_BOYUTU:
            raise OSError(f"indirme eksik kaldı ({inen}/{MODEL_BOYUTU} bayt)")
        os.replace(gecici, hedef)
    finally:
        if os.path.exists(gecici):
            os.remove(gecici)


def maske_kutusu(maske):
    """Maskeyi saran kutu; ana parçaya göre çok küçük lekeler sayılmaz.

    Tek bir yanlış piksel bile sarma kutusunu görüntünün öbür ucuna uzatır.
    Büyük parçaların hepsi alınır: nesnenin önünden el geçince maske ikiye
    bölünebiliyor.
    """
    import cv2
    m = np.asarray(maske, dtype=np.uint8)
    n, _etiket, ist, _merkez = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n <= 1:
        return None
    parcalar = ist[1:]
    alan = parcalar[:, cv2.CC_STAT_AREA]
    parcalar = parcalar[alan >= 0.1 * alan.max()]
    x1, y1 = parcalar[:, 0].min(), parcalar[:, 1].min()
    x2 = (parcalar[:, 0] + parcalar[:, 2]).max()
    y2 = (parcalar[:, 1] + parcalar[:, 3]).max()
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    return int(x1), int(y1), int(x2), int(y2)


class SamZinciri(Takipci):
    """Kutuları SAM 2 hafızasıyla kare kare taşır."""

    IMGSZ = 1024

    def __init__(self, ilk_kare, kutular, cihaz=None):
        self.kutular = [self._duzelt(k) for k in kutular]
        self.canli = list(range(len(self.kutular)))
        self.son_sebep = ""
        self.bitti = False
        self.supheli = False         # son adımın gözden geçirilmesi gerekiyor mu
        self._kayip = [0] * len(self.kutular)
        self._pay = {}               # indeks → çizilen kutunun maskeye göre payı
        self._boyut = ilk_kare.shape[:2]
        self._sira = 0
        self._t = self._hazirla(cihaz)
        self._t.inference_state = self._t._init_state(1 << 30)
        ilk = self._cikar(ilk_kare, np.array(self.kutular, dtype=np.float32))
        for i, (maske_k, _g) in enumerate(ilk):
            k = self.kutular[i]
            if maske_k is None or iou(maske_k, k) < EN_AZ_ILK_ORTUSME:
                # Model kutunun içinden başka bir şeyi seçti; taşımak
                # kullanıcının işaretlemediği nesneyi etiketlemek olurdu.
                self.canli.remove(i)
                self.son_sebep = "çizilen kutudaki nesne ayırt edilemedi"
                continue
            w, h = maske_k[2] - maske_k[0], maske_k[3] - maske_k[1]
            self._pay[i] = ((k[0] - maske_k[0]) / w, (k[1] - maske_k[1]) / h,
                            (k[2] - maske_k[2]) / w, (k[3] - maske_k[3]) / h)
        self.bitti = not self.canli

    @staticmethod
    def _duzelt(k):
        x1, y1, x2, y2 = (int(v) for v in k)
        return min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)

    @staticmethod
    def _tahminci():
        from ultralytics.models.sam import SAM2VideoPredictor
        return SAM2VideoPredictor, model_yolu()

    def _hazirla(self, cihaz):
        sinif, agirlik = self._tahminci()
        from .cikarim import kullanim_bildirimini_kapat
        kullanim_bildirimini_kapat()
        ayar = dict(model=agirlik, imgsz=self.IMGSZ, conf=0.25, verbose=False,
                    save=False, task="segment", mode="predict")
        if cihaz is not None:
            ayar["device"] = cihaz
        t = sinif(overrides=ayar)
        t.setup_model(None, verbose=False)
        t.imgsz = [self.IMGSZ, self.IMGSZ]
        t.model.set_imgsz((self.IMGSZ, self.IMGSZ))
        return t

    def birak(self):
        """Ekran kartı belleğini geri ver — ardından eğitim başlatılabilir."""
        self._t, self.bitti = None, True
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass

    def _cikar(self, kare, kutular=None):
        """Tek kareyi işle → her nesne için (maske kutusu | None, güven)."""
        import torch
        from types import SimpleNamespace

        t = self._t
        with torch.inference_mode():
            t.dataset = SimpleNamespace(mode="video", frame=self._sira)
            t.batch = ([""], [kare], [""])
            im = t.preprocess([kare])
            maskeler, _ = t.inference(im, bboxes=kutular)
            cikti = t.inference_state["output_dict"]
            kayit = (cikti["cond_frame_outputs"].get(self._sira)
                     or cikti["non_cond_frame_outputs"][self._sira])
            guven = torch.sigmoid(kayit["object_score_logits"].float()).flatten().tolist()
            h, w = kare.shape[:2]
            # Girdi sağdan/alttan doldurulmuş kare; dolguyu maskeden kırp
            oran = min(im.shape[2] / h, im.shape[3] / w)
            mh = round(h * oran) * maskeler.shape[1] / im.shape[2]
            mw = round(w * oran) * maskeler.shape[2] / im.shape[3]
            kirp = maskeler[:, :max(1, round(mh)), :max(1, round(mw))]
            buyuk = torch.nn.functional.interpolate(
                kirp[None].float(), size=(h, w), mode="bilinear")[0]
            ikili = (buyuk > 0).cpu().numpy()
        self._sira += 1
        return [(maske_kutusu(m), g) for m, g in zip(ikili, guven)]

    def adim(self, sonraki_kare):
        """Bir sonraki kareye geç. → [(indeks, kutu, guven), …]

        Boş liste zincirin bittiği anlamına gelmez; `bitti`ye bakılmalı.
        """
        if self.bitti:
            return []
        if sonraki_kare.shape[:2] != self._boyut:
            self.bitti, self.son_sebep = True, "kare boyutu değişti"
            return []
        h, w = self._boyut
        sonuc = []
        self.supheli = False
        cikan = self._cikar(sonraki_kare)
        for i in list(self.canli):
            maske_k, guven = cikan[i]
            if maske_k is None or guven < EN_AZ_GUVEN:
                self._kayip[i] += 1
                self.supheli = True      # karede bu nesnenin etiketi eksik kalıyor
                if self._kayip[i] >= EN_FAZLA_KAYIP:
                    self.canli.remove(i)
                    self.son_sebep = f"nesne {EN_FAZLA_KAYIP} karedir görünmüyor"
                continue
            # Kullanıcı kutuyu biraz geniş çizdiyse sonrakiler de öyle olsun
            mw, mh = maske_k[2] - maske_k[0], maske_k[3] - maske_k[1]
            p = self._pay[i]
            k = (max(0, round(maske_k[0] + p[0] * mw)), max(0, round(maske_k[1] + p[1] * mh)),
                 min(w, round(maske_k[2] + p[2] * mw)), min(h, round(maske_k[3] + p[3] * mh)))
            if k[2] - k[0] < 4 or k[3] - k[1] < 4:
                continue
            # Takip nesnenin bir parçasına ya da onu saran başka şeye atlayınca
            # güven yüksek kalıyor; ele veren, kutunun ani büyüyüp küçülmesi.
            e = self.kutular[i]
            oran = ((k[2] - k[0]) * (k[3] - k[1])
                    / max(1, (e[2] - e[0]) * (e[3] - e[1])))
            if (guven < SUPHE_GUVEN or self._kayip[i]
                    or not 1 / SUPHE_ALAN <= oran <= SUPHE_ALAN):
                self.supheli = True
            self._kayip[i] = 0
            self.kutular[i] = k
            sonuc.append((i, k, guven))
        self.bitti = not self.canli
        return sonuc


class Sam3Zinciri(SamZinciri):
    """Aynı takip, SAM 3 ağırlığıyla. Güven kuralları ve sonuç biçimi ortak."""

    IMGSZ = 1008                 # modelin sabit girdi boyutu (72 × 14)

    @staticmethod
    def _tahminci():
        try:
            from ultralytics.models.sam import SAM3VideoPredictor
        except ImportError as e:
            raise RuntimeError("SAM 3 için ultralytics güncellenmeli: "
                               "pip install -U ultralytics") from e
        yol = sam3_yolu()
        if not yol:
            raise RuntimeError("SAM 3 dosyası bulunamadı; yeniden seç.")
        return SAM3VideoPredictor, yol
