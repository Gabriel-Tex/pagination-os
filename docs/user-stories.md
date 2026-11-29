# Histórias de usuário — simulador de substituição de páginas

> Estado: US-01 a US-28 concluídas. A fonte funcional é `context/description/descfinal2.pdf`; `docs/architecture.md` e `docs/implementation-decisions.md` detalham a solução. A interface visual faz parte da entrega deste projeto, embora seja bônus no enunciado.

## Como usar este backlog

As histórias estão na ordem recomendada de implementação. A ordem dos **épicos** cria primeiro o ciclo de simulação e depois acrescenta as políticas, as saídas e a GUI. Dentro do épico de algoritmos, as histórias são independentes entre si após o núcleo comum. CLI e Player também podem avançar separadamente após esse núcleo; a numeração indica uma sequência sugerida, não uma dependência implícita. Apenas os pré-requisitos indicados em cada história são obrigatórios.

Uma história só está concluída quando seus critérios de aceite são observáveis, seus testes relevantes passam e a documentação afetada distingue comportamento implementado de planejamento. Os testes devem usar entradas variadas, além dos exemplos do professor; não basta reproduzir números com dados fixos no código. O núcleo e a CLI continuam executáveis sem PySide6. Nenhuma história autoriza alterar `context/`.

**Convenções:** `US` identifica história; `E` identifica épico; “passo” é uma referência válida do trace, numerada a partir de 1. `R` é bit de referência, `M` é bit de modificação. O desempate geral escolhe a página carregada há mais tempo, exceto o percurso próprio do Clock.

## E1 — Contratos de entrada e dados de exemplo

Entrega referências válidas e cenários reproduzíveis. O parser pode ser desenvolvido sem qualquer política de substituição.

### US-01 — Definir os dados de referência e de resultado

**Estado:** concluída. Evidência: `tests/test_models.py` (4 testes; `python3 -m unittest discover -s tests -v`).

**Como** desenvolvedor da simulação, **quero** contratos explícitos para referência, frame, passo e resumo, **para** que núcleo, CLI e GUI compartilhem o mesmo significado dos dados.

**Pré-requisitos:** nenhum.

**Passos:** (1) Definir os `Enum` de acesso e algoritmo. (2) Definir `Reference`, `FrameState`, `StepRecord` e `Summary` conforme a arquitetura. (3) Documentar campos opcionais e estado inicial.

**Critérios de aceite:** os sete nomes `fifo`, `lru`, `opt`, `clock`, `nru`, `lfu` e `mfu` são representáveis; frame vazio e página de número 0 são estados diferentes; registros entregues à apresentação são imutáveis e contêm informação suficiente para mostrar vítima, entrada, escrita, ponteiro Clock, métricas e frames por índice; nenhum tipo desse contrato depende de Qt ou de leitura de arquivos.

### US-02 — Ler e validar arquivos `.trace`

**Estado:** concluída. Evidência: `tests/test_trace.py` (5 testes; `python3 -m unittest discover -s tests -v`).

**Como** usuário, **quero** fornecer qualquer arquivo de referências no formato especificado, **para** simular cenários próprios sem editar código.

**Pré-requisitos:** US-01.

**Passos:** (1) Implementar `paging_simulator/trace.py` para ler e validar todas as linhas antes da execução. (2) Normalizar variações inequívocas de codificação, quebra de linha, espaços e caixa de `R`/`W`, preservando o número da linha. (3) Informar erros de arquivo e formato com contexto.

**Critérios de aceite:** `7`, `7 R`, `7 r` e `7r` são leituras; `1 W`, `1 w` e `1w` são escritas; tabs, espaços, LF, CRLF e BOM UTF-8 inicial são aceitos; linhas vazias e comentários `#` em linha inteira ou após uma referência são ignorados; número negativo, acesso desconhecido ou tokens que não formem uma única referência válida informam arquivo e linha e não produzem execução parcial; arquivo vazio produz sequência vazia válida; testes cobrem essas variações, tokens inválidos e arquivo inacessível.

### US-03 — Fornecer os três traces do enunciado

**Estado:** concluída. Evidência: `tests/test_examples.py` (3 testes; `python3 -m unittest discover -s tests -v`).

**Como** avaliador, **quero** os traces oficiais disponíveis como exemplos, **para** reproduzir os casos e conferir os resultados.

**Pré-requisitos:** US-02.

**Passos:** (1) Transcrever `silberschatz2001.trace`, `belady.trace` e `escritas.trace` para `examples/`. (2) Validar todos com o parser. (3) Conferir sequência, acessos e quantidade de linhas úteis com o PDF.

**Critérios de aceite:** os arquivos contêm, respectivamente, 20, 12 e 10 referências na ordem do enunciado; o terceiro preserva os acessos `W`; todos podem ser passados por caminho à mesma interface de leitura; um teste protege seu conteúdo contra alterações acidentais.

## E2 — Ciclo comum de memória e primeira política

Estabelece uma simulação completa com FIFO. As demais políticas se ligam ao mesmo ciclo de acerto, falta e evicção.

### US-04 — Manter frames, residentes e snapshots

**Estado:** concluída. Evidência: `tests/test_simulator.py` (4 testes de US-04; `python3 -m unittest discover -s tests -v`). Substituição com memória cheia pertence às próximas histórias.

**Como** usuário, **quero** que cada referência altere a memória simulada de forma coerente, **para** acompanhar onde cada página está residente.

**Pré-requisitos:** US-01.

**Passos:** (1) Criar `Simulator` com `N >= 1` frames vazios e mapa página–frame. (2) Tratar acerto e carga no menor frame livre. (3) Emitir `StepRecord` com snapshot após cada referência.

**Critérios de aceite:** uma página ocupa no máximo um frame; acerto mantém os frames e atualiza metadados de acesso; falta com espaço ocupa o menor índice livre; frames e mapa concordam após cada passo nos testes; a referência de carga conta como primeiro acesso; snapshots solicitados permanecem iguais depois de novos passos; o núcleo não lê arquivos nem imprime; `N = 0` é rejeitado; a execução normal não faz varredura completa apenas para checar invariantes a cada passo.

### US-05 — Contabilizar faltas, evicções e escritas

**Estado:** concluída. Evidência: `tests/test_simulator.py` (métricas, páginas sujas e trace oficial de escritas; `python3 -m unittest discover -s tests -v`).

**Como** usuário, **quero** métricas corretas para cada execução, **para** comparar algoritmos e perceber o custo de páginas modificadas.

**Pré-requisitos:** US-04.

**Passos:** (1) Manter contadores cumulativos. (2) Atualizar `M` em acesso `W` e contabilizar escrita só na evicção de página suja. (3) Produzir `Summary` e métricas por passo.

**Critérios de aceite:** falta soma uma carga; evicção ocorre apenas com todos os frames ocupados; `evicções = max(0, faltas - N)`; acerto `W` torna a página suja sem somar escrita; `M` permanece 1 até a página sair; evicção de `M = 1` soma exatamente uma escrita; página suja ainda residente no fim não soma escrita; taxa é `100 × faltas / referências`, ou `0.00%` para trace vazio; residentes finais vêm em ordem de frame.

### US-06 — Selecionar vítima por FIFO

**Estado:** concluída. Evidência: `tests/test_policies.py` e `tests/test_simulator.py` (idade da carga, acerto sem renovação e faltas 15/10 e 9/10 nos traces oficiais; `python3 -m unittest discover -s tests -v`).

**Como** usuário, **quero** executar FIFO, **para** comparar a política que remove a página residente há mais tempo.

**Pré-requisitos:** US-04, US-05.

**Passos:** (1) Usar o passo de carga para escolher vítima com a memória cheia. (2) Reutilizar o frame da vítima. (3) Testar cargas, acertos e nova residência após evicção.

**Critérios de aceite:** o primeiro a entrar é o primeiro a sair; um acerto não renova a ordem FIFO; a página nova ocupa o frame da vítima e recebe nova data de carga; com trace oficial, FIFO apresenta 15 faltas em 3 frames e 10 em 4; o núcleo emite vítima e eventual escrita no passo.

## E3 — Políticas de substituição adicionais

US-07 a US-12 podem ser implementadas em qualquer ordem após seus pré-requisitos. Cada uma altera apenas a escolha da vítima ou o metadado próprio, mantendo o ciclo comum, o formato dos registros e as métricas.

### US-07 — Executar LRU

**Estado:** concluída. Evidência: `tests/test_policies.py` e `tests/test_simulator.py` (desempate, dez primeiros estados e métricas oficiais; `python3 -m unittest discover -s tests -v`).

**Como** usuário, **quero** executar LRU, **para** comparar uma política baseada na recência de acesso.

**Pré-requisitos:** US-04, US-05.

**Passos:** (1) Atualizar o passo de último acesso em toda referência. (2) Escolher o menor último acesso e desempatar pela carga antiga. (3) Conferir os exemplos do professor.

**Critérios de aceite:** um acerto protege a página recém-acessada da escolha LRU quando há outra mais antiga; empate usa menor data de carga; o trace Silberschatz produz 12 faltas com 3 frames e 8 com 4; Belady produz 10 com 3 e 8 com 4; os dez primeiros estados correspondem ao exemplo verbose do enunciado.

### US-08 — Executar Ótimo

**Estado:** concluída. Evidência: `tests/test_policies.py` e `tests/test_simulator.py` (ausência de novo uso, desempate, cadeias variáveis e faltas oficiais; `python3 -m unittest discover -s tests -v`).

**Como** usuário, **quero** executar Ótimo, **para** obter o limite teórico de faltas para o trace fornecido.

**Pré-requisitos:** US-02, US-04, US-05.

**Passos:** (1) Indexar posições futuras por página no trace validado. (2) Consumir a referência atual antes da escolha. (3) Remover a página de uso futuro mais distante, desempatar por carga antiga.

**Critérios de aceite:** página sem novo uso tem prioridade sobre página com uso futuro; empate entre páginas sem novo uso escolhe a carga mais antiga; o resultado depende do trace informado, sem sequência fixa; Silberschatz produz 9 e 8 faltas com 3 e 4 frames; Belady produz 7 e 6; o acesso atual nunca é confundido com “próximo uso”.

### US-09 — Executar Segunda Chance/Clock

**Estado:** concluída. Evidência: `tests/test_policies.py` e `tests/test_simulator.py` (varredura circular, bits, ponteiro, um frame e métricas oficiais; `python3 -m unittest discover -s tests -v`).

**Como** usuário, **quero** executar Clock, **para** observar a substituição guiada por bit de referência e ponteiro circular.

**Pré-requisitos:** US-04, US-05.

**Passos:** (1) Inicializar ponteiro no frame 0 e marcar `R = 1` ao carregar/acessar. (2) Durante evicção, limpar bits `R = 1` enquanto avança até `R = 0`. (3) Instalar a nova página e avançar o ponteiro.

**Critérios de aceite:** acertos e cargas em frames livres não movem o ponteiro; a varredura é circular e termina mesmo quando todos os bits começam em 1; os bits limpos e o ponteiro após a evicção aparecem no snapshot; a vítima obedece à varredura, sem desempate global por idade; Silberschatz produz 14 e 9 faltas com 3 e 4 frames.

### US-10 — Executar NRU

**Estado:** concluída. Evidência: `tests/test_policies.py` e `tests/test_simulator.py` (classes, desempate, reset nos passos 4/8/12, imutabilidade, equivalência sem observação e métricas oficiais; `python3 -m unittest discover -s tests -v`).

**Como** usuário, **quero** executar NRU, **para** comparar páginas conforme uso recente e modificação.

**Pré-requisitos:** US-04, US-05.

**Passos:** (1) Atualizar `R` em todo acesso e `M` em `W`. (2) Selecionar a menor classe `2·R + M`, desempatar pela carga antiga. (3) Zerar `R` de todos os residentes após cada quarta referência.

**Critérios de aceite:** classes 0, 1, 2 e 3 têm a ordem prevista; o reset ocorre depois dos passos 4, 8, 12 etc., inclusive quando o passo é falta, e não limpa `M`; o snapshot desse passo já mostra `R = 0` após reset; Silberschatz produz 10 e 9 faltas com 3 e 4 frames; `escritas.trace` com 3 frames produz 9 faltas, 6 evicções e 2 escritas.

### US-11 — Executar LFU

**Estado:** concluída. Evidência: `tests/test_policies.py` e `tests/test_simulator.py` (menor contagem, desempate, contagem inicial, recarga sem herança e faltas oficiais; `python3 -m unittest discover -s tests -v`).

**Como** usuário, **quero** executar LFU, **para** comparar a remoção da página menos acessada desde sua carga.

**Pré-requisitos:** US-04, US-05.

**Passos:** (1) Contar a referência de carga e cada acerto. (2) Escolher a menor contagem e desempatar pela carga antiga. (3) Reiniciar a contagem ao recarregar uma página evictada.

**Critérios de aceite:** contagem começa em 1; uma página recarregada não herda acessos da residência anterior; empate remove a carga mais antiga; Silberschatz produz 13 e 9 faltas com 3 e 4 frames.

### US-12 — Executar MFU

**Estado:** concluída. Evidência: `tests/test_policies.py` e `tests/test_simulator.py` (maior contagem, desempate, recarga, resultados oficiais dos sete algoritmos, Belady e invariantes por passo; `python3 -m unittest discover -s tests -v`).

**Como** usuário, **quero** executar MFU, **para** comparar a remoção da página mais acessada desde sua carga.

**Pré-requisitos:** US-04, US-05.

**Passos:** (1) Reutilizar o contador de acessos por residência. (2) Escolher a maior contagem e desempatar pela carga antiga. (3) Conferir recarga e acertos.

**Critérios de aceite:** contagem começa em 1 e é descartada na evicção; empate remove a carga mais antiga; Silberschatz produz 15 e 12 faltas com 3 e 4 frames; MFU não altera o resultado de outras políticas no mesmo núcleo.

## E4 — Interface de linha de comando

A CLI é a forma obrigatória de execução. Este épico pode começar após FIFO para obter uma execução de ponta a ponta; seus critérios finais exigem que os sete algoritmos estejam disponíveis.

### US-13 — Executar o programa pelos argumentos exigidos

**Estado:** concluída. Evidência: `tests/test_cli.py` executa script e módulo sem `site-packages`, confere as sete políticas e um trace fora do repositório com três quantidades de frames (`python3 -m unittest discover -s tests -v`). A formatação do resumo e o comportamento de `--verbose` são US-14/US-15.

**Como** professor, **quero** executar o simulador por linha de comando com algoritmo, frames e trace informados, **para** avaliá-lo com arquivos próprios.

**Pré-requisitos:** US-02, US-04, US-06 a US-12 para aceite final.

**Passos:** (1) Criar `pager.py` e `paging_simulator/__main__.py` delegando ao mesmo `main`. (2) Processar `--algo`, `--frames`, `--trace`, `--verbose` com `argparse`. (3) Rodar o núcleo selecionado sobre o arquivo recebido.

**Critérios de aceite:** `python3 pager.py --algo lru --frames 3 --trace examples/silberschatz2001.trace` funciona após o clone sem instalação do pacote; `python3 -m paging_simulator` produz o mesmo resultado; cada um dos sete valores de `--algo` seleciona sua política; qualquer caminho de trace válido e `N >= 1` é aceito; importar ou executar a CLI não exige PySide6.

### US-14 — Imprimir resumo final completo

**Estado:** concluída. Evidência: `tests/test_cli.py` compara o resumo LRU oficial, distingue página zero de frame vazio, verifica trace vazio e comprova que a execução de resumo cria apenas o snapshot final (`python3 -m unittest discover -s tests -v`).

**Como** usuário da CLI, **quero** um resumo legível da execução, **para** comparar desempenho e residentes finais.

**Pré-requisitos:** US-05, US-13.

**Passos:** (1) Formatar `Summary` na apresentação. (2) Mostrar algoritmo, frames, referências, faltas, taxa, evicções e escritas. (3) Listar `frame_ids` e `page_ids` por índice físico.

**Critérios de aceite:** todas as métricas exigidas aparecem com rótulos claros; taxa usa duas casas decimais; em `page_ids`, frame vazio é `.` e página 0 é `0`; no exemplo LRU oficial com 3 frames, o resumo contém 20 referências, 12 faltas, `60.00%`, 9 evicções, 0 escritas e residentes finais por frame `1, 0, 7`; o resumo não depende de `--verbose` e sua execução não cria snapshots por passo.

### US-15 — Imprimir cada passo em modo verbose

**Estado:** concluída. Evidência: `tests/test_cli.py` compara os dez primeiros passos LRU com o PDF, confere 20 linhas de passo antes do mesmo resumo, `W`, frame vazio, evicção suja e ausência de saída parcial para trace inválido (`python3 -m unittest discover -s tests -v`).

**Como** usuário da CLI, **quero** ver frames e resultado após cada referência, **para** auditar como o algoritmo chegou ao resumo.

**Pré-requisitos:** US-13, US-14.

**Passos:** (1) Formatar cada `StepRecord` antes do resumo. (2) Identificar passo, página, frames e acerto/falta. (3) Informar vítima e escrita quando houver.

**Critérios de aceite:** há exatamente uma linha por referência válida, na ordem do trace; cada linha mostra todos os frames de `0` a `N-1`, com `.` para vazio; falta com evicção informa a página removida e se houve escrita em disco; os dez primeiros passos do LRU oficial com 3 frames concordam com o exemplo do PDF; sem `--verbose`, não aparecem linhas de passo.

### US-16 — Rejeitar entradas inválidas sem execução enganosa

**Estado:** concluída. Evidência: `tests/test_cli.py` verifica `--help`, código 2 e stdout vazio nas duas entradas para frames inválidos, algoritmo desconhecido, argumento ausente e arquivo inexistente; confere caminho e linha em trace malformado, ausência de verbose parcial e resumo zerado em trace vazio (`python3 -m unittest discover -s tests -v`).

**Como** usuário da CLI, **quero** mensagens claras para argumentos ou traces inválidos, **para** corrigir a entrada sem interpretar uma saída parcial como resultado.

**Pré-requisitos:** US-02, US-13.

**Passos:** (1) Validar algoritmo, `N` e caminho antes de simular. (2) Encaminhar erros do parser com arquivo e linha. (3) Definir saída de erro e código de término apropriados.

**Critérios de aceite:** `--frames 0`, valor não inteiro, algoritmo desconhecido, argumento obrigatório ausente, arquivo inexistente e linha malformada produzem mensagem de erro e código de saída diferente de zero; nenhuma dessas situações imprime resumo de execução; `--help` descreve os argumentos; trace vazio válido termina com resumo de zero referências e taxa `0.00%`.

## E5 — Navegação sobre a execução

Este épico depende dos registros do núcleo, mas não da CLI nem de Qt. Ele prepara o modo visual e mantém a lógica de voltar fora dos widgets.

### US-17 — Avançar com histórico incremental

**Estado:** concluída. Evidência: `tests/test_player.py` verifica posição zero, um passo por avanço, fim estável, metadados e snapshots imutáveis de Clock e NRU, sem Qt (`python3 -m unittest discover -s tests -v`).

**Como** usuário da visualização, **quero** avançar uma referência por vez, **para** estudar cada mudança de estado.

**Pré-requisitos:** US-04, US-05.

**Passos:** (1) Criar `Player` em `presentation/player.py`, sem importar Qt, com estado inicial na posição zero. (2) Pedir ao `Simulator` apenas o próximo passo ainda não calculado. (3) Guardar registros imutáveis e expor posição/total.

**Critérios de aceite:** um avanço corresponde a uma única referência válida; posição zero tem `N` frames vazios e contadores zerados; avançar no fim não altera o estado nem cria passo extra; o histórico de um passo preserva bits, página, frame, métricas e ponteiro da política; o `Player` não contém critérios de vítima.

### US-18 — Voltar, reiniciar e executar até o fim

**Estado:** concluída. Evidência: `tests/test_player.py` verifica limites, restauração de bits, métricas e ponteiro, reutilização de registros sem novas chamadas ao núcleo, execução somente dos passos ausentes, trace vazio, sete políticas e equivalência final com a CLI (`python3 -m unittest discover -s tests -v`).

**Como** usuário da visualização, **quero** rever passos e concluir rapidamente a execução, **para** comparar causas e resultado final.

**Pré-requisitos:** US-17.

**Passos:** (1) Mover o cursor para registros anteriores sem reexecutar o núcleo. (2) Reiniciar a posição visível para zero. (3) Calcular os passos ainda ausentes ao executar até o fim.

**Critérios de aceite:** voltar na posição zero não altera o estado; voltar restaura exatamente páginas, `R`, `M`, contagens, métricas e ponteiro exibidos naquele passo; avançar após voltar reutiliza o registro existente; reiniciar exibe o estado inicial; executar até o fim termina no último passo e produz o mesmo resumo da CLI para a mesma configuração.

## E6 — Interface visual

A GUI usa o mesmo parser e núcleo da CLI. Os componentes visuais podem ser desenvolvidos separadamente, mas a integração final exige US-17 e US-18.

### US-19 — Abrir a GUI e escolher a execução

**Estado:** concluída. Evidência: `tests/test_gui.py` com PySide6 6.12.0 verifica sete políticas, trace externo, frames 1 e 12, nova execução no passo zero e erro sem substituição da execução anterior. `python3 pager.py --gui` foi aberto e inspecionado em modo offscreen; os testes sem Qt permanecem executáveis.

**Como** usuário, **quero** selecionar trace, algoritmo e frames em uma janela, **para** visualizar qualquer cenário válido sem editar código.

**Pré-requisitos:** US-02, US-13, US-17.

**Passos:** (1) Adicionar `--gui` com import tardio de PySide6. (2) Criar formulário para arquivo, sete algoritmos e `N >= 1`. (3) Validar e iniciar um `Player` novo ao carregar cenário.

**Critérios de aceite:** `python3 pager.py --gui` abre a janela com PySide6 instalado; os controles aceitam qualquer trace válido e número de frames permitido; erro de caminho, formato ou `N` é mostrado sem iniciar execução parcial; trocar configuração cria simulação independente no passo zero; CLI continua funcionando em ambiente sem PySide6.

### US-20 — Desenhar todos os frames e seus metadados

**Estado:** concluída. Evidência: `tests/test_gui.py` com PySide6 6.12.0 verifica frames vazios, página zero, bits e metadados, acerto, entrada, vítima suja, reset NRU, rolagem de 40 frames em janela estreita e troca de configuração sem cartões antigos. Capturas offscreen foram inspecionadas nos estados inicial, de substituição e de janela estreita; `python3 -m unittest discover -s tests -v` também passa sem Qt, pulando os testes gráficos.

**Como** usuário da GUI, **quero** ver a memória física inteira por frame, **para** localizar páginas e acompanhar bits de controle.

**Pré-requisitos:** US-01, US-19.

**Passos:** (1) Construir widget que consome `FrameState`. (2) Mostrar índice, página ou vazio, `R` e `M`. (3) Destacar frame acessado/substituído, entrada e vítima.

**Critérios de aceite:** há exatamente `N` frames visíveis ou alcançáveis por rolagem; a ordem visual é `0` a `N-1`; página 0 não parece frame vazio; a renderização usa apenas o snapshot recebido e não recalcula decisões; quando um passo substitui página, entrada e vítima são identificáveis; janelas estreitas e valores maiores de `N` não escondem frames ou controles essenciais.

### US-21 — Exibir evento e métricas do passo

**Estado:** concluída. Evidência: `tests/test_gui.py` com PySide6 6.12.0 confere passo zero, `W`, acerto/falta, entrada, vítima suja, escrita, ponteiro Clock, limpeza NRU e métricas finais iguais à CLI. A captura offscreen do passo 5 em `escritas.trace` foi inspecionada; a suíte passou com e sem Qt.

**Como** usuário da GUI, **quero** saber o que ocorreu na referência atual, **para** relacionar o mapa de frames com acertos, faltas e custos.

**Pré-requisitos:** US-01, US-05, US-19.

**Passos:** (1) Apresentar número do passo, página e `R`/`W`. (2) Mostrar acerto/falta, vítima, escrita e ponteiro Clock quando aplicáveis. (3) Mostrar contadores e taxa acumulada.

**Critérios de aceite:** o passo zero mostra estado e métricas zerados; cada passo identifica se houve acerto ou falta; uma falta com evicção mostra página que entrou e saiu, e escrita quando a vítima era suja; o ponteiro é coerente com o snapshot do Clock; os números visuais coincidem com os registros do núcleo e com o resumo da CLI no fim.

### US-22 — Operar os controles de navegação

**Estado:** concluída. Evidência: `tests/test_gui.py` com PySide6 6.12.0 verifica avanço, volta, reinício, histórico reaproveitado, limites, trace vazio, execução até o fim e interrupção de trace longo entre lotes. Capturas offscreen confirmaram controles visíveis em largura estreita e mapa, evento e métricas coerentes após as ações; a suíte passou com e sem Qt.

**Como** usuário da GUI, **quero** avançar, voltar, reiniciar e executar tudo, **para** estudar ou completar a sequência no ritmo desejado.

**Pré-requisitos:** US-18, US-19, US-20, US-21.

**Passos:** (1) Conectar controles às operações de `Player`. (2) Atualizar mapa, evento e métricas a cada movimento. (3) Processar execução completa em lotes se necessário para manter a janela responsiva.

**Critérios de aceite:** cada avanço exibe uma referência; voltar e reiniciar restauram o estado mostrado sem recomputar políticas; executar até o fim para no último passo; comandos indisponíveis nos limites ficam desabilitados ou são inofensivos; após cada ação, mapa, passo e métricas representam o mesmo snapshot; a GUI permanece utilizável durante trace longo.

### US-23 — Verificar a GUI com configurações variadas

**Estado:** concluída. Evidência: `tests/test_gui.py` confere a versão instalada de PySide6, os controles, bits e escrita com `W`, rolagem de 40 frames e igualdade de estado final e métricas entre GUI e CLI em 28 combinações (sete políticas × três traces oficiais e um trace externo com `N = 1`). Inspeção offscreen confirmou as sete políticas em trace externo e em Belady com `N = 4`; o frame 39 ficou acessível por rolagem em janela estreita. A suíte passou com e sem PySide6; a instalação opcional está no README.

**Como** avaliador, **quero** que a visualização funcione com qualquer política, trace e `N` válido, **para** confiar que o bônus não depende dos exemplos fixos.

**Pré-requisitos:** US-19 a US-22, US-06 a US-12.

**Passos:** (1) Fixar em `requirements-gui.txt` a versão de PySide6 testada. (2) Criar testes focais dos controles e estados. (3) Conferir manualmente traces de leitura/escrita, sete políticas, `N = 1` e `N` maior que a largura da janela.

**Critérios de aceite:** cada política termina na GUI com o mesmo estado e métricas da CLI; um trace externo ao repositório funciona; bits e escrita aparecem corretamente com `W`; rolagem permite acessar todos os frames; a dependência gráfica é opcional para os testes do núcleo/CLI; a versão testada e o comando de instalação ficam documentados.

### US-28 — Melhorar a leitura e o uso da simulação visual

**Estado:** concluída. Evidência: `tests/test_gui.py` confere faixa compacta, contexto da sequência, métricas e layout após estreitar uma janela já aberta; os testes anteriores ainda verificam navegação, rolagem, trace externo, escrita e equivalência com a CLI nas sete políticas. A suíte completa passou com 94 testes em PySide6 6.12.0. Capturas offscreen em 1180 × 780 e 390 × 600 foram inspecionadas no passo de evicção suja.

**Como** estudante, **quero** uma interface escura e clara na hierarquia das informações, **para** identificar rapidamente a referência, o resultado e a mudança nos frames.

**Pré-requisitos:** US-19 a US-23.

**Passos:** (1) Aplicar a linguagem visual do segundo trabalho sem copiar sua organização de alocação contígua. (2) Separar configuração, progresso, métricas, memória e explicação do evento. (3) Mostrar todos os frames em uma faixa compacta e seus detalhes em cartões roláveis. (4) Adaptar a janela estreita e manter os controles acessíveis.

**Critérios de aceite:** a faixa e os cartões representam o mesmo `PlayerState`; acerto, carga e substituição têm destaques distintos; entrada, vítima e escrita em disco são legíveis no evento; a sequência próxima orienta o avanço; o layout não corta campos ou comandos em largura estreita; a CLI e as políticas permanecem equivalentes.

## E7 — Verificação experimental e entrega

Este épico fecha a rastreabilidade com o enunciado. Resultados experimentais só entram em `docs/implementation-decisions.md` após a execução do programa.

### US-24 — Reproduzir resultados oficiais e analisar Belady

**Estado:** concluída. Evidência: 28 execuções de `python3 pager.py` para os dois traces, sete políticas e 3/4 frames, registradas em `docs/implementation-decisions.md`; `tests/test_simulator.py` confere a matriz e os passos de falta que explicam a anomalia (`python3 -m unittest discover -s tests -v`).

**Como** professor, **quero** os resultados dos sete algoritmos nos traces Silberschatz e Belady com 3 e 4 frames, **para** conferir a correção e a anomalia de Belady.

**Pré-requisitos:** US-03, US-06 a US-15.

**Passos:** (1) Executar os 28 pares algoritmo/trace/frames. (2) Confrontar com todos os números fornecidos no PDF e investigar divergências por passo. (3) Registrar a tabela medida e explicar os aumentos de faltas ao usar 4 frames.

**Critérios de aceite:** Silberschatz apresenta, para 3/4 frames, FIFO `15/10`, LRU `12/8`, Ótimo `9/8`, Clock `14/9`, NRU `10/9`, LFU `13/9` e MFU `15/12`; Belady apresenta FIFO `9/10`, LRU `10/8` e Ótimo `7/6`; os valores de Clock, NRU, LFU e MFU em Belady são medidos e documentados, sem tratá-los como números fornecidos pelo professor; a análise identifica exatamente quais políticas aumentam faltas de 3 para 4 frames e justifica com suas regras; testes automatizados protegem os valores oficiais.

### US-25 — Conferir escritas e regras de borda

**Estado:** concluída. Evidência: sete execuções de `python3 pager.py` com `examples/escritas.trace` e 3 frames, com métricas em `docs/implementation-decisions.md`; `tests/test_simulator.py` e `tests/test_policies.py` cobrem escrita em acerto, página suja final, frame livre, `N = 1`, página 0, desempates, Clock, NRU e invariantes por passo (`python3 -m unittest discover -s tests -v`).

**Como** professor, **quero** evidência de que `R`, `M`, evicções e escritas são contabilizados corretamente, **para** confiar nas métricas além das cadeias só de leitura.

**Pré-requisitos:** US-03, US-05, US-06 a US-12.

**Passos:** (1) Executar `escritas.trace` com 3 frames em todas as políticas. (2) Comparar os quatro trios fornecidos pelo PDF. (3) Testar separadamente empate, frame livre, `N = 1`, página 0, reset do NRU, ponteiro Clock e página suja final.

**Critérios de aceite:** FIFO produz `6/3/3`, LRU `9/6/3`, Clock `8/5/3` e NRU `9/6/2` em faltas/evicções/escritas; resultados dos outros três algoritmos também são registrados como medidos; testes demonstram que `M` só gera escrita ao evictar e que acerto `W` preserva a residência; as invariantes do núcleo se mantêm nos casos de borda.

### US-26 — Analisar o efeito da localidade de referência

**Estado:** concluída. Evidência: `examples/localidade-alta.trace` e `examples/localidade-baixa.trace` controlam comprimento, páginas e frequências; 14 execuções da CLI com 3 frames estão registradas em `docs/implementation-decisions.md`; `tests/test_locality.py` confere os dados e as faltas medidas (`python3 -m unittest discover -s tests -v`).

**Como** estudante de Sistemas Operacionais, **quero** comparar cadeias com graus diferentes de localidade, **para** explicar como o padrão de acesso altera a taxa de faltas.

**Pré-requisitos:** US-06 a US-14.

**Passos:** (1) Criar dois traces reproduzíveis com o mesmo comprimento e o mesmo conjunto e frequência de páginas: um agrupa repetições e o outro intercala páginas. (2) Executar as sete políticas com o mesmo número de frames em ambos. (3) Registrar taxas, interpretar as diferenças e relacioná-las às regras das políticas.

**Critérios de aceite:** os dois traces e seus comandos ficam disponíveis para reprodução; a comparação controla número de referências, conjunto de páginas, frequência de cada página e número de frames, variando a ordem dos acessos; os resultados medidos dos sete algoritmos aparecem em `docs/implementation-decisions.md`; a análise demonstra o efeito da localidade em pelo menos uma política e explica resultados que não seguirem a mesma tendência, sem atribuir causalidade apenas ao número de frames.

### US-27 — Entregar código comentado e documentação executável

**Estado:** concluída. Evidência: README, arquitetura, decisões, backlog e `AGENTS.md` revisados; APIs públicas auditadas quanto a docstrings; CLI e testes executados em clone independente sem instalação do pacote ou `PYTHONPATH`; suíte completa com Python 3.12.3 e PySide6 6.12.0 passou com 93 testes; GUI inspecionada em modo offscreen nos estados inicial, intermediário com escrita e final, além de volta e reinício; `.gitignore` e ausência de alterações em `context/` conferidos.

**Como** professor ou colega, **quero** executar e entender o projeto a partir do repositório, **para** avaliar as decisões e reproduzir os experimentos.

**Pré-requisitos:** US-13 a US-26.

**Passos:** (1) Atualizar `README.md`, arquitetura, decisões e este backlog para refletir o código entregue. (2) Comentar contratos públicos, invariantes e escolhas não óbvias. (3) Executar testes e comandos de CLI/GUI documentados em ambiente limpo.

**Critérios de aceite:** README contém Python necessário, instalação opcional de PySide6, formato `.trace`, exemplos de CLI/GUI e comando de testes; `docs/implementation-decisions.md` descreve classes, estruturas, estratégias e **resultados medidos** dos experimentos, inclusive Belady; APIs públicas têm docstrings e comentários internos explicam invariantes, Clock, NRU, Ótimo e snapshots sem repetir linhas de código, conforme o requisito de código comentado do professor; `python3 pager.py` funciona após clone sem `PYTHONPATH`; testes passam, GUI é conferida manualmente, arquivos de `context/` permanecem intactos e `.gitignore` exclui apenas artefatos locais.

## Matriz de cobertura do enunciado

| Requisito ou decisão de escopo | Histórias que entregam e verificam |
| --- | --- |
| Arquivo `.trace`, leitura padrão, `R`/`W`, comentários, entrada variável | US-02, US-03, US-13, US-16 |
| Sete algoritmos e desempate por carga antiga | US-06 a US-12, US-24 |
| Menor frame livre, evicção no frame da vítima e residentes por índice | US-04, US-06, US-14, US-20 |
| Bits `R`/`M`, reset NRU, ponteiro Clock, contagem LFU/MFU | US-04, US-09 a US-12, US-25 |
| Faltas, taxa, evicções e escritas em disco | US-05, US-14, US-21, US-25 |
| CLI obrigatória e verbose por referência | US-13 a US-16 |
| Traces oficiais, resultados 3/4 frames e anomalia de Belady | US-03, US-24 |
| Trace de escritas e resultados do enunciado | US-03, US-05, US-25 |
| Efeito da localidade de referência | US-26 |
| Visualização de todos os frames, acerto/falta, entrada/vítima e navegação | US-17 a US-23 |
| GUI para qualquer algoritmo, número de frames e trace informado | US-19, US-23 |
| Código comentado, documento de decisões, instruções de execução | US-27 |

## Dependências e paralelismo

```text
US-01 ──► US-02 ──► US-03
   └────► US-04 ──► US-05 ──► US-06
                 ├────────► US-07 ... US-12   (políticas independentes)
                 └────────► US-17 ──► US-18   (Player)
US-02 + políticas ─────────► US-13 ... US-16   (CLI)
US-02 + Player + entrada ──► US-19 ... US-23   (GUI)
Traces + políticas + CLI ──► US-24, US-25 e US-26 ──► US-27
```

A matriz resume a sequência, enquanto os pré-requisitos de cada história definem a dependência exata. A entrega final exige **todas** as histórias, inclusive as da interface visual escolhida para este projeto.
