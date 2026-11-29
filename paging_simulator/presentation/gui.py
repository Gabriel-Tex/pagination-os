"""Janela Qt para explorar, passo a passo, a substituição de páginas."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication, QBoxLayout, QComboBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QProgressBar, QPushButton,
    QScrollArea, QSplitter, QVBoxLayout, QWidget,
)

from paging_simulator.core.models import Algorithm, Reference
from paging_simulator.core.simulator import Simulator
from paging_simulator.presentation.frame_view import FrameView, MemoryStrip
from paging_simulator.presentation.player import Player, PlayerState
from paging_simulator.trace import TraceError, read_trace


# A paleta e as formas seguem o visual do segundo trabalho. A disposição é
# própria deste simulador: configuração, progresso, memória física e evento.
STYLE = """
QWidget { background: #0b1421; color: #e5edf6; font-size: 13px; }
QFrame[role="card"] { background: #152234; border: 1px solid #2d4158; border-radius: 12px; }
QLabel { background: transparent; }
QLabel[role="title"] { font-size: 22px; font-weight: 700; color: #f3f7fc; }
QLabel[role="heading"] { font-size: 15px; font-weight: 700; color: #f3f7fc; }
QLabel[role="muted"] { color: #a9b8cb; }
QLabel[role="metric"] { font-size: 20px; font-weight: 700; color: #f3f7fc; }
QLabel[role="error"] { color: #fda4af; }
QPushButton { background: #25384f; border: 1px solid #415a75;
              border-radius: 8px; padding: 9px 13px; font-weight: 600; }
QPushButton:hover:!disabled { background: #304a66; }
QPushButton:pressed { background: #1b2c40; }
QPushButton:disabled { color: #7b8da4; background: #1b2a3c; border-color: #2e4055; }
QPushButton[role="primary"] { background: #3b82f6; color: #081526; border-color: #60a5fa; }
QPushButton[role="primary"]:hover:!disabled { background: #60a5fa; }
QPushButton[role="primary"]:disabled { background: #1b2a3c; color: #7b8da4; border-color: #2e4055; }
QLineEdit, QComboBox { background: #101b2b; border: 1px solid #3b526c;
                       border-radius: 7px; padding: 7px; min-height: 20px; }
QLineEdit:focus, QComboBox:focus { border-color: #60a5fa; }
QComboBox QAbstractItemView { background: #152234; color: #e5edf6;
                              selection-background-color: #275180; }
QProgressBar { background: #203047; border: 0; border-radius: 4px; max-height: 8px; }
QProgressBar::chunk { background: #34d399; border-radius: 4px; }
QScrollArea { border: 0; }
QScrollBar:vertical { background: #142235; width: 11px; }
QScrollBar::handle:vertical { background: #526981; border-radius: 5px; min-height: 25px; }
QSplitter::handle { background: #0b1421; }
"""

POLICY_GUIDE = {
    Algorithm.FIFO: "FIFO remove a página carregada há mais tempo.",
    Algorithm.LRU: "LRU remove a página acessada há mais tempo.",
    Algorithm.OPT: "Ótimo consulta o restante do trace e remove a página cujo próximo uso está mais distante.",
    Algorithm.CLOCK: "Clock percorre os frames a partir do ponteiro e dá segunda chance a R = 1.",
    Algorithm.NRU: "NRU prefere a menor classe 2·R + M; R é limpo após cada quarta referência.",
    Algorithm.LFU: "LFU remove a página com menos acessos desde a carga.",
    Algorithm.MFU: "MFU remove a página com mais acessos desde a carga.",
}


def _label(text: str = "", role: str | None = None, wrap: bool = False) -> QLabel:
    """Cria texto simples para que conteúdo do trace não seja interpretado como HTML."""

    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(wrap)
    if role:
        label.setProperty("role", role)
    return label


def _card() -> QFrame:
    card = QFrame()
    card.setProperty("role", "card")
    return card


class GuiWindow(QMainWindow):
    """Configura uma execução e apresenta os snapshots imutáveis do Player."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Simulador de substituição de páginas")
        self.resize(1180, 780)
        self.setMinimumSize(360, 420)
        self.setStyleSheet(STYLE)
        self._player: Player | None = None
        self._algorithm: Algorithm | None = None
        self._loaded_path: str | None = None
        self._loaded_frames: int | None = None
        self._references: tuple[Reference, ...] = ()
        self._running = False
        self._batch_size = 100
        self._run_timer = QTimer(self)
        self._run_timer.setInterval(0)
        self._run_timer.timeout.connect(self._run_batch)

        outer = QWidget(self)
        self.setCentralWidget(outer)
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(14, 12, 14, 12)
        outer_layout.setSpacing(10)
        scroll = QScrollArea(outer)
        self.page_scroll = scroll
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        self.page_content = content
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)
        scroll.setWidget(content)
        outer_layout.addWidget(scroll, 1)
        self._build_config(content_layout)
        self._build_progress(content_layout)
        self._build_metrics(content_layout)
        self._build_workspace(content_layout)
        self._build_controls(outer_layout)

    @property
    def player(self) -> Player | None:
        """Execução carregada, ou `None` antes da primeira carga válida."""

        return self._player

    def _build_config(self, layout: QVBoxLayout) -> None:
        card = _card()
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(8)
        box.addWidget(_label("Simulador de páginas", "title"))
        box.addWidget(_label(
            "Escolha um trace e acompanhe cada acesso na memória física.", "muted", True
        ))
        box.addWidget(_label("Arquivo de referências", "muted"))
        trace_row = QHBoxLayout()
        self.trace_edit = QLineEdit(card)
        self.trace_edit.setObjectName("trace_edit")
        self.trace_edit.setPlaceholderText("Caminho do arquivo .trace")
        self.trace_edit.setClearButtonEnabled(True)
        self.trace_edit.returnPressed.connect(self.load_simulation)
        trace_row.addWidget(self.trace_edit, 1)
        browse_button = QPushButton("Procurar…", card)
        browse_button.clicked.connect(self._browse_trace)
        trace_row.addWidget(browse_button)
        box.addLayout(trace_row)

        options = QHBoxLayout()
        algo_cell = QVBoxLayout()
        algo_cell.addWidget(_label("Algoritmo", "muted"))
        self.algorithm_combo = QComboBox(card)
        self.algorithm_combo.setObjectName("algorithm_combo")
        for algorithm in Algorithm:
            self.algorithm_combo.addItem(algorithm.value.upper(), algorithm)
        algo_cell.addWidget(self.algorithm_combo)
        options.addLayout(algo_cell, 2)
        frames_cell = QVBoxLayout()
        frames_cell.addWidget(_label("Frames", "muted"))
        self.frames_edit = QLineEdit("3", card)
        self.frames_edit.setObjectName("frames_edit")
        self.frames_edit.setPlaceholderText("N ≥ 1")
        self.frames_edit.returnPressed.connect(self.load_simulation)
        frames_cell.addWidget(self.frames_edit)
        options.addLayout(frames_cell, 1)
        self.load_button = QPushButton("Carregar simulação", card)
        self.load_button.setObjectName("load_button")
        self.load_button.setProperty("role", "primary")
        self.load_button.clicked.connect(self.load_simulation)
        options.addWidget(self.load_button, 0, Qt.AlignmentFlag.AlignBottom)
        box.addLayout(options)
        self.error_label = _label("", "error", True)
        self.error_label.setObjectName("error_label")
        box.addWidget(self.error_label)
        self.loaded_config_label = _label("Nenhuma simulação carregada.", "muted", True)
        box.addWidget(self.loaded_config_label)
        self.trace_edit.textChanged.connect(self._update_config_hint)
        self.frames_edit.textChanged.connect(self._update_config_hint)
        self.algorithm_combo.currentIndexChanged.connect(self._update_config_hint)
        layout.addWidget(card)

    def _build_progress(self, layout: QVBoxLayout) -> None:
        card = _card()
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 10, 16, 10)
        row = QHBoxLayout()
        self.step_label = _label("Selecione um trace e carregue a simulação.", "heading", True)
        self.step_label.setObjectName("step_label")
        row.addWidget(self.step_label)
        row.addStretch(1)
        self.next_label = _label("", "muted")
        row.addWidget(self.next_label)
        box.addLayout(row)
        self.progress = QProgressBar(card)
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        layout.addWidget(card)

    def _build_metrics(self, layout: QVBoxLayout) -> None:
        card = _card()
        grid = QGridLayout(card)
        grid.setContentsMargins(16, 10, 16, 10)
        grid.setHorizontalSpacing(14)
        self.metrics_grid = grid
        self.metric_cells: list[QWidget] = []
        self.metric_values: dict[str, QLabel] = {}
        for index, (key, title) in enumerate((
            ("references", "Referências"), ("faults", "Faltas"),
            ("rate", "Taxa de faltas"), ("evictions", "Evicções"),
            ("writes", "Escritas em disco"),
        )):
            container = QWidget(card)
            container.setStyleSheet("background: transparent;")
            cell = QVBoxLayout(container)
            cell.setContentsMargins(0, 0, 0, 0)
            cell.setSpacing(0)
            cell.addWidget(_label(title, "muted"))
            value = _label("—", "metric")
            cell.addWidget(value)
            grid.addWidget(container, 0, index)
            self.metric_cells.append(container)
            self.metric_values[key] = value
        # Texto agregado para conferir a equivalência entre GUI e CLI.
        self.metrics_label = _label("")
        self.metrics_label.setObjectName("metrics_label")
        self.metrics_label.hide()
        grid.addWidget(self.metrics_label, 2, 0, 1, 5)
        layout.addWidget(card)

    def _build_workspace(self, layout: QVBoxLayout) -> None:
        self.workspace = QSplitter(Qt.Orientation.Horizontal)
        self.workspace.setChildrenCollapsible(False)
        memory = _card()
        memory_box = QVBoxLayout(memory)
        memory_box.setContentsMargins(14, 10, 14, 10)
        memory_box.addWidget(_label("Memória física", "heading"))
        memory_box.addWidget(_label(
            "Frames em ordem física. A borda indica o resultado do acesso atual.", "muted", True
        ))
        self.memory_strip = MemoryStrip(memory)
        memory_box.addWidget(self.memory_strip)
        self.frame_view = FrameView(memory)
        memory_box.addWidget(self.frame_view, 1)
        memory_box.addWidget(_label(
            "Verde: acerto   ·   Azul: entrada   ·   Âmbar: substituição   ·   ◉: ponteiro Clock\n"
            "R: referenciada   ·   M: modificada",
            "muted", True,
        ))
        self.workspace.addWidget(memory)

        event = _card()
        event_box = QVBoxLayout(event)
        event_box.setContentsMargins(18, 14, 18, 14)
        event_box.setSpacing(9)
        event_box.addWidget(_label("O que aconteceu neste passo", "heading"))
        self.result_label = _label("AGUARDANDO", "muted")
        event_box.addWidget(self.result_label)
        self.reference_label = _label("—", "title", True)
        event_box.addWidget(self.reference_label)
        self.event_label = _label("", wrap=True)
        self.event_label.setObjectName("event_label")
        event_box.addWidget(self.event_label)
        self.movement_label = _label("", wrap=True)
        event_box.addWidget(self.movement_label)
        self.clock_label = _label("", "muted", True)
        self.clock_label.setObjectName("clock_label")
        self.clock_label.hide()
        event_box.addWidget(self.clock_label)
        divider = QFrame(event)
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("color: #2d4158;")
        event_box.addWidget(divider)
        event_box.addWidget(_label("COMO LER ESTE RESULTADO", "muted"))
        self.explanation_label = _label("Carregue uma simulação para começar.", wrap=True)
        event_box.addWidget(self.explanation_label)
        event_box.addStretch(1)
        self.sequence_label = _label("", "muted", True)
        event_box.addWidget(self.sequence_label)
        self.workspace.addWidget(event)
        self.workspace.setStretchFactor(0, 3)
        self.workspace.setStretchFactor(1, 2)
        self.workspace.setMinimumHeight(380)
        layout.addWidget(self.workspace, 1)

    def _build_controls(self, layout: QVBoxLayout) -> None:
        card = _card()
        self.controls_card = card
        self.controls_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight, card)
        self.controls_layout.setContentsMargins(12, 8, 12, 8)
        self.controls_layout.setSpacing(7)
        manual = QHBoxLayout()
        manual.setSpacing(7)
        self.back_button = QPushButton("Voltar", card)
        self.back_button.setObjectName("back_button")
        self.back_button.setEnabled(False)
        self.back_button.clicked.connect(self.back_one)
        manual.addWidget(self.back_button)
        self.advance_button = QPushButton("Avançar", card)
        self.advance_button.setObjectName("advance_button")
        self.advance_button.setProperty("role", "primary")
        self.advance_button.setEnabled(False)
        self.advance_button.clicked.connect(self.advance_one)
        manual.addWidget(self.advance_button)
        playback = QHBoxLayout()
        playback.setSpacing(7)
        self.run_button = QPushButton("Executar até o fim", card)
        self.run_button.setObjectName("run_button")
        self.run_button.setEnabled(False)
        self.run_button.clicked.connect(self.toggle_run)
        playback.addWidget(self.run_button)
        self.restart_button = QPushButton("Reiniciar", card)
        self.restart_button.setObjectName("restart_button")
        self.restart_button.setEnabled(False)
        self.restart_button.clicked.connect(self.restart)
        playback.addWidget(self.restart_button)
        self.controls_layout.addLayout(manual)
        self.controls_layout.addStretch(1)
        self.controls_layout.addLayout(playback)
        layout.addWidget(card)

    def resizeEvent(self, event) -> None:
        """Organiza controles e painéis para janelas estreitas."""

        narrow = self.width() < 760
        self.next_label.setVisible(not narrow)
        for index, cell in enumerate(self.metric_cells):
            row, column = (index // 3, index % 3) if narrow else (0, index)
            self.metrics_grid.addWidget(cell, row, column)
        self.controls_card.setMinimumHeight(105 if narrow else 55)
        self.controls_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        )
        self.workspace.setOrientation(
            Qt.Orientation.Vertical if narrow else Qt.Orientation.Horizontal
        )
        self.workspace.setMinimumHeight(620 if narrow else 380)
        super().resizeEvent(event)
        # QScrollArea pode conservar a largura mínima calculada antes de o
        # splitter e a grade mudarem de orientação. Ajustar após o layout
        # impede que a configuração fique cortada ao estreitar a janela.
        QTimer.singleShot(0, self._fit_content_width)

    def _fit_content_width(self) -> None:
        """Ajusta a página rolável à largura disponível após uma mudança de layout."""

        width = self.page_scroll.viewport().width()
        if width >= self.page_content.minimumSizeHint().width():
            self.page_content.resize(width, self.page_content.height())

    def _browse_trace(self) -> None:
        """Escolhe um trace sem substituir a execução ao cancelar."""

        filename, _ = QFileDialog.getOpenFileName(
            self, "Escolher trace", str(Path.cwd()), "Traces (*.trace);;Todos os arquivos (*)"
        )
        if filename:
            self.trace_edit.setText(filename)

    def load_simulation(self) -> None:
        """Valida entrada completa antes de substituir a execução visível."""

        if self._running:
            return
        path = self.trace_edit.text()
        if not path.strip():
            self._show_error("Informe o caminho de um arquivo .trace.")
            return
        try:
            frame_count = int(self.frames_edit.text().strip())
        except ValueError:
            self._show_error("Frames deve ser um inteiro maior ou igual a 1.")
            return
        if frame_count < 1:
            self._show_error("Frames deve ser um inteiro maior ou igual a 1.")
            return
        try:
            references = read_trace(path)
        except TraceError as exc:
            self._show_error(str(exc))
            return
        algorithm = Algorithm(self.algorithm_combo.currentData())
        self._player = Player(Simulator(references, frame_count, algorithm))
        self._algorithm = algorithm
        self._loaded_path = path
        self._loaded_frames = frame_count
        self._references = references
        self.error_label.clear()
        self._update_config_hint()
        self._display_state(self._player.state)

    def _show_error(self, message: str) -> None:
        """Expõe erro de entrada e preserva a simulação anterior."""

        self.error_label.setText(message)

    def _update_config_hint(self) -> None:
        """Distingue campos editados da configuração que segue em execução."""

        if self._algorithm is None:
            return
        active = f"Em execução: {self._algorithm.value.upper()} · {self._loaded_frames} frames"
        pending = (
            self.trace_edit.text() != self._loaded_path
            or self.frames_edit.text().strip() != str(self._loaded_frames)
            or Algorithm(self.algorithm_combo.currentData()) != self._algorithm
        )
        self.loaded_config_label.setText(
            active + (" · Campos alterados: clique Carregar simulação para aplicar."
                      if pending else "")
        )

    def _sequence_text(self, state: PlayerState) -> str:
        """Mostra contexto curto do trace sem materializar milhares de widgets."""

        if not self._references:
            return "Trace vazio: nenhuma referência para executar."
        parts = []
        for index in range(max(0, state.position - 1),
                           min(state.total, state.position + 3)):
            ref = self._references[index]
            marker = "ATUAL" if index == state.position - 1 else (
                "PRÓXIMA" if index == state.position else "DEPOIS"
            )
            parts.append(f"{marker} {index + 1}: {ref.page_id}{ref.access.value}")
        return "Sequência  ·  " + "   →   ".join(parts)

    def _display_state(self, state: PlayerState) -> None:
        """Atualiza todos os painéis a partir de uma posição do Player."""

        # O usuário pode editar o formulário sem carregar outro cenário;
        # a explicação deve continuar descrevendo a política em execução.
        algorithm = self._algorithm
        if algorithm is None:
            raise RuntimeError("não há algoritmo carregado")
        if state.record is None:
            self.step_label.setText(f"Passo {state.position} de {state.total}")
            self.event_label.setText("Aguardando a primeira referência.")
            self.result_label.setText("AGUARDANDO")
            self.result_label.setStyleSheet("color: #a9b8cb; font-weight: 700;")
            self.reference_label.setText("Trace vazio" if state.total == 0 else "Pronto para iniciar")
            self.movement_label.setText("Os frames ainda estão vazios.")
        else:
            record = state.record
            result = "acerto" if record.hit else "falta"
            self.step_label.setText(f"Passo {state.position} de {state.total} — {result}")
            self.result_label.setText("ACERTO" if record.hit else "FALTA DE PÁGINA")
            self.result_label.setStyleSheet(
                "font-weight: 700; color: " + ("#34d399;" if record.hit else "#fbbf24;")
            )
            access = "escrita" if record.reference.access.value == "W" else "leitura"
            self.reference_label.setText(f"Página {record.reference.page_id} · {access}")
            event = f"Página {record.reference.page_id} · acesso {record.reference.access.value} · "
            if record.hit:
                event += f"acerto no frame {record.frame_id}"
                self.movement_label.setText(
                    f"A página já estava no frame {record.frame_id}. Nenhuma página saiu."
                )
            else:
                event += f"falta: entrou página {record.loaded_page_id} no frame {record.frame_id}"
                if record.evicted_page_id is not None:
                    event += f" · saiu página {record.evicted_page_id}"
                    self.movement_label.setText(
                        f"Frame {record.frame_id}: página {record.evicted_page_id}  →  "
                        f"página {record.loaded_page_id}."
                    )
                else:
                    self.movement_label.setText(
                        f"A página {record.loaded_page_id} entrou no frame livre {record.frame_id}."
                    )
                if record.disk_write:
                    event += " · escrita em disco"
                    self.movement_label.setText(
                        self.movement_label.text() + " A vítima modificada gerou escrita em disco."
                    )
            if record.nru_reset:
                event += " · bits R limpos após a referência"
                self.movement_label.setText(
                    self.movement_label.text() + " NRU limpou os bits R após este acesso."
                )
            if record.cleared_reference_frames:
                cleared = ", ".join(str(index) for index in record.cleared_reference_frames)
                self.movement_label.setText(
                    self.movement_label.text() + f" Clock deu segunda chance aos frames {cleared}."
                )
            self.event_label.setText(event)
        self.explanation_label.setText(POLICY_GUIDE[algorithm])
        self.clock_label.setVisible(state.clock_hand is not None)
        if state.clock_hand is not None:
            self.clock_label.setText(f"Ponteiro Clock: {state.clock_hand}")
        self.metrics_label.setText(
            f"Referências: {state.position}   |   Faltas: {state.page_faults}"
            f"   |   Taxa de faltas: {state.fault_rate:.2f}%"
            f"   |   Evicções: {state.evictions}"
            f"   |   Escritas em disco: {state.disk_writes}"
        )
        for key, value in {
            "references": str(state.position), "faults": str(state.page_faults),
            "rate": f"{state.fault_rate:.2f}%", "evictions": str(state.evictions),
            "writes": str(state.disk_writes),
        }.items():
            self.metric_values[key].setText(value)
        self.progress.setMaximum(max(state.total, 1))
        self.progress.setValue(state.position)
        self.next_label.setText(
            "Fim do trace" if state.position == state.total else
            f"Próxima: {self._references[state.position].page_id}"
            f"{self._references[state.position].access.value}"
        )
        self.sequence_label.setText(self._sequence_text(state))
        self.memory_strip.display(state)
        self.frame_view.display(state)
        self._sync_controls(state)

    def _sync_controls(self, state: PlayerState) -> None:
        """Habilita comandos conforme posição e execução em lote."""

        if self._running:
            self.load_button.setEnabled(False)
            self.back_button.setEnabled(False)
            self.advance_button.setEnabled(False)
            self.restart_button.setEnabled(False)
            self.run_button.setEnabled(True)
            self.run_button.setText("Parar")
            return
        self.load_button.setEnabled(True)
        self.back_button.setEnabled(state.position > 0)
        self.advance_button.setEnabled(state.position < state.total)
        self.run_button.setEnabled(state.position < state.total)
        self.run_button.setText("Executar até o fim")
        self.restart_button.setEnabled(state.position > 0)

    def advance_one(self) -> None:
        """Mostra exatamente a próxima referência."""

        if self._player is not None and not self._running:
            self._display_state(self._player.advance())

    def back_one(self) -> None:
        """Mostra o registro anterior sem reexecutar o núcleo."""

        if self._player is not None and not self._running:
            self._display_state(self._player.back())

    def restart(self) -> None:
        """Retorna ao passo zero conservando os snapshots calculados."""

        if self._player is not None and not self._running:
            self._display_state(self._player.restart())

    def toggle_run(self) -> None:
        """Inicia ou interrompe a execução em lotes no loop do Qt."""

        if self._running:
            self._run_timer.stop()
            self._running = False
            if self._player is not None:
                self._display_state(self._player.state)
        elif self._player is not None and self._player.position < self._player.total:
            self._running = True
            self._sync_controls(self._player.state)
            self._run_timer.start()

    def _run_batch(self) -> None:
        """Avança um lote e devolve o controle ao Qt entre lotes."""

        if not self._running or self._player is None:
            return
        for _ in range(self._batch_size):
            if self._player.position >= self._player.total:
                break
            self._player.advance()
        if self._player.position >= self._player.total:
            self._run_timer.stop()
            self._running = False
        self._display_state(self._player.state)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Interrompe o timer antes de destruir os widgets."""

        self._run_timer.stop()
        self._running = False
        super().closeEvent(event)


def run_gui() -> int:
    """Abre a janela visual e devolve o código de saída do Qt."""

    app = QApplication.instance() or QApplication([sys.argv[0]])
    app.setStyle("Fusion")
    window = GuiWindow()
    window.show()
    return app.exec()
