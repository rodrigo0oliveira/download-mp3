from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

QUALIDADES_KBPS = (128, 192, 256, 320)
QUALIDADE_PADRAO = 192
PASTA_PADRAO = "musicas"


class ErroAmigavel(Exception):
    """Erro com mensagem pronta para mostrar ao usuário, sem traceback."""


@dataclass
class Faixa:
    numero: int
    id: str
    url: str
    titulo: str
    extrator: str

    @property
    def chave_historico(self) -> str:
        """Formato em que o yt-dlp grava cada linha do download_archive."""
        return f"{self.extrator} {self.id}"


@dataclass
class Resumo:
    """Resultado de um download. Pulados e falhas são pares (título, motivo)."""

    destino: Path | None = None
    baixados: list[str] = field(default_factory=list)
    pulados: list[tuple[str, str]] = field(default_factory=list)
    falhas: list[tuple[str, str]] = field(default_factory=list)


class Notificador:
    """Recebe os avisos de andamento. Sobrescreva apenas os métodos necessários."""

    def mensagem(self, texto: str) -> None:
        pass

    def inicio_faixa(self, numero: int, total: int, titulo: str) -> None:
        pass

    def progresso(self, porcentagem: float | None, baixado_mb: float) -> None:
        """A porcentagem é None quando o tamanho total é desconhecido."""

    def convertendo(self) -> None:
        pass

    def fim_faixa(self, status: str, detalhe: str = "") -> None:
        """O status é 'ok', 'pulado' ou 'falha'."""
