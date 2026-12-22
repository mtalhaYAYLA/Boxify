# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Portlar — çekirdeğin dış dünyadan beklediği sözleşmeler.

Üç port var, çünkü değişebilen üç şey var: karenin nereden geldiği, tespiti
neyin yaptığı ve kutuyu sonraki kareye neyin taşıdığı. Etiket biçimi, veri
seti düzeni ve bölme gibi kurallar ise çekirdeğin kendisi.

Sözleşmeler bilerek küçük: bir kaynak yalnızca "aç, kare ver, kapat"
bilmek zorunda. Kamera SDK'sının onlarca ayarı adaptörün kendi işi;
çekirdeğe sızarsa yeni bir kaynak eklemek çekirdeği değiştirmek olur.
"""

from abc import ABC, abstractmethod
from typing import Dict, Iterator, List, Tuple

from .tipler import Kare, Tespit, KaynakBilgi


class KareKaynagi(ABC):
    """Kare üreten her şey: klasör, video dosyası, USB kamera, RTSP, SDK."""

    @abstractmethod
    def ac(self) -> KaynakBilgi:
        """Kaynağı hazırla ve kendini tanıt. Açılamazsa istisna fırlat."""

    @abstractmethod
    def kareler(self) -> Iterator[Kare]:
        """Kareleri sırayla üret. Canlı kaynakta bu üreteç bitmeyebilir."""

    @abstractmethod
    def kapat(self) -> None:
        """Kaynağı bırak. Çağrılmamış olsa bile yıkımda güvenli olmalı."""

    # Sözleşmenin bir parçası: `with` ile kullanılabilmesi. Canlı bir kamerayı
    # açık bırakmak, bir dosyayı açık bırakmakla aynı şey değil.
    def __enter__(self):
        self.bilgi = self.ac()
        return self

    def __exit__(self, *_):
        self.kapat()
        return False


class CikarimMotoru(ABC):
    """Kareden tespit üreten her şey: ultralytics, ham TensorRT, sahte motor."""

    # Son karenin süreleri (ms): preprocess / inference / postprocess.
    # Motor ölçmüyorsa boş kalır; çağıran buna hazır olmalı.
    son_hiz: Dict[str, float] = {}

    @abstractmethod
    def yukle(self) -> List[str]:
        """Modeli hazırla, sınıf adlarını döndür (`siniflar`a da yazılır)."""

    @property
    def adlar(self) -> Dict[int, str]:
        """{sınıf id: ad} — `yukle`den sonra anlamlı."""
        return dict(enumerate(getattr(self, "siniflar", [])))

    @abstractmethod
    def calistir(self, kare: Kare) -> List[Tespit]:
        """Tek kare için tespitleri döndür."""

    def kapat(self) -> None:
        """İsteğe bağlı: GPU belleğini bırak."""

    def __enter__(self):
        self.siniflar = self.yukle()
        return self

    def __exit__(self, *_):
        self.kapat()
        return False


class Takipci(ABC):
    """İlk karede çizilen kutuları sonraki karelere taşıyan her şey.

    Kurucu `(ilk_kare, kutular)` alır; kareler BGR, kutular (x1, y1, x2, y2)
    piksel. Kutular kurucudaki sıralarıyla (indeks) anılır.
    """

    canli: List[int]            # hâlâ izlenen kutuların indeksleri
    son_sebep: str = ""         # son bırakılan kutu neden bırakıldı
    supheli: bool = False       # son adım gözden geçirilmeli mi

    @abstractmethod
    def adim(self, sonraki_kare) -> List[Tuple[int, tuple, float]]:
        """Bir sonraki kareye geç → [(indeks, kutu, güven)].

        O karede bulunamayan kutu listede olmaz; tamamen bırakılan kutu ayrıca
        `canli`dan düşer. Emin olunmayan kutu zorlanmaz, bırakılır: yanlış
        etiket, eksik etiketten kötüdür.
        """

    def birak(self) -> None:
        """İsteğe bağlı: GPU belleğini geri ver."""
