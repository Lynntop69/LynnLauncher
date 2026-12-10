import json
import os
import subprocess
import sys
import urllib.request
import webbrowser
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
    QPushButton, QProgressBar, QVBoxLayout, QWidget
)

APP_NAME = "Lynn Launcher"
VERSION = "0.2.0"
CONFIG_URL = "https://lynnpanel.lynntop.site/api/launcher-config"
RELEASES_API = "https://api.github.com/repos/Lynntop69/LynnLauncher/releases/latest"
RELEASES_PAGE = "https://github.com/Lynntop69/LynnLauncher/releases/latest"

STYLE = """
QMainWindow, QWidget#root { background: #050608; color: #f4f6fb; }
QFrame#panel { background: #0b0d11; border: 1px solid #1c222c; border-radius: 18px; }
QLabel#brand { color: #f6f8fc; font-size: 25px; font-weight: 800; letter-spacing: 3px; }
QLabel#sub { color: #737d8d; font-size: 10px; letter-spacing: 3px; }
QLabel#section { color: #8c97a8; font-size: 10px; font-weight: 700; letter-spacing: 2px; }
QLabel#status { color: #aab4c3; font-size: 12px; }
QLabel#version { color: #566171; font-size: 10px; }
QPushButton#connect {
 background: #e9f2ff; color: #050608; border: 0; border-radius: 12px;
 padding: 17px; font-size: 13px; font-weight: 900; letter-spacing: 2px;
}
QPushButton#connect:hover { background: #ffffff; }
QPushButton#connect:disabled { background: #333a45; color: #7d8795; }
QPushButton#secondary {
 background: #10141b; color: #cbd4e2; border: 1px solid #252d39;
 border-radius: 10px; padding: 11px 15px; font-size: 11px; font-weight: 700;
}
QPushButton#secondary:hover { background: #171d26; border-color: #3b82f6; }
QProgressBar { background: #11151c; border: 0; border-radius: 3px; height: 5px; }
QProgressBar::chunk { background: #3985ff; border-radius: 3px; }
"""

def find_beammp():
    roots = [
        Path(os.getenv("APPDATA", "")) / "BeamMP-Launcher" / "BeamMP-Launcher.exe",
        Path(os.getenv("LOCALAPPDATA", "")) / "BeamMP-Launcher" / "BeamMP-Launcher.exe",
        Path(os.getenv("ProgramFiles", "C:/Program Files")) / "BeamMP Launcher" / "BeamMP-Launcher.exe",
        Path(os.getenv("ProgramFiles(x86)", "C:/Program Files (x86)")) / "BeamMP Launcher" / "BeamMP-Launcher.exe",
    ]
    for item in roots:
        if item.is_file():
            return item
    return None

class Worker(QThread):
    done = Signal(object, str)
    def __init__(self, url, kind):
        super().__init__()
        self.url, self.kind = url, kind
    def run(self):
        try:
            req = urllib.request.Request(self.url, headers={"User-Agent": "LynnLauncher/" + VERSION})
            with urllib.request.urlopen(req, timeout=12) as response:
                data = json.loads(response.read().decode("utf-8"))
            self.done.emit(data, "")
        except Exception as exc:
            self.done.emit({}, str(exc))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(720, 520)
        self.resize(820, 590)
        self.server_address = None
        self.setStyleSheet(STYLE)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(42, 34, 42, 28)
        layout.setSpacing(18)

        header = QHBoxLayout()
        brand_col = QVBoxLayout()
        brand = QLabel("LYNN")
        brand.setObjectName("brand")
        sub = QLabel("COMMUNITY  /  BEAMMP")
        sub.setObjectName("sub")
        brand_col.addWidget(brand)
        brand_col.addWidget(sub)
        header.addLayout(brand_col)
        header.addStretch()
        self.status = QLabel("●  ПРОВЕРКА СЕРВЕРА")
        self.status.setObjectName("status")
        header.addWidget(self.status, alignment=Qt.AlignVCenter)
        layout.addLayout(header)

        hero = QFrame()
        hero.setObjectName("panel")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(30, 30, 30, 30)
        hero_layout.setSpacing(13)

        eyebrow = QLabel("ТВОЁ МЕСТО В ИГРЕ")
        eyebrow.setObjectName("section")
        hero_layout.addWidget(eyebrow)

        title = QLabel("Время заехать.")
        title.setStyleSheet("font-size: 34px; font-weight: 800; color: #f5f7fb;")
        hero_layout.addWidget(title)

        desc = QLabel("Подключайся к Lynn Community одним нажатием.")
        desc.setStyleSheet("font-size: 13px; color: #788394;")
        hero_layout.addWidget(desc)

        hero_layout.addSpacing(15)
        self.connect_btn = QPushButton("ПОДКЛЮЧИТЬСЯ")
        self.connect_btn.setObjectName("connect")
        self.connect_btn.clicked.connect(self.connect_server)
        hero_layout.addWidget(self.connect_btn)
        layout.addWidget(hero, stretch=1)

        bottom = QHBoxLayout()
        update_panel = QFrame()
        update_panel.setObjectName("panel")
        up = QVBoxLayout(update_panel)
        up.setContentsMargins(20, 17, 20, 17)
        update_title = QLabel("ОБНОВЛЕНИЯ")
        update_title.setObjectName("section")
        self.update_status = QLabel("Проверяем актуальную версию…")
        self.update_status.setObjectName("status")
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        up.addWidget(update_title)
        up.addWidget(self.update_status)
        up.addWidget(self.progress)
        bottom.addWidget(update_panel, stretch=1)

        actions = QVBoxLayout()
        self.update_btn = QPushButton("ПРОВЕРИТЬ ОБНОВЛЕНИЯ")
        self.update_btn.setObjectName("secondary")
        self.update_btn.clicked.connect(self.check_updates)
        self.site_btn = QPushButton("САЙТ СООБЩЕСТВА")
        self.site_btn.setObjectName("secondary")
        self.site_btn.clicked.connect(lambda: webbrowser.open("https://lynnpanel.lynntop.site/"))
        actions.addWidget(self.update_btn)
        actions.addWidget(self.site_btn)
        bottom.addLayout(actions)
        layout.addLayout(bottom)

        footer = QHBoxLayout()
        foot = QLabel("LYNN COMMUNITY")
        foot.setObjectName("section")
        ver = QLabel("VERSION " + VERSION)
        ver.setObjectName("version")
        footer.addWidget(foot)
        footer.addStretch()
        footer.addWidget(ver)
        layout.addLayout(footer)

        self.load_config()
        self.check_updates()

    def load_config(self):
        self.status.setText("●  ПОЛУЧАЕМ КОНФИГУРАЦИЮ")
        self.config_worker = Worker(CONFIG_URL, "config")
        self.config_worker.done.connect(self.on_config)
        self.config_worker.start()

    def on_config(self, data, error):
        if error:
            self.status.setText("●  СЕРВЕР НЕ ПРОВЕРЕН")
            self.connect_btn.setEnabled(False)
            self.update_status.setText("Не удалось получить конфигурацию сервера.")
            return
        address = data.get("server_address", "")
        if not isinstance(address, str) or not address.strip() or ":" not in address:
            self.status.setText("●  КОНФИГУРАЦИЯ НЕ ГОТОВА")
            self.connect_btn.setEnabled(False)
            self.update_status.setText("Ожидается настройка серверной конфигурации.")
            return
        self.server_address = address.strip()
        self.status.setText("●  КОНФИГУРАЦИЯ ПОЛУЧЕНА")
        self.connect_btn.setEnabled(True)

    def connect_server(self):
        if not self.server_address:
            QMessageBox.warning(self, APP_NAME, "Сервер пока недоступен. Попробуй позже.")
            return
        launcher = find_beammp()
        if not launcher:
            answer = QMessageBox.question(
                self, APP_NAME,
                "BeamMP Launcher не найден. Открыть официальный сайт для установки?",
                QMessageBox.Yes | QMessageBox.No
            )
            if answer == QMessageBox.Yes:
                webbrowser.open("https://beammp.com/")
            return
        try:
            QApplication.clipboard().setText(self.server_address)
            subprocess.Popen([str(launcher)])
            QMessageBox.information(
                self, APP_NAME,
                "BeamMP Launcher запущен. Адрес сервера скопирован — выбери Direct Connect и вставь его."
            )
        except Exception as exc:
            QMessageBox.critical(self, APP_NAME, "Не удалось запустить BeamMP Launcher:\n" + str(exc))

    def check_updates(self):
        self.update_btn.setEnabled(False)
        self.update_status.setText("Проверяем GitHub Releases…")
        self.update_worker = Worker(RELEASES_API, "release")
        self.update_worker.done.connect(self.on_updates)
        self.update_worker.start()

    def on_updates(self, data, error):
        self.update_btn.setEnabled(True)
        if error:
            self.update_status.setText("Не удалось проверить обновления.")
            return
        latest = str(data.get("tag_name", "")).lstrip("v")
        if latest and latest != VERSION:
            self.update_status.setText("Доступна версия " + latest + ". Открой страницу релиза.")
            self.update_btn.setText("ОТКРЫТЬ ОБНОВЛЕНИЕ")
            try:
                self.update_btn.clicked.disconnect()
            except Exception:
                pass
            self.update_btn.clicked.connect(lambda: webbrowser.open(RELEASES_PAGE))
        else:
            self.update_status.setText("Установлена последняя версия.")
