"""Build the installable copy from the owner's current project without editing it."""
import ast
from pathlib import Path
import re
import subprocess
import sys
import traceback

KIT = Path(__file__).resolve().parent
PROJECT = KIT.parent
BUILD = KIT / "build"
BRAND_ICON = KIT / "assets" / "Sorting-Machine.ico"
BRAND_LOGO = KIT / "assets" / "Sorting-Machine.png"

WELCOME = '''    def show_first_launch_welcome():
        if window.settings.get("first_launch_welcome_seen") is True:
            return
        NoticeDialog.inform(
            window, "info", "Welcome to Sorting Machine",
            "Choose a folder to see where each file will go. "
            "When the preview looks right, click Start Sorting.",
            "To put files back, open Undo History and choose the sorting session.",
        )
        window.settings["first_launch_welcome_seen"] = True
        save_settings(window.settings)

    QTimer.singleShot(400, window, show_first_launch_welcome)
'''


def prepare(source):
    """Add branding and the first-run notice to the copy used by the installer."""
    tree = ast.parse(source)
    entry = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"), None)
    if entry is None or not entry.body:
        raise ValueError("The main() startup function could not be found in main.py.")
    last = entry.body[-1]
    if not isinstance(last, ast.Return) or ast.unparse(last.value) != "app.exec()":
        raise ValueError("The main() startup code has changed. Review the first-launch insertion before building.")
    version = next((n.value.value for n in tree.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "APP_VERSION" for t in n.targets)
                    and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)), "")
    if not re.fullmatch(r"[0-9][A-Za-z0-9 .+_-]*", version):
        raise ValueError("Set APP_VERSION in main.py to a version string, for example 3.16.")
    lines = source.splitlines(keepends=True)
    lines.insert(last.lineno - 1, WELCOME)
    result = "".join(lines)
    # Support the original 3.16 source as well as the portable EXE path update.
    result = result.replace(
        "BASE_DIRECTORY = Path(__file__).resolve().parent\n",
        'BASE_DIRECTORY = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent\n',
        1,
    )
    # PyInstaller extracts this asset beside the bundled module. User data
    # still goes beside the installed executable via BASE_DIRECTORY.
    app_name_line = "    app.setApplicationName(APP_NAME)\n"
    logo_paint_lines = '''class LogoMark(QWidget):
    """The Sorting Machine mark: three sorted bars in a rounded square."""

    def __init__(self, size: int = 36, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
'''
    if result.count(app_name_line) != 1 or result.count(logo_paint_lines) != 1:
        raise ValueError("The application startup or LogoMark code has changed. Review the branding insertion.")
    result = result.replace(
        app_name_line,
        app_name_line + '    app.setWindowIcon(QIcon(str(Path(__file__).with_name("Sorting-Machine.png"))))\n',
        1,
    )
    result = result.replace(
        logo_paint_lines,
        logo_paint_lines + """
        icon = QApplication.windowIcon()
        if not icon.isNull():
            icon.paint(painter, self.rect())
            painter.end()
            return
""",
        1,
    )
    compile(result, "main.py", "exec")
    return result, version


def build():
    BUILD.mkdir(exist_ok=True)
    with (BUILD / "build.log").open("w", encoding="utf-8") as log:
        try:
            # PyInstaller may finish a build with missing imports. Check the GUI first.
            import shiboken6
            from PySide6 import QtCore, QtGui, QtWidgets
            source = (PROJECT / "main.py").read_text(encoding="utf-8-sig")
            result, version = prepare(source)
            staged = BUILD / "main.py"
            staged.write_text(result, encoding="utf-8")
            subprocess.run([
                sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile",
                "--windowed", "--name", "Sorting Machine", "--paths", str(PROJECT),
                "--icon", str(BRAND_ICON), "--add-data", f"{BRAND_LOGO}:.",
                "--specpath", str(BUILD), "--workpath", str(BUILD / "work"),
                "--distpath", str(BUILD / "dist"), str(staged),
            ], cwd=PROJECT, stdout=log, stderr=subprocess.STDOUT, check=True)
            (BUILD / "version.iss").write_text(f'#define AppVersion "{version}"\n', encoding="ascii")
        except Exception:
            traceback.print_exc(file=log)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(build())
