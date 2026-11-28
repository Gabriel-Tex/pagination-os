"""Contratos imutáveis compartilhados pelo núcleo e pelas interfaces."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AccessType(str, Enum):
    """Tipo de acesso a uma página descrito no trace."""

    READ = "R"
    WRITE = "W"


class Algorithm(str, Enum):
    """Algoritmos aceitos pela interface do trabalho."""

    FIFO = "fifo"
    LRU = "lru"
    OPT = "opt"
    CLOCK = "clock"
    NRU = "nru"
    LFU = "lfu"
    MFU = "mfu"


@dataclass(frozen=True)
class Reference:
    """Uma referência válida e sua linha de origem no arquivo `.trace`."""

    page_id: int
    access: AccessType
    line_number: int

    def __post_init__(self) -> None:
        if self.page_id < 0:
            raise ValueError("o número da página não pode ser negativo")
        if self.line_number < 1:
            raise ValueError("o número da linha deve ser positivo")


@dataclass(frozen=True)
class FrameState:
    """Estado observado de um frame após um passo, ou no início vazio.

    `page_id=None` representa frame livre; a página de número zero é residente.
    Metadados de residência ficam ausentes ou zerados quando o frame está livre.
    """

    frame_id: int
    page_id: int | None = None
    referenced: bool = False
    modified: bool = False
    loaded_at: int | None = None
    last_access_at: int | None = None
    access_count: int = 0


@dataclass(frozen=True)
class StepRecord:
    """Resultado observado de uma referência e snapshot após a transição.

    Em acerto, `loaded_page_id` e `evicted_page_id` são `None`. Em falta,
    `loaded_page_id` identifica a página que entrou; `evicted_page_id` só existe
    quando não havia frame livre. `clock_hand` é `None` fora do Clock.
    `nru_reset` informa a limpeza periódica de R após a referência.
    `cleared_reference_frames` registra os frames visitados com R = 1 pelo
    Clock, inclusive a vítima se ela recebeu segunda chance antes de sair.
    """

    step: int
    reference: Reference
    hit: bool
    frame_id: int
    loaded_page_id: int | None
    evicted_page_id: int | None
    disk_write: bool
    frames: tuple[FrameState, ...]
    clock_hand: int | None
    page_faults: int
    evictions: int
    disk_writes: int
    nru_reset: bool = False
    cleared_reference_frames: tuple[int, ...] = ()


@dataclass(frozen=True)
class Summary:
    """Métricas finais e residentes listados em ordem física de frame."""

    algorithm: Algorithm
    frame_count: int
    references: int
    page_faults: int
    fault_rate: float
    evictions: int
    disk_writes: int
    final_frames: tuple[FrameState, ...]
