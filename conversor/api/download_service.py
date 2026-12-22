from __future__ import annotations

import logging
import shutil
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from threading import Event
from uuid import uuid4

from conversor.download.downloader import baixar
from conversor.download.modelos import ErroAmigavel, Notificador
from conversor.download.youtube import validar_url

DOWNLOADS_SIMULTANEOS = 2
SEGUNDOS_ATE_EXPIRAR = 3600

logger = logging.getLogger(__name__)


class StatusDownload(str, Enum):
    NA_FILA = "na_fila"
    BAIXANDO = "baixando"
    CONCLUIDO = "concluido"
    ERRO = "erro"


@dataclass
class Download:
    id: str
    url: str
    qualidade: int
    pasta: Path
    status: StatusDownload = StatusDownload.NA_FILA
    faixa_atual: int = 0
    total_faixas: int = 0
    titulo_atual: str | None = None
    baixados: list[str] = field(default_factory=list)
    ignorados: list[tuple[str, str]] = field(default_factory=list)
    erro: str | None = None
    arquivo: Path | None = None
    finalizado_em: float | None = None


class NotificadorDownload(Notificador):
    def __init__(self, download: Download, encerrando: Event) -> None:
        self.download = download
        self.encerrando = encerrando

    def inicio_faixa(self, numero: int, total: int, titulo: str) -> None:
        if self.encerrando.is_set():
            raise ErroAmigavel("Download cancelado: servidor encerrado.")
        self.download.faixa_atual = numero
        self.download.total_faixas = total
        self.download.titulo_atual = titulo


class DownloadService:
    def __init__(self) -> None:
        self._diretorio_temporario = tempfile.TemporaryDirectory(prefix="conversor-mp3-")
        self._executor = ThreadPoolExecutor(max_workers=DOWNLOADS_SIMULTANEOS)
        self._encerrando = Event()
        self._downloads: dict[str, Download] = {}

    def iniciar(self, url: str, qualidade: int) -> Download:
        validar_url(url)
        self._remover_expirados()
        download_id = uuid4().hex
        pasta = Path(self._diretorio_temporario.name) / download_id
        download = Download(id=download_id, url=url, qualidade=qualidade, pasta=pasta)
        self._downloads[download_id] = download
        self._executor.submit(self._executar, download)
        return download

    def buscar(self, download_id: str) -> Download | None:
        return self._downloads.get(download_id)

    def encerrar(self) -> None:
        self._encerrando.set()
        self._executor.shutdown(wait=False, cancel_futures=True)
        self._diretorio_temporario.cleanup()

    def _executar(self, download: Download) -> None:
        download.status = StatusDownload.BAIXANDO
        status_final = StatusDownload.ERRO
        try:
            resumo = baixar(
                download.url,
                saida=download.pasta,
                qualidade=download.qualidade,
                notificador=NotificadorDownload(download, self._encerrando),
            )
            download.baixados = resumo.baixados
            download.ignorados = resumo.pulados + resumo.falhas
            download.arquivo = self._preparar_arquivo(download.pasta, resumo.destino)
            status_final = StatusDownload.CONCLUIDO
        except ErroAmigavel as erro:
            download.erro = str(erro)
        except Exception:
            logger.exception("Falha no download %s", download.id)
            download.erro = "Erro inesperado ao processar o download."
        finally:
            download.finalizado_em = time.monotonic()
            download.status = status_final
            if self._encerrando.is_set():
                shutil.rmtree(self._diretorio_temporario.name, ignore_errors=True)

    def _preparar_arquivo(self, pasta_download: Path, pasta_musicas: Path) -> Path:
        musicas = sorted(pasta_musicas.glob("*.mp3"))
        if not musicas:
            raise ErroAmigavel("Nenhuma música pôde ser baixada.")
        eh_playlist = pasta_musicas != pasta_download
        if not eh_playlist:
            return musicas[0]
        arquivo_zip = pasta_download / f"{pasta_musicas.name}.zip"
        self._compactar(musicas, arquivo_zip)
        shutil.rmtree(pasta_musicas)
        return arquivo_zip

    def _compactar(self, musicas: list[Path], arquivo_zip: Path) -> None:
        with zipfile.ZipFile(arquivo_zip, "w", zipfile.ZIP_STORED) as pacote:
            for musica in musicas:
                pacote.write(musica, musica.name)

    def _remover_expirados(self) -> None:
        limite = time.monotonic() - SEGUNDOS_ATE_EXPIRAR
        for download in list(self._downloads.values()):
            if download.finalizado_em is not None and download.finalizado_em < limite:
                self._downloads.pop(download.id, None)
                shutil.rmtree(download.pasta, ignore_errors=True)
