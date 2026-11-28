"""Histórico e navegação sem depender de Qt."""

import unittest
from dataclasses import FrozenInstanceError

from paging_simulator.core.models import AccessType, Algorithm, Reference
from paging_simulator.core.simulator import Simulator
from paging_simulator.presentation.player import Player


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


if __name__ == "__main__":
    unittest.main()
