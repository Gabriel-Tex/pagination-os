"""Transições, métricas e políticas do núcleo de simulação."""

import unittest
from pathlib import Path
from unittest.mock import patch

from paging_simulator.core.models import AccessType, Algorithm, Reference
from paging_simulator.core.simulator import Simulator
from paging_simulator.trace import read_trace


def reference(page_id: int, line_number: int, access: AccessType = AccessType.READ) -> Reference:
    return Reference(page_id=page_id, access=access, line_number=line_number)


class SimulatorCoreTests(unittest.TestCase):
    def test_initial_state_and_frame_count_validation(self) -> None:
        with self.assertRaises(ValueError):
            Simulator([], 0)
        with self.assertRaises(ValueError):
            Simulator([], True)
        with self.assertRaises(NotImplementedError):
            Simulator([], 1, "desconhecido")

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

    def test_full_memory_reuses_victim_frame(self) -> None:
        simulator = Simulator([reference(1, 1), reference(2, 2)], frame_count=1)
        simulator.advance()
        second = simulator.advance()
        self.assertEqual(second.frame_id, 0)
        self.assertEqual(second.evicted_page_id, 1)
        self.assertEqual(second.loaded_page_id, 2)
        self.assertEqual([frame.page_id for frame in second.frames], [2])

    def test_dirty_eviction_and_summary_metrics(self) -> None:
        simulator = Simulator(
            [
                reference(1, 1),
                reference(2, 2),
                reference(1, 3, AccessType.WRITE),
                reference(3, 4),
                reference(2, 5, AccessType.WRITE),
                reference(4, 6),
                reference(4, 7, AccessType.WRITE),
            ],
            frame_count=2,
        )
        steps = [simulator.advance() for _ in range(7)]

        self.assertTrue(steps[2].hit)
        self.assertTrue(steps[2].frames[0].modified)
        self.assertEqual(steps[2].disk_writes, 0)
        self.assertEqual(steps[1].evictions, 0)
        self.assertEqual((steps[3].evicted_page_id, steps[3].disk_write), (1, True))
        self.assertEqual((steps[5].evicted_page_id, steps[5].disk_write), (2, True))
        self.assertEqual(steps[6].disk_writes, 2)  # W residente no fim não escreve.

        summary = simulator.summary()
        self.assertEqual(summary.references, 7)
        self.assertEqual(summary.page_faults, 4)
        self.assertAlmostEqual(summary.fault_rate, 400 / 7)
        self.assertEqual(summary.evictions, 2)
        self.assertEqual(summary.disk_writes, 2)
        self.assertEqual([frame.page_id for frame in summary.final_frames], [3, 4])
        self.assertTrue(summary.final_frames[1].modified)

    def test_empty_trace_and_unobserved_metrics(self) -> None:
        empty = Simulator([], frame_count=2).summary()
        self.assertEqual((empty.references, empty.page_faults, empty.fault_rate), (0, 0, 0.0))

        simulator = Simulator([reference(1, 1), reference(2, 2)], frame_count=1)
        while simulator.has_next:
            self.assertIsNone(simulator.advance(observe=False))
        self.assertEqual((simulator.summary().page_faults, simulator.summary().evictions), (2, 1))

    def test_official_write_trace_fifo_metrics(self) -> None:
        trace = Path(__file__).resolve().parents[1] / "examples" / "escritas.trace"
        simulator = Simulator(read_trace(trace), frame_count=3)
        while simulator.has_next:
            simulator.advance(observe=False)
        summary = simulator.summary()
        self.assertEqual(
            (summary.page_faults, summary.evictions, summary.disk_writes),
            (6, 3, 3),
        )

    def test_fifo_hit_does_not_renew_load_age(self) -> None:
        simulator = Simulator(
            [reference(1, 1), reference(2, 2), reference(1, 3), reference(3, 4)],
            frame_count=2,
        )
        steps = [simulator.advance() for _ in range(4)]
        self.assertTrue(steps[2].hit)
        self.assertEqual(steps[3].evicted_page_id, 1)
        self.assertEqual([frame.page_id for frame in steps[3].frames], [3, 2])
        self.assertEqual(steps[3].frames[0].loaded_at, 4)

    def test_fifo_official_fault_counts_for_two_traces(self) -> None:
        examples = Path(__file__).resolve().parents[1] / "examples"
        expected = {
            "silberschatz2001.trace": {3: 15, 4: 10},
            "belady.trace": {3: 9, 4: 10},
        }
        for filename, by_frames in expected.items():
            for frame_count, faults in by_frames.items():
                with self.subTest(trace=filename, frames=frame_count):
                    simulator = Simulator(read_trace(examples / filename), frame_count)
                    while simulator.has_next:
                        simulator.advance(observe=False)
                    summary = simulator.summary()
                    self.assertEqual(summary.page_faults, faults)
                    self.assertEqual(summary.evictions, max(0, faults - frame_count))

    def test_lru_hit_changes_victim_and_official_first_ten_states(self) -> None:
        trace = Path(__file__).resolve().parents[1] / "examples" / "silberschatz2001.trace"
        simulator = Simulator(read_trace(trace), frame_count=3, algorithm=Algorithm.LRU)
        actual = []
        for _ in range(10):
            record = simulator.advance()
            actual.append([frame.page_id for frame in record.frames])
        self.assertEqual(
            actual,
            [
                [7, None, None],
                [7, 0, None],
                [7, 0, 1],
                [2, 0, 1],
                [2, 0, 1],
                [2, 0, 3],
                [2, 0, 3],
                [4, 0, 3],
                [4, 0, 2],
                [4, 3, 2],
            ],
        )

    def test_lru_official_fault_counts(self) -> None:
        examples = Path(__file__).resolve().parents[1] / "examples"
        expected = {
            "silberschatz2001.trace": {3: 12, 4: 8},
            "belady.trace": {3: 10, 4: 8},
        }
        for filename, by_frames in expected.items():
            for frame_count, faults in by_frames.items():
                with self.subTest(trace=filename, frames=frame_count):
                    simulator = Simulator(read_trace(examples / filename), frame_count, Algorithm.LRU)
                    while simulator.has_next:
                        simulator.advance(observe=False)
                    self.assertEqual(simulator.summary().page_faults, faults)

    def test_lru_official_write_metrics(self) -> None:
        trace = Path(__file__).resolve().parents[1] / "examples" / "escritas.trace"
        simulator = Simulator(read_trace(trace), frame_count=3, algorithm=Algorithm.LRU)
        while simulator.has_next:
            simulator.advance(observe=False)
        summary = simulator.summary()
        self.assertEqual(
            (summary.page_faults, summary.evictions, summary.disk_writes),
            (9, 6, 3),
        )

    def test_optimal_uses_future_of_supplied_trace(self) -> None:
        cases = (([0, 1, 2, 0], 1), ([0, 1, 2, 1], 0))
        for pages, expected_victim in cases:
            with self.subTest(pages=pages):
                references = [reference(page, step) for step, page in enumerate(pages, 1)]
                simulator = Simulator(references, frame_count=2, algorithm=Algorithm.OPT)
                simulator.advance()
                simulator.advance()
                third = simulator.advance()
                self.assertEqual(third.evicted_page_id, expected_victim)

    def test_optimal_official_fault_counts(self) -> None:
        examples = Path(__file__).resolve().parents[1] / "examples"
        expected = {
            "silberschatz2001.trace": {3: 9, 4: 8},
            "belady.trace": {3: 7, 4: 6},
        }
        for filename, by_frames in expected.items():
            for frame_count, faults in by_frames.items():
                with self.subTest(trace=filename, frames=frame_count):
                    simulator = Simulator(read_trace(examples / filename), frame_count, Algorithm.OPT)
                    while simulator.has_next:
                        simulator.advance(observe=False)
                    self.assertEqual(simulator.summary().page_faults, faults)

    def test_clock_pointer_and_reference_bits_change_only_on_eviction(self) -> None:
        simulator = Simulator(
            [reference(page, step) for step, page in enumerate((1, 2, 3, 4, 2, 5), 1)],
            frame_count=3,
            algorithm=Algorithm.CLOCK,
        )
        first_three = [simulator.advance() for _ in range(3)]
        self.assertEqual([record.clock_hand for record in first_three], [0, 0, 0])
        fourth = simulator.advance()
        self.assertEqual((fourth.evicted_page_id, fourth.clock_hand), (1, 1))
        self.assertEqual(fourth.cleared_reference_frames, (0, 1, 2))
        self.assertEqual([frame.referenced for frame in fourth.frames], [True, False, False])

        hit = simulator.advance()
        self.assertTrue(hit.hit)
        self.assertEqual(hit.clock_hand, 1)
        self.assertTrue(hit.frames[1].referenced)

        sixth = simulator.advance()
        self.assertEqual((sixth.evicted_page_id, sixth.clock_hand), (3, 0))
        self.assertEqual(sixth.cleared_reference_frames, (1,))
        self.assertEqual([frame.page_id for frame in sixth.frames], [4, 2, 5])
        self.assertEqual([frame.referenced for frame in sixth.frames], [True, False, True])

    def test_clock_official_fault_and_write_metrics(self) -> None:
        examples = Path(__file__).resolve().parents[1] / "examples"
        expected = {
            ("silberschatz2001.trace", 3): (14, 11, 0),
            ("silberschatz2001.trace", 4): (9, 5, 0),
            ("escritas.trace", 3): (8, 5, 3),
        }
        for (filename, frame_count), metrics in expected.items():
            with self.subTest(trace=filename, frames=frame_count):
                simulator = Simulator(read_trace(examples / filename), frame_count, Algorithm.CLOCK)
                while simulator.has_next:
                    simulator.advance(observe=False)
                summary = simulator.summary()
                self.assertEqual(
                    (summary.page_faults, summary.evictions, summary.disk_writes),
                    metrics,
                )

    def test_clock_with_one_frame_wraps_to_zero(self) -> None:
        simulator = Simulator([reference(1, 1), reference(2, 2)], 1, Algorithm.CLOCK)
        simulator.advance()
        second = simulator.advance()
        self.assertEqual((second.evicted_page_id, second.clock_hand), (1, 0))
        self.assertEqual(second.cleared_reference_frames, (0,))

    def test_nru_resets_after_fourth_reference_and_preserves_modified_bit(self) -> None:
        accesses = (
            (1, AccessType.WRITE), (2, AccessType.READ),
            (3, AccessType.READ), (4, AccessType.WRITE),
            (5, AccessType.READ), (1, AccessType.READ),
            (5, AccessType.READ), (1, AccessType.READ),
            (6, AccessType.READ), (6, AccessType.READ),
            (6, AccessType.READ), (6, AccessType.READ),
        )
        refs = [reference(page, step, access) for step, (page, access) in enumerate(accesses, 1)]
        simulator = Simulator(refs, 4, Algorithm.NRU)
        steps = [simulator.advance() for _ in refs]

        self.assertEqual([s.step for s in steps if s.nru_reset], [4, 8, 12])
        self.assertEqual(steps[3].loaded_page_id, 4)  # Reset também após falta.
        self.assertTrue(all(not f.referenced for f in steps[3].frames))
        self.assertEqual([f.modified for f in steps[3].frames], [True, False, False, True])
        self.assertEqual(steps[4].evicted_page_id, 2)  # Classe 0 vence classe 1.
        self.assertTrue(steps[7].hit)
        self.assertTrue(all(not f.referenced for f in steps[7].frames if f.page_id is not None))
        self.assertEqual(steps[7].frames[0].modified, True)
        self.assertTrue(all(not f.referenced for f in steps[11].frames if f.page_id is not None))
        self.assertEqual(steps[3].frames[1].page_id, 2)  # Snapshot anterior é imutável.

        unobserved = Simulator(refs, 4, Algorithm.NRU)
        while unobserved.has_next:
            unobserved.advance(observe=False)
        self.assertEqual(unobserved.summary(), simulator.summary())

    def test_nru_official_fault_and_write_metrics(self) -> None:
        examples = Path(__file__).resolve().parents[1] / "examples"
        expected = {
            ("silberschatz2001.trace", 3): (10, 7, 0),
            ("silberschatz2001.trace", 4): (9, 5, 0),
            ("escritas.trace", 3): (9, 6, 2),
        }
        for (filename, frame_count), metrics in expected.items():
            with self.subTest(trace=filename, frames=frame_count):
                simulator = Simulator(read_trace(examples / filename), frame_count, Algorithm.NRU)
                while simulator.has_next:
                    simulator.advance(observe=False)
                summary = simulator.summary()
                self.assertEqual(
                    (summary.page_faults, summary.evictions, summary.disk_writes), metrics
                )

    def test_lfu_reloaded_page_starts_new_count(self) -> None:
        pages = (1, 2, 2, 2, 1, 1, 1, 3, 2, 4)
        refs = [reference(page, step) for step, page in enumerate(pages, 1)]
        simulator = Simulator(refs, 2, Algorithm.LFU)
        steps = [simulator.advance() for _ in refs]

        self.assertEqual([steps[0].frames[0].access_count, steps[1].frames[1].access_count], [1, 1])
        self.assertEqual(steps[6].frames[0].access_count, 4)
        self.assertEqual(steps[6].frames[1].access_count, 3)
        self.assertEqual(steps[7].evicted_page_id, 2)
        self.assertEqual((steps[8].evicted_page_id, steps[8].frames[1].access_count), (3, 1))
        self.assertEqual(steps[9].evicted_page_id, 2)
        self.assertEqual(steps[8].frames[1].access_count, 1)

    def test_lfu_official_fault_counts(self) -> None:
        trace = Path(__file__).resolve().parents[1] / "examples" / "silberschatz2001.trace"
        for frame_count, expected_faults in ((3, 13), (4, 9)):
            with self.subTest(frames=frame_count):
                simulator = Simulator(read_trace(trace), frame_count, Algorithm.LFU)
                while simulator.has_next:
                    simulator.advance(observe=False)
                self.assertEqual(simulator.summary().page_faults, expected_faults)

    def test_mfu_hits_and_reloads_use_current_residence_count(self) -> None:
        pages = (1, 1, 1, 2, 3, 1, 4)
        refs = [reference(page, step) for step, page in enumerate(pages, 1)]
        simulator = Simulator(refs, 2, Algorithm.MFU)
        steps = [simulator.advance() for _ in refs]

        self.assertEqual(steps[2].frames[0].access_count, 3)
        self.assertEqual(steps[4].evicted_page_id, 1)
        self.assertEqual(steps[5].evicted_page_id, 2)
        self.assertEqual(steps[5].frames[1].access_count, 1)
        self.assertEqual(steps[6].evicted_page_id, 3)
        self.assertEqual(steps[5].frames[1].page_id, 1)  # Snapshot não muda.

    def test_all_policies_keep_official_silberschatz_results(self) -> None:
        trace = Path(__file__).resolve().parents[1] / "examples" / "silberschatz2001.trace"
        expected = {
            Algorithm.FIFO: (15, 10),
            Algorithm.LRU: (12, 8),
            Algorithm.OPT: (9, 8),
            Algorithm.CLOCK: (14, 9),
            Algorithm.NRU: (10, 9),
            Algorithm.LFU: (13, 9),
            Algorithm.MFU: (15, 12),
        }
        refs = read_trace(trace)
        for algorithm, faults_by_frames in expected.items():
            for frame_count, expected_faults in zip((3, 4), faults_by_frames):
                with self.subTest(algorithm=algorithm, frames=frame_count):
                    simulator = Simulator(refs, frame_count, algorithm)
                    while simulator.has_next:
                        simulator.advance(observe=False)
                    self.assertEqual(simulator.summary().page_faults, expected_faults)

    def test_all_policies_belady_results(self) -> None:
        trace = Path(__file__).resolve().parents[1] / "examples" / "belady.trace"
        expected = {
            Algorithm.FIFO: (9, 10), Algorithm.LRU: (10, 8),
            Algorithm.OPT: (7, 6), Algorithm.CLOCK: (9, 10),
            Algorithm.NRU: (10, 6), Algorithm.LFU: (10, 8),
            Algorithm.MFU: (9, 10),
        }
        for algorithm, faults_by_frames in expected.items():
            for frame_count, expected_faults in zip((3, 4), faults_by_frames):
                with self.subTest(algorithm=algorithm, frames=frame_count):
                    simulator = Simulator(read_trace(trace), frame_count, algorithm)
                    while simulator.has_next:
                        simulator.advance(observe=False)
                    self.assertEqual(simulator.summary().page_faults, expected_faults)

    def test_belady_extra_faults_occur_at_expected_references(self) -> None:
        """A mudança de vítimas deve explicar a anomalia, não só seu total."""

        refs = read_trace(Path(__file__).resolve().parents[1] / "examples" / "belady.trace")
        expected = {
            3: (1, 2, 3, 4, 5, 6, 7, 10, 11),
            4: (1, 2, 3, 4, 7, 8, 9, 10, 11, 12),
        }
        for algorithm in (Algorithm.FIFO, Algorithm.CLOCK, Algorithm.MFU):
            for frame_count, fault_steps in expected.items():
                with self.subTest(algorithm=algorithm, frames=frame_count):
                    simulator = Simulator(refs, frame_count, algorithm)
                    actual = []
                    while simulator.has_next:
                        record = simulator.advance()
                        if not record.hit:
                            actual.append(record.step)
                    self.assertEqual(tuple(actual), fault_steps)

    def test_all_policies_write_trace_metrics(self) -> None:
        trace = Path(__file__).resolve().parents[1] / "examples" / "escritas.trace"
        expected = {
            Algorithm.FIFO: (6, 3, 3), Algorithm.LRU: (9, 6, 3),
            Algorithm.OPT: (6, 3, 3), Algorithm.CLOCK: (8, 5, 3),
            Algorithm.NRU: (9, 6, 2), Algorithm.LFU: (8, 5, 2),
            Algorithm.MFU: (6, 3, 3),
        }
        for algorithm, metrics in expected.items():
            with self.subTest(algorithm=algorithm):
                simulator = Simulator(read_trace(trace), 3, algorithm)
                while simulator.has_next:
                    simulator.advance(observe=False)
                summary = simulator.summary()
                self.assertEqual(
                    (summary.page_faults, summary.evictions, summary.disk_writes), metrics
                )

    def test_write_hit_and_dirty_final_page_with_one_or_free_frames(self) -> None:
        """W em acerto suja a página; só uma evicção dessa página escreve."""

        refs = (
            reference(0, 1),
            reference(0, 2, AccessType.WRITE),
            reference(1, 3),
            reference(1, 4, AccessType.WRITE),
            reference(1, 5),
        )
        for algorithm in Algorithm:
            for frame_count in (1, 3):
                with self.subTest(algorithm=algorithm, frames=frame_count):
                    simulator = Simulator(refs, frame_count, algorithm)
                    steps = [simulator.advance() for _ in refs]
                    self.assertTrue(steps[1].hit)
                    self.assertEqual(steps[1].frame_id, 0)
                    self.assertEqual(steps[1].frames[0].page_id, 0)
                    self.assertTrue(steps[1].frames[0].modified)
                    self.assertEqual(steps[1].disk_writes, 0)

                    if frame_count == 1:
                        self.assertEqual((steps[2].evicted_page_id, steps[2].disk_write), (0, True))
                        self.assertEqual(steps[2].frame_id, 0)
                    else:
                        self.assertIsNone(steps[2].evicted_page_id)
                        self.assertFalse(steps[2].disk_write)
                        self.assertEqual(steps[2].frame_id, 1)
                        self.assertIsNone(steps[2].frames[2].page_id)

                    self.assertTrue(steps[3].hit)
                    self.assertTrue(steps[4].hit)
                    self.assertTrue(steps[4].frames[steps[4].frame_id].modified)
                    summary = simulator.summary()
                    self.assertEqual(
                        (summary.page_faults, summary.evictions, summary.disk_writes),
                        (2, 1, 1) if frame_count == 1 else (2, 0, 0),
                    )
                    self.assertTrue(summary.final_frames[steps[4].frame_id].modified)

    def test_all_policies_preserve_state_invariants_after_each_reference(self) -> None:
        trace = Path(__file__).resolve().parents[1] / "examples" / "escritas.trace"
        refs = read_trace(trace)
        for algorithm in Algorithm:
            for frame_count in (1, 3, 4):
                with self.subTest(algorithm=algorithm, frames=frame_count):
                    simulator = Simulator(refs, frame_count, algorithm)
                    before = simulator.frame_states()
                    previous_faults = previous_evictions = previous_writes = 0
                    while simulator.has_next:
                        record = simulator.advance()
                        residents = {
                            frame.page_id: frame.frame_id
                            for frame in record.frames if frame.page_id is not None
                        }
                        self.assertEqual(len(record.frames), frame_count)
                        self.assertEqual(len(residents), sum(f.page_id is not None for f in record.frames))
                        self.assertEqual(residents, simulator._page_to_frame)
                        self.assertEqual(record.evictions, max(0, record.page_faults - frame_count))
                        self.assertLessEqual(record.disk_writes, record.evictions)
                        self.assertEqual(record.page_faults - previous_faults, int(not record.hit))
                        self.assertEqual(
                            record.evictions - previous_evictions,
                            int(record.evicted_page_id is not None),
                        )
                        self.assertEqual(record.disk_writes - previous_writes, int(record.disk_write))
                        self.assertEqual(
                            record.loaded_page_id,
                            None if record.hit else record.reference.page_id,
                        )
                        if record.hit:
                            self.assertEqual(before[record.frame_id].page_id, record.reference.page_id)
                            self.assertEqual(record.evicted_page_id, None)
                        elif record.evicted_page_id is None:
                            free_frames = [f.frame_id for f in before if f.page_id is None]
                            self.assertEqual(record.frame_id, min(free_frames))
                        else:
                            self.assertTrue(all(f.page_id is not None for f in before))
                            victim = before[record.frame_id]
                            self.assertEqual(record.evicted_page_id, victim.page_id)
                            self.assertEqual(record.disk_write, victim.modified)
                        for frame in record.frames:
                            if frame.page_id is None:
                                self.assertIsNone(frame.loaded_at)
                                self.assertEqual(frame.access_count, 0)
                            else:
                                self.assertLessEqual(frame.loaded_at, record.step)
                                self.assertLessEqual(frame.last_access_at, record.step)
                                self.assertGreaterEqual(frame.access_count, 1)
                        before = record.frames
                        previous_faults = record.page_faults
                        previous_evictions = record.evictions
                        previous_writes = record.disk_writes


if __name__ == "__main__":
    unittest.main()
