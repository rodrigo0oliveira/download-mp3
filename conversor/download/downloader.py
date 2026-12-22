from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yt_dlp
from yt_dlp.utils import DownloadError

from conversor.download.erros_ytdlp import eh_video_indisponivel, traduzir_erro
from conversor.download.ffmpeg import exigir_ffmpeg
from conversor.download.modelos import (
    PASTA_PADRAO,
    QUALIDADE_PADRAO,
    QUALIDADES_KBPS,
    ErroAmigavel,
    Faixa,
    Notificador,
    Resumo,
)
from conversor.download.nomes import limpar_nome
from conversor.download.opcoes_ytdlp import MetadadosPP, montar_opcoes
from conversor.download.youtube import (
    LoggerSilencioso,
    eh_playlist,
    extrair_info,
    listar_faixas,
    tem_titulo_de_indisponivel,
    validar_url,
)

NOME_HISTORICO = ".historico.txt"


@dataclass
class Configuracao:
    """Opções comuns a todas as faixas. O álbum é None em vídeo avulso."""

    pasta: Path
    qualidade: int
    numerar: bool
    album: str | None
    total_faixas: int

    @property
    def historico(self) -> Path:
        return self.pasta / NOME_HISTORICO


def baixar(url: str, saida: str | Path = PASTA_PADRAO, qualidade: int = QUALIDADE_PADRAO,
           numerar: bool = True, notificador: Notificador | None = None) -> Resumo:
    """
    Baixa uma playlist ou um vídeo do YouTube e converte para MP3.

    - Playlist:      <saida>/<nome da playlist>/<NN> - <título>.mp3
    - Vídeo avulso:  <saida>/<título>.mp3

    Lança ErroAmigavel para problemas que impedem começar (URL, rede, FFmpeg).
    Problemas em uma faixa não interrompem as demais e aparecem no Resumo.
    """
    notificador = notificador or Notificador()
    if qualidade not in QUALIDADES_KBPS:
        raise ErroAmigavel(f"Qualidade inválida: {qualidade}. Use uma de {QUALIDADES_KBPS}.")
    exigir_ffmpeg()
    validar_url(url)

    notificador.mensagem("Lendo informações do link...")
    info = extrair_info(url.strip())
    faixas = listar_faixas(info)
    album = _nome_do_album(info)
    pasta = _criar_pasta(Path(saida), album)

    if album:
        notificador.mensagem(f"Playlist: {album} ({len(faixas)} vídeos)")
    notificador.mensagem(f"Salvando em: {pasta.resolve()}")

    config = Configuracao(
        pasta=pasta,
        qualidade=qualidade,
        numerar=numerar and album is not None,
        album=album,
        total_faixas=len(faixas),
    )
    return _baixar_faixas(faixas, config, notificador)


def _nome_do_album(info: dict) -> str | None:
    if not eh_playlist(info):
        return None
    return info.get("title") or info.get("id") or "Playlist"


def _criar_pasta(saida: Path, album: str | None) -> Path:
    pasta = saida / limpar_nome(album) if album else saida
    try:
        pasta.mkdir(parents=True, exist_ok=True)
    except OSError as erro:
        raise ErroAmigavel(f"Não foi possível criar a pasta {pasta}: {erro.strerror}") from None
    return pasta


def _baixar_faixas(faixas: list[Faixa], config: Configuracao,
                   notificador: Notificador) -> Resumo:
    resumo = Resumo(destino=config.pasta)
    ja_baixados = _ler_historico(config.historico)
    for faixa in faixas:
        notificador.inicio_faixa(faixa.numero, config.total_faixas, faixa.titulo)
        motivo_para_pular = _motivo_para_pular(faixa, ja_baixados)
        if motivo_para_pular:
            status, motivo = "pulado", motivo_para_pular
        else:
            status, motivo = _baixar_faixa(faixa, config, notificador)
        _registrar(resumo, faixa, status, motivo)
        notificador.fim_faixa(status, motivo)
    return resumo


def _ler_historico(caminho: Path) -> set[str]:
    if not caminho.exists():
        return set()
    linhas = caminho.read_text(encoding="utf-8", errors="ignore").splitlines()
    return {linha.strip() for linha in linhas if linha.strip()}


def _motivo_para_pular(faixa: Faixa, ja_baixados: set[str]) -> str | None:
    if faixa.chave_historico in ja_baixados:
        return "já baixado antes"
    if tem_titulo_de_indisponivel(faixa.titulo):
        return "vídeo privado ou removido"
    return None


def _baixar_faixa(faixa: Faixa, config: Configuracao,
                  notificador: Notificador) -> tuple[str, str]:
    """Baixa e converte a faixa. Devolve (status, motivo)."""
    logger = LoggerSilencioso()
    opcoes = montar_opcoes(_modelo_saida(faixa, config), str(config.historico),
                           config.qualidade, notificador, logger)
    metadados = MetadadosPP(config.album, faixa.numero if config.album else None)
    try:
        with yt_dlp.YoutubeDL(opcoes) as ydl:
            ydl.add_post_processor(metadados, when="pre_process")
            ydl.download([faixa.url])
    except DownloadError as erro:
        mensagem = logger.ultimo_erro or str(erro)
        status = "pulado" if eh_video_indisponivel(mensagem) else "falha"
        return status, traduzir_erro(mensagem)
    except Exception as erro:  # uma faixa com problema não deve parar a playlist
        return "falha", f"erro inesperado: {erro}"
    return "ok", ""


def _modelo_saida(faixa: Faixa, config: Configuracao) -> str:
    nome = limpar_nome(faixa.titulo)
    if config.numerar:
        largura = max(2, len(str(config.total_faixas)))
        nome = f"{faixa.numero:0{largura}d} - {nome}"
    # '%' tem significado especial no modelo do yt-dlp, por isso é duplicado.
    return str(config.pasta / nome.replace("%", "%%")) + ".%(ext)s"


def _registrar(resumo: Resumo, faixa: Faixa, status: str, motivo: str) -> None:
    if status == "ok":
        resumo.baixados.append(faixa.titulo)
    elif status == "pulado":
        resumo.pulados.append((faixa.titulo, motivo))
    else:
        resumo.falhas.append((faixa.titulo, motivo))
