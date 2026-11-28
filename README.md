# Simulador de substituição de páginas

Projeto da atividade prática de Paginação da disciplina de Sistemas Operacionais. O enunciado está em `context/description/descfinal2.pdf`.

## Estado

US-01 e US-02 concluídas: os contratos estão em `paging_simulator/core/models.py` e o leitor de arquivos está em `paging_simulator/trace.py`. A simulação, a CLI e a interface visual ainda serão implementadas nas histórias seguintes. A arquitetura e o backlog estão em `docs/`.

O leitor aceita uma página decimal não negativa por linha e `R` ou `W` opcional (leitura é o padrão). Aceita letras minúsculas, espaços, tabs, CRLF, BOM UTF-8 no início, acesso junto ao número e comentários `#`. O arquivo inteiro é validado antes de retornar referências. Erros indicam caminho e, para formato inválido, número da linha.

## Verificação atual

Requer Python 3.10 ou superior. Os testes disponíveis usam somente a biblioteca padrão:

```bash
python3 -m unittest discover -s tests -v
```

As instruções de execução da CLI e da GUI serão acrescentadas quando esses modos existirem.
