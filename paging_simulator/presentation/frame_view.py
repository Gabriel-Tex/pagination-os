"""Mapa rolável da memória física, desenhado só com snapshots do Player."""

from __future__ import annotations

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from paging_simulator.core.models import FrameState, StepRecord
from paging_simulator.presentation.player import PlayerState


class MemoryStrip(QWidget):
    """Mostra todos os frames em uma faixa, sem substituir os cartões detalhados."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state: PlayerState | None = None
        self.setMinimumHeight(104)

    def display(self, state: PlayerState) -> None:
        """Recebe o mesmo snapshot exibido nos cartões e no painel de evento."""

        self.state = state
        self.setToolTip(" · ".join(
            f"Frame {frame.frame_id}: " + (
                "vazio" if frame.page_id is None else f"página {frame.page_id}"
            ) for frame in state.frames
        ))
        self.update()

    def paintEvent(self, _event) -> None:
        """Desenha a memória inteira e marca o frame afetado no passo."""

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#101b2b"))
        state = self.state
        if state is None or not state.frames:
            painter.setPen(QColor("#a9b8cb"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             "Carregue um trace para ver a memória física.")
            return
        left, width = 12.0, max(1.0, self.width() - 24.0)
        slot = width / len(state.frames)
        for frame in state.frames:
            x = left + frame.frame_id * slot
            active = state.record is not None and state.record.frame_id == frame.frame_id
            if active:
                color = "#34d399" if state.record.hit else (
                    "#fbbf24" if state.record.evicted_page_id is not None else "#60a5fa"
                )
            else:
                color = "#34445a" if frame.page_id is None else "#275180"
            rect = QRectF(x + 2, 29, max(1.0, slot - 4), 57)
            painter.setPen(QPen(QColor(color), 2 if active else 1))
            painter.setBrush(QColor(color if active else "#1b2e44"))
            painter.drawRoundedRect(rect, 5, 5)
            if slot >= 29:
                painter.setPen(QColor("#a9b8cb"))
                font = QFont(self.font())
                font.setPointSize(8)
                painter.setFont(font)
                painter.drawText(QRectF(x, 4, slot, 18), Qt.AlignmentFlag.AlignCenter,
                                 f"F{frame.frame_id}")
                painter.setPen(QColor("#102033" if active else "#f3f7fc"))
                font.setPointSize(12)
                font.setBold(True)
                painter.setFont(font)
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter,
                                 "." if frame.page_id is None else str(frame.page_id))
            elif active:
                painter.setPen(QColor("#f3f7fc"))
                painter.drawLine(int(x + slot / 2), 8, int(x + slot / 2), 23)


class FrameCard(QFrame):
    """Mostra uma posição física e destaca a mudança do passo atual."""

    def __init__(self, frame_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.frame_id = frame_id
        self.setObjectName(f"frame_{frame_id}")
        self.setMinimumHeight(112)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(4)
        heading = QHBoxLayout()
        self.index_label = QLabel(f"FRAME {frame_id:02d}", self)
        self.index_label.setStyleSheet("color: #a9b8cb; font-size: 11px; font-weight: 700;")
        self.pointer_label = QLabel("◉ PONTEIRO", self)
        self.pointer_label.setStyleSheet("color: #5eead4; font-size: 10px; font-weight: 700;")
        self.pointer_label.hide()
        heading.addWidget(self.index_label)
        heading.addStretch(1)
        heading.addWidget(self.pointer_label)
        layout.addLayout(heading)

        content = QHBoxLayout()
        self.page_label = QLabel("Vazio", self)
        self.page_label.setObjectName(f"page_{frame_id}")
        self.page_label.setStyleSheet("color: #f3f7fc; font-size: 20px; font-weight: 700;")
        content.addWidget(self.page_label)
        content.addStretch(1)
        self.bits_label = QLabel("R: —   M: —", self)
        self.bits_label.setObjectName(f"bits_{frame_id}")
        self.bits_label.setStyleSheet("color: #c4d4e6; font-weight: 600;")
        content.addWidget(self.bits_label)
        layout.addLayout(content)

        self.metadata_label = QLabel("Sem página residente", self)
        self.metadata_label.setStyleSheet("color: #a9b8cb; font-size: 11px;")
        self.metadata_label.setWordWrap(True)
        layout.addWidget(self.metadata_label)
        self.event_label = QLabel("", self)
        self.event_label.setObjectName(f"event_{frame_id}")
        self.event_label.setWordWrap(True)
        self.event_label.setStyleSheet("color: #d9e6f4; font-size: 11px;")
        layout.addWidget(self.event_label)

    def display(self, frame: FrameState, record: StepRecord | None,
                clock_hand: int | None = None) -> None:
        """Atualiza o cartão sem inferir uma decisão de substituição."""

        if frame.frame_id != self.frame_id:
            raise ValueError("índice do snapshot não corresponde ao cartão")
        self.pointer_label.setVisible(clock_hand == self.frame_id)
        if frame.page_id is None:
            self.page_label.setText("Vazio")
            self.bits_label.setText("R: —   M: —")
            self.metadata_label.setText("Sem página residente")
        else:
            self.page_label.setText(f"Página {frame.page_id}")
            self.bits_label.setText(f"R: {int(frame.referenced)}   M: {int(frame.modified)}")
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
            "none": ("#152234", "#2d4158"),
            "hit": ("#123b36", "#34d399"),
            "load": ("#173354", "#60a5fa"),
            "replacement": ("#49331f", "#fbbf24"),
        }
        background, border = colors[kind]
        self.setStyleSheet(
            f"QFrame#{self.objectName()} {{ background: {background}; "
            f"border: 2px solid {border}; border-radius: 10px; }}"
            "QLabel { border: none; background: transparent; }"
        )


class FrameView(QScrollArea):
    """Exibe todos os frames em ordem física, inclusive com muitos frames."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("frame_view")
        self.setWidgetResizable(True)
        self.setMinimumHeight(190)
        self._content = QWidget(self)
        self._content.setMinimumWidth(270)
        self._layout = QVBoxLayout(self._content)
        self._layout.setSpacing(8)
        self._cards: list[FrameCard] = []
        self.setWidget(self._content)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    @property
    def frame_cards(self) -> tuple[FrameCard, ...]:
        """Cartões exibidos, na ordem dos índices físicos."""

        return tuple(self._cards)

    def display(self, state: PlayerState) -> None:
        """Desenha o estado e o ponteiro do mesmo snapshot."""

        if len(self._cards) != len(state.frames):
            self._rebuild(state.frames)
        for card, frame in zip(self._cards, state.frames):
            card.display(frame, state.record, state.clock_hand)

    def _rebuild(self, frames: tuple[FrameState, ...]) -> None:
        """Reconstrói cartões somente quando a quantidade de frames muda."""

        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget() is not None:
                old_card = item.widget()
                # Retirar o parent evita sobreposição antes de deleteLater atuar.
                old_card.hide()
                old_card.setParent(None)
                old_card.deleteLater()
        self._cards = []
        for frame in frames:
            card = FrameCard(frame.frame_id, self._content)
            self._layout.addWidget(card)
            self._cards.append(card)
        self._layout.addStretch(1)
