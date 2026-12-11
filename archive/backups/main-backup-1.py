"""
SORTING MACHINE 3.1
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
APP_VERSION = "3.2"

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

# Unknown extensions and files without extensions have their own folders.
DESTINATION_FOLDERS = SUPPORTED_EXTENSIONS | {
    "OTHER",
    "NO_EXTENSION",
}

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
    """

    progress = Signal(int, int, str)
    completed = Signal(int, int, bool, str)
    failed = Signal(str)

    def __init__(self, file_plan: list[dict[str, str]]):
        super().__init__()
        self.file_plan = list(file_plan)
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

            self.completed.emit(
                successful,
                failed,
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
    """

    progress = Signal(int, int, str)
    completed = Signal(int, int, int, bool)
    failed = Signal(str)

    def __init__(self, database_path: Path, moves: list[tuple]):
        super().__init__()
        self.database_path = Path(database_path)
        self.moves = list(moves)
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

    def run(self) -> None:
        restored = 0
        failed = 0
        removed_folders = 0
        cancelled = False
        folders_to_cleanup: set[Path] = set()
        connection = None

        try:
            connection = sqlite3.connect(
                self.database_path,
                timeout=30,
            )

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

        heading = QLabel("Sorting History")
        heading.setStyleSheet(
            "font-size: 24px; font-weight: bold;"
        )

        description = QLabel(
            "Review previous file movements and undo the latest batch."
        )

        self.history_table = QTableWidget()
        self.history_table.setColumnCount(len(HISTORY_HEADERS))
        self.history_table.setHorizontalHeaderLabels(HISTORY_HEADERS)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.history_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.undo_button = QPushButton("Undo Latest Sorting")
        self.undo_button.clicked.connect(self.undo_latest)

        self.refresh_button = QPushButton("Refresh History")
        self.refresh_button.clicked.connect(self.refresh_history)

        buttons = QHBoxLayout()
        buttons.addWidget(self.undo_button)
        buttons.addWidget(self.refresh_button)

        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(self.history_table)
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

        if self.operation_is_running():
            return

        answer = QMessageBox.question(
            self,
            "Confirm Sorting",
            (
                f"You are about to move {len(self.file_plan)} files.\n\n"
                "The preview has not changed any files.\n"
                "Existing destination files will not be overwritten.\n\n"
                "Do you want to continue?"
            ),
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self.operation = "sort"

        worker = SortWorker(self.file_plan)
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
        cancelled: bool,
        batch_id: str,
    ) -> None:
        self.moved_card.value_label.setText(str(successful))
        self.failed_card.value_label.setText(str(failed))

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

    def refresh_history(self) -> None:
        records = self.database.fetch_history()
        self.history_table.setRowCount(len(records))

        for row, record in enumerate(records):
            (
                record_id,
                filename,
                original_path,
                destination_path,
                timestamp,
                undone,
                created_folder,
                batch_id,
            ) = record

            status = "Undone" if undone else "Moved"

            values = [
                filename,
                original_path,
                destination_path,
                timestamp,
                status,
            ]

            for column, value in enumerate(values):
                cell = make_read_only_table_item(
                    display_value(value)
                )

                if undone:
                    cell.setForeground(Qt.GlobalColor.gray)

                self.history_table.setItem(row, column, cell)

        self.undo_button.setEnabled(
            self.database.latest_undoable_batch() is not None
        )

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

        if not moves:
            QMessageBox.information(
                self,
                "Undo",
                "There are no files available to restore.",
            )
            return

        answer = QMessageBox.question(
            self,
            "Undo Latest Sorting",
            (
                f"Reverse sorting for {len(moves)} files?\n\n"
                "Files will be restored to their original locations.\n"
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

        if self.operation_is_running() or reverse_running:
            QMessageBox.warning(
                self,
                "Operation Running",
                (
                    "A background operation is still running.\\n\\n"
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
#   - Detailed error log export
#   - Background undo worker
#   - Application packaging with PyInstaller
#
# =============================================================================
