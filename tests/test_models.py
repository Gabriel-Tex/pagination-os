"""Contratos de dados compartilhados entre simulação e apresentação."""

import unittest
from dataclasses import FrozenInstanceError

from paging_simulator.core.models import (
    AccessType,
    Algorithm,
    FrameState,
    Reference,
    StepRecord,
    Summary,
)


class ModelContractTests(unittest.TestCase):
    def test_algorithm_names_match_cli_contract(self) -> None:
        self.assertEqual(
            {algorithm.value for algorithm in Algorithm},
            {"fifo", "lru", "opt", "clock", "nru", "lfu", "mfu"},
        )
        self.assertEqual({access.value for access in AccessType}, {"R", "W"})

    def test_empty_frame_differs_from_page_zero(self) -> None:
        empty = FrameState(frame_id=0)
        occupied = FrameState(
            frame_id=0,
            page_id=0,
            referenced=True,
            loaded_at=1,
            last_access_at=1,
            access_count=1,
        )
        self.assertIsNone(empty.page_id)
        self.assertEqual(occupied.page_id, 0)
        self.assertNotEqual(empty, occupied)

    def test_step_and_summary_keep_immutable_frame_snapshots(self) -> None:
        frame = FrameState(frame_id=0, page_id=0, loaded_at=1, last_access_at=1, access_count=1)
        reference = Reference(page_id=0, access=AccessType.READ, line_number=4)
        step = StepRecord(
            step=1,
            reference=reference,
            hit=False,
            frame_id=0,
            loaded_page_id=0,
            evicted_page_id=None,
            disk_write=False,
            frames=(frame, FrameState(frame_id=1)),
            clock_hand=None,
            page_faults=1,
            evictions=0,
            disk_writes=0,
        )
        summary = Summary(Algorithm.FIFO, 2, 1, 1, 100.0, 0, 0, step.frames)

        self.assertEqual(tuple(item.page_id for item in step.frames), (0, None))
        self.assertEqual(summary.final_frames, step.frames)
        with self.assertRaises(FrozenInstanceError):
            frame.page_id = 1
        with self.assertRaises(FrozenInstanceError):
            step.page_faults = 2

    def test_reference_rejects_invalid_page_and_line(self) -> None:
        with self.assertRaises(ValueError):
            Reference(page_id=-1, access=AccessType.READ, line_number=1)
        with self.assertRaises(ValueError):
            Reference(page_id=0, access=AccessType.READ, line_number=0)


if __name__ == "__main__":
    unittest.main()
