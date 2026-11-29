"""Controles da janela visual, executados quando PySide6 está instalado."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6 import __version__ as qt_version
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest

    from paging_simulator.presentation.gui import GuiWindow
except ModuleNotFoundError:
    QApplication = None
    GuiWindow = None
    QTest = None
    qt_version = None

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

    def test_frame_cards_show_zero_bits_hit_entry_and_dirty_victim(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "eventos.trace"
            trace.write_text("0 W\n0 R\n1 R\n2 R\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.frames_edit.setText("2")
            self.window.load_button.click()

            cards = self.window.frame_view.frame_cards
            self.assertEqual([card.frame_id for card in cards], [0, 1])
            self.assertEqual([card.page_label.text() for card in cards], ["Vazio", "Vazio"])
            self.assertTrue(all("R: —" in card.bits_label.text() for card in cards))
            initial = self.window.player.state

            self.window.advance_button.click()
            self.assertEqual(cards[0].page_label.text(), "Página 0")
            self.assertEqual(cards[0].bits_label.text(), "R: 1   M: 1")
            self.assertEqual(cards[0].property("event_kind"), "load")
            self.assertEqual(cards[0].event_label.text(), "Entrou página 0")

            self.window.advance_button.click()
            self.assertEqual(cards[0].property("event_kind"), "hit")
            self.assertIn("Acessos: 2", cards[0].metadata_label.text())
            self.window.advance_button.click()
            self.assertEqual(cards[1].page_label.text(), "Página 1")
            self.window.advance_button.click()
            self.assertEqual(cards[0].page_label.text(), "Página 2")
            self.assertEqual(cards[0].property("event_kind"), "replacement")
            self.assertIn("Entrou página 2", cards[0].event_label.text())
            self.assertIn("Saiu página 0", cards[0].event_label.text())
            self.assertIn("Escrita em disco", cards[0].event_label.text())
            self.assertEqual(self.window.step_label.text(), "Passo 4 de 4 — falta")
            self.assertFalse(self.window.advance_button.isEnabled())

            # O desenho volta ao snapshot recebido mesmo com o núcleo no fim.
            self.window.frame_view.display(initial)
            self.assertEqual([card.page_label.text() for card in cards], ["Vazio", "Vazio"])

    def test_nru_reset_bits_come_from_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "nru.trace"
            trace.write_text("1 W\n2\n3\n4\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.frames_edit.setText("4")
            self.window.algorithm_combo.setCurrentIndex(4)
            self.window.load_button.click()
            for _ in range(4):
                self.window.advance_button.click()
            cards = self.window.frame_view.frame_cards
            self.assertTrue(all(card.bits_label.text().startswith("R: 0") for card in cards))
            self.assertEqual(cards[0].bits_label.text(), "R: 0   M: 1")

    def test_many_frames_remain_reachable_in_narrow_window(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "one.trace"
            trace.write_text("1\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.frames_edit.setText("40")
            self.window.load_button.click()
            self.window.resize(390, 420)
            self.window.show()
            self.app.processEvents()

            cards = self.window.frame_view.frame_cards
            self.assertEqual([card.frame_id for card in cards], list(range(40)))
            scrollbar = self.window.frame_view.verticalScrollBar()
            self.assertGreater(scrollbar.maximum(), 0)
            self.window.frame_view.ensureWidgetVisible(cards[-1])
            self.app.processEvents()
            self.assertGreater(scrollbar.value(), 0)
            self.assertTrue(self.window.load_button.isVisible())
            self.assertTrue(self.window.advance_button.isVisible())

    def test_compact_map_and_narrow_layout_follow_visible_step(self) -> None:
        root = Path(__file__).resolve().parents[1]
        self.window.trace_edit.setText(str(root / "examples" / "escritas.trace"))
        self.window.load_button.click()
        self.window.show()
        self.app.processEvents()
        self.window.advance_button.click()
        self.assertEqual(self.window.memory_strip.state, self.window.player.state)
        self.assertIn("Frame 0: página 1", self.window.memory_strip.toolTip())
        self.assertIn("ATUAL 1: 1W", self.window.sequence_label.text())
        self.assertIn("PRÓXIMA 2: 2R", self.window.sequence_label.text())
        self.assertEqual(self.window.metric_values["faults"].text(), "1")
        self.window.algorithm_combo.setCurrentIndex(1)
        self.assertIn("Campos alterados", self.window.loaded_config_label.text())
        self.assertIn("FIFO remove", self.window.explanation_label.text())
        self.window.advance_button.click()
        self.assertIn("FIFO remove", self.window.explanation_label.text())

        # A redução ocorre depois de a janela ter sido exibida em largura ampla.
        self.window.resize(390, 600)
        self.app.processEvents()
        self.assertLessEqual(
            self.window.page_content.width(), self.window.page_scroll.viewport().width()
        )
        self.assertTrue(self.window.load_button.isVisible())
        self.assertTrue(self.window.advance_button.isVisible())
        self.assertGreaterEqual(self.window.advance_button.height(), 30)

    def test_changing_frame_count_clears_previous_visible_cards(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "one.trace"
            trace.write_text("1\n2\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.frames_edit.setText("2")
            self.window.load_button.click()
            self.window.show()
            self.window.advance_button.click()
            self.app.processEvents()

            old_cards = self.window.frame_view.frame_cards
            self.assertEqual(old_cards[0].page_label.text(), "Página 1")
            self.window.frames_edit.setText("40")
            self.window.load_button.click()
            self.window.resize(390, 420)
            self.app.processEvents()

            new_cards = self.window.frame_view.frame_cards
            self.assertEqual(len(new_cards), 40)
            self.assertEqual(new_cards[0].page_label.text(), "Vazio")
            self.assertFalse(old_cards[0].isVisible())
            self.assertGreater(self.window.frame_view.verticalScrollBar().maximum(), 0)

    def test_event_and_metrics_match_cli_through_dirty_evictions(self) -> None:
        root = Path(__file__).resolve().parents[1]
        trace = root / "examples" / "escritas.trace"
        self.window.trace_edit.setText(str(trace))
        self.window.frames_edit.setText("3")
        self.window.load_button.click()

        self.assertEqual(self.window.step_label.text(), "Passo 0 de 10")
        self.assertEqual(self.window.event_label.text(), "Aguardando a primeira referência.")
        self.assertIn("Referências: 0", self.window.metrics_label.text())
        self.assertIn("Faltas: 0", self.window.metrics_label.text())
        self.assertIn("Taxa de faltas: 0.00%", self.window.metrics_label.text())
        self.assertTrue(self.window.clock_label.isHidden())

        self.window.advance_button.click()
        self.assertIn("Página 1 · acesso W", self.window.event_label.text())
        self.assertIn("entrou página 1 no frame 0", self.window.event_label.text())
        for _ in range(4):
            self.window.advance_button.click()
        self.assertIn("saiu página 1", self.window.event_label.text())
        self.assertIn("escrita em disco", self.window.event_label.text())

        while self.window.advance_button.isEnabled():
            self.window.advance_button.click()
        result = subprocess.run(
            [sys.executable, "-S", str(root / "pager.py"),
             "--algo", "fifo", "--frames", "3", "--trace", str(trace)],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.window.step_label.text(), "Passo 10 de 10 — acerto")
        self.assertIn("Referências: 10", self.window.metrics_label.text())
        self.assertIn("Faltas: 6", self.window.metrics_label.text())
        self.assertIn("Taxa de faltas: 60.00%", self.window.metrics_label.text())
        self.assertIn("Evicções: 3", self.window.metrics_label.text())
        self.assertIn("Escritas em disco: 3", self.window.metrics_label.text())
        for line in ("Referências: 10", "Faltas de página: 6", "Taxa de faltas: 60.00%",
                     "Evicções: 3", "Escritas em disco: 3"):
            self.assertIn(line, result.stdout)

    def test_clock_pointer_and_nru_reset_follow_visible_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "clock.trace"
            trace.write_text("1\n2\n3\n4\n2\n5\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.frames_edit.setText("3")
            self.window.algorithm_combo.setCurrentIndex(3)  # Clock
            self.window.load_button.click()
            self.assertEqual(self.window.clock_label.text(), "Ponteiro Clock: 0")
            for _ in range(4):
                self.window.advance_button.click()
            self.assertEqual(self.window.clock_label.text(), "Ponteiro Clock: 1")
            self.assertEqual(self.window.player.state.clock_hand, 1)
            self.window.advance_button.click()
            self.window.advance_button.click()
            self.assertEqual(self.window.clock_label.text(), "Ponteiro Clock: 0")
            self.assertEqual(self.window.player.state.clock_hand, 0)

            trace.write_text("1 W\n2\n3\n4\n", encoding="utf-8")
            self.window.algorithm_combo.setCurrentIndex(4)  # NRU
            self.window.frames_edit.setText("4")
            self.window.load_button.click()
            self.assertTrue(self.window.clock_label.isHidden())
            for _ in range(4):
                self.window.advance_button.click()
            self.assertIn("bits R limpos após a referência", self.window.event_label.text())

    def test_navigation_restores_same_frames_event_and_metrics_without_recomputation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "navigate.trace"
            trace.write_text("0 W\n1\n0\n2\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.frames_edit.setText("2")
            self.window.load_button.click()
            player = self.window.player

            self.assertFalse(self.window.back_button.isEnabled())
            self.assertFalse(self.window.restart_button.isEnabled())
            self.assertTrue(self.window.advance_button.isEnabled())
            self.assertTrue(self.window.run_button.isEnabled())

            self.window.advance_button.click()
            first = player.state
            self.window.advance_button.click()
            second = player.state
            self.assertEqual(player.position, 2)
            self.assertTrue(self.window.back_button.isEnabled())
            self.window.back_button.click()
            self.assertEqual(player.state, first)
            self.assertEqual(self.window.frame_view.frame_cards[0].page_label.text(), "Página 0")
            self.assertEqual(self.window.frame_view.frame_cards[1].page_label.text(), "Vazio")
            self.assertIn("Referências: 1", self.window.metrics_label.text())
            self.assertIn("Página 0 · acesso W", self.window.event_label.text())

            with patch.object(player._simulator, "advance", wraps=player._simulator.advance) as advance:
                self.window.advance_button.click()
                self.assertIs(player.state.record, second.record)
                self.window.restart_button.click()
                self.assertEqual(player.position, 0)
                self.assertTrue(all(card.page_label.text() == "Vazio"
                                    for card in self.window.frame_view.frame_cards))
                self.assertIn("Taxa de faltas: 0.00%", self.window.metrics_label.text())
                self.assertEqual(self.window.event_label.text(), "Aguardando a primeira referência.")
                self.window.advance_button.click()
                self.assertIs(player.state.record, first.record)
                advance.assert_not_called()
            self.assertTrue(self.window.back_button.isEnabled())

    def test_run_to_end_stops_at_last_step_and_reuses_cached_history(self) -> None:
        root = Path(__file__).resolve().parents[1]
        trace = root / "examples" / "silberschatz2001.trace"
        self.window.trace_edit.setText(str(trace))
        self.window.algorithm_combo.setCurrentIndex(1)  # LRU
        self.window.frames_edit.setText("3")
        self.window.load_button.click()
        player = self.window.player
        self.window.advance_button.click()
        self.window.advance_button.click()
        self.window.back_button.click()

        self.window.run_button.click()
        QTest.qWait(100)
        self.assertEqual(player.position, 20)
        self.assertEqual(player.cached_steps, 20)
        self.assertEqual(self.window.step_label.text(), "Passo 20 de 20 — acerto")
        self.assertIn("Faltas: 12", self.window.metrics_label.text())
        self.assertIn("Taxa de faltas: 60.00%", self.window.metrics_label.text())
        self.assertEqual(
            [card.page_label.text() for card in self.window.frame_view.frame_cards],
            ["Página 1", "Página 0", "Página 7"],
        )
        self.assertFalse(self.window.advance_button.isEnabled())
        self.assertFalse(self.window.run_button.isEnabled())
        self.assertTrue(self.window.back_button.isEnabled())
        self.assertTrue(self.window.restart_button.isEnabled())

        self.window.back_button.click()
        self.assertEqual(player.position, 19)
        self.assertIn("Referências: 19", self.window.metrics_label.text())
        with patch.object(player._simulator, "advance", wraps=player._simulator.advance) as advance:
            self.window.run_button.click()
            QTest.qWait(50)
            self.assertEqual(player.position, 20)
            advance.assert_not_called()
        self.window.restart_button.click()
        self.assertEqual(player.position, 0)
        self.assertEqual(self.window.step_label.text(), "Passo 0 de 20")

    def test_empty_trace_disables_navigation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "empty.trace"
            trace.write_text("# vazio\n", encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.load_button.click()
            self.assertEqual((self.window.player.position, self.window.player.total), (0, 0))
            for button in (self.window.back_button, self.window.advance_button,
                           self.window.run_button, self.window.restart_button):
                self.assertFalse(button.isEnabled())
            self.window.back_one()
            self.window.advance_one()
            self.window.restart()
            self.window.toggle_run()
            self.assertEqual(self.window.player.position, 0)

    def test_long_run_yields_to_events_and_can_be_stopped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "long.trace"
            trace.write_text("0\n1\n" * 2500, encoding="utf-8")
            self.window.trace_edit.setText(str(trace))
            self.window.frames_edit.setText("1")
            self.window.load_button.click()
            self.window._batch_size = 5
            self.window.run_button.click()
            self.assertEqual(self.window.player.position, 0)
            self.assertTrue(self.window._running)
            self.assertEqual(self.window.run_button.text(), "Parar")
            self.assertFalse(self.window.load_button.isEnabled())

            QTest.qWait(20)
            intermediate = self.window.player.position
            self.assertGreater(intermediate, 0)
            self.assertLess(intermediate, self.window.player.total)
            self.window.run_button.click()
            self.assertFalse(self.window._running)
            self.assertTrue(self.window.load_button.isEnabled())
            self.assertEqual(self.window.run_button.text(), "Executar até o fim")
            QTest.qWait(20)
            self.assertEqual(self.window.player.position, intermediate)

    def test_pinned_qt_version_matches_tested_runtime(self) -> None:
        requirements = Path(__file__).resolve().parents[1] / "requirements-gui.txt"
        self.assertEqual(requirements.read_text(encoding="utf-8").strip(),
                         f"PySide6=={qt_version}")

    def test_seven_policies_match_cli_on_read_and_write_traces(self) -> None:
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            external_trace = Path(directory) / "externo.trace"
            external_trace.write_text("0 W\n1\n0\n2\n", encoding="utf-8")
            cases = (
                (root / "examples" / "silberschatz2001.trace", 3),
                (root / "examples" / "belady.trace", 4),
                (root / "examples" / "escritas.trace", 3),
                (external_trace, 1),
            )
            for trace, frame_count in cases:
                for index, algorithm in enumerate(Algorithm):
                    with self.subTest(trace=trace.name, frames=frame_count, algorithm=algorithm):
                        self.window.trace_edit.setText(str(trace))
                        self.window.frames_edit.setText(str(frame_count))
                        self.window.algorithm_combo.setCurrentIndex(index)
                        self.window.load_button.click()
                        self.assertEqual(self.window.player.position, 0)
                        self.assertEqual(len(self.window.frame_view.frame_cards), frame_count)
                        self.window.run_button.click()
                        for _ in range(50):
                            if self.window.player.position == self.window.player.total:
                                break
                            QTest.qWait(10)
                        state = self.window.player.state
                        self.assertEqual(state.position, state.total)

                        cli = subprocess.run(
                            [sys.executable, "-S", str(root / "pager.py"),
                             "--algo", algorithm.value, "--frames", str(frame_count),
                             "--trace", str(trace)],
                            cwd=root,
                            capture_output=True,
                            text=True,
                            check=False,
                        )
                        self.assertEqual(cli.returncode, 0, cli.stderr)
                        summary = cli.stdout.splitlines()
                        expected = {
                            "Referências": state.position,
                            "Faltas de página": state.page_faults,
                            "Evicções": state.evictions,
                            "Escritas em disco": state.disk_writes,
                        }
                        for label, value in expected.items():
                            self.assertIn(f"{label}: {value}", summary)
                        self.assertIn(f"Taxa de faltas: {state.fault_rate:.2f}%", summary)
                        page_tokens = summary[-1].split(":", 1)[1].split()
                        cli_pages = [None if token == "." else int(token) for token in page_tokens]
                        gui_pages = [frame.page_id for frame in state.frames]
                        self.assertEqual(gui_pages, cli_pages)
                        self.assertEqual(
                            [card.page_label.text() for card in self.window.frame_view.frame_cards],
                            ["Vazio" if page is None else f"Página {page}" for page in cli_pages],
                        )
                        self.assertIn(f"Faltas: {state.page_faults}", self.window.metrics_label.text())
                        self.assertIn(f"Escritas em disco: {state.disk_writes}",
                                      self.window.metrics_label.text())


if __name__ == "__main__":
    unittest.main()
