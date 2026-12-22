from __future__ import annotations

import re
import unicodedata

NOMES_RESERVADOS_WINDOWS = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def limpar_nome(nome: str, limite: int = 150) -> str:
    """Deixa o texto seguro como nome de arquivo no Windows, macOS e Linux."""
    nome = unicodedata.normalize("NFC", nome or "")
    nome = _trocar_separadores(nome)
    nome = _remover_caracteres_proibidos(nome)
    nome = _juntar_repeticoes(nome)
    # O Windows não aceita nome terminando em ponto ou espaço.
    nome = nome[:limite].rstrip(". ")
    if nome.split(".")[0].upper() in NOMES_RESERVADOS_WINDOWS:
        nome = f"_{nome}"
    return nome or "sem_titulo"


def _trocar_separadores(nome: str) -> str:
    nome = re.sub(r"\s*:\s+", " - ", nome)
    nome = re.sub(r"\s+[/\\|]\s+", " - ", nome)
    nome = re.sub(r"[:/\\|]", "-", nome)
    return nome.replace('"', "'")


def _remover_caracteres_proibidos(nome: str) -> str:
    return re.sub(r"[<>?*\x00-\x1f\x7f]", "", nome)


def _juntar_repeticoes(nome: str) -> str:
    nome = re.sub(r"\s+", " ", nome)
    return re.sub(r"( - )+", " - ", nome).strip(" -")
