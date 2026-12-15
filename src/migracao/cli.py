"""CLI do ARA 626 · Migração de Contas."""
import json
import os
import sys

from . import __version__, core
from .server import PORTA, servir

AJUDA = """ARA 626 · Migração de Contas — troque de serviço levando seus dados
Inventário e plano de mudança 100% locais: vCard, iCalendar, CSV, JSON,
favoritos HTML e mbox. Nada é enviado a serviço algum; senhas só mascaradas.

Uso:
  ara626 demo                          embarque de demonstração (offline)
  ara626 servicos                      destinos conhecidos e o que aceitam
  ara626 inventario ARQUIVO...         o que há nas suas exportações
  ara626 plano --de google --para proton ARQUIVO...
  ara626 empacotar --de google --para proton --saida pacote.json ARQUIVO...
  ara626 grafico [arquivo]             SVG das malas (padrão assets/grafico.svg)
  ara626 serve [--porta N]             estação em http://127.0.0.1:6260
  ara626 --version | --help

Serviços: google, proton, microsoft, icloud, nextcloud, arquivo.
Sem arquivos, plano/empacotar usam o inventário da demo (simulação local).
"""


def _ler_arquivos(caminhos):
    itens = []
    for caminho in caminhos:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            itens.extend(core.analisar(os.path.basename(caminho), f.read()))
    return itens


def _opcoes(args):
    op, resto, i = {}, [], 0
    while i < len(args):
        if args[i] in ("--de", "--para", "--saida", "--porta") \
                and i + 1 < len(args):
            op[args[i][2:]] = args[i + 1]
            i += 2
        else:
            resto.append(args[i])
            i += 1
    return op, resto


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    comando = args[0] if args else "--help"
    try:
        if comando in ("--help", "-h", "help"):
            print(AJUDA)
        elif comando in ("--version", "-V", "version"):
            print(f"ara626 {__version__}")
        elif comando == "demo":
            print(core.relatorio_demo(), end="")
        elif comando == "servicos":
            for cod, s in core.SERVICOS.items():
                aceita = "; ".join(f"{c} ({', '.join(f)})"
                                   for c, f in sorted(s["aceita"].items()))
                print(f"{cod:<10} {s['nome']}: {aceita}")
        elif comando == "inventario":
            if len(args) < 2:
                raise core.ErroMigracao("informe ao menos um arquivo exportado")
            inv = core.inventario(_ler_arquivos(args[1:]))
            print(f"{inv['total']} itens · {inv['unicos']} únicos · "
                  f"{inv['duplicados']} duplicado(s) · "
                  f"{inv['conflitos']} em conflito · {inv['bytes']} bytes")
            for cat, n in inv["por_categoria"].items():
                print(f"  {cat:<10} {n}")
            for it in inv["itens"]:
                print(f"  [{it['categoria']}] {it['titulo']} — {it['detalhe']}")
        elif comando in ("plano", "empacotar"):
            op, arquivos = _opcoes(args[1:])
            itens = _ler_arquivos(arquivos) if arquivos else core.demo_itens()
            de, para = op.get("de", "google"), op.get("para", "proton")
            if comando == "plano":
                p = core.plano(itens, de, para)
                print(f"Plano {p['de']} → {p['para']}: {p['unicos']} itens "
                      f"únicos, {p['bytes']} bytes, ~"
                      f"{p['segundos_estimados']} s de transferência")
                for m in p["malas"]:
                    print(f"  {m['categoria']:<10} {m['itens']} → "
                          f"{m['status']}: {m['nota']}")
                print("\n".join(p["passos"]))
            else:
                saida = op.get("saida", "pacote-migracao.json")
                with open(saida, "w", encoding="utf-8") as f:
                    json.dump(core.pacote(itens, de, para), f,
                              ensure_ascii=False, indent=2, sort_keys=True)
                    f.write("\n")
                print(f"pacote gravado em {saida} "
                      "(segredos mascarados, sem carimbo de tempo)")
        elif comando == "grafico":
            caminho = args[1] if len(args) > 1 else "assets/grafico.svg"
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(core.grafico_svg())
            print(f"gráfico gravado em {caminho}")
        elif comando == "serve":
            op, _ = _opcoes(args[1:])
            servir(int(op.get("porta", PORTA)))
        else:
            print(f"comando desconhecido: {comando}\n", file=sys.stderr)
            print(AJUDA, file=sys.stderr)
            return 2
    except (core.ErroMigracao, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    return 0
