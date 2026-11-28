# Simulador de substituição de páginas

Projeto da atividade prática de Paginação da disciplina de Sistemas Operacionais. O enunciado está em `context/description/descfinal2.pdf`.

## Estado

US-01 a US-11 concluídas: os contratos, o leitor, os três traces oficiais, o núcleo e as políticas FIFO, LRU, Ótimo, Clock, NRU e LFU estão implementados. MFU, CLI e interface visual ainda serão implementados. A arquitetura e o backlog estão em `docs/`.

O leitor aceita uma página decimal não negativa por linha e `R` ou `W` opcional (leitura é o padrão). Aceita letras minúsculas, espaços, tabs, CRLF, BOM UTF-8 no início, acesso junto ao número e comentários `#`. O arquivo inteiro é validado antes de retornar referências. Erros indicam caminho e, para formato inválido, número da linha.

Os exemplos `examples/silberschatz2001.trace`, `examples/belady.trace` e `examples/escritas.trace` reproduzem as três cadeias do enunciado. Antes da CLI existir, o leitor pode ser conferido diretamente:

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

LFU também está disponível via `algorithm=Algorithm.LFU`. Seu contador começa em 1 a cada carga, cresce nos acertos e é descartado na evicção.

## Verificação atual

Requer Python 3.10 ou superior. Os testes disponíveis usam somente a biblioteca padrão:

```bash
python3 -m unittest discover -s tests -v
```

As instruções de execução da CLI e da GUI serão acrescentadas quando esses modos existirem.
