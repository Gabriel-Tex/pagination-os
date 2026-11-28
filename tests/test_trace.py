"""Leitura de traces e diagnósticos de entrada inválida."""

import tempfile
import unittest
from pathlib import Path

from paging_simulator.core.models import AccessType, Reference
from paging_simulator.trace import TraceError, read_trace


class TraceReaderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.path = Path(self.temp_dir.name) / "cenario.trace"

    def test_accepts_documented_variations_and_preserves_source_lines(self) -> None:
        self.path.write_bytes(
            b"\xef\xbb\xbf  # inicio\r\n"
            b"\r\n"
            b"7\tR # leitura\r\n"
            b"0w# escrita\r\n"
            b"  12 r  \r\n"
            b"3\r\n"
        )

        self.assertEqual(
            read_trace(self.path),
            (
                Reference(7, AccessType.READ, 3),
                Reference(0, AccessType.WRITE, 4),
                Reference(12, AccessType.READ, 5),
                Reference(3, AccessType.READ, 6),
            ),
        )

    def test_rejects_invalid_lines_with_path_and_line_number(self) -> None:
        for invalid in ("-1", "7 X", "1 2", "7 W R", "0x10"):
            with self.subTest(invalid=invalid):
                self.path.write_text(f"7\n# comentário\n{invalid}\n", encoding="utf-8")
                with self.assertRaises(TraceError) as caught:
                    read_trace(self.path)
                self.assertIn(f"{self.path}:3:", str(caught.exception))

    def test_does_not_return_partial_references(self) -> None:
        self.path.write_text("1\n2 W\ninválido\n3\n", encoding="utf-8")
        with self.assertRaises(TraceError):
            read_trace(self.path)

        self.path.write_text("1\n2 W\n3\n", encoding="utf-8")
        self.assertEqual([item.page_id for item in read_trace(self.path)], [1, 2, 3])

    def test_empty_and_comment_only_traces_are_valid(self) -> None:
        self.path.write_text(" \n\t# nota\n", encoding="utf-8")
        self.assertEqual(read_trace(self.path), ())

    def test_missing_or_non_utf8_file_has_clear_error(self) -> None:
        with self.assertRaises(TraceError) as missing:
            read_trace(self.path)
        self.assertIn(str(self.path), str(missing.exception))

        self.path.write_bytes(b"\xff\xfe")
        with self.assertRaises(TraceError) as bad_encoding:
            read_trace(self.path)
        self.assertIn(str(self.path), str(bad_encoding.exception))


if __name__ == "__main__":
    unittest.main()
