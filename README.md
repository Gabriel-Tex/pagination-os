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

## Preparação

1. Abra um terminal **na raiz do repositório**, onde estão `pager.py`, `requirements-gui.txt` e a pasta `examples/`. Todos os caminhos relativos dos comandos abaixo partem dessa pasta.
2. Confira se o Python instalado é 3.10 ou superior:

   ```bash
   python3 --version
   ```

3. Para a CLI, não é preciso instalar pacotes. Para a GUI, siga também os passos de instalação da seção **Interface visual**. Não há etapa de compilação.

## Executar pela linha de comando (CLI)

1. Escolha um arquivo de entrada. Para começar, use `examples/silberschatz2001.trace`, fornecido com o projeto.
2. Na raiz do repositório, execute:

   ```bash
   python3 pager.py --algo lru --frames 3 --trace examples/silberschatz2001.trace
   ```

3. Leia o resumo. Nesse exemplo, LRU com 3 frames produz **20 referências, 12 faltas, taxa de 60.00%, 9 evicções e 0 escritas em disco**. `frame_ids` lista os índices físicos; `page_ids` mostra a página correspondente a cada índice. Um `.` indica frame vazio e é diferente da página `0`.
4. Para acompanhar cada referência antes do resumo, acrescente `--verbose`:

   ```bash
   python3 pager.py --algo lru --frames 3 --trace examples/silberschatz2001.trace --verbose
   ```

   Cada linha informa passo, página acessada, frames em ordem física e acerto ou falta. Quando há substituição, informa a vítima e a eventual escrita em disco; um acesso de escrita aparece com sufixo `W`.

Os três argumentos de entrada são obrigatórios: `--algo` aceita `fifo`, `lru`, `opt`, `clock`, `nru`, `lfu` ou `mfu`; `--frames` recebe um inteiro maior ou igual a 1; `--trace` recebe o caminho do arquivo. A ordem dos argumentos não altera a execução. Outros comandos reproduzíveis:

```bash
python3 pager.py --algo fifo --frames 3 --trace examples/escritas.trace --verbose
python3 pager.py --algo opt --frames 4 --trace examples/belady.trace
python3 pager.py --algo lru --frames 3 --trace examples/localidade-alta.trace
python3 pager.py --algo lru --frames 3 --trace examples/localidade-baixa.trace
python3 -m paging_simulator --algo nru --frames 4 --trace examples/belady.trace
python3 pager.py --help
```

Para usar uma cadeia própria, crie um arquivo de texto com uma referência por linha, por exemplo:

```bash
cat > meu.trace <<'EOF'
0
1 W
0 R
2
EOF
python3 pager.py --algo fifo --frames 2 --trace meu.trace --verbose
```

Também é possível passar um caminho absoluto em `--trace`. Uma linha sem `R` ou `W` é leitura; linhas vazias e comentários `#` são ignorados. Um argumento inválido ou arquivo ausente gera mensagem de erro e código de saída não zero, sem resumo. Linha malformada informa arquivo e número da linha; o trace inteiro é validado antes de qualquer passo. Um trace vazio é válido e produz zero referências, zero faltas e taxa `0.00%`.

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

## Executar a interface visual (GUI)

1. Na raiz do repositório, crie e ative um ambiente virtual no Linux:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   Se você já criou um ambiente chamado `venv`, ative-o com `source venv/bin/activate` e siga do passo 2. O terminal deve mostrar o nome do ambiente ativo.

2. Instale a dependência gráfica no ambiente ativo:

   ```bash
   python -m pip install -r requirements-gui.txt
   ```

   A opção `-r` manda o `pip` ler o arquivo de dependências. O arquivo fixa PySide6 6.12.0; a CLI continua disponível mesmo sem essa instalação.

3. Abra a janela em uma sessão com ambiente gráfico:

   ```bash
   python pager.py --gui
   ```

4. Em **Arquivo de referências**, informe um caminho como `examples/escritas.trace` ou clique em **Procurar…**. Selecione o **Algoritmo**, informe em **Frames** um inteiro maior ou igual a 1 e clique em **Carregar simulação**. A tela começa no passo zero, antes da primeira referência.
5. Clique em **Avançar** para ver uma referência por vez. A barra mostra o progresso e a próxima referência; as métricas mostram os valores acumulados. A faixa da memória mostra todos os frames de uma vez: verde indica acerto, azul indica carga em frame livre e âmbar indica substituição. O painel à direita explica página acessada, entrada, vítima, escrita em disco e regra do algoritmo. Os cartões abaixo da faixa detalham os frames em ordem física, com bits `R` (referenciada) e `M` (modificada), carga, último acesso e contagem. Use a rolagem dos cartões quando houver muitos frames.
6. Use **Voltar** para rever o passo anterior, **Reiniciar** para retornar ao passo zero ou **Executar até o fim** para processar as referências restantes. Durante a execução contínua, o botão vira **Parar**. Para executar outra combinação, altere trace, algoritmo ou frames e clique novamente em **Carregar simulação**.

Erros de caminho, formato do trace ou quantidade de frames são mostrados na janela sem substituir a simulação já carregada. A GUI usa o mesmo leitor e núcleo da CLI; voltar e reiniciar reaproveitam os registros calculados. Ao terminar, feche a janela e, se desejar, saia do ambiente virtual com `deactivate`.

A janela usa a mesma paleta escura e os mesmos padrões de cartões e botões da interface do segundo trabalho. Em janelas estreitas, os painéis ficam empilhados e a navegação permanece fixa no rodapé.

## Verificação atual

Requer Python 3.10 ou superior. A suíte usa `unittest` da biblioteca padrão:

```bash
python3 -m unittest discover -s tests -v
```

Para incluir os testes da GUI, instale a dependência opcional como mostrado acima e execute no ambiente virtual ativo:

```bash
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
```

`requirements-gui.txt` fixa PySide6 6.12.0, testado com Python 3.12.3. A suíte completa passou com 94 testes em Qt offscreen (`QT_QPA_PLATFORM=offscreen`); a janela redesenhada foi inspecionada em largura ampla e estreita, antes e durante a simulação. Sem PySide6, os testes gráficos são pulados; o núcleo e a CLI continuam disponíveis.
