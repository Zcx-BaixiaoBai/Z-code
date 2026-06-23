"""Z-code Enterprise desktop launcher.

Wraps the FastAPI backend in a PyQt6 QWebEngineView window.
"""
import argparse
import os
import socket
import sys
import threading
import time
from pathlib import Path

_BUNDLE_ROOT = getattr(sys, "_MEIPASS", None)
_BUNDLE_ROOT = Path(_BUNDLE_ROOT) if _BUNDLE_ROOT else None
ROOT = _BUNDLE_ROOT.resolve() if _BUNDLE_ROOT else Path(__file__).resolve().parent
if (ROOT / "app" / "main.py").is_file():
    BACKEND_DIR = ROOT
elif (ROOT / "backend" / "app" / "main.py").is_file():
    BACKEND_DIR = ROOT / "backend"
else:
    cand = ROOT / "dist" / "zcode-desktop" / "_internal"
    if (cand / "app" / "main.py").is_file():
        BACKEND_DIR = cand
    else:
        raise FileNotFoundError(f"Cannot find backend from {ROOT}")
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

os.environ.setdefault("QT_OPENGL", "software")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS",
    "--disable-gpu --disable-gpu-compositing --disable-software-rasterizer --no-sandbox "
    "--disable-features=VizDisplayCompositor,UseSkiaRenderer")

try:
    from PyQt6.QtCore import QCoreApplication, Qt
    from PyQt6.QtWidgets import QApplication
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_UseSoftwareOpenGL, True)
    print("[desktop] AA_UseSoftwareOpenGL set", file=sys.stderr)
except Exception as _e:
    print(f"[desktop] (non-fatal) setAttribute failed: {_e}", file=sys.stderr)


def _port_is_open(host, port, timeout=0.3):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (ConnectionRefusedError, socket.timeout, OSError):
        return False


def _wait_for_backend(host, port, max_wait=15.0):
    import urllib.request
    deadline = time.time() + max_wait
    while time.time() < deadline:
        if _port_is_open(host, port):
            try:
                with urllib.request.urlopen(f"http://{host}:{port}/health", timeout=1) as r:
                    if r.status == 200: return True
            except Exception: pass
        time.sleep(0.2)
    return False


def start_backend(host, port):
    def _run():
        import uvicorn
        config = uvicorn.Config("app.main:app", host=host, port=port, log_level="info", access_log=False, reload=False)
        server = uvicorn.Server(config)
        server.run()
    t = threading.Thread(target=_run, name="uvicorn", daemon=True)
    t.start()
    return t


def _load_app_icon():
    from PyQt6.QtGui import QIcon
    candidates = []
    if _BUNDLE_ROOT is not None: candidates.append(_BUNDLE_ROOT / "zcode.ico")
    candidates.append(Path(__file__).resolve().parent / "build_assets" / "zcode.ico")
    for p in candidates:
        if p.is_file():
            icon = QIcon(str(p))
            if not icon.isNull(): return icon
    return None


def _apply_theme_to_window(container, theme):
    from PyQt6.QtWidgets import QLabel, QWidget as QW
    if theme == "light":
        container.setStyleSheet("QWidget#zcodeContainer { background-color: #f8fafc; }")
        tb_qss = "QWidget#zcodeTitleBar { background-color: #f8fafc; }"
        lb_qss = "QLabel#zcodeWinTitle { color: #475569; font-size: 12px; font-weight: 500; padding-left: 6px; background: transparent; }"
    else:
        container.setStyleSheet("QWidget#zcodeContainer { background-color: #0a0a0a; }")
        tb_qss = "QWidget#zcodeTitleBar { background-color: #0a0a0a; }"
        lb_qss = "QLabel#zcodeWinTitle { color: #a0a0a0; font-size: 12px; font-weight: 500; padding-left: 6px; background: transparent; }"
    for w in container.findChildren(QW):
        if w.objectName() == "zcodeTitleBar":
            w.setStyleSheet(tb_qss)
            lbl = w.findChild(QLabel, "zcodeWinTitle")
            if lbl is not None: lbl.setStyleSheet(lb_qss)
            break
    print(f"[desktop] theme applied: {theme}")


def _setup_theme_bridge(web_view, page):
    state = {"last": None}
    def _on_result(result):
        if not result: return
        if result != state["last"]:
            state["last"] = result
            from PyQt6.QtWidgets import QApplication
            for w in QApplication.topLevelWidgets():
                if w.objectName() == "zcodeContainer":
                    _apply_theme_to_window(w, result)
                    break
    def _tick():
        current_page = web_view.page()
        if current_page is None: return
        current_page.runJavaScript(
            "document.documentElement.getAttribute('data-theme') || 'dark'",
            lambda result: _on_result(result))
    from PyQt6.QtCore import QTimer
    timer = QTimer(web_view)
    timer.setInterval(500)
    timer.timeout.connect(_tick)
    timer.start()
    QTimer.singleShot(0, _tick)


def _open_in_system_browser(url):
    import webbrowser
    try: webbrowser.open(url)
    except Exception: pass
    try:
        while True: time.sleep(60)
    except KeyboardInterrupt: pass
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=800)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--no-backend", action="store_true")
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()

    if not args.no_backend:
        if not _port_is_open(args.host, args.port):
            start_backend(args.host, args.port)
            if not _wait_for_backend(args.host, args.port):
                print("ERROR: backend not up")
                return 1
    url = f"http://{args.host}:{args.port}"
    if args.browser: return _open_in_system_browser(url)

    from PyQt6.QtCore import QUrl, QTimer, Qt
    from PyQt6.QtGui import QIcon, QFont
    from PyQt6.QtWidgets import QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QSizePolicy
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWebEngineCore import QWebEngineSettings, QWebEnginePage

    app = QApplication(sys.argv)
    app.setApplicationName("Z-code Enterprise")
    app.setOrganizationName("Z-code")
    _app_icon = _load_app_icon()
    if _app_icon is not None: app.setWindowIcon(_app_icon)
    app.setStyleSheet("""
        QMainWindow, QWidget { background-color: #0a0a0a; }
        QWebEngineView { background-color: #0a0a0a; border: none; }
        QStatusBar { background-color: #0a0a0a; color: #8a8a8a; }
        QToolTip { background-color: #18181b; color: #ececec; border: 1px solid #1e1e21; padding: 4px 6px; border-radius: 6px; }
    """)
    palette = app.palette()
    palette.setColor(palette.ColorRole.Window, Qt.GlobalColor.black)
    app.setPalette(palette)

    loading_html = """<!doctype html><html><body style="background:#0a0a0a;color:#ececec;font-family:sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;margin:0">Starting Z-code Enterprise...</body></html>"""

    class _LoadingPage(QWebEnginePage):
        def acceptNavigationRequest(self, url, nav_type, is_main):
            return nav_type == QWebEnginePage.NavigationType.NavigationTypeOther

    container = QWidget()
    container.setWindowTitle("Z-code Enterprise")
    if _app_icon is not None: container.setWindowIcon(_app_icon)
    container.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowSystemMenuHint)
    container.setObjectName("zcodeContainer")
    _apply_theme_to_window(container, "dark")

    title_bar = QWidget()
    title_bar.setFixedHeight(36)
    title_bar.setObjectName("zcodeTitleBar")
    title_bar.setStyleSheet("QWidget#zcodeTitleBar { background-color: #0a0a0a; }")

    title_layout = QHBoxLayout(title_bar)
    title_layout.setContentsMargins(14, 8, 0, 8)
    title_layout.setSpacing(8)

    # v29: 12px Windows-style traffic buttons. Visible glyphs.
    # Idle: dark grey w/ light glyph. Hover: brighter grey (close: red).
    _TRAFFIC_COLORS = [
        ("min",   "−",  "Minimize"),
        ("max",   "+",             "Maximize"),
        ("close", "×",  "Close"),
    ]
    _traffic_btns = []
    for _kind, _glyph, _tip in _TRAFFIC_COLORS:
        _b = QPushButton(title_bar)
        _b.setFixedSize(12, 12)
        _b.setCursor(Qt.CursorShape.PointingHandCursor)
        _b.setToolTip(_tip)
        _b.setText(_glyph)
        _b.setObjectName("zcodeTraffic_" + _kind)
        _hover_bg = "#e81123" if _kind == "close" else "#5a5a5d"
        _b.setStyleSheet(
            "QPushButton#zcodeTraffic_" + _kind + "{"
            "  background: transparent;"
            "  background-color: transparent;"
            "  color: #8a8a8a;"
            "  border: none;"
            "  border-radius: 0;"
            "  font-family: 'Segoe MDL2 Assets','Segoe UI Symbol','Segoe UI',Arial;"
            "  font-size: 14px;"
            "  font-weight: 400;"
            "  text-align: center;"
            "  padding: 0;"
            "  margin: 0;"
            "  outline: 0;"
            "}"
            "QPushButton#zcodeTraffic_" + _kind + ":hover{"
            "  color: #ffffff;"
            "}"
            "QPushButton#zcodeTraffic_" + _kind + ":pressed{"
            "  color: #cccccc;"
            "}"
        )
        if _kind == "close":
            _b.clicked.connect(lambda: (container.close(), app.quit()))
        elif _kind == "min":
            _b.clicked.connect(container.showMinimized)
        elif _kind == "max":
            _b.clicked.connect(lambda: (container.showNormal() if container.isMaximized() else container.showMaximized()))
        title_layout.addWidget(_b)
        _traffic_btns.append(_b)
    title_layout.addSpacing(8)
    for _b in _traffic_btns: _b.raise_()

    title_text = QLabel("Z-code Enterprise")
    title_text.setObjectName("zcodeWinTitle")
    title_layout.addWidget(title_text)
    title_layout.addStretch(1)

    win = QWebEngineView()
    win.setFont(QFont("Segoe UI", 10))
    win.setStyleSheet("background-color: #0a0a0a; border: none;")

    main_layout = QVBoxLayout(container)
    main_layout.setContentsMargins(0, 0, 0, 0)
    main_layout.setSpacing(0)
    main_layout.addWidget(title_bar)
    main_layout.addWidget(win, 1)

    # Resize handles (bigger, more obvious)
    EDGE = 8
    CORNER = 20
    class _Resizer(QWidget):
        CURSORS = {"t": Qt.CursorShape.SizeVerCursor, "b": Qt.CursorShape.SizeVerCursor, "l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor, "tl": Qt.CursorShape.SizeFDiagCursor, "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor, "br": Qt.CursorShape.SizeFDiagCursor}
        def __init__(self, spot, parent=None):
            super().__init__(parent)
            self.spot = spot
            self.setCursor(self.CURSORS[spot])
            self._dragging = False
        def mousePressEvent(self, e):
            if e.button() == Qt.MouseButton.LeftButton:
                self._dragging = True
                self._origin_pos = container.frameGeometry().topLeft()
                self._origin_size = container.size()
                self._origin_mouse = e.globalPosition().toPoint()
                e.accept()
        def mouseMoveEvent(self, e):
            if not self._dragging: return
            dx = e.globalPosition().toPoint().x() - self._origin_mouse.x()
            dy = e.globalPosition().toPoint().y() - self._origin_mouse.y()
            min_w, min_h = 800, 500
            new_x, new_y = self._origin_pos.x(), self._origin_pos.y()
            new_w, new_h = self._origin_size.width(), self._origin_size.height()
            if "l" in self.spot: new_w = max(min_w, self._origin_size.width() - dx); new_x = self._origin_pos.x() + (self._origin_size.width() - new_w)
            if "r" in self.spot: new_w = max(min_w, self._origin_size.width() + dx)
            if "t" in self.spot: new_h = max(min_h, self._origin_size.height() - dy); new_y = self._origin_pos.y() + (self._origin_size.height() - new_h)
            if "b" in self.spot: new_h = max(min_h, self._origin_size.height() + dy)
            container.setGeometry(new_x, new_y, new_w, new_h)
            e.accept()
        def mouseReleaseEvent(self, e):
            self._dragging = False; e.accept()
    _resizers = {}
    for _spot in ["t", "b", "l", "r", "tl", "tr", "bl", "br"]:
        _r = _Resizer(_spot, container)
        _r.setObjectName("zcodeResizer_" + _spot)
        _r.raise_()
        _resizers[_spot] = _r
    def _layout_resizers():
        w = container.width(); h = container.height(); c = CORNER; e = EDGE
        _resizers["t"].setGeometry(e, 0, w - 2*e, e)
        _resizers["b"].setGeometry(e, h - e, w - 2*e, e)
        _resizers["l"].setGeometry(0, e, e, h - 2*e)
        _resizers["r"].setGeometry(w - e, e, e, h - 2*e)
        _resizers["tl"].setGeometry(0, 0, c, c)
        _resizers["tr"].setGeometry(w - c, 0, c, c)
        _resizers["bl"].setGeometry(0, h - c, c, c)
        _resizers["br"].setGeometry(w - c, h - c, c, c)
    _orig_resize = container.resizeEvent
    def _resized(ev):
        _orig_resize(ev); _layout_resizers()
        for _b in _traffic_btns: _b.raise_()
    container.resizeEvent = _resized
    _orig_move = container.moveEvent
    def _moved(ev):
        _orig_move(ev); _layout_resizers()
    container.moveEvent = _moved

    # v29-grip: visible diagonal grip dots in the bottom-right corner so the
    # user knows the window is drag-resizable. Stays out of the way and
    # adapts to the theme color.
    from PyQt6.QtWidgets import QLabel as _QLabelGrip
    _grip = _QLabelGrip("⋮⋮⋮", container)
    _grip.setStyleSheet(
        "QLabel{color:rgba(255,255,255,0.18);font-family:monospace;"
        "font-size:11px;background:transparent;border:none;padding:0;margin:0;"
        "letter-spacing:-2px;}"
        "QLabel:hover{color:rgba(255,255,255,0.42);}"
    )
    def _layout_grip():
        _grip.adjustSize()
        _grip.move(container.width() - _grip.width() - 4, container.height() - _grip.height() - 4)
        _grip.raise_()
    _layout_grip()
    _orig_resize2 = container.resizeEvent
    def _resized2(ev):
        _orig_resize2(ev); _layout_grip()
    container.resizeEvent = _resized2

    # Watchdog + theme bridge + real load
    _load_ok = [False]
    def _on_load_finished(ok): _load_ok[0] = bool(ok)
    def _watchdog():
        if not _load_ok[0]:
            import webbrowser; webbrowser.open(url)
            QTimer.singleShot(500, app.quit)
    QTimer.singleShot(8000, _watchdog)
    loading_page = _LoadingPage(win)
    win.setPage(loading_page)
    loading_page.setHtml(loading_html, QUrl("about:blank"))
    if args.fullscreen: container.showFullScreen()
    else: container.resize(args.width, args.height)
    container.show()
    _setup_theme_bridge(win, win.page())
    def _do_real_load():
        real_page = QWebEnginePage(win)
        win.setPage(real_page)
        real_page.loadFinished.connect(_on_load_finished)
        win.load(QUrl(url))
    QTimer.singleShot(300, _do_real_load)
    app.lastWindowClosed.connect(app.quit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
