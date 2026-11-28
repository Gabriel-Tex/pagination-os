"""Navegação incremental sobre os registros imutáveis do simulador."""

from __future__ import annotations

from dataclasses import dataclass

from paging_simulator.core.models import Algorithm, FrameState, StepRecord
from paging_simulator.core.simulator import Simulator


@dataclass(frozen=True)
class PlayerState:
    """Estado coerente para exibição em uma única posição da execução."""

    position: int
    total: int
    frames: tuple[FrameState, ...]
    record: StepRecord | None
    page_faults: int
    evictions: int
    disk_writes: int
    clock_hand: int | None

    @property
    def fault_rate(self) -> float:
        """Taxa acumulada até a posição exibida, em porcentagem."""

        return 100 * self.page_faults / self.position if self.position else 0.0


class Player:
    """Avança um simulador novo e conserva snapshots para a apresentação."""

    def __init__(self, simulator: Simulator) -> None:
        if simulator.position != 0:
            raise ValueError("Player exige um Simulator ainda não executado")
        self._simulator = simulator
        self._initial_frames = simulator.frame_states()
        self._history: list[StepRecord] = []
        self._position = 0

    @property
    def position(self) -> int:
        """Posição visível, de zero ao total de referências."""

        return self._position

    @property
    def total(self) -> int:
        """Quantidade de referências do trace validado."""

        return len(self._simulator.references)

    @property
    def cached_steps(self) -> int:
        """Quantidade de passos já calculados pelo núcleo."""

        return len(self._history)

    @property
    def state(self) -> PlayerState:
        """Devolve o snapshot imutável da posição visível."""

        if self._position == 0:
            return PlayerState(
                position=0,
                total=self.total,
                frames=self._initial_frames,
                record=None,
                page_faults=0,
                evictions=0,
                disk_writes=0,
                clock_hand=0 if self._simulator.algorithm is Algorithm.CLOCK else None,
            )

        record = self._history[self._position - 1]
        return PlayerState(
            position=self._position,
            total=self.total,
            frames=record.frames,
            record=record,
            page_faults=record.page_faults,
            evictions=record.evictions,
            disk_writes=record.disk_writes,
            clock_hand=record.clock_hand,
        )

    def advance(self) -> PlayerState:
        """Exibe uma referência a mais; no fim, preserva o estado atual."""

        if self._position < self.total:
            if self._position == len(self._history):
                self._calculate_next()
            # Após voltar, o próximo registro já está no histórico: o núcleo
            # continua na posição mais distante já calculada e não é refeito.
            self._position += 1
        return self.state

    def back(self) -> PlayerState:
        """Mostra o passo anterior sem reexecutar a simulação."""

        if self._position > 0:
            self._position -= 1
        return self.state

    def restart(self) -> PlayerState:
        """Mostra os frames iniciais sem apagar os snapshots calculados."""

        self._position = 0
        return self.state

    def run_to_end(self) -> PlayerState:
        """Calcula somente os registros ausentes e mostra o último passo."""

        while len(self._history) < self.total:
            self._calculate_next()
        self._position = self.total
        return self.state

    def _calculate_next(self) -> None:
        """Acrescenta exatamente o próximo registro produzido pelo núcleo."""

        record = self._simulator.advance()
        if record is None:
            raise RuntimeError("simulador terminou antes do total de referências")
        self._history.append(record)
