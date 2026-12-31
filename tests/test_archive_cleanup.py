"""Filesystem regression tests without requiring the GUI runtime."""
import ast
import errno
from pathlib import Path
import shutil
import sqlite3
import tempfile
import threading
import unittest
from typing import Optional

source = Path(__file__).parents[1] / "src" / "sorting_machine.py"
tree = ast.parse(source.read_text(encoding="utf-8"))
names = {"ensure_archive_tracking", "create_archive_root", "ReverseSortWorker",
         "HistoryRefreshWorker", "diagnose_archived_folder", "classify_move_error"}
class Signal:
    def __init__(self, *args): self.events = []
    def emit(self, *args): self.events.append(args)
class QThread: pass
namespace = dict(globals(), ARCHIVE_FOLDER_NAME="Archives",
                 is_path_redirect=lambda p: p.is_symlink() or p.is_junction(),
                 validate_undo_paths=lambda root, source, target: None,
                 timestamp_now=lambda: "fixed",
                 folder_display_name=lambda path: Path(path).name)
exec(compile(ast.Module(body=[n for n in tree.body if getattr(n, "name", "") in names],
                        type_ignores=[]), str(source), "exec"), namespace)
Worker = namespace["ReverseSortWorker"]

class ArchiveCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "history.db"
        self.connection = sqlite3.connect(self.db)
        self.addCleanup(self.connection.close)
        self.connection.executescript("""
            CREATE TABLE sorting_history (id INTEGER PRIMARY KEY, batch_id TEXT,
                original_path TEXT, destination_path TEXT, undone INTEGER);
            CREATE TABLE archived_folders (id INTEGER PRIMARY KEY, batch_id TEXT,
                original_path TEXT, archived_path TEXT, restored INTEGER);
            CREATE TABLE undo_problems (record_id INTEGER PRIMARY KEY, batch_id TEXT,
                code TEXT, detail TEXT, timestamp TEXT);
            CREATE TABLE archive_cleanup_problems (batch_id TEXT, archive_path TEXT,
                code TEXT, detail TEXT, timestamp TEXT, PRIMARY KEY(batch_id, archive_path));
        """)
        self.connection.execute("INSERT INTO sorting_history VALUES (1, 'current', ?, ?, 0)",
            (str(self.root / "a.txt"), str(self.root / "TXT" / "a.txt")))
        self.connection.commit()
        self.archive = self.root / "Archives"
        self.worker = Worker(self.db, [], batch_id="current")

    def own(self):
        namespace["create_archive_root"](self.connection, self.archive)

    def test_no_archive_records_and_repeated_cycles(self):
        for _ in range(3):
            self.own()
            self.assertEqual(self.worker.cleanup_archives(self.connection), 1)
            self.assertFalse(self.archive.exists())

    def test_user_created_directory_survives(self):
        self.archive.mkdir()
        namespace["ensure_archive_tracking"](self.connection)
        self.assertEqual(self.worker.cleanup_archives(self.connection), 0)
        self.assertTrue(self.archive.exists())

    def test_nonempty_other_session_and_user_content_survive(self):
        self.own()
        (self.archive / "other-session").mkdir()
        (self.archive / "notes.txt").write_text("keep")
        self.assertEqual(self.worker.cleanup_archives(self.connection), 0)
        self.assertEqual((self.archive / "notes.txt").read_text(), "keep")
        self.assertIn("archive_nonempty", self.worker.problem_counts)

    def test_changed_identity_is_preserved(self):
        self.own()
        self.connection.execute("UPDATE owned_archives SET inode='different'")
        self.connection.commit()
        self.assertEqual(self.worker.cleanup_archives(self.connection), 0)
        self.assertTrue(self.archive.exists())

    def test_cleanup_failure_does_not_break_undo(self):
        from unittest.mock import patch
        self.own()
        with patch.object(Path, "rmdir", side_effect=PermissionError("locked")):
            self.worker.run()
        self.assertIn("archive_cleanup", self.worker.problem_counts)
        self.assertTrue(self.worker.completed.events)

    def test_cancelled_undo_still_cleans_empty_archive(self):
        self.own()
        self.worker.moves = [(1, str(self.root / "a.txt"), str(self.root / "TXT/a.txt"), True)]
        self.worker.request_cancel()
        self.worker.run()
        self.assertFalse(self.archive.exists())
        self.assertTrue(self.worker.completed.events[-1][-1])

    def test_collision_preserves_archived_folder_and_reports_it(self):
        self.own()
        original = self.root / "Work"
        archived = self.archive / "Work"
        original.mkdir()
        archived.mkdir()
        self.connection.execute("INSERT INTO archived_folders VALUES (1, 'current', ?, ?, 0)",
                                (str(original), str(archived)))
        self.connection.commit()
        self.worker.archived_folders = [(1, str(original), str(archived))]
        self.worker.run()
        self.assertTrue(archived.is_dir())
        self.assertTrue(original.is_dir())
        self.assertIn("folder_occupied", self.worker.problem_counts)

    def test_file_restore_and_archive_cleanup(self):
        self.own()
        (self.root / "TXT").mkdir()
        (self.root / "TXT/a.txt").write_text("original")
        self.worker.moves = [(1, str(self.root / "a.txt"), str(self.root / "TXT/a.txt"), True)]
        self.worker.run()
        self.assertEqual((self.root / "a.txt").read_text(), "original")
        self.assertFalse(self.archive.exists())
        self.assertEqual(self.connection.execute("SELECT undone FROM sorting_history").fetchone()[0], 1)

    def test_unsafe_undo_path_preserves_file_and_history(self):
        from unittest.mock import patch
        (self.root / "TXT").mkdir()
        destination = self.root / "TXT" / "a.txt"
        destination.write_text("keep")
        self.worker.moves = [(1, str(self.root / "a.txt"), str(destination), True)]
        with patch.dict(namespace, {"validate_undo_paths": lambda *args: (_ for _ in ()).throw(
                ValueError("redirected"))}):
            self.worker.run()
        self.assertEqual(destination.read_text(), "keep")
        self.assertEqual(self.connection.execute("SELECT undone FROM sorting_history").fetchone()[0], 0)
        self.assertEqual(self.worker.problem_counts.get("unsafe_path"), 1)

    def test_unexpected_cleanup_exception_reports_completion(self):
        from unittest.mock import patch
        self.own()
        with patch.object(Worker, "cleanup_archives", side_effect=RuntimeError("unexpected")):
            self.worker.run()
        self.assertEqual(self.worker.problem_counts.get("archive_cleanup"), 1)
        self.assertTrue(self.worker.completed.events)
        self.assertTrue(self.archive.exists())

    def test_cancel_after_first_restore_preserves_remaining_file(self):
        from unittest.mock import patch
        destination_dir = self.root / "TXT"
        destination_dir.mkdir()
        first = destination_dir / "a.txt"
        second = destination_dir / "b.txt"
        first.write_text("first")
        second.write_text("second")
        self.connection.execute("INSERT INTO sorting_history VALUES (2, 'current', ?, ?, 0)",
                                (str(self.root / "b.txt"), str(second)))
        self.connection.commit()
        self.worker.moves = [(1, str(self.root / "a.txt"), str(first), False),
                             (2, str(self.root / "b.txt"), str(second), False)]
        with patch.object(self.worker.progress, "emit", side_effect=lambda *args: self.worker.request_cancel()):
            self.worker.run()
        self.assertEqual((self.root / "a.txt").read_text(), "first")
        self.assertEqual(second.read_text(), "second")
        self.assertEqual(self.connection.execute(
            "SELECT id, undone FROM sorting_history ORDER BY id").fetchall(), [(1, 1), (2, 0)])
        self.assertTrue(self.worker.completed.events[-1][-1])

    def test_cleanup_warning_persists_then_clears_after_retry(self):
        from unittest.mock import patch
        self.own()
        with patch.object(Path, "rmdir", side_effect=PermissionError("locked")):
            self.worker.run()
        warning = self.connection.execute(
            "SELECT code, archive_path FROM archive_cleanup_problems"
        ).fetchone()
        self.assertEqual(warning, ("archive_cleanup", str(self.archive)))
        retry = Worker(self.db, [], batch_id="current")
        retry.run()
        self.assertFalse(self.archive.exists())
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM archive_cleanup_problems").fetchone()[0], 0)

    def test_nonempty_archive_warning_keeps_user_content(self):
        self.own()
        note = self.archive / "keep.txt"
        note.write_text("user content")
        self.worker.run()
        self.assertEqual(note.read_text(), "user content")
        self.assertEqual(self.connection.execute(
            "SELECT code FROM archive_cleanup_problems").fetchone()[0], "archive_nonempty")
        self.worker.run()
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM archive_cleanup_problems").fetchone()[0], 1)

    def test_missing_archive_clears_stale_warning(self):
        self.own()
        self.connection.execute("""INSERT INTO archive_cleanup_problems
            VALUES ('current', ?, 'archive_cleanup', 'locked', '2020')""", (str(self.archive),))
        self.connection.commit()
        self.archive.rmdir()
        self.worker.run()
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM archive_cleanup_problems").fetchone()[0], 0)

    def test_full_undo_with_cleanup_warning_stays_visible(self):
        record = (1, "a.txt", str(self.root / "a.txt"), str(self.root / "TXT/a.txt"),
                  "2020", 1, 0, "current")
        result = namespace["HistoryRefreshWorker"].diagnose_session(
            [record], 1, {}, [], [(str(self.archive), "archive_cleanup", "locked")])
        self.assertEqual(result["counts"], {"archive_cleanup": 1})
        self.assertTrue(result["folders"][0]["cleanup"])

    def test_history_refresh_shows_warning_after_restart(self):
        self.connection.execute("ALTER TABLE sorting_history ADD COLUMN filename TEXT")
        self.connection.execute("ALTER TABLE sorting_history ADD COLUMN timestamp TEXT")
        self.connection.execute("ALTER TABLE sorting_history ADD COLUMN created_folder INTEGER DEFAULT 0")
        self.connection.execute("UPDATE sorting_history SET undone=1, filename='a.txt', timestamp='2020'")
        self.connection.execute("""INSERT INTO archive_cleanup_problems
            VALUES ('current', ?, 'archive_cleanup', 'locked', '2020')""", (str(self.archive),))
        self.connection.commit()
        refresh = namespace["HistoryRefreshWorker"](self.db)
        refresh.completed.events.clear()
        refresh.run()
        sessions, _ = refresh.completed.events[-1]
        self.assertEqual(sessions[0]["undo_status"], "Restored with cleanup warning")
        self.assertEqual(sessions[0]["problems"]["counts"], {"archive_cleanup": 1})

if __name__ == "__main__":
    unittest.main()
