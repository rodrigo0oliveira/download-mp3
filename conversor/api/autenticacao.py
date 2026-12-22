import os
import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

VARIAVEL_CHAVE_API = "CONVERSOR_API_KEY"

cabecalho_chave_api = APIKeyHeader(name="X-API-Key", auto_error=False)


def obter_chave_configurada() -> str:
    chave_configurada = os.environ.get(VARIAVEL_CHAVE_API, "").strip()
    if not chave_configurada:
        raise RuntimeError(f"Defina a variável de ambiente {VARIAVEL_CHAVE_API}.")
    return chave_configurada


def exigir_chave_api(chave_recebida: str | None = Security(cabecalho_chave_api)) -> None:
    chave_configurada = obter_chave_configurada()
    chave_valida = secrets.compare_digest(
        (chave_recebida or "").encode(), chave_configurada.encode()
    )
    if not chave_valida:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Chave de API ausente ou inválida.")
