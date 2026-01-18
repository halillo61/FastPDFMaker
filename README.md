# 🚀 Fast PDF Maker

A lightweight, hybrid PDF tool designed for Linux. It combines the power of **LibreOffice** and **PyMuPDF** to merge, convert, and compress documents without losing quality.

![Logo](icon.png)

## 🌟 Features

* **Hybrid Engine:** Uses `img2pdf` for lossless image conversion and `LibreOffice` for perfect document rendering.
* **Smart Quality Control:**
    * **High:** Lossless merging (Original quality preserved).
    * **Standard:** Balanced compression (JPEG 85%).
    * **Low:** Optimized for email attachments.
* **Format Support:** PDF, JPG, PNG, DOCX, XLSX, PPTX, ODT, TXT.
* **Drag & Drop UI:** Fast, modern, and dark-themed interface.
* **Lightbox Preview:** View pages in high resolution before merging.

## 📦 Installation (Fedora/Linux)

1.  Download the latest release from the **Releases** page.
2.  Extract the folder.
3.  Run the installer script:
    ```bash
    chmod +x install.sh
    ./install.sh
    ```
4.  Launch **Fast PDF Maker** from your applications menu.

## 🔧 Requirements

* **LibreOffice:** Required for converting Office documents (.docx, .odt, .txt).
    * *Fedora:* `sudo dnf install libreoffice`
    * *Ubuntu:* `sudo apt install libreoffice`

## 🛠 Building from Source

If you want to build the binary yourself:

```bash
# Install dependencies
pip install -r requirements.txt
pip install pyinstaller

# Build
pyinstaller --noconsole --onefile --name "FastPDFMaker" --clean main.py
