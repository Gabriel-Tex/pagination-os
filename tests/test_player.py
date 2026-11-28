"""Histórico e navegação sem depender de Qt."""

import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

from paging_simulator.core.models import AccessType, Algorithm, Reference
from paging_simulator.core.simulator import Simulator
from paging_simulator.presentation.player import Player
from paging_simulator.trace import read_trace


def references(*pages: int) -> tuple[Reference, ...]:
    """Cria uma cadeia curta de leituras para os testes."""

    return tuple(Reference(page, AccessType.READ, step) for step, page in enumerate(pages, 1))


class PlayerAdvanceTests(unittest.TestCase):
    def test_position_zero_has_empty_frames_and_zero_metrics(self) -> None:
        player = Player(Simulator(references(0, 1), 3, Algorithm.CLOCK))
        state = player.state

        self.assertEqual((player.position, player.total, player.cached_steps), (0, 2, 0))
        self.assertEqual((state.position, state.total, state.record), (0, 2, None))
        self.assertEqual([frame.frame_id for frame in state.frames], [0, 1, 2])
        self.assertTrue(all(frame.page_id is None for frame in state.frames))
        self.assertEqual((state.page_faults, state.evictions, state.disk_writes), (0, 0, 0))
        self.assertEqual((state.fault_rate, state.clock_hand), (0.0, 0))

    def test_advance_calculates_one_step_and_end_does_not_add_another(self) -> None:
        simulator = Simulator(references(0, 1, 0), 2, Algorithm.FIFO)
        player = Player(simulator)
        first = player.advance()
        self.assertEqual((player.position, simulator.position, player.cached_steps), (1, 1, 1))
        self.assertEqual([frame.page_id for frame in first.frames], [0, None])
        self.assertEqual((first.record.step, first.record.frame_id), (1, 0))
        self.assertEqual((first.page_faults, first.fault_rate), (1, 100.0))

        second = player.advance()
        third = player.advance()
        self.assertEqual((second.record.reference.page_id, third.record.reference.page_id), (1, 0))
        self.assertTrue(third.record.hit)
        self.assertEqual((player.position, simulator.position, player.cached_steps), (3, 3, 3))
        self.assertEqual(player.advance(), third)
        self.assertEqual((player.position, simulator.position, player.cached_steps), (3, 3, 3))
        self.assertEqual([frame.page_id for frame in first.frames], [0, None])

    def test_history_preserves_bits_metrics_and_clock_pointer(self) -> None:
        trace = (
            Reference(1, AccessType.WRITE, 1),
            Reference(2, AccessType.READ, 2),
            Reference(3, AccessType.READ, 3),
            Reference(4, AccessType.READ, 4),
        )
        player = Player(Simulator(trace, 3, Algorithm.CLOCK))
        states = [player.advance() for _ in trace]
        last = states[-1]

        self.assertEqual([frame.page_id for frame in last.frames], [4, 2, 3])
        self.assertEqual((last.record.loaded_page_id, last.record.evicted_page_id), (4, 1))
        self.assertTrue(last.record.disk_write)
        self.assertEqual((last.page_faults, last.evictions, last.disk_writes), (4, 1, 1))
        self.assertEqual((last.clock_hand, last.record.cleared_reference_frames), (1, (0, 1, 2)))
        self.assertTrue(states[0].frames[0].modified)
        self.assertEqual(states[0].clock_hand, 0)
        with self.assertRaises(FrozenInstanceError):
            last.frames[0].page_id = 99

    def test_nru_snapshot_shows_reset_after_fourth_reference(self) -> None:
        trace = (
            Reference(1, AccessType.WRITE, 1),
            Reference(2, AccessType.READ, 2),
            Reference(1, AccessType.READ, 3),
            Reference(3, AccessType.READ, 4),
        )
        player = Player(Simulator(trace, 3, Algorithm.NRU))
        states = [player.advance() for _ in trace]
        self.assertTrue(states[-1].record.nru_reset)
        self.assertTrue(all(not frame.referenced for frame in states[-1].frames))
        self.assertTrue(states[-1].frames[0].modified)
        self.assertTrue(states[2].frames[0].referenced)

    def test_player_requires_fresh_simulator(self) -> None:
        simulator = Simulator(references(1), 1)
        simulator.advance()
        with self.assertRaises(ValueError):
            Player(simulator)


class PlayerNavigationTests(unittest.TestCase):
    def test_back_restores_clock_frames_bits_metrics_and_pointer(self) -> None:
        trace = (
            Reference(1, AccessType.WRITE, 1),
            Reference(2, AccessType.READ, 2),
            Reference(3, AccessType.READ, 3),
            Reference(4, AccessType.READ, 4),
            Reference(2, AccessType.READ, 5),
            Reference(5, AccessType.READ, 6),
        )
        simulator = Simulator(trace, 3, Algorithm.CLOCK)
        player = Player(simulator)
        states = [player.advance() for _ in trace]

        self.assertEqual(player.back(), states[4])
        self.assertIs(player.state.record, states[4].record)
        self.assertEqual((player.state.clock_hand, player.state.disk_writes), (1, 1))
        self.assertEqual(player.back(), states[3])
        self.assertEqual([frame.referenced for frame in player.state.frames], [True, False, False])
        self.assertEqual(player.state.record.cleared_reference_frames, (0, 1, 2))
        self.assertEqual(player.state.page_faults, 4)
        self.assertEqual(simulator.position, 6)

    def test_back_at_zero_and_restart_preserve_cached_records(self) -> None:
        simulator = Simulator(references(1, 2, 1), 2)
        player = Player(simulator)
        initial = player.state
        self.assertEqual(player.back(), initial)
        first = player.advance()
        second = player.advance()

        self.assertEqual(player.restart(), initial)
        self.assertEqual((player.position, player.cached_steps, simulator.position), (0, 2, 2))
        with patch.object(simulator, "advance", wraps=simulator.advance) as advance:
            self.assertIs(player.advance().record, first.record)
            self.assertIs(player.advance().record, second.record)
            self.assertEqual(player.back(), first)
            self.assertIs(player.advance().record, second.record)
            advance.assert_not_called()
        self.assertEqual((player.cached_steps, simulator.position), (2, 2))

    def test_nru_back_restores_pre_reset_and_post_reset_bits(self) -> None:
        trace = (
            Reference(1, AccessType.WRITE, 1),
            Reference(2, AccessType.READ, 2),
            Reference(1, AccessType.READ, 3),
            Reference(3, AccessType.READ, 4),
            Reference(4, AccessType.READ, 5),
        )
        player = Player(Simulator(trace, 3, Algorithm.NRU))
        states = [player.advance() for _ in trace]
        self.assertEqual(player.back(), states[3])
        self.assertTrue(player.state.record.nru_reset)
        self.assertTrue(all(not frame.referenced for frame in player.state.frames))
        self.assertTrue(player.state.frames[0].modified)
        self.assertEqual(player.back(), states[2])
        self.assertTrue(states[2].frames[0].referenced)

    def test_run_to_end_calculates_missing_steps_once(self) -> None:
        simulator = Simulator(references(1, 2, 3, 1, 4), 3, Algorithm.LRU)
        player = Player(simulator)
        player.advance()
        player.advance()
        player.back()
        with patch.object(simulator, "advance", wraps=simulator.advance) as advance:
            final = player.run_to_end()
            self.assertEqual(advance.call_count, 3)
            self.assertEqual((player.position, player.cached_steps, simulator.position), (5, 5, 5))
            self.assertEqual(player.run_to_end(), final)
            player.restart()
            self.assertEqual(player.run_to_end(), final)
            self.assertEqual(advance.call_count, 3)

    def test_run_to_end_matches_summary_for_all_policies(self) -> None:
        trace = Path(__file__).resolve().parents[1] / "examples" / "escritas.trace"
        refs = read_trace(trace)
        for algorithm in Algorithm:
            with self.subTest(algorithm=algorithm):
                player = Player(Simulator(refs, 3, algorithm))
                final = player.run_to_end()
                direct = Simulator(refs, 3, algorithm)
                while direct.has_next:
                    direct.advance(observe=False)
                summary = direct.summary()
                self.assertEqual((final.position, final.total), (len(refs), len(refs)))
                self.assertEqual(final.frames, summary.final_frames)
                self.assertEqual(
                    (final.page_faults, final.evictions, final.disk_writes, final.fault_rate),
                    (summary.page_faults, summary.evictions, summary.disk_writes, summary.fault_rate),
                )

    def test_empty_trace_navigation_stays_at_zero(self) -> None:
        player = Player(Simulator((), 2, Algorithm.OPT))
        initial = player.state
        self.assertEqual(player.run_to_end(), initial)
        self.assertEqual(player.back(), initial)
        self.assertEqual(player.restart(), initial)
        self.assertEqual(player.advance(), initial)
        self.assertEqual(player.cached_steps, 0)

    def test_final_state_matches_cli_for_same_trace_and_policy(self) -> None:
        root = Path(__file__).resolve().parents[1]
        trace = root / "examples" / "escritas.trace"
        final = Player(Simulator(read_trace(trace), 3, Algorithm.NRU)).run_to_end()
        result = subprocess.run(
            [sys.executable, "-S", str(root / "pager.py"),
             "--algo", "nru", "--frames", "3", "--trace", str(trace)],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Referências: {final.position}", result.stdout)
        self.assertIn(f"Faltas de página: {final.page_faults}", result.stdout)
        self.assertIn(f"Taxa de faltas: {final.fault_rate:.2f}%", result.stdout)
        self.assertIn(f"Evicções: {final.evictions}", result.stdout)
        self.assertIn(f"Escritas em disco: {final.disk_writes}", result.stdout)
        pages = "  ".join(str(frame.page_id) for frame in final.frames)
        self.assertIn(f"page_ids:   {pages}", result.stdout)


if __name__ == "__main__":
    unittest.main()
