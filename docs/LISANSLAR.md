# Lisanslar — şirkette kullanmadan önce

Boxify'ın kendi kodu MIT lisanslıdır (`LICENSE`). Çalışmak için kullandığı iki
kütüphanenin lisansı daha sıkıdır ve ticari kullanımda belirleyici olan odur.

| Bileşen | Lisans | Ne demek |
|---|---|---|
| Boxify kodu | MIT | Serbestçe kullanılır, değiştirilir, dağıtılır |
| `ultralytics` (YOLO, eğitim, export) | AGPL-3.0 | Dağıtılan ya da ağ üzerinden hizmet olarak sunulan yazılımın kaynak kodunu da açmayı gerektirir. Ultralytics, eğittiğin modelleri de bu kapsamda sayıyor |
| `PyQt5` (arayüz) | GPL v3 | Uygulamayı kapalı kaynak dağıtmaya izin vermez |
| SAM 3 ağırlığı (isteğe bağlı) | Meta'nın SAM License'ı | Boxify ile gelmez. Kullanmadan önce indirme sayfasındaki koşulları oku |
| SAM 2 ağırlıkları, OpenCV, MLflow | Apache-2.0 | Ek yük getirmez |

## Hangi durumda ne gerekir

- **Uygulamayı kaynak koduyla birlikte paylaşmak:** kullanıcıya bu lisansları da
  ilet.
- **Kapalı kaynak satmak ya da müşterinin kapalı ürününe model koymak:**
  Ultralytics'ten Enterprise lisansı, Riverbank Computing'den ticari PyQt lisansı
  gerekir.
- **Yalnızca şirket içinde kullanmak:** GPL/AGPL yükümlülükleri çoğunlukla dağıtımla
  başlar; ama Ultralytics ticari kullanım için Enterprise lisansı öneriyor. Yazılı
  olarak sormak en güvenlisi.

Bu sayfa hukuki görüş değildir; satış öncesi bir hukukçuya danış.

## Veri nereye gidiyor

Görseller, etiketler ve modeller bilgisayardan çıkmaz. `ultralytics` normalde
kullanım istatistiği gönderir (model dosyasının adı dahil); Boxify bunu kendi
içinde kapatır (`adaptorler/cikarim.py`). İnternete yalnızca hazır ağırlık
indirirken ve uzak bir MLflow adresi yazıldıysa ona bağlanılır.
