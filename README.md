# Simulador de substituição de páginas

Projeto da atividade prática de Paginação da disciplina de Sistemas Operacionais. O enunciado está em `context/description/descfinal2.pdf`.

## Entendendo o projeto

O programa simula uma memória física dividida em **frames**. Um arquivo `.trace` descreve, na ordem, as páginas acessadas. Para cada referência, o simulador verifica se a página já está em um frame: nesse caso ocorre um **acerto**. Se ela não está, ocorre uma **falta de página**; o programa usa o frame livre de menor índice ou, quando todos estão ocupados, escolhe uma página para remover conforme o algoritmo selecionado.

As sete políticas usam o mesmo ciclo de simulação e diferem apenas na escolha da vítima: FIFO remove a página carregada há mais tempo; LRU, a menos recentemente acessada; Ótimo, a cujo próximo acesso está mais distante; Clock procura circularmente uma página sem o bit de referência `R`; NRU escolhe a menor classe formada pelos bits de referência `R` e modificação `M`; LFU e MFU escolhem, respectivamente, a menor e a maior contagem de acessos desde a carga. Quando há empate, prevalece a carga mais antiga, respeitado o percurso próprio do Clock.

Um acesso `W` marca a página como modificada. Se ela for removida depois, o simulador contabiliza uma escrita em disco. Ao final, informa o número e a taxa de faltas, as evicções, as escritas e a página residente em cada frame. A CLI pode mostrar também cada passo com `--verbose`. A GUI usa os mesmos resultados para permitir avançar, voltar, reiniciar e executar até o fim.

O leitor em `paging_simulator/trace.py` valida a entrada. O núcleo em `paging_simulator/core/` mantém os frames, aplica as referências e seleciona as vítimas. A CLI e a GUI ficam em `paging_simulator/presentation/`; o `Player` guarda os estados já calculados para a navegação visual. As interfaces não implementam outra simulação. A divisão e as decisões técnicas estão detalhadas em `docs/architecture.md` e `docs/implementation-decisions.md`.

## Estado

US-01 a US-27 concluídas: o núcleo com sete políticas, a CLI, o `Player` e a interface visual com navegação completa estão implementados. Os resultados de Silberschatz e Belady foram reproduzidos para as sete políticas com 3 e 4 frames; o trace de escritas foi reproduzido com 3 frames. O experimento de localidade usa dois traces de 24 referências com as mesmas páginas e frequências, em ordem diferente, e 3 frames. As tabelas medidas e análises estão em `docs/implementation-decisions.md`.

O leitor aceita uma página decimal não negativa por linha e `R` ou `W` opcional (leitura é o padrão). Aceita letras minúsculas, espaços, tabs, CRLF, BOM UTF-8 no início, acesso junto ao número e comentários `#`. O arquivo inteiro é validado antes de retornar referências. Erros indicam caminho e, para formato inválido, número da linha.

Exemplo de conteúdo de um arquivo `.trace`:

```text
# uma referência por linha
0
1 W
0r  # leitura da página zero
```

Os exemplos `examples/silberschatz2001.trace`, `examples/belady.trace` e `examples/escritas.trace` reproduzem as três cadeias do enunciado. `examples/localidade-alta.trace` e `examples/localidade-baixa.trace` controlam a comparação de localidade. O leitor também pode ser conferido diretamente:

```bash
python3 -c 'from paging_simulator.trace import read_trace; print(read_trace("examples/belady.trace"))'
```

O núcleo já pode ser executado por Python, sem CLI:

```python
from paging_simulator.core.simulator import Simulator
from paging_simulator.trace import read_trace

simulator = Simulator(read_trace("examples/escritas.trace"), frame_count=3)
while simulator.has_next:
    simulator.advance(observe=False)
print(simulator.summary())
```

Para executar NRU diretamente no núcleo, passe `algorithm=Algorithm.NRU` ao `Simulator` (importe `Algorithm` de `paging_simulator.core.models`). O reset dos bits `R` ocorre após cada quarta referência; `StepRecord.nru_reset` identifica esses passos.

LFU e MFU também estão disponíveis via `algorithm=Algorithm.LFU` e `algorithm=Algorithm.MFU`. O contador começa em 1 a cada carga, cresce nos acertos e é descartado na evicção.

## Execução por linha de comando

```bash
python3 pager.py --algo lru --frames 3 --trace examples/silberschatz2001.trace
python3 -m paging_simulator --algo nru --frames 4 --trace examples/belady.trace
python3 pager.py --algo fifo --frames 3 --trace examples/escritas.trace --verbose
python3 pager.py --algo lru --frames 3 --trace examples/localidade-alta.trace
python3 pager.py --algo lru --frames 3 --trace examples/localidade-baixa.trace
```

Use `--algo` com `fifo`, `lru`, `opt`, `clock`, `nru`, `lfu` ou `mfu`; `--frames` recebe inteiro maior ou igual a 1 e `--trace` recebe o caminho de um arquivo informado pelo usuário. O resumo mostra faltas, taxa, evicções, escritas em disco e residentes por frame físico. Em `page_ids`, `.` representa frame vazio, enquanto `0` representa a página zero. Com `--verbose`, cada linha anterior ao resumo mostra passo, página (sufixo `W` para escrita), frames em ordem física, acerto/falta, vítima e eventual escrita em disco.

`python3 pager.py --help` descreve os argumentos. Valor inválido ou arquivo ausente gera erro e código de saída não zero, sem resumo. Linha malformada informa o caminho e o número da linha; o trace inteiro é validado antes de qualquer passo, inclusive no modo verbose. Um trace vazio é válido e produz zero referências, zero faltas e taxa `0.00%`.

## Navegação programática

O `Player` é o controlador sem Qt usado pela GUI e compartilha o mesmo núcleo da CLI. `advance()` mostra a próxima referência; `back()` volta um passo; `restart()` mostra a posição zero; `run_to_end()` conclui a execução. Cada método devolve um `PlayerState` imutável com frames, evento e métricas da posição visível. Voltar e reiniciar preservam os registros já calculados:

```python
from paging_simulator.core.simulator import Simulator
from paging_simulator.presentation.player import Player
from paging_simulator.trace import read_trace

player = Player(Simulator(read_trace("examples/escritas.trace"), frame_count=3))
state = player.advance()
print(state.position, state.frames, state.record)
print(player.back().position)
print(player.run_to_end().page_faults)
print(player.restart().position)
```

## Interface visual opcional

Instale a dependência testada e abra a janela:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-gui.txt
.venv/bin/python pager.py --gui
```

Na janela, selecione um `.trace`, escolha uma das sete políticas, informe um inteiro de frames maior ou igual a 1 e clique em **Carregar simulação**. O formulário usa o mesmo leitor e núcleo da CLI; erros de entrada aparecem na janela sem substituir a execução anterior. **Avançar** e **Voltar** movem uma referência; **Reiniciar** mostra o estado inicial; **Executar até o fim** processa o restante em lotes e pode ser interrompido por **Parar**. O mapa rolável apresenta frames em ordem física, página (ou vazio), bits `R`/`M`, carga, último acesso e contagem. O painel mostra referência, acerto/falta, entrada, vítima, eventual escrita, ponteiro Clock e métricas acumuladas. Voltar e reiniciar reutilizam os registros já calculados.

## Verificação atual

Requer Python 3.10 ou superior. A suíte usa `unittest` da biblioteca padrão:

```bash
python3 -m unittest discover -s tests -v
```

Para incluir os testes da GUI, instale a dependência opcional como mostrado acima e execute:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

`requirements-gui.txt` fixa PySide6 6.12.0, testado com Python 3.12.3. A suíte completa passou com Qt em modo offscreen (`QT_QPA_PLATFORM=offscreen`) e a janela foi inspecionada nos estados inicial, intermediário e final. Sem PySide6, os testes gráficos são pulados; o núcleo e a CLI continuam disponíveis.
