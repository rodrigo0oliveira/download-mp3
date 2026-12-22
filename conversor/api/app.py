from contextlib import asynccontextmanager

from fastapi import FastAPI

from conversor.api.autenticacao import obter_chave_configurada
from conversor.api.download_resource import download_service
from conversor.api.download_resource import router as download_router


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    obter_chave_configurada()
    yield
    download_service.encerrar()


app = FastAPI(title="conversor-mp3", lifespan=ciclo_de_vida)
app.include_router(download_router)
