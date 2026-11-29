# Arquitetura — simulador de substituição de páginas

> Estado: US-01 a US-28 implementadas. Núcleo, CLI, `Player` e GUI estão funcionais, inclusive mapa, eventos, métricas e os quatro controles de navegação. Os traces oficiais e o experimento de localidade foram reproduzidos pela CLI; a suíte completa e a GUI foram conferidas na revisão de entrega.

## 1. Escopo e fontes

O projeto simula, em Python, a substituição de páginas de uma memória física com `N` frames. Recebe uma sequência de referências de um arquivo `.trace`, executa FIFO, LRU, Ótimo (`opt`), Segunda Chance/Clock, NRU, LFU ou MFU e informa faltas, taxa de faltas, evicções, escritas em disco e conjunto residente final. O modo `--verbose` mostra cada referência. A interface visual percorre a mesma execução passo a passo.

O contrato funcional é `context/description/descfinal2.pdf`. `context/CONTEXT.md` e os slides de `context/slides/` dão o contexto didático. Quando uma regra geral dos livros ou slides diferir de uma regra específica do enunciado, prevalece o enunciado. Esta arquitetura não prevê processos reais, tabela de páginas completa, TLB, endereços virtuais, troca de bytes com disco ou persistência: nada disso é necessário para simular a cadeia pedida.

## 2. Divisão de responsabilidades

```text
pager.py / paging_simulator.__main__
                  │
                  ▼
       apresentação: CLI e GUI
            │        │
            │        ├──► Player (navegação da GUI)
            │        └──► trace.py (entrada compartilhada)
            └────────────► núcleo de simulação
                           (estado e políticas)
```

- **Núcleo:** aplica uma referência por vez, mantém frames e metadados, escolhe vítimas e produz registros para observação. Não imprime, não lê arquivos e não importa Qt.
- **Leitor `trace.py`:** transforma o arquivo em referências válidas para qualquer interface. Fica na raiz do pacote como módulo de entrada compartilhado; não precisa de uma camada própria.
- **Apresentação:** a CLI formata a saída; a GUI desenha os registros; `presentation/player.py` controla a posição mostrada sem depender de Qt. Nenhum desses componentes mantém outra simulação ou decide vítimas.

As dependências seguem em direção ao núcleo: o leitor usa os modelos, e CLI/GUI usam o leitor e o simulador. Objetos simples (`dataclass`, `Enum`, tuplas) bastam para os contratos; não há necessidade de uma camada `application/`, hierarquia de sete classes, contêiner de dependências ou framework web. As sete políticas usam funções em um único módulo e despacho explícito pelo `Enum` do algoritmo.

O desenho reproduz o percurso essencial de uma falta de página em um sistema operacional: consultar a residência da página, usar um frame livre ou selecionar uma vítima, atualizar os bits de referência/modificação, contabilizar eventual escrita da vítima e atualizar o mapeamento página–frame. Cada uma dessas decisões fica no núcleo; a CLI e a GUI apenas observam o resultado. O modelo omite mecanismos de hardware e armazenamento que o exercício não solicita.

### Fluxo de uma execução

1. A entrada escolhe o algoritmo, um inteiro `N >= 1` e o caminho do trace. No modo CLI, são argumentos obrigatórios `--algo`, `--frames` e `--trace`; `--verbose` é opcional.
2. O leitor carrega e valida o `.trace` inteiro antes de iniciar a simulação. Isso permite ao Ótimo consultar o futuro e evita uma execução parcial quando há linha inválida.
3. `Simulator` mantém `N` posições físicas indexadas de `0` a `N-1`. Cada referência aplica a mesma transição; quando há observador, produz um `StepRecord` com resultado, métricas acumuladas e cópia imutável do estado após o passo.
4. A CLI sem `--verbose` executa as transições e imprime só o resumo, sem criar snapshots por passo. Com `--verbose`, imprime os registros à medida que surgem. O visualizador guarda apenas os registros já calculados e navega por eles; ao avançar além do último registro guardado, pede o próximo passo observado ao mesmo `Simulator`.
5. O resumo final lê os contadores e os frames do simulador, em ordem de índice. A GUI apresenta as mesmas informações.

O trace inteiro fica em memória, pois o algoritmo Ótimo precisa conhecer referências futuras. Para isso, o núcleo mantém filas de posições futuras por página e consome a posição atual a cada passo. Assim, a escolha do próximo uso não exige procurar repetidamente no restante do arquivo. A CLI descarta os registros já impressos; a GUI armazena snapshots somente até onde o usuário avançou.

## 3. Modelo e invariantes

| Estrutura | Conteúdo e finalidade |
| --- | --- |
| `Reference` | Número da página, tipo `R` ou `W` e número da linha de origem para erros e exibição. Uma linha sem letra equivale a `R`. |
| `FrameState` | Snapshot de um frame: índice, página residente ou vazio, bits `R` e `M`, passo da carga, último acesso e contagem de acessos desde a carga. Os metadados de frame vazio são ausentes. |
| `StepRecord` | Número do passo, referência, acerto/falta, frame afetado, página carregada, eventual vítima, eventual escrita em disco, estado dos frames, ponteiro Clock e métricas acumuladas. Registra os frames cujos bits `R` foram limpos pela varredura Clock e indica a limpeza periódica do NRU em `nru_reset`. |
| `PlayerState` | Snapshot imutável da posição visível: frames, registro do passo ou `None` na origem, métricas e ponteiro Clock. |
| `Summary` | Algoritmo, número de frames e referências, faltas, taxa, evicções, escritas e residentes finais por frame. |

O estado interno do simulador é mutável e privado; os registros expostos à apresentação são imutáveis (`dataclass(frozen=True)` e tuplas). Um mapa `página → índice do frame` permite verificar acertos sem percorrer todos os frames. Não há cópia da memória por byte.

Invariantes após cada referência:

- Há exatamente `N` frames e cada página ocupa no máximo um deles.
- O mapa de residentes concorda com o conteúdo dos frames; índices livres não possuem página nem metadados de residência.
- Uma falta usa o **menor índice livre**. Só há evicção se todos estiverem ocupados; a nova página ocupa o frame da vítima.
- `faltas = cargas`, `evicções = max(0, faltas - N)` e `escritas <= evicções`. Um `W` torna a página residente modificada; evictar uma página com `M = 1` soma uma escrita. Páginas sujas ainda residentes no fim não somam escritas.
- Passos, datas de carga/último acesso e contagens usam a mesma numeração de referências, iniciada em 1. A referência que carrega a página conta como seu primeiro acesso; ao sair, seu contador é descartado.
- Em acerto, não há carga nem evicção. O conjunto residente final é sempre exibido na ordem física dos frames, incluindo posições vazias.

Essas estruturas descrevem **páginas residentes**, não blocos contíguos de bytes. O tamanho da página e endereços não influenciam nenhum requisito do enunciado.

As invariantes acima são o contrato do núcleo e devem ser verificadas por testes e, se útil, por um modo de diagnóstico. A execução normal não fará uma varredura completa dos frames depois de cada referência só para conferir invariantes; isso acrescentaria custo `O(N)` a cada passo. As atualizações locais preservam mapa e frames coerentes. A cópia dos frames para um snapshot, necessária ao verbose ou à GUI, é trabalho de observação separado dessa checagem e é dispensada na CLI sem verbose.

## 4. Políticas de substituição

O `Simulator` executa o ciclo comum: verifica se a página está residente; em acerto, atualiza `R`/`M` e metadados; em falta, escolhe o menor frame livre ou solicita uma vítima, instala a nova página e atualiza seus metadados; por fim, contabiliza eventos e, quando solicitado, gera o snapshot. `policies.py` concentra apenas a decisão específica. O desempate geral é a **carga mais antiga** entre vítimas de mesmo valor. O Clock segue seu próprio percurso circular definido pelo professor; não ordena candidatos fora desse percurso.

| Algoritmo | Critério da vítima e metadados necessários |
| --- | --- |
| FIFO | Menor passo de carga. Acertos não alteram a posição na ordem de entrada. |
| LRU | Menor passo de último acesso; empate pela carga mais antiga. |
| Ótimo (`opt`) | Próximo acesso mais distante no futuro; página sem novo acesso tem prioridade. Empate pela carga mais antiga. Usa as posições futuras do trace carregado. |
| Clock | Ponteiro começa no frame 0 e **só se move durante evicções**. Ao buscar vítima, zera `R = 1` e avança até encontrar `R = 0`; substitui nesse frame e avança uma posição. Cargas em frames livres e acertos não movem o ponteiro. |
| NRU | Menor classe `2·R + M`; empate pela carga mais antiga. `R` vira 1 a cada acesso e é zerado em todos os residentes **após** cada 4ª, 8ª, 12ª... referência, inclusive se o passo for falta. O snapshot do passo já reflete essa limpeza. |
| LFU | Menor contagem de acessos desde a carga; empate pela carga mais antiga. |
| MFU | Maior contagem de acessos desde a carga; empate pela carga mais antiga. |

`R` e `M` existem no estado compartilhado para que as regras e a GUI possam mostrá-los; `M` é necessário para a métrica de escritas em **todos** os algoritmos. O núcleo atualiza os metadados de forma uniforme, embora certas políticas não os consultem. A seleção do Clock devolve a vítima, quais bits `R` serão limpos e a próxima posição do ponteiro; o `Simulator` aplica essa decisão e emite um registro fiel sem deixar a apresentação inferir efeitos internos.

## 5. Entradas, saídas e interface visual

### CLI obrigatória

Comando principal: `python3 pager.py --algo lru --frames 3 --trace examples/silberschatz2001.trace`. Acrescente `--verbose` para observar cada passo. O módulo também pode ser executado por `python3 -m paging_simulator` com os mesmos argumentos. A CLI usa `argparse` e não exige instalação do pacote nem PySide6. O resumo é formatado; `--verbose` imprime cada registro observado antes dele.

O leitor aceita número de página decimal não negativo e acesso opcional `R`/`W`, sem distinguir maiúsculas de minúsculas. Aceita espaços ou tabs, linhas LF/CRLF, BOM UTF-8 no início do arquivo e acesso junto ao número (`7w`) ou separado (`7 W`). `#` inicia comentário de linha inteira ou ao fim de uma referência; linhas vazias são ignoradas. Essas variações têm interpretação única. Tokens restantes, acesso desconhecido, número negativo ou linha que não permita identificar uma única referência válida produzem erro claro com arquivo e linha. O trace inteiro é validado antes da simulação. Arquivo vazio é válido: o resumo tem zero referências, zero faltas e taxa `0.00%`.

O modo `--verbose` imprime **uma linha por referência antes do resumo**, com passo, página, frames por índice (`.` para vazio) e `acerto` ou `falta`. Em falta com evicção, informa a vítima e se houve escrita em disco. O resumo mantém os nomes e métricas do enunciado e lista `frame_ids` e `page_ids` na mesma ordem; em `page_ids`, um frame vazio aparece como `.`, distinguindo-o da página `0`. Argumento obrigatório ausente, algoritmo inválido, `--frames` não inteiro ou menor que 1 e arquivo inexistente ou malformado produzem mensagem no stderr e código 2, sem saída parcial no stdout. `--help` descreve os argumentos. Formatação e erros ficam na apresentação; não alteram a lógica.

### GUI incluída no projeto

`python3 pager.py --gui` abre uma janela Qt Widgets. O formulário escolhe arquivo `.trace`, algoritmo e quantidade de frames; usa o mesmo leitor e o mesmo núcleo da CLI. Uma carga válida cria um `Player` novo no passo zero; erro de campo ou trace é mostrado sem substituir uma execução válida. A interface usa a paleta escura, cartões e botões do segundo trabalho. Progresso, métricas, memória física e explicação do evento ocupam áreas distintas. `MemoryStrip` recebe o `PlayerState` e mostra todos os frames de uma vez; `FrameView` usa o mesmo snapshot para os cartões detalhados em ordem física, numa área rolável. Cada cartão apresenta página ou vazio, bits `R`/`M`, carga, último acesso, contagem e evento local. O painel do evento mostra referência, acerto/falta, entrada/vítima, escrita, ponteiro Clock, limpeza de R e uma explicação curta da política. Em largura estreita, os painéis ficam empilhados e os controles permanecem fixos no rodapé.

**Avançar**, **Voltar** e **Reiniciar** usam os métodos correspondentes de `Player`. A posição zero mostra frames vazios e métricas zeradas; voltar e reiniciar mudam só o cursor visível, e avançar depois de voltar reutiliza o registro existente. **Executar até o fim** usa um `QTimer` para avançar em lotes, devolvendo o controle ao loop de eventos entre eles; o mesmo botão vira **Parar** durante a execução. Botões indisponíveis nos limites ficam desabilitados. A GUI aceita qualquer trace válido, as sete políticas e `N >= 1`.

PySide6 6.12.0, testado na US-19 com Python 3.12.3, está em `requirements-gui.txt` como dependência opcional. A importação é tardia: uma instalação apenas com Python padrão executa normalmente a CLI.

## 6. Arquivos e função de cada um

Os arquivos de `context/` permanecem como fontes imutáveis. Os componentes abaixo estão implementados no repositório.

| Arquivo | Função |
| --- | --- |
| `README.md` | Explica objetivo, requisitos, instalação opcional da GUI, comandos CLI/GUI, formato do trace e testes. |
| `AGENTS.md` | Fixar precedência das fontes, limites de escopo, convenções e verificações para futuras alterações. |
| `docs/architecture.md` | Este contrato de organização, modelos, fluxo, regras e responsabilidades. |
| `docs/implementation-decisions.md` | Registra classes, estruturas, políticas, resultados **medidos** dos sete algoritmos nos traces oficial e Belady com 3 e 4 frames, análise da anomalia e verificações de escrita. |
| `docs/user-stories.md` | Organiza o desenvolvimento em épicos e histórias com pré-requisitos, passos, critérios de aceite e cobertura do enunciado. |
| `pager.py` | Entrada curta para `python3 pager.py`; delega à CLI e preserva os argumentos exigidos pelo professor. |
| `paging_simulator/__init__.py` | Marca o pacote e expõe apenas metadados úteis, sem importar GUI. |
| `paging_simulator/__main__.py` | Entrada alternativa `python3 -m paging_simulator`; chama o mesmo `main` de `pager.py`. |
| `paging_simulator/core/__init__.py` | Delimita o núcleo sem efeitos de importação. |
| `paging_simulator/core/models.py` | Define `Enum` de algoritmo/acesso e as estruturas `Reference`, `FrameState`, `StepRecord` e `Summary`. |
| `paging_simulator/core/policies.py` | Implementa os sete critérios de vítima e seus desempates; Clock informa também limpezas de `R` e próximo ponteiro. |
| `paging_simulator/core/simulator.py` | Mantém frames, mapa de residentes, posições futuras, ponteiro Clock e contadores; aplica referências e entrega passos/resumo. Testes ou diagnóstico verificam invariantes completas. |
| `paging_simulator/trace.py` | Lê e valida `.trace` para CLI e GUI, preserva números de linha e relata erros de entrada. |
| `paging_simulator/presentation/__init__.py` | Delimita as saídas textuais e gráficas. |
| `paging_simulator/presentation/player.py` | Avanço, volta, reinício e execução até o fim sobre um cache incremental de `StepRecord`; expõe estado imutável, sem importar Qt nem implementar políticas. |
| `paging_simulator/presentation/cli.py` | Processa argumentos, executa a simulação, formata verbose/resumo e ativa a GUI com import tardio de Qt. |
| `paging_simulator/presentation/gui.py` | Constrói a janela, valida a configuração, cria um `Player` e apresenta snapshots e métricas em avanço, retorno, reinício e execução em lotes. |
| `paging_simulator/presentation/frame_view.py` | Área rolável com um cartão por frame e destaque do passo; recebe somente snapshots e eventos para desenhar. |
| `requirements-gui.txt` | Dependência opcional e versão verificada de PySide6; o núcleo e a CLI usam apenas biblioteca padrão. |
| `examples/silberschatz2001.trace` | Cadeia oficial de 20 referências, reproduzida do enunciado. |
| `examples/belady.trace` | Cadeia de 12 referências para investigar a anomalia. |
| `examples/escritas.trace` | Cadeia de 10 referências com `W` para conferir `M` e escritas em disco. |
| `examples/localidade-alta.trace` | Cadeia experimental com acessos agrupados, para analisar localidade de referência. |
| `examples/localidade-baixa.trace` | Cadeia experimental com as mesmas páginas e frequências, mas acessos intercalados. |
| `tests/test_trace.py` | Formato, comentários, padrão `R`, minúsculas, tabs, CRLF, BOM e erros com linha. |
| `tests/test_models.py` | Contratos dos enums, distinção entre frame vazio e página zero, imutabilidade e dados de referência. |
| `tests/test_examples.py` | Confere conteúdo, ordem e tipos de acesso dos três traces fornecidos no enunciado. |
| `tests/test_policies.py` | Seleção e desempate de cada política, inclusive varredura circular do Clock. |
| `tests/test_simulator.py` | Transições, limpeza periódica do NRU, invariantes, métricas, traces oficiais e resultados esperados do professor. |
| `tests/test_cli.py` | Argumentos, resumo, verbose e execução sem dependência gráfica. |
| `tests/test_player.py` | Confere avanço, volta, reinício, execução até o fim, reaproveitamento de snapshots, bits, ponteiro e equivalência com a CLI. |
| `tests/test_gui.py` | Verificação dos controles, da apresentação e da equivalência final entre GUI e CLI nas sete políticas; executada quando Qt está instalado. |
| `tests/test_locality.py` | Confere as variáveis controladas e as faltas medidas no experimento de localidade. |
| `.gitignore` | Excluir caches Python, ambientes virtuais, builds, logs e arquivos locais; preservar traces, documentação e PDFs de contexto. |

Os `__init__.py` só marcam os limites do pacote; as regras de substituição estão em `core/policies.py` e `core/simulator.py`.

## 7. Verificação e experimentos

Os testes usam `unittest` da biblioteca padrão. O primeiro contrato reproduz as faltas indicadas pelo professor:

| Trace / frames | FIFO | LRU | Ótimo | Clock | NRU | LFU | MFU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Silberschatz / 3 | 15 | 12 | 9 | 14 | 10 | 13 | 15 |
| Silberschatz / 4 | 10 | 8 | 8 | 9 | 9 | 9 | 12 |
| Belady / 3 | 9 | 10 | 7 | — | — | — | — |
| Belady / 4 | 10 | 8 | 6 | — | — | — | — |

Nos campos `—`, o enunciado não informa resultado de referência. Os valores medidos pelo núcleo para os sete algoritmos, inclusive esses campos, estão em `docs/implementation-decisions.md`. Com `escritas.trace` e 3 frames, os trios **faltas/evicções/escritas** esperados são FIFO `6/3/3`, LRU `9/6/3`, Clock `8/5/3` e NRU `9/6/2`. A US-25 reproduziu os sete trios pela CLI e reforçou os testes de frames livres, desempates, sequências de `W`, limpeza de `R`, ponteiro Clock, página zero, `N = 1`, página suja final e invariantes por passo. A navegação visual e a equivalência final entre GUI e CLI foram conferidas em US-22 e US-23.

A comparação dos sete algoritmos com os dois traces de leitura e 3/4 frames foi reproduzida também pela CLI na US-24 e registrada no documento de decisões. Um teste protege os passos de falta responsáveis pelo aumento no trace Belady. A CLI foi conferida com o exemplo LRU do enunciado, as sete políticas e entradas variáveis. A GUI foi verificada com os três traces de exemplo, trace externo, `N = 1` e rolagem com 40 frames.

O efeito da localidade foi medido na US-26 com dois traces de 24 referências, quatro páginas com seis acessos cada e 3 frames nos dois cenários. O trace agrupado e o intercalado variam apenas a ordem; os resultados das sete políticas e a interpretação estão em `docs/implementation-decisions.md`.

Na US-27, a suíte completa passou com Python 3.12.3 e PySide6 6.12.0 em modo offscreen. A janela foi aberta e inspecionada nos estados inicial, intermediário com evicção suja e final, além de voltar e reiniciar. As APIs públicas têm docstrings; comentários internos explicam as invariantes de transição, a escolha Ótima, a varredura Clock, o instante do reset NRU e o reaproveitamento de snapshots no `Player`.
