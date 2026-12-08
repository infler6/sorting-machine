"""
SORTING MACHINE 3.7
A Windows offline file organizer built with Python and PySide6.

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
10. Undo the latest sorting batch.
11. Restore files to their original locations.
12. Remove only empty destination folders that the sorter created.
13. Preserve pre-existing and non-empty folders.
14. Keep the interface responsive during scanning and sorting.
15. Move every empty folder in the root into one Archives folder.
16. Move archived folders back to their original locations during undo.

IMPORTANT
=========
Keep this file beside sorting_history.db.
Do not delete sorting_history.db if you want to preserve old history.
Test with copies of files before using important personal folders.

Run:
    python main.py
"""

from __future__ import annotations

import os
import sys
import shutil
import sqlite3
import threading
import uuid

from pathlib import Path
from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFileDialog,
    QMessageBox,
    QDialog,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QHeaderView,
    QTabWidget,
    QProgressBar,
    QFrame,
    QAbstractItemView,
    QSizePolicy,
)


# =============================================================================
# APPLICATION CONSTANTS
# =============================================================================

APP_NAME = "Sorting Machine"
APP_VERSION = "3.7"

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

PREVIEW_HEADERS = [
    "File Name",
    "Extension Folder",
    "Current Location",
    "New Location",
]

HISTORY_HEADERS = [
    "File Name",
    "Original Location",
    "Destination",
    "Date",
    "Status",
]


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


def make_read_only_table_item(value: str) -> QTableWidgetItem:
    """Create a non-editable table cell."""
    item = QTableWidgetItem(value)
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    return item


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

                        files.append(
                            {
                                "source": str(source),
                                "destination": str(destination),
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

    progress = Signal(int, int, str)
    completed = Signal(int, int, int, object, bool, str)
    failed = Signal(str)

    def __init__(
        self,
        file_plan: list[dict[str, str]],
        selected_root: Path,
    ):
        super().__init__()
        self.file_plan = list(file_plan)
        self.selected_root = Path(selected_root)
        self.cancel_event = threading.Event()

    def request_cancel(self) -> None:
        """Request cancellation between file operations."""
        self.cancel_event.set()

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

                self.progress.emit(
                    100,
                    len(self.file_plan),
                    f"Archived empty folder: {folder.name}",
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
                    source.name,
                )

            # Archiving runs only after a complete sorting pass. A
            # cancelled run leaves every folder exactly where it is.
            if not cancelled:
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

    progress = Signal(int, int, str)
    completed = Signal(int, int, int, int, bool)
    failed = Signal(str)

    def __init__(
        self,
        database_path: Path,
        moves: list[tuple],
        archived_folders: Optional[list[tuple]] = None,
    ):
        super().__init__()
        self.database_path = Path(database_path)
        self.moves = list(moves)
        self.archived_folders = list(archived_folders or [])
        self.cancel_event = threading.Event()

    def request_cancel(self) -> None:
        """Request cancellation between file restores."""
        self.cancel_event.set()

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
                if self.cancel_event.is_set():
                    cancelled = True
                    break

                record_id, original_text, destination_text, created_folder = move
                original = Path(original_text)
                destination = Path(destination_text)

                try:
                    if not destination.exists() or not destination.is_file():
                        failed += 1
                    elif original.exists():
                        # Never overwrite a file already at the original path.
                        failed += 1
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

                        if created_folder:
                            folders_to_cleanup.add(destination.parent)

                except (OSError, shutil.Error, sqlite3.Error):
                    failed += 1

                percentage = int(((index + 1) / total) * 100) if total else 100
                self.progress.emit(
                    percentage,
                    index + 1,
                    destination.name,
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
# REVERSE-SORTING PROGRESS DIALOG
# =============================================================================

class ReverseSortingDialog(QDialog):
    """Small modal progress window shown while files are being restored."""

    cancel_requested = Signal()

    def __init__(self, total_files: int, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Reverse Sorting")
        self.setFixedSize(440, 190)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Reversing file sorting")
        title.setStyleSheet(
            "font-size: 19px; font-weight: bold; color: #172033;"
        )

        self.message_label = QLabel(
            f"Restoring {total_files} files to their original locations..."
        )
        self.message_label.setWordWrap(True)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")

        self.detail_label = QLabel("Preparing reverse sorting...")
        self.progress_bar.setRange(0, 0)
        self.detail_label.setStyleSheet("color: #64748b;")

        self.cancel_button = QPushButton("Cancel Reverse Sorting")
        self.cancel_button.clicked.connect(self._request_cancel)

        layout.addWidget(title)
        layout.addWidget(self.message_label)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.detail_label)
        layout.addWidget(self.cancel_button)

        self._allow_close = False

    def _request_cancel(self) -> None:
        self.cancel_button.setEnabled(False)
        self.detail_label.setText(
            "Cancellation requested. Finishing the current file..."
        )
        self.cancel_requested.emit()

    def update_progress(
        self,
        percentage: int,
        completed: int,
        filename: str,
    ) -> None:
        if self.progress_bar.minimum() == 0 and self.progress_bar.maximum() == 0:
            self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(percentage)
        self.detail_label.setText(
            f"Restored/processed {completed} files — {filename}"
        )

    def finish_dialog(self) -> None:
        self._allow_close = True
        self.accept()

    def closeEvent(self, event) -> None:
        if not self._allow_close:
            event.ignore()
            return
        event.accept()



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

            total = len(records)
            batches: dict[str, list[tuple]] = {}

            for index, record in enumerate(records, start=1):
                batch_id = record[7]
                batches.setdefault(batch_id, []).append(record)

                percent = int(index * 100 / total) if total else 100
                if index == total or index % max(1, total // 100) == 0:
                    self.progress.emit(
                        percent, index, f"Reading {record[1]}"
                    )

            # Oldest sorting session first.
            ordered = sorted(
                batches.items(),
                key=lambda item: min(
                    (row[4] for row in item[1]), default=""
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

                sessions.append({
                    "archived_total": archived_info.get("total", 0),
                    "archived_still_archived": archived_info.get(
                        "still_archived", 0
                    ),
                    "batch_id": batch_id,
                    "selected_path": root_path,
                    "selected_folder": Path(root_path).name if root_path else "Unknown folder",
                    "total_files": total_files,
                    "session_date": min(
                        (row[4] for row in batch_records), default="Unknown date"
                    ),
                    "undo_status": undo_status,
                    "categories": categories,
                })

                percent = int(session_index * 100 / batch_count) if batch_count else 100
                self.progress.emit(
                    percent, session_index,
                    f"Organising session {session_index} of {batch_count}"
                )

            latest = connection.execute(
                """
                SELECT 1 FROM sorting_history
                WHERE undone = 0
                ORDER BY id DESC LIMIT 1
                """
            ).fetchone() is not None

            self.completed.emit(sessions, latest)

        except Exception as error:
            self.failed.emit(str(error))
        finally:
            if connection is not None:
                connection.close()


class HistoryRefreshDialog(QDialog):
    """Animated refresh popup with live percentage and activity text."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Refreshing History")
        self.setFixedSize(460, 215)
        self.setModal(True)
        self.setWindowFlags(
            self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(13)

        title = QLabel("Refreshing your history")
        title.setStyleSheet(
            "font-size: 20px; font-weight: 800; color: #eaf2ff;"
        )

        self.subtitle = QLabel("Preparing your sorting timeline...")
        self.subtitle.setStyleSheet("font-size: 12px; color: #a9bbd5;")

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(True)
        self.progress.setFormat("Loading...")
        self.progress.setFixedHeight(18)

        self.percent_label = QLabel("PLEASE WAIT")
        self.percent_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.percent_label.setStyleSheet(
            "font-size: 11px; letter-spacing: 2px; "
            "font-weight: bold; color: #8bb8ff;"
        )

        self.activity_label = QLabel("Connecting to local history database")
        self.activity_label.setStyleSheet("font-size: 11px; color: #91a4bf;")

        layout.addWidget(title)
        layout.addWidget(self.subtitle)
        layout.addSpacing(5)
        layout.addWidget(self.progress)
        layout.addWidget(self.percent_label)
        layout.addWidget(self.activity_label)

        self.setStyleSheet("""
            QDialog {
                background: #101827;
                border: 1px solid #30435f;
                border-radius: 16px;
            }
            QProgressBar {
                background: #26364d;
                color: white;
                border: none;
                border-radius: 8px;
                text-align: center;
                font-size: 10px;
            }
            QProgressBar::chunk {
                border-radius: 8px;
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #3b82f6, stop:0.5 #8b5cf6, stop:1 #22d3ee
                );
            }
        """)

        self._dots = 0
        self._dot_timer = QTimer(self)
        self._dot_timer.timeout.connect(self._animate_dots)
        self._dot_timer.start(320)

    def _animate_dots(self):
        self._dots = (self._dots + 1) % 4
        self.subtitle.setText(
            "Preparing your sorting timeline" + ("." * self._dots)
        )

    def update_progress(self, percentage: int, count: int, message: str):
        if self.progress.minimum() == 0 and self.progress.maximum() == 0:
            self.progress.setRange(0, 100)
        self.progress.setValue(percentage)
        self.progress.setFormat(f"{percentage}%")
        self.percent_label.setText(f"{percentage:02d}% COMPLETE")
        self.activity_label.setText(message)

    def finish(self):
        self._dot_timer.stop()
        self.accept()


# =============================================================================
# MAIN WINDOW
# =============================================================================

class SortingMachine(QMainWindow):
    """Main application window."""

    def __init__(self):
        super().__init__()

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1280, 800)
        self.setMinimumSize(950, 620)

        self.database = DatabaseManager()

        self.selected_folder: Optional[Path] = None
        self.file_plan: list[dict[str, str]] = []

        self.worker: Optional[QThread] = None
        self.operation: Optional[str] = None
        self.reverse_worker: Optional[ReverseSortWorker] = None
        self.reverse_dialog: Optional[ReverseSortingDialog] = None
        self.history_worker: Optional[HistoryRefreshWorker] = None
        self.history_dialog: Optional[HistoryRefreshDialog] = None
        self._history_refresh_pending = False

        self._build_ui()
        self._apply_styles()
        self.refresh_history()

    # -------------------------------------------------------------------------
    # BUILD MAIN INTERFACE
    # -------------------------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(22, 18, 22, 18)
        main_layout.setSpacing(12)

        main_layout.addLayout(self._build_header())

        self.tabs = QTabWidget()

        self.dashboard_tab = QWidget()
        self.history_tab = QWidget()

        self.tabs.addTab(self.dashboard_tab, "Dashboard")
        self.tabs.addTab(self.history_tab, "Sorting History")

        main_layout.addWidget(self.tabs)

        self._build_dashboard()
        self._build_history()

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()

        title = QLabel("SORTING MACHINE")
        title.setStyleSheet(
            "font-size: 25px; font-weight: 800;"
        )

        version = QLabel("OFFLINE FILE ORGANIZER")
        version.setStyleSheet(
            "font-size: 11px; color: #64748b; font-weight: bold;"
        )

        header.addWidget(title)
        header.addStretch()
        header.addWidget(version)

        return header

    # -------------------------------------------------------------------------
    # BUILD DASHBOARD
    # -------------------------------------------------------------------------

    def _build_dashboard(self) -> None:
        layout = QVBoxLayout(self.dashboard_tab)
        layout.setContentsMargins(14, 18, 14, 14)
        layout.setSpacing(10)

        heading = QLabel("File Sorting Dashboard")
        heading.setStyleSheet(
            "font-size: 25px; font-weight: bold;"
        )

        description = QLabel(
            "Select a folder, review the preview, and organise files safely."
        )

        layout.addWidget(heading)
        layout.addWidget(description)

        card_grid = QGridLayout()
        card_grid.setSpacing(10)

        self.found_card = self._create_stat_card("FILES FOUND", "0")
        self.moved_card = self._create_stat_card("FILES MOVED", "0")
        self.failed_card = self._create_stat_card("FAILED", "0")

        card_grid.addWidget(self.found_card, 0, 0)
        card_grid.addWidget(self.moved_card, 0, 1)
        card_grid.addWidget(self.failed_card, 0, 2)

        layout.addLayout(card_grid)

        folder_title = QLabel("Selected Folder")
        folder_title.setStyleSheet("font-weight: bold;")

        self.folder_label = QLabel("No folder selected")
        self.folder_label.setWordWrap(True)
        self.folder_label.setMinimumHeight(42)
        self.folder_label.setStyleSheet(
            "background: white; padding: 12px;"
            "border: 1px solid #dce2ec; border-radius: 6px;"
        )

        layout.addWidget(folder_title)
        layout.addWidget(self.folder_label)

        action_row = QHBoxLayout()

        self.choose_button = QPushButton("Choose Folder")
        self.choose_button.clicked.connect(self.choose_folder)

        self.scan_button = QPushButton("Scan & Preview")
        self.scan_button.setEnabled(False)
        self.scan_button.clicked.connect(self.start_scan)

        self.sort_button = QPushButton("Start Sorting")
        self.sort_button.setEnabled(False)
        self.sort_button.clicked.connect(self.start_sorting)

        self.cancel_button = QPushButton("Cancel Operation")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_operation)

        action_row.addWidget(self.choose_button)
        action_row.addWidget(self.scan_button)
        action_row.addWidget(self.sort_button)
        action_row.addWidget(self.cancel_button)

        layout.addLayout(action_row)

        self.status_label = QLabel("Choose a folder to get started.")
        self.status_label.setWordWrap(True)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        layout.addWidget(self.status_label)
        layout.addWidget(self.progress_bar)

        preview_heading = QLabel("Sorting Preview")
        preview_heading.setStyleSheet(
            "font-size: 17px; font-weight: bold;"
        )

        layout.addWidget(preview_heading)

        self.preview_table = QTableWidget()
        self.preview_table.setColumnCount(len(PREVIEW_HEADERS))
        self.preview_table.setHorizontalHeaderLabels(PREVIEW_HEADERS)
        self.preview_table.setAlternatingRowColors(True)
        self.preview_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.preview_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        header = self.preview_table.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.Stretch
        )

        layout.addWidget(self.preview_table)

    def _create_stat_card(self, title: str, value: str) -> QFrame:
        card = QFrame()
        card.setObjectName("statCard")

        card_layout = QVBoxLayout(card)

        title_label = QLabel(title)
        title_label.setStyleSheet(
            "font-size: 11px; color: #64748b; font-weight: bold;"
        )

        value_label = QLabel(value)
        value_label.setStyleSheet(
            "font-size: 27px; font-weight: bold;"
        )

        card_layout.addWidget(title_label)
        card_layout.addWidget(value_label)

        card.value_label = value_label
        return card

    # -------------------------------------------------------------------------
    # BUILD HISTORY PAGE
    # -------------------------------------------------------------------------

    def _build_history(self) -> None:
        layout = QVBoxLayout(self.history_tab)
        layout.setContentsMargins(14, 18, 14, 14)
        layout.setSpacing(10)

        heading = QLabel("Sorting Activity")
        heading.setStyleSheet("font-size: 24px; font-weight: bold;")

        description = QLabel(
            "View each sorting session by selected folder, date, and file type. "
            "Expand a session to see its categories."
        )

        self.history_tabs = QTabWidget()

        self.sorted_history_tab = QWidget()
        sorted_layout = QVBoxLayout(self.sorted_history_tab)
        sorted_layout.setContentsMargins(4, 8, 4, 4)

        self.history_tree = QTreeWidget()
        self.history_tree.setColumnCount(4)
        self.history_tree.setHeaderLabels(
            ["Sorting Session / File Type", "Selected Folder", "Files", "Date"]
        )
        self.history_tree.setAlternatingRowColors(True)
        self.history_tree.setRootIsDecorated(True)
        self.history_tree.setUniformRowHeights(True)
        self.history_tree.header().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.history_tree.header().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.history_tree.header().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.history_tree.header().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        sorted_layout.addWidget(self.history_tree)

        self.undo_history_tab = QWidget()
        undo_layout = QVBoxLayout(self.undo_history_tab)
        undo_layout.setContentsMargins(4, 8, 4, 4)

        self.undo_history_tree = QTreeWidget()
        self.undo_history_tree.setColumnCount(4)
        self.undo_history_tree.setHeaderLabels(
            ["Undo History / File Type", "Selected Folder", "Files", "Status / Date"]
        )
        self.undo_history_tree.setAlternatingRowColors(True)
        self.undo_history_tree.setRootIsDecorated(True)
        self.undo_history_tree.setUniformRowHeights(True)
        self.undo_history_tree.header().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.undo_history_tree.header().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.undo_history_tree.header().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.undo_history_tree.header().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        undo_layout.addWidget(self.undo_history_tree)

        self.history_tabs.addTab(self.sorted_history_tab, "Previously Sorted")
        self.history_tabs.addTab(self.undo_history_tab, "Undo History")

        self.undo_button = QPushButton("Undo Latest Sorting")
        self.undo_button.clicked.connect(self.undo_latest)

        self.refresh_button = QPushButton("Refresh History")
        self.refresh_button.clicked.connect(lambda: self.refresh_history(show_dialog=True))

        buttons = QHBoxLayout()
        buttons.addWidget(self.undo_button)
        buttons.addWidget(self.refresh_button)

        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(self.history_tabs)
        layout.addLayout(buttons)

    # -------------------------------------------------------------------------
    # APPLICATION STYLES
    # -------------------------------------------------------------------------

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QWidget {
                background-color: #f4f6fa;
                color: #172033;
                font-family: Arial;
                font-size: 13px;
            }

            QPushButton {
                background-color: white;
                color: #172033;
                border: 1px solid #dce2ec;
                border-radius: 7px;
                padding: 11px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #e8f0ff;
                border-color: #93b4f7;
            }

            QPushButton:disabled {
                background-color: #e2e8f0;
                color: #94a3b8;
            }

            QFrame#statCard {
                background-color: white;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }

            QTabWidget::pane {
                border: 1px solid #e2e8f0;
                background-color: #f4f6fa;
            }

            QTabBar::tab {
                background-color: #e8edf5;
                padding: 12px 20px;
                margin-right: 4px;
                border-radius: 5px;
            }

            QTabBar::tab:selected {
                background-color: #2563eb;
                color: white;
            }

            QTableWidget {
                background-color: white;
                alternate-background-color: #f8fafc;
                gridline-color: #e2e8f0;
                border: 1px solid #e2e8f0;
            }

            QHeaderView::section {
                background-color: #e2e8f0;
                color: #172033;
                padding: 10px;
                border: none;
                font-weight: bold;
            }

            QProgressBar {
                background-color: #e2e8f0;
                border: none;
                border-radius: 5px;
                height: 17px;
                text-align: center;
            }

            QProgressBar::chunk {
                background-color: #2563eb;
                border-radius: 5px;
            }
            """
        )

    # -------------------------------------------------------------------------
    # CHECK WHETHER AN OPERATION IS RUNNING
    # -------------------------------------------------------------------------

    def operation_is_running(self) -> bool:
        return (
            self.worker is not None
            and self.worker.isRunning()
        )

    def set_busy_state(self, busy: bool) -> None:
        self.choose_button.setEnabled(not busy)

        self.scan_button.setEnabled(
            not busy and self.selected_folder is not None
        )

        self.sort_button.setEnabled(
            not busy and bool(self.file_plan)
        )

        self.cancel_button.setEnabled(busy)
        self.tabs.setEnabled(not busy)

    def worker_finished(self) -> None:
        """
        Release the completed worker reference.

        Without clearing this reference, the application can mistakenly
        believe a finished worker is still active.
        """
        finished_worker = self.sender()

        if finished_worker is self.worker:
            self.worker = None

        self.operation = None
        self.set_busy_state(False)

        if finished_worker is not None:
            finished_worker.deleteLater()

    # -------------------------------------------------------------------------
    # SELECT FOLDER
    # -------------------------------------------------------------------------

    def choose_folder(self) -> None:
        if self.operation_is_running():
            return

        selected = QFileDialog.getExistingDirectory(
            self,
            "Select a Folder",
        )

        if not selected:
            return

        folder = Path(selected)

        if not folder.exists() or not folder.is_dir():
            QMessageBox.warning(
                self,
                "Invalid Folder",
                "Please select an existing folder.",
            )
            return

        self.selected_folder = folder
        self.folder_label.setText(str(folder))

        self.file_plan.clear()
        self.preview_table.setRowCount(0)

        self.found_card.value_label.setText("0")
        self.progress_bar.setValue(0)

        self.status_label.setText(
            "Folder selected. Ready to scan."
        )

        self.scan_button.setEnabled(True)
        self.sort_button.setEnabled(False)

    # -------------------------------------------------------------------------
    # START BACKGROUND SCAN
    # -------------------------------------------------------------------------

    def start_scan(self) -> None:
        if self.selected_folder is None:
            return

        if self.operation_is_running():
            return

        self.file_plan.clear()
        self.preview_table.setRowCount(0)
        self.sort_button.setEnabled(False)

        self.operation = "scan"

        worker = ScanWorker(self.selected_folder)
        self.worker = worker

        worker.progress.connect(self.scan_progress)
        worker.completed.connect(self.scan_completed)
        worker.failed.connect(self.worker_failed)
        worker.finished.connect(self.worker_finished)

        self.progress_bar.setRange(0, 0)
        self.status_label.setText("Scanning in background...")

        self.set_busy_state(True)
        worker.start()

    def scan_progress(self, message: str, count: int) -> None:
        self.status_label.setText(message)

    # -------------------------------------------------------------------------
    # FINISH BACKGROUND SCAN
    # -------------------------------------------------------------------------

    def scan_completed(
        self,
        files: list[dict[str, str]],
        errors: list[str],
        cancelled: bool,
    ) -> None:
        self.file_plan = files
        self.populate_preview(files)

        self.found_card.value_label.setText(str(len(files)))

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

        if cancelled:
            self.status_label.setText(
                f"Scan cancelled. Partial results: {len(files)} files."
            )
        else:
            self.status_label.setText(
                f"Scan complete. Found {len(files)} files. "
                f"Warnings: {len(errors)}."
            )

        self.sort_button.setEnabled(bool(files))

        if errors:
            QMessageBox.warning(
                self,
                "Scan Warnings",
                "\n".join(errors[:12]),
            )

    def populate_preview(
        self,
        files: list[dict[str, str]],
    ) -> None:
        self.preview_table.setRowCount(len(files))

        for row, item in enumerate(files):
            source = Path(item["source"])
            destination = Path(item["destination"])

            values = [
                source.name,
                FileClassifier.get_destination_folder(source),
                str(source.parent),
                str(destination),
            ]

            for column, value in enumerate(values):
                self.preview_table.setItem(
                    row,
                    column,
                    make_read_only_table_item(value),
                )

    # -------------------------------------------------------------------------
    # START BACKGROUND SORT
    # -------------------------------------------------------------------------

    def start_sorting(self) -> None:
        if not self.file_plan:
            return

        if self.selected_folder is None:
            return

        if self.operation_is_running():
            return

        answer = QMessageBox.question(
            self,
            "Confirm Sorting",
            (
                f"You are about to move {len(self.file_plan)} files.\n\n"
                "The preview has not changed any files.\n"
                "Existing destination files will not be overwritten.\n"
                f"Empty folders are moved into an {ARCHIVE_FOLDER_NAME} "
                "folder.\n\n"
                "Do you want to continue?"
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self.operation = "sort"

        worker = SortWorker(self.file_plan, self.selected_folder)
        self.worker = worker

        worker.progress.connect(self.sort_progress)
        worker.completed.connect(self.sort_completed)
        worker.failed.connect(self.worker_failed)
        worker.finished.connect(self.worker_finished)

        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        self.status_label.setText(
            "Sorting files in background..."
        )

        self.set_busy_state(True)
        worker.start()

    def sort_progress(
        self,
        percentage: int,
        completed: int,
        filename: str,
    ) -> None:
        self.progress_bar.setValue(percentage)
        self.status_label.setText(
            f"Sorting {completed} files... Current: {filename}"
        )

    # -------------------------------------------------------------------------
    # FINISH BACKGROUND SORT
    # -------------------------------------------------------------------------

    def sort_completed(
        self,
        successful: int,
        failed: int,
        archived_folders: int,
        skipped_folders: list,
        cancelled: bool,
        batch_id: str,
    ) -> None:
        self.moved_card.value_label.setText(str(successful))
        self.failed_card.value_label.setText(str(failed))

        # Naming the folders left behind turns an unexplained leftover in
        # the root into something the user can act on.
        protected_line = ""

        if skipped_folders:
            shown = list(skipped_folders)[:8]
            remaining = len(skipped_folders) - len(shown)

            lines = "\n".join(
                f"   {name} - {reason}" for name, reason in shown
            )

            if remaining > 0:
                lines += f"\n   and {remaining} more"

            protected_line = f"\nFolders left in place:\n{lines}\n"

        self.file_plan.clear()
        self.preview_table.setRowCount(0)

        if cancelled:
            self.status_label.setText(
                "Sorting cancelled. Completed moves were saved in history."
            )
        else:
            self.status_label.setText(
                "Sorting operation completed."
            )

        self.refresh_history()

        QMessageBox.information(
            self,
            "Sorting Results",
            (
                f"Successfully moved: {successful}\n"
                f"Failed: {failed}\n"
                f"Empty folders moved to {ARCHIVE_FOLDER_NAME}: "
                f"{archived_folders}\n"
                f"{protected_line}"
                f"Cancelled: {'Yes' if cancelled else 'No'}"
            ),
        )

    # -------------------------------------------------------------------------
    # CANCEL CURRENT OPERATION
    # -------------------------------------------------------------------------

    def cancel_operation(self) -> None:
        if self.worker is None:
            return

        if isinstance(self.worker, (ScanWorker, SortWorker)):
            self.worker.request_cancel()

            self.cancel_button.setEnabled(False)
            self.status_label.setText(
                "Cancellation requested. Waiting for the current file..."
            )

    # -------------------------------------------------------------------------
    # WORKER ERROR
    # -------------------------------------------------------------------------

    def worker_failed(self, message: str) -> None:
        self.progress_bar.setRange(0, 100)
        self.status_label.setText("The operation failed.")

        QMessageBox.critical(
            self,
            "Operation Error",
            message,
        )

    # -------------------------------------------------------------------------
    # REFRESH SORTING HISTORY
    # -------------------------------------------------------------------------

    def refresh_history(self, show_dialog: bool = False) -> None:
        """Refresh structured history asynchronously."""
        if self.history_worker is not None and self.history_worker.isRunning():
            return

        self._history_refresh_pending = show_dialog
        worker = HistoryRefreshWorker(DATABASE_PATH)
        self.history_worker = worker

        if show_dialog:
            self.history_dialog = HistoryRefreshDialog(self)
            self.refresh_button.setEnabled(False)
            self.undo_button.setEnabled(False)
            self.history_dialog.show()
            self.history_dialog.raise_()
            self.history_dialog.activateWindow()

            worker.progress.connect(self.history_dialog.update_progress)

        worker.completed.connect(self.history_refresh_completed)
        worker.failed.connect(self.history_refresh_failed)
        worker.finished.connect(self.history_worker_finished)

        if show_dialog:
            QTimer.singleShot(0, worker.start)
        else:
            worker.start()

    def history_refresh_completed(self, sessions: list, has_undoable: bool) -> None:
        """Render the worker's compact session summaries into both history tabs."""
        self.history_tree.clear()
        self.undo_history_tree.clear()

        for session_number, session in enumerate(sessions, start=1):
            batch_id = session["batch_id"]
            selected_folder = session["selected_folder"]
            selected_path = session["selected_path"]
            total_files = session["total_files"]
            session_date = session["session_date"]

            sorted_parent = QTreeWidgetItem([
                f"{session_number}.  {selected_folder}",
                selected_path,
                str(total_files),
                session_date,
            ])
            sorted_parent.setToolTip(0, f"Sorting batch: {batch_id}")
            sorted_parent.setToolTip(1, selected_path)
            self.history_tree.addTopLevelItem(sorted_parent)

            undo_parent = QTreeWidgetItem([
                f"{session_number}.  {selected_folder}",
                selected_path,
                str(total_files),
                f'{session["undo_status"]}  ·  {session_date}',
            ])
            undo_parent.setToolTip(0, f"Sorting batch: {batch_id}")
            undo_parent.setToolTip(1, selected_path)
            self.undo_history_tree.addTopLevelItem(undo_parent)

            for category, counts in sorted(
                session["categories"].items(),
                key=lambda pair: pair[0].casefold()
            ):
                sorted_parent.addChild(QTreeWidgetItem([
                    f"   {category}", "", str(counts["total"]), "File type"
                ]))

                restored = counts["undone"]
                category_status = (
                    f"{restored}/{counts['total']} restored"
                    if restored else "Not restored"
                )
                undo_parent.addChild(QTreeWidgetItem([
                    f"   {category}", "", str(counts["total"]), category_status
                ]))

            archived_total = session.get("archived_total", 0)

            if archived_total:
                still_archived = session.get("archived_still_archived", 0)
                moved_back = archived_total - still_archived

                sorted_parent.addChild(QTreeWidgetItem([
                    f"   {ARCHIVE_FOLDER_NAME} (emptied folders)",
                    "",
                    str(archived_total),
                    "Folders",
                ]))

                undo_parent.addChild(QTreeWidgetItem([
                    f"   {ARCHIVE_FOLDER_NAME} (emptied folders)",
                    "",
                    str(archived_total),
                    f"{moved_back}/{archived_total} moved back",
                ]))

            sorted_parent.setExpanded(False)
            undo_parent.setExpanded(False)

        self.undo_button.setEnabled(has_undoable)

        if self.history_dialog is not None:
            self.history_dialog.update_progress(
                100, len(sessions), "History timeline is up to date"
            )
            self.history_dialog.finish()

    def history_refresh_failed(self, message: str) -> None:
        if self.history_dialog is not None:
            self.history_dialog.finish()
        QMessageBox.critical(self, "History Refresh Error", message)

    def history_worker_finished(self) -> None:
        finished_worker = self.sender()
        if finished_worker is self.history_worker:
            self.history_worker = None

        if self.history_dialog is not None:
            self.history_dialog.close()
            self.history_dialog.deleteLater()
            self.history_dialog = None

        self.refresh_button.setEnabled(True)
        self.undo_button.setEnabled(
            self.database.latest_undoable_batch() is not None
        )

        if finished_worker is not None:
            finished_worker.deleteLater()

    # -------------------------------------------------------------------------
    # RESTORE A SINGLE FILE
    # -------------------------------------------------------------------------

    def restore_file(
        self,
        record_id: int,
        original: Path,
        destination: Path,
    ) -> bool:
        """
        Restore a file without overwriting its original location.

        The history row is marked undone only after the file has been moved.
        If the database update fails, a best-effort move puts the file back
        into the destination folder.
        """
        if not destination.exists():
            return False

        if not destination.is_file():
            return False

        if original.exists():
            return False

        original.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        shutil.move(
            str(destination),
            str(original),
        )

        try:
            self.database.mark_record_undone(record_id)

        except sqlite3.Error:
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

        return True

    # -------------------------------------------------------------------------
    # REMOVE ONE EMPTY SORTER-CREATED FOLDER
    # -------------------------------------------------------------------------

    @staticmethod
    def remove_empty_created_folder(folder: Path) -> bool:
        """
        Remove a folder only if it is empty.

        Path.rmdir() removes exactly one empty directory. It does not
        recursively delete contents. If the folder contains an unrelated
        file, another subfolder, or is inaccessible, it is preserved.
        """
        try:
            if not folder.exists():
                return False

            if not folder.is_dir():
                return False

            folder.rmdir()
            return True

        except OSError:
            return False

    # -------------------------------------------------------------------------
    # CLEAN UP EMPTY FOLDERS AFTER UNDO
    # -------------------------------------------------------------------------

    def cleanup_created_folders(
        self,
        folders: set[Path],
    ) -> int:
        """
        Remove empty destination folders recorded as sorter-created.

        The set prevents attempting the same folder multiple times.
        The method intentionally does not use shutil.rmtree.
        """
        removed_count = 0

        ordered_folders = sorted(
            folders,
            key=lambda folder: len(folder.parts),
            reverse=True,
        )

        for folder in ordered_folders:
            if self.remove_empty_created_folder(folder):
                removed_count += 1

        return removed_count

    # -------------------------------------------------------------------------
    # UNDO THE LATEST SORTING BATCH
    # -------------------------------------------------------------------------

    def undo_latest(self) -> None:
        """Start reverse sorting and show a live progress popup."""
        if self.operation_is_running():
            QMessageBox.warning(
                self,
                "Operation Running",
                "Wait for the current operation to finish first.",
            )
            return

        if self.reverse_worker is not None and self.reverse_worker.isRunning():
            return

        batch_id = self.database.latest_undoable_batch()

        if batch_id is None:
            QMessageBox.information(
                self,
                "Undo",
                "There is no sorting operation to undo.",
            )
            return

        moves = self.database.fetch_batch_moves(batch_id)
        archived_folders = self.database.fetch_batch_archived_folders(
            batch_id
        )

        if not moves and not archived_folders:
            QMessageBox.information(
                self,
                "Undo",
                "There are no files available to restore.",
            )
            return

        if archived_folders:
            archive_line = (
                f"{len(archived_folders)} folders will be moved back out "
                f"of {ARCHIVE_FOLDER_NAME} to their original locations.\n"
            )
        else:
            archive_line = ""

        answer = QMessageBox.question(
            self,
            "Undo Latest Sorting",
            (
                f"Reverse sorting for {len(moves)} files?\n\n"
                "Files will be restored to their original locations.\n"
                f"{archive_line}"
                "Empty destination folders created by Sorting Machine "
                "will be removed.\n"
                "Folders containing other files will be preserved."
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self.reverse_dialog = ReverseSortingDialog(
            total_files=len(moves),
            parent=self,
        )

        self.reverse_worker = ReverseSortWorker(
            DATABASE_PATH,
            moves,
            archived_folders,
        )

        self.reverse_worker.progress.connect(
            self.reverse_dialog.update_progress
        )
        self.reverse_worker.completed.connect(
            self.reverse_sort_completed
        )
        self.reverse_worker.failed.connect(
            self.reverse_sort_failed
        )
        self.reverse_worker.finished.connect(
            self.reverse_worker_finished
        )

        self.undo_button.setEnabled(False)
        self.refresh_button.setEnabled(False)
        self.tabs.setEnabled(False)

        self.reverse_dialog.cancel_requested.connect(
            self.reverse_worker.request_cancel
        )

        # Show the dialog before starting the worker. Deferring start() to
        # the next Qt event-loop turn gives Windows time to create and paint
        # the popup before any filesystem work begins.
        self.reverse_dialog.show()
        self.reverse_dialog.raise_()
        self.reverse_dialog.activateWindow()

        QTimer.singleShot(0, self.reverse_worker.start)

    def reverse_sort_completed(
        self,
        restored: int,
        failed: int,
        restored_folders: int,
        removed_folders: int,
        cancelled: bool,
    ) -> None:
        """Display the reverse-sorting result after the worker finishes."""
        if self.reverse_dialog is not None:
            self.reverse_dialog.finish_dialog()

        self.refresh_history()

        if cancelled:
            self.status_label.setText(
                "Reverse sorting cancelled. Completed restores were saved."
            )
        else:
            self.status_label.setText(
                "Reverse sorting completed."
            )

        QMessageBox.information(
            self,
            "Reverse Sorting Complete",
            (
                f"Files restored: {restored}\n"
                f"Files not restored: {failed}\n"
                f"Folders moved back out of {ARCHIVE_FOLDER_NAME}: "
                f"{restored_folders}\n"
                f"Empty folders removed: {removed_folders}\n"
                f"Cancelled: {'Yes' if cancelled else 'No'}\n\n"
                "Non-empty folders and pre-existing folders were preserved."
            ),
        )

    def reverse_sort_failed(self, message: str) -> None:
        """Handle an unexpected reverse-sorting worker error."""
        if self.reverse_dialog is not None:
            self.reverse_dialog.finish_dialog()

        QMessageBox.critical(
            self,
            "Reverse Sorting Error",
            message,
        )

        self.refresh_history()

    def reverse_worker_finished(self) -> None:
        """Release the reverse-sorting worker and restore the UI."""
        finished_worker = self.sender()

        if finished_worker is self.reverse_worker:
            self.reverse_worker = None

        self.tabs.setEnabled(True)
        self.undo_button.setEnabled(
            self.database.latest_undoable_batch() is not None
        )
        self.refresh_button.setEnabled(True)

        if self.reverse_dialog is not None:
            self.reverse_dialog.finish_dialog()
            self.reverse_dialog.deleteLater()
            self.reverse_dialog = None

        if finished_worker is not None:
            finished_worker.deleteLater()

    # -------------------------------------------------------------------------
    # CLOSE WINDOW SAFELY
    # -------------------------------------------------------------------------

    def closeEvent(self, event) -> None:
        reverse_running = (
            self.reverse_worker is not None
            and self.reverse_worker.isRunning()
        )

        history_running = (
            self.history_worker is not None
            and self.history_worker.isRunning()
        )

        if self.operation_is_running() or reverse_running or history_running:
            QMessageBox.warning(
                self,
                "Operation Running",
                (
                    "A background operation is still running.\n\n"
                    "Wait for it to finish before closing the application."
                ),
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
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)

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
# UNDO BEHAVIOUR
# --------------
# Undo processes the latest batch. It moves each destination file back to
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
#   - An Archives bpython rowser inside the application
#   - Detailed error log export
#   - Background undo worker
#   - Application packaging with PyInstaller
#
# =============================================================================
