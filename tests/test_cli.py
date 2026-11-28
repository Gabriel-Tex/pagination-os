"""Execução externa das duas entradas de linha de comando."""

import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from paging_simulator.core.models import Algorithm
from paging_simulator.core.simulator import Simulator
from paging_simulator.presentation.cli import main


ROOT = Path(__file__).resolve().parents[1]


def run_cli(*arguments: str, module: bool = False) -> subprocess.CompletedProcess[str]:
    """Executa a CLI sem site-packages, simulando clone sem instalação."""

    entry = ["-m", "paging_simulator"] if module else [str(ROOT / "pager.py")]
    return subprocess.run(
        [sys.executable, "-S", *entry, *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class CliEntryTests(unittest.TestCase):
    def test_script_and_module_use_same_seven_algorithms(self) -> None:
        trace = "examples/silberschatz2001.trace"
        expected_faults = {
            Algorithm.FIFO: 15, Algorithm.LRU: 12, Algorithm.OPT: 9,
            Algorithm.CLOCK: 14, Algorithm.NRU: 10, Algorithm.LFU: 13,
            Algorithm.MFU: 15,
        }
        for algorithm, faults in expected_faults.items():
            with self.subTest(algorithm=algorithm):
                args = ("--algo", algorithm.value, "--frames", "3", "--trace", trace)
                script = run_cli(*args)
                module = run_cli(*args, module=True)
                self.assertEqual((script.returncode, module.returncode), (0, 0))
                self.assertEqual(script.stdout, module.stdout)
                self.assertIn(f"Faltas de página: {faults}\n", script.stdout)
                self.assertEqual(script.stderr, "")

    def test_external_trace_and_variable_frame_count(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "custom.trace"
            trace.write_text("0 W\n1\n0\n2\n", encoding="utf-8")
            for frame_count, faults in ((1, 4), (2, 3), (5, 3)):
                with self.subTest(frames=frame_count):
                    result = run_cli(
                        "--algo", "fifo", "--frames", str(frame_count), "--trace", str(trace)
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(f"Faltas de página: {faults}\n", result.stdout)


class CliSummaryTests(unittest.TestCase):
    def test_official_lru_summary(self) -> None:
        result = run_cli(
            "--algo", "lru", "--frames", "3",
            "--trace", "examples/silberschatz2001.trace",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.splitlines(),
            [
                "Algoritmo: LRU", "Frames: 3", "Referências: 20",
                "Faltas de página: 12", "Taxa de faltas: 60.00%",
                "Evicções: 9", "Escritas em disco: 0",
                "Conjunto residente final:",
                "frame_ids:  0  1  2", "page_ids:   1  0  7",
            ],
        )

    def test_empty_frames_distinguish_zero_page_and_empty_trace(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "zero.trace"
            trace.write_text("0\n", encoding="utf-8")
            result = run_cli("--algo", "fifo", "--frames", "3", "--trace", str(trace))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("frame_ids:  0  1  2\npage_ids:   0  .  .\n", result.stdout)

            trace.write_text("# vazio\n", encoding="utf-8")
            empty = run_cli("--algo", "fifo", "--frames", "2", "--trace", str(trace))
            self.assertEqual(empty.returncode, 0, empty.stderr)
            self.assertIn("Referências: 0\nFaltas de página: 0\nTaxa de faltas: 0.00%", empty.stdout)
            self.assertIn("page_ids:   .  .", empty.stdout)

    def test_summary_execution_only_copies_frames_for_final_summary(self) -> None:
        original = Simulator.frame_states
        snapshot_calls = []

        def counting_frame_states(simulator: Simulator):
            snapshot_calls.append(simulator.position)
            return original(simulator)

        output = io.StringIO()
        with patch.object(Simulator, "frame_states", counting_frame_states), redirect_stdout(output):
            exit_code = main(
                ["--algo", "lru", "--frames", "3", "--trace", "examples/silberschatz2001.trace"]
            )
        self.assertEqual(exit_code, 0)
        self.assertEqual(snapshot_calls, [20])
        self.assertEqual(len(output.getvalue().splitlines()), 10)


if __name__ == "__main__":
    unittest.main()
