"""Estado e transições da memória física simulada."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Sequence

from paging_simulator.core.models import (
    AccessType,
    Algorithm,
    FrameState,
    Reference,
    StepRecord,
    Summary,
)
from paging_simulator.core.policies import (
    select_clock_victim,
    select_fifo_victim,
    select_lru_victim,
    select_lfu_victim,
    select_mfu_victim,
    select_nru_victim,
    select_opt_victim,
)


@dataclass
class _ResidentPage:
    """Metadados mantidos somente enquanto uma página reside em um frame."""

    page_id: int
    loaded_at: int
    last_access_at: int
    access_count: int
    referenced: bool
    modified: bool


class Simulator:
    """Aplica referências a frames físicos sem depender de arquivo ou interface."""

    def __init__(
        self,
        references: Sequence[Reference],
        frame_count: int,
        algorithm: Algorithm = Algorithm.FIFO,
    ) -> None:
        if isinstance(frame_count, bool) or not isinstance(frame_count, int) or frame_count < 1:
            raise ValueError("a quantidade de frames deve ser um inteiro maior ou igual a 1")
        if not isinstance(algorithm, Algorithm):
            raise NotImplementedError(f"algoritmo ainda não implementado: {algorithm}")

        self.references = tuple(references)
        self.frame_count = frame_count
        self.algorithm = algorithm
        self._frames: list[_ResidentPage | None] = [None] * frame_count
        self._page_to_frame: dict[int, int] = {}
        self._position = 0
        self._page_faults = 0
        self._evictions = 0
        self._disk_writes = 0
        self._clock_hand = 0
        self._future_uses: dict[int, deque[int]] = {}
        if algorithm is Algorithm.OPT:
            for position, reference in enumerate(self.references):
                self._future_uses.setdefault(reference.page_id, deque()).append(position)

    @property
    def position(self) -> int:
        """Quantidade de referências já executadas."""

        return self._position

    @property
    def has_next(self) -> bool:
        """Indica se ainda resta uma referência a executar."""

        return self._position < len(self.references)

    def frame_states(self) -> tuple[FrameState, ...]:
        """Copia os frames em ordem física para leitura externa."""

        states = []
        for frame_id, page in enumerate(self._frames):
            if page is None:
                states.append(FrameState(frame_id=frame_id))
            else:
                states.append(
                    FrameState(
                        frame_id=frame_id,
                        page_id=page.page_id,
                        referenced=page.referenced,
                        modified=page.modified,
                        loaded_at=page.loaded_at,
                        last_access_at=page.last_access_at,
                        access_count=page.access_count,
                    )
                )
        return tuple(states)

    def advance(self, *, observe: bool = True) -> StepRecord | None:
        """Executa a próxima referência e opcionalmente devolve seu snapshot.

        Retorna `None` ao fim do trace. Com `observe=False`, também retorna
        `None` após um passo executado; `has_next` e `position` distinguem os
        dois casos. Esse modo evita copiar todos os frames na CLI sem verbose.
        """

        if not self.has_next:
            return None

        reference = self.references[self._position]
        step = self._position + 1
        if self.algorithm is Algorithm.OPT:
            # A posição atual deixa de ser futura antes de avaliar as vítimas.
            self._future_uses[reference.page_id].popleft()
        frame_id = self._page_to_frame.get(reference.page_id)
        hit = frame_id is not None
        evicted_page_id = None
        disk_write = False
        cleared_reference_frames: tuple[int, ...] = ()

        if hit:
            page = self._frames[frame_id]
            assert page is not None  # O mapa só contém páginas residentes.
            page.last_access_at = step
            page.access_count += 1
            page.referenced = True
            if reference.access is AccessType.WRITE:
                page.modified = True
        else:
            frame_id = next((i for i, page in enumerate(self._frames) if page is None), None)
            if frame_id is None:
                if self.algorithm is Algorithm.FIFO:
                    frame_id = select_fifo_victim(self._frames)
                elif self.algorithm is Algorithm.LRU:
                    frame_id = select_lru_victim(self._frames)
                elif self.algorithm is Algorithm.NRU:
                    frame_id = select_nru_victim(self._frames)
                elif self.algorithm is Algorithm.LFU:
                    frame_id = select_lfu_victim(self._frames)
                elif self.algorithm is Algorithm.MFU:
                    frame_id = select_mfu_victim(self._frames)
                elif self.algorithm is Algorithm.OPT:
                    next_uses = {
                        page.page_id: (
                            self._future_uses[page.page_id][0]
                            if self._future_uses[page.page_id]
                            else None
                        )
                        for page in self._frames
                        if page is not None
                    }
                    frame_id = select_opt_victim(self._frames, next_uses)
                elif self.algorithm is Algorithm.CLOCK:
                    selection = select_clock_victim(self._frames, self._clock_hand)
                    frame_id = selection.victim_frame
                    cleared_reference_frames = selection.cleared_frames
                    # O seletor só decide: o núcleo aplica as limpezas antes
                    # de instalar a página nova e preserva os bits dos demais.
                    for cleared_frame in cleared_reference_frames:
                        resident = self._frames[cleared_frame]
                        assert resident is not None
                        resident.referenced = False
                    self._clock_hand = selection.next_hand
                victim = self._frames[frame_id]
                assert victim is not None  # A seleção ocorre só com memória cheia.
                evicted_page_id = victim.page_id
                disk_write = victim.modified
                # O mapa perde a vítima antes de apontar a nova página para o
                # mesmo frame; os dois índices seguem uma única transição.
                del self._page_to_frame[victim.page_id]
                self._evictions += 1
                if disk_write:
                    self._disk_writes += 1

            self._frames[frame_id] = _ResidentPage(
                page_id=reference.page_id,
                loaded_at=step,
                last_access_at=step,
                access_count=1,
                referenced=True,
                modified=reference.access is AccessType.WRITE,
            )
            self._page_to_frame[reference.page_id] = frame_id
            self._page_faults += 1

        # O reset vem depois do acesso, inclusive quando a 4ª referência carrega
        # uma página. Assim a próxima escolha vê R = 0 e o snapshot já mostra
        # os bits limpos; M permanece até a evicção.
        nru_reset = self.algorithm is Algorithm.NRU and step % 4 == 0
        if nru_reset:
            for resident in self._frames:
                if resident is not None:
                    resident.referenced = False

        # O passo só avança depois que frames, mapa e métricas foram atualizados.
        self._position = step
        if not observe:
            return None

        return StepRecord(
            step=step,
            reference=reference,
            hit=hit,
            frame_id=frame_id,
            loaded_page_id=None if hit else reference.page_id,
            evicted_page_id=evicted_page_id,
            disk_write=disk_write,
            frames=self.frame_states(),
            clock_hand=self._clock_hand if self.algorithm is Algorithm.CLOCK else None,
            page_faults=self._page_faults,
            evictions=self._evictions,
            disk_writes=self._disk_writes,
            nru_reset=nru_reset,
            cleared_reference_frames=cleared_reference_frames,
        )

    def summary(self) -> Summary:
        """Devolve as métricas acumuladas até a posição atual."""

        return Summary(
            algorithm=self.algorithm,
            frame_count=self.frame_count,
            references=self._position,
            page_faults=self._page_faults,
            fault_rate=(100 * self._page_faults / self._position) if self._position else 0.0,
            evictions=self._evictions,
            disk_writes=self._disk_writes,
            final_frames=self.frame_states(),
        )
