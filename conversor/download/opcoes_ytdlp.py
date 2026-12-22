"""Configuração do yt-dlp para baixar uma faixa e convertê-la em MP3."""

from __future__ import annotations

import re

from yt_dlp.postprocessor.common import PostProcessor

from conversor.download.acesso_youtube import montar_opcoes_de_acesso
from conversor.download.modelos import Notificador
from conversor.download.youtube import LoggerSilencioso

BYTES_POR_MB = 1_048_576

# Sem áudio separado, é preciso baixar o vídeo junto: em 480p o áudio é igual ao do 1080p
# e o arquivo é bem menor. Em 360p a qualidade do áudio já cai.
FORMATO = "bestaudio/best[height<=480]/best"


class MetadadosPP(PostProcessor):
    """Preenche artista, álbum e número antes que o FFmpegMetadata grave as tags."""

    def __init__(self, album: str | None, numero: int | None) -> None:
        super().__init__()
        self.album = album
        self.numero = numero

    def run(self, info: dict):
        artista = (info.get("artist") or info.get("creator")
                   or info.get("channel") or info.get("uploader") or "")
        # Canais automáticos do YouTube Music terminam com " - Topic".
        info["artist"] = re.sub(r"\s*-\s*Topic$", "", artista)
        if self.album:
            info["album"] = self.album
        if self.numero:
            info["track_number"] = self.numero
        return [], info


def montar_opcoes(modelo_saida: str, historico: str, qualidade: int,
                  notificador: Notificador, logger: LoggerSilencioso) -> dict:
    return {
        "format": FORMATO,
        "outtmpl": {"default": modelo_saida},
        "download_archive": historico,
        "writethumbnail": True,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "logger": logger,
        "retries": 5,
        "fragment_retries": 5,
        "progress_hooks": [_criar_gancho_progresso(notificador)],
        "postprocessor_hooks": [_criar_gancho_conversao(notificador)],
        "postprocessors": _montar_pos_processadores(qualidade),
        **montar_opcoes_de_acesso(),
    }


def _montar_pos_processadores(qualidade: int) -> list[dict]:
    return [
        # A capa costuma vir em .webp, que não é aceito dentro do MP3.
        {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"},
        {"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
         "preferredquality": str(qualidade)},
        {"key": "FFmpegMetadata", "add_metadata": True},
        # Com False, o .jpg avulso é apagado depois de embutido.
        {"key": "EmbedThumbnail", "already_have_thumbnail": False},
    ]


def _criar_gancho_progresso(notificador: Notificador):
    def gancho(evento: dict) -> None:
        if evento.get("status") != "downloading":
            return
        total = evento.get("total_bytes") or evento.get("total_bytes_estimate")
        baixado = evento.get("downloaded_bytes") or 0
        porcentagem = (baixado / total * 100) if total else None
        notificador.progresso(porcentagem, baixado / BYTES_POR_MB)

    return gancho


def _criar_gancho_conversao(notificador: Notificador):
    def gancho(evento: dict) -> None:
        if evento.get("status") == "started" and evento.get("postprocessor") == "ExtractAudio":
            notificador.convertendo()

    return gancho
