from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from conversor.api.autenticacao import exigir_chave_api
from conversor.api.download_service import Download, DownloadService, StatusDownload
from conversor.download.modelos import ErroAmigavel

router = APIRouter(
    prefix="/downloads",
    tags=["downloads"],
    dependencies=[Depends(exigir_chave_api)],
)
download_service = DownloadService()

TIPOS_DE_MIDIA = {".mp3": "audio/mpeg", ".zip": "application/zip"}


class DownloadRequest(BaseModel):
    url: str
    qualidade: Literal[128, 192, 256, 320] = 192


class FaixaIgnorada(BaseModel):
    titulo: str
    motivo: str


class DownloadResponse(BaseModel):
    id: str
    status: StatusDownload
    faixa_atual: int
    total_faixas: int
    titulo_atual: str | None
    baixados: list[str]
    ignorados: list[FaixaIgnorada]
    erro: str | None
    nome_arquivo: str | None
    url_arquivo: str | None


def montar_resposta(download: Download) -> DownloadResponse:
    concluido = download.status == StatusDownload.CONCLUIDO
    return DownloadResponse(
        id=download.id,
        status=download.status,
        faixa_atual=download.faixa_atual,
        total_faixas=download.total_faixas,
        titulo_atual=download.titulo_atual,
        baixados=download.baixados,
        ignorados=[
            FaixaIgnorada(titulo=titulo, motivo=motivo)
            for titulo, motivo in download.ignorados
        ],
        erro=download.erro,
        nome_arquivo=download.arquivo.name if concluido else None,
        url_arquivo=f"{router.prefix}/{download.id}/arquivo" if concluido else None,
    )


def buscar_ou_404(download_id: str) -> Download:
    download = download_service.buscar(download_id)
    if download is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Download não encontrado ou expirado.")
    return download


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def iniciar_download(requisicao: DownloadRequest) -> DownloadResponse:
    try:
        download = download_service.iniciar(requisicao.url.strip(), requisicao.qualidade)
    except (ErroAmigavel, ValueError) as erro:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(erro)) from None
    return montar_resposta(download)


@router.get("/{download_id}")
def consultar_download(download_id: str) -> DownloadResponse:
    return montar_resposta(buscar_ou_404(download_id))


@router.get("/{download_id}/arquivo")
def baixar_arquivo(download_id: str) -> FileResponse:
    download = buscar_ou_404(download_id)
    if download.status != StatusDownload.CONCLUIDO:
        raise HTTPException(status.HTTP_409_CONFLICT, "O arquivo ainda não está disponível.")
    return FileResponse(
        download.arquivo,
        filename=download.arquivo.name,
        media_type=TIPOS_DE_MIDIA[download.arquivo.suffix],
    )
