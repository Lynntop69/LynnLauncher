import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import webbrowser
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QIcon
import pyautogui
import pyperclip
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
    QPushButton, QProgressBar, QVBoxLayout, QWidget
)

APP_NAME = "Lynn Launcher"
VERSION = "0.5.7"
CONFIG_URL = "https://lynnpanel.lynntop.site/api/launcher-config"
RELEASES_API = "https://api.github.com/repos/Lynntop69/LynnLauncher/releases/latest"

def resource_path(relative):
    base = getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parent))
    return str(Path(base) / relative)

STYLE = """
QMainWindow, QWidget#root { background: #070a10; color: #eef3fb; }
QFrame#panel { background: #0d1420; border: 1px solid #1d2b40; border-radius: 17px; }
QFrame#identity { background: #0a101a; border: 1px solid #1a2a40; border-radius: 17px; }
QLabel#brand { color: #f5f8ff; font-size: 30px; font-weight: 900; letter-spacing: 5px; }
QLabel#sub { color: #6f8caf; font-size: 9px; font-weight: 800; letter-spacing: 3px; }
QLabel#section { color: #6e8db4; font-size: 9px; font-weight: 800; letter-spacing: 2px; }
QLabel#status { color: #a9bdd5; font-size: 11px; font-weight: 700; }
QLabel#version { color: #53647b; font-size: 9px; letter-spacing: 1px; }
QLabel#heroTitle { color: #f4f7fc; font-size: 34px; font-weight: 900; }
QLabel#body { color: #8293aa; font-size: 12px; }
QLabel#micro { color: #52657e; font-size: 9px; letter-spacing: 1px; }
QPushButton#connect { background: #8dbbff; color: #07101d; border: 0; border-radius: 10px; padding: 17px 20px; font-size: 12px; font-weight: 900; letter-spacing: 2px; }
QPushButton#connect:hover { background: #b6d4ff; }
QPushButton#connect:pressed { background: #6ea8f7; }
QPushButton#connect:disabled { background: #27364a; color: #70829a; }
QPushButton#secondary { background: #101b2a; color: #bdcce0; border: 1px solid #263a54; border-radius: 9px; padding: 11px 14px; font-size: 10px; font-weight: 800; letter-spacing: 1px; }
QPushButton#secondary:hover { background: #16263a; border-color: #568ed5; }
QPushButton#secondary:pressed { background: #1d314a; }
QPushButton#secondary:disabled { color: #586b83; }
QProgressBar { background: #172235; border: 0; border-radius: 3px; height: 5px; }
QProgressBar::chunk { background: #77adf5; border-radius: 3px; }
"""

def version_tuple(value):
    parts = []
    for item in str(value).strip().lstrip("v").split("."):
        digits = "".join(ch for ch in item if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple((parts + [0, 0, 0, 0])[:4])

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

class JsonWorker(QThread):
    done = Signal(object, str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            req = urllib.request.Request(
                self.url,
                headers={"User-Agent": "LynnLauncher/" + VERSION, "Accept": "application/vnd.github+json"}
            )
            with urllib.request.urlopen(req, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))
            self.done.emit(data, "")
        except Exception as exc:
            self.done.emit({}, str(exc))

class DownloadWorker(QThread):
    done = Signal(str, str)

    def __init__(self, asset):
        super().__init__()
        self.asset = asset

    def run(self):
        path = ""
        try:
            url = self.asset.get("browser_download_url", "")
            if not url.startswith("https://github.com/"):
                raise RuntimeError("Некорректная ссылка на установщик.")
            req = urllib.request.Request(url, headers={"User-Agent": "LynnLauncher/" + VERSION})
            with urllib.request.urlopen(req, timeout=60) as response:
                data = response.read()
            expected_size = self.asset.get("size")
            if expected_size and len(data) != int(expected_size):
                raise RuntimeError("Размер загруженного файла не совпадает с релизом.")
            digest = str(self.asset.get("digest") or "")
            if digest.startswith("sha256:"):
                actual = hashlib.sha256(data).hexdigest()
                if actual.lower() != digest.split(":", 1)[1].lower():
                    raise RuntimeError("Проверка SHA-256 не пройдена.")
            fd, path = tempfile.mkstemp(prefix="LynnLauncher-", suffix="-Setup.exe")
            with os.fdopen(fd, "wb") as file:
                file.write(data)
            self.done.emit(path, "")
        except Exception as exc:
            if path:
                try:
                    os.remove(path)
                except OSError:
                    pass
            self.done.emit("", str(exc))

class DirectJoinWorker(QThread):
    done = Signal(str)
    stage_changed = Signal(str)

    def __init__(self, address):
        super().__init__()
        self.address = address

    def run(self):
        stage = 'проверка адреса сервера'
        try:
            host, port_text = self.address.rsplit(':', 1)
            port = int(port_text)
            if not (1 <= port <= 65535):
                raise ValueError('Некорректный порт сервера.')

            stage = 'Запускаем BeamNG.drive'
            self.stage_changed.emit(stage)
            stage = 'поиск окна BeamNG.drive'
            deadline = time.time() + 240
            game_window = None
            while time.time() < deadline:
                windows = pyautogui.getWindowsWithTitle('BeamNG.drive')
                windows = [w for w in windows if w.width > 300 and w.height > 200]
                if windows:
                    game_window = windows[0]
                    break
                time.sleep(2)

            if game_window is None:
                raise RuntimeError('Окно BeamNG.drive не появилось за 4 минуты.')

            stage = 'Открываем игру'
            self.stage_changed.emit(stage)
            stage = 'активация окна игры'
            game_window.activate()
            time.sleep(2)
            stage = 'Подготавливаем BeamMP Multiplayer'
            self.stage_changed.emit(stage)
            stage = 'открытие Lua-консоли клавишей ~'
            # BeamNG console hotkey is Shift + the physical grave key.
            # A bare grave press does not reproduce the user's ~ shortcut.
            pyautogui.hotkey('shift', '`')
            time.sleep(1.5)
            stage = 'Загружаем интерфейс BeamMP'
            self.stage_changed.emit(stage)
            stage = 'переход в меню BeamMP Multiplayer'
            pyperclip.copy("core_gamestate.setGameState('multiplayer', 'beammp', 'multiplayer')")
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.5)
            pyautogui.press('enter')
            time.sleep(8)

            # Lua-консоль после выполнения команды остаётся открытой.
            # Не нажимаем grave повторно до ввода команды подключения,
            # иначе консоль закроется и команда попадёт в игровой интерфейс.
            stage = 'Подключаемся к Lynn Community'
            self.stage_changed.emit(stage)
            stage = 'ввод команды подключения'
            command = (
                'extensions.MPCoreNetwork.connectToServer('
                + repr(host) + ', ' + str(port)
                + ', "Lynn and Qveezzz", false)'
            )
            pyperclip.copy(command)
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.5)
            pyautogui.press('enter')
            time.sleep(2)
            # Close the console using the same shortcut used to open it.
            time.sleep(1)
            pyautogui.hotkey('shift', '`')
            self.done.emit('Команда подключения передана BeamMP. Проверь экран игры: должно начаться соединение и загрузка сервера.')
        except Exception as exc:
            self.done.emit('Ошибка на этапе «' + stage + '»: ' + str(exc))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(resource_path("assets/lynn-icon.ico")))
        self.setMinimumSize(720, 520)
        self.resize(820, 590)
        self.server_address = None
        self.latest_asset = None
        self.latest_version = None
        self.setStyleSheet(STYLE)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(34, 28, 34, 24)
        layout.setSpacing(17)

        header = QHBoxLayout()
        brand_col = QVBoxLayout()
        brand = QLabel("LYNN")
        brand.setObjectName("brand")
        sub = QLabel("MOTORSPORTS  /  COMMUNITY")
        sub.setObjectName("sub")
        brand_col.addWidget(brand)
        brand_col.addWidget(sub)
        header.addLayout(brand_col)
        header.addStretch()
        self.status = QLabel("●  ПРОВЕРКА СЕРВЕРА")
        self.status.setObjectName("status")
        header.addWidget(self.status, alignment=Qt.AlignVCenter)
        layout.addLayout(header)

        content = QHBoxLayout()
        content.setSpacing(14)
        identity = QFrame()
        identity.setObjectName("identity")
        identity.setFixedWidth(220)
        identity_layout = QVBoxLayout(identity)
        identity_layout.setContentsMargins(20, 22, 20, 20)
        identity_layout.setSpacing(12)
        identity_layout.addStretch(1)
        identity_tag = QLabel("LYNN COMMUNITY")
        identity_tag.setObjectName("section")
        identity_layout.addWidget(identity_tag)
        identity_title = QLabel("ТВОЯ\nДОРОГА.")
        identity_title.setStyleSheet("font-size: 27px; font-weight: 900; color: #edf4ff;")
        identity_title.setWordWrap(True)
        identity_layout.addWidget(identity_title)
        identity_desc = QLabel("Свободный дрифт. Свои люди. Одна точка входа.")
        identity_desc.setObjectName("body")
        identity_desc.setWordWrap(True)
        identity_layout.addWidget(identity_desc)
        identity_layout.addSpacing(18)
        identity_line = QFrame()
        identity_line.setFixedHeight(2)
        identity_line.setStyleSheet("background: #5b9be8; border: 0; max-width: 46px;")
        identity_layout.addWidget(identity_line)
        identity_note = QLabel("BEAMMP  /  PRIVATE SERVER")
        identity_note.setObjectName("micro")
        identity_layout.addWidget(identity_note)
        identity_layout.addStretch(1)
        content.addWidget(identity)

        hero = QFrame()
        hero.setObjectName("panel")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(27, 25, 27, 24)
        hero_layout.setSpacing(12)
        eyebrow = QLabel("01  /  QUICK JOIN")
        eyebrow.setObjectName("section")
        hero_layout.addWidget(eyebrow)
        title = QLabel("Заезжай в игру.")
        title.setObjectName("heroTitle")
        hero_layout.addWidget(title)
        desc = QLabel("Lynn Launcher сам откроет BeamNG.drive и отправит запрос на подключение.")
        desc.setObjectName("body")
        desc.setWordWrap(True)
        hero_layout.addWidget(desc)
        hero_layout.addStretch(1)
        self.connect_btn = QPushButton("ПОДКЛЮЧИТЬСЯ  →")
        self.connect_btn.setObjectName("connect")
        self.connect_btn.setEnabled(False)
        self.connect_btn.clicked.connect(self.connect_server)
        hero_layout.addWidget(self.connect_btn)
        self.join_hint = QLabel("Подключение выполняется автоматически — без ручного ввода адреса.")
        self.join_hint.setObjectName("micro")
        self.join_hint.setWordWrap(True)
        hero_layout.addWidget(self.join_hint)
        content.addWidget(hero, stretch=1)
        layout.addLayout(content, stretch=1)

        bottom = QHBoxLayout()
        update_panel = QFrame()
        update_panel.setObjectName("panel")
        up = QVBoxLayout(update_panel)
        up.setContentsMargins(18, 14, 18, 14)
        up.setSpacing(7)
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
        actions.setSpacing(8)
        self.update_btn = QPushButton("ПРОВЕРИТЬ ОБНОВЛЕНИЯ")
        self.update_btn.setObjectName("secondary")
        self.update_btn.clicked.connect(self.handle_update_button)
        self.site_btn = QPushButton("САЙТ СООБЩЕСТВА  ↗")
        self.site_btn.setObjectName("secondary")
        self.site_btn.clicked.connect(lambda: webbrowser.open("https://lynnpanel.lynntop.site/"))
        actions.addWidget(self.update_btn)
        actions.addWidget(self.site_btn)
        bottom.addLayout(actions)
        layout.addLayout(bottom)

        footer = QHBoxLayout()
        foot = QLabel("LYNN  /  EST. COMMUNITY")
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
        self.config_worker = JsonWorker(CONFIG_URL)
        self.config_worker.done.connect(self.on_config)
        self.config_worker.start()

    def on_config(self, data, error):
        if error:
            self.status.setText("●  СЕРВЕР НЕ ПРОВЕРЕН")
            self.connect_btn.setEnabled(False)
            return
        address = data.get("server_address", "")
        if not isinstance(address, str) or not address.strip() or ":" not in address:
            self.status.setText("●  КОНФИГУРАЦИЯ НЕ ГОТОВА")
            self.connect_btn.setEnabled(False)
            return
        self.server_address = address.strip()
        self.status.setText("●  ГОТОВ К ПОДКЛЮЧЕНИЮ")
        self.connect_btn.setEnabled(True)

    def connect_server(self):
        if not self.server_address:
            self.status.setText("●  СЕРВЕР ПОКА НЕДОСТУПЕН")
            self.join_hint.setText("Не удалось получить адрес сервера. Попробуй проверить соединение позже.")
            return
        launcher = find_beammp()
        if not launcher:
            self.status.setText("●  BEAMMP LAUNCHER НЕ НАЙДЕН")
            self.join_hint.setText("Установи официальный BeamMP Launcher, затем снова нажми «Подключиться».")
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText("ПОВТОРИТЬ ПОДКЛЮЧЕНИЕ  →")
            return
        try:
            subprocess.Popen([str(launcher)])
            self.connect_btn.setEnabled(False)
            self.connect_btn.setText('ЗАПУСКАЕМ ИГРУ…')
            self.status.setText('●  ОЖИДАНИЕ BEAMNG.DRIVE')
            self.join_worker = DirectJoinWorker(self.server_address)
            self.join_worker.done.connect(self.on_direct_join_done)
            self.join_worker.start()
            self.showMinimized()
        except Exception as exc:
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText('ПОДКЛЮЧИТЬСЯ')
            self.status.setText("●  ОШИБКА ЗАПУСКА BEAMMP")
            self.join_hint.setText("Не удалось запустить BeamMP Launcher: " + str(exc))

    def on_direct_join_done(self, message):
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText('ПОДКЛЮЧИТЬСЯ')
        if message.startswith('Не удалось') or message.startswith('Ошибка'):
            self.status.setText("●  НЕ УДАЛОСЬ ПОДКЛЮЧИТЬСЯ")
            self.join_hint.setText(message + " Можно попробовать ещё раз.")
            self.showNormal()
            self.activateWindow()
        else:
            self.status.setText("●  ЗАПРОС НА ПОДКЛЮЧЕНИЕ ОТПРАВЛЕН")
            self.join_hint.setText("BeamMP получил команду подключения. Ожидай загрузку сервера в игре.")

    def handle_update_button(self):
        if self.latest_asset:
            self.install_update()
        else:
            self.check_updates()

    def check_updates(self):
        self.update_btn.setEnabled(False)
        self.update_status.setText("Проверяем GitHub Releases…")
        self.progress.hide()
        self.update_worker = JsonWorker(RELEASES_API)
        self.update_worker.done.connect(self.on_updates)
        self.update_worker.start()

    def on_updates(self, data, error):
        self.update_btn.setEnabled(True)
        self.latest_asset = None
        if error:
            self.update_btn.setText("ПРОВЕРИТЬ ОБНОВЛЕНИЯ")
            self.update_status.setText("Не удалось проверить обновления. Попробуй ещё раз.")
            return

        latest = str(data.get("tag_name", "")).lstrip("v")
        if not latest:
            self.update_status.setText("Релиз пока не опубликован.")
            self.update_btn.setText("ПРОВЕРИТЬ ОБНОВЛЕНИЯ")
            return

        if version_tuple(latest) <= version_tuple(VERSION):
            self.update_status.setText("Установлена последняя версия.")
            self.update_btn.setText("ПРОВЕРИТЬ ОБНОВЛЕНИЯ")
            return

        assets = data.get("assets", [])
        asset = next(
            (item for item in assets if item.get("name") == "LynnLauncher-Setup.exe"),
            None
        )
        if not asset:
            self.update_status.setText("Новая версия найдена, но установщик ещё не опубликован.")
            self.update_btn.setText("ПРОВЕРИТЬ ОБНОВЛЕНИЯ")
            return

        self.latest_version = latest
        self.latest_asset = asset
        self.update_status.setText("Доступна новая версия " + latest + ".")
        self.update_btn.setText("СКАЧАТЬ И УСТАНОВИТЬ")

    def install_update(self):
        if not self.latest_asset:
            self.check_updates()
            return
        answer = QMessageBox.question(
            self, APP_NAME,
            "Скачать и установить Lynn Launcher " + str(self.latest_version) + "?\n"
            "Лаунчер закроется, а установщик обновит программу.",
            QMessageBox.Yes | QMessageBox.No
        )
        if answer != QMessageBox.Yes:
            return

        self.update_btn.setEnabled(False)
        self.connect_btn.setEnabled(False)
        self.update_status.setText("Скачиваем установщик…")
        self.progress.show()
        self.download_worker = DownloadWorker(self.latest_asset)
        self.download_worker.done.connect(self.on_installer_downloaded)
        self.download_worker.start()

    def on_installer_downloaded(self, path, error):
        self.progress.hide()
        if error:
            self.update_btn.setEnabled(True)
            self.connect_btn.setEnabled(bool(self.server_address))
            self.update_status.setText("Не удалось скачать обновление.")
            QMessageBox.warning(self, APP_NAME, "Ошибка обновления:\n" + error)
            return
        try:
            if not Path(path).is_file() or Path(path).stat().st_size < 100000:
                raise RuntimeError("Файл установщика повреждён или слишком мал.")
            subprocess.Popen(
                [path],
                close_fds=True,
                creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            )
            self.update_status.setText("Запускаем установщик…")
            QTimer.singleShot(700, QApplication.instance().quit)
        except Exception as exc:
            self.update_btn.setEnabled(True)
            self.connect_btn.setEnabled(bool(self.server_address))
            QMessageBox.critical(self, APP_NAME, "Не удалось запустить установщик:\n" + str(exc))

def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(resource_path("assets/lynn-icon.ico")))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
