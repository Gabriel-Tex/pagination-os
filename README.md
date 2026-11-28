# Simulador de substituição de páginas

Projeto da atividade prática de Paginação da disciplina de Sistemas Operacionais. O enunciado está em `context/description/descfinal2.pdf`.

## Estado

US-01 a US-05 concluídas: os contratos, o leitor, os três traces oficiais e o núcleo com acertos, faltas, evicções e escritas estão implementados. FIFO é a única política disponível nesta etapa; sua separação para `policies.py` será concluída na US-06. CLI e interface visual ainda serão implementadas. A arquitetura e o backlog estão em `docs/`.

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

## Verificação atual

Requer Python 3.10 ou superior. Os testes disponíveis usam somente a biblioteca padrão:

```bash
python3 -m unittest discover -s tests -v
```

As instruções de execução da CLI e da GUI serão acrescentadas quando esses modos existirem.
