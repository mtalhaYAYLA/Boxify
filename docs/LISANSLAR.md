# Lisanslar — şirkette kullanmadan önce

Boxify'ın kendi kodu AGPL-3.0 lisanslıdır (`LICENSE`); kapalı kaynak kullanım için
ticari lisans alınabilir ([`TICARI-LISANS.md`](../TICARI-LISANS.md)). Kullandığı iki
kütüphanenin lisansı da ticari kullanımda belirleyicidir.
Bütün bileşenlerin listesi [`THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md),
lisansların tam metinleri [`LICENSES/`](../LICENSES/) içindedir. Aşağıda yalnızca
kararı etkileyenler var.

| Bileşen | Lisans | Ne demek |
|---|---|---|
| Boxify kodu | AGPL-3.0 ya da ticari | Dağıtılan ya da değiştirilip ağ üzerinden sunulan sürümün kaynağı açılır. Açmamak için ticari lisans gerekir. `v5.0.0` ve öncesi MIT kalır |
| Boxify adı ve logosu | Saklı | AGPL kapsamında değil: [`MARKA.md`](../MARKA.md) |
| `ultralytics` (YOLO, eğitim, export) | AGPL-3.0 | Dağıtılan ya da ağ üzerinden hizmet olarak sunulan yazılımın kaynak kodunu da açmayı gerektirir. Ultralytics, eğittiğin modelleri de bu kapsamda sayıyor |
| `PyQt5` (arayüz) | GPL v3 | Uygulamayı kapalı kaynak dağıtmaya izin vermez |
| SAM 3 ağırlığı (isteğe bağlı) | Meta'nın SAM License'ı | Boxify ile gelmez. Ticari kullanıma açık, ama askerî amaç, silah, nükleer ve casusluk kullanımı yasak; ağırlığı başkasına verirsen lisans metnini de eklemen gerekir |
| SAM 2 ağırlıkları, OpenCV, MLflow | Apache-2.0 | Ek yük getirmez |

## Hangi durumda ne gerekir

- **Uygulamayı kaynak koduyla birlikte paylaşmak:** kullanıcıya bu lisansları da
  ilet.
- **Kapalı kaynak satmak ya da müşterinin kapalı ürününe model koymak:**
  Boxify için ticari lisans, Ultralytics'ten Enterprise lisansı, Riverbank Computing'den ticari PyQt lisansı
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
