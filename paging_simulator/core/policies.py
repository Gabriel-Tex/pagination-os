"""Critérios de escolha de vítima usados pelo simulador."""

from __future__ import annotations

from typing import Mapping, Protocol, Sequence


class _LoadedPage(Protocol):
    """Informação mínima de residência necessária ao FIFO."""

    loaded_at: int


class _RecentlyUsedPage(_LoadedPage, Protocol):
    """Datas necessárias à escolha LRU."""

    last_access_at: int


class _FuturePage(_LoadedPage, Protocol):
    """Identidade e idade necessárias à escolha Ótima."""

    page_id: int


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


def select_lru_victim(frames: Sequence[_RecentlyUsedPage | None]) -> int:
    """Devolve a página menos recentemente acessada.

    Quando o último acesso empata, prevalece a carga mais antiga exigida pelo
    enunciado. O índice físico é somente um desempate final determinístico.
    """

    candidates = (
        (page.last_access_at, page.loaded_at, frame_id)
        for frame_id, page in enumerate(frames)
        if page is not None
    )
    try:
        return min(candidates)[2]
    except ValueError as exc:
        raise ValueError("não há página residente para substituir") from exc


def select_opt_victim(
    frames: Sequence[_FuturePage | None],
    next_use_by_page: Mapping[int, int | None],
) -> int:
    """Escolhe o uso futuro mais distante, priorizando ausência de novo uso.

    `next_use_by_page` contém a próxima posição após a referência atual. Em
    empate, a página carregada há mais tempo é a vítima. O índice desempata
    apenas o caso impossível de duas cargas no mesmo passo.
    """

    candidates = []
    for frame_id, page in enumerate(frames):
        if page is None:
            continue
        next_use = next_use_by_page[page.page_id]
        candidates.append(
            (
                next_use is None,
                next_use if next_use is not None else 0,
                -page.loaded_at,
                -frame_id,
                frame_id,
            )
        )
    if not candidates:
        raise ValueError("não há página residente para substituir")
    return max(candidates)[-1]
