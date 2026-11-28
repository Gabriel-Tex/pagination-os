"""Critérios de escolha de vítima usados pelo simulador."""

from __future__ import annotations

from typing import Protocol, Sequence


class _LoadedPage(Protocol):
    """Informação mínima de residência necessária ao FIFO."""

    loaded_at: int


def select_fifo_victim(frames: Sequence[_LoadedPage | None]) -> int:
    """Devolve o frame da página carregada há mais tempo.

    Um acerto não altera `loaded_at`. O índice desempata datas iguais de modo
    determinístico, embora cargas normais aconteçam em passos diferentes.
    """

    candidates = (
        (page.loaded_at, frame_id)
        for frame_id, page in enumerate(frames)
        if page is not None
    )
    try:
        return min(candidates)[1]
    except ValueError as exc:
        raise ValueError("não há página residente para substituir") from exc
