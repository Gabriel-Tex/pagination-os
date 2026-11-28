"""Critérios de vítima independentes do ciclo de simulação."""

import unittest
from dataclasses import dataclass

from paging_simulator.core.policies import (
    select_fifo_victim,
    select_lru_victim,
    select_opt_victim,
)


@dataclass(frozen=True)
class Resident:
    loaded_at: int
    last_access_at: int = 0


class FifoPolicyTests(unittest.TestCase):
    def test_oldest_load_wins_independently_of_frame_position(self) -> None:
        frames = (Resident(8), Resident(3), Resident(5))
        self.assertEqual(select_fifo_victim(frames), 1)
        self.assertEqual(frames, (Resident(8), Resident(3), Resident(5)))

    def test_equal_loads_use_lowest_frame_and_empty_frames_are_ignored(self) -> None:
        self.assertEqual(select_fifo_victim((None, Resident(3), Resident(3))), 1)
        with self.assertRaises(ValueError):
            select_fifo_victim((None, None))


class LruPolicyTests(unittest.TestCase):
    def test_oldest_access_wins(self) -> None:
        frames = (Resident(1, 9), Resident(2, 4), Resident(3, 7))
        self.assertEqual(select_lru_victim(frames), 1)

    def test_equal_last_access_uses_oldest_load(self) -> None:
        frames = (Resident(5, 8), Resident(2, 8), Resident(7, 9))
        self.assertEqual(select_lru_victim(frames), 1)
        with self.assertRaises(ValueError):
            select_lru_victim((None, None))


@dataclass(frozen=True)
class FutureResident:
    page_id: int
    loaded_at: int


class OptimalPolicyTests(unittest.TestCase):
    def test_never_used_again_precedes_any_future_use(self) -> None:
        frames = (FutureResident(7, 1), FutureResident(8, 2))
        self.assertEqual(select_opt_victim(frames, {7: 100, 8: None}), 1)

    def test_farthest_use_and_oldest_load_tiebreak(self) -> None:
        frames = (FutureResident(7, 4), FutureResident(8, 2))
        self.assertEqual(select_opt_victim(frames, {7: 20, 8: 10}), 0)
        self.assertEqual(select_opt_victim(frames, {7: None, 8: None}), 1)
        self.assertEqual(select_opt_victim(frames, {7: 10, 8: 10}), 1)
        with self.assertRaises(ValueError):
            select_opt_victim((None,), {})


if __name__ == "__main__":
    unittest.main()
