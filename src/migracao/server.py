"""Servidor local do ARA 626 — só 127.0.0.1:6260, sem rede externa."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from . import core
from .web import PAGINA

PORTA = 6260


def fazer_handler():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _enviar(self, codigo, corpo, tipo="application/json; charset=utf-8"):
            dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def _json(self, codigo, obj):
            self._enviar(codigo, json.dumps(obj, ensure_ascii=False))

        def _corpo(self):
            tamanho = int(self.headers.get("Content-Length") or 0)
            if tamanho > core.LIMITE_BYTES:
                raise core.ErroMigracao("corpo grande demais (limite 2 MB)")
            return json.loads(self.rfile.read(tamanho) or b"{}")

        def do_GET(self):
            caminho = urlparse(self.path).path
            if caminho == "/":
                self._enviar(200, PAGINA, "text/html; charset=utf-8")
            elif caminho == "/api/health":
                self._json(200, {"ok": True, "agente": "ara626",
                                 "nome": "Migração de Contas", "porta": PORTA})
            elif caminho == "/api/demo":
                self._json(200, core.demo())
            elif caminho == "/api/servicos":
                self._json(200, {"servicos": core.SERVICOS})
            elif caminho.startswith("/api/"):
                self._json(404, {"erro": "rota não encontrada na estação"})
            else:
                self._json(404, {"erro": "caminho não encontrado"})

        def do_POST(self):
            caminho = urlparse(self.path).path
            try:
                corpo = self._corpo()
                if caminho == "/api/plano":
                    itens = core.demo_itens()
                    if corpo.get("arquivos"):
                        itens = []
                        for a in corpo["arquivos"]:
                            itens.extend(core.analisar(a["nome"], a["conteudo"]))
                    self._json(200, core.plano(itens, corpo.get("de", ""),
                                               corpo.get("para", "")))
                elif caminho == "/api/inventario":
                    arquivos = corpo.get("arquivos") or []
                    if not arquivos:
                        raise core.ErroMigracao(
                            "envie {arquivos: [{nome, conteudo}]}")
                    itens = []
                    for a in arquivos:
                        itens.extend(core.analisar(a["nome"], a["conteudo"]))
                    self._json(200, core.inventario(itens))
                elif caminho.startswith("/api/"):
                    self._json(404, {"erro": "rota não encontrada na estação"})
                else:
                    self._json(404, {"erro": "caminho não encontrado"})
            except (ValueError, KeyError, TypeError) as e:
                msg = str(e) if isinstance(e, core.ErroMigracao) \
                    else "corpo JSON inválido"
                self._json(400, {"erro": msg})

        def _metodo(self):
            self._json(405, {"erro": "método não permitido nesta plataforma"})

        do_PUT = do_DELETE = do_PATCH = _metodo

    return Handler


def servir(porta=PORTA):
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), fazer_handler())
    print(f"ARA 626 · Migração de Contas em http://127.0.0.1:{porta} "
          "(Ctrl+C para fechar a estação)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
