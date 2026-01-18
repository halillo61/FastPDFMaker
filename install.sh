#!/bin/bash

# Renkler
GREEN='\033[0;32m'
NC='\033[0m'

echo -e "${GREEN}Fast PDF Maker (Global Edition) Installing...${NC}"

# 1. Tanımlar
INSTALL_DIR="$HOME/Apps/FastPDFMaker"
BIN_SRC="dist/FastPDFMaker"
ICON_SRC="icon.png"

# 2. Klasör oluştur
mkdir -p "$INSTALL_DIR"

# 3. Dosyaları Kopyala
if [ -f "$BIN_SRC" ]; then
    echo "Copying binary..."
    cp "$BIN_SRC" "$INSTALL_DIR/"
else
    echo "ERROR: '$BIN_SRC' not found! Run pyinstaller first."
    exit 1
fi

if [ -f "$ICON_SRC" ]; then
    echo "Copying icon..."
    cp "$ICON_SRC" "$INSTALL_DIR/"
else
    echo "WARNING: icon.png not found. Using generic icon."
fi

# 4. Desktop Entry Oluştur
echo "Creating menu shortcut..."
cat <<EOF > ~/.local/share/applications/fastpdfmaker.desktop
[Desktop Entry]
Version=1.0
Type=Application
Name=Fast PDF Maker
Comment=Professional PDF Tool
Exec=$INSTALL_DIR/FastPDFMaker
Icon=$INSTALL_DIR/icon.png
Categories=Office;Utility;
Terminal=false
StartupWMClass=FastPDFMaker
EOF

# 5. İzinler ve Güncelleme
chmod +x "$INSTALL_DIR/FastPDFMaker"
update-desktop-database ~/.local/share/applications/

echo -e "${GREEN}Installation Complete! You can find 'Fast PDF Maker' in your menu.${NC}"
