"""Janela Qt para configurar e observar uma execução do simulador."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from paging_simulator.core.models import Algorithm
from paging_simulator.core.simulator import Simulator
from paging_simulator.presentation.frame_view import FrameView
from paging_simulator.presentation.player import Player, PlayerState
from paging_simulator.trace import TraceError, read_trace


class GuiWindow(QMainWindow):
    """Seleciona a execução e apresenta os snapshots do Player."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Simulador de substituição de páginas")
        self.resize(760, 560)
        self._player: Player | None = None
        self._running = False
        self._batch_size = 100
        self._run_timer = QTimer(self)
        self._run_timer.setInterval(0)
        self._run_timer.timeout.connect(self._run_batch)

        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        config = QGroupBox("Configuração", central)
        form = QFormLayout(config)
        self.trace_edit = QLineEdit(config)
        self.trace_edit.setObjectName("trace_edit")
        self.trace_edit.setPlaceholderText("Selecione um arquivo .trace")
        browse_button = QPushButton("Procurar…", config)
        browse_button.clicked.connect(self._browse_trace)
        trace_row = QWidget(config)
        trace_layout = QHBoxLayout(trace_row)
        trace_layout.setContentsMargins(0, 0, 0, 0)
        trace_layout.addWidget(self.trace_edit, 1)
        trace_layout.addWidget(browse_button)
        form.addRow("Trace:", trace_row)

        self.algorithm_combo = QComboBox(config)
        self.algorithm_combo.setObjectName("algorithm_combo")
        for algorithm in Algorithm:
            self.algorithm_combo.addItem(algorithm.value.upper(), algorithm)
        form.addRow("Algoritmo:", self.algorithm_combo)

        self.frames_edit = QLineEdit("3", config)
        self.frames_edit.setObjectName("frames_edit")
        self.frames_edit.setPlaceholderText("Inteiro maior ou igual a 1")
        form.addRow("Frames:", self.frames_edit)
        layout.addWidget(config)

        self.load_button = QPushButton("Carregar simulação", central)
        self.load_button.setObjectName("load_button")
        self.load_button.clicked.connect(self.load_simulation)
        layout.addWidget(self.load_button)

        self.error_label = QLabel(central)
        self.error_label.setObjectName("error_label")
        self.error_label.setStyleSheet("color: #a42a2a;")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)

        details = QGroupBox("Passo e métricas", central)
        details_layout = QVBoxLayout(details)
        self.step_label = QLabel("Selecione um trace e carregue a simulação.", details)
        self.step_label.setObjectName("step_label")
        details_layout.addWidget(self.step_label)
        self.event_label = QLabel("", details)
        self.event_label.setObjectName("event_label")
        self.event_label.setWordWrap(True)
        details_layout.addWidget(self.event_label)
        self.clock_label = QLabel("", details)
        self.clock_label.setObjectName("clock_label")
        self.clock_label.hide()
        details_layout.addWidget(self.clock_label)
        self.metrics_label = QLabel("", details)
        self.metrics_label.setObjectName("metrics_label")
        self.metrics_label.setWordWrap(True)
        details_layout.addWidget(self.metrics_label)
        layout.addWidget(details)

        navigation = QHBoxLayout()
        self.back_button = QPushButton("Voltar", central)
        self.back_button.setObjectName("back_button")
        self.back_button.setEnabled(False)
        self.back_button.clicked.connect(self.back_one)
        navigation.addWidget(self.back_button)

        self.advance_button = QPushButton("Avançar", central)
        self.advance_button.setObjectName("advance_button")
        self.advance_button.setEnabled(False)
        self.advance_button.clicked.connect(self.advance_one)
        navigation.addWidget(self.advance_button)

        self.run_button = QPushButton("Executar até o fim", central)
        self.run_button.setObjectName("run_button")
        self.run_button.setEnabled(False)
        self.run_button.clicked.connect(self.toggle_run)
        navigation.addWidget(self.run_button)

        self.restart_button = QPushButton("Reiniciar", central)
        self.restart_button.setObjectName("restart_button")
        self.restart_button.setEnabled(False)
        self.restart_button.clicked.connect(self.restart)
        navigation.addWidget(self.restart_button)
        layout.addLayout(navigation)

        self.frame_view = FrameView(central)
        layout.addWidget(self.frame_view, 1)

    @property
    def player(self) -> Player | None:
        """Jogador da configuração carregada, ou `None` antes da primeira carga."""

        return self._player

    def _browse_trace(self) -> None:
        """Escolhe um caminho sem iniciar a simulação automaticamente."""

        filename, _ = QFileDialog.getOpenFileName(
            self, "Escolher trace", str(Path.cwd()), "Traces (*.trace);;Todos os arquivos (*)"
        )
        if filename:
            self.trace_edit.setText(filename)

    def load_simulation(self) -> None:
        """Valida os campos e substitui a execução somente após leitura completa."""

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

        # Qt transporta o valor do Enum baseado em str como texto simples.
        algorithm = Algorithm(self.algorithm_combo.currentData())
        self._player = Player(Simulator(references, frame_count, algorithm))
        self.error_label.clear()
        self._display_state(self._player.state)

    def _show_error(self, message: str) -> None:
        """Mostra erro de entrada sem substituir uma execução válida aberta."""

        self.error_label.setText(message)

    def _display_state(self, state: PlayerState) -> None:
        """Apresenta o snapshot atual sem consultar regras de substituição."""

        if state.record is None:
            self.step_label.setText(f"Passo {state.position} de {state.total}")
            self.event_label.setText("Aguardando a primeira referência.")
        else:
            record = state.record
            result = "acerto" if record.hit else "falta"
            self.step_label.setText(f"Passo {state.position} de {state.total} — {result}")
            event = f"Página {record.reference.page_id} · acesso {record.reference.access.value} · "
            if record.hit:
                event += f"acerto no frame {record.frame_id}"
            else:
                event += f"falta: entrou página {record.loaded_page_id} no frame {record.frame_id}"
                if record.evicted_page_id is not None:
                    event += f" · saiu página {record.evicted_page_id}"
                if record.disk_write:
                    event += " · escrita em disco"
            if record.nru_reset:
                event += " · bits R limpos após a referência"
            self.event_label.setText(event)
        self.clock_label.setVisible(state.clock_hand is not None)
        if state.clock_hand is not None:
            self.clock_label.setText(f"Ponteiro Clock: {state.clock_hand}")
        self.metrics_label.setText(
            f"Referências: {state.position}   |   Faltas: {state.page_faults}"
            f"   |   Taxa de faltas: {state.fault_rate:.2f}%"
            f"   |   Evicções: {state.evictions}"
            f"   |   Escritas em disco: {state.disk_writes}"
        )
        self.frame_view.display(state)
        self._sync_controls(state)

    def _sync_controls(self, state: PlayerState) -> None:
        """Habilita ações conforme cursor e execução em lote."""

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
        """Mostra o próximo registro do Player carregado."""

        if self._player is not None and not self._running:
            self._display_state(self._player.advance())

    def back_one(self) -> None:
        """Restaura o registro anterior sem reexecutar o núcleo."""

        if self._player is not None and not self._running:
            self._display_state(self._player.back())

    def restart(self) -> None:
        """Mostra novamente a origem, preservando o histórico calculado."""

        if self._player is not None and not self._running:
            self._display_state(self._player.restart())

    def toggle_run(self) -> None:
        """Inicia ou interrompe a execução em lotes pelo loop do Qt."""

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
        """Avança até um lote e devolve o controle ao loop de eventos do Qt."""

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
        """Interrompe o timer quando a janela é fechada."""

        self._run_timer.stop()
        self._running = False
        super().closeEvent(event)


def run_gui() -> int:
    """Abre a janela visual e devolve o código de saída do Qt."""

    app = QApplication.instance() or QApplication([sys.argv[0]])
    window = GuiWindow()
    window.show()
    return app.exec()
