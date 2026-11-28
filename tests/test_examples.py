"""Os arquivos de exemplo reproduzem as três cadeias do enunciado."""

import unittest
from pathlib import Path

from paging_simulator.core.models import AccessType
from paging_simulator.trace import read_trace


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class OfficialTraceTests(unittest.TestCase):
    def test_silberschatz_sequence(self) -> None:
        references = read_trace(EXAMPLES / "silberschatz2001.trace")
        self.assertEqual(
            [reference.page_id for reference in references],
            [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1],
        )
        self.assertTrue(all(reference.access is AccessType.READ for reference in references))
        self.assertEqual([reference.line_number for reference in references], list(range(1, 21)))

    def test_belady_sequence(self) -> None:
        references = read_trace(EXAMPLES / "belady.trace")
        self.assertEqual(
            [reference.page_id for reference in references],
            [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5],
        )
        self.assertTrue(all(reference.access is AccessType.READ for reference in references))
        self.assertEqual([reference.line_number for reference in references], list(range(1, 13)))

    def test_write_sequence_and_access_types(self) -> None:
        references = read_trace(EXAMPLES / "escritas.trace")
        self.assertEqual(
            [(reference.page_id, reference.access) for reference in references],
            [
                (1, AccessType.WRITE),
                (2, AccessType.READ),
                (3, AccessType.WRITE),
                (1, AccessType.READ),
                (4, AccessType.READ),
                (2, AccessType.WRITE),
                (5, AccessType.READ),
                (3, AccessType.READ),
                (1, AccessType.WRITE),
                (4, AccessType.READ),
            ],
        )
        self.assertEqual([reference.line_number for reference in references], list(range(1, 11)))


if __name__ == "__main__":
    unittest.main()
