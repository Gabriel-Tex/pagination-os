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


class CliVerboseTests(unittest.TestCase):
    def test_official_lru_first_ten_steps_and_unchanged_summary(self) -> None:
        arguments = (
            "--algo", "lru", "--frames", "3", "--trace", "examples/silberschatz2001.trace"
        )
        verbose = run_cli(*arguments, "--verbose")
        summary = run_cli(*arguments)
        self.assertEqual(verbose.returncode, 0, verbose.stderr)
        lines = verbose.stdout.splitlines()
        self.assertEqual(len(lines), 30)  # 20 referências + 10 linhas de resumo.
        self.assertEqual(lines[20:], summary.stdout.splitlines())
        self.assertEqual(
            lines[:10],
            [
                "  1 ref=7       [7 . .]  falta",
                "  2 ref=0       [7 0 .]  falta",
                "  3 ref=1       [7 0 1]  falta",
                "  4 ref=2       [2 0 1]  falta (remove 7)",
                "  5 ref=0       [2 0 1]  acerto",
                "  6 ref=3       [2 0 3]  falta (remove 1)",
                "  7 ref=0       [2 0 3]  acerto",
                "  8 ref=4       [4 0 3]  falta (remove 2)",
                "  9 ref=2       [4 0 2]  falta (remove 3)",
                " 10 ref=3       [4 3 2]  falta (remove 0)",
            ],
        )

    def test_write_eviction_and_empty_frames_are_visible(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "writes.trace"
            trace.write_text("# início\n0 W\n\n1\n2\n", encoding="utf-8")
            result = run_cli(
                "--algo", "fifo", "--frames", "1", "--trace", str(trace), "--verbose"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            steps = result.stdout.splitlines()[:3]
            self.assertEqual(steps[0], "  1 ref=0W      [0]  falta")
            self.assertEqual(steps[1], "  2 ref=1       [1]  falta (remove 0, escrita em disco)")
            self.assertEqual(steps[2], "  3 ref=2       [2]  falta (remove 1)")
            self.assertIn("Escritas em disco: 1", result.stdout)

            free_frames = run_cli(
                "--algo", "fifo", "--frames", "3", "--trace", str(trace), "--verbose"
            )
            self.assertEqual(free_frames.returncode, 0, free_frames.stderr)
            self.assertEqual(
                free_frames.stdout.splitlines()[0], "  1 ref=0W      [0 . .]  falta"
            )

    def test_invalid_trace_does_not_print_partial_verbose_steps(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "invalid.trace"
            trace.write_text("1\n2 X\n", encoding="utf-8")
            result = run_cli(
                "--algo", "fifo", "--frames", "1", "--trace", str(trace), "--verbose"
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn(f"{trace}:2", result.stderr)

    def test_invalid_arguments_leave_no_summary_or_partial_output(self) -> None:
        valid = ("--algo", "fifo", "--frames", "3", "--trace", "examples/belady.trace")
        cases = (
            ("--algo", "desconhecido", "--frames", "3", "--trace", "examples/belady.trace"),
            ("--algo", "fifo", "--frames", "0", "--trace", "examples/belady.trace"),
            ("--algo", "fifo", "--frames", "abc", "--trace", "examples/belady.trace"),
            ("--algo", "fifo", "--frames", "3"),
            ("--algo", "fifo", "--frames", "3", "--trace", "inexistente.trace"),
        )
        for arguments in cases:
            with self.subTest(arguments=arguments):
                result = run_cli(*arguments, "--verbose")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("error:", result.stderr)
        self.assertEqual(run_cli(*valid).returncode, 0)


class CliValidationTests(unittest.TestCase):
    def test_help_describes_all_arguments(self) -> None:
        for module in (False, True):
            with self.subTest(module=module):
                result = run_cli("--help", module=module)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stderr, "")
                self.assertIn("--algo", result.stdout)
                self.assertIn("algoritmo de substituição", result.stdout)
                self.assertIn("--frames N", result.stdout)
                self.assertIn("inteiro >= 1", result.stdout)
                self.assertIn("--trace ARQUIVO", result.stdout)
                self.assertIn("arquivo de referências", result.stdout)
                self.assertIn("--verbose", result.stdout)

    def test_invalid_inputs_report_cause_and_exit_without_stdout(self) -> None:
        cases = (
            (("--algo", "fifo", "--frames", "0", "--trace", "examples/belady.trace"),
             "--frames deve ser um inteiro maior ou igual a 1"),
            (("--algo", "fifo", "--frames", "abc", "--trace", "examples/belady.trace"),
             "--frames deve ser um inteiro maior ou igual a 1"),
            (("--algo", "invalido", "--frames", "3", "--trace", "examples/belady.trace"),
             "invalid choice: 'invalido'"),
            (("--algo", "fifo", "--frames", "3"),
             "the following arguments are required: --trace"),
            (("--algo", "fifo", "--frames", "3", "--trace", "nao-existe.trace"),
             "nao-existe.trace: não foi possível ler o trace"),
        )
        for arguments, message in cases:
            for module in (False, True):
                with self.subTest(arguments=arguments, module=module):
                    result = run_cli(*arguments, "--verbose", module=module)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(message, result.stderr)

    def test_malformed_trace_names_file_and_line_without_partial_execution(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "malformado.trace"
            trace.write_text("7\n# comentário\n1 W extra\n", encoding="utf-8")
            result = run_cli(
                "--algo", "fifo", "--frames", "3", "--trace", str(trace), "--verbose"
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn(f"{trace}:3: referência inválida", result.stderr)

    def test_empty_trace_is_valid_with_zero_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "vazio.trace"
            trace.write_text("# sem referências\n\n", encoding="utf-8")
            result = run_cli("--algo", "mfu", "--frames", "4", "--trace", str(trace))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertIn("Referências: 0\nFaltas de página: 0\nTaxa de faltas: 0.00%", result.stdout)
            self.assertIn("Evicções: 0\nEscritas em disco: 0", result.stdout)
            self.assertIn("page_ids:   .  .  .  .", result.stdout)


if __name__ == "__main__":
    unittest.main()
