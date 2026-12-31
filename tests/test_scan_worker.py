"""Read-only scan behavior with disposable files and no GUI event loop."""
import ast
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch


SOURCE = Path(__file__).parents[1] / "src" / "sorting_machine.py"
tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
scan_node = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                 and node.name == "ScanWorker")


class Signal:
    def __init__(self, *args):
        self.events = []

    def emit(self, *args):
        self.events.append(args)


class QThread:
    pass


class FileClassifier:
    @staticmethod
    def is_sorter_destination_folder(name):
        return name == "TXT"

    @staticmethod
    def get_destination_folder(path):
        return path.suffix[1:].upper() or "OTHER"


class DestinationPlanner:
    @staticmethod
    def plan_destination(root, source, reserved):
        return root / FileClassifier.get_destination_folder(source) / source.name


scope = dict(Path=Path, os=os, threading=threading, Signal=Signal, QThread=QThread,
             FileClassifier=FileClassifier, DestinationPlanner=DestinationPlanner,
             validate_sort_root=lambda folder: folder,
             is_sort_metadata=lambda path: False,
             is_path_redirect=lambda path: path.is_symlink() or path.is_junction(),
             is_active_app_file=lambda path: False,
             IGNORABLE_FILENAMES={"desktop.ini", "thumbs.db"},
             normalized_path=lambda path: str(path).casefold())
exec(compile(ast.Module(body=[scan_node], type_ignores=[]), str(SOURCE), "exec"), scope)
ScanWorker = scope["ScanWorker"]


class ScanWorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for signal in (ScanWorker.progress, ScanWorker.completed, ScanWorker.failed):
            signal.events.clear()

    def test_nested_scan_keeps_files_untouched(self):
        nested = self.root / "nested"
        nested.mkdir()
        source = nested / "photo.jpg"
        source.write_bytes(b"image bytes")
        (self.root / "desktop.ini").write_text("keep")
        sorted_folder = self.root / "TXT"
        sorted_folder.mkdir()
        (sorted_folder / "old.txt").write_text("already sorted")
        before = {str(path.relative_to(self.root)): path.read_bytes()
                  for path in self.root.rglob("*") if path.is_file()}
        ScanWorker(self.root).run()
        files, errors, cancelled = ScanWorker.completed.events[-1]
        after = {str(path.relative_to(self.root)): path.read_bytes()
                 for path in self.root.rglob("*") if path.is_file()}
        self.assertEqual(before, after)
        self.assertEqual([Path(item["source"]) for item in files], [source])
        self.assertEqual(errors, [])
        self.assertFalse(cancelled)

    def test_walk_error_is_reported(self):
        def denied_walk(folder, *, followlinks, onerror):
            onerror(PermissionError(13, "Access denied", str(self.root / "blocked")))
            yield str(self.root), [], []

        with patch.object(os, "walk", denied_walk):
            ScanWorker(self.root).run()
        files, errors, cancelled = ScanWorker.completed.events[-1]
        self.assertEqual(files, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("blocked", errors[0])
        self.assertFalse(cancelled)

    def test_cancelled_scan_is_incomplete(self):
        worker = ScanWorker(self.root)
        worker.request_cancel()
        worker.run()
        files, errors, cancelled = ScanWorker.completed.events[-1]
        self.assertEqual(files, [])
        self.assertEqual(errors, [])
        self.assertTrue(cancelled)

    def test_rejected_root_reports_failure(self):
        with patch.dict(scope, {"validate_sort_root": lambda folder: (_ for _ in ()).throw(
                ValueError("protected folder"))}):
            ScanWorker(self.root).run()
        self.assertIn("protected folder", ScanWorker.failed.events[-1][0])
        self.assertEqual(ScanWorker.completed.events, [])


if __name__ == "__main__":
    unittest.main()
