"""Production DatabaseManager migration checks with disposable SQLite files."""
import ast
from datetime import datetime
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from typing import Optional


SOURCE = Path(__file__).parents[1] / "src" / "sorting_machine.py"
tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
manager_node = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "DatabaseManager")
scope = {"Path": Path, "sqlite3": sqlite3, "datetime": datetime, "Optional": Optional,
         "DATABASE_PATH": Path("unused.db")}
exec(compile(ast.Module(body=[manager_node], type_ignores=[]), str(SOURCE), "exec"), scope)
DatabaseManager = scope["DatabaseManager"]


class DatabaseMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "sorting_history.db"

    def legacy_database(self):
        connection = sqlite3.connect(self.database)
        try:
            connection.execute("""CREATE TABLE sorting_history (
                id INTEGER PRIMARY KEY, batch_id TEXT NOT NULL,
                original_path TEXT NOT NULL, destination_path TEXT NOT NULL,
                filename TEXT NOT NULL, timestamp TEXT NOT NULL)""")
            connection.execute("""INSERT INTO sorting_history VALUES
                (1, 'batch', 'original.txt', 'TXT/original.txt', 'original.txt', '2020')""")
            connection.commit()
        finally:
            connection.close()

    def test_fresh_database_initializes_without_backup(self):
        manager = DatabaseManager(self.database)
        try:
            self.assertEqual(manager.connection.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            tables = {row[0] for row in manager.connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue({"sorting_history", "archived_folders", "undo_problems",
                             "archive_cleanup_problems"}.issubset(tables))
        finally:
            manager.connection.close()
        self.assertEqual(list(self.database.parent.glob("sorting_history.before-upgrade.*.db")), [])

    def test_legacy_rows_survive_repeated_upgrade(self):
        self.legacy_database()
        for _ in range(2):
            manager = DatabaseManager(self.database)
            try:
                row = manager.connection.execute(
                    "SELECT id, batch_id, original_path, undone, created_folder FROM sorting_history"
                ).fetchone()
                self.assertEqual(row, (1, "batch", "original.txt", 0, 0))
                self.assertIsNotNone(manager.connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='undo_problems'"
                ).fetchone())
            finally:
                manager.connection.close()
        backups = list(self.database.parent.glob("sorting_history.before-upgrade.*.db"))
        self.assertEqual(len(backups), 1)
        backup = sqlite3.connect(backups[0])
        try:
            self.assertEqual(backup.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(backup.execute("SELECT COUNT(*) FROM sorting_history").fetchone()[0], 1)
        finally:
            backup.close()

    def test_backup_failure_blocks_schema_change(self):
        self.legacy_database()
        with patch.object(DatabaseManager, "backup", return_value=None):
            with self.assertRaises(RuntimeError):
                DatabaseManager(self.database)
        connection = sqlite3.connect(self.database)
        try:
            names = {row[1] for row in connection.execute("PRAGMA table_info(sorting_history)")}
            self.assertNotIn("undone", names)
            self.assertNotIn("created_folder", names)
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name='undo_problems'").fetchone())
        finally:
            connection.close()

    def test_invalid_backup_blocks_schema_change(self):
        self.legacy_database()
        invalid = self.database.parent / "invalid.db"
        invalid.write_bytes(b"not a sqlite database")
        with patch.object(DatabaseManager, "backup", return_value=invalid):
            with self.assertRaises(RuntimeError):
                DatabaseManager(self.database)
        connection = sqlite3.connect(self.database)
        try:
            names = {row[1] for row in connection.execute("PRAGMA table_info(sorting_history)")}
            self.assertNotIn("undone", names)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM sorting_history").fetchone()[0], 1)
        finally:
            connection.close()

    def test_incompatible_schema_rolls_back(self):
        connection = sqlite3.connect(self.database)
        try:
            connection.execute("CREATE TABLE sorting_history (id INTEGER PRIMARY KEY, filename TEXT)")
            connection.execute("INSERT INTO sorting_history VALUES (1, 'keep')")
            connection.commit()
        finally:
            connection.close()
        with self.assertRaises(sqlite3.Error):
            DatabaseManager(self.database)
        connection = sqlite3.connect(self.database)
        try:
            self.assertEqual(connection.execute("SELECT * FROM sorting_history").fetchall(), [(1, "keep")])
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name='archived_folders'").fetchone())
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
