"""Execução externa das duas entradas de linha de comando."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from paging_simulator.core.models import Algorithm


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
                self.assertIn(f"page_faults={faults}", script.stdout)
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
                    self.assertIn(f"page_faults={faults}", result.stdout)


if __name__ == "__main__":
    unittest.main()
