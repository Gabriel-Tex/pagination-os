"""Critérios de vítima independentes do ciclo de simulação."""

import unittest
from dataclasses import dataclass

from paging_simulator.core.policies import (
    ClockSelection,
    select_clock_victim,
    select_fifo_victim,
    select_lfu_victim,
    select_mfu_victim,
    select_lru_victim,
    select_nru_victim,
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
class NruResident:
    loaded_at: int
    referenced: bool
    modified: bool


class NruPolicyTests(unittest.TestCase):
    def test_class_order_and_oldest_load_tiebreak(self) -> None:
        pages = (
            NruResident(1, True, True),   # classe 3
            NruResident(2, True, False),  # classe 2
            NruResident(3, False, True),  # classe 1
            NruResident(4, False, False),  # classe 0
        )
        for lowest_class, expected in enumerate((3, 2, 1, 0)):
            with self.subTest(lowest_class=lowest_class):
                self.assertEqual(select_nru_victim(pages[: 4 - lowest_class]), expected)
        self.assertEqual(
            select_nru_victim((NruResident(7, False, True), NruResident(2, False, True))),
            1,
        )
        with self.assertRaises(ValueError):
            select_nru_victim((None,))


@dataclass(frozen=True)
class FrequencyResident:
    loaded_at: int
    access_count: int


class LfuPolicyTests(unittest.TestCase):
    def test_least_frequency_precedes_age_and_tie_uses_oldest_load(self) -> None:
        frames = (FrequencyResident(1, 3), FrequencyResident(5, 1), FrequencyResident(2, 1))
        self.assertEqual(select_lfu_victim(frames), 2)
        self.assertEqual(select_lfu_victim((None, FrequencyResident(5, 1))), 1)
        with self.assertRaises(ValueError):
            select_lfu_victim((None,))


class MfuPolicyTests(unittest.TestCase):
    def test_greatest_frequency_precedes_age_and_tie_uses_oldest_load(self) -> None:
        frames = (FrequencyResident(5, 2), FrequencyResident(1, 3), FrequencyResident(2, 3))
        self.assertEqual(select_mfu_victim(frames), 1)
        self.assertEqual(select_mfu_victim((None, FrequencyResident(5, 1))), 1)
        with self.assertRaises(ValueError):
            select_mfu_victim((None,))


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


@dataclass(frozen=True)
class ClockResident:
    referenced: bool


class ClockPolicyTests(unittest.TestCase):
    def test_circular_scan_clears_used_pages_and_stops_at_zero(self) -> None:
        frames = (ClockResident(True), ClockResident(True), ClockResident(False))
        self.assertEqual(select_clock_victim(frames, 0), ClockSelection(2, (0, 1), 0))
        self.assertEqual(frames[0].referenced, True)  # A seleção é pura.

    def test_all_referenced_pages_terminate_after_second_chance(self) -> None:
        frames = (ClockResident(True), ClockResident(True), ClockResident(True))
        self.assertEqual(select_clock_victim(frames, 1), ClockSelection(1, (1, 2, 0), 2))

    def test_invalid_hand_or_free_frame_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            select_clock_victim((), 0)
        with self.assertRaises(ValueError):
            select_clock_victim((ClockResident(False),), 1)
        with self.assertRaises(ValueError):
            select_clock_victim((None, ClockResident(False)), 0)


if __name__ == "__main__":
    unittest.main()
