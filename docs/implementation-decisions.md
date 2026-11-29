# Decisões de implementação — substituição de páginas

> Estado: US-01 a US-28 implementadas. O núcleo, a CLI, o `Player` e a GUI com navegação completa estão funcionais. Os traces oficiais e o experimento de localidade foram reproduzidos pela CLI; a suíte completa e a GUI foram conferidas na revisão de entrega.

## 1. Contrato e finalidade do documento

O enunciado em `context/description/descfinal2.pdf` exige código comentado e um documento que explique classes, estruturas de dados e padrões usados. Este é esse documento. `docs/architecture.md` mostra os arquivos e as fronteiras entre módulos; aqui ficam as razões das escolhas e os resultados experimentais já medidos.

O professor sugere uma estrutura por “bloco” com identificador e tamanho. Essa sugestão se aplica naturalmente à alocação contígua. Neste trabalho, a unidade simulada é a **página residente em um frame**, não um bloco variável. O identificador físico é o **índice do frame**; o identificador lógico é o **número da página**. Todas as páginas têm tamanho uniforme e o enunciado não fornece tamanho em bytes, por isso nenhum campo `size` participa das decisões de substituição. A estrutura equivalente para controle guarda página, frame e metadados de residência, uso e modificação.

## 2. Organização escolhida

| Decisão | Razão |
| --- | --- |
| Um núcleo em `paging_simulator/core/` para as sete políticas | CLI, verbose e GUI precisam produzir exatamente as mesmas vítimas, estados e métricas. |
| Leitura do trace em `paging_simulator/trace.py` | Sintaxe e erros de arquivo ficam separados das regras de substituição. O trace inteiro é validado antes do primeiro passo. |
| CLI e GUI em `presentation/` | Formatação e desenho consomem registros do núcleo, sem alterar a memória simulada. |
| Navegação em `presentation/player.py` sem importar Qt | O histórico atende apenas ao modo visual, mas pode ser testado sem abrir uma janela. |
| Entrada `pager.py` e alternativa `python3 -m paging_simulator` | Atende à forma de execução pedida e permite rodar após o clone, sem instalar o pacote. |
| Biblioteca padrão no núcleo e na CLI; PySide6 apenas na GUI | A execução obrigatória continua disponível em ambientes sem dependências gráficas. |

A separação mantém o núcleo isolado da apresentação. O leitor de trace é um módulo compartilhado na raiz do pacote, e o `Player` pertence à apresentação; não há uma camada intermediária sem caso de uso próprio. A seleção de vítima funciona como uma **estratégia**, implementada por funções e um despacho por `Enum`, pois as sete regras compartilham o mesmo ciclo de falta/acerto. `Simulator` é o único responsável por aplicar transições; `Player` controla apenas qual registro já calculado a GUI exibe. Não há outros padrões de projeto necessários neste momento.

## 3. Classes e registros implementados

`AccessType`, `Algorithm`, `Reference`, `FrameState`, `StepRecord` e `Summary` estão implementados em `paging_simulator/core/models.py`. `_ResidentPage` e `Simulator` foram introduzidos na US-04; na US-05 passaram a contabilizar faltas, evicções e escritas. A escolha FIFO foi separada em uma função pura de `policies.py` na US-06. `Player` e `PlayerState` existem em `presentation/player.py`; a janela Qt está em `presentation/gui.py`. Os registros entregues às interfaces usam `dataclass(frozen=True)` e tuplas; somente o estado interno do simulador muda entre referências.

| Classe ou registro | Campos essenciais | Responsabilidade |
| --- | --- | --- |
| `AccessType` e `Algorithm` | `R`/`W` e os sete nomes de política | Restringir as opções compartilhadas pelo parser, núcleo e interfaces. Implementados. |
| `Reference` | `page_id: int`, `access: R/W`, `line_number: int` | Representar uma linha válida do `.trace`; ausência de letra vira leitura no parser. |
| `_ResidentPage` | `page_id`, `loaded_at`, `last_access_at`, `access_count`, `referenced`, `modified` | Metadados mutáveis da página atualmente em um frame. Vive apenas dentro de `Simulator`; é descartada na evicção. |
| `FrameState` | `frame_id`, `page_id` ou vazio, `R`, `M`, carga, último acesso, contador | Cópia imutável de um frame após um passo, apropriada para CLI e GUI. O índice físico identifica o frame. |
| `StepRecord` | Passo, referência, acerto/falta, frame afetado, entrada, vítima, escrita, frames, ponteiro Clock e contadores | Relatar uma transição completa. A apresentação não reconstrói a decisão a partir do estado final. |
| `Summary` | Algoritmo, frames, referências, faltas, taxa, evicções, escritas, residentes finais | Reunir a saída final sem cálculos na camada visual. |
| `Simulator` | Frames, índice de residentes, referência atual, contadores e dados da política | Aplicar uma referência por vez, emitir `StepRecord` quando solicitado e fornecer `Summary`. |
| `ClockSelection` | Vítima, frames com `R` limpo, próximo ponteiro | Resultado imutável da varredura Clock; o simulador aplica as alterações após receber a decisão. Implementado. |
| `Player` | `Simulator`, lista de registros já calculados e cursor | Avançar, voltar, reiniciar e executar até o fim na GUI, reaproveitando snapshots. |
| `PlayerState` | Posição, total, frames, registro, métricas e ponteiro | Snapshot imutável da posição exibida, inclusive a origem com frames vazios. |
| Janela Qt e widget de frames | Controles, rótulos e representação visual dos `FrameState` | Exibir a execução e receber ações do usuário; não selecionar vítimas. |

`_ResidentPage` é um tipo interno, não uma nova entidade do sistema operacional. `FrameState` é a **estrutura de controle por frame** correspondente à sugestão do professor de registrar informações por bloco: contém o ID físico (`frame_id`), o ID lógico (`page_id`) e metadados de residência. Os campos referentes à residência ficam ausentes quando o frame está vazio. O tamanho da página não aparece como campo porque é uniforme, não foi fornecido em bytes e não afeta nenhuma política ou métrica pedida. O frame é identificado pelo índice de `0` a `N-1`.

## 4. Estruturas de dados e transição

| Estrutura | Uso e razão |
| --- | --- |
| `list[_ResidentPage | None]` de tamanho `N` | Representa os frames em ordem física. Encontrar o menor frame livre é percorrer a lista desde o índice 0. |
| `dict[int, int]` (`page_id → frame_id`) | Identifica acertos em tempo médio constante e precisa concordar com a lista de frames. |
| Passo inteiro crescente | Serve de relógio lógico para idade de carga, último acesso, reset do NRU e contagem de referências. Não depende do relógio real. |
| `dict[int, deque[int]]` apenas para Ótimo | Guarda posições futuras de cada página. A posição corrente é consumida antes da escolha da vítima; o primeiro elemento restante é o próximo uso. |
| Inteiros de contagem no `Simulator` | Acumulam faltas, evicções e escritas; a taxa é calculada como `100 × faltas / referências`, com `0.00%` quando não há referências. |
| `tuple[FrameState, ...]` em cada `StepRecord` | Preserva o estado mostrado ao voltar um passo, inclusive bits, contadores e posição do Clock, sem mutar registros anteriores. |

Fluxo de uma referência:

1. Consultar o mapa de residentes. Em acerto, atualizar último acesso e contagem; marcar `R = 1` e, se for `W`, `M = 1`.
2. Em falta, procurar o menor frame livre. Se não houver, pedir a vítima à política, contabilizar evicção e eventual escrita da página com `M = 1`, remover seu mapeamento e instalar a nova página no mesmo frame. A carga começa com `R = 1`, `M = 1` apenas para `W` e contador de acessos igual a 1.
3. Após a referência, aplicar a limpeza periódica de `R` do NRU quando o passo for múltiplo de quatro. Criar então o registro imutável do passo quando CLI verbose ou GUI o solicitar.

Invariantes a verificar: exatamente `N` frames; uma página em no máximo um frame; mapa e lista coerentes; `evicções = max(0, faltas - N)`; `escritas <= evicções`. Páginas modificadas ainda residentes no fim não geram escrita. A escolha do menor frame livre é independente da política: as políticas só atuam quando a memória está cheia.

Os testes verificam essas invariantes após cada passo dos cenários de borda e do trace de escritas nas sete políticas. A execução normal mantém as invariantes por atualizações locais, sem varredura completa `O(N)` adicional a cada referência. Os snapshots completos exigidos pelo verbose/GUI são separados dessa verificação; a CLI sem verbose dispensa sua criação.

## 5. Decisões por algoritmo

| Política | Informação consultada e regra |
| --- | --- |
| FIFO | Menor `loaded_at`. Acertos não alteram a ordem de carga. |
| LRU | Menor `last_access_at`; empate pela menor data de carga. |
| Ótimo | Próximo uso mais distante, considerando ausência de uso futuro como prioridade; empate pela carga mais antiga. |
| Clock | Ponteiro começa no frame 0 e só se move durante evicções. Na busca, limpa `R = 1` e avança até encontrar `R = 0`; substitui nesse frame e avança uma posição. A decisão também informa quais bits foram limpos para o registro do passo. |
| NRU | Menor classe `2·R + M`; empate pela carga mais antiga. Zera `R` de todos os residentes **após** as referências 4, 8, 12 etc. |
| LFU | Menor `access_count` desde a carga; empate pela carga mais antiga. |
| MFU | Maior `access_count` desde a carga; empate pela carga mais antiga. |

O desempate por carga antiga segue a regra geral do enunciado. No Clock, a ordem circular do ponteiro define a vítima; aplicar um desempate global mudaria o algoritmo especificado. O bit `M` é mantido para todos os algoritmos, pois a contagem de escritas em disco é uma métrica comum. `R` e contadores são atualizados uniformemente; cada política consulta apenas os metadados de que precisa.

## 6. Entrada, apresentação e navegação

O parser em `paging_simulator/trace.py` aceita número de página decimal não negativo e acesso `R`/`W` opcional, com `R` como padrão e letras sem distinção de caixa. Aceita tabs e espaços, LF/CRLF, BOM UTF-8 no início do arquivo, `7w` junto ao número e comentários iniciados por `#` em linha inteira ou após uma referência. São variações com interpretação única. Tokens desconhecidos, números negativos e linhas que não descrevam exatamente uma referência válida geram `TraceError` com caminho e linha. O arquivo inteiro é validado antes de devolver a tupla de referências, evitando resultados parciais. Falhas de leitura e de codificação também geram `TraceError` com caminho.

Os arquivos `examples/silberschatz2001.trace`, `examples/belady.trace` e `examples/escritas.trace` transcrevem as cadeias de 20, 12 e 10 referências do enunciado. `tests/test_examples.py` confere sequência, tipo `R`/`W` e linhas de origem. Esses arquivos são dados de entrada para testes e demonstrações; nenhuma política usa uma cadeia fixa.

Desde US-13, `argparse` recebe `--algo`, `--frames`, `--trace` e `--verbose`. As duas entradas delegam ao mesmo `main`; `read_trace` valida o arquivo inteiro antes da execução. O ciclo de resumo usa `advance(observe=False)`, sem snapshots por passo. Na US-14, `format_summary` passou a apresentar métricas com os rótulos do enunciado, taxa com duas casas e `frame_ids`/`page_ids` alinhados por índice físico. Na linha `page_ids`, `.` representa frame vazio; página `0` aparece como `0`. Um teste observa apenas uma chamada a `frame_states`, ao construir o resumo final. Na US-15, o ramo verbose usa `advance()` e imprime `format_step(record)` antes do resumo. O registro já contém frames, resultado, vítima e escrita; a CLI não refaz decisões. Leituras preservam o formato do exemplo do PDF, e escritas recebem sufixo `W` no campo `ref`. Na US-16, o parser ganhou ajuda explícita para os argumentos. `argparse` rejeita opções ausentes, algoritmo desconhecido e `N` inválido; falhas de leitura ou formato do trace são convertidas em `parser.error`. Esses casos saem com código 2, mensagem no stderr e nenhum resumo ou passo parcial no stdout. `tests/test_cli.py` também verifica trace vazio válido e erro de formato com caminho e linha. Na US-19, `--gui` passou a importar Qt apenas no ramo visual; os campos são validados e o leitor completo é executado antes de substituir o `Player` da janela. O valor do `Algorithm` armazenado pelo Qt é convertido de volta ao `Enum`. A CLI textual continua sem dependência de Qt.

PySide6 **6.12.0** foi instalado e testado com Python 3.12.3 em ambiente temporário; `requirements-gui.txt` registra essa versão. A janela foi aberta e inspecionada em modo offscreen na US-19.
Na US-20, `FrameView` passou a receber somente um `PlayerState`. Cada `FrameCard` usa o `FrameState` e o `StepRecord` desse snapshot para desenhar índice, página, bits, metadados e evento; não consulta o simulador nem escolhe vítimas. Uma lista vertical em `QScrollArea` mantém todos os frames alcançáveis em janelas estreitas. Carga, acerto e substituição têm cores diferentes, e a substituição mostra explicitamente a página que entrou, a vítima e eventual escrita. A troca de número de frames remove imediatamente os cartões antigos antes de reconstruir a lista; capturas offscreen revelaram e permitiram corrigir uma sobreposição causada por `deleteLater` isolado. Testes e inspeção visual confirmaram 40 frames com rolagem e atualização correta após troca de configuração.

Na US-21, `GuiWindow._display_state` passou a atualizar evento, métricas, ponteiro Clock e mapa a partir de um único `PlayerState`. Na origem mostra contadores zerados; nos passos seguintes lê `StepRecord` para referência, acesso `R`/`W`, acerto/falta, entrada, vítima, escrita e limpeza periódica NRU. A taxa usa `PlayerState.fault_rate`. O painel não consulta o estado mutável do núcleo; no fim de `escritas.trace`, os números visuais foram comparados com a CLI. Uma captura do passo com evicção suja foi inspecionada em modo offscreen.

Na US-22, os quatro controles passaram a chamar `Player` e `_display_state` para manter mapa, evento e métricas da mesma posição. Botões nos limites são desabilitados. Voltar e reiniciar preservam o histórico; testes verificam que avançar novamente não chama o núcleo para registros já calculados. A execução completa usa `QTimer` com lotes de até 100 referências e atualiza a janela entre eles; **Parar** interrompe sem descartar o progresso. O timer é interrompido ao fechar a janela. Um teste com trace longo confirmou que o loop de eventos continua atendendo o botão **Parar** antes do fim. Capturas offscreen em largura normal e estreita foram inspecionadas após avanço e execução completa.

Na US-23, `tests/test_gui.py` comparou o resultado final da GUI com a CLI em 28 combinações: sete políticas em `silberschatz2001.trace` com 3 frames, `belady.trace` com 4, `escritas.trace` com 3 e um trace externo com 1. Foram confrontados residentes por frame, referências, faltas, taxa, evicções e escritas em disco. A inspeção offscreen percorreu manualmente as sete políticas em um trace externo com `N = 1` e em Belady com `N = 4`; no trace externo `0 W, 1, 0, 2`, cada política terminou com 4 faltas, 3 evicções, 1 escrita e a página 2 residente. Com `N = 40` e largura de 390 pixels, a rolagem alcançou o frame 39. A captura do trace externo mostrou a escrita da vítima modificada; os testes verificaram os bits. PySide6 6.12.0 e Python 3.12.3 foram usados nessa verificação; sem PySide6, os testes de GUI são pulados e a CLI executa sem a dependência.

Na US-28, a interface foi redesenhada a partir do estilo visual do segundo trabalho: fundo azul escuro, cartões, tipografia, botões e cores de destaque. O fluxo foi reorganizado para este problema: configuração, progresso, métricas, mapa compacto da memória, cartões detalhados e explicação do evento. `MemoryStrip` desenha uma faixa com todos os frames a partir do mesmo `PlayerState` dos cartões; o frame acessado é destacado por acerto, carga ou substituição. O painel explicita entrada, vítima, escrita, limpeza NRU e frames que receberam segunda chance no Clock apenas quando esses dados existem no `StepRecord`. A orientação dos painéis e a grade de métricas mudam em largura estreita; a barra de comandos fica fixa. O teste novo confere mapa, sequência próxima, métricas e largura após reduzir uma janela já aberta. A suíte completa passou com 94 testes em PySide6 6.12.0; capturas offscreen de 1180 × 780 e 390 × 600 foram inspecionadas após uma evicção suja. Nenhum arquivo em `context/` foi alterado.

Na US-17, `Player` passou a exigir um `Simulator` novo, armazenar um snapshot inicial vazio e calcular cada próximo `StepRecord` somente quando necessário. `PlayerState` reúne em um objeto congelado frames, evento, métricas e ponteiro da posição visível; na posição zero, o evento é ausente e todos os contadores são zero. O histórico guarda os próprios registros congelados do núcleo, sem copiar ou decidir vítimas. Na US-18, `back()` e `restart()` passaram a mover apenas o cursor; `advance()` reutiliza o próximo registro guardado após um retorno. `run_to_end()` acrescenta somente os registros ausentes e mostra o último passo. Assim, não há segunda simulação nem alteração de vítimas ao navegar. Testes confirmam restauração de bits, métricas e ponteiro, além da equivalência final com a CLI. A execução em lotes no loop de eventos do Qt foi implementada na US-22.

## 7. Evidências e resultados

Os números abaixo são valores de referência fornecidos pelo professor; `não fornecido` significa que o PDF não fixa aquele resultado:

| Trace / frames | FIFO | LRU | Ótimo | Clock | NRU | LFU | MFU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Silberschatz / 3 | 15 | 12 | 9 | 14 | 10 | 13 | 15 |
| Silberschatz / 4 | 10 | 8 | 8 | 9 | 9 | 9 | 12 |
| Belady / 3 | 9 | 10 | 7 | não fornecido | não fornecido | não fornecido | não fornecido |
| Belady / 4 | 10 | 8 | 6 | não fornecido | não fornecido | não fornecido | não fornecido |

Com `escritas.trace` e 3 frames, o enunciado informa os trios **faltas/evicções/escritas**: FIFO `6/3/3`, LRU `9/6/3`, Clock `8/5/3` e NRU `9/6/2`.

Resultado medido na US-05: FIFO em `examples/escritas.trace` com 3 frames produziu **6 faltas, 3 evicções e 3 escritas** (`tests/test_simulator.py`). A medição completa das sete políticas está na seção US-25 abaixo.

Na US-06, FIFO produziu **15/10 faltas** em `silberschatz2001.trace` e **9/10 faltas** em `belady.trace`, para 3/4 frames, respectivamente (`tests/test_simulator.py`). O aumento de 9 para 10 no segundo trace reproduz a anomalia de Belady para FIFO. A comparação das sete políticas está na seção US-24 abaixo.

Na US-07, LRU produziu **12/8 faltas** em `silberschatz2001.trace` e **10/8 faltas** em `belady.trace`, para 3/4 frames. Os dez primeiros estados do trace Silberschatz com 3 frames coincidem com o exemplo verbose do enunciado. Em `escritas.trace` com 3 frames, mediu **9 faltas, 6 evicções e 3 escritas** (`tests/test_simulator.py`).

Na US-08, Ótimo produziu **9/8 faltas** em `silberschatz2001.trace` e **7/6 faltas** em `belady.trace`, para 3/4 frames (`tests/test_simulator.py`). O simulador constrói filas de posições futuras somente para Ótimo, consome a posição atual antes da decisão e passa a próxima posição de cada residente à função de escolha. Páginas sem novo acesso têm prioridade; empates usam carga antiga. Um teste com duas cadeias de mesma abertura e futuros diferentes confirma que a vítima depende do trace recebido.

Na US-09, Clock produziu **14/9 faltas** em `silberschatz2001.trace` com 3/4 frames e **8 faltas, 5 evicções e 3 escritas** em `escritas.trace` com 3 frames (`tests/test_simulator.py`). `ClockSelection` calcula a varredura em uma cópia dos bits `R`; o simulador limpa os bits visitados, substitui a vítima e move o ponteiro apenas durante a evicção. `StepRecord.cleared_reference_frames` preserva os frames percorridos, inclusive quando o frame da vítima recebeu segunda chance antes de ser substituído.

Na US-10, NRU produziu **10/9 faltas** em `silberschatz2001.trace` com 3/4 frames e **9 faltas, 6 evicções e 2 escritas** em `escritas.trace` com 3 frames (`tests/test_simulator.py`). A seleção usa a menor classe `2·R + M` e desempata por `loaded_at`. O simulador limpa `R` após a transição dos passos múltiplos de quatro, antes de criar o snapshot; o `M` da página permanece. O mesmo teste confere resultados idênticos com observação desativada.

Na US-11, LFU produziu **13/9 faltas** em `silberschatz2001.trace` com 3/4 frames (`tests/test_simulator.py`). A seleção compara `access_count` e depois `loaded_at`. O contador já era mantido pelo ciclo comum: a carga conta como primeiro acesso, acertos o incrementam e a evicção descarta `_ResidentPage`; um teste de recarga confirma que a nova residência começa em 1.

Na US-12, MFU produziu **15/12 faltas** em `silberschatz2001.trace` com 3/4 frames (`tests/test_simulator.py`). A seleção compara a maior contagem e, em empate, a carga mais antiga. Um teste faz a página acumular acessos, ser removida e voltar: a residência nova começa em 1, sem herdar a contagem antiga. O teste conjunto dos sete algoritmos confirma que a inclusão de MFU preservou os valores oficiais anteriores.

### US-24 — resultados oficiais e anomalia de Belady

Após a medição inicial no núcleo na US-12, os 28 pares trace/frames/algoritmo foram executados novamente pela CLI, a partir da raiz do repositório. O comando abaixo reproduz todos os resumos:

```bash
for trace in silberschatz2001 belady; do
    for frames in 3 4; do
        for algo in fifo lru opt clock nru lfu mfu; do
            echo "$trace | $frames frames | $algo"
            python3 pager.py --algo "$algo" --frames "$frames" --trace "examples/$trace.trace"
        done
    done
done
```

| Trace / frames | FIFO | LRU | Ótimo | Clock | NRU | LFU | MFU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Silberschatz / 3 | 15 | 12 | 9 | 14 | 10 | 13 | 15 |
| Silberschatz / 4 | 10 | 8 | 8 | 9 | 9 | 9 | 12 |
| Belady / 3 | 9 | 10 | 7 | 9 | 10 | 10 | 9 |
| Belady / 4 | 10 | 8 | 6 | 10 | 6 | 8 | 10 |

Os valores fornecidos no PDF para Silberschatz (sete políticas) e Belady (FIFO, LRU e Ótimo) coincidiram com a CLI. Os valores de Clock, NRU, LFU e MFU em Belady são medições deste simulador, não números fornecidos pelo professor.

No trace Belady, **FIFO, Clock e MFU** aumentaram de 9 para 10 faltas ao passar de 3 para 4 frames. Nas três políticas, os passos com falta foram `1, 2, 3, 4, 5, 6, 7, 10, 11` com 3 frames e `1, 2, 3, 4, 7, 8, 9, 10, 11, 12` com 4. As referências 5 e 6 passam a ser acertos, mas 8, 9 e 12 passam a ser faltas: o saldo é uma falta adicional. No passo 4 há falta nas duas configurações; com 4 frames ela usa espaço livre, enquanto com 3 ocorre evicção. FIFO decide pela idade de carga, Clock pela varredura circular dos bits `R` e MFU pela maior contagem desde a carga; nesse trace, suas decisões diferentes levam ao mesmo conjunto de passos com falta. LRU, Ótimo, NRU e LFU reduziram as faltas com 4 frames. Isso mostra que aumentar a memória pode mudar a sequência de vítimas e elevar as faltas nessas políticas; não significa que todo trace produzirá o mesmo efeito. `tests/test_simulator.py` protege a matriz e os passos que explicam o aumento.

### US-25 — escritas em disco e casos de borda

Os sete algoritmos foram executados pela CLI com `examples/escritas.trace` e 3 frames. Cada célula numérica abaixo veio do resumo do programa; o PDF informa valores esperados apenas para as quatro linhas marcadas como “sim”.

| Algoritmo | Faltas | Evicções | Escritas em disco | Valor no PDF |
| --- | ---: | ---: | ---: | :---: |
| FIFO | 6 | 3 | 3 | sim |
| LRU | 9 | 6 | 3 | sim |
| Ótimo | 6 | 3 | 3 | não |
| Clock | 8 | 5 | 3 | sim |
| NRU | 9 | 6 | 2 | sim |
| LFU | 8 | 5 | 2 | não |
| MFU | 6 | 3 | 3 | não |

Comando de reprodução, a partir da raiz do repositório:

```bash
for algo in fifo lru opt clock nru lfu mfu; do
    echo "$algo"
    python3 pager.py --algo "$algo" --frames 3 --trace examples/escritas.trace
done
```

Os testes de `tests/test_simulator.py` verificam que um acerto `W` marca `M` sem mudar a residência nem somar escrita, que a evicção de uma página com `M = 1` soma exatamente uma escrita e que a página suja ainda residente ao fim não soma. O mesmo cenário é executado nas sete políticas com `N = 1` e com espaço livre, incluindo a página 0. Na execução do trace oficial com 1, 3 e 4 frames, cada passo confere a menor posição livre, a reutilização do frame da vítima, a concordância entre mapa e frames e as variações de faltas, evicções e escritas. Testes específicos de políticas verificam o desempate por carga antiga, o ponteiro e a varredura Clock, o reset de `R` após cada quarta referência no NRU e o descarte da contagem LFU/MFU após evicção.

### US-26 — efeito da localidade de referência

`examples/localidade-alta.trace` agrupa seis leituras de cada página na ordem 1, 2, 3, 4. `examples/localidade-baixa.trace` repete seis vezes o ciclo 1, 2, 3, 4. Ambos têm 24 referências, quatro páginas distintas, frequência 6 de cada página, somente acessos `R` e 3 frames. Assim, a comparação varia a ordem dos acessos e mantém fixos comprimento, conjunto, frequências e memória. `tests/test_locality.py` protege essas propriedades.

Os resumos foram medidos pela CLI com os seguintes comandos, a partir da raiz do repositório:

```bash
for trace in localidade-alta localidade-baixa; do
    for algo in fifo lru opt clock nru lfu mfu; do
        echo "$trace | $algo"
        python3 pager.py --algo "$algo" --frames 3 --trace "examples/$trace.trace"
    done
done
```

| Algoritmo | Agrupado: faltas | Agrupado: taxa | Intercalado: faltas | Intercalado: taxa |
| --- | ---: | ---: | ---: | ---: |
| FIFO | 4 | 16.67% | 24 | 100.00% |
| LRU | 4 | 16.67% | 24 | 100.00% |
| Ótimo | 4 | 16.67% | 10 | 41.67% |
| Clock | 4 | 16.67% | 24 | 100.00% |
| NRU | 4 | 16.67% | 24 | 100.00% |
| LFU | 4 | 16.67% | 24 | 100.00% |
| MFU | 4 | 16.67% | 24 | 100.00% |

No agrupado, cada página é carregada uma vez e acessada repetidamente antes de passar à próxima; as quatro faltas correspondem ao primeiro acesso a cada página. No intercalado, o ciclo de quatro páginas excede os três frames. FIFO e LRU removem páginas antes de seu próximo acesso; Clock percorre as páginas referenciadas e faz o mesmo neste padrão. O NRU limpa `R` após cada ciclo de quatro referências; LFU e MFU voltam a decidir entre residentes com contagem 1, com desempate pela carga antiga. Por isso essas seis políticas faltam em todas as referências intercaladas. O Ótimo usa o futuro completo para manter páginas que serão usadas mais cedo e reduz as faltas para 10, embora também fique acima das quatro faltas do agrupado. A diferença medida decorre da ordem sob a mesma capacidade e as mesmas frequências; não foi causada por mudança no número de frames.

### US-27 — revisão da entrega

Com Python 3.12.3, a execução `python3 pager.py --algo lru --frames 3 --trace examples/silberschatz2001.trace` funcionou sem instalar o pacote ou definir `PYTHONPATH`; a entrada por `python3 -m paging_simulator` também é coberta pelos testes. Em um clone local independente, sem `PYTHONPATH`, a CLI produziu 12 faltas no exemplo LRU e a suíte passou. A suíte `python3 -m unittest discover -s tests -v` passou sem Qt, pulando apenas os testes gráficos. Em um ambiente virtual temporário com PySide6 6.12.0, `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v` passou com **93 testes, sem pulos**.

A janela foi aberta em modo offscreen com `escritas.trace`, NRU e 3 frames. Foram inspecionadas capturas do passo inicial, do passo 7 com saída de página modificada e do fim; o painel final mostrou 9 faltas, 6 evicções e 2 escritas, iguais ao resumo da CLI. Os controles Voltar e Reiniciar restauraram os passos 9 e 0 após a execução completa. A inspeção das APIs públicas não encontrou classes ou funções sem docstring. Os comentários do núcleo e do `Player` explicam as invariantes locais, o futuro do Ótimo, a varredura Clock, o reset NRU e a reutilização de snapshots. O `.gitignore` mantém traces, código, documentação e PDFs de contexto rastreáveis, excluindo caches, ambientes virtuais, builds, logs e configurações pessoais.

Ao alterar uma decisão, atualizar a descrição e a razão aqui, além de manter `docs/architecture.md` alinhado ao código existente.
