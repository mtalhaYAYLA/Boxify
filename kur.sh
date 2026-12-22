#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
# Boxify kurulumu.
#
#   ./kur.sh              — uygulamayı sistemin uygulama listesine kaydet
#   ./kur.sh ortam        — Python ortamını kur (conda varsa conda, yoksa venv)
#   ./kur.sh ortam venv   — ortamı zorla venv ile kur
#   ./kur.sh ortam conda  — ortamı zorla conda ile kur
#   ./kur.sh tam          — önce ortam, sonra uygulama kaydı
#   ./kur.sh kaldir       — uygulama kaydını geri al
#
# macOS  : ~/Applications/Boxify.app paketi üretir (Spotlight ve Launchpad görür,
#          Dock'a sabitlenebilir).
# Linux  : ~/.local/share/applications/boxify.desktop girdisi ve hicolor ikonu.
#
# Windows için bu dosya değil kur.bat kullanılır.
set -euo pipefail

DIZIN="$(cd "$(dirname "$0")" && pwd)"
ISLEM="${1:-kur}"
SECENEK="${2:-}"
ORTAM_ADI="${BOXIFY_ENV:-boxify}"
PY_SURUM="${BOXIFY_PY:-3.11}"


# ── Ortam kurulumu ───────────────────────────────────────────────────────────
# conda öncelikli: ultralytics/torch gibi paketlerin ikili bağımlılıklarını
# (özellikle CUDA'lı kurulumlarda) conda daha temiz çözüyor. conda yoksa
# aynı işi venv yapar; ikisi de aynı requirements.txt'i kurar.
conda_bul() {
    if command -v conda >/dev/null 2>&1; then
        command -v conda
        return 0
    fi
    local aday
    for aday in "$HOME/anaconda3/bin/conda" "$HOME/miniconda3/bin/conda" \
                "$HOME/miniforge3/bin/conda" "/opt/anaconda3/bin/conda" \
                "/opt/miniconda3/bin/conda" \
                "/opt/homebrew/Caskroom/miniforge/base/bin/conda"; do
        [[ -x "$aday" ]] && { printf '%s' "$aday"; return 0; }
    done
    return 1
}

ortam_conda() {
    local CONDA
    CONDA="$(conda_bul)" || return 1
    echo "conda: $CONDA"
    local KOK PY
    KOK="$("$CONDA" info --base)"
    PY="$KOK/envs/$ORTAM_ADI/bin/python"

    if [[ -x "$PY" ]]; then
        echo "Ortam zaten var: $ORTAM_ADI"
    else
        echo "conda ortamı oluşturuluyor: $ORTAM_ADI (python $PY_SURUM)"
        "$CONDA" create -y -n "$ORTAM_ADI" "python=$PY_SURUM" || return 1
    fi
    [[ -x "$PY" ]] || { echo "HATA: ortam oluştu ama python bulunamadı: $PY" >&2; return 1; }

    echo "Bağımlılıklar kuruluyor…"
    "$PY" -m pip install --upgrade pip >/dev/null
    "$PY" -m pip install -r "$DIZIN/requirements.txt" || return 1
    echo; "$PY" "$DIZIN/boxify.py" --denetle || true

    echo
    echo "Tamam: conda ortamı hazır → $ORTAM_ADI"
    echo "  Elle kullanmak için:  conda activate $ORTAM_ADI && python \"$DIZIN/boxify.py\""
    printf '%s' "$PY" > "$DIZIN/.boxify_python"
    return 0
}

ortam_venv() {
    local VENV="$DIZIN/.venv"
    local PY="$VENV/bin/python"
    if [[ ! -x "$PY" ]]; then
        local TABAN
        TABAN="$(command -v python3 || command -v python || true)"
        [[ -n "$TABAN" ]] || { echo "HATA: python3 bulunamadı." >&2; return 1; }
        echo "venv oluşturuluyor: $VENV"
        "$TABAN" -m venv "$VENV" || return 1
    else
        echo "venv zaten var: $VENV"
    fi
    echo "Bağımlılıklar kuruluyor…"
    "$PY" -m pip install --upgrade pip >/dev/null
    "$PY" -m pip install -r "$DIZIN/requirements.txt" || return 1
    echo; "$PY" "$DIZIN/boxify.py" --denetle || true
    echo
    echo "Tamam: venv hazır → $VENV"
    echo "  Elle kullanmak için:  source \"$VENV/bin/activate\" && python \"$DIZIN/boxify.py\""
    printf '%s' "$PY" > "$DIZIN/.boxify_python"
    return 0
}

ortam_kur() {
    case "$SECENEK" in
        conda)
            ortam_conda || { echo "HATA: conda ile kurulum başarısız." >&2; exit 1; } ;;
        venv)
            ortam_venv || { echo "HATA: venv ile kurulum başarısız." >&2; exit 1; } ;;
        "")
            if conda_bul >/dev/null 2>&1; then
                echo "conda bulundu, onunla kuruluyor (venv istersen: ./kur.sh ortam venv)"
                ortam_conda || { echo "conda başarısız, venv deneniyor…"; ortam_venv; }
            else
                echo "conda yok, venv ile kuruluyor"
                ortam_venv || exit 1
            fi ;;
        *)
            echo "Bilinmeyen seçenek: $SECENEK (conda | venv)" >&2; exit 1 ;;
    esac
    echo
    echo "Sırada: ./kur.sh   — uygulamayı uygulama listesine kaydeder"
}

# ── Python bul ───────────────────────────────────────────────────────────────
# Sıra: BOXIFY_PYTHON > o an etkin ortam > venv > conda ortamları > sistem.
# Eskiden burada iki ortam adı (truck_detect, a1b2) gömülüydü; başka bir
# makinede o adlar olmadığı için kurulum hiç çalışmıyordu.
#
# İki turlu arama yapılıyor. Birinci tur PyQt5 **ve** ultralytics arar: sadece
# PyQt5'i olan bir yorumlayıcı Boxify'ı açar ama sekiz araçtan beşi ilk
# tıklamada "eksik bağımlılık" hatası verir. Bu, conda kullananlarda tipik bir
# tuzak — `base` ortamında PyQt5 hazır gelir, ultralytics gelmez ve etkin ortam
# olduğu için ilk sırada seçilir. Hiçbiri ikisine birden sahip değilse ikinci
# turda PyQt5 yeterli sayılır, ama kullanıcı uyarılır.
adaylari_listele() {
    [[ -n "${BOXIFY_PYTHON:-}" ]] && echo "$BOXIFY_PYTHON"
    # './kur.sh ortam' kurduğu yorumlayıcıyı buraya yazar; kurulumun hemen
    # ardından uygulama kaydı yapılırken doğru ortam kendiliğinden seçilsin
    [[ -f "$DIZIN/.boxify_python" ]] && cat "$DIZIN/.boxify_python"
    [[ -n "${VIRTUAL_ENV:-}" ]] && echo "$VIRTUAL_ENV/bin/python"
    echo "$DIZIN/.venv/bin/python"
    [[ -n "${CONDA_PREFIX:-}" ]] && echo "$CONDA_PREFIX/bin/python"

    local kok env
    for kok in "$HOME/anaconda3/envs" "$HOME/miniconda3/envs" \
               "$HOME/miniforge3/envs" "/opt/anaconda3/envs" \
               "/opt/miniconda3/envs" "/opt/homebrew/Caskroom/miniforge/base/envs"; do
        [[ -d "$kok" ]] || continue
        for env in "$kok"/*/bin/python; do
            [[ -x "$env" ]] && echo "$env"
        done
    done
    command -v python3 || true
    command -v python || true
}

EKSIK_ULTRALYTICS=0

python_bul() {
    local aday
    while IFS= read -r aday; do
        [[ -n "$aday" && -x "$aday" ]] || continue
        if "$aday" -c "import PyQt5, ultralytics" >/dev/null 2>&1; then
            printf '%s' "$aday"
            return 0
        fi
    done < <(adaylari_listele)

    while IFS= read -r aday; do
        [[ -n "$aday" && -x "$aday" ]] || continue
        if "$aday" -c "import PyQt5" >/dev/null 2>&1; then
            EKSIK_ULTRALYTICS=1
            printf '%s' "$aday"
            return 0
        fi
    done < <(adaylari_listele)
    return 1
}

ultralytics_uyar() {
    [[ "$EKSIK_ULTRALYTICS" == "1" ]] || return 0
    echo
    echo "UYARI: Bu yorumlayıcıda ultralytics yok."
    echo "  Boxify açılır ama Oto Label, Eğitim, Hata Analizi, Model Karşılaştır"
    echo "  ve Model Export çalışmaz. Şununla tamamla:"
    echo "    $1 -m pip install -r \"$DIZIN/requirements.txt\""
}

# ── macOS ────────────────────────────────────────────────────────────────────
mac_kur() {
    local APP="$HOME/Applications/Boxify.app"
    if [[ "$ISLEM" == "kaldir" ]]; then
        rm -rf "$APP"
        echo "Boxify.app kaldırıldı."
        return 0
    fi

    local PY
    PY="$(python_bul)" || {
        echo "HATA: PyQt5 içeren bir python bulunamadı." >&2
        echo "Kur:  pip install -r \"$DIZIN/requirements.txt\"" >&2
        echo "Ya da kullanmak istediğin yorumlayıcıyı elle göster:" >&2
        echo "  BOXIFY_PYTHON=/yol/python ./kur.sh" >&2
        return 1
    }
    echo "Python: $PY"

    rm -rf "$APP"
    mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

    # Başlatıcı: .app içinden çalıştığı için çalışma dizinini kendisi ayarlar
    cat > "$APP/Contents/MacOS/Boxify" <<EOF
#!/bin/bash
cd "$DIZIN"
exec "$PY" "$DIZIN/boxify.py" "\$@"
EOF
    chmod +x "$APP/Contents/MacOS/Boxify"

    cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>              <string>Boxify</string>
    <key>CFBundleDisplayName</key>       <string>Boxify</string>
    <key>CFBundleIdentifier</key>        <string>com.boxify.app</string>
    <key>CFBundleVersion</key>           <string>4.3.0</string>
    <key>CFBundleShortVersionString</key><string>4.3.0</string>
    <key>CFBundlePackageType</key>       <string>APPL</string>
    <key>CFBundleExecutable</key>        <string>Boxify</string>
    <key>CFBundleIconFile</key>          <string>boxify</string>
    <key>NSHighResolutionCapable</key>   <true/>
    <key>LSMinimumSystemVersion</key>    <string>10.13</string>
    <key>NSCameraUsageDescription</key>
    <string>Boxify kamerayı kullanmaz; bu izin yalnızca video okuma kitaplıkları için tanımlıdır.</string>
</dict>
</plist>
EOF

    # İkon: png → kare → .icns (sips ve iconutil macOS'ta hazır gelir)
    if [[ -f "$DIZIN/ikon.png" ]] && command -v sips >/dev/null && command -v iconutil >/dev/null; then
        local GECICI
        GECICI="$(mktemp -d)"
        local SET="$GECICI/boxify.iconset"
        mkdir -p "$SET"
        sips -s format png "$DIZIN/ikon.png" --out "$GECICI/kare.png" >/dev/null 2>&1
        local boyut
        for boyut in 16 32 64 128 256 512; do
            sips -z $boyut $boyut "$GECICI/kare.png" \
                 --out "$SET/icon_${boyut}x${boyut}.png" >/dev/null 2>&1
            sips -z $((boyut * 2)) $((boyut * 2)) "$GECICI/kare.png" \
                 --out "$SET/icon_${boyut}x${boyut}@2x.png" >/dev/null 2>&1
        done
        iconutil -c icns "$SET" -o "$APP/Contents/Resources/boxify.icns" 2>/dev/null \
            || echo "Not: ikon dönüştürülemedi, varsayılan ikon kullanılacak."
        rm -rf "$GECICI"
    fi

    # Finder'ın yeni paketi hemen görmesi için damgayı tazele
    touch "$APP"
    ultralytics_uyar "$PY"
    echo
    echo "Tamam: $APP"
    echo "Launchpad ve Spotlight'ta 'Boxify' diye arayabilirsin."
    echo "Dock'a sabitlemek için uygulamayı açıp Dock ikonuna sağ tıkla → Seçenekler → Dock'ta Tut."
}

# ── Linux ────────────────────────────────────────────────────────────────────
linux_kur() {
    local MASAUSTU_DOSYA="$HOME/.local/share/applications/boxify.desktop"
    local IKON_HEDEF="$HOME/.local/share/icons/hicolor/512x512/apps/boxify.png"

    if [[ "$ISLEM" == "kaldir" ]]; then
        rm -f "$MASAUSTU_DOSYA" "$IKON_HEDEF"
        command -v update-desktop-database >/dev/null && \
            update-desktop-database "$HOME/.local/share/applications" || true
        echo "Boxify menüden kaldırıldı."
        return 0
    fi

    local PY
    PY="$(python_bul)" || {
        echo "HATA: PyQt5 içeren bir python bulunamadı." >&2
        echo "Kur:  pip install -r \"$DIZIN/requirements.txt\"" >&2
        echo "Ya da: BOXIFY_PYTHON=/yol/python ./kur.sh" >&2
        return 1
    }
    echo "Python: $PY"

    # İkonu kare 512x512 yapıp hicolor temasına kur — Show Apps önbelleği ancak
    # temalı ikonla güvenilir tazeleniyor (tam yol verilirse GNOME eskisini tutabiliyor)
    mkdir -p "$(dirname "$IKON_HEDEF")"
    if "$PY" -c "import PIL" >/dev/null 2>&1; then
        "$PY" - "$DIZIN/ikon.png" "$IKON_HEDEF" <<'PYEOF'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGBA")
k = max(im.size)
kare = Image.new("RGBA", (k, k), (0, 0, 0, 0))
kare.paste(im, ((k - im.width) // 2, (k - im.height) // 2))
kare.resize((512, 512), Image.LANCZOS).save(sys.argv[2])
PYEOF
    else
        # Pillow yoksa ikonu olduğu gibi kopyala — kurulum bunun için durmasın
        cp "$DIZIN/ikon.png" "$IKON_HEDEF"
        echo "Not: Pillow yok, ikon yeniden boyutlandırılmadı (pip install Pillow)."
    fi
    command -v gtk-update-icon-cache >/dev/null && \
        gtk-update-icon-cache -f -t --ignore-theme-index \
            "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

    mkdir -p "$(dirname "$MASAUSTU_DOSYA")"
    cat > "$MASAUSTU_DOSYA" <<EOF
[Desktop Entry]
Type=Application
Name=Boxify
GenericName=Nesne Tespiti Veri ve Model Atölyesi
Comment=Video kırpma, kare alma, oto/elle etiketleme, veri denetimi, eğitim, hata analizi, model karşılaştırma ve export — tek uygulama (TR/EN)
Exec="$PY" "$DIZIN/boxify.py"
Path=$DIZIN
Icon=boxify
Terminal=false
Categories=Development;Graphics;Science;
Keywords=yolo;etiket;label;dataset;train;export;boxify;
StartupNotify=true
EOF
    chmod +x "$MASAUSTU_DOSYA"

    command -v update-desktop-database >/dev/null && \
        update-desktop-database "$HOME/.local/share/applications" || true

    ultralytics_uyar "$PY"
    echo
    echo "Tamam: Boxify uygulama menüsüne kaydedildi → $MASAUSTU_DOSYA"
    echo "Menüde görünmezse oturumu yenilemen yeterli."
}

if [[ "$ISLEM" == "ortam" ]]; then
    ortam_kur
    exit 0
fi
if [[ "$ISLEM" == "tam" ]]; then
    ortam_kur
    echo
    ISLEM="kur"
fi

case "$(uname -s)" in
    Darwin) mac_kur ;;
    Linux)  linux_kur ;;
    MINGW*|MSYS*|CYGWIN*)
        echo "Windows'ta bu dosya değil kur.bat kullanılmalı:" >&2
        echo "  kur.bat          — kur" >&2
        echo "  kur.bat kaldir   — kaldır" >&2
        exit 1 ;;
    *)
        echo "Bilinmeyen işletim sistemi: $(uname -s)" >&2
        echo "Boxify'ı yine de şöyle çalıştırabilirsin: python \"$DIZIN/boxify.py\"" >&2
        exit 1 ;;
esac
