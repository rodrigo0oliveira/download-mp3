"""Validação do link e leitura do que ele contém, sem baixar nada."""

from __future__ import annotations

from urllib.parse import urlparse

import yt_dlp
from yt_dlp.utils import DownloadError

from conversor.download.acesso_youtube import montar_opcoes_de_acesso
from conversor.download.erros_ytdlp import eh_erro_de_rede, eh_link_inexistente, traduzir_erro
from conversor.download.modelos import ErroAmigavel, Faixa

DOMINIOS_YOUTUBE = ("youtube.com", "youtu.be", "youtube-nocookie.com")
TITULOS_INDISPONIVEIS = ("[private video]", "[deleted video]", "[unavailable video]")


class LoggerSilencioso:
    """Guarda o último erro do yt-dlp em vez de imprimir as mensagens."""

    def __init__(self) -> None:
        self.ultimo_erro = ""

    def debug(self, msg: str) -> None:
        pass

    def info(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        self.ultimo_erro = msg


def validar_url(url: str) -> None:
    partes = urlparse(url.strip())
    if partes.scheme not in ("http", "https") or not _eh_dominio_youtube(partes.hostname):
        raise ErroAmigavel(
            f"URL inválida: {url!r}\n"
            "Informe um link do YouTube, por exemplo:\n"
            "  https://www.youtube.com/playlist?list=...\n"
            "  https://www.youtube.com/watch?v=..."
        )


def extrair_info(url: str) -> dict:
    logger = LoggerSilencioso()
    opcoes = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "logger": logger,
        **montar_opcoes_de_acesso(),
    }
    try:
        with yt_dlp.YoutubeDL(opcoes) as ydl:
            return ydl.extract_info(url, download=False)
    except DownloadError as erro:
        raise _erro_de_leitura(url, logger.ultimo_erro or str(erro)) from None


def eh_playlist(info: dict) -> bool:
    return info.get("_type") == "playlist"


def listar_faixas(info: dict) -> list[Faixa]:
    if not eh_playlist(info):
        return [_criar_faixa(info, 1)]
    entradas = [entrada for entrada in (info.get("entries") or []) if entrada]
    return [_criar_faixa(entrada, numero) for numero, entrada in enumerate(entradas, start=1)]


def tem_titulo_de_indisponivel(titulo: str) -> bool:
    """Playlists listam vídeos privados ou removidos com títulos como '[Private video]'."""
    return titulo.strip().lower() in TITULOS_INDISPONIVEIS


def _eh_dominio_youtube(host: str | None) -> bool:
    host = (host or "").lower()
    return any(
        host == dominio or host.endswith(f".{dominio}") for dominio in DOMINIOS_YOUTUBE
    )


def _erro_de_leitura(url: str, mensagem: str) -> ErroAmigavel:
    if eh_link_inexistente(mensagem):
        return ErroAmigavel("Vídeo ou playlist não encontrado. Confira se o link está completo.")
    if eh_erro_de_rede(mensagem):
        return ErroAmigavel(
            "Não foi possível acessar o YouTube. Verifique sua conexão "
            "com a internet e tente novamente."
        )
    if "unsupported url" in mensagem.lower():
        return ErroAmigavel(f"URL não reconhecida pelo YouTube: {url}")
    return ErroAmigavel(f"Não foi possível ler a URL: {traduzir_erro(mensagem)}")


def _criar_faixa(entrada: dict, numero: int) -> Faixa:
    video_id = entrada.get("id") or ""
    extrator = entrada.get("ie_key") or entrada.get("extractor_key") or "Youtube"
    return Faixa(
        numero=numero,
        id=video_id,
        url=entrada.get("webpage_url") or entrada.get("url") or video_id,
        titulo=entrada.get("title") or video_id,
        extrator=extrator.lower(),
    )
