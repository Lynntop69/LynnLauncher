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
VERSION = "0.5.4"
CONFIG_URL = "https://lynnpanel.lynntop.site/api/launcher-config"
RELEASES_API = "https://api.github.com/repos/Lynntop69/LynnLauncher/releases/latest"

def resource_path(relative):
    base = getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parent))
    return str(Path(base) / relative)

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
QPushButton#secondary:disabled { color: #697384; }
QProgressBar { background: #11151c; border: 0; border-radius: 3px; height: 5px; }
QProgressBar::chunk { background: #3985ff; border-radius: 3px; }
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
            stage = 'открытие консоли BeamNG.drive'
            pyautogui.press('grave')
            time.sleep(1)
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
            # Закрываем консоль уже после выполнения команды подключения.
            pyautogui.press('grave')
            self.done.emit('Команда подключения передана BeamMP. Проверь экран игры: должно начаться соединение и загрузка сервера.')
        except Exception as exc:
            self.done.emit('Ошибка на этапе «' + stage + '»: ' + str(exc))

class JoinSplash(QWidget):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(560, 330)
        self.setStyleSheet('QWidget#splash {background:#070a10;border:1px solid #174b86;border-radius:22px;} QLabel#logo {color:#f4f8ff;font-size:32px;font-weight:900;letter-spacing:8px;} QLabel#tag {color:#4e9fff;font-size:10px;font-weight:800;letter-spacing:4px;} QLabel#headline {color:#f3f6fc;font-size:22px;font-weight:800;} QLabel#stage {color:#9aa9bd;font-size:12px;} QLabel#hint {color:#56677e;font-size:10px;} QProgressBar {background:#131d2b;border:0;border-radius:4px;height:7px;} QProgressBar::chunk {background:#258cff;border-radius:4px;}')
        outer = QVBoxLayout(self)
        outer.setContentsMargins(2,2,2,2)
        panel = QFrame()
        panel.setObjectName('splash')
        outer.addWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(34,30,34,26)
        layout.setSpacing(13)
        logo = QLabel('LYNN')
        logo.setObjectName('logo')
        logo.setAlignment(Qt.AlignCenter)
        tag = QLabel('COMMUNITY  /  BEAMMP')
        tag.setObjectName('tag')
        tag.setAlignment(Qt.AlignCenter)
        headline = QLabel('ГОТОВИМ ЗАЕЗД')
        headline.setObjectName('headline')
        headline.setAlignment(Qt.AlignCenter)
        self.stage = QLabel('Запускаем игру…')
        self.stage.setObjectName('stage')
        self.stage.setAlignment(Qt.AlignCenter)
        self.progress = QProgressBar()
        self.progress.setRange(0,0)
        hint = QLabel('Пожалуйста, не закрывайте игру')
        hint.setObjectName('hint')
        hint.setAlignment(Qt.AlignCenter)
        layout.addStretch()
        layout.addWidget(logo)
        layout.addWidget(tag)
        layout.addSpacing(15)
        layout.addWidget(headline)
        layout.addWidget(self.stage)
        layout.addSpacing(8)
        layout.addWidget(self.progress)
        layout.addWidget(hint)
        layout.addStretch()

    def set_stage(self, value):
        self.stage.setText(value + '…')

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
        self.connect_btn.setEnabled(False)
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
        self.update_btn.clicked.connect(self.handle_update_button)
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
            subprocess.Popen([str(launcher)])
            self.connect_btn.setEnabled(False)
            self.connect_btn.setText('ЗАПУСКАЕМ ИГРУ…')
            self.status.setText('●  ОЖИДАНИЕ BEAMNG.DRIVE')
            self.join_splash = JoinSplash()
            self.join_splash.show()
            screen = QApplication.primaryScreen().availableGeometry()
            self.join_splash.move(screen.center() - self.join_splash.rect().center())
            self.join_worker = DirectJoinWorker(self.server_address)
            self.join_worker.stage_changed.connect(self.join_splash.set_stage)
            self.join_worker.done.connect(self.on_direct_join_done)
            self.join_worker.start()
        except Exception as exc:
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText('ПОДКЛЮЧИТЬСЯ')
            QMessageBox.critical(self, APP_NAME, 'Не удалось запустить BeamMP Launcher:\n' + str(exc))

    def on_direct_join_done(self, message):
        if hasattr(self, 'join_splash'):
            self.join_splash.close()
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText('ПОДКЛЮЧИТЬСЯ')
        self.status.setText('●  ГОТОВ К ПОДКЛЮЧЕНИЮ')
        if message.startswith('Не удалось') or message.startswith('Ошибка'):
            QMessageBox.warning(self, APP_NAME, message + '\n\nМожно подключиться вручную через Direct Connect.')
        else:
            self.status.setText('●  ОТПРАВЛЕН ЗАПРОС НА ПОДКЛЮЧЕНИЕ')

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
