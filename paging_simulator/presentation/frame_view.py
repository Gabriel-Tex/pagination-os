"""Mapa rolável dos frames físicos observados em um PlayerState."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from paging_simulator.core.models import FrameState, StepRecord
from paging_simulator.presentation.player import PlayerState


class FrameCard(QFrame):
    """Apresenta um frame físico e o evento que ocorreu nele."""

    def __init__(self, frame_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.frame_id = frame_id
        self.setObjectName(f"frame_{frame_id}")
        self.setFrameShape(QFrame.StyledPanel)

        layout = QVBoxLayout(self)
        first_row = QHBoxLayout()
        self.index_label = QLabel(f"Frame {frame_id}", self)
        self.page_label = QLabel("Vazio", self)
        self.page_label.setObjectName(f"page_{frame_id}")
        first_row.addWidget(self.index_label)
        first_row.addStretch(1)
        first_row.addWidget(self.page_label)
        layout.addLayout(first_row)

        self.bits_label = QLabel("R: —   M: —", self)
        self.bits_label.setObjectName(f"bits_{frame_id}")
        layout.addWidget(self.bits_label)
        self.metadata_label = QLabel("Sem página residente", self)
        layout.addWidget(self.metadata_label)
        self.event_label = QLabel("", self)
        self.event_label.setObjectName(f"event_{frame_id}")
        self.event_label.setWordWrap(True)
        layout.addWidget(self.event_label)

    def display(self, frame: FrameState, record: StepRecord | None) -> None:
        """Desenha somente os dados do snapshot recebido."""

        if frame.frame_id != self.frame_id:
            raise ValueError("índice do snapshot não corresponde ao cartão")

        if frame.page_id is None:
            self.page_label.setText("Vazio")
            self.bits_label.setText("R: —   M: —")
            self.metadata_label.setText("Sem página residente")
        else:
            self.page_label.setText(f"Página {frame.page_id}")
            self.bits_label.setText(
                f"R: {int(frame.referenced)}   M: {int(frame.modified)}"
            )
            self.metadata_label.setText(
                f"Carga: {frame.loaded_at}   Último acesso: {frame.last_access_at}"
                f"   Acessos: {frame.access_count}"
            )

        kind = "none"
        event = ""
        if record is not None and record.frame_id == self.frame_id:
            if record.hit:
                kind = "hit"
                event = "Acesso à página residente"
            elif record.evicted_page_id is None:
                kind = "load"
                event = f"Entrou página {record.loaded_page_id}"
            else:
                kind = "replacement"
                event = (
                    f"Entrou página {record.loaded_page_id} · "
                    f"Saiu página {record.evicted_page_id}"
                )
                if record.disk_write:
                    event += " · Escrita em disco"
        self.event_label.setText(event)
        self.setProperty("event_kind", kind)
        colors = {
            "none": ("#f4f6f8", "#cbd2d9"),
            "hit": ("#e8f5e9", "#438e52"),
            "load": ("#e8f2ff", "#3f78b5"),
            "replacement": ("#fff2da", "#b77322"),
        }
        background, border = colors[kind]
        self.setStyleSheet(
            f"QFrame#{self.objectName()} {{ background: {background}; "
            f"border: 2px solid {border}; border-radius: 6px; }}"
            "QLabel { border: none; background: transparent; }"
        )


class FrameView(QScrollArea):
    """Exibe todos os frames em ordem física, com rolagem vertical e horizontal."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("frame_view")
        self.setWidgetResizable(True)
        self.setMinimumHeight(200)
        self._content = QWidget(self)
        self._content.setMinimumWidth(330)
        self._layout = QVBoxLayout(self._content)
        self._cards: list[FrameCard] = []
        self.setWidget(self._content)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)

    @property
    def frame_cards(self) -> tuple[FrameCard, ...]:
        """Cartões exibidos, na ordem dos índices físicos."""

        return tuple(self._cards)

    def display(self, state: PlayerState) -> None:
        """Atualiza o mapa a partir dos frames e do evento do passo visível."""

        if len(self._cards) != len(state.frames):
            self._rebuild(state.frames)
        for card, frame in zip(self._cards, state.frames):
            card.display(frame, state.record)

    def _rebuild(self, frames: tuple[FrameState, ...]) -> None:
        """Reconstrói apenas quando a quantidade de frames muda."""

        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget() is not None:
                old_card = item.widget()
                # deleteLater só destrói no próximo ciclo do Qt; retirar o
                # parent agora impede que cartões antigos apareçam na troca.
                old_card.hide()
                old_card.setParent(None)
                old_card.deleteLater()
        self._cards = []
        for frame in frames:
            card = FrameCard(frame.frame_id, self._content)
            self._layout.addWidget(card)
            self._cards.append(card)
        self._layout.addStretch(1)
