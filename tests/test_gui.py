"""Controles da janela visual, executados quando PySide6 está instalado."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    from paging_simulator.presentation.gui import GuiWindow
except ModuleNotFoundError:
    QApplication = None
    GuiWindow = None

from paging_simulator.core.models import Algorithm


@unittest.skipUnless(QApplication is not None, "PySide6 não está instalado")
class GuiConfigurationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication(["test_gui"])

    def setUp(self) -> None:
        self.window = GuiWindow()

    def tearDown(self) -> None:
        self.window.close()

    def test_form_lists_seven_algorithms_and_loads_external_trace_at_zero(self) -> None:
        self.assertEqual(
            [self.window.algorithm_combo.itemData(index) for index in range(7)], list(Algorithm)
        )
        self.assertIsNone(self.window.player)
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "externo.trace"
            trace.write_text("0 W\n1\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.frames_edit.setText("1")
            self.window.algorithm_combo.setCurrentIndex(4)  # NRU
            self.window.load_button.click()

            player = self.window.player
            self.assertIsNotNone(player)
            self.assertIs(player._simulator.algorithm, Algorithm.NRU)
            self.assertEqual((player.position, player.total), (0, 2))
            self.assertEqual(len(player.state.frames), 1)
            self.assertEqual(player.state.frames[0].page_id, None)
            self.assertEqual(self.window.step_label.text(), "Passo 0 de 2")
            self.assertEqual(self.window.error_label.text(), "")

            player.advance()
            self.window.frames_edit.setText("12")
            self.window.algorithm_combo.setCurrentIndex(2)  # Ótimo
            self.window.load_button.click()
            self.assertIsNot(self.window.player, player)
            self.assertIs(self.window.player._simulator.algorithm, Algorithm.OPT)
            self.assertEqual((self.window.player.position, len(self.window.player.state.frames)), (0, 12))
            self.assertEqual(self.window.step_label.text(), "Passo 0 de 2")

    def test_invalid_input_keeps_previous_player_and_shows_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "valid.trace"
            trace.write_text("1\n2\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.load_button.click()
            previous = self.window.player
            previous.advance()

            self.window.frames_edit.setText("0")
            self.window.load_button.click()
            self.assertIn("maior ou igual a 1", self.window.error_label.text())
            self.assertIs(self.window.player, previous)

            self.window.frames_edit.setText("abc")
            self.window.load_button.click()
            self.assertIn("inteiro", self.window.error_label.text())
            self.assertIs(self.window.player, previous)

            self.window.frames_edit.setText("3")
            self.window.trace_edit.setText(str(Path(directory) / "missing.trace"))
            self.window.load_button.click()
            self.assertIn("missing.trace", self.window.error_label.text())
            self.assertIs(self.window.player, previous)

            trace.write_text("1\n2 X\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.load_button.click()
            self.assertIn(f"{trace}:2", self.window.error_label.text())
            self.assertIs(self.window.player, previous)
            self.assertEqual(previous.position, 1)


if __name__ == "__main__":
    unittest.main()
