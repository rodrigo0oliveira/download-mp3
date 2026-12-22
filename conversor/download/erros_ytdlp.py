"""Interpretação das mensagens de erro do yt-dlp."""

from __future__ import annotations

import re

SINAIS_INDISPONIVEL = (
    "private video", "video unavailable", "this video is unavailable",
    "has been removed", "members-only", "join this channel",
    "sign in to confirm your age", "not available in your country",
    "copyright", "account associated with this video has been terminated",
    "premieres in", "this live event will begin",
)

SINAIS_REDE = (
    "unable to download", "urlopen error", "timed out", "connection",
    "name or service not known", "temporary failure in name resolution",
    "getaddrinfo failed", "network is unreachable", "http error 5",
)

# O YouTube responde assim a links cortados ou de playlists que não existem.
SINAIS_LINK_INEXISTENTE = ("http error 400", "http error 404")

# A ordem importa: os motivos específicos vêm antes dos genéricos.
MOTIVOS = (
    (("not a bot",), "o YouTube bloqueou o servidor (configure ou renove o YOUTUBE_COOKIES)"),
    (("private video",), "vídeo privado"),
    (("sign in to confirm your age",), "restrito por idade (exige login)"),
    (("members-only", "join this channel"), "exclusivo para membros do canal"),
    (("not available in your country",), "bloqueado no seu país"),
    (SINAIS_INDISPONIVEL, "vídeo indisponível ou removido"),
    (SINAIS_REDE, "erro de rede (verifique sua conexão)"),
    (("ffmpeg", "ffprobe"), "falha na conversão com FFmpeg"),
)

PREFIXO_TECNICO = re.compile(r"^(ERROR:\s*)?(\[[^\]]+\]\s*)?([\w-]+:\s*)?")
LIMITE_MENSAGEM = 200


def eh_video_indisponivel(mensagem: str) -> bool:
    return _contem_algum(mensagem, SINAIS_INDISPONIVEL)


def eh_link_inexistente(mensagem: str) -> bool:
    return _contem_algum(mensagem, SINAIS_LINK_INEXISTENTE)


def eh_erro_de_rede(mensagem: str) -> bool:
    return _contem_algum(mensagem, SINAIS_REDE)


def traduzir_erro(mensagem: str) -> str:
    for sinais, motivo in MOTIVOS:
        if _contem_algum(mensagem, sinais):
            return motivo
    return PREFIXO_TECNICO.sub("", mensagem.strip())[:LIMITE_MENSAGEM]


def _contem_algum(mensagem: str, sinais: tuple[str, ...]) -> bool:
    texto = mensagem.lower()
    return any(sinal in texto for sinal in sinais)
