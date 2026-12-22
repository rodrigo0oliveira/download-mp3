from __future__ import annotations

import shutil

from conversor.download.modelos import ErroAmigavel

INSTRUCOES_FFMPEG = """\
O FFmpeg não foi encontrado no seu sistema. Ele é necessário para converter
o áudio para MP3 e embutir a capa. Instale e tente novamente:

  Windows:
    winget install Gyan.FFmpeg
    (ou baixe em https://www.gyan.dev/ffmpeg/builds/ e adicione a pasta
     "bin" ao PATH do sistema)

  macOS (com Homebrew):
    brew install ffmpeg

  Linux:
    Debian/Ubuntu:  sudo apt install ffmpeg
    Fedora:         sudo dnf install ffmpeg
    Arch:           sudo pacman -S ffmpeg

Depois de instalar, feche e abra o terminal e confira com:  ffmpeg -version
"""


def exigir_ffmpeg() -> None:
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        raise ErroAmigavel(INSTRUCOES_FFMPEG)
