# Instruções de desenvolvimento deste repositório

Estado atual: **US-01 a US-23 implementadas**. Contratos, leitor, traces oficiais, transições, métricas, as sete políticas, a CLI, o `Player` e a GUI com navegação completa já existem; a seleção está em `paging_simulator/core/policies.py`. A GUI foi verificada com configurações variadas; os experimentos e a revisão de entrega continuam planejados. O trabalho é o simulador de substituição de páginas da disciplina de Sistemas Operacionais do professor Fernando Trinta, em Python, com CLI obrigatória e interface visual incluída por decisão do projeto.

## Fontes e escopo

Antes de implementar, leia `README.md`, `context/CONTEXT.md`, `context/description/descfinal2.pdf`, `docs/architecture.md`, `docs/implementation-decisions.md` e `docs/user-stories.md`. Consulte `context/slides/` para fundamentos. Use esta precedência:

1. O enunciado em `context/description/descfinal2.pdf` é o contrato funcional, inclusive seus exemplos e critérios de desempate.
2. Slides e bibliografia indicada em `context/CONTEXT.md` ajudam a entender conceitos não detalhados no enunciado; não substituem uma regra específica dele.
3. `docs/architecture.md` e `docs/implementation-decisions.md` registram decisões locais compatíveis com o enunciado; ambos distinguem planejamento de comportamento implementado. `docs/user-stories.md` organiza a implementação e seus critérios de aceite.
4. Para lacunas restantes, escolha a solução mais simples que preserve o contrato e registre a justificativa. Não atribua a fontes uma regra que não foi verificada.

Não altere arquivos em `context/`; são as fontes do trabalho. Não amplie a simulação para TLB, tradução de endereços, processos reais, paginação sob demanda completa, E/S real, memória contígua ou persistência. A GUI serve para visualizar **a mesma** simulação exigida na CLI.

## Requisitos que não podem se perder

- A CLI aceita `--algo` (`fifo`, `lru`, `opt`, `clock`, `nru`, `lfu`, `mfu`), `--frames` inteiro `>= 1`, `--trace` com caminho informado pelo usuário e `--verbose` opcional. Nenhum trace ou tamanho de memória pode estar fixo no código.
- O trace tem uma referência por linha: página e `R`/`W` opcional; ausência da letra é leitura. Aceite `r`/`w`, tabs, CRLF, BOM UTF-8 inicial, acesso junto ao número e comentários `#` após a referência; preserve a semântica de uma única referência por linha. Falhas de leitura ou formato devem informar arquivo e linha, sem execução parcial.
- Uma falta usa o menor frame livre. Só substitui página quando todos estão ocupados; ao substituir, reutiliza o frame da vítima. Resumo e verbose mostram frames em ordem física.
- Em empate entre vítimas de mesmo critério, vence a página com carga mais antiga. O Clock segue a varredura circular com ponteiro iniciando em 0 e movendo-se apenas em evicções; `R = 1` é zerado durante a busca e a nova página ocupa o primeiro frame encontrado com `R = 0`.
- NRU usa classe `2·R + M` e zera `R` de todos os residentes **após** cada quarta referência. LFU/MFU contam acessos desde a carga, incluindo a referência que carregou a página, e descartam a contagem após evicção. Ótimo olha o futuro completo do trace.
- `W` marca a página como modificada. Uma evicção de página modificada conta uma escrita em disco; uma página modificada que continua residente no fim não conta.
- No resumo, `page_ids` usa `.` para frame vazio, distinguindo-o da página `0`. Argumentos inválidos (`--frames 0`, algoritmo desconhecido, arquivo inexistente ou trace malformado) terminam com mensagem e código diferente de zero, sem resumo parcial.
- O modo visual permite escolher trace, algoritmo e frames, mostra todos os frames e o resultado de cada referência, distingue acerto/falta e página que entra/sai, e oferece avançar, voltar, executar até o fim e reiniciar. CLI e GUI compartilham leitor e núcleo; a GUI não reimplementa decisões.
- Confira os valores de referência de `docs/architecture.md` e o enunciado. O documento de decisões deve conter resultados dos sete algoritmos nos traces Silberschatz e Belady, com 3 e 4 frames, além da análise da anomalia.
- Documente também um experimento reproduzível sobre localidade de referência, comparando traces de mesmo comprimento e frequência de páginas, conforme US-26.

## Organização e Python

Siga os limites de `docs/architecture.md`: núcleo (`core/`) para estado e políticas; `paging_simulator/trace.py` como leitor compartilhado; `presentation/` para CLI, GUI e `Player` sem Qt. Não crie uma camada `application/` sem lógica própria. O núcleo não lê arquivos, não imprime e não importa PySide6. A CLI deve rodar sem instalar a GUI.

Use Python 3.10+ e biblioteca padrão no núcleo e na CLI. Prefira `dataclass` para registros de dados, `Enum` para opções fechadas, `pathlib` para caminhos, `argparse` para a CLI, `unittest` para verificação e Qt Widgets para a janela. Dados mostrados pela GUI devem ser snapshots imutáveis; mantenha um único estado mutável de simulação. Gere snapshots por passo para verbose e GUI, dispensando-os na CLI de resumo. Verifique invariantes completas em testes ou diagnóstico, sem varredura `O(N)` adicional em cada referência da execução normal. Funções de seleção são suficientes para as sete políticas; só adicione abstrações quando simplificarem uma necessidade concreta.

`python3 pager.py ...` deve funcionar após clonar o repositório, sem `PYTHONPATH` e sem instalação do pacote. `requirements-gui.txt` deve registrar a versão de PySide6 realmente testada quando a GUI for implementada; importe Qt somente no modo visual. Não introduza banco de dados, servidor web ou contêiner de injeção de dependências para este escopo.

## Código, documentação e verificação

O enunciado exige código devidamente comentado para análise do professor. Escreva docstrings em APIs públicas e comentários internos para invariantes, desempates e transições menos óbvias. Evite comentários que só repetem a linha seguinte. Em especial, explique a varredura do Clock, o instante da limpeza do NRU, a consulta de futuro do Ótimo e o reaproveitamento de snapshots no visualizador.

Escreva documentação e comentários em português claro, com nomes de símbolos Python convencionais. Não use linguagem promocional, menções a IA ou exemplos que não possam ser executados. Antes de marcar uma funcionalidade pronta, teste o comportamento observável, os casos de borda relevantes e os exemplos oficiais; confira a GUI manualmente quando ela mudar. Não declare resultados experimentais no documento de decisões antes de executá-los.

Use `docs/user-stories.md` como backlog: confira pré-requisitos, critérios de aceite e cobertura antes de marcar uma história concluída. Ao concluir uma funcionalidade, atualize os documentos afetados: `README.md` para uso, `docs/architecture.md` para a estrutura real, `docs/implementation-decisions.md` para escolhas e resultados, `docs/user-stories.md` para estado/evidência da história e este `AGENTS.md` se alguma regra mudar. Diferencie explicitamente o que ainda é planejamento do que já funciona. Não altere `context/`.

Verifique o `.gitignore` antes de adicionar arquivos. Preserve código, testes, traces de exemplo, documentação e PDFs de contexto; exclua caches, ambientes virtuais, saídas de build, logs, arquivos temporários e configurações pessoais. Se uma instrução deste arquivo conflitar com o enunciado, corrija-a e siga o enunciado.
