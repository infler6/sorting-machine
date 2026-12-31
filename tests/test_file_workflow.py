"""Disposable end-to-end fixtures for preview, sort, history and analysis."""
import importlib.util
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SOURCE = Path(__file__).parents[1] / "src" / "sorting_machine.py"
spec = importlib.util.spec_from_file_location("sorting_machine_workflow", SOURCE)
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class FileWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "selected"
        self.root.mkdir()
        self.db_path = Path(self.temp.name) / "history.db"
        self.database = app.DatabaseManager(self.db_path)
        self.addCleanup(self.database.close)
        self.root_patch = patch.object(app, "validate_sort_root", lambda root: Path(root))
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.db_patch = patch.object(app, "DATABASE_PATH", self.db_path)
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)

    def scan(self):
        worker = app.ScanWorker(self.root)
        result = []
        worker.completed.connect(lambda files, errors, cancelled: result.append((files, errors, cancelled)))
        worker.run()
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][1:], ([], False))
        return result[0][0]

    def sort(self, plan):
        worker = app.SortWorker(plan, self.root)
        completed, failed = [], []
        worker.completed.connect(lambda *args: completed.append(args))
        worker.failed.connect(failed.append)
        worker.run()
        return worker, completed, failed

    def test_preview_is_stable_and_agrees_with_recorded_moves(self):
        for folder in ("b", "a"):
            path = self.root / folder
            path.mkdir()
            (path / "Report.TxT").write_text(folder)
        (self.root / "a" / "README").write_text("no extension")
        target = self.root / "TXT"
        target.mkdir()
        (target / "Report.TxT").write_text("occupied")

        first = self.scan()
        self.assertEqual(first, self.scan())
        self.assertEqual([Path(item["source"]).parent.name for item in first], ["a", "a", "b"])
        self.assertEqual([item["category"] for item in first], ["NO_EXTENSION", "TXT", "TXT"])
        self.assertEqual([Path(item["destination"]).name for item in first],
                         ["README", "Report (1).TxT", "Report (2).TxT"])

        _, completed, failed = self.sort(first)
        self.assertFalse(failed)
        self.assertEqual(completed[0][0:2], (3, 0))
        rows = self.database.fetch_batch_records(completed[0][-1])
        self.assertEqual({Path(dst) for _, dst in rows},
                         {Path(item["destination"]) for item in first})
        self.assertEqual((target / "Report.TxT").read_text(), "occupied")

    def test_move_failure_preserves_source_and_other_commits(self):
        good = self.root / "good.txt"
        bad = self.root / "bad.txt"
        good.write_text("good")
        bad.write_text("bad")
        plan = self.scan()
        real_move = app.shutil.move

        def deny_bad(source, destination):
            if Path(source) == bad:
                raise PermissionError("locked fixture")
            return real_move(source, destination)

        with patch.object(app.shutil, "move", side_effect=deny_bad):
            _, completed, failed = self.sort(plan)
        self.assertFalse(failed)
        self.assertEqual(completed[0][0:2], (1, 1))
        self.assertEqual(bad.read_text(), "bad")
        self.assertEqual((self.root / "TXT" / "good.txt").read_text(), "good")
        rows = self.database.fetch_batch_records(completed[0][-1])
        self.assertEqual(len(rows), 1)
        self.assertEqual(Path(rows[0][0]), good)
        batch = completed[0][-1]
        reverse = app.ReverseSortWorker(self.db_path, self.database.fetch_batch_moves(batch),
                                        self.database.fetch_batch_archived_folders(batch), batch)
        undo_result, undo_errors = [], []
        reverse.completed.connect(lambda *args: undo_result.append(args))
        reverse.failed.connect(undo_errors.append)
        reverse.run()
        self.assertEqual(undo_errors, [])
        self.assertEqual(undo_result[0][0:2], (1, 0))
        self.assertEqual(good.read_text(), "good")
        self.assertEqual(bad.read_text(), "bad")
        self.assertEqual(self.database.connection.execute(
            "SELECT undone FROM sorting_history WHERE batch_id=?", (batch,)).fetchone(), (1,))

    def test_history_insert_failure_restores_file(self):
        source = self.root / "a.txt"
        source.write_text("keep")
        worker = app.SortWorker([], self.root)
        with closing(sqlite3.connect(self.db_path)) as connection:
            with patch.object(worker, "insert_history", side_effect=sqlite3.OperationalError("fixture")):
                with self.assertRaises(sqlite3.OperationalError):
                    worker.move_one_file(connection, "failed", source, self.root / "TXT" / source.name)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM sorting_history").fetchone()[0], 0)
        self.assertEqual(source.read_text(), "keep")
        self.assertFalse((self.root / "TXT" / source.name).exists())

    def test_history_commit_failure_restores_file(self):
        source = self.root / "commit.txt"
        source.write_text("keep")
        worker = app.SortWorker([], self.root)

        class FailedCommit:
            def __init__(self, connection):
                self.connection = connection

            def execute(self, *args):
                return self.connection.execute(*args)

            def commit(self):
                raise sqlite3.OperationalError("commit denied")

            def rollback(self):
                self.connection.rollback()

        with closing(sqlite3.connect(self.db_path)) as connection:
            with self.assertRaisesRegex(sqlite3.OperationalError, "commit denied"):
                worker.move_one_file(FailedCommit(connection), "failed", source,
                                     self.root / "TXT" / source.name)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM sorting_history").fetchone()[0], 0)
        self.assertEqual(source.read_text(), "keep")
        self.assertFalse((self.root / "TXT" / source.name).exists())

    def test_archive_collision_preserves_existing_directory(self):
        empty = self.root / "Work"
        empty.mkdir()
        archive = self.root / app.ARCHIVE_FOLDER_NAME
        (archive / "Work").mkdir(parents=True)
        (archive / "Work" / "keep.txt").write_text("keep")
        worker = app.SortWorker([], self.root)
        with closing(sqlite3.connect(self.db_path)) as connection:
            archived, skipped = worker.archive_empty_folders(connection, "archive")
        self.assertEqual(skipped, [])
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0][1].name, "Work (1)")
        self.assertEqual((archive / "Work" / "keep.txt").read_text(), "keep")

    def test_archive_history_failure_restores_folder(self):
        empty = self.root / "Work"
        empty.mkdir()
        (self.root / app.ARCHIVE_FOLDER_NAME).mkdir()
        worker = app.SortWorker([], self.root)

        class FailedSecondCommit:
            def __init__(self, connection):
                self.connection = connection
                self.count = 0

            def execute(self, *args):
                return self.connection.execute(*args)

            def commit(self):
                self.count += 1
                if self.count == 2:
                    raise sqlite3.OperationalError("archive commit denied")
                self.connection.commit()

            def rollback(self):
                self.connection.rollback()

        with closing(sqlite3.connect(self.db_path)) as connection:
            archived, skipped = worker.archive_empty_folders(FailedSecondCommit(connection), "archive")
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM archived_folders").fetchone()[0], 0)
        self.assertEqual(archived, [])
        self.assertIn(("Work", "history could not be saved"), skipped)
        self.assertTrue(empty.is_dir())

    def test_pause_cancel_stops_before_first_move(self):
        source = self.root / "a.txt"
        source.write_text("keep")
        worker = app.SortWorker(self.scan(), self.root)
        worker.set_paused(True)
        worker.request_cancel()
        completed = []
        worker.completed.connect(lambda *args: completed.append(args))
        worker.run()
        self.assertEqual(completed[0][0:2], (0, 0))
        self.assertTrue(completed[0][-2])
        self.assertEqual(source.read_text(), "keep")

    def test_registered_workers_are_busy_before_thread_start(self):
        class Controller:
            worker = None
            reverse_worker = None
            history_worker = None

        controller = Controller()
        self.assertFalse(app.SortingMachine.busy(controller))
        controller.worker = app.SortWorker([], self.root)
        self.assertTrue(app.SortingMachine.busy(controller))
        controller.worker = None
        controller.reverse_worker = object()
        self.assertTrue(app.SortingMachine.busy(controller))
        controller.reverse_worker = None
        controller.history_worker = object()
        self.assertTrue(app.SortingMachine.history_is_running(controller))

    def test_close_is_blocked_while_worker_is_registered(self):
        class Event:
            ignored = False
            accepted = False

            def ignore(self):
                self.ignored = True

            def accept(self):
                self.accepted = True

        class Controller:
            worker = object()
            reverse_worker = None
            history_worker = None

            def busy(self):
                return app.SortingMachine.busy(self)

            def history_is_running(self):
                return app.SortingMachine.history_is_running(self)

        event = Event()
        with patch.object(app.NoticeDialog, "inform") as inform:
            app.SortingMachine.closeEvent(Controller(), event)
        self.assertTrue(event.ignored)
        self.assertFalse(event.accepted)
        self.assertEqual(inform.call_args.args[2], "Still working")

    def test_history_counts_order_and_partial_undo(self):
        for batch, name, undone in (("first", "a.txt", 1), ("first", "b.jpg", 0),
                                    ("second", "c.txt", 0)):
            source = self.root / name
            target = self.root / name.split(".")[-1].upper() / name
            app.SortWorker.insert_history(self.database.connection, batch, source, target, False)
            if undone:
                self.database.connection.execute(
                    "UPDATE sorting_history SET undone=1 WHERE batch_id=? AND filename=?", (batch, name))
        self.database.connection.commit()
        worker = app.HistoryRefreshWorker(self.db_path)
        result = []
        worker.completed.connect(lambda sessions, latest: result.append((sessions, latest)))
        worker.run()
        sessions, latest = result[0]
        self.assertEqual([item["batch_id"] for item in sessions], ["first", "second"])
        self.assertEqual([item["total_files"] for item in sessions], [2, 1])
        self.assertEqual(sessions[0]["undo_status"], "Partially undone (1/2)")
        self.assertEqual(latest, "second")
        self.database.connection.execute("UPDATE sorting_history SET undone=1 WHERE batch_id='first'")
        self.database.connection.execute(
            "INSERT INTO archived_folders (batch_id, original_path, archived_path, timestamp) "
            "VALUES ('first', ?, ?, 'fixed')",
            (str(self.root / "empty"), str(self.root / "Archives" / "empty")))
        self.database.connection.commit()
        second_result = []
        worker.completed.connect(lambda groups, newest: second_result.append((groups, newest)))
        worker.run()
        self.assertEqual(second_result[0][0][0]["undo_status"], "Folders pending")

    def test_history_refresh_failure_keeps_existing_controller_data(self):
        class FakeDialog:
            def __init__(self):
                self.messages = []

            def finish(self, *args):
                self.messages.append(args)

        class Controller:
            sessions = [{"batch_id": "existing"}]
            history_dialog = FakeDialog()

        controller = Controller()
        app.SortingMachine.history_refresh_failed(controller, "unreadable fixture")
        self.assertEqual(controller.sessions, [{"batch_id": "existing"}])
        self.assertEqual(controller.history_dialog.messages[0][1], "History refresh failed")

    def test_analysis_zero_one_many_and_partial_totals(self):
        self.assertEqual(app.build_category_stats([]), [])
        plan = [{"source": str(self.root / f"{i}.{ext}"), "category": ext.upper(), "size": i + 1}
                for i, ext in enumerate(("txt", "jpg", "pdf", "png", "zip", "docx", "mp3", "mp4", "csv"))]
        for items in (plan[:1], plan):
            rows = app.build_category_stats(items)
            chart = app.chart_rows(rows)
            self.assertEqual(sum(row["files"] for row in rows), len(items))
            self.assertEqual(sum(row["size"] for row in rows), sum(item["size"] for item in items))
            self.assertEqual(sum(row["size"] for row in chart), sum(row["size"] for row in rows))
            self.assertAlmostEqual(sum(row["share"] for row in chart), 1)
        self.assertEqual(sum(row["files"] for row in app.build_category_stats(plan[:2])), 2)
        self.assertIn("TXT: 1 files", app.category_summary_text(app.build_category_stats(plan[:1])))
        self.assertEqual(app.category_summary_text([]), "No files in this analysis.")


class WorkflowWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = app.QApplication.instance() or app.QApplication([])
        app.activate_theme("dark")

    def test_analysis_exposes_chart_equivalents(self):
        with tempfile.TemporaryDirectory() as location:
            folder = Path(location)
            page = app.AnalysisPage()
            page.load(folder, [{"source": str(folder / "a.txt"),
                                "destination": str(folder / "TXT" / "a.txt"),
                                "category": "TXT", "size": 12}], [], False)
            self.assertEqual(page.bar_chart.accessibleName(), "Size by Category")
            self.assertIn("TXT: 1 files", page.bar_chart.accessibleDescription())
            self.assertIn("TXT: 1 files", page.breakdown.accessibleDescription())
            page.deleteLater()

    def test_history_filter_shows_only_selected_batch(self):
        page = app.HistoryPage("sorted")
        sessions = []
        for number, folder in enumerate(("A", "B"), 1):
            sessions.append({"batch_id": folder, "number": number,
                             "selected_path": f"C:/fixture/{folder}",
                             "selected_folder": folder, "session_date": "2026-01-01 00:00:00",
                             "total_files": 1, "categories": {"TXT": {"total": 1, "undone": 0}},
                             "archived_total": 0, "archived_still_archived": 0,
                             "undo_status": "Not undone", "problems": None})
        page.set_sessions(sessions)
        page._choose_filter("C:/fixture/B")
        self.qt_app.processEvents()
        self.assertEqual(set(page.cards), {"B"})
        page.deleteLater()

    def test_preview_list_is_keyboard_focusable_with_full_paths(self):
        page = app.AnalysisPage()
        view = page.files_view
        self.assertEqual(view.focusPolicy(), app.Qt.FocusPolicy.TabFocus)
        self.assertEqual(view.accessibleName(), "Files and planned destinations")
        page.files_model.set_items([{"name": "a.txt", "tooltip": "C:/a.txt\n→ C:/TXT/a.txt"}])
        index = page.files_model.index(0)
        self.assertEqual(page.files_model.data(index, app.Qt.ItemDataRole.DisplayRole), "a.txt")
        self.assertIn("C:/TXT/a.txt", page.files_model.data(index, app.Qt.ItemDataRole.AccessibleTextRole))
        page.deleteLater()


if __name__ == "__main__":
    unittest.main()
