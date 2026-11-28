# Simulador de substituição de páginas

Projeto da atividade prática de Paginação da disciplina de Sistemas Operacionais. O enunciado está em `context/description/descfinal2.pdf`.

## Estado

US-01 concluída: os contratos de referência, frame, passo e resumo e os sete nomes de algoritmo estão definidos em `paging_simulator/core/models.py`. A leitura de `.trace`, a simulação, a CLI e a interface visual ainda serão implementadas nas histórias seguintes. A arquitetura e o backlog estão em `docs/`.

## Verificação atual

Requer Python 3.10 ou superior. Os testes disponíveis usam somente a biblioteca padrão:

```bash
python3 -m unittest discover -s tests -v
```

As instruções de execução da CLI e da GUI serão acrescentadas quando esses modos existirem.
