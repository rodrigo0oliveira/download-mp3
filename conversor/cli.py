from __future__ import annotations

import argparse
import shutil
import subprocess
import sys

from conversor.download.modelos import (
    PASTA_PADRAO,
    QUALIDADE_PADRAO,
    QUALIDADES_KBPS,
    ErroAmigavel,
    Notificador,
    Resumo,
)

LARGURA_BARRA = 30
TEXTOS_STATUS = {"ok": "OK", "pulado": "PULADO", "falha": "FALHOU"}


class NotificadorTerminal(Notificador):
    def mensagem(self, texto: str) -> None:
        print(texto)

    def inicio_faixa(self, numero: int, total: int, titulo: str) -> None:
        largura = len(str(total))
        print(f"\n[{numero:>{largura}}/{total}] {titulo}")

    def progresso(self, porcentagem: float | None, baixado_mb: float) -> None:
        if porcentagem is None:
            _reescrever_linha(f"   baixando... {baixado_mb:6.1f} MB")
        else:
            _reescrever_linha(f"   [{_desenhar_barra(porcentagem)}] {porcentagem:5.1f}%")

    def convertendo(self) -> None:
        _reescrever_linha("   convertendo para MP3...")

    def fim_faixa(self, status: str, detalhe: str = "") -> None:
        complemento = f" ({detalhe})" if detalhe else ""
        _reescrever_linha(f"   {TEXTOS_STATUS[status]}{complemento}")
        print()


def executar() -> None:
    try:
        sys.exit(_processar_argumentos())
    except KeyboardInterrupt:
        _sair_com_erro("Cancelado pelo usuário.", 130)


def _processar_argumentos() -> int:
    parser = _criar_parser()
    args = parser.parse_args()

    if args.atualizar:
        _atualizar_ytdlp()
    if args.gui:
        _abrir_gui()
        return 0
    if args.url:
        return _baixar(args)
    if args.atualizar:
        return 0
    parser.print_help()
    return 2


def _criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yt-playlist-mp3",
        description="Baixa playlists ou vídeos do YouTube e converte para MP3.",
        epilog='Exemplo: python main.py "URL" --saida "D:/Musicas" --qualidade 320',
    )
    parser.add_argument("url", nargs="?", help="URL da playlist ou do vídeo")
    parser.add_argument("--saida", default=PASTA_PADRAO,
                        help=f'pasta de destino (padrão: "{PASTA_PADRAO}")')
    parser.add_argument("--qualidade", type=int, default=QUALIDADE_PADRAO,
                        choices=QUALIDADES_KBPS,
                        help=f"bitrate do MP3 em kbps (padrão: {QUALIDADE_PADRAO})")
    parser.add_argument("--sem-numeracao", action="store_true",
                        help='não colocar o prefixo "NN - " no nome dos arquivos')
    parser.add_argument("--atualizar", action="store_true",
                        help="atualiza o yt-dlp (pip install -U yt-dlp)")
    parser.add_argument("--gui", action="store_true",
                        help="abre a interface gráfica")
    return parser


def _atualizar_ytdlp() -> None:
    print("Atualizando o yt-dlp...")
    resultado = subprocess.run([sys.executable, "-m", "pip", "install", "-U", "yt-dlp"])
    if resultado.returncode != 0:
        _sair_com_erro("Não foi possível atualizar o yt-dlp (veja a mensagem do pip acima).")
    print("yt-dlp atualizado.\n")


def _abrir_gui() -> None:
    try:
        from conversor import gui
    except ModuleNotFoundError as erro:
        if erro.name in ("tkinter", "_tkinter"):
            _sair_com_erro("O Tkinter não está instalado. No Linux: sudo apt install python3-tk")
        raise
    gui.executar()


def _baixar(args: argparse.Namespace) -> int:
    downloader = _importar_downloader()
    try:
        resumo = downloader.baixar(
            args.url,
            saida=args.saida,
            qualidade=args.qualidade,
            numerar=not args.sem_numeracao,
            notificador=NotificadorTerminal(),
        )
    except ErroAmigavel as erro:
        _sair_com_erro(str(erro))
    _mostrar_resumo(resumo)
    return 1 if resumo.falhas else 0


def _importar_downloader():
    """Importa só na hora de baixar, para --atualizar funcionar sem o yt-dlp instalado."""
    try:
        from conversor.download import downloader
    except ModuleNotFoundError as erro:
        if erro.name and erro.name.startswith("yt_dlp"):
            _sair_com_erro("O yt-dlp não está instalado. Rode:  pip install -r requirements.txt")
        raise
    return downloader


def _mostrar_resumo(resumo: Resumo) -> None:
    print("\n" + "=" * 50)
    print("RESUMO")
    print("=" * 50)
    print(f"Baixados: {len(resumo.baixados)}")
    print(f"Pulados:  {len(resumo.pulados)}")
    print(f"Falhas:   {len(resumo.falhas)}")
    _listar_motivos("Pulados", resumo.pulados)
    _listar_motivos("Falharam", resumo.falhas)
    if resumo.destino:
        print(f"\nArquivos em: {resumo.destino.resolve()}")


def _listar_motivos(cabecalho: str, itens: list[tuple[str, str]]) -> None:
    if not itens:
        return
    print(f"\n{cabecalho}:")
    for titulo, motivo in itens:
        print(f"  - {titulo}: {motivo}")


def _desenhar_barra(porcentagem: float) -> str:
    cheio = int(LARGURA_BARRA * porcentagem / 100)
    return "#" * cheio + "-" * (LARGURA_BARRA - cheio)


def _reescrever_linha(texto: str) -> None:
    largura = shutil.get_terminal_size((80, 20)).columns - 1
    print("\r" + texto[:largura].ljust(largura), end="", flush=True)


def _sair_com_erro(mensagem: str, codigo: int = 1) -> None:
    print(f"\n{mensagem}", file=sys.stderr)
    sys.exit(codigo)
