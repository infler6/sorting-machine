"""
SORTING MACHINE 3.19
A Windows offline file organizer built with Python and PySide6.

Version 3.8 is a full interface redesign: a dark, rounded, minimalist
look with a sidebar, a folder analysis dashboard with charts, card-based
history, and Windows 11 style progress dialogs with pause and resume.
Every sorting, Archives, undo, and history rule is unchanged.

Version 3.9 adds an Analysis page in the sidebar that stays open after
sorting and shows what was actually sorted, and names whole drives such
as D:\\ correctly in the history instead of leaving them blank.

Version 3.10 lets any sorting session be undone from its own card, not
only the latest one, and makes Activity and Undo History minimal: each
session is one compact row that expands to show its full details.

Version 3.11 explains every file an undo could not put back: the reason
in plain words, what to do about it, and a list of the files by type.

Version 3.12 adds a Settings page with seven themes: Device (follows
Windows), Dark, Light, and four colour palettes - Modern vintage,
Burgundy retro, Retro midnight, and Vintage olive. The choice is saved in
sorting_machine_settings.json beside this file.

Version 3.13 adds motion: pages slide or fade into each other, the sidebar
selection glides, buttons glow on hover and ripple when clicked, details
open smoothly, dialogs rise in, charts grow, and scrolling glides.
Settings > Motion offers Slide, Fade, or Off, at three speeds.

Version 3.14 makes the Dark theme charcoal grey instead of deep purple,
and adds a small sun-and-moon switch to the top-right corner of the
Organize, Analysis, Activity, and Undo History pages for flipping between
Light and Dark in one click.

Version 3.15 removes purple everywhere. Light is now cream with navy
(#E8DCC0 and #1B2C48), Dark uses cream for its buttons, the charts use
seven colours with no violet, and the page slide is a solid push instead
of a see-through blend.

Version 3.16 removes the Off choice from Settings > Motion, leaving Slide
and Fade, and makes the sliding pill in the sidebar one solid colour (cream
with navy text in Dark and Light) that draws the names it passes over in
its own text colour, so they read clearly while it glides.

Version 3.17 applies the cream and navy Sorting Machine logo to the window
icon and sidebar across themes. The branded installer uses the same design.

Version 3.18 prevents sorting a whole user profile or Windows application
data. Scans and Archives skip links and junctions and protect the app's history.
Protected locations are blocked. Other sorts require one, two, or three
confirmations based on the selected folder and the files in the preview.

FEATURES
========
1. Select any local folder.
2. Recursively scan its subfolders.
3. Classify files by extension.
4. Preview every planned move before confirmation.
5. Move files using a background QThread.
6. Report progress and allow cooperative cancellation.
7. Avoid overwriting existing files.
8. Store sorting history in SQLite.
9. Preserve the existing sorting_history.db format.
10. Undo any sorting session from its own card.
11. Restore files to their original locations.
12. Remove only empty destination folders that the sorter created.
13. Preserve pre-existing and non-empty folders.
14. Keep the interface responsive during scanning and sorting.
15. Move every empty folder in the root into one Archives folder.
16. Move archived folders back to their original locations during undo.
17. Choose a folder with a button or by dragging it onto the window.
18. Folder analysis with total size, charts, and a category breakdown.
19. Pause and resume sorting and undo between files.
20. Seven themes on the Settings page, remembered between sessions.
21. Smooth motion throughout, with Slide or Fade and three speeds.
22. A light/dark switch on the Organize, Analysis, Activity, and Undo pages.

IMPORTANT
=========
Keep this file beside sorting_history.db.
Do not delete sorting_history.db if you want to preserve old history.
Test with copies of files before using important personal folders.

Run:
    python main.py
"""

from __future__ import annotations

import errno
import json
import math
import os
import re
import sys
import shutil
import sqlite3
import stat
import threading
import uuid

from pathlib import Path, PurePath
from datetime import datetime
from enum import IntEnum
from typing import Optional

import shiboken6
from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QEasingCurve,
    QElapsedTimer,
    QEvent,
    QModelIndex,
    QObject,
    QParallelAnimationGroup,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    Signal,
    QVariantAnimation,
    QAbstractAnimation,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QGuiApplication,
    QPolygonF,
    QRadialGradient,
    QRegion,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListView,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QToolTip,
    QVBoxLayout,
    QWidget,
)


# =============================================================================
# APPLICATION CONSTANTS
# =============================================================================

APP_NAME = "Sorting Machine"
APP_VERSION = "3.19"

APP_ENTRY = Path(
    sys.executable if getattr(sys, "frozen", False) else __file__
).resolve()
BASE_DIRECTORY = (
    APP_ENTRY.parent if getattr(sys, "frozen", False) else APP_ENTRY.parents[1]
)
DATABASE_PATH = BASE_DIRECTORY / "sorting_history.db"

# Interface settings, such as the theme. Kept apart from the history
# database so that deleting it only resets the look.
SETTINGS_PATH = BASE_DIRECTORY / "sorting_machine_settings.json"

# Supported extensions are used as folder names.
# For example, photo.jpg is moved into the JPG folder.
SUPPORTED_EXTENSIONS = {
    # Image formats
    "JPG",
    "JPEG",
    "PNG",
    "WEBP",
    "GIF",
    "SVG",
    "BMP",

    # Video formats
    "MP4",
    "MKV",
    "AVI",
    "MOV",
    "WEBM",

    # Audio formats
    "MP3",
    "WAV",
    "FLAC",
    "AAC",
    "M4A",

    # Document formats
    "PDF",
    "DOC",
    "DOCX",
    "TXT",
    "XLSX",
    "PPTX",

    # Archive formats
    "ZIP",
    "RAR",
    "7Z",
    "TAR",
    "GZ",

    # Application installers
    "EXE",
    "MSI",
    "APK",

    # Disk image formats
    "ISO",
    "IMG",
    "VHD",
    "VHDX",

    # Programming and web formats
    "PY",
    "JAVA",
    "C",
    "CPP",
    "HTML",
    "CSS",
    "JS",
}

# Folders emptied by sorting are collected here instead of being left
# behind as a scattered set of empty folders. Archives is treated as one of
# our own folders, so a later scan never looks inside it again.
ARCHIVE_FOLDER_NAME = "Archives"

# Unknown extensions and files without extensions have their own folders.
DESTINATION_FOLDERS = SUPPORTED_EXTENSIONS | {
    "OTHER",
    "NO_EXTENSION",
    ARCHIVE_FOLDER_NAME.upper(),
}

# Windows drops these files into folders to remember a custom icon or a
# thumbnail. They are folder decoration rather than anything the user put
# there, so a folder holding nothing else still counts as empty.
IGNORABLE_FILENAMES = frozenset({
    "desktop.ini",
    "thumbs.db",
})

REPOSITORY_METADATA_NAMES = frozenset({".git", ".hg", ".svn"})
WINDOWS_VOLUME_METADATA_NAMES = frozenset({
    "$recycle.bin", "system volume information", "windowsapps", "wpsystem",
})
PROJECT_FILE_NAMES = frozenset({
    ".env", "cargo.toml", "cmakelists.txt", "docker-compose.yml", "docker-compose.yaml",
    "dockerfile", "go.mod", "package.json", "pom.xml", "pyproject.toml",
    "pyvenv.cfg", "requirements.txt",
})
SENSITIVE_FILE_EXTENSIONS = frozenset({
    ".dll", ".ost", ".pst", ".sys", ".vbox", ".vhd", ".vhdx", ".vmdk", ".vmx",
})
LAUNCHER_EXTENSIONS = frozenset({".bat", ".cmd", ".exe", ".lnk", ".ps1"})
PROJECT_ROOT_MARKERS = REPOSITORY_METADATA_NAMES | {"package.json", "pyproject.toml", "pyvenv.cfg"}


class SortRisk(IntEnum):
    NORMAL = 1
    ELEVATED = 2
    HIGH = 3


# =============================================================================
# GENERAL UTILITY FUNCTIONS
# =============================================================================

def timestamp_now() -> str:
    """Return a local timestamp suitable for a history record."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def normalized_path(path: Path) -> str:
    """
    Produce a normalized absolute path.

    Windows paths are case-insensitive in normal configurations. normcase
    helps avoid planning two destinations that differ only by letter case.
    """
    return os.path.normcase(os.path.abspath(str(path)))


def display_value(value) -> str:
    """Convert a database or Python value into a display-safe string."""
    if value is None:
        return ""
    return str(value)


def is_empty_directory(path: Path) -> bool:
    """
    Return True only if path is a directory with no entries.

    This function does not remove anything. It is a read-only check.
    """
    try:
        if not path.exists():
            return False

        if not path.is_dir():
            return False

        return next(path.iterdir(), None) is None

    except OSError:
        return False


def folder_display_name(path) -> str:
    """
    Return a folder's name for display.

    A whole drive such as D:\\ has no folder name, which used to leave a
    blank label in the history. A drive is shown as "D: Drive" instead.
    """
    if not isinstance(path, PurePath):
        path = Path(str(path))

    name = path.name.strip()
    if name:
        return name

    if path.drive:
        return f"{path.drive} Drive"

    return str(path) or "Unknown folder"


def classify_move_error(error: OSError) -> tuple[str, str]:
    """
    Turn a failed move into a problem code and the exact system message.

    The codes are explained in plain words by UNDO_PROBLEMS in the
    interface section, for example "in_use" means another program had the
    file open.
    """
    winerror = getattr(error, "winerror", None)
    number = getattr(error, "errno", None)
    detail = str(error)

    if winerror in (32, 33):
        return "in_use", detail
    if winerror == 206 or number == errno.ENAMETOOLONG:
        return "too_long", detail
    if winerror in (39, 112) or number == errno.ENOSPC:
        return "disk_full", detail
    if winerror in (2, 3) or isinstance(error, FileNotFoundError):
        return "vanished", detail
    if winerror == 5 or isinstance(error, PermissionError):
        return "permission", detail
    return "error", detail


def diagnose_unrestored_file(
    original: Path,
    destination: Path,
    recorded: Optional[tuple[str, str]] = None,
) -> tuple[str, str]:
    """
    Explain why a sorted file is not back at its original location.

    What can be seen right now comes first: the sorted file is gone, the
    sorted path is now a folder, or the original spot is taken. Otherwise
    the reason recorded by the last undo is used, such as a file that was
    open in another program. With neither, the undo simply has not reached
    the file yet, for example because it was cancelled.

    This function is read-only.
    """
    try:
        if not destination.exists():
            return "missing", ""
        if not destination.is_file():
            return "not_file", ""
        if original.exists():
            return "occupied", ""
    except OSError as error:
        return classify_move_error(error)

    # A recorded reason only counts if it cannot be seen now, such as a
    # file that was open in another program. Reasons about where files are
    # were just checked above, so an old one no longer applies.
    if recorded is not None and recorded[0] not in ("missing", "not_file", "occupied"):
        return recorded

    return "pending", ""


def diagnose_archived_folder(original: Path, archived: Path) -> str:
    """Explain why an archived folder is not back. This function is read-only."""
    try:
        if not archived.is_dir():
            return "folder_missing"
        if original.exists():
            return "folder_occupied"
    except OSError:
        return "folder_missing"

    return "folder_pending"


def is_within_directory(candidate: Path, parent: Path) -> bool:
    """Compare resolved path components, including the directory itself."""
    try:
        candidate.resolve().relative_to(parent.resolve())
        return True
    except (ValueError, OSError, RuntimeError):
        return False


def is_path_redirect(path: Path) -> bool:
    """Identify symlinks, Windows junctions and other reparse points."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def absolute_environment_path(name: str) -> Optional[Path]:
    value = os.environ.get(name)
    if value and Path(value).is_absolute():
        return Path(value)
    return None


def is_sort_metadata(path: Path) -> bool:
    """Recognize repository internals and Windows volume metadata."""
    name = path.name.casefold()
    return name in REPOSITORY_METADATA_NAMES or (
        os.name == "nt"
        and path.parent == Path(path.anchor)
        and name in WINDOWS_VOLUME_METADATA_NAMES
    )


def validate_sort_root(folder: Path) -> Path:
    """Reject protected locations before scanning or moving any files."""
    folder = folder.absolute()
    for path in (folder, *folder.parents):
        if is_path_redirect(path):
            raise ValueError("This path uses a link, junction, or cloud placeholder. Choose a regular folder.")

    folder = folder.resolve(strict=True)
    if not folder.is_dir():
        raise ValueError("Choose an existing folder to sort.")
    if any(is_sort_metadata(path) for path in (folder, *folder.parents)):
        raise ValueError("This folder contains data managed by Windows or version control. Choose a personal folder.")
    home = Path.home().resolve()

    protected = []
    if os.name == "nt":
        windows = (
            absolute_environment_path("SystemRoot") or absolute_environment_path("WINDIR")
            or Path(r"C:\Windows")
        )
        system_drive = Path(windows.anchor)
        if folder == system_drive:
            raise ValueError(
                "Sorting the entire Windows drive could break Windows and installed apps. "
                "Choose the specific folder that contains the files you want to sort."
            )
        profile_parent = home.parent
        if folder.is_relative_to(profile_parent):
            parts = folder.relative_to(profile_parent).parts
            other_profile = len(parts) == 1 and folder != home
            profile_appdata = len(parts) > 1 and parts[1].casefold() == "appdata"
            if other_profile or profile_appdata:
                raise ValueError("A Windows user profile or its AppData cannot be sorted. Choose a specific personal folder.")
        protected.extend((windows, home / "AppData"))
        protected.extend(system_drive / name for name in (
            "Program Files", "Program Files (x86)", "ProgramData", "Recovery",
        ))
        for key in (
            "APPDATA", "LOCALAPPDATA", "ProgramData", "ProgramFiles",
            "ProgramFiles(x86)", "ProgramW6432", "TEMP", "TMP",
        ):
            path = absolute_environment_path(key)
            if path is not None:
                protected.append(path)

    if is_within_directory(home, folder):
        raise ValueError(
            "Sorting your entire user folder could move files Windows and your apps need. "
            "Choose a specific personal folder instead."
        )

    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        protected.append(Path(bundle))

    for path in protected:
        if is_within_directory(folder, path) or is_within_directory(path, folder):
            raise ValueError(
                "This location includes Windows or application data. "
                "Choose a specific personal folder."
            )

    return folder


def assess_sort_risk(folder: Path, file_plan: list[dict]) -> tuple[SortRisk, list[str]]:
    """Use the selected scope and the actual preview to explain the risk."""
    high = []
    elevated = []
    if folder == Path(folder.anchor):
        high.append("The selection covers an entire drive or network share.")

    standard = QStandardPaths.StandardLocation
    desktop = QStandardPaths.writableLocation(standard.DesktopLocation)
    if desktop and is_within_directory(Path(desktop), folder):
        high.append("The selection covers the Desktop. Shortcuts and files on it could be moved.")

    cloud_roots = [
        absolute_environment_path(key) for key in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
    ]
    if any(path is not None and is_within_directory(path, folder) for path in cloud_roots):
        high.append("The selection covers a OneDrive folder. File moves may also sync to other devices.")

    for location, label in (
        (standard.DownloadLocation, "Downloads"), (standard.DocumentsLocation, "Documents"),
        (standard.PicturesLocation, "Pictures"), (standard.MoviesLocation, "Videos"),
        (standard.MusicLocation, "Music"),
    ):
        path = QStandardPaths.writableLocation(location)
        if path and is_within_directory(Path(path), folder):
            elevated.append(f"The selection covers the full {label} folder and its subfolders.")

    project_files: list[str] = []
    sensitive_files: list[str] = []
    launcher = ""
    for item in file_plan:
        name = os.path.basename(item["source"])
        extension = os.path.splitext(name)[1].casefold()
        if len(project_files) < 3 and (
            name.casefold() in PROJECT_FILE_NAMES or extension in {".csproj", ".sln", ".slnx"}
        ):
            project_files.append(name)
        if extension in SENSITIVE_FILE_EXTENSIONS and len(sensitive_files) < 3:
            sensitive_files.append(name)
        if not launcher and extension in LAUNCHER_EXTENSIONS:
            launcher = name

    if project_files:
        high.append(f"Moving project or environment files such as {', '.join(project_files)} may break builds or tools.")
    elif any(
        os.path.lexists(parent / marker)
        for parent in (folder, *folder.parents)
        for marker in PROJECT_ROOT_MARKERS
    ):
        high.append("The selection is inside a project or development environment. Moving files can break it.")
    if sensitive_files:
        high.append(f"Files such as {', '.join(sensitive_files)} may be used by apps, email, or virtual machines.")
    if launcher:
        elevated.append(f"Moving a launcher, script, or shortcut such as {launcher} can break links to its current path.")

    count = len(file_plan)
    if count >= 10_000:
        high.append(f"This sort would move {count:,} files in one operation.")
    elif count >= 1_000:
        elevated.append(f"This sort would move {count:,} files in one operation.")

    if high:
        return SortRisk.HIGH, high + elevated
    if elevated:
        return SortRisk.ELEVATED, elevated
    return SortRisk.NORMAL, []


def is_active_app_file(path: Path) -> bool:
    """Protect the running app and its history, settings and temporary files."""
    if normalized_path(path) == normalized_path(APP_ENTRY):
        return True
    if normalized_path(path.parent) != normalized_path(BASE_DIRECTORY):
        return False
    name = path.name.casefold()
    return name in {
        SETTINGS_PATH.name.casefold(),
        f"{SETTINGS_PATH.name.casefold()}.tmp",
    } or name.startswith(("sorting_history.db", "sorting_history."))


def raise_walk_error(error: OSError) -> None:
    """An unreadable directory cannot be verified empty."""
    raise error


def is_recursively_empty(path: Path) -> bool:
    """
    Return True only if path is a directory holding no files anywhere.

    A folder containing nothing but other empty folders counts as empty,
    and so does a folder holding only the Windows decoration files listed
    in IGNORABLE_FILENAMES. Any other file, and any symbolic link, makes
    the folder non-empty. This keeps the archiving step away from anything
    that still holds real data.

    This function is read-only. It never moves or removes anything.
    """
    try:
        if not path.is_dir() or is_sort_metadata(path) or is_path_redirect(path):
            return False

        for current_root, directories, filenames in os.walk(
            path,
            followlinks=False,
            onerror=raise_walk_error,
        ):
            for filename in filenames:
                if filename.casefold() not in IGNORABLE_FILENAMES:
                    return False

            current_path = Path(current_root)

            for directory_name in directories:
                child = current_path / directory_name
                if is_sort_metadata(child) or is_path_redirect(child):
                    return False

        return True

    except OSError:
        return False


def unique_directory_path(desired_path: Path) -> Path:
    """
    Return a directory path that does not already exist.

    If Archives\\Work exists, the next candidates are Archives\\Work (1),
    Archives\\Work (2), and so on. A folder is never merged into, or
    written over, an existing folder that has the same name.
    """
    candidate = desired_path
    number = 1

    while candidate.exists():
        candidate = desired_path.with_name(
            f"{desired_path.name} ({number})"
        )
        number += 1

    return candidate


# =============================================================================
# FILE CLASSIFICATION
# =============================================================================

class FileClassifier:
    """Classify files into one folder per file extension."""

    @staticmethod
    def get_extension(file_path: Path) -> str:
        """Return the uppercase extension without the dot."""
        return file_path.suffix.lower().lstrip(".").upper()

    @classmethod
    def get_destination_folder(cls, file_path: Path) -> str:
        """
        Return the folder name for a file.

        Examples:
            image.jpg       -> JPG
            presentation    -> NO_EXTENSION
            archive.xyz     -> OTHER
            installer.exe   -> EXE
        """
        extension = cls.get_extension(file_path)

        if not extension:
            return "NO_EXTENSION"

        if extension in SUPPORTED_EXTENSIONS:
            return extension

        return "OTHER"

    @staticmethod
    def is_sorter_destination_folder(folder_name: str) -> bool:
        """Check whether a folder name is one of our destination folders."""
        return folder_name.upper() in DESTINATION_FOLDERS


# =============================================================================
# DESTINATION PLANNING
# =============================================================================

class DestinationPlanner:
    """Create destination paths without planned or existing collisions."""

    @staticmethod
    def unique_path(
        desired_path: Path,
        reserved: Optional[set[str]] = None,
    ) -> Path:
        """
        Return a path that does not already exist.

        If report.pdf exists, the next candidates are report (1).pdf,
        report (2).pdf, and so on.
        """
        if reserved is None:
            reserved = set()

        candidate = desired_path
        number = 1

        while (
            candidate.exists()
            or normalized_path(candidate) in reserved
        ):
            candidate = desired_path.with_name(
                f"{desired_path.stem} ({number}){desired_path.suffix}"
            )
            number += 1

        return candidate

    @classmethod
    def plan_destination(
        cls,
        selected_root: Path,
        source: Path,
        reserved: set[str],
    ) -> Path:
        """Build the extension folder destination for a source file."""
        folder_name = FileClassifier.get_destination_folder(source)
        destination_directory = selected_root / folder_name
        desired_path = destination_directory / source.name

        return cls.unique_path(desired_path, reserved)


# =============================================================================
# SQLITE DATABASE MANAGER
# =============================================================================

class DatabaseManager:
    """
    Manage sorting history.

    Database migration:
        Older versions already have the sorting_history table.
        This version adds created_folder if it does not exist.

    Existing records receive created_folder = 0. We cannot safely guess
    whether an old destination folder existed before an older sort.
    """

    def __init__(self, database_path: Path = DATABASE_PATH):
        self.database_path = Path(database_path)
        self.connection = sqlite3.connect(self.database_path)
        try:
            self.connection.execute("PRAGMA foreign_keys = ON")
            self.create_or_upgrade_schema()
        except Exception:
            self.connection.close()
            raise

    def create_or_upgrade_schema(self) -> None:
        """Create the history table and safely add missing columns."""
        tables = {row[0] for row in self.connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )}
        if "sorting_history" in tables:
            existing_columns = {row[1] for row in self.connection.execute(
                "PRAGMA table_info(sorting_history)"
            )}
            needs_upgrade = (
                not {"undone", "created_folder"}.issubset(existing_columns)
                or not {"archived_folders", "undo_problems", "archive_cleanup_problems"}.issubset(tables)
            )
            if needs_upgrade:
                backup_path = self.backup("before-upgrade")
                if backup_path is None:
                    raise RuntimeError("Database upgrade stopped: a backup could not be created.")
                try:
                    backup_connection = sqlite3.connect(backup_path)
                    try:
                        valid = backup_connection.execute("PRAGMA integrity_check").fetchone()
                    finally:
                        backup_connection.close()
                    if valid != ("ok",):
                        raise RuntimeError("Database upgrade stopped: backup integrity check failed.")
                except sqlite3.Error as error:
                    raise RuntimeError("Database upgrade stopped: backup validation failed.") from error
        self.connection.execute("BEGIN")
        try:
            self._apply_schema_changes()
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise

    def _apply_schema_changes(self) -> None:
        """Apply one additive schema upgrade in a single transaction."""
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sorting_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id TEXT NOT NULL,
                original_path TEXT NOT NULL,
                destination_path TEXT NOT NULL,
                filename TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                undone INTEGER NOT NULL DEFAULT 0,
                created_folder INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        columns = {
            row[1]
            for row in self.connection.execute(
                "PRAGMA table_info(sorting_history)"
            ).fetchall()
        }

        if "created_folder" not in columns:
            self.connection.execute(
                """
                ALTER TABLE sorting_history
                ADD COLUMN created_folder INTEGER NOT NULL DEFAULT 0
                """
            )

        if "undone" not in columns:
            self.connection.execute(
                """
                ALTER TABLE sorting_history
                ADD COLUMN undone INTEGER NOT NULL DEFAULT 0
                """
            )

        self.connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sorting_history_batch
            ON sorting_history(batch_id, undone, id)
            """
        )

        # Added in version 3.5 for the Archives feature.
        # CREATE TABLE IF NOT EXISTS leaves an existing database untouched,
        # so no sorting record is changed, cleared, or lost.
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS archived_folders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id TEXT NOT NULL,
                original_path TEXT NOT NULL,
                archived_path TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                restored INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        self.connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_archived_folders_batch
            ON archived_folders(batch_id, restored, id)
            """
        )

        self.add_undo_problems_table()
        self.connection.execute("""CREATE TABLE IF NOT EXISTS archive_cleanup_problems (
            batch_id TEXT NOT NULL,
            archive_path TEXT NOT NULL,
            code TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            timestamp TEXT NOT NULL,
            PRIMARY KEY (batch_id, archive_path))""")

    def add_undo_problems_table(self) -> None:
        """
        Added in version 3.11: why a file could not be put back by undo.

        This is a new, separate table. The sorting_history table and every
        existing record stay exactly as they are. A file that is restored
        later has its problem row removed. The caller validates the
        pre-upgrade backup before this method runs on an existing database.
        """
        exists = self.connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'undo_problems'"
        ).fetchone()

        if exists:
            return

        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS undo_problems (
                record_id INTEGER PRIMARY KEY,
                batch_id TEXT NOT NULL,
                code TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT '',
                timestamp TEXT NOT NULL
            )
            """
        )
        self.connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_undo_problems_batch
            ON undo_problems(batch_id)
            """
        )

    def backup(self, label: str) -> Optional[Path]:
        """
        Copy the whole database to a new file beside it, using SQLite's
        own backup feature so the copy is consistent. Existing backups are
        never overwritten. Returns the backup path, or None on failure.
        """
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        target = self.database_path.with_name(
            f"{self.database_path.stem}.{label}.{stamp}{self.database_path.suffix}"
        )

        if target.exists():
            return None

        try:
            copy = sqlite3.connect(target)
            try:
                self.connection.backup(copy)
            finally:
                copy.close()
            return target
        except sqlite3.Error:
            return None

    def create_worker_connection(self) -> sqlite3.Connection:
        """
        Create a connection for a worker thread.

        SQLite connections should be created and used in the same thread.
        """
        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
        )
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def fetch_history(self) -> list[tuple]:
        """Fetch all history records, newest first."""
        return self.connection.execute(
            """
            SELECT
                id,
                filename,
                original_path,
                destination_path,
                timestamp,
                undone,
                created_folder,
                batch_id
            FROM sorting_history
            ORDER BY id DESC
            """
        ).fetchall()

    def latest_undoable_batch(self) -> Optional[str]:
        """Return the latest batch that still contains undoable records."""
        result = self.connection.execute(
            """
            SELECT batch_id
            FROM sorting_history
            WHERE undone = 0
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()

        return result[0] if result else None

    def fetch_batch_moves(self, batch_id: str) -> list[tuple]:
        """Fetch active moves from a batch, newest record first."""
        return self.connection.execute(
            """
            SELECT
                id,
                original_path,
                destination_path,
                created_folder
            FROM sorting_history
            WHERE batch_id = ? AND undone = 0
            ORDER BY id DESC
            """,
            (batch_id,),
        ).fetchall()

    def mark_record_undone(self, record_id: int) -> None:
        """Mark one history record as undone."""
        self.connection.execute(
            """
            UPDATE sorting_history
            SET undone = 1
            WHERE id = ?
            """,
            (record_id,),
        )
        self.connection.commit()

    def fetch_batch_records(self, batch_id: str) -> list[tuple]:
        """Fetch (original path, destination path) for every move in a batch."""
        return self.connection.execute(
            """
            SELECT original_path, destination_path
            FROM sorting_history
            WHERE batch_id = ?
            ORDER BY id
            """,
            (batch_id,),
        ).fetchall()

    def fetch_batch_archived_folders(self, batch_id: str) -> list[tuple]:
        """
        Fetch the folders a batch moved into Archives.

        Only folders that have not been moved back yet are returned.
        """
        return self.connection.execute(
            """
            SELECT
                id,
                original_path,
                archived_path
            FROM archived_folders
            WHERE batch_id = ? AND restored = 0
            ORDER BY id DESC
            """,
            (batch_id,),
        ).fetchall()

    def close(self) -> None:
        """Close the main-window database connection."""
        if self.connection is not None:
            self.connection.close()


# =============================================================================
# BACKGROUND SCANNING WORKER
# =============================================================================

class ScanWorker(QThread):
    """
    Scan a folder recursively without freezing the application.

    The worker does not move, rename, or delete files.
    """

    progress = Signal(str, int)
    completed = Signal(object, object, bool)
    failed = Signal(str)

    def __init__(self, folder: Path):
        super().__init__()
        self.folder = Path(folder)
        self.cancel_event = threading.Event()

    def request_cancel(self) -> None:
        """Ask the scanner to stop at its next safe checkpoint."""
        self.cancel_event.set()

    def should_skip_directory(
        self,
        current_path: Path,
        directory_name: str,
    ) -> bool:
        """Skip links, protected metadata and existing root destination folders."""
        directory_path = current_path / directory_name

        try:
            if is_sort_metadata(directory_path) or is_path_redirect(directory_path):
                return True
        except OSError:
            return True

        if current_path == self.folder:
            if FileClassifier.is_sorter_destination_folder(
                directory_name
            ):
                return True

        return False

    def run(self) -> None:
        files: list[dict[str, str]] = []
        errors: list[str] = []
        reserved: set[str] = set()
        cancelled = False

        try:
            if not self.folder.exists() or not self.folder.is_dir():
                self.failed.emit(
                    "The selected folder does not exist or is inaccessible."
                )
                return

            self.folder = validate_sort_root(self.folder)

            def record_walk_error(error: OSError) -> None:
                errors.append(f"{getattr(error, 'filename', None) or self.folder}: {error}")

            for current_root, directories, filenames in os.walk(
                self.folder,
                followlinks=False,
                onerror=record_walk_error,
            ):
                if self.cancel_event.is_set():
                    cancelled = True
                    break

                current_path = Path(current_root)

                directories[:] = [
                    name
                    for name in directories
                    if not self.should_skip_directory(
                        current_path,
                        name,
                    )
                ]
                # Keep collision numbering stable across repeated scans.
                directories.sort(key=lambda name: (name.casefold(), name))

                for filename in sorted(filenames, key=lambda name: (name.casefold(), name)):
                    if self.cancel_event.is_set():
                        cancelled = True
                        break

                    source = current_path / filename

                    try:
                        if is_sort_metadata(source) or is_path_redirect(source) or is_active_app_file(source):
                            continue

                        if not source.is_file():
                            continue

                        # desktop.ini and Thumbs.db belong to the folder
                        # they sit in. Sorting them away would strip a
                        # folder of its Windows settings and fill OTHER
                        # with copies, so they are left where they are.
                        if filename.casefold() in IGNORABLE_FILENAMES:
                            continue

                        destination = DestinationPlanner.plan_destination(
                            self.folder,
                            source,
                            reserved,
                        )

                        # Do not propose a move for a file we could not read.
                        try:
                            size = source.stat().st_size
                        except OSError as error:
                            errors.append(f"{source}: {error}")
                            continue

                        reserved.add(normalized_path(destination))

                        files.append(
                            {
                                "source": str(source),
                                "destination": str(destination),
                                "size": size,
                                "category": (
                                    FileClassifier.get_destination_folder(
                                        source
                                    )
                                ),
                            }
                        )

                    except (OSError, PermissionError) as error:
                        errors.append(f"{source}: {error}")

                self.progress.emit(
                    f"Scanned {len(files)} files...",
                    len(files),
                )

                if cancelled:
                    break

            self.completed.emit(files, errors, cancelled)

        except Exception as error:
            self.failed.emit(str(error))


# =============================================================================
# BACKGROUND SORTING WORKER
# =============================================================================

class SortWorker(QThread):
    """
    Move files in the background and save each successful move to SQLite.

    created_folder is true only when the destination directory did not
    exist immediately before this worker created it.

    After a complete sorting pass, every empty folder in the selected root
    is moved into one Archives folder. Each moved folder is recorded so
    that undo can put it back where it came from.
    """

    # percent, done, total, file name, from folder, to folder
    progress = Signal(int, int, int, str, str, str)
    stage = Signal(str)
    completed = Signal(int, int, int, object, bool, str)
    failed = Signal(str)

    def __init__(
        self,
        file_plan: list[dict],
        selected_root: Path,
    ):
        super().__init__()
        self.file_plan = list(file_plan)
        self.selected_root = Path(selected_root)
        self.cancel_event = threading.Event()
        self.pause_event = threading.Event()

    def request_cancel(self) -> None:
        """Request cancellation between file operations."""
        self.cancel_event.set()

    def set_paused(self, paused: bool) -> None:
        """Pause or resume between files. A move in progress always finishes."""
        if paused:
            self.pause_event.set()
        else:
            self.pause_event.clear()

    def wait_while_paused(self) -> None:
        """Hold the worker while paused. Cancelling also ends the wait."""
        while self.pause_event.is_set() and not self.cancel_event.is_set():
            self.msleep(100)

    @staticmethod
    def get_safe_destination(destination: Path) -> Path:
        """Recheck for destination collisions immediately before moving."""
        return DestinationPlanner.unique_path(destination)

    @staticmethod
    def insert_history(
        connection: sqlite3.Connection,
        batch_id: str,
        source: Path,
        destination: Path,
        created_folder: bool,
    ) -> None:
        """Insert a history record for a completed move."""
        connection.execute(
            """
            INSERT INTO sorting_history (
                batch_id,
                original_path,
                destination_path,
                filename,
                timestamp,
                undone,
                created_folder
            )
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (
                batch_id,
                str(source),
                str(destination),
                source.name,
                timestamp_now(),
                int(created_folder),
            ),
        )

    @staticmethod
    def insert_archived_folder(
        connection: sqlite3.Connection,
        batch_id: str,
        original: Path,
        archived: Path,
    ) -> None:
        """Insert a record for one folder moved into Archives."""
        connection.execute(
            """
            INSERT INTO archived_folders (
                batch_id,
                original_path,
                archived_path,
                timestamp,
                restored
            )
            VALUES (?, ?, ?, ?, 0)
            """,
            (
                batch_id,
                str(original),
                str(archived),
                timestamp_now(),
            ),
        )

    def archive_empty_folders(
        self,
        connection: sqlite3.Connection,
        batch_id: str,
    ) -> tuple[list[tuple[Path, Path]], list[tuple[str, str]]]:
        """
        Move every empty folder in the selected root into Archives.

        Each direct child folder of the root is checked. A folder is moved
        when it holds no files anywhere inside it, whether this sorting run
        emptied it or it was already empty beforehand. Its own empty
        subfolders travel with it, so the original shape stays readable:

            D:\\Downloads\\Work\\2024    becomes
            D:\\Downloads\\Archives\\Work\\2024

        A folder holding even one real file is left exactly where it is,
        and so is a Windows shortcut folder such as My Music. Nothing is
        deleted and nothing is written over.

        Returns the folders moved, and a list of (name, reason) pairs for
        every folder left behind, so the result can explain itself.
        """
        archived: list[tuple[Path, Path]] = []
        skipped: list[tuple[str, str]] = []

        archive_root = self.selected_root / ARCHIVE_FOLDER_NAME

        try:
            if is_path_redirect(archive_root):
                return archived, [(ARCHIVE_FOLDER_NAME, "A link or junction is in the way")]
            entries = sorted(
                self.selected_root.iterdir(),
                key=lambda item: item.name.casefold(),
            )

        except OSError:
            return archived, skipped

        for folder in entries:
            try:
                if not folder.is_dir():
                    continue

                # Never archive one of the application's own folders.
                if is_sort_metadata(folder) or FileClassifier.is_sorter_destination_folder(folder.name):
                    continue

                # A junction or symbolic link is never moved. Windows uses
                # these for folders such as My Music inside Documents.
                if is_path_redirect(folder):
                    skipped.append(
                        (folder.name, "Windows shortcut folder")
                    )
                    continue

                if not is_recursively_empty(folder):
                    skipped.append(
                        (folder.name, "still contains files")
                    )
                    continue

                create_archive_root(connection, archive_root)

                target = unique_directory_path(
                    archive_root / folder.name
                )
                if is_path_redirect(target):
                    skipped.append((folder.name, "A link or junction is in the way"))
                    continue
                shutil.move(
                    str(folder),
                    str(target),
                )

                try:
                    self.insert_archived_folder(
                        connection,
                        batch_id,
                        folder,
                        target,
                    )
                    connection.commit()

                except sqlite3.Error as history_error:
                    try:
                        connection.rollback()
                    except sqlite3.Error:
                        pass

                    # Best-effort rollback so the folder stays tracked.
                    if target.exists() and not folder.exists():
                        try:
                            shutil.move(str(target), str(folder))
                        except (OSError, shutil.Error) as restore_error:
                            skipped.append((
                                folder.name,
                                f"history save failed ({history_error}); folder remains at "
                                f"{target}; original path: {folder}; restore error: {restore_error}",
                            ))
                            continue
                    skipped.append(
                        (folder.name, "history could not be saved")
                    )
                    continue

                archived.append((folder, target))

                self.stage.emit(
                    f"Moved \u201c{folder.name}\u201d into {ARCHIVE_FOLDER_NAME}"
                )

            except (OSError, shutil.Error, sqlite3.Error) as error:
                # An inaccessible or locked folder is simply left alone.
                skipped.append((folder.name, f"could not be moved: {error}"))
                continue

        return archived, skipped

    def move_one_file(
        self,
        connection: sqlite3.Connection,
        batch_id: str,
        source: Path,
        planned_destination: Path,
    ) -> bool:
        """
        Move one file and record it.

        If the history insert fails after the file move, attempt to restore
        the file to its original path. This reduces untracked moves.
        """
        if not source.exists():
            return False

        if not source.is_file() or is_active_app_file(source):
            return False
        # Recheck the source tree in case the path changed after the preview.
        for path in (source, *source.parents):
            if is_sort_metadata(path) or is_path_redirect(path):
                return False
            if path == self.selected_root:
                break

        destination = self.get_safe_destination(planned_destination)
        if is_path_redirect(destination.parent) or is_path_redirect(destination):
            return False

        # Record whether the destination folder existed before this move.
        folder_existed_before = destination.parent.exists()

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        if destination.exists():
            return False

        shutil.move(
            str(source),
            str(destination),
        )

        try:
            self.insert_history(
                connection,
                batch_id,
                source,
                destination,
                created_folder=not folder_existed_before,
            )
            connection.commit()

        except Exception as history_error:
            try:
                connection.rollback()
            except sqlite3.Error:
                pass

            # A failed commit must not leave an unrecorded move unnoticed.
            if destination.exists() and not source.exists():
                try:
                    source.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(destination), str(source))
                except (OSError, shutil.Error) as restore_error:
                    raise RuntimeError(
                        f"History save failed and the file could not be restored. "
                        f"Find it at {destination}; original path: {source}. "
                        f"Restore error: {restore_error}"
                    ) from history_error

            raise

        return True

    def run(self) -> None:
        successful = 0
        failed = 0
        cancelled = False
        archived: list[tuple[Path, Path]] = []
        skipped: list[tuple[str, str]] = []
        batch_id = str(uuid.uuid4())
        connection: Optional[sqlite3.Connection] = None

        try:
            self.selected_root = validate_sort_root(self.selected_root)
            connection = sqlite3.connect(
                DATABASE_PATH,
                timeout=30,
            )

            total = len(self.file_plan)

            for index, item in enumerate(self.file_plan):
                self.wait_while_paused()

                if self.cancel_event.is_set():
                    cancelled = True
                    break

                source = Path(item["source"])
                destination = Path(item["destination"])

                try:
                    moved = self.move_one_file(
                        connection,
                        batch_id,
                        source,
                        destination,
                    )

                    if moved:
                        successful += 1
                    else:
                        failed += 1

                except (OSError, shutil.Error, sqlite3.Error):
                    failed += 1

                percentage = (
                    int(((index + 1) / total) * 100)
                    if total
                    else 100
                )

                self.progress.emit(
                    percentage,
                    index + 1,
                    total,
                    source.name,
                    str(source.parent),
                    str(destination.parent),
                )

            # Archiving runs only after a complete sorting pass. A
            # cancelled run leaves every folder exactly where it is.
            if not cancelled:
                self.stage.emit(
                    f"Moving empty folders into {ARCHIVE_FOLDER_NAME}..."
                )
                archived, skipped = self.archive_empty_folders(
                    connection,
                    batch_id,
                )

            self.completed.emit(
                successful,
                failed,
                len(archived),
                skipped,
                cancelled,
                batch_id,
            )

        except Exception as error:
            self.failed.emit(str(error))

        finally:
            if connection is not None:
                connection.close()


# =============================================================================
# BACKGROUND REVERSE-SORTING WORKER
# =============================================================================


def ensure_archive_tracking(connection: sqlite3.Connection) -> None:
    """Track only directories whose creation this application witnessed."""
    connection.execute("""CREATE TABLE IF NOT EXISTS owned_archives (
        path TEXT PRIMARY KEY, device TEXT NOT NULL, inode TEXT NOT NULL)""")
    connection.commit()


def validate_undo_paths(root: Path, source: Path, target: Path) -> None:
    """Reject protected roots, redirects and paths outside the recorded root."""
    root = validate_sort_root(root)
    for candidate in (source, target):
        absolute = candidate.absolute()
        if not absolute.is_relative_to(root):
            raise ValueError("An undo path is outside its recorded folder.")
        for component in (absolute, *absolute.parents):
            if is_path_redirect(component) or is_sort_metadata(component):
                raise ValueError("An undo path uses a redirected or protected location.")


def create_archive_root(connection: sqlite3.Connection, path: Path) -> None:
    ensure_archive_tracking(connection)
    try:
        path.mkdir()
    except FileExistsError:
        return
    identity = path.stat()
    try:
        connection.execute("INSERT OR REPLACE INTO owned_archives VALUES (?, ?, ?)",
                           (str(path), str(identity.st_dev), str(identity.st_ino)))
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        path.rmdir()
        raise

class ReverseSortWorker(QThread):
    """
    Restore the files from one sorting batch in the background.

    The worker emits progress after each file. It uses its own SQLite
    connection because a SQLite connection must not be shared between
    threads. Only empty folders recorded as sorter-created are removed.

    Folders that this batch moved into Archives are put back first, so the
    original folder tree exists again before any file returns to it.
    """

    # percent, done, total, file name, from folder, to folder
    progress = Signal(int, int, int, str, str, str)
    # {problem code: number of files}, emitted just before completed
    problems = Signal(object)
    completed = Signal(int, int, int, int, bool)
    failed = Signal(str)

    def __init__(
        self,
        database_path: Path,
        moves: list[tuple],
        archived_folders: Optional[list[tuple]] = None,
        batch_id: str = "",
    ):
        super().__init__()
        self.database_path = Path(database_path)
        self.moves = list(moves)
        self.archived_folders = list(archived_folders or [])
        self.batch_id = batch_id
        self.problem_counts: dict[str, int] = {}
        self.cancel_event = threading.Event()
        self.pause_event = threading.Event()

    @staticmethod
    def record_problem(
        connection: sqlite3.Connection,
        record_id: int,
        batch_id: str,
        code: str,
        detail: str,
    ) -> None:
        """
        Remember why a file could not be restored.

        This is only an explanation for the user. It runs outside the file
        move, so a failure here can never affect any file.
        """
        try:
            connection.execute(
                """
                INSERT OR REPLACE INTO undo_problems
                    (record_id, batch_id, code, detail, timestamp)
                VALUES (?, ?, ?, ?, ?)
                """,
                (record_id, batch_id, code, detail, timestamp_now()),
            )
            connection.commit()
        except sqlite3.Error:
            connection.rollback()

    @staticmethod
    def clear_problem(connection: sqlite3.Connection, record_id: int) -> None:
        """Forget an old problem once the file has been restored."""
        try:
            connection.execute("DELETE FROM undo_problems WHERE record_id = ?", (record_id,))
            connection.commit()
        except sqlite3.Error:
            connection.rollback()

    @staticmethod
    def record_archive_warning(connection: sqlite3.Connection, batch_id: str,
                               archive: Path, code: str, detail: str) -> None:
        """Keep an unresolved Archives cleanup warning across restarts."""
        try:
            connection.execute("""INSERT OR REPLACE INTO archive_cleanup_problems
                (batch_id, archive_path, code, detail, timestamp)
                VALUES (?, ?, ?, ?, ?)""",
                (batch_id, str(archive), code, detail, timestamp_now()))
            connection.commit()
        except sqlite3.Error:
            connection.rollback()

    @staticmethod
    def clear_archive_warnings(connection: sqlite3.Connection, archive: Path) -> None:
        """A removed Archives folder resolves warnings from every session."""
        connection.execute("DELETE FROM archive_cleanup_problems WHERE archive_path = ?",
                           (str(archive),))
        connection.commit()

    def request_cancel(self) -> None:
        """Request cancellation between file restores."""
        self.cancel_event.set()

    def set_paused(self, paused: bool) -> None:
        """Pause or resume between files. A restore in progress finishes."""
        if paused:
            self.pause_event.set()
        else:
            self.pause_event.clear()

    def wait_while_paused(self) -> None:
        """Hold the worker while paused. Cancelling also ends the wait."""
        while self.pause_event.is_set() and not self.cancel_event.is_set():
            self.msleep(100)

    @staticmethod
    def remove_empty_folder(folder: Path) -> bool:
        """Remove one empty directory; never recursively delete contents."""
        try:
            if not folder.exists() or not folder.is_dir():
                return False
            folder.rmdir()
            return True
        except OSError:
            # A non-empty or inaccessible directory is preserved.
            return False

    def restore_archived_folders(
        self,
        connection: sqlite3.Connection,
    ) -> int:
        """
        Move archived folders back to their original locations.

        This runs before any file is restored, so the original folder tree
        exists again before the files return to it.

        A folder is never moved on top of something that already sits at
        the original path. In that case the folder is left inside Archives
        and the file restore below recreates what it needs.
        """
        restored_folders = 0

        for record_id, original_text, archived_text in self.archived_folders:
            self.wait_while_paused()
            if self.cancel_event.is_set():
                break
            original = Path(original_text)
            archived = Path(archived_text)

            try:
                validate_undo_paths(archived.parent.parent, archived, original)
                if not archived.is_dir() or archived.is_symlink():
                    continue

                if original.exists():
                    continue

                original.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                shutil.move(
                    str(archived),
                    str(original),
                )

                try:
                    connection.execute(
                        """
                        UPDATE archived_folders
                        SET restored = 1
                        WHERE id = ?
                        """,
                        (record_id,),
                    )
                    connection.commit()

                except sqlite3.Error:
                    connection.rollback()

                    # Best-effort rollback keeps the folder tracked.
                    if original.exists() and not archived.exists():
                        shutil.move(
                            str(original),
                            str(archived),
                        )
                    continue

                restored_folders += 1

            except ValueError:
                self.problem_counts["unsafe_path"] = self.problem_counts.get("unsafe_path", 0) + 1
                continue
            except (OSError, shutil.Error):
                continue

        return restored_folders

    def cleanup_archives(self, connection: sqlite3.Connection) -> int:
        """Check this session's roots, including previously restored records."""
        roots = {Path(row[0]).parent.parent for row in connection.execute(
            "SELECT destination_path FROM sorting_history WHERE batch_id = ?",
            (self.batch_id,))}
        roots.update(Path(row[0]).parent.parent for row in connection.execute(
            "SELECT archived_path FROM archived_folders WHERE batch_id = ?",
            (self.batch_id,)))
        removed = 0
        ensure_archive_tracking(connection)
        for root in roots:
            archive = root / ARCHIVE_FOLDER_NAME
            row = connection.execute(
                "SELECT device, inode FROM owned_archives WHERE path = ?",
                (str(archive),)).fetchone()
            if row is None:
                continue
            try:
                validate_undo_paths(root, archive, archive)
                if is_path_redirect(archive):
                    continue
                identity = archive.stat()
                if row != (str(identity.st_dev), str(identity.st_ino)):
                    continue
                # rmdir is the final authority, even if content changes now.
                archive.rmdir()
                removed += 1
                connection.execute("DELETE FROM owned_archives WHERE path = ?", (str(archive),))
                connection.commit()
                self.clear_archive_warnings(connection, archive)
            except FileNotFoundError:
                self.clear_archive_warnings(connection, archive)
                continue
            except OSError as error:
                code = "archive_nonempty" if error.errno in (
                    errno.ENOTEMPTY, errno.EEXIST) or getattr(error, "winerror", None) == 145 else "archive_cleanup"
                self.problem_counts[code] = self.problem_counts.get(code, 0) + 1
                self.record_archive_warning(connection, self.batch_id, archive, code, str(error))
            except sqlite3.Error:
                connection.rollback()
                self.problem_counts["archive_cleanup"] = self.problem_counts.get("archive_cleanup", 0) + 1
                self.record_archive_warning(connection, self.batch_id, archive, "archive_cleanup", "History update failed")
            except ValueError as error:
                self.problem_counts["archive_cleanup"] = self.problem_counts.get("archive_cleanup", 0) + 1
                self.record_archive_warning(connection, self.batch_id, archive, "archive_cleanup", str(error))
            except Exception as error:
                self.problem_counts["archive_cleanup"] = self.problem_counts.get("archive_cleanup", 0) + 1
                self.record_archive_warning(connection, self.batch_id, archive, "archive_cleanup", str(error))
        return removed

    def run(self) -> None:
        restored = 0
        failed = 0
        restored_folders = 0
        removed_folders = 0
        cancelled = False
        folders_to_cleanup: set[Path] = set()
        connection = None

        try:
            connection = sqlite3.connect(
                self.database_path,
                timeout=30,
            )

            # Folders come back first. The files below are then restored
            # into the original tree instead of a freshly recreated one.
            restored_folders = self.restore_archived_folders(connection)


            total = len(self.moves)

            for index, move in enumerate(self.moves):
                self.wait_while_paused()

                if self.cancel_event.is_set():
                    cancelled = True
                    break

                record_id, original_text, destination_text, created_folder = move
                original = Path(original_text)
                destination = Path(destination_text)

                problem: Optional[tuple[str, str]] = None

                try:
                    validate_undo_paths(destination.parent.parent, destination, original)
                    if not destination.exists():
                        problem = ("missing", "")
                    elif not destination.is_file():
                        problem = ("not_file", "")
                    elif original.exists():
                        # Never overwrite a file already at the original path.
                        problem = ("occupied", "")
                    else:
                        original.parent.mkdir(
                            parents=True,
                            exist_ok=True,
                        )

                        shutil.move(
                            str(destination),
                            str(original),
                        )

                        try:
                            connection.execute(
                                """
                                UPDATE sorting_history
                                SET undone = 1
                                WHERE id = ?
                                """,
                                (record_id,),
                            )
                            connection.commit()

                        except sqlite3.Error:
                            connection.rollback()

                            # Best-effort rollback if history update fails.
                            if original.exists() and not destination.exists():
                                destination.parent.mkdir(
                                    parents=True,
                                    exist_ok=True,
                                )
                                shutil.move(
                                    str(original),
                                    str(destination),
                                )
                            raise

                        restored += 1
                        self.clear_problem(connection, record_id)

                        if created_folder:
                            folders_to_cleanup.add(destination.parent)

                except sqlite3.Error as error:
                    problem = ("database", str(error))
                except ValueError as error:
                    problem = ("unsafe_path", str(error))
                except (OSError, shutil.Error) as error:
                    problem = classify_move_error(error)

                if problem is not None:
                    failed += 1
                    code, detail = problem
                    self.problem_counts[code] = self.problem_counts.get(code, 0) + 1
                    self.record_problem(connection, record_id, self.batch_id, code, detail)

                percentage = int(((index + 1) / total) * 100) if total else 100
                self.progress.emit(
                    percentage,
                    index + 1,
                    total,
                    destination.name,
                    str(destination.parent),
                    str(original.parent),
                )

            # Clean up only after all eligible files have been restored.
            # rmdir() succeeds only for empty folders.
            ordered_folders = sorted(
                folders_to_cleanup,
                key=lambda item: len(item.parts),
                reverse=True,
            )

            for folder in ordered_folders:
                if self.remove_empty_folder(folder):
                    removed_folders += 1

            try:
                removed_folders += self.cleanup_archives(connection)
            except Exception:
                self.problem_counts["archive_cleanup"] = self.problem_counts.get("archive_cleanup", 0) + 1
            for _, original_text, archived_text in self.archived_folders:
                if Path(archived_text).exists():
                    code = diagnose_archived_folder(Path(original_text), Path(archived_text))
                    self.problem_counts[code] = self.problem_counts.get(code, 0) + 1
            self.problems.emit(dict(self.problem_counts))
            self.completed.emit(
                restored,
                failed,
                restored_folders,
                removed_folders,
                cancelled,
            )

        except Exception as error:
            self.failed.emit(str(error))

        finally:
            if connection is not None:
                connection.close()


# =============================================================================
# BACKGROUND HISTORY REFRESH WORKER
# =============================================================================

class HistoryRefreshWorker(QThread):
    """Load and group history records without blocking the GUI thread."""

    progress = Signal(int, int, str)
    completed = Signal(object, object)
    failed = Signal(str)

    def __init__(self, database_path: Path):
        super().__init__()
        self.database_path = Path(database_path)

    @staticmethod
    def diagnose_session(
        batch_records: list[tuple],
        undone_count: int,
        recorded_problems: dict[int, tuple[str, str]],
        archived_left: list[tuple[str, str]],
        cleanup_warnings: list[tuple[str, str, str]] = (),
    ) -> Optional[dict]:
        """
        Explain what an undo left behind, or None when nothing needs it.

        A session is checked once an undo has started on it: some files
        are back, an undo recorded a problem, or the files are back but an
        archived folder is not. A session nobody has tried to undo yet is
        simply "Not undone" and has nothing to explain.
        """
        total = len(batch_records)
        has_recorded = any(row[0] in recorded_problems for row in batch_records)
        started = undone_count > 0 or has_recorded or bool(cleanup_warnings)

        if not started or (undone_count == total and not archived_left and not cleanup_warnings):
            return None

        files = []
        counts: dict[str, int] = {}

        for row in batch_records:
            if bool(row[5]):
                continue

            original = Path(row[2])
            destination = Path(row[3])
            code, detail = diagnose_unrestored_file(
                original,
                destination,
                recorded_problems.get(row[0]),
            )
            counts[code] = counts.get(code, 0) + 1
            files.append({
                "name": destination.name,
                "category": destination.parent.name or "OTHER",
                "code": code,
                "detail": detail,
                "original": str(original),
                "destination": str(destination),
            })

        folders = []
        for original_text, archived_text in archived_left:
            code = diagnose_archived_folder(Path(original_text), Path(archived_text))
            counts[code] = counts.get(code, 0) + 1
            folders.append({
                "name": Path(original_text).name,
                "code": code,
                "original": original_text,
                "archived": archived_text,
            })

        for archive_path, code, detail in cleanup_warnings:
            counts[code] = counts.get(code, 0) + 1
            folders.append({
                "name": Path(archive_path).name,
                "code": code,
                "detail": detail,
                "original": str(Path(archive_path).parent),
                "archived": archive_path,
                "cleanup": True,
            })

        if not files and not folders:
            return None

        return {"files": files, "folders": folders, "counts": counts}

    def run(self) -> None:
        connection = None
        try:
            connection = sqlite3.connect(self.database_path, timeout=30)
            records = connection.execute(
                """
                SELECT id, filename, original_path, destination_path,
                       timestamp, undone, created_folder, batch_id
                FROM sorting_history
                ORDER BY id DESC
                """
            ).fetchall()

            # Archived folder counts per sorting session. A database from
            # an older version has an empty table here, not an error.
            archived_counts: dict[str, dict[str, int]] = {}

            for row in connection.execute(
                """
                SELECT batch_id,
                       COUNT(*),
                       SUM(CASE WHEN restored = 0 THEN 1 ELSE 0 END)
                FROM archived_folders
                GROUP BY batch_id
                """
            ).fetchall():
                archived_counts[row[0]] = {
                    "total": int(row[1] or 0),
                    "still_archived": int(row[2] or 0),
                }

            # Reasons recorded by earlier undo runs (version 3.11 and later).
            recorded_problems: dict[int, tuple[str, str]] = {}
            for record_id, code, detail in connection.execute(
                "SELECT record_id, code, detail FROM undo_problems"
            ).fetchall():
                recorded_problems[record_id] = (code, detail or "")

            cleanup_warnings: dict[str, list[tuple[str, str, str]]] = {}
            for batch_id, archive_path, code, detail in connection.execute(
                "SELECT batch_id, archive_path, code, detail FROM archive_cleanup_problems"
            ).fetchall():
                cleanup_warnings.setdefault(batch_id, []).append(
                    (archive_path, code, detail or "")
                )

            # Archived folders that are still in Archives, per session.
            folders_still_archived: dict[str, list[tuple[str, str]]] = {}
            for batch_id, original_text, archived_text in connection.execute(
                """
                SELECT batch_id, original_path, archived_path
                FROM archived_folders
                WHERE restored = 0
                ORDER BY id
                """
            ).fetchall():
                folders_still_archived.setdefault(batch_id, []).append(
                    (original_text, archived_text)
                )

            total = len(records)
            batches: dict[str, list[tuple]] = {}

            for index, record in enumerate(records, start=1):
                batch_id = record[7]
                batches.setdefault(batch_id, []).append(record)

                # Reading is the first 60% of the bar, grouping the rest,
                # so the bar climbs once instead of running 0-100 twice.
                percent = int(index * 60 / total) if total else 60
                if index == total or index % max(1, total // 100) == 0:
                    self.progress.emit(
                        percent, index, f"Reading {record[1]}"
                    )

            # Oldest sorting session first. Sessions sorted within the same
            # second fall back to the order their records were written.
            ordered = sorted(
                batches.items(),
                key=lambda item: (
                    min((row[4] for row in item[1]), default=""),
                    min((row[0] for row in item[1]), default=0),
                ),
            )

            sessions = []
            batch_count = len(ordered)

            for session_index, (batch_id, batch_records) in enumerate(
                ordered, start=1
            ):
                categories: dict[str, dict[str, int]] = {}
                root_path = ""
                undone_count = 0

                for row in batch_records:
                    destination = Path(row[3])
                    category = destination.parent.name or "OTHER"
                    root_path = str(destination.parent.parent)

                    if category not in categories:
                        categories[category] = {"total": 0, "undone": 0}

                    categories[category]["total"] += 1
                    if bool(row[5]):
                        categories[category]["undone"] += 1
                        undone_count += 1

                total_files = len(batch_records)
                batch_warnings = cleanup_warnings.get(batch_id, [])
                archived_left = folders_still_archived.get(batch_id, [])
                if undone_count == total_files and archived_left:
                    undo_status = "Folders pending"
                elif undone_count == total_files and batch_warnings:
                    undo_status = "Restored with cleanup warning"
                elif undone_count == total_files:
                    undo_status = "Fully undone"
                elif undone_count:
                    undo_status = f"Partially undone ({undone_count}/{total_files})"
                else:
                    undo_status = "Not undone"

                archived_info = archived_counts.get(batch_id, {})

                problems = self.diagnose_session(
                    batch_records,
                    undone_count,
                    recorded_problems,
                    archived_left,
                    batch_warnings,
                )

                sessions.append({
                    "problems": problems,
                    "archived_total": archived_info.get("total", 0),
                    "archived_still_archived": archived_info.get(
                        "still_archived", 0
                    ),
                    "batch_id": batch_id,
                    "selected_path": root_path,
                    "selected_folder": (
                        folder_display_name(root_path) if root_path else "Unknown folder"
                    ),
                    "total_files": total_files,
                    "session_date": min(
                        (row[4] for row in batch_records), default="Unknown date"
                    ),
                    "undo_status": undo_status,
                    "categories": categories,
                })

                percent = 60 + (
                    int(session_index * 40 / batch_count) if batch_count else 40
                )
                self.progress.emit(
                    percent, session_index,
                    f"Organising session {session_index} of {batch_count}"
                )

            # The batch that "Undo latest" will reverse, or None.
            latest_row = connection.execute(
                """
                SELECT batch_id FROM sorting_history
                WHERE undone = 0
                ORDER BY id DESC LIMIT 1
                """
            ).fetchone()

            latest = latest_row[0] if latest_row else None

            self.completed.emit(sessions, latest)

        except Exception as error:
            self.failed.emit(str(error))
        finally:
            if connection is not None:
                connection.close()


# =============================================================================
# DESIGN SYSTEM AND THEMES
# =============================================================================
#
# Every colour the interface uses comes from a theme. THEMES holds the six
# complete themes. The Theme class always holds the colours of the theme in
# use: apply_theme_values() copies a theme into it. Drawing code reads Theme
# at the moment it draws, so switching themes recolours the whole interface.
#
# Each theme was checked before it was added:
#   - Text contrast (WCAG 2): body text 7:1 or more on cards and pages,
#     secondary and accent text 4.5:1, faint text 3.5:1, button labels 4.5:1.
#   - Chart colours: the eight documented data-visualisation hues, in an
#     order that passes the colour-blindness, normal-vision, lightness, and
#     chroma checks against that theme's own card colour.

THEMES: dict[str, dict] = {
    "dark": {
        "name": "Dark", "description": "Charcoal grey, easy on the eyes", "is_dark": True,
        "swatches": ["#24262A", "#E8DCC0", "#1B2C48"],
        "WINDOW_TOP": "#24262A", "WINDOW_BOTTOM": "#16171A", "GLOW": "#C9CDD6", "GLOW_ALPHA": 16,
        "SIDEBAR_TOP": "#35373D", "SIDEBAR_BOTTOM": "#1E1F23", "SIDEBAR_TEXT": "#F3F4F6",
        "NAV_SELECTED_BG": "#E8DCC0", "NAV_SELECTED_BORDER": "#E8DCC0", "NAV_SELECTED_TEXT": "#1B2C48",
        "SURFACE": "#27292E", "SURFACE_RAISED": "#303238", "BORDER": "#383B42", "TRACK": "#1D1E22",
        "TEXT": "#EDEEF1", "MUTED": "#A7AAB3", "FAINT": "#868993",
        "ACCENT": "#E8DCC0", "ACCENT_END": "#D6C59D", "ACCENT_SOFT": "#A9BEDF", "ON_ACCENT": "#1B2C48",
        "TITLE_START": "#F4F5F7", "TITLE_END": "#9DA2AD",
        "SUCCESS": "#34D399", "WARNING": "#F5C451", "DANGER": "#FF6B7A",
        "OVERLAY": "#FFFFFF",
        "HERO_DARK": "#26282C", "HERO_PANEL": "#3B3E45", "HERO_PANEL_HOVER": "#474A52",
        "HERO_WORDMARK": "#E8E9EC", "HERO_INK": "#D7D9DE", "HERO_BUTTON_TEXT": "#F4F5F7",
        "CHART_COLORS": ["#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#338ced", "#eb6263"],
        "OTHERS_COLOR": "#6E717A",
        "LOGO_START": "#E8DCC0", "LOGO_END": "#D6C59D", "LOGO_INK": "#1B2C48",
    },
    "light": {
        "name": "Light", "description": "Cream with navy accents", "is_dark": False,
        "swatches": ["#F4EEE2", "#1B2C48", "#E8DCC0"],
        "WINDOW_TOP": "#F4EEE2", "WINDOW_BOTTOM": "#E8DCC0", "GLOW": "#FFFFFF", "GLOW_ALPHA": 90,
        "SIDEBAR_TOP": "#1B2C48", "SIDEBAR_BOTTOM": "#111D31", "SIDEBAR_TEXT": "#E8DCC0",
        "NAV_SELECTED_BG": "#E8DCC0", "NAV_SELECTED_BORDER": "#E8DCC0", "NAV_SELECTED_TEXT": "#1B2C48",
        "SURFACE": "#FBF8F1", "SURFACE_RAISED": "#FFFDF8", "BORDER": "#E2D6BA", "TRACK": "#E6DCC5",
        "TEXT": "#1B2C48", "MUTED": "#4D5A6E", "FAINT": "#6B7485",
        "ACCENT": "#1B2C48", "ACCENT_END": "#2B4571", "ACCENT_SOFT": "#2C5A96", "ON_ACCENT": "#F4EDDC",
        "TITLE_START": "#1B2C48", "TITLE_END": "#3B5E92",
        "SUCCESS": "#1D7A4E", "WARNING": "#8A5A0B", "DANGER": "#B3363A",
        "OVERLAY": "#1B2C48",
        "HERO_DARK": "#F1EAD9", "HERO_PANEL": "#1B2C48", "HERO_PANEL_HOVER": "#26395C",
        "HERO_WORDMARK": "#E8DCC0", "HERO_INK": "#1B2C48", "HERO_BUTTON_TEXT": "#F4EDDC",
        "CHART_COLORS": ["#257de0", "#f47230", "#00b894", "#008a17", "#ee7fac", "#f2a600", "#ec4647"],
        "OTHERS_COLOR": "#A69E8B",
        "LOGO_START": "#E8DCC0", "LOGO_END": "#D6C59D", "LOGO_INK": "#1B2C48",
    },
    "modern_vintage": {
        "name": "Modern vintage", "description": "Charcoal with lime and cream", "is_dark": True,
        "swatches": ["#D4E157", "#F2E8D5", "#262626"],
        "WINDOW_TOP": "#2C2C2C", "WINDOW_BOTTOM": "#1E1E1E", "GLOW": "#D4E157", "GLOW_ALPHA": 20,
        "SIDEBAR_TOP": "#262626", "SIDEBAR_BOTTOM": "#191919", "SIDEBAR_TEXT": "#F2E8D5",
        "NAV_SELECTED_BG": "#D4E157", "NAV_SELECTED_BORDER": "#D4E157", "NAV_SELECTED_TEXT": "#262626",
        "SURFACE": "#333333", "SURFACE_RAISED": "#3B3B3B", "BORDER": "#454545", "TRACK": "#454545",
        "TEXT": "#F2E8D5", "MUTED": "#C2B9A8", "FAINT": "#A0998C",
        "ACCENT": "#D4E157", "ACCENT_END": "#B9CB3C", "ACCENT_SOFT": "#D4E157", "ON_ACCENT": "#262626",
        "TITLE_START": "#D4E157", "TITLE_END": "#F2E8D5",
        "SUCCESS": "#7ED9A0", "WARNING": "#F2C35B", "DANGER": "#FF8577",
        "OVERLAY": "#F2E8D5",
        "HERO_DARK": "#262626", "HERO_PANEL": "#D4E157", "HERO_PANEL_HOVER": "#DDE87A",
        "HERO_WORDMARK": "#262626", "HERO_INK": "#F2E8D5", "HERO_BUTTON_TEXT": "#262626",
        "CHART_COLORS": ["#0aac23", "#e24d8b", "#d28e05", "#00a888", "#e76624", "#338ced", "#eb6263"],
        "OTHERS_COLOR": "#77736B",
        "LOGO_START": "#D4E157", "LOGO_END": "#B9CB3C", "LOGO_INK": "#262626",
    },
    "burgundy_retro": {
        "name": "Burgundy retro", "description": "Burgundy and amber on cream", "is_dark": False,
        "swatches": ["#651D32", "#F4E6CF", "#EBA94D"],
        "WINDOW_TOP": "#F7ECD9", "WINDOW_BOTTOM": "#EFDFC4", "GLOW": "#EBA94D", "GLOW_ALPHA": 46,
        "SIDEBAR_TOP": "#702238", "SIDEBAR_BOTTOM": "#4C1425", "SIDEBAR_TEXT": "#F4E6CF",
        "NAV_SELECTED_BG": "#EBA94D", "NAV_SELECTED_BORDER": "#EBA94D", "NAV_SELECTED_TEXT": "#4C1425",
        "SURFACE": "#FCF6EC", "SURFACE_RAISED": "#FFFBF4", "BORDER": "#E8D5B5", "TRACK": "#ECDDC2",
        "TEXT": "#3B1120", "MUTED": "#6E404B", "FAINT": "#8A6870",
        "ACCENT": "#651D32", "ACCENT_END": "#8A2D45", "ACCENT_SOFT": "#7D2540", "ON_ACCENT": "#F4E6CF",
        "TITLE_START": "#651D32", "TITLE_END": "#A4502A",
        "SUCCESS": "#2A7148", "WARNING": "#8F550C", "DANGER": "#B3302A",
        "OVERLAY": "#3B1120",
        "HERO_DARK": "#F4E6CF", "HERO_PANEL": "#651D32", "HERO_PANEL_HOVER": "#7A2540",
        "HERO_WORDMARK": "#EBA94D", "HERO_INK": "#4C1425", "HERO_BUTTON_TEXT": "#F4E6CF",
        "CHART_COLORS": ["#ec4647", "#f2a600", "#ee7fac", "#008a17", "#00b894", "#257de0", "#f47230"],
        "OTHERS_COLOR": "#A8968A",
        "LOGO_START": "#EBA94D", "LOGO_END": "#D98E2B", "LOGO_INK": "#4C1425",
    },
    "retro_midnight": {
        "name": "Retro midnight", "description": "Navy with sunset orange", "is_dark": True,
        "swatches": ["#172B3A", "#F5E8CE", "#F46B45"],
        "WINDOW_TOP": "#1B3245", "WINDOW_BOTTOM": "#0F1F2B", "GLOW": "#F46B45", "GLOW_ALPHA": 30,
        "SIDEBAR_TOP": "#142634", "SIDEBAR_BOTTOM": "#0C1821", "SIDEBAR_TEXT": "#F5E8CE",
        "NAV_SELECTED_BG": "#F46B45", "NAV_SELECTED_BORDER": "#F46B45", "NAV_SELECTED_TEXT": "#172B3A",
        "SURFACE": "#203A4D", "SURFACE_RAISED": "#28465B", "BORDER": "#2F4D62", "TRACK": "#2C485C",
        "TEXT": "#F5E8CE", "MUTED": "#C3BCAC", "FAINT": "#9AA4AB",
        "ACCENT": "#F46B45", "ACCENT_END": "#F7914F", "ACCENT_SOFT": "#F8936C", "ON_ACCENT": "#172B3A",
        "TITLE_START": "#F5E8CE", "TITLE_END": "#F46B45",
        "SUCCESS": "#63D6A5", "WARNING": "#F5C451", "DANGER": "#FF8A93",
        "OVERLAY": "#F5E8CE",
        "HERO_DARK": "#172B3A", "HERO_PANEL": "#F46B45", "HERO_PANEL_HOVER": "#F6815F",
        "HERO_WORDMARK": "#172B3A", "HERO_INK": "#F5E8CE", "HERO_BUTTON_TEXT": "#172B3A",
        "CHART_COLORS": ["#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#338ced", "#eb6263"],
        "OTHERS_COLOR": "#61768A",
        "LOGO_START": "#F46B45", "LOGO_END": "#F7914F", "LOGO_INK": "#172B3A",
    },
    "vintage_olive": {
        "name": "Vintage olive", "description": "Olive, amber and warm cream", "is_dark": False,
        "swatches": ["#E6A23C", "#384B35", "#F5EBD8"],
        "WINDOW_TOP": "#F8F0E2", "WINDOW_BOTTOM": "#F0E4CD", "GLOW": "#E6A23C", "GLOW_ALPHA": 40,
        "SIDEBAR_TOP": "#425840", "SIDEBAR_BOTTOM": "#2A3828", "SIDEBAR_TEXT": "#F5EBD8",
        "NAV_SELECTED_BG": "#E6A23C", "NAV_SELECTED_BORDER": "#E6A23C", "NAV_SELECTED_TEXT": "#2A3828",
        "SURFACE": "#FCF7EE", "SURFACE_RAISED": "#FFFCF6", "BORDER": "#E4D5B8", "TRACK": "#E9DDC5",
        "TEXT": "#22301F", "MUTED": "#525F4B", "FAINT": "#717763",
        "ACCENT": "#384B35", "ACCENT_END": "#4F6849", "ACCENT_SOFT": "#46613F", "ON_ACCENT": "#F5EBD8",
        "TITLE_START": "#384B35", "TITLE_END": "#A0681A",
        "SUCCESS": "#2A7362", "WARNING": "#8C5509", "DANGER": "#AD382C",
        "OVERLAY": "#22301F",
        "HERO_DARK": "#F5EBD8", "HERO_PANEL": "#384B35", "HERO_PANEL_HOVER": "#465E42",
        "HERO_WORDMARK": "#E6A23C", "HERO_INK": "#2A3828", "HERO_BUTTON_TEXT": "#F5EBD8",
        "CHART_COLORS": ["#f2a600", "#ee7fac", "#008a17", "#00b894", "#f47230", "#257de0", "#ec4647"],
        "OTHERS_COLOR": "#A39C8A",
        "LOGO_START": "#E6A23C", "LOGO_END": "#D08A24", "LOGO_INK": "#2A3828",
    },
}

# The order the Settings page shows them in. "device" is not a theme of its
# own: it follows Windows and resolves to "dark" or "light".
THEME_CHOICES = [
    "device",
    "dark",
    "light",
    "modern_vintage",
    "burgundy_retro",
    "retro_midnight",
    "vintage_olive",
]
DEFAULT_THEME = "dark"


class Theme:
    """
    The colours of the theme in use. apply_theme_values() fills every
    attribute from THEMES, so this class never has to be edited by hand.
    """

    KEY = DEFAULT_THEME
    NAME = ""
    IS_DARK = True


def to_argb(color: str, alpha: int) -> str:
    """'#AARRGGBB' for a colour with a new alpha from 0 to 255."""
    value = QColor(color)
    return f"#{alpha:02X}{value.red():02X}{value.green():02X}{value.blue():02X}"


def mix_colors(first: str, second: str, amount: float) -> str:
    """Blend amount (0 to 1) of second into first."""
    a = QColor(first)
    b = QColor(second)
    return QColor(
        round(a.red() + (b.red() - a.red()) * amount),
        round(a.green() + (b.green() - a.green()) * amount),
        round(a.blue() + (b.blue() - a.blue()) * amount),
    ).name()


def apply_theme_values(key: str) -> str:
    """Copy a theme into Theme, plus a few shades derived from it."""
    if key not in THEMES:
        key = DEFAULT_THEME

    values = THEMES[key]
    Theme.KEY = key
    Theme.NAME = values["name"]
    Theme.IS_DARK = values["is_dark"]

    for token, value in values.items():
        if token.isupper():
            setattr(Theme, token, value)

    # Hover and pressed shades of the accent gradient.
    Theme.ACCENT_HOVER = QColor(Theme.ACCENT).lighter(112).name()
    Theme.ACCENT_END_HOVER = QColor(Theme.ACCENT_END).lighter(112).name()
    Theme.ACCENT_PRESSED = QColor(Theme.ACCENT).darker(112).name()
    Theme.ACCENT_END_PRESSED = QColor(Theme.ACCENT_END).darker(112).name()

    # List cards: a soft lighter layer on dark themes, the card colour on
    # light themes, so cards always lift off the panel behind them.
    if Theme.IS_DARK:
        Theme.LIST_CARD = to_argb(Theme.OVERLAY, 15)
        Theme.LIST_CARD_HOVER = to_argb(Theme.OVERLAY, 24)
        Theme.LIST_CARD_BORDER = to_argb(Theme.OVERLAY, 20)
    else:
        Theme.LIST_CARD = Theme.SURFACE
        Theme.LIST_CARD_HOVER = mix_colors(Theme.SURFACE, Theme.OVERLAY, 0.035)
        Theme.LIST_CARD_BORDER = Theme.BORDER

    INK_CACHE.clear()
    return key


# Readable text colours are worked out once per theme and remembered here.
INK_CACHE: dict[tuple, str] = {}

apply_theme_values(DEFAULT_THEME)


# =============================================================================
# CONTRAST HELPERS
# =============================================================================

def relative_luminance(color: QColor) -> float:
    """WCAG 2 relative luminance of a colour."""
    def channel(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (
        0.2126 * channel(color.red())
        + 0.7152 * channel(color.green())
        + 0.0722 * channel(color.blue())
    )


def contrast_ratio(first: QColor, second: QColor) -> float:
    """WCAG 2 contrast ratio between two colours, from 1 to 21."""
    high, low = sorted((relative_luminance(first), relative_luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def readable_ink(color: str, minimum: float = 4.5) -> QColor:
    """
    The colour, adjusted just enough to read clearly as text on the theme's
    cards. Light themes darken it and dark themes lighten it, so a status
    or category colour stays recognisable and still legible.
    """
    key = (QColor(color).name(), Theme.KEY, minimum)

    if key not in INK_CACHE:
        ink = QColor(color)
        ink.setAlpha(255)
        surface = QColor(Theme.SURFACE)

        for _ in range(20):
            if contrast_ratio(ink, surface) >= minimum:
                break
            ink = ink.lighter(108) if Theme.IS_DARK else ink.darker(112)

        INK_CACHE[key] = ink.name()

    return QColor(INK_CACHE[key])


# =============================================================================
# SETTINGS FILE
# =============================================================================
#
# Settings live in a small JSON file beside main.py, separate from the
# sorting history database. Deleting the file simply restores defaults.

def load_settings() -> dict:
    """Read the settings file. A missing or damaged file gives defaults."""
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(settings: dict) -> bool:
    """Write the settings file safely. Returns False if it could not be saved."""
    temporary = SETTINGS_PATH.with_name(SETTINGS_PATH.name + ".tmp")

    try:
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(settings, handle, indent=2)
        os.replace(temporary, SETTINGS_PATH)
        return True
    except (OSError, TypeError, ValueError):
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def theme_choice_from(settings: dict) -> str:
    """The saved theme choice, or the default when it is missing or unknown."""
    choice = settings.get("theme")
    return choice if choice in THEME_CHOICES else DEFAULT_THEME


def detect_device_scheme() -> str:
    """'dark' or 'light', following the Windows app mode setting."""
    try:
        scheme = QGuiApplication.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return "dark"
        if scheme == Qt.ColorScheme.Light:
            return "light"
    except (AttributeError, RuntimeError):
        pass

    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                return "light" if value else "dark"
        except OSError:
            pass

    return DEFAULT_THEME


def resolve_theme_key(choice: str) -> str:
    """Turn a saved choice into a real theme: 'device' becomes dark or light."""
    if choice == "device":
        return detect_device_scheme()
    return choice if choice in THEMES else DEFAULT_THEME


def activate_theme(choice: str) -> str:
    """Apply a theme choice to the running application. Returns the theme used."""
    key = apply_theme_values(resolve_theme_key(choice))
    app = QApplication.instance()

    if app is not None:
        app.setPalette(build_palette())
        app.setStyleSheet(build_stylesheet())

    return key


# =============================================================================
# FONTS, CHART LIMITS, AND THE STYLESHEET
# =============================================================================

# Segoe UI Variable is the Windows 11 interface font. The rest are
# fallbacks so the layout stays sensible on other systems.
FONT_FAMILIES = [
    "Segoe UI Variable Text",
    "Segoe UI",
    "Inter",
    "Helvetica Neue",
    "Arial",
]

# The charts give their own colour to at most seven file types, the number
# of distinct chart colours (no violet, so no purple anywhere). Everything
# else is grouped as "Others".
FEATURED_CATEGORIES = 7

# Share of the total size at which a category counts as Large or Medium
# in the Category Breakdown table.
LARGE_SHARE = 0.25
MEDIUM_SHARE = 0.05


# @NAME@ is a Theme colour. @NAME~0.12@ is the same colour at 12% opacity.
STYLE_TEMPLATE = """
QWidget {
    color: @TEXT@;
}

QToolTip {
    background-color: @SURFACE_RAISED@;
    color: @TEXT@;
    border: 1px solid @BORDER@;
    border-radius: 8px;
    padding: 6px 9px;
}

QFrame#Sidebar {
    border-radius: 22px;
    background: qlineargradient(
        x1:0, y1:0, x2:0.35, y2:1,
        stop:0 @SIDEBAR_TOP@, stop:1 @SIDEBAR_BOTTOM@
    );
}

QPushButton#NavButton {
    background: transparent;
    color: @SIDEBAR_TEXT~0.82@;
    border: 1px solid transparent;
    border-radius: 14px;
    padding: 12px 14px;
    text-align: left;
    font-size: 14px;
    font-weight: 600;
}

QFrame#Card {
    background: @SURFACE@;
    border: 1px solid @BORDER@;
    border-radius: 18px;
}

QFrame#GlassPanel {
    background: @OVERLAY~0.04@;
    border: 1px solid @OVERLAY~0.08@;
    border-radius: 22px;
}

QFrame#DialogPanel {
    background: @SURFACE@;
    border: 1px solid @BORDER@;
    border-radius: 20px;
}

QFrame#Banner {
    background: @WARNING~0.10@;
    border: 1px solid @WARNING~0.32@;
    border-radius: 14px;
}

QFrame#Banner[tone="success"] {
    background: @SUCCESS~0.10@;
    border: 1px solid @SUCCESS~0.32@;
}

QFrame#Banner[tone="error"] {
    background: @DANGER~0.10@;
    border: 1px solid @DANGER~0.34@;
}

QFrame#SessionCard {
    background: @LIST_CARD@;
    border: 1px solid @LIST_CARD_BORDER@;
    border-radius: 16px;
}

QFrame#ProblemPanel {
    background: @WARNING~0.07@;
    border: 1px solid @WARNING~0.24@;
    border-radius: 14px;
}

QLabel#NumberBadge {
    color: @TEXT@;
    background: @OVERLAY~0.08@;
    border-radius: 16px;
}

QPushButton#DetailsButton {
    color: @MUTED@;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 12px;
    padding: 6px 10px;
}

QPushButton#DetailsButton:checked {
    color: @TEXT@;
    background: @OVERLAY~0.08@;
}

QPushButton#DetailsButton:hover {
    color: @TEXT@;
}

QPushButton#AccentSmall {
    color: @ACCENT_SOFT@;
    background: @ACCENT~0.16@;
    border: 1px solid @ACCENT_SOFT~0.30@;
    border-radius: 12px;
    padding: 6px 14px;
    font-weight: 700;
}

QPushButton#AccentSmall:disabled {
    color: @FAINT@;
    background: transparent;
    border: 1px solid @BORDER@;
}

QPushButton#Primary {
    color: @ON_ACCENT@;
    border: none;
    border-radius: 14px;
    padding: 11px 22px;
    font-weight: 700;
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 @ACCENT@, stop:1 @ACCENT_END@
    );
}

QPushButton#Primary:disabled {
    background: @TRACK@;
    color: @FAINT@;
}

QPushButton#Ghost {
    color: @TEXT@;
    background: @OVERLAY~0.05@;
    border: 1px solid @BORDER@;
    border-radius: 14px;
    padding: 10px 18px;
    font-weight: 600;
}

QPushButton#Ghost:disabled {
    color: @FAINT@;
    background: transparent;
}

QPushButton#Pill {
    color: @MUTED@;
    background: @OVERLAY~0.06@;
    border: 1.5px solid transparent;
    border-radius: 16px;
    padding: 7px 20px;
    font-weight: 700;
}

QPushButton#Pill:hover {
    color: @TEXT@;
}

QPushButton#Pill:checked {
    color: @TEXT@;
    background: @OVERLAY~0.10@;
    border: 1.5px solid @OVERLAY~0.78@;
}

QPushButton#IconButton {
    background: @OVERLAY~0.06@;
    border: none;
    border-radius: 18px;
}

QPushButton#IconButton:disabled {
    background: transparent;
}

QPushButton#HeroButton {
    color: @HERO_BUTTON_TEXT@;
    background: @HERO_PANEL@;
    border: none;
    border-radius: 18px;
    font-size: 24px;
    font-weight: 800;
    padding: 24px;
}

QPushButton#LinkButton {
    color: @WARNING@;
    background: transparent;
    border: none;
    font-weight: 700;
    padding: 4px 6px;
}

QPushButton#LinkButton:hover {
    color: @TEXT@;
}

QPushButton#Primary:focus {
    border: 2px solid @ON_ACCENT@;
}

QPushButton#Ghost:focus, QPushButton#Pill:focus,
QPushButton#DetailsButton:focus, QPushButton#AccentSmall:focus,
QPushButton#IconButton:focus, QPushButton#LinkButton:focus {
    border: 2px solid @ACCENT@;
}

QPushButton#HeroButton:focus {
    border: 2px solid @HERO_INK@;
}

QListView {
    background: transparent;
    border: 2px solid transparent;
    border-radius: 12px;
}

QListView:focus {
    border: 2px solid @ACCENT@;
}

QScrollArea {
    background: transparent;
    border: none;
}

QScrollBar:vertical {
    background: transparent;
    width: 12px;
    margin: 6px 3px 6px 3px;
}

QScrollBar::handle:vertical {
    background: @OVERLAY~0.16@;
    border-radius: 3px;
    min-height: 40px;
}

QScrollBar::handle:vertical:hover {
    background: @OVERLAY~0.30@;
}

QScrollBar::add-line, QScrollBar::sub-line {
    width: 0px;
    height: 0px;
}

QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
}
"""


STYLE_TOKEN = re.compile(r"@([A-Z_0-9]+)(?:~([0-9.]+))?@")


def css_color(value: str, alpha: Optional[float] = None) -> str:
    """A stylesheet colour, as #RRGGBB or rgba() when it is translucent."""
    color = QColor(value)

    if alpha is None:
        if color.alpha() == 255:
            return color.name()
        alpha = color.alphaF()

    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha:.3f})"


def build_stylesheet() -> str:
    """Fill the stylesheet template with the colours of the theme in use."""
    def replace(match: re.Match) -> str:
        alpha = match.group(2)
        return css_color(getattr(Theme, match.group(1)), float(alpha) if alpha else None)

    template = STYLE_TEMPLATE
    return STYLE_TOKEN.sub(replace, template)


def build_palette() -> QPalette:
    """
    A palette for anything the stylesheet does not reach, such as the
    background shown before a window paints for the first time.
    """
    palette = QPalette()
    surface = QColor(Theme.SURFACE)
    text = QColor(Theme.TEXT)

    palette.setColor(QPalette.ColorRole.Window, QColor(Theme.WINDOW_BOTTOM))
    palette.setColor(QPalette.ColorRole.WindowText, text)
    palette.setColor(QPalette.ColorRole.Base, surface)
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(Theme.SURFACE_RAISED))
    palette.setColor(QPalette.ColorRole.Text, text)
    palette.setColor(QPalette.ColorRole.Button, surface)
    palette.setColor(QPalette.ColorRole.ButtonText, text)
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(Theme.SURFACE_RAISED))
    palette.setColor(QPalette.ColorRole.ToolTipText, text)
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(Theme.FAINT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(Theme.ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(Theme.ON_ACCENT))

    return palette


def make_font(
    size: float,
    weight: QFont.Weight = QFont.Weight.Normal,
) -> QFont:
    """Return the interface font at a pixel size and weight."""
    font = QFont()
    font.setFamilies(FONT_FAMILIES)
    font.setPixelSize(int(round(size)))
    font.setWeight(weight)
    return font


def with_alpha(color: str, alpha: int) -> QColor:
    """Return a colour with a new alpha value from 0 to 255."""
    result = QColor(color)
    result.setAlpha(alpha)
    return result


def accent_html(text: str) -> str:
    """Highlight a word in rich text, like the links in the references."""
    safe = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    return f"<span style='color:{Theme.ACCENT_SOFT}; font-weight:600;'>{safe}</span>"


def escape_html(text: str) -> str:
    """Make plain text safe to place inside rich text."""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def apply_windows_dark_title_bar(widget: QWidget, dark: bool = True) -> None:
    """
    Ask Windows 10 and 11 to draw this window's title bar dark or light, to
    match the theme. This only changes how the frame looks. Any failure,
    including running on another operating system, is ignored.
    """
    if sys.platform != "win32":
        return

    try:
        import ctypes

        hwnd = int(widget.winId())
        enabled = ctypes.c_int(1 if dark else 0)

        # Attribute 20 is used by current Windows builds, 19 by older ones.
        for attribute in (20, 19):
            result = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd,
                attribute,
                ctypes.byref(enabled),
                ctypes.sizeof(enabled),
            )
            if result == 0:
                break

    except Exception:
        pass


# =============================================================================
# FORMATTING HELPERS
# =============================================================================

SIZE_UNITS = [
    ("B", 1),
    ("KB", 1024),
    ("MB", 1024 ** 2),
    ("GB", 1024 ** 3),
    ("TB", 1024 ** 4),
]


def format_size(size: float) -> str:
    """Format a byte count, for example 3.4 GB or 512 KB."""
    size = max(0.0, float(size))
    unit_name, factor = SIZE_UNITS[0]

    for name, unit_factor in SIZE_UNITS:
        if size >= unit_factor:
            unit_name, factor = name, unit_factor

    value = size / factor

    if unit_name == "B":
        return f"{int(value)} B"

    if value >= 100:
        return f"{value:.0f} {unit_name}"

    return f"{value:.1f} {unit_name}"


def nice_ticks(maximum: float, count: int = 4) -> list[float]:
    """Return evenly spaced round numbers from 0 that cover maximum."""
    if maximum <= 0:
        return [0.0, 1.0]

    raw_step = maximum / count
    magnitude = 10 ** math.floor(math.log10(raw_step))
    step = magnitude

    for multiplier in (1, 2, 2.5, 5, 10):
        step = multiplier * magnitude
        if step >= raw_step:
            break

    steps = int(math.ceil(maximum / step - 1e-9))
    return [step * index for index in range(steps + 1)]


def size_axis_ticks(maximum_bytes: float) -> list[tuple[float, str]]:
    """Return (bytes, label) pairs for a chart axis in one readable unit."""
    unit_name, factor = SIZE_UNITS[0]

    for name, unit_factor in SIZE_UNITS:
        if maximum_bytes >= unit_factor:
            unit_name, factor = name, unit_factor

    ticks = []

    for value in nice_ticks(maximum_bytes / factor):
        label = "0" if value == 0 else f"{value:g} {unit_name}"
        ticks.append((value * factor, label))

    return ticks


def format_duration(seconds: float) -> str:
    """Format a remaining-time estimate the way Windows does."""
    seconds = max(1, int(round(seconds)))

    if seconds < 60:
        return f"About {seconds} second{'s' if seconds != 1 else ''} left"

    minutes = int(round(seconds / 60))

    if minutes < 60:
        return f"About {minutes} minute{'s' if minutes != 1 else ''} left"

    hours = seconds / 3600
    return f"About {hours:.1f} hours left"


def relative_time(timestamp_text: str) -> str:
    """Turn a stored timestamp into 'just now', '3 hrs ago', and so on."""
    try:
        moment = datetime.strptime(timestamp_text, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return ""

    seconds = (datetime.now() - moment).total_seconds()

    if seconds < 60:
        return "just now"

    minutes = int(seconds // 60)
    if minutes < 60:
        return f"{minutes} min ago"

    hours = int(minutes // 60)
    if hours < 24:
        return f"{hours} hr{'s' if hours != 1 else ''} ago"

    days = int(hours // 24)
    if days < 30:
        return f"{days} day{'s' if days != 1 else ''} ago"

    months = int(days // 30)
    if months < 12:
        return f"{months} month{'s' if months != 1 else ''} ago"

    years = int(days // 365)
    return f"{years} yr{'s' if years != 1 else ''} ago"


def pick_featured_categories(rows: list[dict]) -> set[str]:
    """
    Choose up to FEATURED_CATEGORIES file types to give their own colour.

    The largest types by size and the largest by file count are taken in
    turn, so both charts show what matters most to them, while sharing one
    set of colours. rows must already be sorted largest size first.
    """
    by_size = [row["name"] for row in rows]
    by_files = [
        row["name"]
        for row in sorted(rows, key=lambda row: (-row["files"], -row["size"], row["name"]))
    ]

    picked: list[str] = []
    for index in range(len(rows)):
        for name in (by_size[index], by_files[index]):
            if name not in picked and len(picked) < FEATURED_CATEGORIES:
                picked.append(name)

    return set(picked)


def build_category_stats(file_plan: list[dict]) -> list[dict]:
    """
    Summarise a scan plan by category: file count, total size, share.

    The result is sorted largest first. Featured categories get the theme's
    chart colours in a fixed order; the rest share the neutral "Others"
    colour, matching the Others slice in the charts. A colour therefore
    always means the same file type everywhere on the page.
    """
    totals: dict[str, dict] = {}

    for item in file_plan:
        category = item.get("category") or FileClassifier.get_destination_folder(
            Path(item["source"])
        )
        entry = totals.setdefault(category, {"files": 0, "size": 0})
        entry["files"] += 1
        entry["size"] += int(item.get("size", 0) or 0)

    grand_total = sum(entry["size"] for entry in totals.values())

    rows = [
        {
            "name": name,
            "files": entry["files"],
            "size": entry["size"],
            "share": (entry["size"] / grand_total) if grand_total else 0.0,
        }
        for name, entry in totals.items()
    ]

    rows.sort(key=lambda row: (-row["size"], -row["files"], row["name"]))

    featured = pick_featured_categories(rows)
    slot = 0

    for row in rows:
        row["featured"] = row["name"] in featured
        if row["featured"]:
            row["color"] = Theme.CHART_COLORS[slot]
            slot += 1
        else:
            row["color"] = Theme.OTHERS_COLOR

    return rows


def chart_rows(rows: list[dict]) -> list[dict]:
    """
    The featured categories in size order, then one "Others" row for the
    rest. Both charts draw these same rows, in the same order.
    """
    shown = [row for row in rows if row.get("featured")]
    rest = [row for row in rows if not row.get("featured")]

    if rest:
        shown.append(
            {
                "name": f"Others ({len(rest)})",
                "files": sum(row["files"] for row in rest),
                "size": sum(row["size"] for row in rest),
                "share": sum(row["share"] for row in rest),
                "color": Theme.OTHERS_COLOR,
                "featured": False,
            }
        )

    return shown


def category_summary_text(rows: list[dict]) -> str:
    """Text equivalent for the painted category charts and breakdown."""
    if not rows:
        return "No files in this analysis."
    return "; ".join(
        f"{row['name']}: {row['files']} files, {format_size(row['size'])}"
        for row in rows
    )


# =============================================================================
# PAINTED ICONS
# =============================================================================
#
# Icons are drawn with simple lines rather than loaded from image files or
# an icon font, so the application needs no extra assets and the icons look
# the same on every Windows version.

def paint_icon(
    painter: QPainter,
    name: str,
    rect: QRectF,
    color: str,
    stroke: float = 1.8,
) -> None:
    """Draw a named line icon inside rect, on a 24 by 24 grid."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(rect.x(), rect.y())
    painter.scale(rect.width() / 24.0, rect.height() / 24.0)

    ink = QColor(color)
    pen = QPen(ink, stroke)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    def line(x1, y1, x2, y2):
        painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    def polyline(*points):
        path = QPainterPath(QPointF(*points[0]))
        for point in points[1:]:
            path.lineTo(QPointF(*point))
        painter.drawPath(path)

    def file_outline(dx=0.0, dy=0.0, scale=1.0):
        def p(x, y):
            return QPointF(dx + x * scale, dy + y * scale)

        path = QPainterPath(p(6.5, 3))
        path.lineTo(p(13.5, 3))
        path.lineTo(p(19, 8.5))
        path.lineTo(p(19, 19.5))
        path.quadTo(p(19, 21), p(17.5, 21))
        path.lineTo(p(6.5, 21))
        path.quadTo(p(5, 21), p(5, 19.5))
        path.lineTo(p(5, 4.5))
        path.quadTo(p(5, 3), p(6.5, 3))
        painter.drawPath(path)

        fold = QPainterPath(p(13.5, 3))
        fold.lineTo(p(13.5, 8.5))
        fold.lineTo(p(19, 8.5))
        painter.drawPath(fold)

    if name == "sparkle":
        path = QPainterPath(QPointF(10, 3))
        path.quadTo(QPointF(11, 10), QPointF(18, 11))
        path.quadTo(QPointF(11, 12), QPointF(10, 20))
        path.quadTo(QPointF(9, 12), QPointF(2, 11))
        path.quadTo(QPointF(9, 10), QPointF(10, 3))
        painter.drawPath(path)
        line(19, 2.5, 19, 7)
        line(16.8, 4.75, 21.2, 4.75)

    elif name == "clock":
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        polyline((12, 7), (12, 12), (15.5, 14))

    elif name == "undo":
        polyline((8.5, 4.5), (4, 9), (8.5, 13.5))
        path = QPainterPath(QPointF(4, 9))
        path.lineTo(QPointF(14, 9))
        path.cubicTo(QPointF(17.5, 9), QPointF(20, 11.5), QPointF(20, 14.5))
        path.cubicTo(QPointF(20, 17.5), QPointF(17.5, 20), QPointF(14, 20))
        path.lineTo(QPointF(10, 20))
        painter.drawPath(path)

    elif name == "refresh":
        painter.drawArc(QRectF(4, 4, 16, 16), 40 * 16, 290 * 16)
        polyline((14.5, 4.2), (18.6, 6.6), (18.2, 2.2))

    elif name == "pause":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(ink)
        painter.drawRoundedRect(QRectF(6.5, 5, 3.6, 14), 1.4, 1.4)
        painter.drawRoundedRect(QRectF(13.9, 5, 3.6, 14), 1.4, 1.4)

    elif name == "play":
        painter.setBrush(ink)
        painter.drawPolygon(
            QPolygonF([QPointF(8, 5), QPointF(19, 12), QPointF(8, 19)])
        )

    elif name == "close":
        line(6.5, 6.5, 17.5, 17.5)
        line(17.5, 6.5, 6.5, 17.5)

    elif name == "folder":
        path = QPainterPath(QPointF(3, 8))
        path.lineTo(QPointF(3, 6.5))
        path.quadTo(QPointF(3, 5), QPointF(4.5, 5))
        path.lineTo(QPointF(9, 5))
        path.lineTo(QPointF(11, 7))
        path.lineTo(QPointF(19.5, 7))
        path.quadTo(QPointF(21, 7), QPointF(21, 8.5))
        path.lineTo(QPointF(21, 17.5))
        path.quadTo(QPointF(21, 19), QPointF(19.5, 19))
        path.lineTo(QPointF(4.5, 19))
        path.quadTo(QPointF(3, 19), QPointF(3, 17.5))
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "file":
        file_outline()

    elif name == "drop":
        file_outline(-1.5, -1, 0.95)
        line(8, 12, 12.5, 12)
        line(8, 15, 10.5, 15)
        painter.setBrush(QColor(Theme.HERO_DARK).lighter(170))
        painter.drawEllipse(QRectF(12.5, 12.5, 10, 10))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        line(17.5, 15, 17.5, 20)
        line(15, 17.5, 20, 17.5)

    elif name == "check":
        polyline((5, 12.5), (10, 17.5), (19, 7))

    elif name == "transfer":
        line(4, 8, 18.5, 8)
        polyline((15, 4.5), (18.5, 8), (15, 11.5))
        line(20, 16, 5.5, 16)
        polyline((9, 12.5), (5.5, 16), (9, 19.5))

    elif name == "warning":
        path = QPainterPath(QPointF(12, 3.5))
        path.lineTo(QPointF(21, 19.5))
        path.lineTo(QPointF(3, 19.5))
        path.closeSubpath()
        painter.drawPath(path)
        line(12, 9.5, 12, 13.5)
        line(12, 16.4, 12, 16.5)

    elif name == "error":
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        line(9, 9, 15, 15)
        line(15, 9, 9, 15)

    elif name == "chart":
        line(6, 19, 6, 12)
        line(12, 19, 12, 5)
        line(18, 19, 18, 9.5)

    elif name == "list":
        for y in (7, 12, 17):
            line(9, y, 20, y)
            line(4.5, y, 4.6, y)

    elif name == "settings":
        for y, knob in ((7, 9), (12, 15), (17, 8)):
            line(4, y, knob - 2.2, y)
            line(knob + 2.2, y, 20, y)
            painter.drawEllipse(QRectF(knob - 2.2, y - 2.2, 4.4, 4.4))

    elif name == "palette":
        path = QPainterPath(QPointF(12, 3))
        path.cubicTo(QPointF(17.5, 3), QPointF(21, 6.8), QPointF(21, 11))
        path.cubicTo(QPointF(21, 14), QPointF(18.6, 15.2), QPointF(16.5, 15.2))
        path.lineTo(QPointF(15, 15.2))
        path.cubicTo(QPointF(13.6, 15.2), QPointF(13, 16.6), QPointF(13.8, 17.7))
        path.cubicTo(QPointF(14.8, 19.2), QPointF(13.9, 21), QPointF(12, 21))
        path.cubicTo(QPointF(7, 21), QPointF(3, 17), QPointF(3, 12))
        path.cubicTo(QPointF(3, 7), QPointF(7, 3), QPointF(12, 3))
        painter.drawPath(path)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(ink)
        for x, y in ((7.5, 11.5), (9.5, 7.5), (14, 7), (17, 10.5)):
            painter.drawEllipse(QRectF(x - 1.3, y - 1.3, 2.6, 2.6))

    elif name == "chevron_down":
        polyline((6.5, 9.5), (12, 15), (17.5, 9.5))

    elif name == "chevron_up":
        polyline((6.5, 14.5), (12, 9), (17.5, 14.5))

    elif name == "archive":
        painter.drawRoundedRect(QRectF(3, 4, 18, 5), 1.5, 1.5)
        path = QPainterPath(QPointF(5, 9))
        path.lineTo(QPointF(5, 18.5))
        path.quadTo(QPointF(5, 20), QPointF(6.5, 20))
        path.lineTo(QPointF(17.5, 20))
        path.quadTo(QPointF(19, 20), QPointF(19, 18.5))
        path.lineTo(QPointF(19, 9))
        painter.drawPath(path)
        line(10, 13, 14, 13)

    painter.restore()


def make_icon(
    name: str,
    color: str,
    size: int = 20,
    checked_color: Optional[str] = None,
) -> QIcon:
    """
    Render a painted icon into a QIcon for buttons. checked_color, when
    given, is used while a checkable button is selected.
    """
    ratio = 2

    def render(ink: str) -> QPixmap:
        pixmap = QPixmap(size * ratio, size * ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        paint_icon(painter, name, QRectF(0, 0, size * ratio, size * ratio), ink)
        painter.end()
        pixmap.setDevicePixelRatio(ratio)
        return pixmap

    icon = QIcon()
    icon.addPixmap(render(color), QIcon.Mode.Normal, QIcon.State.Off)
    if checked_color:
        icon.addPixmap(render(checked_color), QIcon.Mode.Normal, QIcon.State.On)
    return icon


class IconView(QWidget):
    """A small widget that shows one painted icon."""

    def __init__(self, name: str, color: str, size: int = 20, parent=None):
        super().__init__(parent)
        self._name = name
        self._color = color
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_icon(self, name: str, color: Optional[str] = None) -> None:
        self._name = name
        if color is not None:
            self._color = color
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        paint_icon(painter, self._name, QRectF(self.rect()), self._color)
        painter.end()


class IconBadge(QWidget):
    """A soft circle with an icon, used at the top of notice dialogs."""

    def __init__(self, name: str, color: str, size: int = 44, parent=None):
        super().__init__(parent)
        self._name = name
        self._color = color
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(with_alpha(self._color, 40))
        painter.drawEllipse(QRectF(self.rect()))

        inset = self.width() * 0.27
        paint_icon(
            painter,
            self._name,
            QRectF(self.rect()).adjusted(inset, inset, -inset, -inset),
            self._color,
            2.0,
        )
        painter.end()


def paint_brand_mark(painter: QPainter, bounds: QRectF) -> None:
    """Draw the cream and navy logo on a transparent square."""
    inset = bounds.width() / 20
    rect = bounds.adjusted(inset, inset, -inset, -inset)
    unit = rect.width() / 36
    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    gradient.setColorAt(0, QColor("#E8DCC0"))
    gradient.setColorAt(1, QColor("#D6C59D"))

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(rect, 10.8 * unit, 10.8 * unit)

    painter.setBrush(with_alpha("#1B2C48", 235))
    bar_height = 4.2 * unit
    for index, width in enumerate((20, 14, 8)):
        bar = QRectF(
            rect.left() + 8 * unit,
            rect.top() + (10 + index * 6.6) * unit,
            width * unit,
            bar_height,
        )
        painter.drawRoundedRect(bar, bar_height / 2, bar_height / 2)


def make_brand_icon() -> QIcon:
    """Provide multiple icon sizes for the window and taskbar."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_brand_mark(painter, QRectF(0, 0, size, size))
        painter.end()
        icon.addPixmap(pixmap)
    return icon


class LogoMark(QWidget):
    """The Sorting Machine mark: three sorted bars in a rounded square."""

    def __init__(self, size: int = 36, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        paint_brand_mark(painter, QRectF(self.rect()))
        painter.end()


# =============================================================================
# BASIC COMPONENTS
# =============================================================================

def make_label(
    text: str = "",
    size: float = 13,
    weight: QFont.Weight = QFont.Weight.Normal,
    color: Optional[str] = None,
    align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft,
    wrap: bool = False,
) -> QLabel:
    """Create a label with the interface font."""
    label = QLabel(text)
    label.setFont(make_font(size, weight))
    label.setAlignment(align | Qt.AlignmentFlag.AlignVCenter)
    label.setWordWrap(wrap)

    if color:
        label.setStyleSheet(f"color: {color}; background: transparent;")

    return label


def make_button(
    text: str,
    kind: str = "Ghost",
    icon: Optional[str] = None,
    icon_color: Optional[str] = None,
) -> QPushButton:
    """Create a rounded button. kind is Primary, Ghost, or Pill."""
    button = QPushButton(text)
    button.setObjectName(kind)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFont(make_font(13, QFont.Weight.DemiBold))

    if icon:
        button.setIcon(make_icon(icon, icon_color or Theme.TEXT, 18))
        button.setIconSize(QSize(18, 18))

    profile = {
        "Primary": ("fill", 14),
        "Ghost": ("soft", 14),
        "Pill": ("soft", 16),
        "AccentSmall": ("accent", 12),
        "DetailsButton": ("soft", 12),
    }.get(kind)
    if profile:
        attach_motion(button, *profile)

    return button


def make_card() -> tuple[QFrame, QVBoxLayout]:
    """Create a rounded surface card and return it with its layout."""
    card = QFrame()
    card.setObjectName("Card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(22, 18, 22, 20)
    layout.setSpacing(12)
    return card, layout


def make_scroll_area(content: QWidget) -> QScrollArea:
    """Wrap content in a transparent scroll area."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.viewport().setAutoFillBackground(False)
    content.setAutoFillBackground(False)
    content.setObjectName("ScrollContent")
    content.setStyleSheet("QWidget#ScrollContent { background: transparent; }")
    scroll.setWidget(content)
    scroll.verticalScrollBar().setSingleStep(24)
    enable_smooth_scroll(scroll)
    return scroll


class ElidedLabel(QLabel):
    """A one-line label that shortens long text with an ellipsis."""

    def __init__(
        self,
        text: str = "",
        mode: Qt.TextElideMode = Qt.TextElideMode.ElideMiddle,
        parent=None,
    ):
        super().__init__(parent)
        self._full_text = text
        self._mode = mode
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(20)
        self._refresh()

    def setText(self, text: str) -> None:  # noqa: N802 (Qt naming)
        self._full_text = text or ""
        self.setToolTip(self._full_text if len(self._full_text) > 40 else "")
        self._refresh()

    def full_text(self) -> str:
        return self._full_text

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        metrics = QFontMetrics(self.font())
        width = max(10, self.width())
        super().setText(metrics.elidedText(self._full_text, self._mode, width))


class GradientLabel(QWidget):
    """Large text filled with the theme's title gradient."""

    def __init__(
        self,
        text: str = "",
        size: float = 30,
        weight: QFont.Weight = QFont.Weight.Bold,
        align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignCenter,
        parent=None,
    ):
        super().__init__(parent)
        self._text = text
        self._align = align
        self.setFont(make_font(size, weight))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(QFontMetrics(self.font()).height() + 8)

    def setText(self, text: str) -> None:  # noqa: N802 (Qt naming)
        self._text = text
        self.updateGeometry()
        self.update()

    def text(self) -> str:
        return self._text

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self.font())
        return QSize(metrics.horizontalAdvance(self._text) + 12, metrics.height() + 8)

    def minimumSizeHint(self) -> QSize:
        return QSize(60, QFontMetrics(self.font()).height() + 8)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setFont(self.font())

        metrics = QFontMetrics(self.font())
        rect = QRectF(self.rect())
        text = metrics.elidedText(
            self._text,
            Qt.TextElideMode.ElideRight,
            int(rect.width()),
        )
        text_width = metrics.horizontalAdvance(text)

        if self._align & Qt.AlignmentFlag.AlignHCenter:
            start = rect.center().x() - text_width / 2
        elif self._align & Qt.AlignmentFlag.AlignRight:
            start = rect.right() - text_width
        else:
            start = rect.left()

        gradient = QLinearGradient(QPointF(start, 0), QPointF(start + text_width, 0))
        gradient.setColorAt(0, QColor(Theme.TITLE_START))
        gradient.setColorAt(1, QColor(Theme.TITLE_END))

        painter.setPen(QPen(QBrush(gradient), 1))
        painter.drawText(
            rect,
            int(self._align | Qt.AlignmentFlag.AlignVCenter),
            text,
        )
        painter.end()


class StatCard(QFrame):
    """A headline number with a caption, like Total Size in the reference."""

    def __init__(self, caption: str, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 22, 18, 22)
        layout.setSpacing(4)

        self.value = GradientLabel("0", 34)
        self.caption = make_label(
            caption,
            14,
            color=Theme.MUTED,
            align=Qt.AlignmentFlag.AlignHCenter,
        )

        layout.addWidget(self.value)
        layout.addWidget(self.caption)

    NUMBER = re.compile(r"^([0-9][0-9,]*(?:\.[0-9]+)?)(.*)$")

    def set_value(self, text: str, animate: bool = False) -> None:
        """
        Show a value. With animate, the number waits at zero until
        play_entrance() and then counts up to it.
        """
        self._final = text
        self._count_from = None
        match = self.NUMBER.match(text)

        if not animate or not Motion.active() or not match:
            self.value.setText(text)
            return

        digits = match.group(1)
        self._count_to = float(digits.replace(",", ""))
        self._decimals = len(digits.split(".")[1]) if "." in digits else 0
        self._thousands = "," in digits or self._count_to >= 1000
        self._suffix = match.group(2)
        self._count_from = 0.0
        self.value.setText(self._format(0.0))

    def _format(self, number: float) -> str:
        if self._thousands:
            core = f"{number:,.{self._decimals}f}"
        else:
            core = f"{number:.{self._decimals}f}"
        return core + self._suffix

    def play_entrance(self, delay: int = 0) -> None:
        """Count up to the value set with animate=True."""
        if getattr(self, "_count_from", None) is None:
            return

        animation = QVariantAnimation(self)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setDuration(Motion.ms(900))
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(
            lambda value: self.value.setText(self._format(self._count_to * float(value)))
        )
        animation.finished.connect(lambda: self.value.setText(self._final))
        self._count_from = None
        QTimer.singleShot(delay, animation, lambda: animation.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped))


class ProgressTrack(QWidget):
    """
    A rounded progress bar that glides between real progress values.

    The animation only smooths the movement from one real value to the
    next. It never runs ahead of the actual work. Indeterminate mode shows
    a sliding segment when the total amount of work is not known yet.
    """

    # The whole percentage being drawn right now, so a number shown next to
    # the bar can count along with it instead of jumping ahead of it.
    shown = Signal(int)

    def __init__(self, height: int = 10, parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._value = 0.0
        self._shown = 0
        self._first = QColor(Theme.ACCENT)
        self._second = QColor(Theme.ACCENT_END)
        self._indeterminate = False
        self._phase = 0.0

        self._animation = QPropertyAnimation(self, b"value", self)
        self._animation.setDuration(260)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        # 30 frames a second is smooth and leaves the worker thread room.
        self._spinner = QTimer(self)
        self._spinner.setInterval(33)
        self._spinner.timeout.connect(self._advance)

    def _get_value(self) -> float:
        return self._value

    def _set_value(self, value: float) -> None:
        self._value = max(0.0, min(100.0, float(value)))
        self.update()

        whole = int(self._value + 0.5)
        if whole != self._shown:
            self._shown = whole
            self.shown.emit(whole)

    value = Property(float, _get_value, _set_value)

    def shown_percent(self) -> int:
        return self._shown

    def set_target(self, target: float, animate: bool = True) -> None:
        """
        Move towards a real progress value from 0 to 100.

        Small steps are applied directly. Only a visible jump glides. An
        animation runs Python code on every frame, and during a long sort
        that would compete with the worker thread and slow the work down.
        """
        self._animation.stop()

        if not animate or not Motion.active() or abs(float(target) - self._value) < 4:
            self._set_value(target)
            return

        self._animation.setDuration(Motion.ms(260))
        self._animation.setStartValue(self._value)
        self._animation.setEndValue(float(target))
        self._animation.start()

    def set_colors(self, first: str, second: Optional[str] = None) -> None:
        self._first = QColor(first)
        self._second = QColor(second or first)
        self.update()

    def set_indeterminate(self, enabled: bool) -> None:
        self._indeterminate = enabled
        if enabled and Motion.active():
            self._spinner.start()
        else:
            self._spinner.stop()
        self.update()

    def _advance(self) -> None:
        if not Motion.active():
            self._spinner.stop()
            return
        self._phase = (self._phase + 0.022) % 1.0
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2

        track = QPainterPath()
        track.addRoundedRect(rect, radius, radius)
        painter.fillPath(track, QColor(Theme.TRACK))

        gradient = QLinearGradient(rect.topLeft(), rect.topRight())
        gradient.setColorAt(0, self._first)
        gradient.setColorAt(1, self._second)

        if self._indeterminate:
            painter.setClipPath(track)
            width = rect.width() * 0.32
            left = rect.left() - width + (rect.width() + width) * self._phase
            chunk = QPainterPath()
            chunk.addRoundedRect(QRectF(left, rect.top(), width, rect.height()), radius, radius)
            painter.fillPath(chunk, gradient)

        elif self._value > 0:
            width = max(rect.height(), rect.width() * self._value / 100.0)
            fill = QPainterPath()
            fill.addRoundedRect(QRectF(rect.left(), rect.top(), width, rect.height()), radius, radius)
            painter.fillPath(fill, gradient)

        painter.end()


class HorizontalScrollArea(QScrollArea):
    """A horizontal strip that also scrolls with the mouse wheel."""

    def __init__(self, content: QWidget, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        content.setAutoFillBackground(False)
        content.setObjectName("StripContent")
        content.setStyleSheet("QWidget#StripContent { background: transparent; }")
        self.setWidget(content)
        enable_smooth_scroll(self, horizontal=True)

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y() or event.angleDelta().x()
        bar = self.horizontalScrollBar()
        bar.setValue(bar.value() - delta)
        event.accept()


# =============================================================================
# MOTION
# =============================================================================
#
# Every movement in the interface is defined here: pages that slide or fade,
# buttons that glow and ripple, cards that open smoothly, scrolling that
# glides. Settings > Motion chooses the style (Slide, Fade, or Off) and the
# speed. Off keeps the interface completely still, for anyone who finds
# movement uncomfortable, and is the default when Windows has animation
# effects turned off.
#
# Where possible the animations drive Qt's own built-in properties (window
# opacity, geometry, scroll position, maximum height), so Qt does the work
# rather than Python, and background sorting is never slowed down. Page
# changes slide pictures of the pages, which is far cheaper than redrawing
# live pages on every frame.

# Qt's "no limit" for a widget's maximum width or height.
QWIDGETSIZE_MAX = 16777215


class Motion:
    """The motion style (Slide or Fade) and speed in use."""

    STYLES = ("slide", "fade")
    SPEEDS = {"relaxed": 1.45, "normal": 1.0, "quick": 0.6}

    STYLE = "slide"
    SPEED_NAME = "normal"
    SPEED = 1.0
    REDUCED_CHOICES = ("system", "reduced", "full")
    REDUCED_CHOICE = "system"
    _suppressed = 0

    @classmethod
    def configure(cls, style: str, speed_name: str, reduced_choice: str = "system") -> None:
        cls.STYLE = style if style in cls.STYLES else "slide"
        cls.SPEED_NAME = speed_name if speed_name in cls.SPEEDS else "normal"
        cls.SPEED = cls.SPEEDS[cls.SPEED_NAME]
        cls.REDUCED_CHOICE = reduced_choice if reduced_choice in cls.REDUCED_CHOICES else "system"

    @classmethod
    def reduced(cls) -> bool:
        return cls.REDUCED_CHOICE == "reduced" or windows_prefers_reduced_motion()

    @classmethod
    def active(cls) -> bool:
        """Motion is not paused (it is paused while a theme redraws)."""
        return cls._suppressed == 0 and not cls.reduced()

    @classmethod
    def ms(cls, base: float) -> int:
        """A duration in milliseconds at the chosen speed."""
        return max(1, int(base * cls.SPEED))

    @classmethod
    def suppress(cls) -> None:
        cls._suppressed += 1

    @classmethod
    def release(cls) -> None:
        cls._suppressed = max(0, cls._suppressed - 1)


def windows_prefers_reduced_motion() -> bool:
    """True when Windows "Animation effects" is turned off."""
    if sys.platform != "win32":
        return False

    try:
        import ctypes

        value = ctypes.c_int(1)
        spi_get_client_area_animation = 0x1042
        if ctypes.windll.user32.SystemParametersInfoW(
            spi_get_client_area_animation, 0, ctypes.byref(value), 0
        ):
            return not bool(value.value)
    except Exception:
        pass

    return False


def motion_choice_from(settings: dict) -> tuple[str, str]:
    """
    The saved motion style and speed, with sensible defaults. Without a
    saved style (or with "off" saved by version 3.13 to 3.15, which had an
    Off choice), Slide is used. Reduced motion is handled separately.
    """
    style = settings.get("motion")
    if style not in Motion.STYLES:
        style = "slide"

    speed = settings.get("motion_speed")
    if speed not in Motion.SPEEDS:
        speed = "normal"

    return style, speed


def reduced_choice_from(settings: dict) -> str:
    choice = settings.get("reduced", "system")
    return choice if choice in Motion.REDUCED_CHOICES else "system"


# How each kind of control reacts: the colour of its glow, how strong the
# hover glow is, and how strong the click ripple is (alpha 0 to 255).
MOTION_PROFILES = {
    "fill": ("#FFFFFF", 34, 78),
    "soft": ("OVERLAY", 22, 46),
    "card": ("OVERLAY", 12, 30),
    "nav": ("NAV_SELECTED_BG", 22, 56),
    "accent": ("ACCENT", 46, 96),
    "hero": ("HERO_INK", 16, 42),
}


class MotionLayer(QWidget):
    """
    A see-through layer on top of a button or card. The hover glow fades in
    and out instead of switching, and a click sends a soft ripple out from
    the exact point that was clicked. Clicks pass straight through.
    """

    HOVER_MS = 170
    RIPPLE_MS = 560

    def __init__(self, target: QWidget, profile: str, radius: float):
        super().__init__(target)
        self._target = target
        self._profile = profile
        self._radius = radius
        self._hover = 0.0
        self._ripples: list[tuple[QPointF, int]] = []

        self._clock = QElapsedTimer()
        self._clock.start()

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._hover_animation = QVariantAnimation(self)
        self._hover_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_animation.valueChanged.connect(self._set_hover)

        self._ripple_timer = QTimer(self)
        self._ripple_timer.setInterval(16)
        self._ripple_timer.timeout.connect(self._advance_ripples)

        target.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        target.installEventFilter(self)
        self.setGeometry(target.rect())
        self.show()
        self.raise_()

    # ---------------------------------------------------------------- input

    def eventFilter(self, watched, event) -> bool:
        if watched is self._target:
            kind = event.type()

            if kind == QEvent.Type.Enter and watched.isEnabled():
                self._animate_hover(1.0)
            elif kind == QEvent.Type.Leave:
                self._animate_hover(0.0)
            elif (
                kind == QEvent.Type.MouseButtonPress
                and event.button() == Qt.MouseButton.LeftButton
                and watched.isEnabled()
                and Motion.active()
            ):
                self._ripples.append((QPointF(event.position()), self._clock.elapsed()))
                if not self._ripple_timer.isActive():
                    self._ripple_timer.start()
                self.update()
            elif kind == QEvent.Type.Resize:
                self.setGeometry(watched.rect())
            elif kind == QEvent.Type.EnabledChange and not watched.isEnabled():
                self._animate_hover(0.0)

        return False

    def hover_level(self) -> float:
        return self._hover

    def ripple_count(self) -> int:
        return len(self._ripples)

    # ------------------------------------------------------------ animation

    def _set_hover(self, value) -> None:
        self._hover = float(value)
        self.update()

    def _animate_hover(self, target: float) -> None:
        if not Motion.active():
            self._set_hover(0.0)
            return

        self._hover_animation.stop()
        self._hover_animation.setStartValue(self._hover)
        self._hover_animation.setEndValue(float(target))
        self._hover_animation.setDuration(Motion.ms(self.HOVER_MS))
        self._hover_animation.start()

    def _advance_ripples(self) -> None:
        if not Motion.active():
            self._ripples.clear()
            self._ripple_timer.stop()
            self.update()
            return
        now = self._clock.elapsed()
        duration = Motion.ms(self.RIPPLE_MS)
        self._ripples = [(centre, start) for centre, start in self._ripples if now - start < duration]
        if not self._ripples:
            self._ripple_timer.stop()
        self.update()

    def paintEvent(self, event) -> None:
        if not Motion.active():
            return
        if self._hover <= 0.002 and not self._ripples:
            return

        source, hover_alpha, ripple_alpha = MOTION_PROFILES[self._profile]
        color = source if source.startswith("#") else getattr(Theme, source)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = min(self._radius, rect.height() / 2, rect.width() / 2)
        shape = QPainterPath()
        shape.addRoundedRect(rect, radius, radius)
        painter.setClipPath(shape)

        if self._hover > 0.002:
            painter.fillPath(shape, with_alpha(color, int(hover_alpha * self._hover)))

        now = self._clock.elapsed()
        duration = Motion.ms(self.RIPPLE_MS)
        reach = math.hypot(rect.width(), rect.height())

        for centre, start in self._ripples:
            t = min(1.0, (now - start) / duration)
            grow = 1 - (1 - t) ** 3
            fade = (1 - t) ** 1.6
            painter.setBrush(with_alpha(color, int(ripple_alpha * fade)))
            size = 6 + reach * grow
            painter.drawEllipse(centre, size, size)

        painter.end()


def attach_motion(widget: QWidget, profile: str, radius: float) -> MotionLayer:
    """Give a button or card its hover glow and click ripple."""
    layer = MotionLayer(widget, profile, radius)
    widget.setProperty("hasMotion", True)
    return layer


def capture_area(widget: QWidget) -> QPixmap:
    """
    A picture of exactly what is on screen where widget sits, background
    included. Pages are see-through, so the picture is taken from the
    window's background widget rather than the page alone.
    """
    window = widget.window()
    source = window

    if isinstance(window, QMainWindow) and window.centralWidget() is not None:
        source = window.centralWidget()

    top_left = widget.mapTo(source, QPoint(0, 0))
    return source.grab(QRect(top_left, widget.size()))


def capture_behind(widget: QWidget) -> QPixmap:
    """
    A picture of what lies behind widget, without widget itself: the
    window background and anything its parents paint there. Page changes
    slide the content over this still picture, so the window background
    never appears to move.
    """
    window = widget.window()
    source = window
    if isinstance(window, QMainWindow) and window.centralWidget() is not None:
        source = window.centralWidget()

    layers = []
    ancestor = widget.parentWidget()
    while ancestor is not None:
        layers.append(ancestor)
        if ancestor is source:
            break
        ancestor = ancestor.parentWidget()

    ratio = widget.devicePixelRatioF()
    picture = QPixmap(round(widget.width() * ratio), round(widget.height() * ratio))
    picture.setDevicePixelRatio(ratio)
    picture.fill(Qt.GlobalColor.transparent)

    painter = QPainter(picture)
    for layer in reversed(layers):
        top_left = widget.mapTo(layer, QPoint(0, 0))
        # Each layer paints only itself, without its children. Leaving out
        # DrawWindowBackground stops Qt filling the area with the plain
        # window colour first, which would cover the layers beneath.
        layer.render(
            painter,
            QPoint(0, 0),
            QRegion(QRect(top_left, widget.size())),
            QWidget.RenderFlag(0),
        )
    painter.end()
    return picture


def capture_content(widget: QWidget) -> QPixmap:
    """
    A picture of widget and everything in it on a see-through background,
    to be laid over capture_behind(). (grab() would fill the background
    with the plain window colour first.) Text drawn straight onto the see-
    through background comes out a shade thinner than on screen, so a
    slide hands over to the exact picture before its final frame.
    """
    ratio = widget.devicePixelRatioF()
    picture = QPixmap(round(widget.width() * ratio), round(widget.height() * ratio))
    picture.setDevicePixelRatio(ratio)
    picture.fill(Qt.GlobalColor.transparent)
    widget.render(picture, QPoint(0, 0), QRegion(widget.rect()), QWidget.RenderFlag.DrawChildren)
    return picture


class TransitionOverlay(QWidget):
    """
    Plays one transition over an area, then removes itself.

    A page change is given the background behind the area, the old content
    alone, the new content alone, and the new page exactly as it will look.

    Slide: a plain, solid push. The old page travels out one side while the
    new one travels in from the other, side by side and never see-through,
    over a background that holds still. In the last pixel of travel the
    exact picture takes over, so nothing jumps when the overlay goes.

    Fade: the old content fades out early and the new page fades in.

    Given only the old picture, it fades that away over the live content
    underneath (used for lists and theme changes).
    """

    finished = Signal()

    # In a fade, the old content is gone by this share of the way.
    LEAVE_BY = 0.6

    def __init__(self, host: QWidget, before: QPixmap, behind: Optional[QPixmap] = None):
        super().__init__(host)
        self._before = before
        self._behind = behind
        self._after: Optional[QPixmap] = None
        self._after_content: Optional[QPixmap] = None
        self._travel = QPointF()
        self._progress = 0.0
        self._done = False

        self._animation = QVariantAnimation(self)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._step)
        self._animation.finished.connect(self.finish)

        self.setGeometry(host.rect())
        self.show()
        self.raise_()

    def play(
        self,
        after: Optional[QPixmap],
        travel: QPointF,
        duration: int,
        after_content: Optional[QPixmap] = None,
    ) -> None:
        """travel is how far the new page comes from; zero means a fade."""
        self._after = after
        self._after_content = after_content
        self._travel = QPointF(travel)
        self._animation.setDuration(max(1, duration))
        self._animation.start()

    def progress(self) -> float:
        return self._progress

    def is_slide(self) -> bool:
        return self._after_content is not None and not self._travel.isNull()

    def _step(self, value) -> None:
        self._progress = float(value)
        self.update()

    def finish(self) -> None:
        """End now, showing the final state. Safe to call more than once."""
        if self._done:
            return
        self._done = True
        self._animation.stop()
        self.hide()
        self.finished.emit()
        self.deleteLater()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p = self._progress

        if self._after is None or self._behind is None:
            painter.setOpacity(1.0 - p)
            painter.drawPixmap(QPointF(0, 0), self._before)

        elif self.is_slide():
            painter.drawPixmap(QPointF(0, 0), self._behind)
            painter.drawPixmap(QPointF(-self._travel.x() * p, -self._travel.y() * p), self._before)
            painter.drawPixmap(
                QPointF(self._travel.x() * (1 - p), self._travel.y() * (1 - p)),
                self._after_content,
            )
            # Within the last pixel, hand over to the exact picture of the
            # page (text on a see-through picture is drawn a shade thinner).
            remaining = max(abs(self._travel.x()), abs(self._travel.y())) * (1 - p)
            if remaining < 1.0:
                painter.setOpacity(1.0 - remaining)
                painter.drawPixmap(QPointF(0, 0), self._after)

        else:
            painter.drawPixmap(QPointF(0, 0), self._behind)
            leaving = max(0.0, 1.0 - p / self.LEAVE_BY)
            if leaving > 0.0:
                painter.setOpacity(leaving)
                painter.drawPixmap(QPointF(0, 0), self._before)
            painter.setOpacity(p)
            painter.drawPixmap(QPointF(0, 0), self._after)

        painter.end()


class AnimatedStack(QStackedWidget):
    """
    A stack of pages that slides or fades from one page to the next.
    Moving to a later page slides in from the right, an earlier one from
    the left, so the order of the sidebar is felt as well as seen.
    """

    # Emitted once a page change has finished, animated or not.
    settled = Signal(int)

    def __init__(self, parent=None, duration: int = 330):
        super().__init__(parent)
        self._overlay: Optional[TransitionOverlay] = None
        self._duration = duration

    def is_animating(self) -> bool:
        return self._overlay is not None

    def set_current(self, index: int) -> None:
        if index == self.currentIndex():
            if self._overlay is None:
                self.settled.emit(index)
            return

        if self._overlay is not None:
            self._overlay.finish()

        if not Motion.active() or not self.isVisible() or self.width() < 4 or self.height() < 4:
            self.setCurrentIndex(index)
            self.settled.emit(index)
            return

        direction = 1 if index > self.currentIndex() else -1
        behind = capture_behind(self)
        before = capture_content(self)
        self.setCurrentIndex(index)

        overlay = TransitionOverlay(self, before, behind)
        self._overlay = overlay
        overlay.finished.connect(lambda: self._transition_finished(overlay, index))

        # A slide travels the whole width, so the two pages sit side by side.
        travel = QPointF(self.width() * direction, 0) if Motion.STYLE == "slide" else QPointF()

        # The new page lays itself out on the next turn of the event loop,
        # hidden under the picture of the old one. Then it is photographed
        # and brought in, so the last frame matches the real page exactly.
        QTimer.singleShot(0, self, lambda: self._begin(overlay, travel))

    def _begin(self, overlay: TransitionOverlay, travel: QPointF) -> None:
        if self._overlay is not overlay:
            return
        overlay.hide()
        after = capture_area(self)
        after_content = capture_content(self) if not travel.isNull() else None
        overlay.show()
        overlay.raise_()
        # A full-width journey takes a little longer than a fade.
        duration = self._duration + 70 if not travel.isNull() else self._duration
        overlay.play(after, travel, Motion.ms(duration), after_content)

    def _transition_finished(self, overlay: TransitionOverlay, index: int) -> None:
        if self._overlay is overlay:
            self._overlay = None
        self.settled.emit(index)

    def resizeEvent(self, event) -> None:
        if self._overlay is not None:
            self._overlay.finish()
        super().resizeEvent(event)


def crossfade(widget: QWidget, change, duration: int = 260) -> None:
    """Run change(), dissolving the old look of widget into the new one."""
    if not Motion.active() or not widget.isVisible() or widget.width() < 4:
        change()
        return

    before = capture_area(widget)
    change()
    TransitionOverlay(widget, before).play(None, QPointF(), Motion.ms(duration))


def fade_in(widget: QWidget, duration: int = 240) -> None:
    """Fade a widget in from transparent. Used for content that appears."""
    if not Motion.active():
        return

    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)

    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(Motion.ms(duration))
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    animation.finished.connect(lambda: widget.setGraphicsEffect(None))
    animation.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)


class SmoothScroller(QObject):
    """
    Turns each mouse-wheel notch into a short glide instead of a jump.
    Touchpads already scroll smoothly and are left alone.
    """

    def __init__(self, area, horizontal: bool = False):
        super().__init__(area)
        self._bar = area.horizontalScrollBar() if horizontal else area.verticalScrollBar()
        self._horizontal = horizontal
        self._target: Optional[float] = None

        self._animation = QPropertyAnimation(self._bar, b"value", self)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        area.viewport().installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:
        if event.type() != QEvent.Type.Wheel or not Motion.active():
            return False

        if not event.pixelDelta().isNull() or event.modifiers() != Qt.KeyboardModifier.NoModifier:
            return False

        delta = event.angleDelta().y() or (event.angleDelta().x() if self._horizontal else 0)
        if not delta:
            return False

        running = self._animation.state() == QAbstractAnimation.State.Running
        start = self._target if (running and self._target is not None) else self._bar.value()
        step = max(self._bar.singleStep(), 24) * 3.2 * (delta / 120.0)
        self._target = max(self._bar.minimum(), min(self._bar.maximum(), start - step))

        self._animation.stop()
        self._animation.setStartValue(self._bar.value())
        self._animation.setEndValue(int(round(self._target)))
        self._animation.setDuration(Motion.ms(280))
        self._animation.start()
        return True


def enable_smooth_scroll(area, horizontal: bool = False) -> None:
    """Glide scrolling for a scroll area or list."""
    area._smooth_scroller = SmoothScroller(area, horizontal)


# ============================================================ light/dark switch

def _mix(a: str, b: str, t: float) -> QColor:
    """The colour t of the way from a to b."""
    ca, cb = QColor(a), QColor(b)
    t = max(0.0, min(1.0, t))
    return QColor.fromRgbF(
        ca.redF() + (cb.redF() - ca.redF()) * t,
        ca.greenF() + (cb.greenF() - ca.greenF()) * t,
        ca.blueF() + (cb.blueF() - ca.blueF()) * t,
        ca.alphaF() + (cb.alphaF() - ca.alphaF()) * t,
    )


def _with_alpha(color: QColor, alpha: float) -> QColor:
    result = QColor(color)
    result.setAlphaF(max(0.0, min(1.0, color.alphaF() * alpha)))
    return result


def paint_sun(painter: QPainter, center: QPointF, size: float, color: QColor) -> None:
    """A small outlined sun: a ring with eight rays."""
    if color.alphaF() <= 0.01:
        return
    pen = QPen(color, max(1.5, size * 0.085))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    half = size / 2
    painter.drawEllipse(center, half * 0.36, half * 0.36)
    for step in range(8):
        angle = math.radians(step * 45)
        dx, dy = math.cos(angle), math.sin(angle)
        painter.drawLine(
            QPointF(center.x() + dx * half * 0.6, center.y() + dy * half * 0.6),
            QPointF(center.x() + dx * half * 0.9, center.y() + dy * half * 0.9),
        )


def paint_moon(painter: QPainter, center: QPointF, size: float, color: QColor) -> None:
    """A small outlined crescent moon with a sparkle beside it."""
    if color.alphaF() <= 0.01:
        return
    half = size / 2
    moon_center = QPointF(center.x() - half * 0.08, center.y() + half * 0.06)
    outer = QPainterPath()
    outer.addEllipse(moon_center, half * 0.74, half * 0.74)
    cut = QPainterPath()
    cut.addEllipse(QPointF(moon_center.x() + half * 0.46, moon_center.y() - half * 0.34), half * 0.62, half * 0.62)
    crescent = outer.subtracted(cut)

    pen = QPen(color, max(1.5, size * 0.085))
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(crescent)

    # A four-pointed sparkle up and to the right.
    spark = QPointF(center.x() + half * 0.62, center.y() - half * 0.58)
    arm = half * 0.3
    star = QPainterPath(QPointF(spark.x(), spark.y() - arm))
    for point in (
        QPointF(spark.x() + arm, spark.y()),
        QPointF(spark.x(), spark.y() + arm),
        QPointF(spark.x() - arm, spark.y()),
        QPointF(spark.x(), spark.y() - arm),
    ):
        star.quadTo(spark, point)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawPath(star)


class ModeToggle(QAbstractButton):
    """
    A small sun-and-moon switch between the Light and Dark themes, drawn
    like a physical switch: a raised rim, a recessed track, and a white
    knob that rolls across carrying the sun or the moon. The theme changes
    once the knob has arrived, so the click is answered at once and the
    colour change follows it.
    """

    mode_chosen = Signal(str)  # "light" or "dark"

    WIDTH = 66
    HEIGHT = 34

    SUN = "#EE8A00"
    MOON = "#1B2C48"

    def __init__(self, dark: bool, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(dark)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

        self._position = 1.0 if dark else 0.0
        self._hover = 0.0

        self._slide = QVariantAnimation(self)
        self._slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._slide.valueChanged.connect(self._set_position)
        self._slide.finished.connect(self._arrived)

        self._hover_animation = QVariantAnimation(self)
        self._hover_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_animation.valueChanged.connect(self._set_hover)

        self.toggled.connect(self._toggled)
        self._describe()

    # --------------------------------------------------------------- state

    def position(self) -> float:
        """0 with the knob on the sun side, 1 on the moon side."""
        return self._position

    def chosen_mode(self) -> str:
        return "dark" if self.isChecked() else "light"

    def _describe(self) -> None:
        dark = self.isChecked()
        self.setToolTip("Switch to light mode" if dark else "Switch to dark mode")
        self.setAccessibleName("Dark mode")
        self.setAccessibleDescription("On" if dark else "Off")

    def _set_position(self, value) -> None:
        self._position = float(value)
        self.update()

    def _set_hover(self, value) -> None:
        self._hover = float(value)
        self.update()

    def _toggled(self, dark: bool) -> None:
        self._describe()
        target = 1.0 if dark else 0.0
        self._slide.stop()

        if Motion.active() and self.isVisible():
            self._slide.setDuration(Motion.ms(340))
            self._slide.setStartValue(self._position)
            self._slide.setEndValue(target)
            self._slide.start()
        else:
            self._set_position(target)
            # Not from inside the click itself: the theme change rebuilds
            # the page this switch sits on.
            QTimer.singleShot(0, self, self._arrived)

    def _arrived(self) -> None:
        self.mode_chosen.emit(self.chosen_mode())

    # --------------------------------------------------------------- hover

    def _animate_hover(self, target: float) -> None:
        self._hover_animation.stop()
        if Motion.active():
            self._hover_animation.setDuration(Motion.ms(160))
            self._hover_animation.setStartValue(self._hover)
            self._hover_animation.setEndValue(target)
            self._hover_animation.start()
        else:
            self._set_hover(target)

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._animate_hover(1.0)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._animate_hover(0.0)

    def sizeHint(self) -> QSize:
        return QSize(self.WIDTH, self.HEIGHT)

    # --------------------------------------------------------------- paint

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = self._position
        hover = self._hover

        # Raised rim.
        rim = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -2.5)
        rim_radius = rim.height() / 2
        rim_fill = QLinearGradient(rim.topLeft(), rim.bottomLeft())
        rim_fill.setColorAt(0.0, _mix("#FFFFFF", "#4B4F59", t))
        rim_fill.setColorAt(1.0, _mix("#DDE1E8", "#26282E", t))
        painter.setPen(QPen(_mix("#C7CCD5", "#17181B", t), 1))
        painter.setBrush(rim_fill)
        painter.drawRoundedRect(rim, rim_radius, rim_radius)

        # Recessed track, darker along its top edge like an inset groove.
        track = rim.adjusted(3, 3, -3, -3)
        track_radius = track.height() / 2
        base = _mix("#D3D7DF", "#4A5A78", t)
        track_fill = QLinearGradient(track.topLeft(), track.bottomLeft())
        track_fill.setColorAt(0.0, base.darker(118))
        track_fill.setColorAt(0.45, base)
        track_fill.setColorAt(1.0, base.lighter(106))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_fill)
        painter.drawRoundedRect(track, track_radius, track_radius)

        # The faint icon on whichever side the knob has left.
        icon_size = track.height() * 0.62
        faint = _mix("#A3A9B6", "#AEB4C8", t)
        paint_sun(painter, QPointF(track.left() + track_radius, track.center().y()), icon_size, _with_alpha(faint, t))
        paint_moon(painter, QPointF(track.right() - track_radius, track.center().y()), icon_size, _with_alpha(faint, 1 - t))

        # Knob, with a soft shadow below and to the right.
        diameter = rim.height() - 3
        travel = rim.width() - 3 - diameter
        knob = QRectF(rim.left() + 1.5 + travel * t, rim.top() + 1.5, diameter, diameter)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for spread, alpha in ((3.0, 0.07), (2.0, 0.10), (1.0, 0.14)):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, int(255 * (alpha + 0.04 * hover))))
            painter.drawEllipse(knob.translated(0.8, 1.6).adjusted(-spread / 2, -spread / 2, spread / 2, spread / 2))

        knob_fill = QLinearGradient(knob.topLeft(), knob.bottomRight())
        knob_fill.setColorAt(0.0, QColor("#FFFFFF"))
        knob_fill.setColorAt(1.0, _mix("#E7E9EE", "#D8DBE3", t).lighter(100 + int(4 * hover)))
        painter.setPen(QPen(QColor(255, 255, 255, 200), 1))
        painter.setBrush(knob_fill)
        painter.drawEllipse(knob)

        # The knob rolls: its icon turns as it travels. The sun is gone by
        # the halfway point and the moon arrives after it, never on top.
        center = knob.center()
        sun_left = max(0.0, 1.0 - 2.0 * t)
        moon_arrived = max(0.0, 2.0 * t - 1.0)
        for paint, colour, opacity, angle in (
            (paint_sun, self.SUN, sun_left, t * 180),
            (paint_moon, self.MOON, moon_arrived, (t - 1) * 120),
        ):
            if opacity <= 0.0:
                continue
            painter.save()
            painter.translate(center)
            painter.rotate(angle)
            painter.translate(-center)
            paint(painter, center, diameter * 0.62, _with_alpha(QColor(colour), opacity))
            painter.restore()

        if self.hasFocus():
            painter.setPen(QPen(QColor(Theme.ACCENT), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rim.adjusted(-0.5, -0.5, 0.5, 0.5), rim_radius, rim_radius)

        painter.end()


class _PinTopRight(QObject):
    """Keeps a small widget in the top-right corner of its page."""

    def __init__(self, widget: QWidget, right: int, top: int):
        super().__init__(widget)
        self._widget = widget
        self._right = right
        self._top = top
        widget.parentWidget().installEventFilter(self)
        self.place()

    def place(self) -> None:
        page = self._widget.parentWidget()
        self._widget.move(page.width() - self._widget.width() - self._right, self._top)
        self._widget.raise_()

    def eventFilter(self, watched, event) -> bool:
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.place()
        return False


def add_mode_toggle(page: QWidget, right: int = 30, top: int = 22) -> ModeToggle:
    """Put the light/dark switch in the top-right corner of a page."""
    toggle = ModeToggle(Theme.IS_DARK, page)
    toggle._pin = _PinTopRight(toggle, right, top)
    return toggle


# =============================================================================
# ROUNDED DIALOGS
# =============================================================================

class RoundedDialog(QDialog):
    """
    A frameless dialog drawn as a rounded, shadowed panel.

    It can be dragged by its top area. While _allow_close is False the
    dialog ignores the Escape key and close requests, so a running
    operation cannot be dismissed by accident.
    """

    def __init__(
        self,
        parent=None,
        header: str = "",
        header_icon: str = "transfer",
        width: int = 520,
    ):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)

        self._allow_close = True
        self._drag_offset = None
        self._closing = False
        self._entrance_group: Optional[QParallelAnimationGroup] = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 32)

        self.panel = QFrame()
        self.panel.setObjectName("DialogPanel")
        self.panel.setFixedWidth(width)

        outer.addWidget(self.panel)

        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(24, 16, 24, 22)
        layout.setSpacing(12)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)

        self.header_icon = IconView(header_icon, Theme.MUTED, 15)
        self.header_label = make_label(header, 12, QFont.Weight.DemiBold, Theme.MUTED)

        header_row.addWidget(self.header_icon)
        header_row.addWidget(self.header_label)
        header_row.addStretch()

        layout.addLayout(header_row)

        self.body = QVBoxLayout()
        self.body.setSpacing(12)
        layout.addLayout(self.body)

    def paintEvent(self, event) -> None:
        """
        A soft shadow drawn as a few faint rounded layers behind the panel.

        This replaces a graphics effect, which re-rendered and blurred the
        whole panel each time the progress changed and slowed the workers.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        panel = QRectF(self.panel.geometry())
        layers = 12

        for step in range(layers, 0, -1):
            spread = step * 1.8
            painter.setBrush(QColor(0, 0, 0, 9))
            painter.drawRoundedRect(
                panel.adjusted(-spread, -spread + 10, spread, spread + 10),
                20 + spread,
                20 + spread,
            )

        painter.end()

    def set_header(self, text: str, icon: Optional[str] = None, color: Optional[str] = None) -> None:
        color = color or Theme.MUTED
        self.header_label.setText(text)
        self.header_label.setStyleSheet(f"color: {color}; background: transparent;")
        if icon:
            self.header_icon.set_icon(icon, color)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        owner = self.parentWidget()

        if owner is not None:
            self.adjustSize()
            frame = owner.window().frameGeometry()
            self.move(
                frame.center().x() - self.width() // 2,
                frame.center().y() - self.height() // 2,
            )

        # Rise a little while fading in.
        if Motion.active() and not self._closing:
            final = self.pos()
            self.setWindowOpacity(0.0)
            self.move(final.x(), final.y() + 18)

            fade = QPropertyAnimation(self, b"windowOpacity", self)
            fade.setDuration(Motion.ms(240))
            fade.setStartValue(0.0)
            fade.setEndValue(1.0)
            fade.setEasingCurve(QEasingCurve.Type.OutCubic)

            rise = QPropertyAnimation(self, b"pos", self)
            rise.setDuration(Motion.ms(300))
            rise.setStartValue(QPoint(final.x(), final.y() + 18))
            rise.setEndValue(final)
            rise.setEasingCurve(QEasingCurve.Type.OutCubic)

            group = QParallelAnimationGroup(self)
            group.addAnimation(fade)
            group.addAnimation(rise)
            self._entrance_group = group
            group.start()

    def done(self, result: int) -> None:
        """Fade out and sink slightly before closing, when motion is on."""
        if self._closing:
            return

        if not Motion.active() or not self.isVisible():
            super().done(result)
            return

        self._closing = True
        if self._entrance_group is not None:
            self._entrance_group.stop()
            self.setWindowOpacity(1.0)

        start = self.pos()
        fade = QPropertyAnimation(self, b"windowOpacity", self)
        fade.setDuration(Motion.ms(170))
        fade.setStartValue(self.windowOpacity())
        fade.setEndValue(0.0)
        fade.setEasingCurve(QEasingCurve.Type.InCubic)

        sink = QPropertyAnimation(self, b"pos", self)
        sink.setDuration(Motion.ms(170))
        sink.setStartValue(start)
        sink.setEndValue(QPoint(start.x(), start.y() + 10))
        sink.setEasingCurve(QEasingCurve.Type.InCubic)

        group = QParallelAnimationGroup(self)
        group.addAnimation(fade)
        group.addAnimation(sink)

        def close_now() -> None:
            QDialog.done(self, result)
            self.setWindowOpacity(1.0)
            self._closing = False

        group.finished.connect(close_now)
        group.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            local = self.panel.mapFrom(self, event.position().toPoint())
            if 0 <= local.y() <= 64:
                self._drag_offset = (
                    event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                )
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def reject(self) -> None:
        if not self._allow_close:
            return
        super().reject()

    def closeEvent(self, event) -> None:
        if not self._allow_close:
            event.ignore()
            return
        super().closeEvent(event)


class NoticeDialog(RoundedDialog):
    """A styled replacement for message boxes and confirmations."""

    @staticmethod
    def style_for(kind: str) -> tuple[str, str, str]:
        """(icon, colour, header) for a kind of notice, in the current theme."""
        styles = {
            "info": ("check", Theme.SUCCESS, "Sorting Machine"),
            "question": ("transfer", Theme.ACCENT_SOFT, "Please confirm"),
            "warning": ("warning", Theme.WARNING, "Heads up"),
            "error": ("error", Theme.DANGER, "Something went wrong"),
        }
        return styles.get(kind, styles["info"])

    def __init__(
        self,
        parent,
        kind: str,
        title: str,
        message: str,
        details: str = "",
        confirm_text: str = "OK",
        cancel_text: Optional[str] = None,
    ):
        icon, color, header = self.style_for(kind)
        super().__init__(parent, header, icon, 480)

        top = QHBoxLayout()
        top.setSpacing(14)
        top.addWidget(IconBadge(icon, color, 44), 0, Qt.AlignmentFlag.AlignTop)

        text_column = QVBoxLayout()
        text_column.setSpacing(6)

        title_label = make_label(title, 19, QFont.Weight.Bold, Theme.TEXT, wrap=True)
        message_label = make_label(message, 13.5, color=Theme.MUTED, wrap=True)
        message_label.setTextFormat(Qt.TextFormat.PlainText)

        text_column.addWidget(title_label)
        text_column.addWidget(message_label)
        top.addLayout(text_column, 1)
        self.body.addLayout(top)

        if details:
            details_label = make_label(details, 12, color=Theme.MUTED, wrap=True)
            details_label.setTextFormat(Qt.TextFormat.PlainText)
            details_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            details_label.setStyleSheet(
                f"color: {Theme.MUTED}; background: {css_color(Theme.OVERLAY, 0.05)};"
                "border-radius: 12px; padding: 10px 12px;"
            )
            scroll = make_scroll_area(details_label)
            scroll.setMaximumHeight(170)
            self.body.addWidget(scroll)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = None
        if cancel_text:
            cancel = make_button(cancel_text, "Ghost")
            cancel.clicked.connect(self.reject)
            buttons.addWidget(cancel)

        confirm = make_button(confirm_text, "Primary")
        confirm.clicked.connect(self.accept)
        buttons.addWidget(confirm)

        self.body.addSpacing(4)
        self.body.addLayout(buttons)
        default = cancel if cancel is not None else confirm
        confirm.setAutoDefault(default is confirm)
        default.setDefault(True)
        default.setFocus()

    @classmethod
    def ask(
        cls,
        parent,
        title: str,
        message: str,
        confirm_text: str = "Continue",
        details: str = "",
        *,
        kind: str = "question",
    ) -> bool:
        """Ask a yes-or-no question. Returns True when confirmed."""
        previous_focus = QApplication.focusWidget()
        dialog = cls(parent, kind, title, message, details, confirm_text, "Cancel")
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.deleteLater()
        if previous_focus is not None and shiboken6.isValid(previous_focus):
            previous_focus.setFocus()
        return accepted

    @classmethod
    def inform(
        cls,
        parent,
        kind: str,
        title: str,
        message: str,
        details: str = "",
    ) -> None:
        """Show information, a warning, or an error."""
        previous_focus = QApplication.focusWidget()
        dialog = cls(parent, kind, title, message, details)
        dialog.exec()
        dialog.deleteLater()
        if previous_focus is not None and shiboken6.isValid(previous_focus):
            previous_focus.setFocus()


def summary_table_html(rows: list[tuple[str, str, Optional[str]]]) -> str:
    """Format result rows as a quiet two-column table."""
    html = ["<table cellspacing='0' cellpadding='3'>"]

    for label, value, color in rows:
        value_color = color or Theme.TEXT
        html.append(
            "<tr>"
            f"<td style='color:{Theme.MUTED}; padding-right:22px;'>{escape_html(label)}</td>"
            f"<td style='color:{value_color}; font-weight:600;'>{escape_html(value)}</td>"
            "</tr>"
        )

    html.append("</table>")
    return "".join(html)


def headline_html(big: str, small: str) -> str:
    """The large '38% Completed' line from the Windows reference."""
    return (
        f"<span style='font-size:31px; font-weight:700;'>{escape_html(big)}</span>"
        f"<span style='font-size:22px;'>&nbsp;{escape_html(small)}</span>"
    )


class OperationDialog(RoundedDialog):
    """
    Progress window for scanning, sorting, undo, and history refresh.

    The layout follows the Windows 11 transfer dialog: a large percentage,
    a short description, a progress bar with a pause button, and detail
    lines. A From / To block shows where the current file is going.

    Progress values always come from the worker. The estimate of time left
    is calculated from the measured pace, and paused time is excluded.
    """

    pause_toggled = Signal(bool)
    cancel_requested = Signal()

    @staticmethod
    def state_colors(state: str) -> tuple[str, str]:
        """Progress bar colours for a state, in the current theme."""
        colors = {
            "running": (Theme.ACCENT, Theme.ACCENT_END),
            "paused": (Theme.WARNING, Theme.WARNING),
            "done": (Theme.SUCCESS, Theme.SUCCESS),
            "warning": (Theme.WARNING, Theme.WARNING),
            "error": (Theme.DANGER, Theme.DANGER),
        }
        return colors.get(state, colors["done"])

    def __init__(
        self,
        parent,
        header: str,
        paused_header: str,
        subtitle_html: str,
        noun: str = "files",
        can_pause: bool = False,
        can_cancel: bool = True,
        show_route: bool = False,
        animate_dots: bool = False,
    ):
        super().__init__(parent, header, "transfer", 540)
        self._allow_close = False

        self._header = header
        self._paused_header = paused_header
        self._noun = noun
        self._paused = False
        self._finished = False
        self._pending = None
        self._last_percent = 0

        # Time accounting for the estimate. Paused time is not counted.
        self._clock = QElapsedTimer()
        self._clock.start()
        self._active_ms = 0
        self._running_since = 0

        # True while the headline shows a percentage (not "files found").
        self._percent_mode = True
        self.headline = QLabel(headline_html("0%", "Completed"))
        self.headline.setFont(make_font(22))
        self.headline.setTextFormat(Qt.TextFormat.RichText)

        self.subtitle = QLabel(subtitle_html)
        self.subtitle.setFont(make_font(13))
        self.subtitle.setTextFormat(Qt.TextFormat.RichText)
        self.subtitle.setWordWrap(True)
        self.subtitle.setStyleSheet(f"color: {Theme.MUTED};")
        self._subtitle_base = subtitle_html

        bar_row = QHBoxLayout()
        bar_row.setSpacing(14)
        self.track = ProgressTrack(10)
        self.track.shown.connect(self._show_percent)
        bar_row.addWidget(self.track, 1)

        self.action_button = QPushButton()
        self.action_button.setObjectName("IconButton")
        self.action_button.setFixedSize(36, 36)
        self.action_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_button.setIcon(make_icon("pause", Theme.TEXT, 16))
        self.action_button.setIconSize(QSize(16, 16))
        self.action_button.setToolTip("Pause")
        self.action_button.clicked.connect(self._toggle_pause)
        self.action_button.setVisible(can_pause)
        attach_motion(self.action_button, "soft", 18)
        bar_row.addWidget(self.action_button)

        self.detail_primary = make_label("", 12.5, color=Theme.TEXT)
        self.detail_secondary = make_label("", 12.5, color=Theme.MUTED)

        # From / To block from the undo reference.
        self.route = QFrame()
        route_layout = QHBoxLayout(self.route)
        route_layout.setContentsMargins(0, 4, 0, 0)
        route_layout.setSpacing(18)

        self.from_value = ElidedLabel("")
        self.to_value = ElidedLabel("")
        self.current_value = ElidedLabel("", Qt.TextElideMode.ElideRight)

        for caption, value in (("FROM", self.from_value), ("TO", self.to_value)):
            column = QVBoxLayout()
            column.setSpacing(2)
            caption_label = make_label(caption, 10.5, QFont.Weight.Bold, Theme.FAINT)
            value.setFont(make_font(12.5, QFont.Weight.DemiBold))
            column.addWidget(caption_label)
            column.addWidget(value)
            route_layout.addLayout(column, 1)

        self.current_value.setFont(make_font(12))
        self.current_value.setStyleSheet(f"color: {Theme.FAINT};")
        self.route.setVisible(show_route)
        self.current_value.setVisible(show_route)

        self.summary = QLabel()
        self.summary.setTextFormat(Qt.TextFormat.RichText)
        self.summary.setWordWrap(True)
        self.summary.setFont(make_font(13))
        self.summary.setVisible(False)

        buttons = QHBoxLayout()
        buttons.addStretch()

        self.cancel_button = make_button("Cancel", "Ghost")
        self.cancel_button.clicked.connect(self._request_cancel)
        self.cancel_button.setVisible(can_cancel)

        self.done_button = make_button("Done", "Primary")
        self.done_button.clicked.connect(self.accept)
        self.done_button.setVisible(False)

        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.done_button)

        self.body.addWidget(self.headline)
        self.body.addWidget(self.subtitle)
        self.body.addSpacing(2)
        self.body.addLayout(bar_row)
        self.body.addWidget(self.detail_primary)
        self.body.addWidget(self.detail_secondary)
        self.body.addWidget(self.route)
        self.body.addWidget(self.current_value)
        self.body.addWidget(self.summary)

        self._button_row = QWidget()
        self._button_row.setLayout(buttons)
        self._button_row.setVisible(can_cancel)
        self.body.addSpacing(4)
        self.body.addWidget(self._button_row)

        # Progress can arrive once per file. Applying it at most ten times a
        # second keeps the dialog live while leaving the worker thread room
        # to run at full speed with very large folders.
        self._flush_timer = QTimer(self)
        self._flush_timer.setSingleShot(True)
        self._flush_timer.setInterval(100)
        self._flush_timer.timeout.connect(self._flush)

        self._dots = 0
        self._dot_timer = QTimer(self)
        self._dot_timer.setInterval(320)
        self._dot_timer.timeout.connect(self._animate_dots)
        if animate_dots:
            self._dot_timer.start()

    # ------------------------------------------------------------------ input

    def _show_percent(self, value: int) -> None:
        """The headline counts with the bar, so the number and bar always agree."""
        if self._percent_mode:
            self.headline.setText(headline_html(f"{value}%", "Completed"))

    def _move_to(self, percent: int) -> None:
        self._percent_mode = True
        self.track.set_target(percent)
        self._show_percent(self.track.shown_percent())

    def set_scanning(self, found: int) -> None:
        """Show an open-ended scan where the total is not known yet."""
        self._percent_mode = False
        self.track.set_indeterminate(True)
        self.headline.setText(headline_html(f"{found:,}", "files found"))
        self.detail_primary.setText("Reading folders and planning destinations")
        self.detail_secondary.setText("Nothing is moved until you start sorting")

    def set_progress(
        self,
        percent: int,
        done: int,
        total: int,
        name: str = "",
        from_dir: str = "",
        to_dir: str = "",
        bytes_done: Optional[int] = None,
        bytes_total: Optional[int] = None,
    ) -> None:
        """Queue a progress update coming from a worker."""
        if self._finished:
            return
        self._pending = (percent, done, total, name, from_dir, to_dir, bytes_done, bytes_total)
        if not self._flush_timer.isActive():
            self._flush_timer.start()

    def set_activity(self, percent: int, message: str) -> None:
        """Progress with a single line of activity text (history refresh)."""
        if self._finished:
            return
        self._move_to(percent)
        self._last_percent = percent
        self.detail_primary.setText(message)

    def set_stage(self, text: str) -> None:
        """Describe a step that has no file-by-file progress."""
        if not self._finished:
            self.detail_secondary.setText(text)

    def set_paused(self, paused: bool) -> None:
        """Reflect the paused state without telling the worker."""
        if self._finished or paused == self._paused:
            return

        self._paused = paused

        if paused:
            self._active_ms += self._clock.elapsed() - self._running_since
            self.track.set_colors(*self.state_colors("paused"))
            self.action_button.setIcon(make_icon("play", Theme.TEXT, 16))
            self.action_button.setToolTip("Resume")
            self.set_header(self._paused_header, "pause", Theme.WARNING)
            self.detail_secondary.setText(
                "Paused. Files stay exactly where they are until you resume."
            )
        else:
            self._running_since = self._clock.elapsed()
            self.track.set_colors(*self.state_colors("running"))
            self.action_button.setIcon(make_icon("pause", Theme.TEXT, 16))
            self.action_button.setToolTip("Pause")
            self.set_header(self._header, "transfer", Theme.MUTED)
            self.detail_secondary.setText("Resuming...")

    # ---------------------------------------------------------------- results

    def finish(self, state: str, header: str, summary_html: str) -> None:
        """Show the final result and turn Cancel into Done."""
        if self._pending is not None:
            self._flush()

        self._finished = True
        self._allow_close = True
        self._flush_timer.stop()
        self._dot_timer.stop()

        icon = {"done": "check", "error": "error"}.get(state, "warning")
        color = {"done": Theme.SUCCESS, "error": Theme.DANGER}.get(state, Theme.WARNING)

        self.track.set_indeterminate(False)
        self.track.set_colors(*self.state_colors(state))

        if state == "done":
            self._move_to(100)

        self.set_header(header, icon, color)
        self.subtitle.setText(self._subtitle_base)
        self.action_button.setVisible(False)
        self.detail_secondary.setVisible(False)
        self.route.setVisible(False)
        self.current_value.setVisible(False)

        self.summary.setText(summary_html)
        self.summary.setVisible(True)
        fade_in(self.summary, 300)

        self.cancel_button.setVisible(False)
        self.done_button.setVisible(True)
        self._button_row.setVisible(True)
        self.done_button.setFocus()
        self.adjustSize()

    def close_when_done(self, message: str, delay_ms: int = 450) -> None:
        """Finish a short task, show 100% briefly, then close by itself."""
        if self._pending is not None:
            self._flush()

        self._finished = True
        self._allow_close = True
        self._dot_timer.stop()

        self.track.set_indeterminate(False)
        self.track.set_colors(*self.state_colors("done"))
        self._move_to(100)
        self.detail_primary.setText(message)
        self.set_header("Up to date", "check", Theme.SUCCESS)

        QTimer.singleShot(delay_ms, self, self.accept)

    def close_now(self) -> None:
        """Close immediately, for example when a scan has finished."""
        self._finished = True
        self._allow_close = True
        self._flush_timer.stop()
        self._dot_timer.stop()
        self.track.set_indeterminate(False)
        self.accept()

    # --------------------------------------------------------------- internal

    def _flush(self) -> None:
        if self._pending is None:
            return

        (percent, done, total, name, from_dir, to_dir,
         bytes_done, bytes_total) = self._pending
        self._pending = None

        if done and self._running_since == 0 and self._active_ms == 0:
            self._running_since = self._clock.elapsed()

        self.track.set_indeterminate(False)
        self._move_to(percent)
        self._last_percent = percent

        if bytes_total:
            self.detail_primary.setText(
                f"{format_size(bytes_done or 0)} of {format_size(bytes_total)}"
                f"   •   {done:,} of {total:,} {self._noun}"
            )
        else:
            self.detail_primary.setText(f"{done:,} of {total:,} {self._noun}")

        if not self._paused:
            self.detail_secondary.setText(self._estimate_text(done, total))

        if from_dir or to_dir:
            self.from_value.setText(from_dir)
            self.to_value.setText(to_dir)
        if name:
            self.current_value.setText(f"Current: {name}")

    def _estimate_text(self, done: int, total: int) -> str:
        active = self._active_ms
        if not self._paused and self._running_since:
            active += self._clock.elapsed() - self._running_since

        seconds = active / 1000.0

        if done >= 3 and seconds >= 1.5 and total > done:
            rate = done / seconds
            remaining = (total - done) / rate
            return f"{format_duration(remaining)}   •   {rate:,.0f} {self._noun}/s"

        if total and done >= total:
            return "Finishing up..."

        return "Working..."

    def _toggle_pause(self) -> None:
        if self._finished:
            return
        self.set_paused(not self._paused)
        self.pause_toggled.emit(self._paused)

    def _request_cancel(self) -> None:
        self.cancel_button.setEnabled(False)
        self.action_button.setEnabled(False)
        self.detail_secondary.setText("Stopping after the current file...")
        self.cancel_requested.emit()

    def _animate_dots(self) -> None:
        self._dots = (self._dots + 1) % 4
        self.subtitle.setText(self._subtitle_base + "." * self._dots)


# =============================================================================
# CHARTS
# =============================================================================
#
# The charts are painted directly, so no extra chart library is needed.
# Hovering over a bar, a donut slice, or a table row shows its exact values.

class ChartEntrance:
    """
    Gives a chart an entrance: its marks grow from nothing when new data
    arrives. Until play_entrance() runs, a chart set with animate=True
    waits at zero, so a page can slide in first and grow its charts after.
    """

    ENTRANCE_MS = 820

    def _init_entrance(self) -> None:
        self._progress = 1.0
        self._pending = False
        self._entrance = QVariantAnimation(self)
        self._entrance.setStartValue(0.0)
        self._entrance.setEndValue(1.0)
        self._entrance.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._entrance.valueChanged.connect(self._set_progress)

    def _set_progress(self, value) -> None:
        self._progress = float(value)
        self.update()

    def _prepare_entrance(self, animate: bool) -> None:
        self._entrance.stop()
        if animate and Motion.active():
            self._progress = 0.0
            self._pending = True
        else:
            self._progress = 1.0
            self._pending = False

    def play_entrance(self) -> None:
        if not self._pending:
            return
        self._pending = False
        self._entrance.setDuration(Motion.ms(self.ENTRANCE_MS))
        self._entrance.start()

    def entrance_progress(self) -> float:
        return self._progress

    def _staggered(self, index: int, count: int) -> float:
        """Progress for the index-th mark, each starting a little later."""
        if self._progress >= 1.0:
            return 1.0
        spread = 0.35
        start = spread * index / max(1, count - 1) if count > 1 else 0.0
        local = (self._progress - start) / (1.0 - spread)
        local = max(0.0, min(1.0, local))
        return 1 - (1 - local) ** 2


class HorizontalBarChart(ChartEntrance, QWidget):
    """Size by Category: one rounded bar per category on a size axis."""

    ROW_HEIGHT = 26
    AXIS_HEIGHT = 30

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[dict] = []
        self._label_width = 0
        self._init_entrance()
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_rows(self, rows: list[dict], animate: bool = False) -> None:
        self._rows = list(rows)
        self._prepare_entrance(animate)
        self.setFixedHeight(max(140, len(self._rows) * self.ROW_HEIGHT + self.AXIS_HEIGHT + 8))
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(380, self.height())

    def _geometry(self) -> tuple[float, float, list]:
        metrics = QFontMetrics(make_font(12))
        widest = max((metrics.horizontalAdvance(row["name"]) for row in self._rows), default=40)
        label_width = min(widest + 16, self.width() * 0.4)
        plot_width = max(40.0, self.width() - label_width - 18)
        largest = max((row["size"] for row in self._rows), default=0)
        ticks = size_axis_ticks(largest) if largest else [(0, "0"), (1, "")]
        return label_width, plot_width, ticks

    def paintEvent(self, event) -> None:
        if not self._rows:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        label_width, plot_width, ticks = self._geometry()
        top_value = ticks[-1][0] or 1
        plot_height = len(self._rows) * self.ROW_HEIGHT
        small = make_font(11)

        # Grid lines and axis labels.
        painter.setFont(small)
        for value, label in ticks:
            x = label_width + plot_width * value / top_value
            painter.setPen(QPen(with_alpha(Theme.OVERLAY, 18), 1))
            painter.drawLine(QPointF(x, 4), QPointF(x, plot_height + 4))
            painter.setPen(QColor(Theme.FAINT))
            painter.drawText(
                QRectF(x - 40, plot_height + 10, 80, 16),
                int(Qt.AlignmentFlag.AlignCenter),
                label,
            )

        # Category labels and bars.
        painter.setFont(make_font(12))
        bar_height = 12.0

        for index, row in enumerate(self._rows):
            top = 4 + index * self.ROW_HEIGHT

            painter.setPen(QColor(Theme.MUTED))
            painter.drawText(
                QRectF(0, top, label_width - 10, self.ROW_HEIGHT),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                row["name"],
            )

            width = plot_width * row["size"] / top_value * self._staggered(index, len(self._rows))
            width = max(3.0, width) if row["size"] > 0 and width > 0.5 else (2.0 if row["size"] <= 0 else 0.0)
            if width <= 0.0:
                continue
            bar = QRectF(
                label_width,
                top + (self.ROW_HEIGHT - bar_height) / 2,
                width,
                bar_height,
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(row["color"]))
            painter.drawRoundedRect(bar, bar_height / 2, bar_height / 2)

        painter.end()

    def mouseMoveEvent(self, event) -> None:
        index = int((event.position().y() - 4) // self.ROW_HEIGHT)

        if 0 <= index < len(self._rows):
            row = self._rows[index]
            QToolTip.showText(
                event.globalPosition().toPoint(),
                f"{row['name']}: {format_size(row['size'])} in {row['files']:,} files",
                self,
            )
        else:
            QToolTip.hideText()


class DonutChart(ChartEntrance, QWidget):
    """Files by Category: a ring split by file count, with a legend."""

    LEGEND_ROW = 22

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[dict] = []
        self._ring = QRectF()
        self._init_entrance()
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_rows(self, rows: list[dict], animate: bool = False) -> None:
        self._rows = [row for row in rows if row["files"] > 0]
        self._prepare_entrance(animate)
        self.setFixedHeight(max(220, len(self._rows) * self.LEGEND_ROW + 24))
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(380, self.height())

    def paintEvent(self, event) -> None:
        if not self._rows:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        total = sum(row["files"] for row in self._rows) or 1
        legend_width = min(210.0, self.width() * 0.46)
        area_width = self.width() - legend_width - 10
        diameter = max(80.0, min(self.height() - 16, area_width - 16))
        thickness = diameter * 0.2

        ring = QRectF(
            (area_width - diameter) / 2,
            (self.height() - diameter) / 2,
            diameter,
            diameter,
        )
        self._ring = ring
        arc_rect = ring.adjusted(thickness / 2, thickness / 2, -thickness / 2, -thickness / 2)

        # The empty ring shows while the slices sweep round.
        if self._progress < 1.0:
            track_pen = QPen(QColor(Theme.TRACK), thickness)
            track_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            painter.setPen(track_pen)
            painter.drawArc(arc_rect, 0, 360 * 16)

        # Slices, clockwise from the top. A hair of overlap hides seams.
        sweep = 360.0 * (1 - (1 - self._progress) ** 3)
        start = 90.0
        drawn = 0.0
        for index, row in enumerate(self._rows):
            span = 360.0 * row["files"] / total
            if drawn >= sweep:
                break
            span = min(span, sweep - drawn)
            drawn += span
            overlap = 0.6 if index < len(self._rows) - 1 and drawn < sweep else 0.0
            pen = QPen(QColor(row["color"]), thickness)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.drawArc(arc_rect, int(start * 16), int(-(span + overlap) * 16))
            start -= span

        # Total in the middle of the ring.
        painter.setPen(QColor(Theme.TEXT))
        painter.setFont(make_font(22, QFont.Weight.Bold))
        painter.drawText(
            ring.adjusted(0, -12, 0, -12),
            int(Qt.AlignmentFlag.AlignCenter),
            f"{round(total * (1 - (1 - self._progress) ** 3)):,}",
        )
        painter.setPen(QColor(Theme.FAINT))
        painter.setFont(make_font(11))
        painter.drawText(
            ring.adjusted(0, 22, 0, 22),
            int(Qt.AlignmentFlag.AlignCenter),
            "files",
        )

        # Legend.
        legend_left = self.width() - legend_width
        legend_top = (self.height() - len(self._rows) * self.LEGEND_ROW) / 2
        painter.setFont(make_font(12))
        metrics = QFontMetrics(painter.font())

        for index, row in enumerate(self._rows):
            y = legend_top + index * self.LEGEND_ROW
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(row["color"]))
            painter.drawEllipse(QRectF(legend_left, y + 6, 10, 10))

            count = f"{row['files']:,}"
            count_width = metrics.horizontalAdvance(count)
            painter.setPen(QColor(Theme.MUTED))
            painter.drawText(
                QRectF(legend_left + 18, y, legend_width - 26 - count_width, self.LEGEND_ROW),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                metrics.elidedText(row["name"], Qt.TextElideMode.ElideRight,
                                   int(legend_width - 30 - count_width)),
            )
            painter.setPen(QColor(Theme.FAINT))
            painter.drawText(
                QRectF(legend_left, y, legend_width - 4, self.LEGEND_ROW),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                count,
            )

        painter.end()

    def mouseMoveEvent(self, event) -> None:
        if not self._rows or self._ring.isEmpty():
            return

        point = event.position()
        center = self._ring.center()
        dx = point.x() - center.x()
        dy = center.y() - point.y()
        distance = math.hypot(dx, dy)
        radius = self._ring.width() / 2

        if not (radius * 0.6 <= distance <= radius):
            QToolTip.hideText()
            return

        # Angle measured clockwise from the top, matching the drawing.
        angle = (90 - math.degrees(math.atan2(dy, dx))) % 360
        total = sum(row["files"] for row in self._rows) or 1
        position = 0.0

        for row in self._rows:
            span = 360.0 * row["files"] / total
            if position <= angle < position + span:
                QToolTip.showText(
                    event.globalPosition().toPoint(),
                    f"{row['name']}: {row['files']:,} files "
                    f"({row['files'] * 100 / total:.0f}%)",
                    self,
                )
                return
            position += span


class BreakdownTable(ChartEntrance, QWidget):
    """Category Breakdown: files, size, a distribution bar, and a status."""

    HEADER_HEIGHT = 42
    ROW_HEIGHT = 46
    COLUMNS = (
        ("Category", 0.30),
        ("Files", 0.12),
        ("Size", 0.16),
        ("Size Distribution", 0.26),
        ("Status", 0.16),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[dict] = []
        self._init_entrance()
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_rows(self, rows: list[dict], animate: bool = False) -> None:
        self._rows = list(rows)
        self._prepare_entrance(animate)
        self.setFixedHeight(self.HEADER_HEIGHT + len(self._rows) * self.ROW_HEIGHT + 4)
        self.update()

    @staticmethod
    def status_for(share: float) -> tuple[str, str]:
        if share >= LARGE_SHARE:
            return "Large", Theme.DANGER
        if share >= MEDIUM_SHARE:
            return "Medium", Theme.WARNING
        return "Small", Theme.SUCCESS

    def _column_edges(self) -> list[float]:
        edges = [0.0]
        for _, fraction in self.COLUMNS:
            edges.append(edges[-1] + fraction * self.width())
        return edges

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        edges = self._column_edges()

        painter.setFont(make_font(13, QFont.Weight.DemiBold))
        painter.setPen(QColor(Theme.TITLE_START))

        for index, (title, _) in enumerate(self.COLUMNS):
            painter.drawText(
                QRectF(edges[index] + 12, 0, edges[index + 1] - edges[index], self.HEADER_HEIGHT),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                title,
            )

        painter.setPen(QPen(with_alpha(Theme.OVERLAY, 26), 1))
        painter.drawLine(QPointF(0, self.HEADER_HEIGHT), QPointF(self.width(), self.HEADER_HEIGHT))

        largest = max((row["size"] for row in self._rows), default=0) or 1
        body_font = make_font(13)
        metrics = QFontMetrics(body_font)

        for index, row in enumerate(self._rows):
            top = self.HEADER_HEIGHT + index * self.ROW_HEIGHT
            middle = top + self.ROW_HEIGHT / 2

            # Category name with its chart colour.
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(row["color"]))
            painter.drawEllipse(QRectF(edges[0] + 12, middle - 5, 10, 10))

            painter.setFont(body_font)
            painter.setPen(QColor(Theme.TEXT))
            name_width = edges[1] - edges[0] - 44
            painter.drawText(
                QRectF(edges[0] + 32, top, name_width, self.ROW_HEIGHT),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                metrics.elidedText(row["name"], Qt.TextElideMode.ElideRight, int(name_width)),
            )

            for column, text in ((1, f"{row['files']:,}"), (2, format_size(row["size"]))):
                painter.drawText(
                    QRectF(edges[column] + 12, top, edges[column + 1] - edges[column], self.ROW_HEIGHT),
                    int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                    text,
                )

            # Distribution bar, relative to the largest category.
            bar_left = edges[3] + 12
            bar_width = edges[4] - edges[3] - 36
            track = QRectF(bar_left, middle - 4, bar_width, 8)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(Theme.TRACK))
            painter.drawRoundedRect(track, 4, 4)

            grown = self._staggered(min(index, 12), min(len(self._rows), 13))
            if row["size"] > 0 and grown > 0.0:
                fill = QRectF(bar_left, middle - 4, max(8.0, bar_width * row["size"] / largest) * grown, 8)
                gradient = QLinearGradient(fill.topLeft(), fill.topRight())
                gradient.setColorAt(0, QColor(Theme.TITLE_START))
                gradient.setColorAt(1, QColor(Theme.TITLE_END))
                painter.setBrush(gradient)
                painter.drawRoundedRect(fill, 4, 4)

            # Status pill.
            status, color = self.status_for(row["share"])
            painter.setFont(make_font(11.5, QFont.Weight.DemiBold))
            pill_width = QFontMetrics(painter.font()).horizontalAdvance(status) + 22
            pill = QRectF(edges[4] + 12, middle - 11, pill_width, 22)
            painter.setBrush(with_alpha(color, 38))
            painter.drawRoundedRect(pill, 11, 11)
            painter.setPen(readable_ink(color))
            painter.drawText(pill, int(Qt.AlignmentFlag.AlignCenter), status)

            if index < len(self._rows) - 1:
                painter.setPen(QPen(with_alpha(Theme.OVERLAY, 16), 1))
                painter.drawLine(QPointF(0, top + self.ROW_HEIGHT), QPointF(self.width(), top + self.ROW_HEIGHT))

        painter.end()

    def mouseMoveEvent(self, event) -> None:
        index = int((event.position().y() - self.HEADER_HEIGHT) // self.ROW_HEIGHT)

        if event.position().y() > self.HEADER_HEIGHT and 0 <= index < len(self._rows):
            row = self._rows[index]
            QToolTip.showText(
                event.globalPosition().toPoint(),
                f"{row['name']}: {row['share'] * 100:.1f}% of the total size",
                self,
            )
        else:
            QToolTip.hideText()


# =============================================================================
# CARD LISTS
# =============================================================================
#
# Long lists are drawn by delegates instead of thousands of widgets, so a
# folder with tens of thousands of files still scrolls smoothly.

class ItemListModel(QAbstractListModel):
    """A plain list of dictionaries for the card list views."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: list[dict] = []

    def set_items(self, items: list[dict]) -> None:
        self.beginResetModel()
        self._items = list(items)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None

        item = self._items[index.row()]

        if role == Qt.ItemDataRole.UserRole:
            return item

        if role == Qt.ItemDataRole.ToolTipRole:
            return item.get("tooltip")

        if role == Qt.ItemDataRole.DisplayRole:
            return item.get("name") or item.get("title")

        if role == Qt.ItemDataRole.AccessibleTextRole:
            return item.get("tooltip") or item.get("name")

        return None


def paint_card_background(painter: QPainter, rect: QRectF, hovered: bool, focused: bool = False) -> None:
    """The translucent rounded card used for list items."""
    path = QPainterPath()
    path.addRoundedRect(rect, 16, 16)
    painter.fillPath(path, QColor(Theme.LIST_CARD_HOVER if hovered else Theme.LIST_CARD))
    painter.setPen(QPen(QColor(Theme.LIST_CARD_BORDER), 1))
    painter.drawPath(path)
    if focused:
        painter.setPen(QPen(QColor(Theme.ACCENT), 2))
        painter.drawPath(path)


def paint_pill(
    painter: QPainter,
    right: float,
    center_y: float,
    text: str,
    color: str,
    font: QFont,
) -> QRectF:
    """Draw a pill whose right edge sits at right. Returns its rectangle."""
    width = QFontMetrics(font).horizontalAdvance(text) + 22
    pill = QRectF(right - width, center_y - 11, width, 22)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(with_alpha(color, 40))
    painter.drawRoundedRect(pill, 11, 11)
    painter.setFont(font)
    painter.setPen(readable_ink(color))
    painter.drawText(pill, int(Qt.AlignmentFlag.AlignCenter), text)
    return pill


def paint_category_pill(
    painter: QPainter,
    right: float,
    center_y: float,
    text: str,
    dot_color: str,
    font: QFont,
) -> QRectF:
    """
    A neutral pill with a coloured dot. The dot links the file to its chart
    colour; the label itself stays in the text colour so it always reads.
    """
    width = QFontMetrics(font).horizontalAdvance(text) + 36
    pill = QRectF(right - width, center_y - 11, width, 22)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(with_alpha(Theme.OVERLAY, 20))
    painter.drawRoundedRect(pill, 11, 11)
    painter.setBrush(QColor(dot_color))
    painter.drawEllipse(QRectF(pill.left() + 10, center_y - 4, 8, 8))
    painter.setFont(font)
    painter.setPen(QColor(Theme.TEXT))
    painter.drawText(
        pill.adjusted(24, 0, -10, 0),
        int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
        text,
    )
    return pill


class FileCardDelegate(QStyledItemDelegate):
    """A preview card: file name, its type, and where it will move."""

    HEIGHT = 96

    def sizeHint(self, option, index) -> QSize:
        return QSize(option.rect.width(), self.HEIGHT)

    def paint(self, painter, option, index) -> None:
        item = index.data(Qt.ItemDataRole.UserRole)
        if not item:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        card = QRectF(option.rect).adjusted(2, 5, -10, -5)
        paint_card_background(painter, card, hovered,
                              bool(option.state & QStyle.StateFlag.State_HasFocus))

        paint_icon(painter, "file", QRectF(card.left() + 18, card.top() + 15, 20, 20), Theme.ACCENT_SOFT)

        pill_font = make_font(11.5, QFont.Weight.Bold)
        pill = paint_category_pill(
            painter,
            card.right() - 16,
            card.top() + 25,
            item["category"],
            CATEGORY_COLOR_CACHE.get(item["category"], Theme.OTHERS_COLOR),
            pill_font,
        )

        title_font = make_font(14.5, QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.setPen(QColor(Theme.TEXT))
        title_left = card.left() + 48
        title_width = pill.left() - title_left - 12
        painter.drawText(
            QRectF(title_left, card.top() + 12, title_width, 26),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            QFontMetrics(title_font).elidedText(item["name"], Qt.TextElideMode.ElideRight, int(title_width)),
        )

        size_text = format_size(item.get("size", 0))
        painter.setFont(make_font(11.5))
        painter.setPen(QColor(Theme.FAINT))
        painter.drawText(
            QRectF(pill.left() - 110, card.top() + 12, 98, 26),
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            size_text,
        )

        label_font = make_font(11.5)
        value_font = make_font(12, QFont.Weight.DemiBold)
        value_metrics = QFontMetrics(value_font)
        value_left = card.left() + 48 + 42
        value_width = card.right() - value_left - 18

        for row, (caption, value) in enumerate((("From:", item["from"]), ("To:", item["to"]))):
            y = card.top() + 44 + row * 20
            painter.setFont(label_font)
            painter.setPen(QColor(Theme.FAINT))
            painter.drawText(
                QRectF(card.left() + 48, y, 40, 18),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                caption,
            )
            painter.setFont(value_font)
            painter.setPen(QColor(Theme.TEXT) if row else with_alpha(Theme.TEXT, 200))
            painter.drawText(
                QRectF(value_left, y, value_width, 18),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                value_metrics.elidedText(value, Qt.TextElideMode.ElideMiddle, int(value_width)),
            )

        painter.restore()


# Colours assigned on the analysis page, reused by the file preview list.
CATEGORY_COLOR_CACHE: dict[str, str] = {}


# =============================================================================
# SESSION CARDS
# =============================================================================
#
# Activity and Undo History show one compact card per sorting session.
# Collapsed, a card is a single row: number, folder, date, and one pill.
# The Details button expands it to show the path, a summary line, and a
# chip for every file type. Undo History cards also carry their own Undo
# button, so any session can be undone, not only the latest one.

def friendly_date(timestamp_text: str) -> str:
    """Turn '2026-11-26 20:19:54' into '26 Nov 2026, 8:19 PM'."""
    try:
        moment = datetime.strptime(timestamp_text, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return timestamp_text or ""

    hour = moment.strftime("%I").lstrip("0") or "12"
    return f"{moment.day} {moment.strftime('%b %Y')}, {hour}:{moment.strftime('%M %p')}"


def plural(count: int, word: str, many: Optional[str] = None) -> str:
    """'1 file', '2 files', '3 file types'."""
    if count == 1:
        return f"{count:,} {word}"
    return f"{count:,} {many or word + 's'}"


def css_rgba(color: str, alpha: float) -> str:
    """A stylesheet rgba() value for a theme colour."""
    value = QColor(color)
    return f"rgba({value.red()}, {value.green()}, {value.blue()}, {alpha})"


def make_pill_label(text: str, color: str) -> QLabel:
    """A small rounded status pill."""
    pill = QLabel(text)
    pill.setFont(make_font(11.5, QFont.Weight.Bold))
    pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pill.setFixedHeight(24)
    pill.setStyleSheet(
        f"color: {readable_ink(color).name()}; background: {css_rgba(color, 0.16)};"
        "border-radius: 12px; padding: 0px 12px;"
    )
    return pill


def undo_status_color(status: str) -> str:
    if status.startswith("Fully"):
        return Theme.SUCCESS
    if status.startswith(("Partially", "Restored with", "Folders pending")):
        return Theme.WARNING
    return Theme.MUTED


# Leftovers that another Undo cannot bring back: the file is gone, or a
# folder of the same name is already at the original location.
UNRECOVERABLE_PROBLEMS = {"missing", "folder_missing", "folder_occupied"}


def session_can_undo(session: dict) -> bool:
    """
    True while something from the session could still be put back.

    Before any undo every remaining item counts. Once an undo has run, an
    item counts only if its problem could clear up, so the Undo button does
    not stay on a card where clicking it could never change anything. If
    the user fixes something, for example renames a file back, Refresh
    brings the button back.
    """
    files_left = any(
        counts["undone"] < counts["total"] for counts in session["categories"].values()
    )
    folders_left = session.get("archived_still_archived", 0) > 0
    problems = session.get("problems")

    if not problems:
        return files_left or folders_left

    return any(
        item["code"] not in UNRECOVERABLE_PROBLEMS
        for item in problems["files"] + problems["folders"]
    )


def session_chip_tooltips(session: dict, mode: str) -> list[str]:
    """Tooltips matching session_chips, explaining problems per file type."""
    if mode != "undo":
        return []

    by_category = category_problem_tooltips(session.get("problems"))
    tooltips = [
        by_category.get(name, "")
        for name in sorted(session["categories"], key=str.casefold)
    ]

    if session.get("archived_total", 0):
        folders = (session.get("problems") or {}).get("folders", [])
        if folders:
            reasons = {}
            for item in folders:
                title = problem_text(item["code"])[0]
                reasons[title] = reasons.get(title, 0) + 1
            tooltips.append(
                f"{ARCHIVE_FOLDER_NAME}: {plural(len(folders), 'folder')} not moved back\n"
                + "\n".join(f"  \u2022 {count} \u2014 {title}" for title, count in reasons.items())
            )
        else:
            tooltips.append("")

    return tooltips


def session_chips(session: dict, mode: str) -> list[tuple[str, str]]:
    """One (text, colour) chip per file type, plus one for Archives."""
    chips = []

    for name, counts in sorted(session["categories"].items(), key=lambda pair: pair[0].casefold()):
        total = counts["total"]
        restored = counts["undone"]

        if mode == "undo":
            if restored == total:
                color = Theme.SUCCESS
            elif restored:
                color = Theme.WARNING
            else:
                color = Theme.TEXT
            chips.append((f"{name}  {restored:,}/{total:,}", color))
        else:
            chips.append((f"{name}  {total:,}", Theme.TEXT))

    archived_total = session.get("archived_total", 0)

    if archived_total:
        noun = "folder" if archived_total == 1 else "folders"
        if mode == "undo":
            moved_back = archived_total - session.get("archived_still_archived", 0)
            chips.append((f"{ARCHIVE_FOLDER_NAME}  {moved_back}/{archived_total} {noun} back", Theme.ACCENT_SOFT))
        else:
            chips.append((f"{ARCHIVE_FOLDER_NAME}  {archived_total} {noun}", Theme.ACCENT_SOFT))

    return chips


def session_summary(session: dict, mode: str) -> str:
    """One plain line describing the session."""
    total = session["total_files"]
    types = len(session["categories"])
    archived = session.get("archived_total", 0)

    if mode == "undo":
        restored = sum(counts["undone"] for counts in session["categories"].values())
        text = f"{restored:,} of {plural(total, 'file')} restored"
        if archived:
            back = archived - session.get("archived_still_archived", 0)
            text += f"   •   {back} of {plural(archived, 'folder')} moved back"
        return text

    text = f"{plural(total, 'file')} sorted into {plural(types, 'file type')}"
    if archived:
        text += f"   •   {plural(archived, 'empty folder')} moved to {ARCHIVE_FOLDER_NAME}"
    return text


# =============================================================================
# UNDO PROBLEMS
# =============================================================================
#
# When an undo cannot put a file back, the reason is explained in plain
# words together with what to do about it. Every code produced by
# classify_move_error, diagnose_unrestored_file, and
# diagnose_archived_folder has an entry here.

UNDO_PROBLEMS = {
    "archive_cleanup": (
        "Archives cleanup failed",
        "Files were restored, but the empty Archives folder could not be removed.",
        "Check folder permissions and close programs using Archives before removing it if empty.",
    ),
    "archive_nonempty": (
        "Archives still contains items",
        "Archives was preserved because it contains folders or files.",
        "Review the remaining items. They may belong to another session or have been added manually.",
    ),
    "missing": (
        "No longer in its sorted folder",
        "The file was moved, renamed, or deleted after sorting, so there was nothing to bring back.",
        "Nothing to fix if you moved it on purpose. If you renamed it, rename it back, click Refresh, then Undo.",
    ),
    "occupied": (
        "Original spot is taken",
        "A file with the same name is now at the original location. Sorting Machine never overwrites, so both files were left alone.",
        "Rename or move the file at the original location, then click Undo again.",
    ),
    "not_file": (
        "Sorted path is now a folder",
        "Something at the sorted location is a folder, not this file.",
        "Look inside that folder, move the file back out, then click Undo again.",
    ),
    "in_use": (
        "Open in another program",
        "Windows would not move the file because another program was using it.",
        "Close the program using it, such as a video player or editor, then click Undo again.",
    ),
    "permission": (
        "Access denied",
        "Windows did not allow the move. The file or folder may be read-only, protected, or need administrator rights.",
        "Check the file's permissions or close anything protecting it, then click Undo again.",
    ),
    "too_long": (
        "Path too long",
        "The original location's full path is longer than Windows allows.",
        "Shorten the folder names on the way, or move the file back by hand.",
    ),
    "disk_full": (
        "Not enough space",
        "The drive did not have enough free space to move the file back.",
        "Free up some space on the drive, then click Undo again.",
    ),
    "vanished": (
        "Disappeared during undo",
        "The file or its folder disappeared while it was being moved.",
        "Click Undo again. If it keeps happening, check whether another program is moving files.",
    ),
    "database": (
        "History could not be saved",
        "The file was moved back, but the history could not be updated, so it was put back in its sorted folder to stay tracked.",
        "Click Undo again. If it keeps happening, restart Sorting Machine.",
    ),
    "error": (
        "Unexpected error",
        "Windows reported an error while moving the file. The exact message is in the file list.",
        "Click Undo again. If it keeps happening, check the message in the file list.",
    ),
    "pending": (
        "Not reached yet",
        "The last undo stopped before this file, for example because it was cancelled. The file is still in its sorted folder and its original spot is free.",
        "Click Undo to finish.",
    ),
    "folder_missing": (
        "Folder no longer in Archives",
        "This empty folder was moved, renamed, or deleted from Archives after sorting.",
        "Nothing to fix unless you need the empty folder back.",
    ),
    "folder_occupied": (
        "A folder with this name is already back",
        "A folder with the same name already exists at the original location, so the archived copy stayed in Archives.",
        "If the copy in Archives is empty, you can delete it there.",
    ),
    "folder_pending": (
        "Folder not moved back yet",
        "The empty folder is still in Archives and its original location is free.",
        "Click Undo to finish.",
    ),
}

# Problems that may clear up just by trying again.
RETRYABLE_PROBLEMS = {
    "in_use", "permission", "disk_full", "vanished", "database", "error",
    "pending", "folder_pending",
}


def problem_text(code: str) -> tuple[str, str, str]:
    """(title, explanation, what to do) for a problem code."""
    return UNDO_PROBLEMS.get(code, UNDO_PROBLEMS["error"])


def problem_headline(problems: dict) -> str:
    """'Why 33 files were not restored', with folders when there are any."""
    files = len(problems["files"])
    folders = len(problems["folders"])
    if any(item.get("cleanup") for item in problems["folders"]):
        return "Undo results and Archives cleanup need attention"

    parts = []
    if files:
        parts.append(plural(files, "file"))
    if folders:
        parts.append(plural(folders, "folder"))

    verb = "was" if files + folders == 1 else "were"
    return f"Why {' and '.join(parts)} {verb} not put back"


def category_problem_tooltips(problems: Optional[dict]) -> dict[str, str]:
    """For each file type, a short tooltip naming why files stayed behind."""
    if not problems:
        return {}

    by_category: dict[str, dict[str, int]] = {}
    for item in problems["files"]:
        codes = by_category.setdefault(item["category"], {})
        codes[item["code"]] = codes.get(item["code"], 0) + 1

    tooltips = {}
    for category, codes in by_category.items():
        total = sum(codes.values())
        lines = [f"{category}: {plural(total, 'file')} not restored"]
        for code, count in sorted(codes.items(), key=lambda pair: -pair[1]):
            lines.append(f"  • {count:,} — {problem_text(code)[0]}")
        tooltips[category] = "\n".join(lines)

    return tooltips


class ProblemPanel(QFrame):
    """The 'Why N files were not put back' block inside an Undo card."""

    view_requested = Signal()

    def __init__(self, problems: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("ProblemPanel")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(IconView("warning", Theme.WARNING, 17))
        header.addWidget(make_label(problem_headline(problems), 13.5, QFont.Weight.Bold, Theme.WARNING))
        header.addStretch()

        total = len(problems["files"]) + len(problems["folders"])
        view = make_button(f"View {plural(total, 'item')}", "DetailsButton", "list", Theme.MUTED)
        view.setFont(make_font(12.5, QFont.Weight.DemiBold))
        view.clicked.connect(self.view_requested.emit)
        header.addWidget(view)
        layout.addLayout(header)

        for code, count in sorted(problems["counts"].items(), key=lambda pair: -pair[1]):
            title, explanation, fix = problem_text(code)
            noun = "folder" if code.startswith(("folder_", "archive_")) else "file"

            row = QVBoxLayout()
            row.setSpacing(2)
            row.addWidget(make_label(
                f"{title}   ·   {plural(count, noun)}", 13, QFont.Weight.DemiBold, Theme.TEXT,
            ))
            row.addWidget(make_label(explanation, 12.5, color=Theme.MUTED, wrap=True))
            row.addWidget(make_label(f"What to do: {fix}", 12.5, color=Theme.ACCENT_SOFT, wrap=True))
            layout.addLayout(row)

        affected: dict[str, int] = {}
        for item in problems["files"]:
            affected[item["category"]] = affected.get(item["category"], 0) + 1

        if affected:
            listing = "   ·   ".join(
                f"{name} {count:,}"
                for name, count in sorted(affected.items(), key=lambda pair: (-pair[1], pair[0]))
            )
            layout.addWidget(make_label(f"Affected file types:   {listing}", 12, color=Theme.FAINT, wrap=True))


class ProblemListDelegate(QStyledItemDelegate):
    """Rows for the problems window: file-type headers and file rows."""

    HEADER_HEIGHT = 38
    ROW_HEIGHT = 92

    def sizeHint(self, option, index) -> QSize:
        item = index.data(Qt.ItemDataRole.UserRole) or {}
        height = self.HEADER_HEIGHT if item.get("kind") == "header" else self.ROW_HEIGHT
        return QSize(option.rect.width(), height)

    def paint(self, painter, option, index) -> None:
        item = index.data(Qt.ItemDataRole.UserRole)
        if not item:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(option.rect)

        if item["kind"] == "header":
            painter.setFont(make_font(13, QFont.Weight.Bold))
            painter.setPen(QColor(Theme.TITLE_START))
            painter.drawText(
                rect.adjusted(6, 8, -6, 0),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                item["title"],
            )
            painter.restore()
            return

        card = rect.adjusted(2, 4, -10, -4)
        paint_card_background(painter, card,
                              bool(option.state & QStyle.StateFlag.State_MouseOver),
                              bool(option.state & QStyle.StateFlag.State_HasFocus))

        icon = "folder" if item.get("is_folder") else "file"
        paint_icon(painter, icon, QRectF(card.left() + 14, card.top() + 13, 18, 18), Theme.ACCENT_SOFT)

        title, _, _ = problem_text(item["code"])
        reason_color = Theme.ACCENT_SOFT if item["code"] in ("pending", "folder_pending") else Theme.WARNING
        reason_font = make_font(11.5, QFont.Weight.Bold)
        pill = paint_pill(painter, card.right() - 12, card.top() + 22, title, reason_color, reason_font)

        name_font = make_font(14, QFont.Weight.Bold)
        painter.setFont(name_font)
        painter.setPen(QColor(Theme.TEXT))
        name_left = card.left() + 42
        name_width = pill.left() - name_left - 10
        painter.drawText(
            QRectF(name_left, card.top() + 10, name_width, 24),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            QFontMetrics(name_font).elidedText(item["name"], Qt.TextElideMode.ElideRight, int(name_width)),
        )

        label_font = make_font(11.5)
        value_font = make_font(12, QFont.Weight.DemiBold)
        metrics = QFontMetrics(value_font)
        value_left = name_left + 86
        value_width = card.right() - value_left - 14

        lines = [(item["first_label"], item["first"]), (item["second_label"], item["second"])]
        if item.get("detail"):
            lines[1] = ("Windows said", item["detail"])

        for row, (caption, value) in enumerate(lines):
            y = card.top() + 38 + row * 20
            painter.setFont(label_font)
            painter.setPen(QColor(Theme.FAINT))
            painter.drawText(QRectF(name_left, y, 84, 18),
                             int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), caption)
            painter.setFont(value_font)
            painter.setPen(QColor(Theme.TEXT))
            painter.drawText(
                QRectF(value_left, y, value_width, 18),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                metrics.elidedText(value, Qt.TextElideMode.ElideMiddle, int(value_width)),
            )

        painter.restore()


class ProblemsDialog(RoundedDialog):
    """Every file and folder an undo left behind, grouped by file type."""

    def __init__(self, parent, session: dict):
        super().__init__(parent, f"Session {session['number']}  ·  {session['selected_folder']}", "warning", 780)
        problems = session["problems"]
        self._report = self._build_report(session)

        self.body.addWidget(make_label(problem_headline(problems), 19, QFont.Weight.Bold, Theme.TEXT))
        self.body.addWidget(make_label(
            "Each item shows the reason. Hover over a long path to see all of it.",
            13, color=Theme.MUTED,
        ))

        rows = []
        grouped: dict[str, list[dict]] = {}
        for item in problems["files"]:
            grouped.setdefault(item["category"], []).append(item)

        for category in sorted(grouped, key=lambda name: (-len(grouped[name]), name)):
            files = sorted(grouped[category], key=lambda item: item["name"].casefold())
            rows.append({"kind": "header", "title": f"{category}   ·   {plural(len(files), 'file')}"})
            for item in files:
                rows.append({
                    "kind": "file",
                    "name": item["name"],
                    "code": item["code"],
                    "detail": item["detail"],
                    "first_label": "Sorted copy",
                    "first": item["destination"],
                    "second_label": "Original spot",
                    "second": item["original"],
                    "tooltip": (
                        f"{problem_text(item['code'])[1]}\n\nSorted copy: {item['destination']}"
                        f"\nOriginal spot: {item['original']}"
                        + (f"\nWindows said: {item['detail']}" if item["detail"] else "")
                    ),
                })

        if problems["folders"]:
            rows.append({"kind": "header", "title": f"{ARCHIVE_FOLDER_NAME}   ·   {plural(len(problems['folders']), 'folder')}"})
            for item in problems["folders"]:
                rows.append({
                    "kind": "file",
                    "is_folder": True,
                    "name": item["name"],
                    "code": item["code"],
                    "detail": item.get("detail", ""),
                    "first_label": "Archives path" if item.get("cleanup") else "In Archives",
                    "first": item["archived"],
                    "second_label": "Folder root" if item.get("cleanup") else "Original spot",
                    "second": item["original"],
                    "tooltip": (
                        f"{problem_text(item['code'])[1]}\n\n"
                        + (f"Archives path: {item['archived']}\nFolder root: {item['original']}"
                           if item.get("cleanup") else
                           f"In Archives: {item['archived']}\nOriginal spot: {item['original']}")
                    ),
                })

        view, model = make_card_list(ProblemListDelegate)
        view.setAccessibleName("Undo problems and full paths")
        model.set_items(rows)
        view.setMinimumHeight(min(440, 60 + len(rows) * 70))
        view.setMaximumHeight(460)
        self.body.addWidget(view)

        buttons = QHBoxLayout()
        self.copy_button = make_button("Copy report", "Ghost", "list")
        self.copy_button.clicked.connect(self._copy_report)
        close = make_button("Close", "Primary")
        close.clicked.connect(self.accept)
        buttons.addWidget(self.copy_button)
        buttons.addStretch()
        buttons.addWidget(close)
        self.body.addSpacing(4)
        self.body.addLayout(buttons)

    @staticmethod
    def _build_report(session: dict) -> str:
        """Plain text version, handy to save or share."""
        problems = session["problems"]
        lines = [
            f"Sorting Machine: session {session['number']} - {session['selected_folder']}",
            session["selected_path"],
            problem_headline(problems),
            "",
        ]
        for item in problems["files"]:
            title, _, fix = problem_text(item["code"])
            lines.append(f"[{item['category']}] {item['name']}: {title}")
            lines.append(f"    Sorted copy:   {item['destination']}")
            lines.append(f"    Original spot: {item['original']}")
            if item["detail"]:
                lines.append(f"    Windows said:  {item['detail']}")
            lines.append(f"    What to do:    {fix}")
        for item in problems["folders"]:
            title, _, fix = problem_text(item["code"])
            lines.append(f"[{ARCHIVE_FOLDER_NAME}] {item['name']}: {title}")
            lines.append(f"    {'Archives path' if item.get('cleanup') else 'In Archives'}: {item['archived']}")
            lines.append(f"    {'Folder root' if item.get('cleanup') else 'Original spot'}: {item['original']}")
            if item.get("detail"):
                lines.append(f"    Error:         {item['detail']}")
            lines.append(f"    What to do:    {fix}")
        return "\n".join(lines)

    def report_text(self) -> str:
        return self._report

    def _copy_report(self) -> None:
        QApplication.clipboard().setText(self._report)
        self.copy_button.setText("Copied")
        QTimer.singleShot(1500, self.copy_button, lambda: self.copy_button.setText("Copy report"))


class ChipCloud(QWidget):
    """Chips that wrap onto as many lines as the width needs."""

    CHIP_HEIGHT = 26
    GAP = 8

    def __init__(
        self,
        chips: list[tuple[str, str]],
        tooltips: Optional[list[str]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self._chips = list(chips)
        self._tooltips = list(tooltips or [])
        self._font = make_font(12, QFont.Weight.DemiBold)
        self.setMouseTracking(bool(self._tooltips))

        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def _layout(self, width: float) -> tuple[list[QRectF], float]:
        metrics = QFontMetrics(self._font)
        rects = []
        x = 0.0
        y = 0.0

        for text, _ in self._chips:
            chip_width = metrics.horizontalAdvance(text) + 24
            if x > 0 and x + chip_width > width:
                x = 0.0
                y += self.CHIP_HEIGHT + self.GAP
            rects.append(QRectF(x, y, chip_width, self.CHIP_HEIGHT))
            x += chip_width + self.GAP

        return rects, (y + self.CHIP_HEIGHT) if self._chips else 0.0

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return int(math.ceil(self._layout(max(1, width))[1]))

    def sizeHint(self) -> QSize:
        return QSize(520, self.heightForWidth(520))

    def minimumSizeHint(self) -> QSize:
        return QSize(120, self.CHIP_HEIGHT)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # Keep the height in step with the width, even inside scroll areas.
        wanted = self.heightForWidth(self.width())
        if self.minimumHeight() != wanted:
            self.setMinimumHeight(wanted)

    def mouseMoveEvent(self, event) -> None:
        rects, _ = self._layout(self.width())
        point = event.position()
        for index, rect in enumerate(rects):
            if rect.contains(point) and index < len(self._tooltips) and self._tooltips[index]:
                QToolTip.showText(event.globalPosition().toPoint(), self._tooltips[index], self)
                return
        QToolTip.hideText()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self._font)
        rects, _ = self._layout(self.width())

        for (text, color), rect in zip(self._chips, rects):
            painter.setPen(Qt.PenStyle.NoPen)
            if color == Theme.TEXT:
                painter.setBrush(with_alpha(Theme.OVERLAY, 20))
            else:
                painter.setBrush(with_alpha(color, 36))
            painter.drawRoundedRect(rect, self.CHIP_HEIGHT / 2, self.CHIP_HEIGHT / 2)
            painter.setPen(QColor(Theme.TEXT) if color == Theme.TEXT else readable_ink(color))
            painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), text)

        painter.end()


class SessionCard(QFrame):
    """A collapsible card for one sorting session."""

    toggled = Signal(str, bool)
    undo_clicked = Signal(str)
    problems_clicked = Signal(str)

    def __init__(
        self,
        session: dict,
        mode: str,
        expanded: bool = False,
        undo_allowed: bool = True,
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("SessionCard")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.session = session
        self.mode = mode
        self.batch_id = session["batch_id"]

        self._expanded = False
        self._height_animation: Optional[QPropertyAnimation] = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 12, 12)
        layout.setSpacing(0)

        # ---------------------------------------------------------- one row
        self.header = QWidget()
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self.header)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)

        number = QLabel(str(session["number"]))
        number.setObjectName("NumberBadge")
        number.setFixedSize(32, 32)
        number.setAlignment(Qt.AlignmentFlag.AlignCenter)
        number.setFont(make_font(12.5, QFont.Weight.Bold))
        row.addWidget(number)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        name = make_label(session["selected_folder"], 15, QFont.Weight.Bold, Theme.TEXT)
        name.setToolTip(session["selected_path"])
        meta_text = friendly_date(session["session_date"])
        ago = relative_time(session["session_date"])
        if ago:
            meta_text += f"   ·   {ago}"
        meta = make_label(meta_text, 12, color=Theme.FAINT)
        titles.addWidget(name)
        titles.addWidget(meta)
        row.addLayout(titles, 1)

        problems = session.get("problems") if mode == "undo" else None

        if mode == "undo":
            status = session["undo_status"]
            status_pill = make_pill_label(status, undo_status_color(status))
            if problems:
                count = len(problems["files"]) + len(problems["folders"])
                status_pill.setToolTip(
                    f"{plural(count, 'item')} not put back. Open Details to see why."
                )
            row.addWidget(status_pill)
        else:
            row.addWidget(make_pill_label(plural(session["total_files"], "file"), Theme.ACCENT_SOFT))

        self.undo_button: Optional[QPushButton] = None
        if mode == "undo" and session_can_undo(session):
            cleanup_only = session["undo_status"].startswith("Restored with")
            self.undo_button = make_button(
                "Retry cleanup" if cleanup_only else "Undo", "AccentSmall", "undo", Theme.ACCENT_SOFT)
            self.undo_button.setToolTip(
                "Retry removing an empty app-owned Archives folder" if cleanup_only
                else "Put this session's files back where they came from")
            self.undo_button.clicked.connect(lambda: self.undo_clicked.emit(self.batch_id))
            self.undo_button.setEnabled(undo_allowed)
            row.addWidget(self.undo_button)

        self.details_button = QPushButton("Details")
        self.details_button.setObjectName("DetailsButton")
        self.details_button.setCheckable(True)
        self.details_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.details_button.setFont(make_font(12.5, QFont.Weight.DemiBold))
        self.details_button.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.details_button.setIconSize(QSize(16, 16))
        self.details_button.clicked.connect(lambda checked: self.set_expanded(checked))
        attach_motion(self.details_button, "soft", 12)
        row.addWidget(self.details_button)

        layout.addWidget(self.header)

        # ------------------------------------------------- expanded details
        self.details = QWidget()
        details = QVBoxLayout(self.details)
        details.setContentsMargins(44, 12, 6, 4)
        details.setSpacing(8)

        path = ElidedLabel(session["selected_path"])
        path.setFont(make_font(12.5))
        path.setStyleSheet(f"color: {Theme.MUTED};")
        details.addWidget(path)
        details.addWidget(make_label(session_summary(session, mode), 12.5, color=Theme.TEXT))
        details.addSpacing(2)
        details.addWidget(ChipCloud(session_chips(session, mode), session_chip_tooltips(session, mode)))

        self.problem_panel: Optional[ProblemPanel] = None
        if problems:
            details.addSpacing(6)
            self.problem_panel = ProblemPanel(problems)
            self.problem_panel.view_requested.connect(lambda: self.problems_clicked.emit(self.batch_id))
            details.addWidget(self.problem_panel)

        layout.addWidget(self.details)
        self.set_expanded(expanded, emit=False, animate=False)

        # The whole card glows on hover and ripples where it is clicked.
        attach_motion(self, "card", 16)

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool, emit: bool = True, animate: bool = True) -> None:
        self._expanded = expanded
        self.details_button.setChecked(expanded)
        self.details_button.setText("Hide" if expanded else "Details")
        self.details_button.setIcon(
            make_icon("chevron_up" if expanded else "chevron_down", Theme.MUTED, 16)
        )

        if animate and Motion.active() and self.isVisible():
            self._animate_details(expanded)
        else:
            if self._height_animation is not None:
                self._height_animation.stop()
            self.details.setMaximumHeight(QWIDGETSIZE_MAX)
            self.details.setGraphicsEffect(None)
            self.details.setVisible(expanded)

        if emit:
            self.toggled.emit(self.batch_id, expanded)

    def _animate_details(self, expanded: bool) -> None:
        """Open or close the details smoothly, with a gentle fade."""
        if self._height_animation is not None:
            self._height_animation.stop()

        width = max(100, self.width() - 28)

        if expanded:
            start = 0 if self.details.isHidden() else self.details.height()
            self.details.setMaximumHeight(start)
            self.details.show()
            target = self.details.heightForWidth(width)
            if target <= 0:
                target = self.details.sizeHint().height()
        else:
            start = self.details.height()
            target = 0

        effect = QGraphicsOpacityEffect(self.details)
        effect.setOpacity(0.0 if expanded else 1.0)
        self.details.setGraphicsEffect(effect)

        height = QPropertyAnimation(self.details, b"maximumHeight", self)
        height.setDuration(Motion.ms(300))
        height.setStartValue(start)
        height.setEndValue(target)
        height.setEasingCurve(QEasingCurve.Type.OutCubic)

        fade = QPropertyAnimation(effect, b"opacity", self.details)
        fade.setDuration(Motion.ms(260 if expanded else 180))
        fade.setStartValue(effect.opacity())
        fade.setEndValue(1.0 if expanded else 0.0)
        fade.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

        def settle() -> None:
            self.details.setGraphicsEffect(None)
            self.details.setMaximumHeight(QWIDGETSIZE_MAX)
            self.details.setVisible(self._expanded)

        height.finished.connect(settle)
        self._height_animation = height
        height.start()

    def set_undo_allowed(self, allowed: bool) -> None:
        if self.undo_button is not None:
            self.undo_button.setEnabled(allowed)

    def mouseReleaseEvent(self, event) -> None:
        # Clicking anywhere on the row (outside its buttons) toggles too.
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.header.geometry().contains(event.position().toPoint())
        ):
            self.set_expanded(not self.is_expanded())
        super().mouseReleaseEvent(event)


def make_card_list(delegate_factory) -> tuple[QListView, ItemListModel]:
    """Create a smooth-scrolling list view of painted cards."""
    view = QListView()
    model = ItemListModel(view)
    view.setModel(model)
    view.setItemDelegate(delegate_factory(view))
    view.setMouseTracking(True)
    view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    view.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    view.setResizeMode(QListView.ResizeMode.Adjust)
    view.setUniformItemSizes(False)
    view.viewport().setAutoFillBackground(False)
    view.verticalScrollBar().setSingleStep(24)
    enable_smooth_scroll(view)
    return view, model


# =============================================================================
# PAGES
# =============================================================================

class Backdrop(QWidget):
    """The window background: a deep gradient with a soft purple glow."""

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        rect = QRectF(self.rect())

        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        gradient.setColorAt(0, QColor(Theme.WINDOW_TOP))
        gradient.setColorAt(1, QColor(Theme.WINDOW_BOTTOM))
        painter.fillRect(rect, gradient)

        glow = QRadialGradient(QPointF(rect.width() * 0.8, 0), rect.width() * 0.55)
        glow.setColorAt(0, with_alpha(Theme.GLOW, Theme.GLOW_ALPHA))
        glow.setColorAt(1, with_alpha(Theme.GLOW, 0))
        painter.fillRect(rect, glow)
        painter.end()


def paint_nav_label(painter: QPainter, rect: QRectF, icon: str, title: str, ink: QColor, font: QFont) -> None:
    """A sidebar item's icon and name inside rect, in one colour."""
    icon_rect = QRectF(rect.left() + 15, rect.center().y() - 10, 20, 20)
    paint_icon(painter, icon, icon_rect, ink.name(QColor.NameFormat.HexArgb))

    text_left = icon_rect.right() + 14
    text_rect = QRectF(text_left, rect.top(), max(0.0, rect.right() - 15 - text_left), rect.height())
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.setFont(font)
    painter.setPen(ink)
    painter.drawText(
        text_rect,
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        QFontMetrics(font).elidedText(title, Qt.TextElideMode.ElideRight, int(text_rect.width())),
    )


class NavButton(QPushButton):
    """
    A sidebar item. It draws its own icon and name, always in the normal
    colour; where the selected pill lies over it, the pill draws them again
    in the selected colour, so the name reads clearly at every moment of
    the glide.
    """

    def __init__(self, title: str, icon: str, parent=None):
        # The text and icon size the button as before; paintEvent draws them.
        super().__init__(f"   {title}", parent)
        self.title = title
        self.icon_name = icon
        self.setObjectName("NavButton")
        self.setAccessibleName(title)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setIcon(make_icon(icon, Theme.SIDEBAR_TEXT, 20))
        self.setIconSize(QSize(20, 20))
        self._keyboard_focus = False

    def keyboard_focus(self) -> bool:
        """Focused with the Tab key, so a focus ring is shown."""
        return self._keyboard_focus and self.hasFocus()

    def normal_ink(self) -> QColor:
        ink = QColor(Theme.SIDEBAR_TEXT)
        ink.setAlphaF(0.82)
        return ink

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_nav_label(painter, QRectF(self.rect()), self.icon_name, self.title, self.normal_ink(), self.font())
        if self.keyboard_focus():
            ring = QColor(Theme.SIDEBAR_TEXT)
            ring.setAlphaF(0.55)
            painter.setPen(QPen(ring, 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 13, 13)
        painter.end()

    def _focus_changed(self) -> None:
        self.update()
        pill = getattr(self.parentWidget(), "indicator", None)
        if pill is not None:
            pill.update()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self._keyboard_focus = event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
        )
        self._focus_changed()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self._focus_changed()


class NavPill(QWidget):
    """
    The selected item's pill: one solid shape that glides between items.
    It sits above the items and draws, clipped to its own shape, the names
    it covers in the selected colour. Clicks pass straight through.
    """

    RADIUS = 14

    def __init__(self, sidebar: "Sidebar"):
        super().__init__(sidebar)
        self._sidebar = sidebar
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.RADIUS, self.RADIUS)
        painter.fillPath(shape, QColor(Theme.NAV_SELECTED_BG))
        painter.setPen(QPen(QColor(Theme.NAV_SELECTED_BORDER), 1))
        painter.drawPath(shape)

        painter.setClipPath(shape)
        ink = QColor(Theme.NAV_SELECTED_TEXT)
        here = QRectF(self.rect())
        for button in self._sidebar.buttons:
            area = QRectF(button.geometry()).translated(-self.x(), -self.y())
            if area.intersects(here):
                paint_nav_label(painter, area, button.icon_name, button.title, ink, button.font())

        current = self._sidebar.buttons[self._sidebar.current_index()]
        if current.keyboard_focus():
            ring = QColor(Theme.NAV_SELECTED_TEXT)
            ring.setAlphaF(0.55)
            painter.setClipping(False)
            painter.setPen(QPen(ring, 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), self.RADIUS - 2, self.RADIUS - 2)
        painter.end()


class Sidebar(QFrame):
    """Navigation on the left. Settings sits at the bottom, apart from the rest."""

    page_requested = Signal(int)

    # (title, icon, pinned to the bottom)
    PAGES = (
        ("Organize", "sparkle", False),
        ("Analysis", "chart", False),
        ("Activity", "clock", False),
        ("Undo History", "undo", False),
        ("Settings", "settings", True),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(240)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 24, 16, 20)
        layout.setSpacing(6)

        brand = QHBoxLayout()
        brand.setSpacing(12)
        brand.addWidget(LogoMark(38))

        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(make_label("Sorting Machine", 15.5, QFont.Weight.Bold, Theme.SIDEBAR_TEXT))
        names.addWidget(make_label("Offline file organizer", 11.5, color=css_rgba(Theme.SIDEBAR_TEXT, 0.62)))
        brand.addLayout(names)
        brand.addStretch()

        layout.addLayout(brand)
        layout.addSpacing(30)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: list[NavButton] = []
        stretch_added = False

        # The selected item's pill is one solid shape that glides between
        # items, so moving between sections feels connected.
        self.indicator = NavPill(self)
        self._current = 0
        self._indicator_animation = QPropertyAnimation(self.indicator, b"geometry", self)
        self._indicator_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        for index, (title, icon, pinned) in enumerate(self.PAGES):
            if pinned and not stretch_added:
                layout.addStretch()
                stretch_added = True

            button = NavButton(title, icon)
            button.clicked.connect(lambda _=False, page=index: self.page_requested.emit(page))
            attach_motion(button, "nav", 14)
            self.group.addButton(button, index)
            self.buttons.append(button)
            layout.addWidget(button)

        if not stretch_added:
            layout.addStretch()

        layout.addSpacing(8)
        layout.addWidget(make_label(f"Version {APP_VERSION}", 11.5, color=css_rgba(Theme.SIDEBAR_TEXT, 0.45)))
        self.buttons[0].setChecked(True)
        # Above the items, so it can draw the names it covers.
        self.indicator.raise_()

        # Hidden until the layout has put the buttons in their places; before
        # that a button still has Qt's default size and position.
        self.indicator.hide()
        self._indicator_animation.finished.connect(self._place_indicator)

    def current_index(self) -> int:
        return self._current

    def _laid_out(self) -> bool:
        """True once the layout has placed the buttons for the current size."""
        return self.layout().geometry() == self.contentsRect()

    def set_current(self, index: int, animate: bool = True) -> None:
        self.buttons[index].setChecked(True)
        self._current = index

        # Not laid out yet: _place_indicator() shows the pill once it is.
        if not self.indicator.isVisible() or not self._laid_out():
            return

        target = self.buttons[index].geometry()

        if animate and Motion.active() and self.isVisible():
            self._indicator_animation.stop()
            self._indicator_animation.setDuration(Motion.ms(360))
            self._indicator_animation.setStartValue(self.indicator.geometry())
            self._indicator_animation.setEndValue(target)
            self._indicator_animation.start()
        else:
            self._indicator_animation.stop()
            self.indicator.setGeometry(target)

    def _place_indicator(self) -> None:
        """Put the pill exactly on the current item, without moving it there."""
        if not self._laid_out():
            return
        if self._indicator_animation.state() == QAbstractAnimation.State.Running:
            return  # it is gliding; it settles in the right place when done
        self.indicator.setGeometry(self.buttons[self._current].geometry())
        self.indicator.show()

    def event(self, event) -> bool:
        handled = super().event(event)
        # Qt lets the layout handle these first, so the buttons have
        # already moved and the pill can follow at once.
        if event.type() in (QEvent.Type.LayoutRequest, QEvent.Type.Resize, QEvent.Type.Show):
            self._place_indicator()
        return handled


class DropZone(QWidget):
    """The DRAG & DROP area. It can also be clicked to browse."""

    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active = False
        self._hovered = False
        self.setFixedSize(440, 240)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._motion = attach_motion(self, "hero", 20)

    def set_active(self, active: bool) -> None:
        self._active = active
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)

        if self._active:
            painter.setBrush(with_alpha(Theme.ACCENT, 60))
            pen = QPen(QColor(Theme.ACCENT_SOFT), 2, Qt.PenStyle.DashLine)
            pen.setDashPattern([4, 4])
            painter.setPen(pen)
        else:
            hovered = self._hovered and self._motion is None
            painter.setBrush(with_alpha(Theme.HERO_INK, 34 if hovered else 22))
            painter.setPen(Qt.PenStyle.NoPen)

        painter.drawRoundedRect(rect, 20, 20)

        ink = Theme.HERO_INK
        paint_icon(painter, "drop", QRectF(rect.center().x() - 38, rect.top() + 34, 76, 76), ink, 1.5)

        painter.setPen(QColor(ink))
        painter.setFont(make_font(27, QFont.Weight.ExtraBold))
        painter.drawText(
            QRectF(rect.left(), rect.top() + 122, rect.width(), 40),
            int(Qt.AlignmentFlag.AlignCenter),
            "RELEASE TO SCAN" if self._active else "DRAG & DROP",
        )

        painter.setPen(with_alpha(ink, 150))
        painter.setFont(make_font(12.5))
        painter.drawText(
            QRectF(rect.left(), rect.top() + 166, rect.width(), 24),
            int(Qt.AlignmentFlag.AlignCenter),
            "a folder here, or click to browse",
        )
        painter.end()


class LandingPage(QWidget):
    """
    The start screen from the reference: a diagonal purple panel with the
    name, a large Choose Folder button, and a drag and drop area.
    """

    choose_requested = Signal()
    folder_dropped = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 48, 0)
        layout.addStretch(52)

        column = QVBoxLayout()
        column.setSpacing(18)
        column.addStretch()

        self.choose_button = QPushButton("CHOOSE FOLDER")
        self.choose_button.setObjectName("HeroButton")
        self.choose_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.choose_button.setFont(make_font(24, QFont.Weight.ExtraBold))
        self.choose_button.setFixedSize(440, 96)
        self.choose_button.clicked.connect(self.choose_requested.emit)
        attach_motion(self.choose_button, "fill", 18)

        self.or_label = make_label("OR", 15, QFont.Weight.DemiBold, Theme.HERO_INK, Qt.AlignmentFlag.AlignHCenter)

        self.drop_zone = DropZone()
        self.drop_zone.clicked.connect(self.choose_requested.emit)

        self.message = make_label("", 13, color=css_rgba(Theme.HERO_INK, 0.8), align=Qt.AlignmentFlag.AlignHCenter, wrap=True)
        self.message.setFixedWidth(440)
        self.message.setVisible(False)

        column.addWidget(self.choose_button, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addWidget(self.or_label)
        column.addWidget(self.drop_zone, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addWidget(self.message, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addStretch()

        layout.addLayout(column, 48)

        self.mode_toggle = add_mode_toggle(self, right=26, top=22)

    def show_message(self, text: str, color: Optional[str] = None) -> None:
        color = color or css_rgba(Theme.HERO_INK, 0.8)
        appearing = bool(text) and (self.message.isHidden() or self.message.text() != text)
        self.message.setText(text)
        self.message.setStyleSheet(f"color: {color}; background: transparent;")
        self.message.setVisible(bool(text))
        if appearing and self.isVisible():
            fade_in(self.message, 320)

    # ---------------------------------------------------------- drag and drop

    @staticmethod
    def _folder_from(event) -> Optional[str]:
        data = event.mimeData()
        if not data.hasUrls():
            return None
        for url in data.urls():
            if url.isLocalFile():
                path = Path(url.toLocalFile())
                if path.is_dir():
                    return str(path)
        return None

    def dragEnterEvent(self, event) -> None:
        if self._folder_from(event):
            event.acceptProposedAction()
            self.drop_zone.set_active(True)
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if self._folder_from(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self.drop_zone.set_active(False)

    def dropEvent(self, event) -> None:
        self.drop_zone.set_active(False)
        folder = self._folder_from(event)
        if folder:
            event.acceptProposedAction()
            self.folder_dropped.emit(folder)

    # ------------------------------------------------------------------ paint

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        rect = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(rect, 24, 24)
        painter.setClipPath(clip)
        painter.fillRect(rect, QColor(Theme.HERO_DARK))

        width = rect.width()
        height = rect.height()
        panel = QPolygonF([
            QPointF(0, 0),
            QPointF(width * 0.40, 0),
            QPointF(width * 0.24, height),
            QPointF(0, height),
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(Theme.HERO_PANEL))
        painter.drawPolygon(panel)

        # Wordmark inside the purple panel.
        area_width = width * 0.30
        size = max(30.0, min(54.0, width * 0.042))
        title_font = make_font(size, QFont.Weight.Bold)
        metrics = QFontMetrics(title_font)
        line_height = metrics.height()
        block_height = 64 + 18 + line_height * 2 + 30
        top = (height - block_height) / 2

        mark_size = 64
        mark = QRectF(area_width / 2 - mark_size / 2, top, mark_size, mark_size)
        painter.setBrush(QColor(Theme.HERO_WORDMARK))
        painter.drawRoundedRect(mark, 20, 20)
        painter.setBrush(QColor(Theme.HERO_PANEL))
        for index, bar in enumerate((34, 24, 14)):
            painter.drawRoundedRect(
                QRectF(mark.left() + 15, mark.top() + 17 + index * 11, bar, 7),
                3.5,
                3.5,
            )

        painter.setFont(title_font)
        painter.setPen(QColor(Theme.HERO_WORDMARK))
        text_top = top + mark_size + 18
        for index, word in enumerate(("Sorting", "Machine")):
            painter.drawText(
                QRectF(0, text_top + index * line_height, area_width, line_height),
                int(Qt.AlignmentFlag.AlignCenter),
                word,
            )

        painter.setFont(make_font(13))
        painter.setPen(with_alpha(Theme.HERO_WORDMARK, 170))
        painter.drawText(
            QRectF(0, text_top + 2 * line_height + 6, area_width, 22),
            int(Qt.AlignmentFlag.AlignCenter),
            "Organize any folder by file type",
        )
        painter.end()


class AnalysisPage(QWidget):
    """
    The Folder Analysis page, with its own button in the sidebar.

    After a scan it shows the plan: totals, charts, a category breakdown,
    and a card for every planned move. After sorting it stays open and
    switches to the result: only the files that were really moved, with
    their real destinations. Before any scan it shows a short empty state.
    """

    start_requested = Signal()
    change_requested = Signal()
    warnings_requested = Signal()
    activity_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._banner_action: Optional[str] = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.root_stack = QStackedWidget()
        outer.addWidget(self.root_stack)

        self.root_stack.addWidget(self._build_empty_state())

        content = QWidget()
        self.root_stack.addWidget(content)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(30, 22, 30, 22)
        layout.setSpacing(14)

        self.title = GradientLabel("", 32)
        self.subtitle = make_label("", 14, color=Theme.MUTED, align=Qt.AlignmentFlag.AlignHCenter)
        self.path_label = ElidedLabel("")
        self.path_label.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        self.path_label.setFont(make_font(12))
        self.path_label.setStyleSheet(f"color: {Theme.FAINT};")

        header = QVBoxLayout()
        header.setSpacing(2)
        # Room on both sides for the light/dark switch, keeping the title centred.
        header.setContentsMargins(92, 0, 92, 0)
        header.addWidget(self.title)
        header.addWidget(self.subtitle)
        header.addWidget(self.path_label)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.overview_tab = make_button("Overview", "Pill")
        self.files_tab = make_button("Files", "Pill")

        for index, tab in enumerate((self.overview_tab, self.files_tab)):
            tab.setCheckable(True)
            self.tab_group.addButton(tab, index)
            toolbar.addWidget(tab)

        self.overview_tab.setChecked(True)
        self.tab_group.idClicked.connect(self._show_tab)

        toolbar.addStretch()

        self.change_button = make_button("Choose another folder", "Ghost", "folder")
        self.change_button.clicked.connect(self.change_requested.emit)
        self.start_button = make_button("Start Sorting", "Primary", "sparkle", Theme.ON_ACCENT)
        self.start_button.clicked.connect(self.start_requested.emit)

        toolbar.addWidget(self.change_button)
        toolbar.addWidget(self.start_button)
        layout.addLayout(toolbar)

        # One banner for scan warnings, sorting results, and later undo.
        self.banner = QFrame()
        self.banner.setObjectName("Banner")
        banner_layout = QHBoxLayout(self.banner)
        banner_layout.setContentsMargins(14, 8, 10, 8)
        banner_layout.setSpacing(10)
        self.banner_icon = IconView("warning", Theme.WARNING, 18)
        banner_layout.addWidget(self.banner_icon)
        self.banner_text = make_label("", 12.5, color=Theme.TEXT, wrap=True)
        banner_layout.addWidget(self.banner_text, 1)
        self.banner_button = QPushButton("View details")
        self.banner_button.setObjectName("LinkButton")
        self.banner_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.banner_button.clicked.connect(self._banner_clicked)
        banner_layout.addWidget(self.banner_button)
        self.banner.setVisible(False)
        layout.addWidget(self.banner)

        self.stack = AnimatedStack(duration=280)
        self.stack.addWidget(self._build_overview())
        self._entrance_pending = False

        self.files_view, self.files_model = make_card_list(FileCardDelegate)
        self.files_view.setAccessibleName("Files and planned destinations")
        self.stack.addWidget(self.files_view)
        layout.addWidget(self.stack, 1)

        self.mode_toggle = add_mode_toggle(self, top=28)

    # ------------------------------------------------------------------ build

    def _build_empty_state(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addStretch()
        layout.addWidget(IconView("chart", Theme.FAINT, 46), 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(6)
        layout.addWidget(make_label("No folder analysed yet", 20, QFont.Weight.Bold, Theme.TEXT, Qt.AlignmentFlag.AlignHCenter))
        layout.addWidget(make_label(
            "Choose or drop a folder on the Organize page. Its analysis appears here,\n"
            "and stays here after sorting so you can see what was organized.",
            13.5, color=Theme.MUTED, align=Qt.AlignmentFlag.AlignHCenter,
        ))
        layout.addSpacing(10)
        button = make_button("Choose a folder", "Primary", "folder", Theme.ON_ACCENT)
        button.clicked.connect(self.change_requested.emit)
        layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
        return page

    def _build_overview(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 4, 8, 8)
        layout.setSpacing(16)

        stats = QHBoxLayout()
        stats.setSpacing(16)
        self.size_card = StatCard("Total Size")
        self.files_card = StatCard("Total Files")
        self.categories_card = StatCard("Categories")
        for card in (self.size_card, self.files_card, self.categories_card):
            stats.addWidget(card)
        layout.addLayout(stats)

        charts = QHBoxLayout()
        charts.setSpacing(16)

        bar_card, bar_layout = make_card()
        bar_layout.addWidget(make_label("Size by Category", 16, QFont.Weight.DemiBold))
        self.bar_chart = HorizontalBarChart()
        bar_layout.addWidget(self.bar_chart)
        bar_layout.addStretch()

        donut_card, donut_layout = make_card()
        donut_layout.addWidget(make_label("Files by Category", 16, QFont.Weight.DemiBold))
        self.donut_chart = DonutChart()
        donut_layout.addWidget(self.donut_chart)
        donut_layout.addStretch()

        charts.addWidget(bar_card, 1)
        charts.addWidget(donut_card, 1)
        layout.addLayout(charts)

        table_card, table_layout = make_card()
        table_layout.addWidget(make_label("Category Breakdown", 16, QFont.Weight.DemiBold))
        self.breakdown = BreakdownTable()
        table_layout.addWidget(self.breakdown)
        layout.addWidget(table_card)
        layout.addStretch()

        return make_scroll_area(content)

    # ---------------------------------------------------------------- helpers

    def _show_tab(self, index: int) -> None:
        self.stack.set_current(index)

    def current_tab(self) -> int:
        return self.stack.currentIndex()

    def set_tab(self, index: int) -> None:
        """Show Overview (0) or Files (1), with the matching pill selected."""
        (self.files_tab if index == 1 else self.overview_tab).setChecked(True)
        self.stack.setCurrentIndex(1 if index == 1 else 0)

    def play_entrance_if_pending(self) -> None:
        """Grow the charts and count the totals up, once the page is in view."""
        if not self._entrance_pending:
            return
        self._entrance_pending = False
        for delay, card in enumerate((self.size_card, self.files_card, self.categories_card)):
            card.play_entrance(delay * Motion.ms(90))
        self.bar_chart.play_entrance()
        QTimer.singleShot(Motion.ms(120), self.donut_chart, self.donut_chart.play_entrance)
        QTimer.singleShot(Motion.ms(220), self.breakdown, self.breakdown.play_entrance)

    def entrance_pending(self) -> bool:
        return self._entrance_pending

    def has_content(self) -> bool:
        return self.root_stack.currentIndex() == 1

    def _fill(self, folder: Path, items: list[dict], animate: bool = False) -> int:
        """Draw the totals, charts, table, and file cards. Returns categories."""
        stats = build_category_stats(items)

        CATEGORY_COLOR_CACHE.clear()
        for row in stats:
            CATEGORY_COLOR_CACHE[row["name"]] = row["color"]

        total_size = sum(row["size"] for row in stats)
        display = folder_display_name(folder)
        is_drive = not folder.name.strip()

        self.title.setText(f"{display} Analysis" if is_drive else f"{display} Folder Analysis")
        self.path_label.setText(str(folder))

        animate = animate and Motion.active()
        self._entrance_pending = animate

        self.size_card.set_value(format_size(total_size), animate)
        self.files_card.set_value(f"{len(items):,}", animate)
        self.categories_card.set_value(str(len(stats)), animate)

        # Both charts draw the same featured types, in the same order and
        # colours, with everything else grouped as Others.
        shown = chart_rows(stats)
        self.bar_chart.set_rows(shown, animate)
        self.donut_chart.set_rows(shown, animate)
        self.breakdown.set_rows(stats, animate)
        self.bar_chart.setAccessibleName("Size by Category")
        self.bar_chart.setAccessibleDescription(category_summary_text(shown))
        self.donut_chart.setAccessibleName("Files by Category")
        self.donut_chart.setAccessibleDescription(category_summary_text(shown))
        self.breakdown.setAccessibleName("Category breakdown")
        self.breakdown.setAccessibleDescription(category_summary_text(stats))

        cards = []
        for item in items:
            source = Path(item["source"])
            destination = item["destination"]
            category = item.get("category") or FileClassifier.get_destination_folder(source)
            cards.append({
                "name": source.name,
                "category": category,
                "size": item.get("size", 0),
                "from": str(source.parent),
                "to": destination,
                "tooltip": f"{source}\n→ {destination}",
            })
        self.files_model.set_items(cards)
        self.files_tab.setText(f"Files  {len(items):,}")

        self.overview_tab.setChecked(True)
        self.stack.setCurrentIndex(0)
        self.root_stack.setCurrentIndex(1)
        return len(stats)

    def _set_banner(self, tone: str, text: str, action: Optional[str] = None) -> None:
        """tone is warning, success, or error. action is warnings or activity."""
        if not text:
            self.banner.setVisible(False)
            return

        icon, color = {
            "success": ("check", Theme.SUCCESS),
            "error": ("error", Theme.DANGER),
        }.get(tone, ("warning", Theme.WARNING))

        self.banner.setProperty("tone", tone)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)

        self.banner_icon.set_icon(icon, color)
        self.banner_button.setStyleSheet(f"color: {color};")
        self.banner_text.setText(text)
        self._banner_action = action
        self.banner_button.setText({"warnings": "View details", "activity": "Open Activity"}.get(action, ""))
        self.banner_button.setVisible(action is not None)
        self.banner.setVisible(True)

    def _banner_clicked(self) -> None:
        if self._banner_action == "warnings":
            self.warnings_requested.emit()
        elif self._banner_action == "activity":
            self.activity_requested.emit()

    def _set_start_state(self, enabled: bool, text: str, icon: str) -> None:
        self.start_button.setEnabled(enabled)
        self.start_button.setText(text)
        self.start_button.setIcon(make_icon(icon, Theme.ON_ACCENT if enabled else Theme.FAINT, 18))

    # ---------------------------------------------------------------- states

    def load(self, folder: Path, file_plan: list[dict], errors: list[str], cancelled: bool) -> None:
        """Show the plan from a finished scan. Nothing has moved yet."""
        categories = self._fill(folder, file_plan, animate=True)
        count = len(file_plan)

        self.subtitle.setText(
            f"{count:,} file{'s' if count != 1 else ''} will be organized "
            f"into {categories} categor{'ies' if categories != 1 else 'y'}"
        )

        notes = []
        if cancelled:
            notes.append("The scan was cancelled, so this plan only covers the files found before stopping.")
        if errors:
            if len(errors) == 1:
                notes.append("1 item could not be read and will be left where it is.")
            else:
                notes.append(f"{len(errors):,} items could not be read and will be left where they are.")

        self._set_banner("warning", "  ".join(notes), "warnings" if errors else None)
        self._set_start_state(count > 0, "Start Sorting", "sparkle")

    def show_sorted(
        self,
        folder: Path,
        moved_items: list[dict],
        failed: int,
        archived: int,
        cancelled: bool,
    ) -> None:
        """Keep the page open after sorting and show what really moved."""
        moved = len(moved_items)

        if moved:
            categories = self._fill(folder, moved_items)
            self.subtitle.setText(
                f"{moved:,} file{'s' if moved != 1 else ''} organized "
                f"into {categories} categor{'ies' if categories != 1 else 'y'}"
            )
        else:
            self.subtitle.setText("No files were moved")

        parts = []
        if archived:
            parts.append(
                f"{archived} empty folder{'s' if archived != 1 else ''} moved into {ARCHIVE_FOLDER_NAME}"
            )

        if cancelled:
            tone = "warning"
            parts.insert(0, f"Sorting was cancelled after {moved:,} file{'s' if moved != 1 else ''}. "
                            "The rest were left where they were.")
        elif failed:
            tone = "warning"
            parts.insert(0, f"Sorted with problems: {failed:,} file{'s' if failed != 1 else ''} could not be moved.")
        else:
            tone = "success"
            parts.insert(0, "Sorting complete")

        self._set_banner(tone, "   •   ".join(parts), "activity")
        self._set_start_state(False, "Sorted", "check")

    def show_sort_error(self, message: str) -> None:
        """A sort stopped with an error. Ask for a fresh scan first."""
        self._set_banner(
            "error",
            f"Sorting stopped with an error: {message}  Scan the folder again before sorting.",
            "activity",
        )
        self._set_start_state(False, "Start Sorting", "sparkle")

    def mark_undone(self, complete: bool) -> None:
        """The session on this page was undone from Undo History."""
        if complete:
            text = "This sorting session has been undone. Its files are back in their original folders."
        else:
            text = "This sorting session has been partly undone. See Undo History for details."
        self._set_banner("warning", text, None)
        self._set_start_state(False, "Undone", "undo")


class HistoryPage(QWidget):
    """
    Activity (every sorting session) or Undo History (the same sessions
    with their undo status and an Undo button each). Sessions run oldest
    first, as before. Pills at the top filter the sessions by folder.
    """

    refresh_requested = Signal()
    undo_requested = Signal(str)
    problems_requested = Signal(str)

    def __init__(self, mode: str, parent=None):
        super().__init__(parent)
        self.mode = mode
        self._sessions: list[dict] = []
        self._filter_path: Optional[str] = None
        self._expanded: set[str] = set()
        self._undo_allowed = True
        self._loaded_once = False
        self._pending_scroll: Optional[int] = None
        self.cards: dict[str, SessionCard] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 22, 30, 22)
        layout.setSpacing(14)

        if mode == "undo":
            title = "Undo History"
            subtitle = "Pick any sorting session and put its files back"
        else:
            title = "Activity"
            subtitle = "Every sorting session, oldest first"

        layout.addWidget(make_label(title, 28, QFont.Weight.Bold, Theme.TEXT, Qt.AlignmentFlag.AlignHCenter))
        layout.addWidget(make_label(subtitle, 13.5, color=Theme.MUTED, align=Qt.AlignmentFlag.AlignHCenter))
        layout.addSpacing(6)

        panel = QFrame()
        panel.setObjectName("GlassPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(20, 18, 14, 14)
        panel_layout.setSpacing(14)

        controls = QHBoxLayout()
        controls.setSpacing(10)

        self.pill_strip = QWidget()
        self.pill_layout = QHBoxLayout(self.pill_strip)
        self.pill_layout.setContentsMargins(0, 0, 0, 0)
        self.pill_layout.setSpacing(10)
        self.pill_group = QButtonGroup(self)
        self.pill_group.setExclusive(True)
        self.pill_scroll = HorizontalScrollArea(self.pill_strip)
        self.pill_scroll.setFixedHeight(44)
        controls.addWidget(self.pill_scroll, 1)

        self.refresh_button = make_button("Refresh", "Ghost", "refresh")
        self.refresh_button.clicked.connect(self.refresh_requested.emit)
        controls.addWidget(self.refresh_button)
        panel_layout.addLayout(controls)

        self.list_stack = QStackedWidget()

        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 8, 0)
        self.cards_layout.setSpacing(10)
        self.cards_layout.addStretch(1)
        self.cards_scroll = make_scroll_area(self.cards_container)
        self.list_stack.addWidget(self.cards_scroll)

        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.addStretch()
        empty_icon = IconView("clock" if mode != "undo" else "undo", Theme.FAINT, 40)
        empty_layout.addWidget(empty_icon, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addWidget(make_label("No sorting sessions yet", 16, QFont.Weight.DemiBold, Theme.MUTED, Qt.AlignmentFlag.AlignHCenter))
        empty_layout.addWidget(make_label("Sessions appear here after you sort a folder.", 13, color=Theme.FAINT, align=Qt.AlignmentFlag.AlignHCenter))
        empty_layout.addStretch()
        self.list_stack.addWidget(empty)

        panel_layout.addWidget(self.list_stack, 1)
        layout.addWidget(panel, 1)

        self.mode_toggle = add_mode_toggle(self, top=24)

    # ---------------------------------------------------------------- state

    def set_refreshing(self, refreshing: bool) -> None:
        self.refresh_button.setEnabled(not refreshing)
        self.refresh_button.setText("Refreshing..." if refreshing else "Refresh")

    def view_state(self) -> dict:
        """What the reader is looking at: filter, open cards, scroll position."""
        return {
            "filter": self._filter_path,
            "expanded": set(self._expanded),
            "scroll": self.cards_scroll.verticalScrollBar().value() if self._loaded_once else None,
        }

    def restore_view_state(self, state: dict) -> None:
        """Bring back a view_state() before the next set_sessions() call."""
        self._filter_path = state.get("filter")
        self._expanded = set(state.get("expanded", ()))
        self._pending_scroll = state.get("scroll")

    def set_undo_enabled(self, enabled: bool) -> None:
        """Enable or disable every card's Undo button, for example while busy."""
        self._undo_allowed = enabled
        for card in self.cards.values():
            card.set_undo_allowed(enabled)

    def set_sessions(self, sessions: list[dict]) -> None:
        self._sessions = sessions

        known_paths = {session["selected_path"] for session in sessions}
        if self._filter_path not in known_paths:
            self._filter_path = None

        known_batches = {session["batch_id"] for session in sessions}
        self._expanded &= known_batches

        self._rebuild_pills()
        keep = self._loaded_once
        crossfade(self.list_stack, lambda: self._apply_filter(keep_position=keep))
        self._loaded_once = True

    # ---------------------------------------------------------------- pills

    def _rebuild_pills(self) -> None:
        for button in self.pill_group.buttons():
            self.pill_group.removeButton(button)
            button.deleteLater()

        while self.pill_layout.count():
            item = self.pill_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

        folders: dict[str, str] = {}
        for session in self._sessions:
            folders.setdefault(session["selected_path"], session["selected_folder"])

        entries = [(None, "All", "")] + [(path, name, path) for path, name in folders.items()]

        for path, name, tooltip in entries:
            pill = make_button(name, "Pill")
            pill.setCheckable(True)
            pill.setToolTip(tooltip)
            pill.setChecked(path == self._filter_path)
            pill.clicked.connect(lambda _=False, chosen=path: self._choose_filter(chosen))
            self.pill_group.addButton(pill)
            self.pill_layout.addWidget(pill)

        self.pill_layout.addStretch()

    def _choose_filter(self, path: Optional[str]) -> None:
        self._filter_path = path
        crossfade(self.list_stack, lambda: self._apply_filter(keep_position=False))

    # ---------------------------------------------------------------- cards

    def _card_toggled(self, batch_id: str, expanded: bool) -> None:
        if expanded:
            self._expanded.add(batch_id)
        else:
            self._expanded.discard(batch_id)

    def _apply_filter(self, keep_position: bool) -> None:
        bar = self.cards_scroll.verticalScrollBar()
        previous = bar.value()
        was_at_bottom = previous >= bar.maximum() - 4

        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.cards = {}

        visible = [
            session for session in self._sessions
            if self._filter_path is None or session["selected_path"] == self._filter_path
        ]

        for session in visible:
            card = SessionCard(
                session,
                self.mode,
                expanded=session["batch_id"] in self._expanded,
                undo_allowed=self._undo_allowed,
            )
            card.toggled.connect(self._card_toggled)
            card.undo_clicked.connect(self.undo_requested.emit)
            card.problems_clicked.connect(self.problems_requested.emit)
            self.cards_layout.addWidget(card)
            self.cards[session["batch_id"]] = card

        self.cards_layout.addStretch(1)
        self.list_stack.setCurrentIndex(0 if visible else 1)

        # Oldest first, so the newest session sits at the bottom. A fresh
        # view starts there. A refresh, or a theme change, keeps the reader
        # where they were.
        if self._pending_scroll is not None:
            target = self._pending_scroll
            self._pending_scroll = None
            QTimer.singleShot(30, bar, lambda: bar.setValue(target))
        elif keep_position and not was_at_bottom:
            QTimer.singleShot(0, bar, lambda: bar.setValue(previous))
        else:
            QTimer.singleShot(0, bar, lambda: bar.setValue(bar.maximum()))


# =============================================================================
# SETTINGS
# =============================================================================

def paint_theme_preview(painter: QPainter, rect: QRectF, values: dict) -> None:
    """
    A small picture of Sorting Machine in a theme: the sidebar with a
    selected item, a title, a card with text and a progress bar, and a
    button. It is drawn from the theme's own colours, not the current ones.
    """
    def color(token: str) -> QColor:
        return QColor(values[token])

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    clip = QPainterPath()
    clip.addRoundedRect(rect, 12, 12)
    painter.setClipPath(clip)

    background = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    background.setColorAt(0, color("WINDOW_TOP"))
    background.setColorAt(1, color("WINDOW_BOTTOM"))
    painter.fillRect(rect, background)

    glow = QRadialGradient(QPointF(rect.right() - rect.width() * 0.15, rect.top()), rect.width() * 0.6)
    glow.setColorAt(0, with_alpha(values["GLOW"], values["GLOW_ALPHA"]))
    glow.setColorAt(1, with_alpha(values["GLOW"], 0))
    painter.fillRect(rect, glow)

    painter.setPen(Qt.PenStyle.NoPen)
    unit = rect.height() / 100.0

    # Sidebar.
    sidebar = QRectF(rect.left() + 6 * unit, rect.top() + 6 * unit, rect.width() * 0.27, rect.height() - 12 * unit)
    side = QLinearGradient(sidebar.topLeft(), sidebar.bottomLeft())
    side.setColorAt(0, color("SIDEBAR_TOP"))
    side.setColorAt(1, color("SIDEBAR_BOTTOM"))
    painter.setBrush(side)
    painter.drawRoundedRect(sidebar, 7 * unit, 7 * unit)

    nav_left = sidebar.left() + 5 * unit
    nav_width = sidebar.width() - 10 * unit
    for row in range(4):
        y = sidebar.top() + 16 * unit + row * 15 * unit
        if row == 0:
            painter.setBrush(color("NAV_SELECTED_BG"))
            painter.drawRoundedRect(QRectF(nav_left - 2 * unit, y - 4 * unit, nav_width + 4 * unit, 12 * unit), 5 * unit, 5 * unit)
            ink = color("NAV_SELECTED_TEXT")
        else:
            ink = with_alpha(values["SIDEBAR_TEXT"], 150)
        painter.setBrush(ink)
        painter.drawRoundedRect(QRectF(nav_left, y, nav_width * (0.8 if row % 2 == 0 else 0.62), 4 * unit), 2 * unit, 2 * unit)

    # Page title, as a gradient bar.
    content_left = sidebar.right() + 8 * unit
    content_width = rect.right() - 7 * unit - content_left
    title = QRectF(content_left + content_width * 0.2, rect.top() + 11 * unit, content_width * 0.6, 7 * unit)
    title_gradient = QLinearGradient(title.topLeft(), title.topRight())
    title_gradient.setColorAt(0, color("TITLE_START"))
    title_gradient.setColorAt(1, color("TITLE_END"))
    painter.setBrush(title_gradient)
    painter.drawRoundedRect(title, 3.5 * unit, 3.5 * unit)

    painter.setBrush(with_alpha(values["MUTED"], 200))
    painter.drawRoundedRect(QRectF(content_left + content_width * 0.32, rect.top() + 22 * unit, content_width * 0.36, 3.5 * unit), 1.75 * unit, 1.75 * unit)

    # A card with two lines of text and a progress bar.
    card = QRectF(content_left, rect.top() + 32 * unit, content_width, 42 * unit)
    painter.setBrush(color("SURFACE"))
    painter.setPen(QPen(color("BORDER"), 1))
    painter.drawRoundedRect(card, 7 * unit, 7 * unit)
    painter.setPen(Qt.PenStyle.NoPen)

    inner = card.adjusted(7 * unit, 7 * unit, -7 * unit, -7 * unit)
    painter.setBrush(color("TEXT"))
    painter.drawRoundedRect(QRectF(inner.left(), inner.top(), inner.width() * 0.55, 4.5 * unit), 2.25 * unit, 2.25 * unit)
    painter.setBrush(color("MUTED"))
    painter.drawRoundedRect(QRectF(inner.left(), inner.top() + 9 * unit, inner.width() * 0.38, 3.5 * unit), 1.75 * unit, 1.75 * unit)

    track = QRectF(inner.left(), inner.bottom() - 6 * unit, inner.width(), 5 * unit)
    painter.setBrush(color("TRACK"))
    painter.drawRoundedRect(track, 2.5 * unit, 2.5 * unit)
    fill = QRectF(track.left(), track.top(), track.width() * 0.62, track.height())
    fill_gradient = QLinearGradient(fill.topLeft(), fill.topRight())
    fill_gradient.setColorAt(0, color("ACCENT"))
    fill_gradient.setColorAt(1, color("ACCENT_END"))
    painter.setBrush(fill_gradient)
    painter.drawRoundedRect(fill, 2.5 * unit, 2.5 * unit)

    # Three chart dots and a primary button.
    for index in range(3):
        painter.setBrush(QColor(values["CHART_COLORS"][index]))
        painter.drawEllipse(QRectF(content_left + index * 9 * unit, rect.bottom() - 17 * unit, 6 * unit, 6 * unit))

    button = QRectF(rect.right() - 7 * unit - content_width * 0.42, rect.bottom() - 20 * unit, content_width * 0.42, 11 * unit)
    button_gradient = QLinearGradient(button.topLeft(), button.topRight())
    button_gradient.setColorAt(0, color("ACCENT"))
    button_gradient.setColorAt(1, color("ACCENT_END"))
    painter.setBrush(button_gradient)
    painter.drawRoundedRect(button, 5.5 * unit, 5.5 * unit)
    painter.setBrush(color("ON_ACCENT"))
    painter.drawRoundedRect(button.adjusted(button.width() * 0.25, 4 * unit, -button.width() * 0.25, -4 * unit), 1.5 * unit, 1.5 * unit)

    painter.restore()


class ThemeCard(QAbstractButton):
    """A clickable card with a live preview, the theme's name, and its colours."""

    PREVIEW_HEIGHT = 112

    def __init__(self, choice: str, title: str, subtitle: str, swatches: list[str], show_codes: bool, parent=None):
        super().__init__(parent)
        self.choice = choice
        self.title = title
        self.subtitle = subtitle
        self.swatches = swatches
        self.show_codes = show_codes
        self._hovered = False

        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumWidth(160)
        self.setFixedHeight(self.PREVIEW_HEIGHT + 122)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip(f"{title}: {subtitle}")
        self.setAccessibleName(f"{title} theme")
        self._motion = attach_motion(self, "card", 16)

    def set_subtitle(self, text: str) -> None:
        self.subtitle = text
        self.setToolTip(f"{self.title}: {text}")
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(230, self.height())

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        card = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        selected = self.isChecked()

        painter.setPen(Qt.PenStyle.NoPen)
        hovered = self._hovered and self._motion is None
        painter.setBrush(with_alpha(Theme.OVERLAY, 16 if hovered else 9))
        painter.drawRoundedRect(card, 16, 16)

        if selected:
            painter.setPen(QPen(QColor(Theme.ACCENT_SOFT), 2.5))
        elif self.hasFocus():
            painter.setPen(QPen(with_alpha(Theme.ACCENT_SOFT, 150), 1.5, Qt.PenStyle.DashLine))
        else:
            painter.setPen(QPen(with_alpha(Theme.OVERLAY, 30), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(card, 16, 16)

        preview = QRectF(card.left() + 10, card.top() + 10, card.width() - 20, self.PREVIEW_HEIGHT)

        if self.choice == "device":
            # Half Dark, half Light, split on a diagonal.
            left = QPainterPath()
            left.addPolygon(QPolygonF([
                preview.topLeft(),
                QPointF(preview.left() + preview.width() * 0.62, preview.top()),
                QPointF(preview.left() + preview.width() * 0.38, preview.bottom()),
                preview.bottomLeft(),
            ]))
            painter.save()
            painter.setClipPath(left)
            paint_theme_preview(painter, preview, THEMES["dark"])
            painter.restore()

            right = QPainterPath()
            right.addRect(preview)
            right = right.subtracted(left)
            painter.save()
            painter.setClipPath(right)
            paint_theme_preview(painter, preview, THEMES["light"])
            painter.restore()
        else:
            paint_theme_preview(painter, preview, THEMES[self.choice])

        if selected:
            badge = QRectF(preview.right() - 30, preview.top() + 8, 22, 22)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(Theme.ACCENT))
            painter.drawEllipse(badge)
            paint_icon(painter, "check", badge.adjusted(4, 4, -4, -4), Theme.ON_ACCENT, 2.6)

        text_left = card.left() + 14
        text_width = card.width() - 28
        y = preview.bottom() + 12

        title_font = make_font(14.5, QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.setPen(QColor(Theme.TEXT))
        painter.drawText(
            QRectF(text_left, y, text_width, 22),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            QFontMetrics(title_font).elidedText(self.title, Qt.TextElideMode.ElideRight, int(text_width)),
        )

        subtitle_font = make_font(12)
        painter.setFont(subtitle_font)
        painter.setPen(QColor(Theme.MUTED))
        painter.drawText(
            QRectF(text_left, y + 22, text_width, 20),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            QFontMetrics(subtitle_font).elidedText(self.subtitle, Qt.TextElideMode.ElideRight, int(text_width)),
        )

        # Colour swatches, and the palette's hex codes on their own line.
        swatch_y = y + 48
        x = text_left

        for hex_code in self.swatches:
            painter.setPen(QPen(with_alpha(Theme.OVERLAY, 70), 1))
            painter.setBrush(QColor(hex_code))
            painter.drawEllipse(QRectF(x, swatch_y, 15, 15))
            x += 21

        if self.show_codes:
            code_font = make_font(11, QFont.Weight.DemiBold)
            codes = "  \u00b7  ".join(code.upper() for code in self.swatches)
            painter.setFont(code_font)
            painter.setPen(QColor(Theme.FAINT))
            painter.drawText(
                QRectF(text_left, swatch_y + 20, text_width, 18),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                QFontMetrics(code_font).elidedText(codes, Qt.TextElideMode.ElideRight, int(text_width)),
            )

        painter.end()


class SettingsPage(QWidget):
    """Settings: the theme and the motion."""

    theme_chosen = Signal(str)
    motion_chosen = Signal(str, str)
    reduced_chosen = Signal(str)

    MOTION_STYLES = (
        ("slide", "Slide", "Pages slide across, solid, like turning a page. Buttons glow and ripple when clicked."),
        ("fade", "Fade", "Pages dissolve softly into each other. Buttons glow and ripple when clicked."),
    )
    MOTION_SPEEDS = (("relaxed", "Relaxed"), ("normal", "Normal"), ("quick", "Quick"))

    STANDARD = ("device", "dark", "light")
    PALETTES = ("modern_vintage", "burgundy_retro", "retro_midnight", "vintage_olive")

    def __init__(
        self,
        current_choice: str,
        device_key: str,
        motion_style: str = "slide",
        motion_speed: str = "normal",
        reduced_choice: str = "system",
        parent=None,
    ):
        super().__init__(parent)
        self.cards: dict[str, ThemeCard] = {}
        self._motion_style = motion_style
        self._motion_speed = motion_speed
        self._reduced_choice = reduced_choice

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 22, 30, 22)
        layout.setSpacing(14)

        layout.addWidget(make_label("Settings", 28, QFont.Weight.Bold, Theme.TEXT, Qt.AlignmentFlag.AlignHCenter))
        layout.addWidget(make_label("Make Sorting Machine yours", 13.5, color=Theme.MUTED, align=Qt.AlignmentFlag.AlignHCenter))
        layout.addSpacing(6)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 8, 8)
        content_layout.setSpacing(16)

        card, card_layout = make_card()
        card_layout.setContentsMargins(24, 20, 24, 24)
        card_layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(12)
        header.addWidget(IconBadge("palette", Theme.ACCENT_SOFT, 40), 0, Qt.AlignmentFlag.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(make_label("Theme", 18, QFont.Weight.Bold, Theme.TEXT))
        titles.addWidget(make_label(
            "Choose how Sorting Machine looks. It changes straight away and is remembered next time.",
            13, color=Theme.MUTED, wrap=True,
        ))
        header.addLayout(titles, 1)
        card_layout.addLayout(header)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)

        for section, choices in (("STANDARD", self.STANDARD), ("COLOR PALETTES", self.PALETTES)):
            card_layout.addSpacing(4)
            card_layout.addWidget(make_label(section, 11, QFont.Weight.Bold, Theme.FAINT))
            grid = QGridLayout()
            grid.setHorizontalSpacing(14)
            grid.setVerticalSpacing(14)
            for column in range(4):
                grid.setColumnStretch(column, 1)

            for column, choice in enumerate(choices):
                theme_card = self._make_card(choice, device_key)
                theme_card.setChecked(choice == current_choice)
                grid.addWidget(theme_card, 0, column)

            card_layout.addLayout(grid)

        card_layout.addSpacing(2)
        card_layout.addWidget(make_label(
            f"Saved in {SETTINGS_PATH.name}, next to main.py. Delete that file to go back to the default.",
            12, color=Theme.FAINT, wrap=True,
        ))

        content_layout.addWidget(card)
        content_layout.addWidget(self._build_motion_card())
        content_layout.addStretch()
        layout.addWidget(make_scroll_area(content), 1)

    def _build_motion_card(self) -> QFrame:
        card, layout = make_card()
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(12)
        header.addWidget(IconBadge("sparkle", Theme.ACCENT_SOFT, 40), 0, Qt.AlignmentFlag.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(make_label("Motion", 18, QFont.Weight.Bold, Theme.TEXT))
        titles.addWidget(make_label(
            "How screens move when you click. Changes straight away and is remembered next time.",
            13, color=Theme.MUTED, wrap=True,
        ))
        header.addLayout(titles, 1)
        layout.addLayout(header)

        self.style_buttons: dict[str, QPushButton] = {}
        self.speed_buttons: dict[str, QPushButton] = {}
        self._style_group = QButtonGroup(self)
        self._speed_group = QButtonGroup(self)

        for caption, options, group, store, chosen in (
            ("STYLE", [(key, title) for key, title, _ in self.MOTION_STYLES], self._style_group, self.style_buttons, self._motion_style),
            ("SPEED", list(self.MOTION_SPEEDS), self._speed_group, self.speed_buttons, self._motion_speed),
        ):
            layout.addSpacing(2)
            layout.addWidget(make_label(caption, 11, QFont.Weight.Bold, Theme.FAINT))
            row = QHBoxLayout()
            row.setSpacing(10)
            for key, title in options:
                pill = make_button(title, "Pill")
                pill.setCheckable(True)
                pill.setChecked(key == chosen)
                pill.setMinimumWidth(104)
                group.addButton(pill)
                store[key] = pill
                row.addWidget(pill)
            row.addStretch()
            layout.addLayout(row)

            if caption == "STYLE":
                self.style_note = make_label("", 12.5, color=Theme.MUTED, wrap=True)
                layout.addWidget(self.style_note)

        for key, button in self.style_buttons.items():
            button.clicked.connect(lambda _=False, chosen=key: self._choose_motion(chosen, self._motion_speed))
        for key, button in self.speed_buttons.items():
            button.clicked.connect(lambda _=False, chosen=key: self._choose_motion(self._motion_style, chosen))

        layout.addWidget(make_label("ANIMATION", 11, QFont.Weight.Bold, Theme.FAINT))
        reduced_row = QHBoxLayout()
        reduced_row.setSpacing(10)
        self.reduced_buttons: dict[str, QPushButton] = {}
        reduced_group = QButtonGroup(self)
        reduced_group.setExclusive(True)
        for key, title in (("system", "Follow Windows"), ("reduced", "Reduce motion"), ("full", "Full motion")):
            button = make_button(title, "Pill")
            button.setCheckable(True)
            button.setChecked(key == self._reduced_choice)
            button.clicked.connect(lambda _=False, chosen=key: self.reduced_chosen.emit(chosen))
            reduced_group.addButton(button)
            self.reduced_buttons[key] = button
            reduced_row.addWidget(button)
        reduced_row.addStretch()
        layout.addLayout(reduced_row)

        if windows_prefers_reduced_motion():
            layout.addWidget(make_label(
                "Windows animation effects are turned off, so decorative motion stays reduced "
                "even if Full motion is selected here.",
                12, color=Theme.FAINT, wrap=True,
            ))

        self._refresh_motion_note()
        return card

    def _refresh_motion_note(self) -> None:
        note = next(text for key, _, text in self.MOTION_STYLES if key == self._motion_style)
        self.style_note.setText(note)

    def _choose_motion(self, style: str, speed: str) -> None:
        if (style, speed) == (self._motion_style, self._motion_speed):
            return
        self._motion_style = style
        self._motion_speed = speed
        self._refresh_motion_note()
        self.motion_chosen.emit(style, speed)

    def _make_card(self, choice: str, device_key: str) -> ThemeCard:
        if choice == "device":
            card = ThemeCard(
                "device",
                "Device theme",
                f"Follows Windows · now {THEMES[device_key]['name']}",
                [THEMES["dark"]["WINDOW_TOP"], THEMES["light"]["WINDOW_TOP"], THEMES["dark"]["ACCENT"]],
                False,
            )
        else:
            values = THEMES[choice]
            card = ThemeCard(choice, values["name"], values["description"], values["swatches"], choice in self.PALETTES)

        card.clicked.connect(lambda _=False, chosen=choice: self.theme_chosen.emit(chosen))
        self.group.addButton(card)
        self.cards[choice] = card
        return card

    def set_current(self, choice: str, device_key: str) -> None:
        if choice in self.cards:
            self.cards[choice].setChecked(True)
        self.cards["device"].set_subtitle(f"Follows Windows · now {THEMES[device_key]['name']}")


# =============================================================================
# MAIN WINDOW
# =============================================================================

class SortingMachine(QMainWindow):
    """
    Main application window.

    The window owns the database connection and every background worker.
    Workers report through Qt signals only, and every slot here runs in
    the GUI thread, so no widget is ever touched from a worker thread.
    """

    PAGE_ORGANIZE = 0
    PAGE_ANALYSIS = 1
    PAGE_ACTIVITY = 2
    PAGE_UNDO = 3
    PAGE_SETTINGS = 4

    def __init__(self, settings: Optional[dict] = None):
        super().__init__()

        # The saved theme is applied before any widget is built.
        self.settings = settings if settings is not None else load_settings()
        self.theme_choice = theme_choice_from(self.settings)
        # Motion first: the stylesheet depends on whether motion is on.
        Motion.configure(*motion_choice_from(self.settings), reduced_choice_from(self.settings))
        activate_theme(self.theme_choice)
        self._theme_pending = False

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1340, 860)
        self.setMinimumSize(1100, 720)

        self.database = DatabaseManager()

        self.selected_folder: Optional[Path] = None
        self.file_plan: list[dict] = []
        self.scan_errors: list[str] = []
        self.scan_cancelled = False

        self.worker: Optional[QThread] = None
        self.operation: Optional[str] = None
        self.reverse_worker: Optional[ReverseSortWorker] = None
        self.history_worker: Optional[HistoryRefreshWorker] = None

        self.op_dialog: Optional[OperationDialog] = None
        self.history_dialog: Optional[OperationDialog] = None

        self.sessions: list[dict] = []
        self.latest_undoable_batch: Optional[str] = None

        # The sorting batch shown on the Analysis page, and the batch an
        # undo is reversing, so the page can say when it has been undone.
        self.analysis_batch_id: Optional[str] = None
        self._undo_batch_id: Optional[str] = None
        self._undo_problem_counts: dict[str, int] = {}

        self._sort_prefix_sizes: list[int] = [0]
        self._sort_total_bytes = 0

        # Every call that changes the Analysis page, so the page can be
        # drawn again, unchanged, after a theme switch.
        self._analysis_log: list[tuple[str, tuple, dict]] = []
        self._history_loaded = False

        self._build_ui()
        apply_windows_dark_title_bar(self, Theme.IS_DARK)

        # Device theme follows Windows while the app is open.
        try:
            QGuiApplication.styleHints().colorSchemeChanged.connect(self._device_scheme_changed)
        except (AttributeError, RuntimeError):
            pass

        self.refresh_history()

    # -------------------------------------------------------------------------
    # BUILD INTERFACE
    # -------------------------------------------------------------------------

    def _build_ui(self) -> None:
        backdrop = Backdrop()
        self.setCentralWidget(backdrop)

        root = QHBoxLayout(backdrop)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(14)

        self.sidebar = Sidebar()
        root.addWidget(self.sidebar)

        self.pages = AnimatedStack()
        root.addWidget(self.pages, 1)

        self.landing = LandingPage()
        self.analysis = AnalysisPage()
        self.history_page = HistoryPage("sorted")
        self.undo_page = HistoryPage("undo")

        # Same order as the sidebar buttons.
        self.pages.addWidget(self.landing)
        self.pages.addWidget(self.analysis)
        self.pages.addWidget(self.history_page)
        self.pages.addWidget(self.undo_page)

        self.settings_page = SettingsPage(
            self.theme_choice,
            detect_device_scheme(),
            Motion.STYLE,
            Motion.SPEED_NAME,
            Motion.REDUCED_CHOICE,
        )
        self.pages.addWidget(self.settings_page)
        self.settings_page.theme_chosen.connect(self.choose_theme)
        for page in (self.landing, self.analysis, self.history_page, self.undo_page):
            page.mode_toggle.mode_chosen.connect(self.choose_theme)
        self.settings_page.motion_chosen.connect(self.choose_motion)
        self.settings_page.reduced_chosen.connect(self.choose_reduced_motion)
        self.pages.settled.connect(self._page_settled)

        self.sidebar.page_requested.connect(self.show_page)
        self.landing.choose_requested.connect(self.choose_folder)
        self.landing.folder_dropped.connect(self.folder_dropped)
        self.analysis.start_requested.connect(self.start_sorting)
        self.analysis.change_requested.connect(self.choose_folder)
        self.analysis.warnings_requested.connect(self.show_scan_warnings)
        self.analysis.activity_requested.connect(lambda: self.show_page(self.PAGE_ACTIVITY))
        self.history_page.refresh_requested.connect(self.refresh_history_with_dialog)
        self.undo_page.refresh_requested.connect(self.refresh_history_with_dialog)
        self.undo_page.undo_requested.connect(self.undo_session)
        self.undo_page.problems_requested.connect(self.show_undo_problems)

    def show_page(self, index: int) -> None:
        """Move to a page: it slides or fades in, and the sidebar pill glides along."""
        self.sidebar.set_current(index)
        self.pages.set_current(index)

    def _page_settled(self, index: int) -> None:
        """A page has finished arriving. The Analysis charts grow now, in view."""
        if self.pages.widget(index) is self.analysis:
            self.analysis.play_entrance_if_pending()

    # -------------------------------------------------------------------------
    # STATE CHECKS
    # -------------------------------------------------------------------------

    def operation_is_running(self) -> bool:
        return self.worker is not None and self.worker.isRunning()

    def reverse_is_running(self) -> bool:
        return self.reverse_worker is not None and self.reverse_worker.isRunning()

    def history_is_running(self) -> bool:
        return self.history_worker is not None

    def busy(self) -> bool:
        # Workers are registered before their deferred start callback runs.
        return self.worker is not None or self.reverse_worker is not None

    def update_undo_button(self) -> None:
        """Each session card has its own Undo button. All wait while busy."""
        self.undo_page.set_undo_enabled(not self.busy())

    # -------------------------------------------------------------------------
    # OPERATION DIALOG LIFECYCLE
    # -------------------------------------------------------------------------

    def _open_operation_dialog(self, dialog: OperationDialog) -> None:
        self.op_dialog = dialog
        dialog.finished.connect(self._operation_dialog_closed)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _operation_dialog_closed(self, result: int) -> None:
        dialog = self.sender()

        if dialog is self.op_dialog:
            self.op_dialog = None

        if dialog is not None:
            dialog.deleteLater()

    # -------------------------------------------------------------------------
    # CHOOSE A FOLDER AND SCAN IT
    # -------------------------------------------------------------------------

    def choose_folder(self) -> None:
        if self.busy():
            return

        start = str(self.selected_folder) if self.selected_folder else str(Path.home())
        selected = QFileDialog.getExistingDirectory(self, "Select a folder to organize", start)

        if selected:
            self.begin_scan(Path(selected))

    def folder_dropped(self, folder_text: str) -> None:
        self.begin_scan(Path(folder_text))

    def check_sort_folder(self, folder: Path) -> Optional[Path]:
        try:
            return validate_sort_root(folder)
        except (OSError, RuntimeError, ValueError) as error:
            message = str(error)
            if isinstance(error, (FileNotFoundError, NotADirectoryError)):
                message = "Please choose an existing folder."
            NoticeDialog.inform(self, "warning", "Sorting blocked", message, f"Selected folder: {folder}")
            return None

    def begin_scan(self, folder: Path) -> None:
        """Scan a folder in the background. Nothing is moved by a scan."""
        if self.busy():
            return

        folder = self.check_sort_folder(folder)
        if folder is None:
            return

        self.selected_folder = folder
        self.file_plan = []
        self.scan_errors = []
        self.scan_cancelled = False
        self.landing.show_message("")
        self.operation = "scan"

        worker = ScanWorker(folder)
        self.worker = worker

        dialog = OperationDialog(
            self,
            header="Scanning folder",
            paused_header="",
            subtitle_html=(
                f"Looking through {accent_html(folder_display_name(folder))} "
                "and its subfolders"
            ),
            noun="files",
            can_pause=False,
            can_cancel=True,
        )
        dialog.set_scanning(0)
        dialog.cancel_requested.connect(worker.request_cancel)

        worker.progress.connect(self.scan_progress)
        worker.completed.connect(self.scan_completed)
        worker.failed.connect(self.worker_failed)
        worker.finished.connect(self.worker_finished)

        self.undo_page.set_undo_enabled(False)
        self._open_operation_dialog(dialog)

        # Show the dialog first, then start, so it paints before any work.
        QTimer.singleShot(0, worker.start)

    def scan_progress(self, message: str, count: int) -> None:
        if self.op_dialog is not None:
            self.op_dialog.set_scanning(count)

    def scan_completed(self, files: list, errors: list, cancelled: bool) -> None:
        if self.op_dialog is not None:
            self.op_dialog.close_now()

        self.file_plan = [] if cancelled else files
        self.scan_errors = errors
        self.scan_cancelled = cancelled
        folder = self.selected_folder

        if cancelled:
            self.landing.show_message(
                f"Scan cancelled after finding {plural(len(files), 'file')}. "
                "No sorting plan was saved. Choose the folder again to finish the scan.",
                Theme.WARNING,
            )
            self.show_page(self.PAGE_ORGANIZE)
            if errors:
                self.show_scan_warnings()
            return

        if not files:
            if errors:
                text = (
                    f"No sortable files were found in “{folder_display_name(folder)}”, "
                    "and some locations could not be read. Review the scan warning and try again."
                )
            else:
                text = (
                    f"Nothing to sort in “{folder_display_name(folder)}”. "
                    "Every file is already in an extension folder."
                )
            self.landing.show_message(text)
            self.show_page(self.PAGE_ORGANIZE)

            if errors:
                self.show_scan_warnings()
            return

        self._analysis_call("load", folder, files, errors, cancelled)
        self.analysis_batch_id = None
        self.show_page(self.PAGE_ANALYSIS)

    def show_scan_warnings(self) -> None:
        if not self.scan_errors:
            return

        count = len(self.scan_errors)
        NoticeDialog.inform(
            self,
            "warning",
            "Some items could not be read",
            f"{count:,} item{'s were' if count != 1 else ' was'} skipped during the scan. "
            "Skipped items stay exactly where they are.",
            "\n".join(self.scan_errors[:300]),
        )

    # -------------------------------------------------------------------------
    # SORT
    # -------------------------------------------------------------------------

    def confirm_sort(self, folder: Path, file_plan: list[dict], total_bytes: int) -> bool:
        risk, reasons = assess_sort_risk(folder, file_plan)
        folder_details = f"Selected folder: {folder}"
        if risk >= SortRisk.ELEVATED and not NoticeDialog.ask(
            self,
            "High-risk sort" if risk == SortRisk.HIGH else "Review this sort",
            "Sorting moves files out of their current subfolders. Cancel to review the preview or choose a smaller folder.",
            "Review impact" if risk == SortRisk.HIGH else "Review final confirmation",
            folder_details + "\n\n" + "\n".join(f"• {reason}" for reason in reasons),
            kind="warning",
        ):
            return False
        if risk == SortRisk.HIGH and not NoticeDialog.ask(
            self,
            "Other apps may rely on these paths",
            "Changing file locations can break shortcuts, app references, or project files. "
            "Review the preview and check that you have a backup before continuing.",
            "Review final confirmation",
            folder_details,
            kind="warning",
        ):
            return False

        return NoticeDialog.ask(
            self,
            "Start high-risk sort?" if risk == SortRisk.HIGH else "Start sorting?",
            (
                f"{len(file_plan):,} files ({format_size(total_bytes)}) will be moved into "
                f"extension folders inside “{folder_display_name(folder)}”.\n\n"
                "•  Clashing file names get a number.\n"
                f"•  Empty folders may be moved into {ARCHIVE_FOLDER_NAME}.\n"
                "•  The session is recorded in Undo history.\n\n"
                "Review every destination and keep a separate backup before continuing. "
                "Moving files can disrupt other apps or projects, and Undo may be unable "
                "to restore files that were changed or removed afterward."
            ),
            "Start Sorting",
            folder_details,
            kind="question" if risk == SortRisk.NORMAL else "warning",
        )

    def start_sorting(self) -> None:
        if self.scan_cancelled or not self.file_plan or self.selected_folder is None or self.busy():
            return

        folder = self.check_sort_folder(self.selected_folder)
        if folder is None:
            return
        plan = list(self.file_plan)
        count = len(plan)
        total_bytes = sum(int(item.get("size", 0) or 0) for item in plan)
        if not self.confirm_sort(folder, plan, total_bytes):
            return

        # Running totals let the dialog show bytes processed per file.
        prefix = [0]
        for item in plan:
            prefix.append(prefix[-1] + int(item.get("size", 0) or 0))
        self._sort_prefix_sizes = prefix
        self._sort_total_bytes = total_bytes

        self.operation = "sort"
        worker = SortWorker(plan, folder)
        self.worker = worker

        dialog = OperationDialog(
            self,
            header="Sorting files",
            paused_header="Sorting paused",
            subtitle_html=(
                f"Moving {count:,} items from {accent_html(folder_display_name(folder))} "
                f"into {accent_html('extension folders')}"
            ),
            noun="files",
            can_pause=True,
            can_cancel=True,
            show_route=True,
        )
        dialog.pause_toggled.connect(worker.set_paused)
        dialog.cancel_requested.connect(worker.request_cancel)

        worker.progress.connect(self.sort_progress)
        worker.stage.connect(self.operation_stage)
        worker.completed.connect(self.sort_completed)
        worker.failed.connect(self.worker_failed)
        worker.finished.connect(self.worker_finished)

        # The worker starts on the next event-loop turn, so "busy" is not
        # true yet. Lock the Undo buttons now; worker_finished unlocks them.
        self.undo_page.set_undo_enabled(False)
        self._open_operation_dialog(dialog)
        QTimer.singleShot(0, worker.start)

    def sort_progress(
        self,
        percent: int,
        done: int,
        total: int,
        name: str,
        from_dir: str,
        to_dir: str,
    ) -> None:
        if self.op_dialog is None:
            return

        index = max(0, min(done, len(self._sort_prefix_sizes) - 1))
        self.op_dialog.set_progress(
            percent,
            done,
            total,
            name,
            from_dir,
            to_dir,
            self._sort_prefix_sizes[index],
            self._sort_total_bytes,
        )

    def operation_stage(self, text: str) -> None:
        if self.op_dialog is not None:
            self.op_dialog.set_stage(text)

    def sort_completed(
        self,
        successful: int,
        failed: int,
        archived_folders: int,
        skipped_folders: list,
        cancelled: bool,
        batch_id: str,
    ) -> None:
        folder = self.selected_folder

        rows = [
            ("Files moved", f"{successful:,}", Theme.SUCCESS if successful else None),
            ("Files not moved", f"{failed:,}", Theme.DANGER if failed else None),
            (f"Empty folders moved to {ARCHIVE_FOLDER_NAME}", f"{archived_folders:,}", None),
        ]

        if cancelled:
            rows.append(("Cancelled", "Yes, completed moves were saved", Theme.WARNING))

        html = summary_table_html(rows)

        if skipped_folders:
            shown = list(skipped_folders)[:8]
            lines = "".join(
                f"<div>•&nbsp; {escape_html(name)} "
                f"<span style='color:{Theme.FAINT};'>— {escape_html(reason)}</span></div>"
                for name, reason in shown
            )
            remaining = len(skipped_folders) - len(shown)
            if remaining > 0:
                lines += f"<div style='color:{Theme.FAINT};'>and {remaining} more</div>"
            html += (
                f"<div style='margin-top:10px; color:{Theme.MUTED};'>Folders left in place</div>"
                f"<div style='color:{Theme.TEXT};'>{lines}</div>"
            )

        if cancelled:
            state, header = "warning", "Sorting cancelled"
        elif failed:
            state, header = "warning", "Sorting finished with problems"
        else:
            state, header = "done", "Sorting complete"

        if self.op_dialog is not None:
            self.op_dialog.finish(state, header, html)

        # The Analysis page stays open and switches from the plan to the
        # result: only files that really moved, at their real destination
        # (a clashing name may have received a number while sorting).
        if folder is not None:
            self._analysis_call(
                "show_sorted",
                folder,
                self.moved_items_for_batch(batch_id),
                failed,
                archived_folders,
                cancelled,
            )
            self.analysis_batch_id = batch_id

        self.file_plan = []
        self.landing.show_message("")
        self.refresh_history()

    def moved_items_for_batch(self, batch_id: str) -> list[dict]:
        """Join a batch's history records with the scan plan's sizes."""
        planned = {normalized_path(Path(item["source"])): item for item in self.file_plan}
        items = []

        try:
            records = self.database.fetch_batch_records(batch_id)
        except sqlite3.Error:
            return items

        for original_text, destination_text in records:
            original = Path(original_text)
            plan_item = planned.get(normalized_path(original), {})
            items.append({
                "source": original_text,
                "destination": destination_text,
                "size": plan_item.get("size", 0),
                "category": plan_item.get("category")
                or FileClassifier.get_destination_folder(original),
            })

        return items

    # -------------------------------------------------------------------------
    # SCAN AND SORT WORKER CLEANUP
    # -------------------------------------------------------------------------

    def worker_failed(self, message: str) -> None:
        label = "Scan" if self.operation == "scan" else "Sorting"
        html = (
            f"<div style='color:{Theme.DANGER};'>Error: {escape_html(message)}</div>"
            f"<div style='color:{Theme.MUTED}; margin-top:6px;'>"
            "Files that were already moved are recorded in history.</div>"
        )

        if self.op_dialog is not None:
            self.op_dialog.finish("error", f"{label} failed", html)
        else:
            NoticeDialog.inform(self, "error", f"{label} failed", message)

        if self.operation == "sort":
            self.file_plan = []
            self._analysis_call("show_sort_error", message)
            self.refresh_history()

    def worker_finished(self) -> None:
        """Release the completed worker so a new operation can start."""
        finished_worker = self.sender()

        if finished_worker is self.worker:
            self.worker = None

        self.operation = None
        self.update_undo_button()

        if finished_worker is not None:
            finished_worker.deleteLater()

        self._apply_pending_theme()

    # -------------------------------------------------------------------------
    # UNDO THE LATEST SORTING BATCH
    # -------------------------------------------------------------------------

    def undo_session(self, batch_id: str) -> None:
        """
        Undo one chosen sorting session, not only the latest one.

        This is safe in any order because undo is record-based: only the
        files this session moved are touched, a file that has moved since
        is skipped and reported, and nothing is ever overwritten.
        """
        if self.busy():
            NoticeDialog.inform(self, "warning", "Operation running", "Wait for the current operation to finish first.")
            return

        moves = self.database.fetch_batch_moves(batch_id)
        archived_folders = self.database.fetch_batch_archived_folders(batch_id)
        session = next((item for item in self.sessions if item["batch_id"] == batch_id), None)
        cleanup_retry = bool(session and session.get("problems") and any(
            item.get("cleanup") for item in session["problems"]["folders"]
        ))

        if not moves and not archived_folders and not cleanup_retry:
            NoticeDialog.inform(
                self, "info", "Nothing left to undo",
                "Every file from this session has already been put back.",
            )
            self.refresh_history()
            return

        folder_name = session["selected_folder"] if session else "the original folders"
        title = (
            f"Undo session {session['number']} \u00b7 {folder_name}?"
            if session else "Undo this session?"
        )
        cleanup_only = cleanup_retry and not moves and not archived_folders
        if cleanup_only:
            title = "Retry Archives cleanup?"

        lines = [
            "Only empty app-owned Archives folders will be removed. Files stay in place."
            if cleanup_only else f"{plural(len(moves), 'file')} will go back to their original locations.",
            "",
        ]
        if archived_folders:
            lines.append(
                f"•  {plural(len(archived_folders), 'folder')} move back out of {ARCHIVE_FOLDER_NAME}."
            )

        if session is not None:
            newer = [
                item for item in self.sessions
                if item["selected_path"] == session["selected_path"]
                and item["number"] > session["number"]
                and session_can_undo(item)
            ]
            if newer:
                lines.append(
                    f"•  {plural(len(newer), 'newer session')} in this folder stay exactly as they are."
                )

        lines += [
            "•  Nothing is overwritten. A file whose original spot is taken is skipped and reported.",
            "•  Only empty folders that Sorting Machine created are removed.",
        ]

        if not NoticeDialog.ask(self, title, "\n".join(lines),
                                "Retry Cleanup" if cleanup_only else "Undo Session"):
            return

        worker = ReverseSortWorker(DATABASE_PATH, moves, archived_folders, batch_id)
        self.reverse_worker = worker
        self._undo_batch_id = batch_id
        self._undo_problem_counts = {}

        dialog = OperationDialog(
            self,
            header="Cleaning Archives" if cleanup_only else "Undoing sorting",
            paused_header="Undo paused",
            subtitle_html=(f"Checking app-owned Archives in {accent_html(folder_name)}" if cleanup_only else
                f"Restoring {len(moves):,} items to their original folders in "
                f"{accent_html(folder_name)}"
            ),
            noun="files",
            can_pause=True,
            can_cancel=True,
            show_route=True,
        )
        dialog.pause_toggled.connect(worker.set_paused)
        dialog.cancel_requested.connect(worker.request_cancel)

        worker.progress.connect(self.undo_progress)
        worker.problems.connect(self.undo_problems_received)
        worker.completed.connect(self.reverse_sort_completed)
        worker.failed.connect(self.reverse_sort_failed)
        worker.finished.connect(self.reverse_worker_finished)

        self.undo_page.set_undo_enabled(False)
        self._open_operation_dialog(dialog)
        QTimer.singleShot(0, worker.start)

    def undo_progress(
        self,
        percent: int,
        done: int,
        total: int,
        name: str,
        from_dir: str,
        to_dir: str,
    ) -> None:
        if self.op_dialog is not None:
            self.op_dialog.set_progress(percent, done, total, name, from_dir, to_dir)

    def undo_problems_received(self, counts: dict) -> None:
        self._undo_problem_counts = dict(counts)

    def reverse_sort_completed(
        self,
        restored: int,
        failed: int,
        restored_folders: int,
        removed_folders: int,
        cancelled: bool,
    ) -> None:
        rows = [
            ("Files restored", f"{restored:,}", Theme.SUCCESS if restored else None),
            ("Files not restored", f"{failed:,}", Theme.DANGER if failed else None),
            (f"Folders moved back out of {ARCHIVE_FOLDER_NAME}", f"{restored_folders:,}", None),
            ("Empty folders removed", f"{removed_folders:,}", None),
        ]
        if cancelled:
            rows.append(("Cancelled", "Yes, completed restores were saved", Theme.WARNING))

        html = summary_table_html(rows)

        if self._undo_problem_counts:
            reasons = "".join(
                f"<div>\u2022&nbsp; {count:,} &nbsp;"
                f"<span style='color:{Theme.TEXT};'>{escape_html(problem_text(code)[0])}</span>"
                f"<span style='color:{Theme.FAINT};'> \u2014 {escape_html(problem_text(code)[2])}</span></div>"
                for code, count in sorted(self._undo_problem_counts.items(), key=lambda pair: -pair[1])
            )
            html += (
                f"<div style='margin-top:10px; color:{Theme.WARNING}; font-weight:600;'>"
                "Undo problems</div>"
                f"<div style='color:{Theme.MUTED};'>{reasons}</div>"
                f"<div style='margin-top:6px; color:{Theme.FAINT};'>"
                "Open this session's Details in Undo History for every file.</div>"
            )

        html += (
            f"<div style='margin-top:10px; color:{Theme.FAINT};'>"
            "Non-empty folders and folders that existed before sorting were kept.</div>"
        )

        if cancelled:
            state, header = "warning", "Undo cancelled"
        elif failed or self._undo_problem_counts:
            state, header = "warning", "Undo finished with problems"
        else:
            state, header = "done", "Undo complete"

        if self.op_dialog is not None:
            self.op_dialog.finish(state, header, html)

        if self._undo_batch_id is not None and self._undo_batch_id == self.analysis_batch_id:
            self._analysis_call("mark_undone", complete=restored > 0 and not failed and not cancelled
                                and not self._undo_problem_counts)

        self.refresh_history()

    def show_undo_problems(self, batch_id: str) -> None:
        """Open the list of every file and folder an undo left behind."""
        session = next((item for item in self.sessions if item["batch_id"] == batch_id), None)

        if session is None or not session.get("problems"):
            NoticeDialog.inform(self, "info", "Nothing left behind", "Every file from this session is back.")
            return

        dialog = ProblemsDialog(self, session)
        dialog.exec()
        dialog.deleteLater()

    def reverse_sort_failed(self, message: str) -> None:
        html = (
            f"<div style='color:{Theme.DANGER};'>Error: {escape_html(message)}</div>"
            f"<div style='color:{Theme.MUTED}; margin-top:6px;'>"
            "Files that were already restored are recorded in history.</div>"
        )

        if self.op_dialog is not None:
            self.op_dialog.finish("error", "Undo failed", html)
        else:
            NoticeDialog.inform(self, "error", "Undo failed", message)

        self.refresh_history()

    def reverse_worker_finished(self) -> None:
        finished_worker = self.sender()

        if finished_worker is self.reverse_worker:
            self.reverse_worker = None

        self.update_undo_button()

        if finished_worker is not None:
            finished_worker.deleteLater()

        self._apply_pending_theme()

    # -------------------------------------------------------------------------
    # REFRESH HISTORY
    # -------------------------------------------------------------------------

    def refresh_history_with_dialog(self) -> None:
        self.refresh_history(show_dialog=True)

    def refresh_history(self, show_dialog: bool = False) -> None:
        """Reload both history pages in the background."""
        if self.history_is_running():
            return

        worker = HistoryRefreshWorker(DATABASE_PATH)
        self.history_worker = worker

        self.history_page.set_refreshing(True)
        self.undo_page.set_refreshing(True)

        worker.completed.connect(self.history_refresh_completed)
        worker.failed.connect(self.history_refresh_failed)
        worker.finished.connect(self.history_worker_finished)

        if show_dialog:
            dialog = OperationDialog(
                self,
                header="Refreshing history",
                paused_header="",
                subtitle_html="Preparing your sorting timeline",
                noun="records",
                can_pause=False,
                can_cancel=False,
                animate_dots=True,
            )
            dialog.set_activity(1, "Connecting to local history database")
            dialog.finished.connect(self._history_dialog_closed)
            self.history_dialog = dialog

            worker.progress.connect(self.history_progress)

            dialog.show()
            dialog.raise_()
            dialog.activateWindow()
            QTimer.singleShot(0, worker.start)
        else:
            worker.start()

    def history_progress(self, percent: int, count: int, message: str) -> None:
        if self.history_dialog is not None:
            self.history_dialog.set_activity(max(1, percent), message)

    def history_refresh_completed(self, sessions: list, latest_batch) -> None:
        for number, session in enumerate(sessions, start=1):
            session["number"] = number

        self.sessions = sessions
        self.latest_undoable_batch = latest_batch
        self._history_loaded = True

        self.history_page.set_sessions(sessions)
        self.undo_page.set_sessions(sessions)
        self.undo_page.set_undo_enabled(not self.busy())

        if self.history_dialog is not None:
            count = len(sessions)
            self.history_dialog.close_when_done(
                f"History timeline is up to date • {count:,} session{'s' if count != 1 else ''}"
            )

    def history_refresh_failed(self, message: str) -> None:
        if self.history_dialog is not None:
            self.history_dialog.finish(
                "error",
                "History refresh failed",
                f"<div style='color:{Theme.DANGER};'>Error: {escape_html(message)}</div>",
            )
        else:
            NoticeDialog.inform(self, "error", "History refresh failed", message)

    def history_worker_finished(self) -> None:
        finished_worker = self.sender()

        if finished_worker is self.history_worker:
            self.history_worker = None

        self.history_page.set_refreshing(False)
        self.undo_page.set_refreshing(False)

        if finished_worker is not None:
            finished_worker.deleteLater()

    def _history_dialog_closed(self, result: int) -> None:
        dialog = self.sender()

        if dialog is self.history_dialog:
            self.history_dialog = None

        if dialog is not None:
            dialog.deleteLater()

    # -------------------------------------------------------------------------
    # THEMES
    # -------------------------------------------------------------------------

    def _analysis_call(self, method: str, *args, **kwargs) -> None:
        """
        Change the Analysis page and remember the change for a theme switch.
        When the page is on screen the old and new content dissolve together.
        """
        if method == "load":
            self._analysis_log = []
        self._analysis_log.append((method, args, kwargs))

        crossfade(self.analysis, lambda: getattr(self.analysis, method)(*args, **kwargs))

        if self.pages.currentWidget() is self.analysis and not self.pages.is_animating():
            QTimer.singleShot(0, self.analysis, self.analysis.play_entrance_if_pending)

    def choose_motion(self, style: str, speed: str) -> None:
        """A motion style or speed was chosen on the Settings page."""
        self.settings["motion"] = style
        self.settings["motion_speed"] = speed

        if not save_settings(self.settings):
            NoticeDialog.inform(
                self,
                "warning",
                "Motion not saved",
                f"The change is applied now, but {SETTINGS_PATH.name} could not be written, "
                "so it will not be remembered next time.",
            )

        # Takes effect on the very next movement; nothing is rebuilt.
        Motion.configure(style, speed, reduced_choice_from(self.settings))

    def choose_reduced_motion(self, choice: str) -> None:
        """Save the motion preference; the Windows setting still takes priority."""
        self.settings["reduced"] = choice if choice in Motion.REDUCED_CHOICES else "system"
        if not save_settings(self.settings):
            NoticeDialog.inform(
                self, "warning", "Motion preference not saved",
                f"The change is applied now, but {SETTINGS_PATH.name} could not be written, "
                "so it will not be remembered next time.",
            )
        Motion.configure(Motion.STYLE, Motion.SPEED_NAME, reduced_choice_from(self.settings))

    def choose_theme(self, choice: str) -> None:
        """A theme card was clicked on the Settings page."""
        if choice == self.theme_choice:
            return

        self.theme_choice = choice
        self.settings["theme"] = choice

        if not save_settings(self.settings):
            NoticeDialog.inform(
                self,
                "warning",
                "Theme not saved",
                f"The theme is applied now, but {SETTINGS_PATH.name} could not be written, "
                "so it will not be remembered next time.",
            )

        # Rebuild after this click has finished, never inside it.
        QTimer.singleShot(0, self.apply_theme_now)

    def apply_theme_now(self) -> None:
        """Apply the chosen theme and redraw the interface, keeping your place."""
        if self.busy():
            self._theme_pending = True
            return

        self._theme_pending = False
        self._rebuild_interface(restyle=self._activate_chosen_theme)

    def _activate_chosen_theme(self) -> None:
        activate_theme(self.theme_choice)
        apply_windows_dark_title_bar(self, Theme.IS_DARK)

    def _apply_pending_theme(self) -> None:
        if self._theme_pending:
            QTimer.singleShot(0, self.apply_theme_now)

    def _device_scheme_changed(self, *args) -> None:
        """Windows switched between light and dark mode."""
        if self.theme_choice != "device":
            return

        if resolve_theme_key("device") != Theme.KEY:
            QTimer.singleShot(0, self.apply_theme_now)
        elif hasattr(self, "settings_page"):
            self.settings_page.set_current(self.theme_choice, Theme.KEY)

    def _rebuild_interface(self, restyle=None) -> None:
        """
        Build every page again in the new theme and put back what was on
        screen: the page, the Analysis view, history filters, open cards,
        and scroll positions. Data and running workers are not touched.
        restyle() switches the colours; it runs after the old look has been
        pictured and the old pages removed.
        """
        state = {
            "page": self.pages.currentIndex(),
            "landing_message": "" if self.landing.message.isHidden() else self.landing.message.text(),
            "analysis_tab": self.analysis.current_tab(),
            "history": self.history_page.view_state(),
            "undo": self.undo_page.view_state(),
        }

        # A picture of the old look, taken before any colour changes, is
        # dissolved into the new look afterwards.
        area = self.centralWidget().geometry()
        before = self.centralWidget().grab() if (Motion.active() and self.isVisible()) else None

        # Remove the old pages now. Qt would otherwise restyle every one of
        # them for the new theme, only to throw them away a moment later.
        old_pages = self.takeCentralWidget()
        if old_pages is not None:
            shiboken6.delete(old_pages)

        if restyle is not None:
            restyle()

        self._build_ui()

        # Putting everything back happens instantly, without animations.
        Motion.suppress()
        try:
            for method, args, kwargs in self._analysis_log:
                getattr(self.analysis, method)(*args, **kwargs)
            self.analysis.set_tab(state["analysis_tab"])

            if state["landing_message"]:
                self.landing.show_message(state["landing_message"])

            self.history_page.restore_view_state(state["history"])
            self.undo_page.restore_view_state(state["undo"])

            if self._history_loaded:
                self.history_page.set_sessions(self.sessions)
                self.undo_page.set_sessions(self.sessions)

            refreshing = self.history_is_running()
            self.history_page.set_refreshing(refreshing)
            self.undo_page.set_refreshing(refreshing)
            self.update_undo_button()
            self.show_page(state["page"])
        finally:
            Motion.release()

        if before is not None:
            # The new pages are not laid out yet, so the old area is used.
            overlay = TransitionOverlay(self, before)
            overlay.setGeometry(area)
            overlay.play(None, QPointF(), Motion.ms(420))

    # -------------------------------------------------------------------------
    # CLOSE WINDOW SAFELY
    # -------------------------------------------------------------------------

    def closeEvent(self, event) -> None:
        if self.busy() or self.history_is_running():
            NoticeDialog.inform(
                self,
                "warning",
                "Still working",
                "A background operation is still running.\n\n"
                "Wait for it to finish before closing Sorting Machine.",
            )
            event.ignore()
            return

        self.database.close()
        event.accept()


# =============================================================================
# APPLICATION ENTRY POINT
# =============================================================================

def main() -> int:
    """Create the QApplication and display the main window."""
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(make_brand_icon())
    app.setStyle("Fusion")
    app.setFont(make_font(13))

    # The window applies the saved theme (palette and stylesheet) itself.
    window = SortingMachine(load_settings())

    # The window fades in when the app opens.
    if Motion.active():
        window.setWindowOpacity(0.0)
        window.show()
        opening = QPropertyAnimation(window, b"windowOpacity", window)
        opening.setDuration(Motion.ms(360))
        opening.setStartValue(0.0)
        opening.setEndValue(1.0)
        opening.setEasingCurve(QEasingCurve.Type.OutCubic)
        opening.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
    else:
        window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())


# =============================================================================
# MAINTENANCE NOTES
# =============================================================================
#
# DATABASE COMPATIBILITY
# ----------------------
# The application uses the same sorting_history table as the earlier build.
# A created_folder column is added when it is missing. Existing records get
# a default value of zero. This is intentional: the program must not assume
# an older destination folder was created by the sorter.
#
# ARCHIVES FOLDER
# ---------------
# Sorting moves files out of their original folders and into extension
# folders at the root. That leaves the original folders behind, empty.
#
# After a complete sorting pass, every direct child folder of the selected
# root that is empty is moved into a single folder named Archives. Its own
# empty subfolders move with it, so Work\\2024 becomes Archives\\Work\\2024
# and the original shape stays readable.
#
# This rule widened twice as real folders showed what it missed.
#
#   3.5  Archived only the folders the sorting run itself emptied. Folders
#        such as Custom Office Templates and Sound Recordings stayed in the
#        root because they had been empty all along.
#   3.6  Emptiness alone decides, whatever the cause. Folders carrying the
#        Windows system attribute were still refused, which left Office
#        folders such as My Data Sources behind.
#   3.7  The system attribute no longer blocks a move, and a folder holding
#        only desktop.ini or Thumbs.db counts as empty. Those two files are
#        folder decoration, not anything the user put there.
#
# Rules that keep this safe:
#   - A folder is moved only when it holds no real files anywhere inside
#     it. Only the names in IGNORABLE_FILENAMES are disregarded.
#   - A folder holding a symbolic link is treated as non-empty.
#   - A junction or symbolic link is never moved. Windows uses these for
#     folders such as My Music inside Documents.
#   - A name already present inside Archives gets a numbered suffix, so a
#     folder is never merged into or written over another one.
#   - A cancelled sorting run archives nothing.
#   - Archives is in DESTINATION_FOLDERS, so a later scan skips it.
#   - Every folder left behind is named in the sorting result, with the
#     reason, so an unexplained leftover never has to be guessed at.
#
# Each move is recorded in the archived_folders table with its original
# path, so undo knows exactly where to put the folder back.
#
# INTERFACE (VERSION 3.8)
# -----------------------
# The interface was rebuilt around five reference designs: a folder
# analysis dashboard, Windows 11 transfer dialogs, a macOS activity list,
# an undo progress window, and a choose-folder / drag-and-drop start page.
#
#   Organize       Choose a folder or drop one on the window. A scan runs
#                  first. Nothing moves until Start Sorting.
#   Analysis       Totals, two charts, a category breakdown, and a Files tab
#                  with a card for every planned move. After sorting the page
#                  stays open and shows only the files that really moved, at
#                  their real destinations (version 3.9). If that session is
#                  undone later, the page says so.
#   Activity       Every sorting session as a compact row, oldest first.
#                  Details expands a row to show its path, a summary, and a
#                  chip per extension category. Pills filter by folder.
#   Undo History   The same compact rows with their undo status and an Undo
#                  button on every session that still has files to restore
#                  (version 3.10). Any session can be undone, in any order.
#
# Theme, icons, charts, and dialogs are all drawn by this file, so no
# images, icon fonts, or chart libraries are needed. Colours live in the
# Theme class. Charts and list cards are painted, which keeps scrolling
# smooth even with tens of thousands of files.
#
# Sorting and undo can be paused between files. A file that is already
# moving always finishes first. Progress shown is always real: the bar
# only animates between values that the worker reported, and the time
# estimate is calculated from the measured pace with paused time removed.
#
# LIGHT/DARK SWITCH (VERSION 3.14)
# --------------------------------
# ModeToggle (end of the design code) is drawn by hand: a raised rim, a
# recessed track, and a white knob that rolls across with the sun (Light)
# or the moon (Dark). add_mode_toggle() pins one in the top-right corner of
# a page. Clicking it slides the knob first and only then asks for the
# theme, through the same choose_theme() the Settings cards use, so the
# choice is saved and the change dissolves in like any other. It always
# switches to the plain Light or Dark theme; palettes stay on Settings.
#
# MOTION (VERSION 3.13)
# ---------------------
# Settings > Motion chooses Slide or Fade, and Relaxed, Normal, or Quick.
# Fade, the gentler one, is the default when Windows "Animation effects"
# is turned off. (3.13 to 3.15 also had Off; a saved "off" now means Slide.)
# Everything that moves is in the MOTION section of the design code:
#
#   AnimatedStack      Pages slide (or fade). A slide is a solid push: the
#                      old page leaves one side as the new one enters the
#                      other, never see-through (since 3.15). Later pages
#                      come from the right, earlier ones from the left. It
#                      moves pictures of the pages, so it is cheap to draw.
#   NavPill            The selected item's solid pill glides to the new
#                      item, drawing the names it covers in the selected
#                      colour (NavButton draws them in the normal colour).
#   MotionLayer        Every button and card: a hover glow that fades in and
#                      out, and a ripple from the exact point clicked.
#   SessionCard        Details open and close by growing and fading.
#   RoundedDialog      Dialogs rise in while fading, and sink away.
#   ChartEntrance      Bars grow in a gentle stagger, the donut sweeps round,
#                      and the totals count up, after the page has arrived.
#   crossfade()        Lists, the Analysis page, and theme changes dissolve
#                      from the old content into the new.
#   SmoothScroller     Each mouse-wheel notch glides instead of jumping.
#
# Most animations drive Qt's own properties (opacity, geometry, scroll
# position, height), so Qt does the work rather than Python. Motion never
# runs on the sorting or undo workers, and their speed is unchanged.
#
# THEMES (VERSION 3.12)
# ---------------------
# Settings > Theme offers Device, Dark, Light, and four palettes. THEMES in
# the design section holds every colour of every theme; the Theme class
# always holds the theme in use. Drawing code reads Theme when it draws,
# so a theme switch builds the pages again in the new colours and puts
# back what was on screen (page, Analysis view, filters, open cards).
# Data, history, and any running worker are not touched by a switch.
#
#   Device         Follows the Windows app mode and changes with it.
#   Dark / Light   Charcoal grey with cream, and cream with navy. No purple.
#   Palettes       Modern vintage and Retro midnight are dark; Burgundy
#                  retro and Vintage olive are light cream "paper" themes.
#
# Every theme was checked for text contrast (WCAG 2): body text at least
# 7:1, secondary and accent text and button labels 4.5:1, faint text 3.5:1.
# Chart colours are the eight documented data-visualisation hues, ordered
# per theme so neighbouring colours pass colour-blindness and normal-vision
# separation checks against that theme's card colour. The charts give
# their own colour to at most eight file types; the rest are "Others".
# Coloured text in pills is adjusted by readable_ink() until it reads
# clearly on the theme's cards.
#
# The choice is saved in sorting_machine_settings.json beside main.py.
# Delete that file to return to the default Dark theme.
#
# UNDO PROBLEMS (VERSION 3.11)
# ----------------------------
# When undo cannot put a file back, the reason is explained. Two sources
# are combined, because some reasons can only be seen at the moment of the
# move and others are best checked now:
#
#   Recorded   The undo worker stores the exact reason for each file it
#              could not restore in the undo_problems table, for example a
#              file that was open in another program. The row is removed
#              once the file is restored. Writing this table happens apart
#              from the file move, so it can never affect a file.
#   Checked    When the history loads, every file still not restored in a
#              session that an undo has started on is checked again: is the
#              sorted file still there, and is its original spot free?
#
# What can be seen now wins over what was recorded. With neither, the file
# was simply not reached yet, for example after Cancel. UNDO_PROBLEMS holds
# the plain explanation and the suggested fix for every reason.
#
# The undo_problems table is new and separate. sorting_history and every
# existing record are untouched. The first time the table is added, a
# backup copy of the database is saved beside it first.
#
# UNDO BEHAVIOUR
# --------------
# Undo processes one chosen batch. Before 3.10 it was always the latest. It moves each destination file back to
# its recorded original path. If the original path already exists, that
# record is skipped to avoid overwriting the existing file.
#
# After a successful restore, the history record is marked as undone.
# If the record says the destination folder was created by the sorter, the
# folder is added to a cleanup candidate set.
#
# Cleanup uses Path.rmdir(). This operation removes an empty directory only.
# It does not delete files and does not recursively remove subdirectories.
# A folder that still contains any item is preserved.
#
# BACKGROUND THREADS
# ------------------
# Scanning and sorting happen in QThread workers. The GUI receives progress
# updates through Qt signals. Cancellation is cooperative and is checked
# between files. A currently executing filesystem operation is allowed to
# finish before the worker stops.
#
# FILE COLLISIONS
# ---------------
# The scanner plans unique destinations. The sorter checks the destination
# again immediately before moving because files may have changed since the
# preview was created.
#
# WINDOWS DECORATION FILES
# ------------------------
# desktop.ini and Thumbs.db are hidden files Windows writes into a folder
# to remember a custom icon, name, or thumbnail. os.walk lists them like
# any other file, so earlier versions sorted them into OTHER. That stripped
# folders of their settings and filled OTHER with copies.
#
# They are now skipped during scanning and disregarded when deciding
# whether a folder is empty, so such a folder moves into Archives with its
# settings file still inside. IGNORABLE_FILENAMES holds the two names.
# Emptying that set restores the older behaviour exactly.
#
# SYMBOLIC LINKS
# --------------
# The scanner does not follow symbolic-link directories and skips symlink
# files. This helps prevent accidental traversal outside the selected tree.
#
# OFFLINE OPERATION
# -----------------
# No network connection is needed. PySide6 and Python run locally, and
# SQLite stores history in a local database file.
#
# TESTING RECOMMENDATION
# ----------------------
# Make a disposable folder with copies of images, documents, audio and video
# files. Scan, preview, sort, inspect the destination folders, then undo.
# Confirm that files return to their original paths and empty destination
# folders disappear. Add an unrelated file inside a destination folder
# before undo to confirm that the non-empty folder is preserved.
#
# FUTURE IMPROVEMENTS
# -------------------
# Potential future modules include:
#   - Dedicated settings page
#   - User-defined extension rules
#   - Category-based statistics
#   - Multi-batch undo selection
#   - An Archives browser inside the application
#   - Detailed error log export
#   - Background undo worker
#   - Application packaging with PyInstaller
#
# =============================================================================
