"""Reprodução do experimento de localidade com entrada controlada."""

import unittest
from collections import Counter
from pathlib import Path

from paging_simulator.core.models import AccessType, Algorithm
from paging_simulator.core.simulator import Simulator
from paging_simulator.trace import read_trace


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class LocalityExperimentTests(unittest.TestCase):
    def test_traces_change_only_reference_order(self) -> None:
        grouped = read_trace(EXAMPLES / "localidade-alta.trace")
        interleaved = read_trace(EXAMPLES / "localidade-baixa.trace")
        grouped_pages = tuple(ref.page_id for ref in grouped)
        interleaved_pages = tuple(ref.page_id for ref in interleaved)

        self.assertEqual(len(grouped), len(interleaved))
        self.assertEqual(len(grouped), 24)
        self.assertEqual(Counter(grouped_pages), Counter(interleaved_pages))
        self.assertEqual(Counter(grouped_pages), {1: 6, 2: 6, 3: 6, 4: 6})
        self.assertEqual(grouped_pages, tuple(page for page in range(1, 5) for _ in range(6)))
        self.assertEqual(interleaved_pages, (1, 2, 3, 4) * 6)
        self.assertTrue(all(ref.access is AccessType.READ for ref in grouped + interleaved))

    def test_measured_faults_with_three_frames(self) -> None:
        expected_interleaved = {
            Algorithm.FIFO: 24,
            Algorithm.LRU: 24,
            Algorithm.OPT: 10,
            Algorithm.CLOCK: 24,
            Algorithm.NRU: 24,
            Algorithm.LFU: 24,
            Algorithm.MFU: 24,
        }
        for filename, expected in (
            ("localidade-alta.trace", {algorithm: 4 for algorithm in Algorithm}),
            ("localidade-baixa.trace", expected_interleaved),
        ):
            refs = read_trace(EXAMPLES / filename)
            for algorithm in Algorithm:
                with self.subTest(trace=filename, algorithm=algorithm):
                    simulator = Simulator(refs, frame_count=3, algorithm=algorithm)
                    while simulator.has_next:
                        simulator.advance(observe=False)
                    summary = simulator.summary()
                    self.assertEqual(summary.references, 24)
                    self.assertEqual(summary.page_faults, expected[algorithm])
                    self.assertEqual(summary.evictions, expected[algorithm] - 3)
                    self.assertEqual(summary.disk_writes, 0)


if __name__ == "__main__":
    unittest.main()
