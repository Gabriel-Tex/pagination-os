"""Entrada de linha de comando para o leitor e o núcleo compartilhados."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from paging_simulator.core.models import Algorithm
from paging_simulator.core.simulator import Simulator
from paging_simulator.trace import TraceError, read_trace


def _positive_frame_count(value: str) -> int:
    """Converte a quantidade de frames para uso pelo argparse."""

    try:
        frame_count = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("--frames deve ser um inteiro maior ou igual a 1") from exc
    if frame_count < 1:
        raise argparse.ArgumentTypeError("--frames deve ser um inteiro maior ou igual a 1")
    return frame_count


def _parser() -> argparse.ArgumentParser:
    """Define os argumentos exigidos pelo enunciado."""

    parser = argparse.ArgumentParser(description="Simula substituição de páginas em frames físicos.")
    parser.add_argument("--algo", required=True, choices=[algorithm.value for algorithm in Algorithm])
    parser.add_argument("--frames", required=True, type=_positive_frame_count, metavar="N")
    parser.add_argument("--trace", required=True, type=Path, metavar="ARQUIVO")
    parser.add_argument("--verbose", action="store_true", help="mostra o estado após cada referência")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Lê os argumentos, valida o trace e executa a política solicitada."""

    parser = _parser()
    args = parser.parse_args(argv)
    try:
        # O leitor valida o arquivo inteiro antes do primeiro passo. Assim,
        # erros de entrada nunca deixam uma execução parcial na saída.
        references = read_trace(args.trace)
    except TraceError as exc:
        parser.error(str(exc))

    simulator = Simulator(references, args.frames, Algorithm(args.algo))
    while simulator.has_next:
        simulator.advance(observe=False)
    print(simulator.summary())
    return 0
