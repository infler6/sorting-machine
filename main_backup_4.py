"""
SORTING MACHINE 3.11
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
import math
import os
import sys
import shutil
import sqlite3
import threading
import uuid

from pathlib import Path, PurePath
from datetime import datetime
from typing import Optional

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QEasingCurve,
    QElapsedTimer,
    QModelIndex,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    Signal,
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
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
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
APP_VERSION = "3.11"

BASE_DIRECTORY = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIRECTORY / "sorting_history.db"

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
    """
    Determine whether candidate is located within parent.

    This helper is available for future safety checks and avoids unsafe
    string-prefix comparisons such as C:\\Data and C:\\Database.
    """
    try:
        candidate.resolve().relative_to(parent.resolve())
        return True
    except (ValueError, OSError, RuntimeError):
        return False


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
        if not path.is_dir() or path.is_symlink():
            return False

        for current_root, directories, filenames in os.walk(
            path,
            followlinks=False,
        ):
            for filename in filenames:
                if filename.casefold() not in IGNORABLE_FILENAMES:
                    return False

            current_path = Path(current_root)

            for directory_name in directories:
                if (current_path / directory_name).is_symlink():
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
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.create_or_upgrade_schema()

    def create_or_upgrade_schema(self) -> None:
        """Create the history table and safely add missing columns."""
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

        self.connection.commit()

        self.add_undo_problems_table()

    def add_undo_problems_table(self) -> None:
        """
        Added in version 3.11: why a file could not be put back by undo.

        This is a new, separate table. The sorting_history table and every
        existing record stay exactly as they are. A one-time backup copy of
        the database is made first, the first time this table is added.
        A file that is restored later has its problem row removed.
        """
        exists = self.connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'undo_problems'"
        ).fetchone()

        if exists:
            return

        has_history = self.connection.execute(
            "SELECT 1 FROM sorting_history LIMIT 1"
        ).fetchone()

        if has_history:
            self.backup("before-3.11")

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
        self.connection.commit()

    def backup(self, label: str) -> Optional[Path]:
        """
        Copy the whole database to a new file beside it, using SQLite's
        own backup feature so the copy is consistent. Existing backups are
        never overwritten. Returns the backup path, or None on failure.
        """
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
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
        """Skip symbolic links and existing root destination folders."""
        directory_path = current_path / directory_name

        if directory_path.is_symlink():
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

            for current_root, directories, filenames in os.walk(
                self.folder,
                followlinks=False,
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

                for filename in filenames:
                    if self.cancel_event.is_set():
                        cancelled = True
                        break

                    source = current_path / filename

                    try:
                        if source.is_symlink():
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

                        reserved.add(normalized_path(destination))

                        # Size feeds the folder analysis. A file whose size
                        # cannot be read is still sorted, counted as 0 bytes.
                        try:
                            size = source.stat().st_size
                        except OSError:
                            size = 0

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
                if FileClassifier.is_sorter_destination_folder(folder.name):
                    continue

                # A junction or symbolic link is never moved. Windows uses
                # these for folders such as My Music inside Documents.
                if folder.is_symlink():
                    skipped.append(
                        (folder.name, "Windows shortcut folder")
                    )
                    continue

                if not is_recursively_empty(folder):
                    skipped.append(
                        (folder.name, "still contains files")
                    )
                    continue

                archive_root.mkdir(parents=True, exist_ok=True)

                target = unique_directory_path(
                    archive_root / folder.name
                )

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

                except sqlite3.Error:
                    connection.rollback()

                    # Best-effort rollback so the folder stays tracked.
                    if target.exists() and not folder.exists():
                        shutil.move(
                            str(target),
                            str(folder),
                        )
                    skipped.append(
                        (folder.name, "history could not be saved")
                    )
                    continue

                archived.append((folder, target))

                self.stage.emit(
                    f"Moved \u201c{folder.name}\u201d into {ARCHIVE_FOLDER_NAME}"
                )

            except (OSError, shutil.Error) as error:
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

        if not source.is_file() or source.is_symlink():
            return False

        destination = self.get_safe_destination(planned_destination)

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

        except Exception:
            connection.rollback()

            # Best-effort rollback if the history insert fails.
            if destination.exists() and not source.exists():
                source.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(destination), str(source))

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
            original = Path(original_text)
            archived = Path(archived_text)

            try:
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

            except (OSError, shutil.Error):
                continue

        return restored_folders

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

            # The Archives folder itself is removed later if it ends up
            # empty. remove_empty_folder only ever removes an empty folder.
            for _, _, archived_text in self.archived_folders:
                folders_to_cleanup.add(Path(archived_text).parent)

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
        started = undone_count > 0 or has_recorded

        if not started or (undone_count == total and not archived_left):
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
            try:
                for record_id, code, detail in connection.execute(
                    "SELECT record_id, code, detail FROM undo_problems"
                ).fetchall():
                    recorded_problems[record_id] = (code, detail or "")
            except sqlite3.Error:
                pass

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
                if undone_count == total_files:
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
                    folders_still_archived.get(batch_id, []),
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
# DESIGN SYSTEM
# =============================================================================
#
# Every colour, font, and shape the interface uses lives here, so the look
# can be adjusted in one place. The palette follows the reference designs:
# a deep purple-navy window, a purple sidebar, rounded cards, and a
# blue-to-violet accent gradient.

class Theme:
    """Colours used by the interface."""

    WINDOW_TOP = "#1C1633"
    WINDOW_BOTTOM = "#0F0C1B"
    GLOW = "#7C5CFF"

    SIDEBAR_TOP = "#45288F"
    SIDEBAR_BOTTOM = "#1E1440"

    SURFACE = "#1E1A31"
    SURFACE_RAISED = "#28223F"
    BORDER = "#332D50"
    TRACK = "#2F2950"

    TEXT = "#EFECFB"
    MUTED = "#A39FC0"
    FAINT = "#6F6A92"

    ACCENT = "#7C5CFF"
    ACCENT_SOFT = "#B9A4FF"
    BLUE = "#5B8CFF"
    TITLE_START = "#7383F5"
    TITLE_END = "#9B6BE8"

    SUCCESS = "#34D399"
    WARNING = "#F5C451"
    DANGER = "#FF6B7A"

    HERO_DARK = "#2B2834"
    HERO_PURPLE = "#561F8F"
    HERO_PURPLE_HOVER = "#6A2BAA"
    HERO_LAVENDER = "#B9A0FF"


# Distinct, evenly bright colours for chart categories, in rank order.
CHART_COLORS = [
    "#6C7CF0",
    "#8E5BD6",
    "#F08BEA",
    "#F0566F",
    "#4DA3F7",
    "#22D3EE",
    "#3BD67A",
    "#2FE0C0",
    "#FF7AA2",
    "#FFD43B",
    "#A5F0EB",
    "#F7C6D9",
]

OTHERS_COLOR = "#5E587E"

# Segoe UI Variable is the Windows 11 interface font. The rest are
# fallbacks so the layout stays sensible on other systems.
FONT_FAMILIES = [
    "Segoe UI Variable Text",
    "Segoe UI",
    "Inter",
    "Helvetica Neue",
    "Arial",
]

# The charts summarise the largest categories and fold the rest together,
# so a folder with forty file types still produces a readable picture.
CHART_TOP_CATEGORIES = 10

# Share of the total size at which a category counts as Large or Medium
# in the Category Breakdown table.
LARGE_SHARE = 0.25
MEDIUM_SHARE = 0.05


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
    color: rgba(255, 255, 255, 0.82);
    border: 1px solid transparent;
    border-radius: 14px;
    padding: 12px 14px;
    text-align: left;
    font-size: 14px;
    font-weight: 600;
}

QPushButton#NavButton:hover {
    background: rgba(255, 255, 255, 0.07);
}

QPushButton#NavButton:checked {
    color: white;
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.22);
}

QFrame#Card {
    background: @SURFACE@;
    border: 1px solid @BORDER@;
    border-radius: 18px;
}

QFrame#GlassPanel {
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 22px;
}

QFrame#DialogPanel {
    background: @SURFACE@;
    border: 1px solid @BORDER@;
    border-radius: 20px;
}

QFrame#Banner {
    background: rgba(245, 196, 81, 0.10);
    border: 1px solid rgba(245, 196, 81, 0.32);
    border-radius: 14px;
}

QFrame#Banner[tone="success"] {
    background: rgba(52, 211, 153, 0.10);
    border: 1px solid rgba(52, 211, 153, 0.32);
}

QFrame#Banner[tone="error"] {
    background: rgba(255, 107, 122, 0.10);
    border: 1px solid rgba(255, 107, 122, 0.34);
}

QFrame#SessionCard {
    background: rgba(255, 255, 255, 0.055);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 16px;
}

QFrame#SessionCard:hover {
    background: rgba(255, 255, 255, 0.085);
}

QFrame#ProblemPanel {
    background: rgba(245, 196, 81, 0.07);
    border: 1px solid rgba(245, 196, 81, 0.24);
    border-radius: 14px;
}

QLabel#NumberBadge {
    color: @TEXT@;
    background: rgba(255, 255, 255, 0.08);
    border-radius: 16px;
}

QPushButton#DetailsButton {
    color: @MUTED@;
    background: transparent;
    border: 1px solid transparent;
    border-radius: 12px;
    padding: 6px 10px;
}

QPushButton#DetailsButton:hover,
QPushButton#DetailsButton:checked {
    color: @TEXT@;
    background: rgba(255, 255, 255, 0.08);
}

QPushButton#AccentSmall {
    color: @ACCENT_SOFT@;
    background: rgba(124, 92, 255, 0.18);
    border: 1px solid rgba(185, 164, 255, 0.28);
    border-radius: 12px;
    padding: 6px 14px;
    font-weight: 700;
}

QPushButton#AccentSmall:hover {
    color: white;
    background: rgba(124, 92, 255, 0.34);
}

QPushButton#AccentSmall:disabled {
    color: @FAINT@;
    background: transparent;
    border: 1px solid @BORDER@;
}

QPushButton#Primary {
    color: white;
    border: none;
    border-radius: 14px;
    padding: 11px 22px;
    font-weight: 700;
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 @ACCENT@, stop:1 @BLUE@
    );
}

QPushButton#Primary:hover {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #8D72FF, stop:1 #6F9BFF
    );
}

QPushButton#Primary:pressed {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #6A4BEA, stop:1 #4B7BEA
    );
}

QPushButton#Primary:disabled {
    background: @TRACK@;
    color: @FAINT@;
}

QPushButton#Ghost {
    color: @TEXT@;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid @BORDER@;
    border-radius: 14px;
    padding: 10px 18px;
    font-weight: 600;
}

QPushButton#Ghost:hover {
    background: rgba(255, 255, 255, 0.10);
}

QPushButton#Ghost:disabled {
    color: @FAINT@;
    background: transparent;
}

QPushButton#Pill {
    color: @MUTED@;
    background: rgba(255, 255, 255, 0.06);
    border: 1.5px solid transparent;
    border-radius: 16px;
    padding: 7px 20px;
    font-weight: 700;
}

QPushButton#Pill:hover {
    color: @TEXT@;
    background: rgba(255, 255, 255, 0.09);
}

QPushButton#Pill:checked {
    color: white;
    background: rgba(255, 255, 255, 0.10);
    border: 1.5px solid rgba(255, 255, 255, 0.78);
}

QPushButton#IconButton {
    background: rgba(255, 255, 255, 0.06);
    border: none;
    border-radius: 18px;
}

QPushButton#IconButton:hover {
    background: rgba(255, 255, 255, 0.13);
}

QPushButton#IconButton:disabled {
    background: transparent;
}

QPushButton#HeroButton {
    color: #E9E1F7;
    background: @HERO_PURPLE@;
    border: none;
    border-radius: 18px;
    font-size: 24px;
    font-weight: 800;
    padding: 24px;
}

QPushButton#HeroButton:hover {
    background: @HERO_PURPLE_HOVER@;
}

QPushButton#LinkButton {
    color: @WARNING@;
    background: transparent;
    border: none;
    font-weight: 700;
    padding: 4px 6px;
}

QPushButton#LinkButton:hover {
    color: white;
}

QListView {
    background: transparent;
    border: none;
    outline: none;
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
    background: rgba(255, 255, 255, 0.16);
    border-radius: 3px;
    min-height: 40px;
}

QScrollBar::handle:vertical:hover {
    background: rgba(255, 255, 255, 0.30);
}

QScrollBar::add-line, QScrollBar::sub-line {
    width: 0px;
    height: 0px;
}

QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
}
"""


def build_stylesheet() -> str:
    """Fill the stylesheet template with the Theme colours."""
    style = STYLE_TEMPLATE

    for name in dir(Theme):
        if name.isupper():
            style = style.replace(f"@{name}@", getattr(Theme, name))

    return style


def build_dark_palette() -> QPalette:
    """
    A dark palette for anything the stylesheet does not reach, such as
    the background flash before a window paints for the first time.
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
    palette.setColor(QPalette.ColorRole.Highlight, QColor(Theme.ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("white"))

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


def apply_windows_dark_title_bar(widget: QWidget) -> None:
    """
    Ask Windows 10 and 11 to draw this window's title bar in dark mode.

    This only changes how the frame looks. Any failure, including running
    on another operating system, is ignored.
    """
    if sys.platform != "win32":
        return

    try:
        import ctypes

        hwnd = int(widget.winId())
        enabled = ctypes.c_int(1)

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


def category_color(index: int) -> str:
    """
    Return a distinct colour for the category at a rank.

    The first twelve come from the hand-picked palette. Beyond that, hues
    are spread with the golden ratio so no two categories share a colour.
    """
    if index < len(CHART_COLORS):
        return CHART_COLORS[index]

    hue = (0.13 + index * 0.618034) % 1.0
    return QColor.fromHsvF(hue, 0.55, 0.95).name()


def build_category_stats(file_plan: list[dict]) -> list[dict]:
    """
    Summarise a scan plan by category: file count, total size, share.

    The result is sorted largest first and each category gets a colour,
    so every chart on the analysis page uses the same colour for it.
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

    for index, row in enumerate(rows):
        row["color"] = category_color(index)

    return rows


def fold_small_categories(rows: list[dict], key: str) -> list[dict]:
    """Keep the top categories and combine the rest into 'Others'."""
    ordered = sorted(rows, key=lambda row: -row[key])

    if len(ordered) <= CHART_TOP_CATEGORIES:
        return ordered

    kept = ordered[: CHART_TOP_CATEGORIES - 1]
    rest = ordered[CHART_TOP_CATEGORIES - 1:]

    kept.append(
        {
            "name": f"Others ({len(rest)})",
            "files": sum(row["files"] for row in rest),
            "size": sum(row["size"] for row in rest),
            "share": sum(row["share"] for row in rest),
            "color": OTHERS_COLOR,
        }
    )

    return kept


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


def make_icon(name: str, color: str, size: int = 20) -> QIcon:
    """Render a painted icon into a QIcon for buttons."""
    ratio = 2
    pixmap = QPixmap(size * ratio, size * ratio)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    paint_icon(painter, name, QRectF(0, 0, size * ratio, size * ratio), color)
    painter.end()

    pixmap.setDevicePixelRatio(ratio)
    return QIcon(pixmap)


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


class LogoMark(QWidget):
    """The Sorting Machine mark: three sorted bars in a rounded square."""

    def __init__(self, size: int = 36, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect())
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        gradient.setColorAt(0, QColor(Theme.BLUE))
        gradient.setColorAt(1, QColor(Theme.ACCENT))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(rect, rect.width() * 0.3, rect.width() * 0.3)

        painter.setBrush(QColor(255, 255, 255, 235))
        unit = rect.width() / 36.0
        bar_height = 4.2 * unit

        for index, width in enumerate((20, 14, 8)):
            painter.drawRoundedRect(
                QRectF(
                    8 * unit,
                    (10 + index * 6.6) * unit,
                    width * unit,
                    bar_height,
                ),
                bar_height / 2,
                bar_height / 2,
            )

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
    icon_color: str = Theme.TEXT,
) -> QPushButton:
    """Create a rounded button. kind is Primary, Ghost, or Pill."""
    button = QPushButton(text)
    button.setObjectName(kind)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFont(make_font(13, QFont.Weight.DemiBold))

    if icon:
        button.setIcon(make_icon(icon, icon_color, 18))
        button.setIconSize(QSize(18, 18))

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
    """Large text filled with the blue-to-violet title gradient."""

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

    def set_value(self, text: str) -> None:
        self.value.setText(text)


class ProgressTrack(QWidget):
    """
    A rounded progress bar that glides between real progress values.

    The animation only smooths the movement from one real value to the
    next. It never runs ahead of the actual work. Indeterminate mode shows
    a sliding segment when the total amount of work is not known yet.
    """

    def __init__(self, height: int = 10, parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._value = 0.0
        self._first = QColor(Theme.ACCENT)
        self._second = QColor(Theme.BLUE)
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

    value = Property(float, _get_value, _set_value)

    def set_target(self, target: float, animate: bool = True) -> None:
        """
        Move towards a real progress value from 0 to 100.

        Small steps are applied directly. Only a visible jump glides. An
        animation runs Python code on every frame, and during a long sort
        that would compete with the worker thread and slow the work down.
        """
        self._animation.stop()

        if not animate or abs(float(target) - self._value) < 4:
            self._set_value(target)
            return

        self._animation.setStartValue(self._value)
        self._animation.setEndValue(float(target))
        self._animation.start()

    def set_colors(self, first: str, second: Optional[str] = None) -> None:
        self._first = QColor(first)
        self._second = QColor(second or first)
        self.update()

    def set_indeterminate(self, enabled: bool) -> None:
        self._indeterminate = enabled
        if enabled:
            self._spinner.start()
        else:
            self._spinner.stop()
        self.update()

    def _advance(self) -> None:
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

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y() or event.angleDelta().x()
        bar = self.horizontalScrollBar()
        bar.setValue(bar.value() - delta)
        event.accept()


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

    def set_header(self, text: str, icon: Optional[str] = None, color: str = Theme.MUTED) -> None:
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

    STYLES = {
        "info": ("check", Theme.SUCCESS, "Sorting Machine"),
        "question": ("transfer", Theme.ACCENT_SOFT, "Please confirm"),
        "warning": ("warning", Theme.WARNING, "Heads up"),
        "error": ("error", Theme.DANGER, "Something went wrong"),
    }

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
        icon, color, header = self.STYLES.get(kind, self.STYLES["info"])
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
                f"color: {Theme.MUTED}; background: rgba(255,255,255,0.04);"
                "border-radius: 12px; padding: 10px 12px;"
            )
            scroll = make_scroll_area(details_label)
            scroll.setMaximumHeight(170)
            self.body.addWidget(scroll)

        buttons = QHBoxLayout()
        buttons.addStretch()

        if cancel_text:
            cancel = make_button(cancel_text, "Ghost")
            cancel.clicked.connect(self.reject)
            buttons.addWidget(cancel)

        confirm = make_button(confirm_text, "Primary")
        confirm.setDefault(True)
        confirm.clicked.connect(self.accept)
        buttons.addWidget(confirm)

        self.body.addSpacing(4)
        self.body.addLayout(buttons)
        confirm.setFocus()

    @classmethod
    def ask(
        cls,
        parent,
        title: str,
        message: str,
        confirm_text: str = "Continue",
        details: str = "",
    ) -> bool:
        """Ask a yes-or-no question. Returns True when confirmed."""
        dialog = cls(parent, "question", title, message, details, confirm_text, "Cancel")
        return dialog.exec() == QDialog.DialogCode.Accepted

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
        cls(parent, kind, title, message, details).exec()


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

    STATE_COLORS = {
        "running": (Theme.ACCENT, Theme.BLUE),
        "paused": (Theme.WARNING, Theme.WARNING),
        "done": (Theme.SUCCESS, Theme.SUCCESS),
        "warning": (Theme.WARNING, Theme.WARNING),
        "error": (Theme.DANGER, Theme.DANGER),
    }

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

    def set_scanning(self, found: int) -> None:
        """Show an open-ended scan where the total is not known yet."""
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
        self.track.set_target(percent)
        self._last_percent = percent
        self.headline.setText(headline_html(f"{percent}%", "Completed"))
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
            self.track.set_colors(*self.STATE_COLORS["paused"])
            self.action_button.setIcon(make_icon("play", Theme.TEXT, 16))
            self.action_button.setToolTip("Resume")
            self.set_header(self._paused_header, "pause", Theme.WARNING)
            self.detail_secondary.setText(
                "Paused. Files stay exactly where they are until you resume."
            )
        else:
            self._running_since = self._clock.elapsed()
            self.track.set_colors(*self.STATE_COLORS["running"])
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
        self.track.set_colors(*self.STATE_COLORS.get(state, self.STATE_COLORS["done"]))

        if state == "done":
            self.track.set_target(100)
            self.headline.setText(headline_html("100%", "Completed"))

        self.set_header(header, icon, color)
        self.subtitle.setText(self._subtitle_base)
        self.action_button.setVisible(False)
        self.detail_secondary.setVisible(False)
        self.route.setVisible(False)
        self.current_value.setVisible(False)

        self.summary.setText(summary_html)
        self.summary.setVisible(True)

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
        self.track.set_colors(*self.STATE_COLORS["done"])
        self.track.set_target(100)
        self.headline.setText(headline_html("100%", "Completed"))
        self.detail_primary.setText(message)
        self.set_header("Up to date", "check", Theme.SUCCESS)

        QTimer.singleShot(delay_ms, self.accept)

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
        self.track.set_target(percent)
        self._last_percent = percent
        self.headline.setText(headline_html(f"{percent}%", "Completed"))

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

class HorizontalBarChart(QWidget):
    """Size by Category: one rounded bar per category on a size axis."""

    ROW_HEIGHT = 26
    AXIS_HEIGHT = 30

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[dict] = []
        self._label_width = 0
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_rows(self, rows: list[dict]) -> None:
        self._rows = list(rows)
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
            painter.setPen(QPen(with_alpha("#FFFFFF", 14), 1))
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

            width = plot_width * row["size"] / top_value
            width = max(3.0, width) if row["size"] > 0 else 2.0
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


class DonutChart(QWidget):
    """Files by Category: a ring split by file count, with a legend."""

    LEGEND_ROW = 22

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[dict] = []
        self._ring = QRectF()
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_rows(self, rows: list[dict]) -> None:
        self._rows = [row for row in rows if row["files"] > 0]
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

        # Slices, clockwise from the top. A hair of overlap hides seams.
        start = 90.0
        for index, row in enumerate(self._rows):
            span = 360.0 * row["files"] / total
            overlap = 0.6 if index < len(self._rows) - 1 else 0.0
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
            f"{total:,}",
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


class BreakdownTable(QWidget):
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
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_rows(self, rows: list[dict]) -> None:
        self._rows = list(rows)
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

        painter.setPen(QPen(with_alpha("#FFFFFF", 22), 1))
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

            if row["size"] > 0:
                fill = QRectF(bar_left, middle - 4, max(8.0, bar_width * row["size"] / largest), 8)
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
            painter.setPen(QColor(color))
            painter.drawText(pill, int(Qt.AlignmentFlag.AlignCenter), status)

            if index < len(self._rows) - 1:
                painter.setPen(QPen(with_alpha("#FFFFFF", 12), 1))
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

        return None


def paint_card_background(painter: QPainter, rect: QRectF, hovered: bool) -> None:
    """The translucent rounded card used for list items."""
    path = QPainterPath()
    path.addRoundedRect(rect, 16, 16)
    painter.fillPath(path, QColor(255, 255, 255, 24 if hovered else 15))
    painter.setPen(QPen(QColor(255, 255, 255, 20), 1))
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
    painter.setPen(QColor(color))
    painter.drawText(pill, int(Qt.AlignmentFlag.AlignCenter), text)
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
        paint_card_background(painter, card, hovered)

        paint_icon(painter, "file", QRectF(card.left() + 18, card.top() + 15, 20, 20), Theme.ACCENT_SOFT)

        pill_font = make_font(11.5, QFont.Weight.Bold)
        pill = paint_pill(
            painter,
            card.right() - 16,
            card.top() + 25,
            item["category"],
            CATEGORY_COLOR_CACHE.get(item["category"], Theme.ACCENT_SOFT),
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
        f"color: {color}; background: {css_rgba(color, 0.16)};"
        "border-radius: 12px; padding: 0px 12px;"
    )
    return pill


def undo_status_color(status: str) -> str:
    if status.startswith("Fully"):
        return Theme.SUCCESS
    if status.startswith("Partially"):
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
            noun = "folder" if code.startswith("folder_") else "file"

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
        paint_card_background(painter, card, bool(option.state & QStyle.StateFlag.State_MouseOver))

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
                    "detail": "",
                    "first_label": "In Archives",
                    "first": item["archived"],
                    "second_label": "Original spot",
                    "second": item["original"],
                    "tooltip": f"{problem_text(item['code'])[1]}\n\nIn Archives: {item['archived']}\nOriginal spot: {item['original']}",
                })

        view, model = make_card_list(ProblemListDelegate)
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
            lines.append(f"    In Archives:   {item['archived']}")
            lines.append(f"    Original spot: {item['original']}")
            lines.append(f"    What to do:    {fix}")
        return "\n".join(lines)

    def report_text(self) -> str:
        return self._report

    def _copy_report(self) -> None:
        QApplication.clipboard().setText(self._report)
        self.copy_button.setText("Copied")
        QTimer.singleShot(1500, lambda: self.copy_button.setText("Copy report"))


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
                painter.setBrush(QColor(255, 255, 255, 18))
            else:
                painter.setBrush(with_alpha(color, 36))
            painter.drawRoundedRect(rect, self.CHIP_HEIGHT / 2, self.CHIP_HEIGHT / 2)
            painter.setPen(QColor(color))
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
            self.undo_button = make_button("Undo", "AccentSmall", "undo", Theme.ACCENT_SOFT)
            self.undo_button.setToolTip("Put this session's files back where they came from")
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
        self.set_expanded(expanded, emit=False)

    def is_expanded(self) -> bool:
        return not self.details.isHidden()

    def set_expanded(self, expanded: bool, emit: bool = True) -> None:
        self.details.setVisible(expanded)
        self.details_button.setChecked(expanded)
        self.details_button.setText("Hide" if expanded else "Details")
        self.details_button.setIcon(
            make_icon("chevron_up" if expanded else "chevron_down", Theme.MUTED, 16)
        )
        if emit:
            self.toggled.emit(self.batch_id, expanded)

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
    view.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    view.setResizeMode(QListView.ResizeMode.Adjust)
    view.setUniformItemSizes(False)
    view.viewport().setAutoFillBackground(False)
    view.verticalScrollBar().setSingleStep(24)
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
        glow.setColorAt(0, with_alpha(Theme.GLOW, 46))
        glow.setColorAt(1, with_alpha(Theme.GLOW, 0))
        painter.fillRect(rect, glow)
        painter.end()


class Sidebar(QFrame):
    """Navigation on the left, in the style of the Activity reference."""

    page_requested = Signal(int)

    PAGES = (
        ("Organize", "sparkle"),
        ("Analysis", "chart"),
        ("Activity", "clock"),
        ("Undo History", "undo"),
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
        names.addWidget(make_label("Sorting Machine", 15.5, QFont.Weight.Bold, "white"))
        names.addWidget(make_label("Offline file organizer", 11.5, color="rgba(255,255,255,0.62)"))
        brand.addLayout(names)
        brand.addStretch()

        layout.addLayout(brand)
        layout.addSpacing(30)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: list[QPushButton] = []

        for index, (title, icon) in enumerate(self.PAGES):
            button = QPushButton(f"   {title}")
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setIcon(make_icon(icon, "#FFFFFF", 20))
            button.setIconSize(QSize(20, 20))
            button.clicked.connect(lambda _=False, page=index: self.page_requested.emit(page))
            self.group.addButton(button, index)
            self.buttons.append(button)
            layout.addWidget(button)

        layout.addStretch()
        layout.addWidget(make_label(f"Version {APP_VERSION}", 11.5, color="rgba(255,255,255,0.45)"))
        self.buttons[0].setChecked(True)

    def set_current(self, index: int) -> None:
        self.buttons[index].setChecked(True)


class DropZone(QWidget):
    """The DRAG & DROP area. It can also be clicked to browse."""

    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active = False
        self._hovered = False
        self.setFixedSize(440, 240)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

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
            painter.setBrush(QColor(255, 255, 255, 34 if self._hovered else 24))
            painter.setPen(Qt.PenStyle.NoPen)

        painter.drawRoundedRect(rect, 20, 20)

        ink = "#D4D0DE"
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

        self.or_label = make_label("OR", 15, QFont.Weight.DemiBold, "#E8E6EE", Qt.AlignmentFlag.AlignHCenter)

        self.drop_zone = DropZone()
        self.drop_zone.clicked.connect(self.choose_requested.emit)

        self.message = make_label("", 13, color=Theme.MUTED, align=Qt.AlignmentFlag.AlignHCenter, wrap=True)
        self.message.setFixedWidth(440)
        self.message.setVisible(False)

        column.addWidget(self.choose_button, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addWidget(self.or_label)
        column.addWidget(self.drop_zone, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addWidget(self.message, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addStretch()

        layout.addLayout(column, 48)

    def show_message(self, text: str, color: str = Theme.MUTED) -> None:
        self.message.setText(text)
        self.message.setStyleSheet(f"color: {color}; background: transparent;")
        self.message.setVisible(bool(text))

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
        painter.setBrush(QColor(Theme.HERO_PURPLE))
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
        painter.setBrush(QColor(Theme.HERO_LAVENDER))
        painter.drawRoundedRect(mark, 20, 20)
        painter.setBrush(QColor(Theme.HERO_PURPLE))
        for index, bar in enumerate((34, 24, 14)):
            painter.drawRoundedRect(
                QRectF(mark.left() + 15, mark.top() + 17 + index * 11, bar, 7),
                3.5,
                3.5,
            )

        painter.setFont(title_font)
        painter.setPen(QColor(Theme.HERO_LAVENDER))
        text_top = top + mark_size + 18
        for index, word in enumerate(("Sorting", "Machine")):
            painter.drawText(
                QRectF(0, text_top + index * line_height, area_width, line_height),
                int(Qt.AlignmentFlag.AlignCenter),
                word,
            )

        painter.setFont(make_font(13))
        painter.setPen(with_alpha(Theme.HERO_LAVENDER, 170))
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
        self.start_button = make_button("Start Sorting", "Primary", "sparkle", "#FFFFFF")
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

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_overview())

        self.files_view, self.files_model = make_card_list(FileCardDelegate)
        self.stack.addWidget(self.files_view)
        layout.addWidget(self.stack, 1)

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
        button = make_button("Choose a folder", "Primary", "folder", "#FFFFFF")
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
        self.stack.setCurrentIndex(index)

    def has_content(self) -> bool:
        return self.root_stack.currentIndex() == 1

    def _fill(self, folder: Path, items: list[dict]) -> int:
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

        self.size_card.set_value(format_size(total_size))
        self.files_card.set_value(f"{len(items):,}")
        self.categories_card.set_value(str(len(stats)))

        self.bar_chart.set_rows(fold_small_categories(stats, "size"))
        self.donut_chart.set_rows(fold_small_categories(stats, "files"))
        self.breakdown.set_rows(stats)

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
        self.start_button.setIcon(make_icon(icon, "#FFFFFF" if enabled else Theme.FAINT, 18))

    # ---------------------------------------------------------------- states

    def load(self, folder: Path, file_plan: list[dict], errors: list[str], cancelled: bool) -> None:
        """Show the plan from a finished scan. Nothing has moved yet."""
        categories = self._fill(folder, file_plan)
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

    # ---------------------------------------------------------------- state

    def set_refreshing(self, refreshing: bool) -> None:
        self.refresh_button.setEnabled(not refreshing)
        self.refresh_button.setText("Refreshing..." if refreshing else "Refresh")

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
        self._apply_filter(keep_position=self._loaded_once)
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
        self._apply_filter(keep_position=False)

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
        # view starts there. A refresh keeps the reader where they were.
        if keep_position and not was_at_bottom:
            QTimer.singleShot(0, lambda: bar.setValue(previous))
        else:
            QTimer.singleShot(0, lambda: bar.setValue(bar.maximum()))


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

    def __init__(self):
        super().__init__()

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

        self._build_ui()
        apply_windows_dark_title_bar(self)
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

        self.pages = QStackedWidget()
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
        self.pages.setCurrentIndex(index)
        self.sidebar.set_current(index)

    # -------------------------------------------------------------------------
    # STATE CHECKS
    # -------------------------------------------------------------------------

    def operation_is_running(self) -> bool:
        return self.worker is not None and self.worker.isRunning()

    def reverse_is_running(self) -> bool:
        return self.reverse_worker is not None and self.reverse_worker.isRunning()

    def history_is_running(self) -> bool:
        return self.history_worker is not None and self.history_worker.isRunning()

    def busy(self) -> bool:
        return self.operation_is_running() or self.reverse_is_running()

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

    def begin_scan(self, folder: Path) -> None:
        """Scan a folder in the background. Nothing is moved by a scan."""
        if self.busy():
            return

        if not folder.exists() or not folder.is_dir():
            NoticeDialog.inform(self, "warning", "Folder not found", "Please choose an existing folder.")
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

        self.file_plan = files
        self.scan_errors = errors
        self.scan_cancelled = cancelled
        folder = self.selected_folder

        if not files:
            if cancelled:
                text = "The scan was cancelled before any files were found."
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

        self.analysis.load(folder, files, errors, cancelled)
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

    def start_sorting(self) -> None:
        if not self.file_plan or self.selected_folder is None or self.busy():
            return

        folder = self.selected_folder
        count = len(self.file_plan)
        total_bytes = sum(int(item.get("size", 0) or 0) for item in self.file_plan)

        confirmed = NoticeDialog.ask(
            self,
            "Start sorting?",
            (
                f"{count:,} files ({format_size(total_bytes)}) will be moved into "
                f"extension folders inside “{folder_display_name(folder)}”.\n\n"
                "•  The preview has not changed anything yet.\n"
                "•  Existing files are never overwritten. Clashing names get a number.\n"
                f"•  Empty folders are moved into {ARCHIVE_FOLDER_NAME}.\n"
                "•  You can undo this session afterwards."
            ),
            "Start Sorting",
        )

        if not confirmed:
            return

        # Running totals let the dialog show bytes processed per file.
        prefix = [0]
        for item in self.file_plan:
            prefix.append(prefix[-1] + int(item.get("size", 0) or 0))
        self._sort_prefix_sizes = prefix
        self._sort_total_bytes = total_bytes

        self.operation = "sort"
        worker = SortWorker(self.file_plan, folder)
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
            self.analysis.show_sorted(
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
            self.analysis.show_sort_error(message)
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

        if not moves and not archived_folders:
            NoticeDialog.inform(
                self, "info", "Nothing left to undo",
                "Every file from this session has already been put back.",
            )
            self.refresh_history()
            return

        session = next((item for item in self.sessions if item["batch_id"] == batch_id), None)
        folder_name = session["selected_folder"] if session else "the original folders"
        title = (
            f"Undo session {session['number']} \u00b7 {folder_name}?"
            if session else "Undo this session?"
        )

        lines = [
            f"{plural(len(moves), 'file')} will go back to their original locations.",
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

        if not NoticeDialog.ask(self, title, "\n".join(lines), "Undo Session"):
            return

        worker = ReverseSortWorker(DATABASE_PATH, moves, archived_folders, batch_id)
        self.reverse_worker = worker
        self._undo_batch_id = batch_id
        self._undo_problem_counts = {}

        dialog = OperationDialog(
            self,
            header="Undoing sorting",
            paused_header="Undo paused",
            subtitle_html=(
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
                "Why some files were not restored</div>"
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
        elif failed:
            state, header = "warning", "Undo finished with problems"
        else:
            state, header = "done", "Undo complete"

        if self.op_dialog is not None:
            self.op_dialog.finish(state, header, html)

        if self._undo_batch_id is not None and self._undo_batch_id == self.analysis_batch_id:
            self.analysis.mark_undone(complete=restored > 0 and not failed and not cancelled)

        self.refresh_history()

    def show_undo_problems(self, batch_id: str) -> None:
        """Open the list of every file and folder an undo left behind."""
        session = next((item for item in self.sessions if item["batch_id"] == batch_id), None)

        if session is None or not session.get("problems"):
            NoticeDialog.inform(self, "info", "Nothing left behind", "Every file from this session is back.")
            return

        ProblemsDialog(self, session).exec()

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
    app.setStyle("Fusion")
    app.setPalette(build_dark_palette())
    app.setFont(make_font(13))
    app.setStyleSheet(build_stylesheet())

    window = SortingMachine()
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
