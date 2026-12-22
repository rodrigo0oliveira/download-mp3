from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from conversor.download.downloader import baixar
from conversor.download.modelos import (
    PASTA_PADRAO,
    QUALIDADE_PADRAO,
    QUALIDADES_KBPS,
    ErroAmigavel,
    Notificador,
    Resumo,
)

INTERVALO_FILA_MS = 100
TEXTOS_STATUS = {"ok": "OK", "pulado": "PULADO", "falha": "FALHOU"}


class NotificadorFila(Notificador):
    """
    O download roda em outra thread, e o Tkinter só pode ser mexido na
    thread principal. Por isso os avisos vão para uma fila e a janela os lê.
    """

    def __init__(self, fila: queue.Queue) -> None:
        self.fila = fila
        self.numero = 0
        self.total = 1

    def mensagem(self, texto: str) -> None:
        self.fila.put(("log", texto))

    def inicio_faixa(self, numero: int, total: int, titulo: str) -> None:
        self.numero, self.total = numero, total
        self.fila.put(("log", f"[{numero}/{total}] {titulo}"))
        self.fila.put(("faixa", 0.0))
        self.fila.put(("geral", (numero - 1) / total * 100))

    def progresso(self, porcentagem, baixado_mb: float) -> None:
        if porcentagem is not None:
            self.fila.put(("faixa", porcentagem))

    def convertendo(self) -> None:
        self.fila.put(("status", "convertendo para MP3..."))

    def fim_faixa(self, status: str, detalhe: str = "") -> None:
        complemento = f" ({detalhe})" if detalhe else ""
        self.fila.put(("log", f"   {TEXTOS_STATUS[status]}{complemento}"))
        self.fila.put(("faixa", 100.0))
        self.fila.put(("geral", self.numero / self.total * 100))


class Aplicacao(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("yt-playlist-mp3")
        self.minsize(560, 420)
        self.fila: queue.Queue = queue.Queue()
        self._criar_formulario()
        self._criar_progresso()
        self._criar_log()
        self.after(INTERVALO_FILA_MS, self._ler_fila)

    def _criar_formulario(self) -> None:
        quadro = ttk.Frame(self, padding=10)
        quadro.pack(fill="x")
        quadro.columnconfigure(1, weight=1)
        self._criar_campo_url(quadro)
        self._criar_campo_pasta(quadro)
        self._criar_opcoes(quadro)

    def _criar_campo_url(self, quadro: ttk.Frame) -> None:
        ttk.Label(quadro, text="URL:").grid(row=0, column=0, sticky="w")
        self.var_url = tk.StringVar()
        ttk.Entry(quadro, textvariable=self.var_url).grid(
            row=0, column=1, columnspan=2, sticky="ew", pady=2)

    def _criar_campo_pasta(self, quadro: ttk.Frame) -> None:
        ttk.Label(quadro, text="Pasta:").grid(row=1, column=0, sticky="w")
        self.var_pasta = tk.StringVar(value=PASTA_PADRAO)
        ttk.Entry(quadro, textvariable=self.var_pasta).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Button(quadro, text="Escolher...", command=self._escolher_pasta).grid(
            row=1, column=2, padx=(6, 0))

    def _criar_opcoes(self, quadro: ttk.Frame) -> None:
        opcoes = ttk.Frame(quadro)
        opcoes.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(opcoes, text="Qualidade (kbps):").pack(side="left")
        self.var_qualidade = tk.StringVar(value=str(QUALIDADE_PADRAO))
        ttk.Combobox(opcoes, textvariable=self.var_qualidade, width=5, state="readonly",
                     values=[str(q) for q in QUALIDADES_KBPS]).pack(side="left", padx=6)
        self.var_numerar = tk.BooleanVar(value=True)
        ttk.Checkbutton(opcoes, text="Numerar faixas", variable=self.var_numerar).pack(
            side="left", padx=12)
        self.botao = ttk.Button(opcoes, text="Baixar", command=self._iniciar)
        self.botao.pack(side="left", padx=12)

    def _criar_progresso(self) -> None:
        quadro = ttk.Frame(self, padding=(10, 0))
        quadro.pack(fill="x")
        self.var_status = tk.StringVar(value="Pronto.")
        ttk.Label(quadro, textvariable=self.var_status).pack(anchor="w")
        ttk.Label(quadro, text="Faixa atual:").pack(anchor="w")
        self.barra_faixa = ttk.Progressbar(quadro, maximum=100)
        self.barra_faixa.pack(fill="x")
        ttk.Label(quadro, text="Geral:").pack(anchor="w", pady=(4, 0))
        self.barra_geral = ttk.Progressbar(quadro, maximum=100)
        self.barra_geral.pack(fill="x")

    def _criar_log(self) -> None:
        self.log = tk.Text(self, height=12, state="disabled", wrap="word")
        self.log.pack(fill="both", expand=True, padx=10, pady=10)

    def _escolher_pasta(self) -> None:
        pasta = filedialog.askdirectory(title="Escolha a pasta de destino")
        if pasta:
            self.var_pasta.set(pasta)

    def _iniciar(self) -> None:
        url = self.var_url.get().strip()
        if not url:
            messagebox.showwarning("Atenção", "Cole a URL de uma playlist ou vídeo.")
            return
        self.botao.configure(state="disabled")
        self.barra_faixa["value"] = self.barra_geral["value"] = 0
        self._escrever_log(f"Iniciando: {url}")
        threading.Thread(target=self._baixar_em_segundo_plano, args=(url,), daemon=True).start()

    def _baixar_em_segundo_plano(self, url: str) -> None:
        """Roda na thread de download e só conversa com a janela pela fila."""
        try:
            resumo = baixar(
                url,
                saida=self.var_pasta.get() or PASTA_PADRAO,
                qualidade=int(self.var_qualidade.get()),
                numerar=self.var_numerar.get(),
                notificador=NotificadorFila(self.fila),
            )
            self.fila.put(("fim", resumo))
        except ErroAmigavel as erro:
            self.fila.put(("erro", str(erro)))
        except Exception as erro:  # não deixar a thread morrer em silêncio
            self.fila.put(("erro", f"Erro inesperado: {erro}"))

    def _ler_fila(self) -> None:
        try:
            while True:
                tipo, valor = self.fila.get_nowait()
                self._tratar_mensagem(tipo, valor)
        except queue.Empty:
            pass
        self.after(INTERVALO_FILA_MS, self._ler_fila)

    def _tratar_mensagem(self, tipo: str, valor) -> None:
        if tipo == "log":
            self._escrever_log(valor)
            self.var_status.set(valor.strip())
        elif tipo == "status":
            self.var_status.set(valor)
        elif tipo == "faixa":
            self.barra_faixa["value"] = valor
        elif tipo == "geral":
            self.barra_geral["value"] = valor
        elif tipo == "fim":
            self._mostrar_resumo(valor)
        elif tipo == "erro":
            self._mostrar_erro(valor)

    def _mostrar_erro(self, mensagem: str) -> None:
        self.botao.configure(state="normal")
        self.var_status.set("Erro.")
        messagebox.showerror("Erro", mensagem)

    def _mostrar_resumo(self, resumo: Resumo) -> None:
        self.botao.configure(state="normal")
        self.barra_geral["value"] = 100
        texto = (f"Baixados: {len(resumo.baixados)} | Pulados: {len(resumo.pulados)} "
                 f"| Falhas: {len(resumo.falhas)}")
        self._escrever_log("\n" + texto)
        for titulo, motivo in resumo.falhas:
            self._escrever_log(f"  falhou: {titulo}: {motivo}")
        self.var_status.set("Concluído. " + texto)

    def _escrever_log(self, texto: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", texto + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")


def executar() -> None:
    Aplicacao().mainloop()
