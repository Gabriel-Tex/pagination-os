"""Critérios de vítima independentes do ciclo de simulação."""

import unittest
from dataclasses import dataclass

from paging_simulator.core.policies import select_fifo_victim


@dataclass(frozen=True)
class Resident:
    loaded_at: int


class FifoPolicyTests(unittest.TestCase):
    def test_oldest_load_wins_independently_of_frame_position(self) -> None:
        frames = (Resident(8), Resident(3), Resident(5))
        self.assertEqual(select_fifo_victim(frames), 1)
        self.assertEqual(frames, (Resident(8), Resident(3), Resident(5)))

    def test_equal_loads_use_lowest_frame_and_empty_frames_are_ignored(self) -> None:
        self.assertEqual(select_fifo_victim((None, Resident(3), Resident(3))), 1)
        with self.assertRaises(ValueError):
            select_fifo_victim((None, None))


if __name__ == "__main__":
    unittest.main()
