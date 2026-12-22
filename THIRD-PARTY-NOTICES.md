# Üçüncü taraf bileşenler

Boxify'ın özgün kaynak kodu [AGPL-3.0](LICENSE) ya da [ticari lisansla](TICARI-LISANS.md) sunulur. Aşağıdaki bileşenler kendi sahiplerine aittir ve
kendi lisanslarıyla kullanılır. **Hiçbiri bu depoda dağıtılmaz**; kurulumda ya da ilk kullanımda kendi
kaynağından iner. Tam lisans metinleri [`LICENSES/`](LICENSES/) klasöründedir.

Ultralytics (AGPL-3.0) ve PyQt5 (GPL-3.0) çalışma zamanında uygulamayla birleştiği için, uygulamanın
derlenmiş ya da bütünleşik dağıtımları AGPL-3.0 / GPL-3.0 hükümlerine tabidir; Boxify'ın ticari lisansı
bunu değiştirmez. Pratikte ne gerektiği:
[`docs/LISANSLAR.md`](docs/LISANSLAR.md).

## Zorunlu bileşenler

| Bileşen | Paket | Lisans |
|---|---|---|
| [Ultralytics](https://github.com/ultralytics/ultralytics) | `ultralytics`, `ultralytics-thop` | [AGPL-3.0](LICENSES/AGPL-3.0.txt) |
| [PyQt5](https://www.riverbankcomputing.com/software/pyqt/) | `PyQt5` | [GPL-3.0](LICENSES/GPL-3.0.txt) |
| Qt 5 kütüphaneleri | `PyQt5-Qt5` | [LGPL-3.0](LICENSES/LGPL-3.0.txt) |
| PyQt5-sip | `PyQt5-sip` | BSD-2-Clause |
| [OpenCV](https://github.com/opencv/opencv-python) | `opencv-python` | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| [NumPy](https://github.com/numpy/numpy) | `numpy` | BSD-3-Clause (bazı parçaları 0BSD, MIT, Zlib, CC0-1.0) |
| [PyTorch](https://github.com/pytorch/pytorch) | `torch`, `torchvision` | BSD-3-Clause (`torch` içinde Apache-2.0, MIT vb. parçalar var) |
| [PyYAML](https://github.com/yaml/pyyaml) | `PyYAML` | MIT |
| [timm](https://github.com/huggingface/pytorch-image-models) | `timm` | [Apache-2.0](LICENSES/Apache-2.0.txt) |

## İsteğe bağlı bileşenler

| Bileşen | Ne için | Lisans |
|---|---|---|
| [MLflow](https://github.com/mlflow/mlflow) (`mlflow`) | Deney kaydı | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| [ONNX](https://github.com/onnx/onnx) (`onnx`) | ONNX export | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) (`onnxruntime`), [OnnxSlim](https://github.com/inisis/OnnxSlim) | ONNX çalıştırma ve sadeleştirme | MIT |
| [OpenVINO](https://github.com/openvinotoolkit/openvino) (`openvino`) | OpenVINO export | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| NVIDIA TensorRT (`tensorrt`) | `.engine` export | NVIDIA'nın kendi lisansı (açık kaynak değil) |
| [Ultralytics CLIP](https://github.com/ultralytics/CLIP) (`clip`) | Metinle etiketleme | [AGPL-3.0](LICENSES/AGPL-3.0.txt) |
| [Pillow](https://github.com/python-pillow/Pillow) (`Pillow`) | Linux menü ikonu | MIT-CMU |

## Model ağırlıkları

| Ağırlık | Lisans |
|---|---|
| YOLO ve Ultralytics'in öbür hazır ağırlıkları | [AGPL-3.0](LICENSES/AGPL-3.0.txt) |
| [SAM 2](https://github.com/facebookresearch/sam2) | [Apache-2.0](LICENSES/Apache-2.0.txt) |
| [SAM 3](https://github.com/facebookresearch/sam3) (kullanıcı kendisi indirir) | [SAM License](https://github.com/facebookresearch/sam3/blob/main/LICENSE) — askerî amaç, silah, nükleer ve casusluk kullanımı yasak |

## Sistem bağımlılıkları

| Bileşen | Ne için | Lisans |
|---|---|---|
| [FFmpeg](https://ffmpeg.org/legal.html) | Video kesme, kare çıkarma (ayrı program olarak çağrılır) | LGPL-2.1+ / GPL-2.0+ (derlemeye göre değişir) |
| Hikrobot MVS SDK | Endüstriyel kamera | Üreticinin kendi lisansı (açık kaynak değil) |

Bu liste doğrudan kullanılan bileşenleri kapsar. Onların kendi alt bağımlılıkları kurulan sürüme göre
değişir; paketlenmiş bir sürüm dağıtmadan önce o ortamdaki paketlerin lisanslarını da çıkar.
