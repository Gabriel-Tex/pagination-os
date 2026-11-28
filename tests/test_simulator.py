"""Transições, métricas e políticas do núcleo de simulação."""

import unittest
from unittest.mock import patch

from paging_simulator.core.models import AccessType, Algorithm, Reference
from paging_simulator.core.simulator import Simulator


def reference(page_id: int, line_number: int, access: AccessType = AccessType.READ) -> Reference:
    return Reference(page_id=page_id, access=access, line_number=line_number)


class SimulatorCoreTests(unittest.TestCase):
    def test_initial_state_and_frame_count_validation(self) -> None:
        with self.assertRaises(ValueError):
            Simulator([], 0)
        with self.assertRaises(ValueError):
            Simulator([], True)
        with self.assertRaises(NotImplementedError):
            Simulator([], 1, Algorithm.LRU)

        simulator = Simulator([], 3)
        self.assertFalse(simulator.has_next)
        self.assertEqual(simulator.position, 0)
        self.assertEqual([frame.page_id for frame in simulator.frame_states()], [None] * 3)
        self.assertIsNone(simulator.advance())

    def test_hits_and_free_loads_keep_snapshots_and_mapping_consistent(self) -> None:
        simulator = Simulator(
            [reference(0, 1), reference(1, 2), reference(0, 3), reference(2, 4)],
            frame_count=3,
        )
        first = simulator.advance()
        second = simulator.advance()
        hit = simulator.advance()
        last = simulator.advance()

        self.assertEqual([frame.page_id for frame in first.frames], [0, None, None])
        self.assertEqual([frame.page_id for frame in second.frames], [0, 1, None])
        self.assertTrue(hit.hit)
        self.assertEqual(hit.frame_id, 0)
        self.assertIsNone(hit.loaded_page_id)
        self.assertEqual(hit.frames[0].last_access_at, 3)
        self.assertEqual(hit.frames[0].access_count, 2)
        self.assertEqual([frame.page_id for frame in last.frames], [0, 1, 2])
        self.assertEqual(last.frame_id, 2)
        self.assertEqual(first.frames[0].last_access_at, 1)
        self.assertEqual(simulator._page_to_frame, {0: 0, 1: 1, 2: 2})
        self.assertFalse(simulator.has_next)

    def test_unobserved_step_does_not_copy_frames(self) -> None:
        simulator = Simulator([reference(7, 1)], frame_count=2)
        with patch.object(simulator, "frame_states", side_effect=AssertionError("snapshot criado")):
            self.assertIsNone(simulator.advance(observe=False))
        self.assertEqual(simulator.position, 1)
        self.assertEqual([frame.page_id for frame in simulator.frame_states()], [7, None])

    def test_full_memory_failure_preserves_state_until_policy_is_added(self) -> None:
        simulator = Simulator([reference(1, 1), reference(2, 2)], frame_count=1)
        simulator.advance()
        before = simulator.summary()
        with self.assertRaises(NotImplementedError):
            simulator.advance()
        self.assertEqual(simulator.summary(), before)
        self.assertEqual(simulator.position, 1)


if __name__ == "__main__":
    unittest.main()
