"""Exercise the portable Copperline review in an offscreen Chromium Qt view.

Development-only: requires requirements-ui-dev.txt, never launches a DCC.
"""

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView


class ReviewPage(QWebEnginePage):
    def __init__(self, parent):
        super().__init__(parent)
        self.errors = []

    def javaScriptConsoleMessage(self, level, message, line, source):
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            self.errors.append(f"{line}: {message}")


def verify(path):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    for name in ("segoeui.ttf", "seguisb.ttf", "consola.ttf"):
        font = Path("C:/Windows/Fonts") / name
        if font.exists():
            QtGui.QFontDatabase.addApplicationFont(str(font))
    view = QWebEngineView()
    page = ReviewPage(view)
    view.setPage(page)
    view.resize(1280, 1180)
    view.show()
    loop = QtCore.QEventLoop()
    loaded = []
    view.loadFinished.connect(lambda ok: (loaded.append(ok), loop.quit()))
    QtCore.QTimer.singleShot(20000, loop.quit)
    view.load(QtCore.QUrl.fromLocalFile(str(path)))
    loop.exec()
    if loaded != [True]:
        raise AssertionError("Review page did not load")

    def evaluate(script):
        result = []
        wait = QtCore.QEventLoop()
        serialized = "JSON.stringify(eval(" + json.dumps(script) + "))"
        page.runJavaScript(serialized, lambda value: (result.append(value), wait.quit()))
        QtCore.QTimer.singleShot(5000, wait.quit)
        wait.exec()
        if not result:
            raise AssertionError("JavaScript response timed out")
        return json.loads(result[0]) if result[0] else None

    def settle():
        wait = QtCore.QEventLoop()
        QtCore.QTimer.singleShot(200, wait.quit)
        wait.exec()
        app.processEvents()

    states = []
    for version in ("original", "corrected"):
        for product in ("beauty", "utility"):
            evaluate(f"el('version').value={json.dumps(version)};el('product').value={json.dumps(product)};selected=null;render();")
            settle()
            state = evaluate("""(()=>({outcome:el('outcome').textContent,counts:el('counts').textContent,
                findings:el('findings').textContent,header:el('header').textContent,
                digest:el('hash').textContent,image:!!el('image').querySelector('img')?.naturalWidth,
                frameCount:el('frames').children.length,overflow:document.documentElement.scrollWidth>innerWidth}))()""")
            assert state["image"] and state["frameCount"] == 8 and not state["overflow"], state
            assert len(state["digest"]) == 64, state
            assert ("7 / 8" if version == "original" else "8 / 8") in state["counts"], state
            if version == "original":
                assert ("1015" if product == "beauty" else "missing channel B") in state["findings"], state
            else:
                assert state["outcome"] == "Technical checks passed", state
            states.append({"delivery": version, "product": product, **state})

    evaluate("el('version').value='original';el('product').value='beauty';selected=1011;render();")
    settle()
    view.grab().save(str(path.parent / "browser-review.png"))
    evaluate("document.querySelectorAll('#frames button')[4].click()")
    assert evaluate("el('image').textContent") == "Frame 1015 is missing"
    assert not evaluate("!!el('image').querySelector('img')")
    evaluate("el('version').value='corrected';el('version').dispatchEvent(new Event('change'))")
    settle()
    assert evaluate("selected") == 1015
    assert evaluate("!!el('image').querySelector('img')?.naturalWidth")
    evaluate("el('play').click()")
    settle()
    settle()
    evaluate("el('play').click()")
    assert evaluate("selected") != 1015
    assert evaluate("el('play').getAttribute('aria-pressed')") == 'false'
    view.resize(640, 1100)
    evaluate("el('version').value='original';el('product').value='utility';selected=null;render();")
    settle()
    assert not evaluate("document.documentElement.scrollWidth>innerWidth")
    view.grab().save(str(path.parent / "browser-compact.png"))
    assert not page.errors, page.errors
    view.close()
    return {"renderer": "Qt WebEngine / Chromium, offscreen", "states": states,
            "missing_frame_click": "passed", "same_frame_redelivery": "passed", "playback": "passed",
            "compact_overflow": False, "javascript_errors": page.errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    args = parser.parse_args()
    path = args.review.resolve(strict=True)
    root = Path(__file__).resolve().parents[1] / "artifacts"
    if not path.is_relative_to(root) or path.name != "review.html":
        parser.error("Use a generated artifacts/.../review.html")
    result = verify(path)
    (path.parent / "browser-verification.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
