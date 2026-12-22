"""Acesso ao YouTube a partir de servidores, onde ele costuma exigir login."""

from __future__ import annotations

import base64
import binascii
import io
import os

from conversor.download.modelos import ErroAmigavel

VARIAVEL_COOKIES = "YOUTUBE_COOKIES"

# Quando o YouTube exige login nos clientes padrão, os outros dois ainda costumam
# entregar o vídeo, com áudio de qualidade menor.
CLIENTES = ("default", "web_embedded", "mweb")


def montar_opcoes_de_acesso() -> dict:
    """Opções do yt-dlp comuns à leitura do link e ao download."""
    opcoes = {"extractor_args": {"youtube": {"player_client": list(CLIENTES)}}}
    cookies = _ler_cookies()
    if cookies:
        # Em memória e um por chamada: o yt-dlp regrava os cookies no fim, e dois downloads
        # simultâneos estragariam um arquivo compartilhado.
        opcoes["cookiefile"] = io.StringIO(cookies)
    return opcoes


def _ler_cookies() -> str:
    """Aceita o cookies.txt como texto ou em base64, que cabe em uma linha só."""
    valor = os.environ.get(VARIAVEL_COOKIES, "").strip()
    if not valor or "\t" in valor:
        return valor
    try:
        texto = base64.b64decode("".join(valor.split()), validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        texto = ""
    if "\t" not in texto:
        raise ErroAmigavel(f"A variável {VARIAVEL_COOKIES} não contém um cookies.txt válido.")
    return texto
