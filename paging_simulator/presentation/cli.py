"""Entrada de linha de comando para o leitor e o núcleo compartilhados."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from paging_simulator.core.models import AccessType, Algorithm, StepRecord, Summary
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
    parser.add_argument(
        "--algo",
        choices=[algorithm.value for algorithm in Algorithm],
        help="algoritmo de substituição de páginas",
    )
    parser.add_argument(
        "--frames",
        type=_positive_frame_count,
        metavar="N",
        help="quantidade de frames físicos (inteiro >= 1)",
    )
    parser.add_argument(
        "--trace",
        type=Path,
        metavar="ARQUIVO",
        help="caminho do arquivo de referências .trace",
    )
    parser.add_argument("--verbose", action="store_true", help="mostra o estado após cada referência")
    parser.add_argument("--gui", action="store_true", help="abre a interface visual")
    return parser


def format_summary(summary: Summary) -> str:
    """Formata métricas e residentes finais na ordem física dos frames."""

    frame_ids = [str(frame.frame_id) for frame in summary.final_frames]
    page_ids = [str(frame.page_id) if frame.page_id is not None else "." for frame in summary.final_frames]
    widths = [max(len(frame_id), len(page_id)) for frame_id, page_id in zip(frame_ids, page_ids)]
    frame_row = "  ".join(value.rjust(width) for value, width in zip(frame_ids, widths))
    page_row = "  ".join(value.rjust(width) for value, width in zip(page_ids, widths))
    return "\n".join(
        (
            f"Algoritmo: {summary.algorithm.value.upper()}",
            f"Frames: {summary.frame_count}",
            f"Referências: {summary.references}",
            f"Faltas de página: {summary.page_faults}",
            f"Taxa de faltas: {summary.fault_rate:.2f}%",
            f"Evicções: {summary.evictions}",
            f"Escritas em disco: {summary.disk_writes}",
            "Conjunto residente final:",
            f"frame_ids:  {frame_row}",
            f"page_ids:   {page_row}",
        )
    )


def format_step(record: StepRecord) -> str:
    """Formata uma referência observada com frames e resultado da transição."""

    access = "W" if record.reference.access is AccessType.WRITE else ""
    reference = f"{record.reference.page_id}{access}"
    pages = " ".join(
        str(frame.page_id) if frame.page_id is not None else "." for frame in record.frames
    )
    if record.hit:
        result = "acerto"
    elif record.evicted_page_id is None:
        result = "falta"
    else:
        result = f"falta (remove {record.evicted_page_id}"
        if record.disk_write:
            result += ", escrita em disco"
        result += ")"
    return f"{record.step:>3} ref={reference:<7} [{pages}]  {result}"


def main(argv: Sequence[str] | None = None) -> int:
    """Lê os argumentos, valida o trace e executa a política solicitada."""

    parser = _parser()
    args = parser.parse_args(argv)
    if args.gui:
        if args.algo is not None or args.frames is not None or args.trace is not None or args.verbose:
            parser.error("--gui deve ser usado sem os argumentos da execução textual")
        try:
            # Qt só é importado neste ramo; a CLI permanece disponível sem GUI.
            from paging_simulator.presentation.gui import run_gui
        except ModuleNotFoundError as exc:
            if exc.name and exc.name.startswith("PySide6"):
                parser.error("a interface visual requer PySide6; instale com pip install -r requirements-gui.txt")
            raise
        return run_gui()

    missing = [name for name in ("--algo", "--frames", "--trace") if getattr(args, name[2:]) is None]
    if missing:
        parser.error("the following arguments are required: " + ", ".join(missing))
    try:
        # O leitor valida o arquivo inteiro antes do primeiro passo. Assim,
        # erros de entrada nunca deixam uma execução parcial na saída.
        references = read_trace(args.trace)
    except TraceError as exc:
        parser.error(str(exc))

    simulator = Simulator(references, args.frames, Algorithm(args.algo))
    while simulator.has_next:
        if args.verbose:
            record = simulator.advance()
            assert record is not None  # has_next garante uma referência restante.
            print(format_step(record))
        else:
            simulator.advance(observe=False)
    print(format_summary(simulator.summary()))
    return 0
