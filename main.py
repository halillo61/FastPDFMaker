import sys
import threading
import socket
import time
import shutil
import os
from PyQt6.QtWidgets import QApplication, QMainWindow, QFileDialog, QMessageBox
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtGui import QIcon 
from PyQt6.QtCore import QUrl, Qt
from app import app

PORT = 5000
HOST = '127.0.0.1'

def check_server_ready(host, port, timeout=5):
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except: time.sleep(0.1)
    return False

def run_flask():
    import logging
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False)

class CustomWebEnginePage(QWebEnginePage):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window

    def acceptNavigationRequest(self, url, _type, isMainFrame):
        if url.scheme() == "app" and url.host() == "select-folder":
            self.main_window.open_folder_dialog()
            return False 
        return True 

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fast PDF Maker - Global Edition v1.0")
        self.resize(1280, 850)
        self.setStyleSheet("background-color: #121212;")
        
        # --- ICON SETUP ---
        # İkonun exe'nin yanında duracağını varsayıyoruz
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        # ------------------
        
        self.default_save_path = None
        self.check_dependencies()
        
        self.browser = QWebEngineView()
        self.custom_page = CustomWebEnginePage(self)
        self.browser.setPage(self.custom_page)
        self.browser.page().setBackgroundColor(Qt.GlobalColor.black)
        self.browser.page().profile().downloadRequested.connect(self.on_download)
        
        self.setCentralWidget(self.browser)
        self.load_app()

    def check_dependencies(self):
        if not (shutil.which('libreoffice') or shutil.which('soffice')):
            QMessageBox.warning(self, "Missing Component", 
                "LibreOffice not found on system.\n\n"
                "You can only process Images and existing PDFs.\n"
                "To convert Word/Office documents, please install LibreOffice.")

    def load_app(self):
        if check_server_ready(HOST, PORT):
            self.browser.setUrl(QUrl(f"http://{HOST}:{PORT}"))
        else:
            QMessageBox.critical(self, "Error", "Could not start local server.")
            sys.exit(1)

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if folder:
            self.default_save_path = folder
            safe_path = folder.replace('\\', '/')
            js_code = f"updatePathLabel('{safe_path}');"
            self.browser.page().runJavaScript(js_code)

    def on_download(self, download):
        suggested_name = download.suggestedFileName()
        if self.default_save_path:
            download.setDownloadDirectory(self.default_save_path)
            download.setDownloadFileName(suggested_name)
            download.accept()
        else:
            path, _ = QFileDialog.getSaveFileName(self, "Save PDF", suggested_name, "PDF Files (*.pdf)")
            if path:
                download.setDownloadDirectory(path.rsplit('/', 1)[0])
                download.setDownloadFileName(path.split('/')[-1])
                download.accept()

if __name__ == "__main__":
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    qt_app = QApplication(sys.argv)
    if not check_server_ready(HOST, PORT, timeout=3):
        print("Waiting for server...")
    window = MainWindow()
    window.show()
    sys.exit(qt_app.exec())