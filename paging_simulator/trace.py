"""Leitura e validação dos arquivos de referências usados pelas interfaces."""

from __future__ import annotations

import re
from pathlib import Path

from paging_simulator.core.models import AccessType, Reference


_REFERENCE_PATTERN = re.compile(r"([0-9]+)\s*([RrWw])?")


class TraceError(ValueError):
    """Erro de leitura ou de formato de um arquivo de referências."""


def read_trace(path: str | Path) -> tuple[Reference, ...]:
    """Lê um `.trace` inteiro e devolve referências na ordem do arquivo.

    Aceita BOM UTF-8 inicial, LF/CRLF, espaços, tabs, letras R/W em qualquer
    caixa e comentários iniciados por `#`. Cada linha útil deve conter uma
    única página decimal não negativa e, opcionalmente, o tipo de acesso.
    Nenhuma referência é devolvida se qualquer linha for inválida.
    """

    trace_path = Path(path)
    try:
        # utf-8-sig remove somente o BOM inicial; a leitura normaliza CRLF.
        content = trace_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise TraceError(f"{trace_path}: não foi possível ler o trace: {exc}") from exc

    references: list[Reference] = []
    for line_number, line in enumerate(content.splitlines(), start=1):
        # O comentário termina a linha, inclusive quando vem após a referência.
        value = line.split("#", maxsplit=1)[0].strip()
        if not value:
            continue

        match = _REFERENCE_PATTERN.fullmatch(value)
        if match is None:
            raise TraceError(
                f"{trace_path}:{line_number}: referência inválida {value!r}; "
                "use página decimal não negativa e R/W opcional"
            )

        access_token = match.group(2)
        access = AccessType(access_token.upper()) if access_token else AccessType.READ
        references.append(
            Reference(
                page_id=int(match.group(1)),
                access=access,
                line_number=line_number,
            )
        )

    return tuple(references)
