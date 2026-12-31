"""Undo path guard tests using disposable directory trees."""
import ast
from pathlib import Path
import tempfile
import unittest


SOURCE = Path(__file__).parents[1] / "src" / "sorting_machine.py"
tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
guard_node = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                  and node.name == "validate_undo_paths")
scope = {"Path": Path, "validate_sort_root": lambda root: root,
         "is_path_redirect": lambda path: path.is_symlink() or path.is_junction(),
         "is_sort_metadata": lambda path: False}
exec(compile(ast.Module(body=[guard_node], type_ignores=[]), str(SOURCE), "exec"), scope)
validate_undo_paths = scope["validate_undo_paths"]


class UndoPathValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_regular_paths_inside_root_are_allowed(self):
        validate_undo_paths(self.root, self.root / "TXT" / "a.txt", self.root / "a.txt")

    def test_path_outside_root_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_undo_paths(self.root, self.root / "TXT" / "a.txt",
                                self.root.parent / "elsewhere.txt")

    def test_protected_root_is_rejected(self):
        old = scope["validate_sort_root"]
        try:
            scope["validate_sort_root"] = lambda root: (_ for _ in ()).throw(ValueError("protected"))
            with self.assertRaisesRegex(ValueError, "protected"):
                validate_undo_paths(self.root, self.root / "TXT" / "a.txt", self.root / "a.txt")
        finally:
            scope["validate_sort_root"] = old

    def test_redirected_ancestor_is_rejected(self):
        actual = self.root / "actual"
        actual.mkdir()
        redirect = self.root / "link"
        try:
            redirect.symlink_to(actual, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("This Windows account cannot create a symlink")
        with self.assertRaisesRegex(ValueError, "redirected"):
            validate_undo_paths(self.root, redirect / "a.txt", self.root / "a.txt")

    def test_redirected_ancestor_is_rejected_without_symlink_privilege(self):
        redirected = self.root / "link"
        old = scope["is_path_redirect"]
        try:
            scope["is_path_redirect"] = lambda path: path == redirected
            with self.assertRaisesRegex(ValueError, "redirected"):
                validate_undo_paths(self.root, redirected / "a.txt", self.root / "a.txt")
        finally:
            scope["is_path_redirect"] = old


if __name__ == "__main__":
    unittest.main()
