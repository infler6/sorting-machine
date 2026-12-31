"""Controller scan-result state transitions without opening a Qt window."""
import ast
from pathlib import Path
import unittest


SOURCE = Path(__file__).parents[1] / "src" / "sorting_machine.py"
tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
controller = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                  and node.name == "SortingMachine")
method = next(node for node in controller.body if isinstance(node, ast.FunctionDef)
              and node.name == "scan_completed")


class Theme:
    WARNING = "warning"


scope = {"plural": lambda count, word: f"{count} {word}" + ("" if count == 1 else "s"),
         "folder_display_name": lambda folder: Path(folder).name,
         "Theme": Theme}
exec(compile(ast.Module(body=[method], type_ignores=[]), str(SOURCE), "exec"), scope)
scan_completed = scope["scan_completed"]


class FakeLanding:
    def __init__(self):
        self.messages = []

    def show_message(self, *args):
        self.messages.append(args)


class FakeController:
    PAGE_ORGANIZE = "organize"
    PAGE_ANALYSIS = "analysis"

    def __init__(self):
        self.op_dialog = None
        self.selected_folder = Path("C:/fixture")
        self.file_plan = []
        self.scan_errors = []
        self.scan_cancelled = False
        self.landing = FakeLanding()
        self.pages = []
        self.analysis_calls = []
        self.warnings_shown = 0

    def show_page(self, page):
        self.pages.append(page)

    def show_scan_warnings(self):
        self.warnings_shown += 1

    def _analysis_call(self, *args):
        self.analysis_calls.append(args)


class ScanOutcomeTests(unittest.TestCase):
    def test_cancelled_partial_scan_cannot_be_sorted(self):
        controller = FakeController()
        scan_completed(controller, [{"source": "a.txt"}], [], True)
        self.assertEqual(controller.file_plan, [])
        self.assertTrue(controller.scan_cancelled)
        self.assertEqual(controller.pages, ["organize"])
        self.assertEqual(controller.analysis_calls, [])
        self.assertIn("cancelled", controller.landing.messages[-1][0])

    def test_empty_scan_with_errors_is_not_reported_as_clean(self):
        controller = FakeController()
        scan_completed(controller, [], ["blocked folder"], False)
        self.assertEqual(controller.pages, ["organize"])
        self.assertEqual(controller.warnings_shown, 1)
        self.assertIn("could not be read", controller.landing.messages[-1][0])

    def test_empty_clean_scan_has_distinct_message(self):
        controller = FakeController()
        scan_completed(controller, [], [], False)
        self.assertIn("Nothing to sort", controller.landing.messages[-1][0])
        self.assertEqual(controller.warnings_shown, 0)

    def test_complete_scan_opens_preview(self):
        controller = FakeController()
        files = [{"source": "a.txt"}]
        scan_completed(controller, files, [], False)
        self.assertEqual(controller.file_plan, files)
        self.assertEqual(controller.pages, ["analysis"])
        self.assertEqual(controller.analysis_calls[0][0], "load")


if __name__ == "__main__":
    unittest.main()
