"""Núcleo do ARA 626 · Migração de Contas.

Inventaria exportações reais (vCard, iCalendar, CSV, JSON, favoritos HTML,
mbox), detecta duplicados/conflitos, mascara segredos e monta o plano de
mudança entre serviços. Tudo local e determinístico: nenhuma conexão é
aberta aqui — a migração de verdade é o usuário exportar de um lado e
importar do outro, com o plano e o pacote que esta ferramenta prepara.
"""
import csv
import hashlib
import html
import io
import json
import re
import unicodedata
from collections import Counter

LIMITE_BYTES = 2_000_000

CATEGORIAS = ("contatos", "agenda", "favoritos", "notas", "emails",
              "registros", "senhas")

# Catálogo de destinos: categoria -> formatos aceitos na importação.
# "converter" = a categoria existe no destino, mas noutro formato.
SERVICOS = {
    "google": {"nome": "Google", "aceita": {
        "contatos": ["vcf", "csv"], "agenda": ["ics"],
        "favoritos": ["html"], "notas": ["json"], "emails": ["mbox"]}},
    "proton": {"nome": "Proton", "aceita": {
        "contatos": ["vcf"], "agenda": ["ics"], "emails": ["mbox"],
        "senhas": ["csv"]}},
    "microsoft": {"nome": "Microsoft 365", "aceita": {
        "contatos": ["csv"], "agenda": ["ics"], "favoritos": ["html"],
        "notas": ["json"], "emails": ["mbox"]}},
    "icloud": {"nome": "iCloud", "aceita": {
        "contatos": ["vcf"], "agenda": ["ics"], "favoritos": ["html"]}},
    "nextcloud": {"nome": "Nextcloud (auto-hospedado)", "aceita": {
        "contatos": ["vcf"], "agenda": ["ics"], "favoritos": ["html"],
        "notas": ["json"], "emails": ["mbox"], "senhas": ["csv"]}},
    "arquivo": {"nome": "Arquivo local", "aceita": {
        c: ["vcf", "ics", "csv", "json", "html", "mbox"] for c in CATEGORIAS}},
}

_CHAVES_SEGREDO = ("senha", "password", "passwd", "token", "segredo",
                   "secret", "chave", "api_key", "apikey")


class ErroMigracao(ValueError):
    pass


def mascarar(segredo):
    """'minha-senha-1234' -> '••••1234'. Nunca devolve o valor inteiro."""
    s = str(segredo)
    if len(s) <= 4:
        return "••••"
    return "••••" + s[-4:]


def _eh_segredo(chave):
    k = chave.lower()
    return any(p in k for p in _CHAVES_SEGREDO)


def _norm(titulo):
    t = unicodedata.normalize("NFKD", str(titulo).lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip()


def _item(categoria, titulo, detalhe, formato, campos, bruto):
    # O hash ignora valores de segredo: prova identidade sem vazar nada.
    limpo = {k: ("<mascarado>" if _eh_segredo(k) else v)
             for k, v in sorted(campos.items())}
    base = json.dumps([categoria, _norm(titulo), limpo],
                      ensure_ascii=False, sort_keys=True)
    return {
        "categoria": categoria, "titulo": str(titulo)[:120],
        "detalhe": str(detalhe)[:160], "formato": formato,
        "bytes": len(bruto.encode("utf-8")),
        "sha256": hashlib.sha256(base.encode("utf-8")).hexdigest(),
        "campos": {k: (mascarar(v) if _eh_segredo(k) else str(v)[:160])
                   for k, v in campos.items()},
    }


# ---------------------------------------------------------------- parsers

def parse_vcf(texto):
    itens, atual, bruto = [], None, []
    for linha in texto.replace("\r\n", "\n").split("\n"):
        if linha.startswith(" ") and atual is not None and bruto:
            bruto[-1] += linha[1:]  # dobra de linha do vCard
            continue
        bruto.append(linha)
    for linha in bruto:
        if linha.strip().upper() == "BEGIN:VCARD":
            atual, campos = {}, {}
        elif linha.strip().upper() == "END:VCARD" and atual is not None:
            nome = atual.get("FN") or atual.get("N", "sem nome").replace(";", " ")
            detalhe = atual.get("EMAIL") or atual.get("TEL") or "contato"
            itens.append(_item("contatos", nome.strip(), detalhe, "vcf",
                               campos, json.dumps(campos, sort_keys=True)))
            atual = None
        elif atual is not None and ":" in linha:
            chave, valor = linha.split(":", 1)
            chave = chave.split(";")[0].strip().upper()
            atual[chave] = valor.strip()
            campos[chave.lower()] = valor.strip()
    if not itens:
        raise ErroMigracao("nenhum vCard (BEGIN:VCARD) encontrado")
    return itens


def parse_ics(texto):
    itens, atual = [], None
    for linha in texto.replace("\r\n", "\n").split("\n"):
        u = linha.strip().upper()
        if u == "BEGIN:VEVENT":
            atual = {}
        elif u == "END:VEVENT" and atual is not None:
            titulo = atual.get("SUMMARY", "evento sem título")
            quando = atual.get("DTSTART", "")
            m = re.match(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})", quando)
            detalhe = (f"{m.group(3)}/{m.group(2)}/{m.group(1)} "
                       f"{m.group(4)}:{m.group(5)}" if m else quando or "sem data")
            itens.append(_item("agenda", titulo, detalhe, "ics",
                               {k.lower(): v for k, v in atual.items()},
                               json.dumps(atual, sort_keys=True)))
            atual = None
        elif atual is not None and ":" in linha:
            chave, valor = linha.split(":", 1)
            atual[chave.split(";")[0].strip().upper()] = valor.strip()
    if not itens:
        raise ErroMigracao("nenhum VEVENT encontrado no .ics")
    return itens


def parse_csv(texto):
    linhas = [l for l in texto.replace("\r\n", "\n").split("\n") if l.strip()]
    if len(linhas) < 2:
        raise ErroMigracao("CSV precisa de cabeçalho e ao menos uma linha")
    leitor = csv.DictReader(io.StringIO("\n".join(linhas)))
    cab = [c.strip().lower() for c in (leitor.fieldnames or [])]
    if any(c in cab for c in ("email", "e-mail", "telefone", "tel")):
        categoria = "contatos"
    elif any("senha" in c or "password" in c for c in cab):
        categoria = "senhas"
    elif any(c in cab for c in ("data", "inicio", "início", "evento")):
        categoria = "agenda"
    else:
        categoria = "registros"
    itens = []
    for linha in leitor:
        campos = {(k or "").strip().lower(): (v or "").strip()
                  for k, v in linha.items() if k}
        titulo = (campos.get("nome") or campos.get("titulo")
                  or campos.get("título") or campos.get("servico")
                  or campos.get("serviço") or next(iter(campos.values()), "?"))
        detalhe = campos.get("email") or campos.get("usuario") \
            or campos.get("usuário") or categoria
        itens.append(_item(categoria, titulo, detalhe, "csv", campos,
                           json.dumps(campos, sort_keys=True)))
    if not itens:
        raise ErroMigracao("CSV sem linhas de dados")
    return itens


def parse_json(texto):
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as e:
        raise ErroMigracao(f"JSON inválido: {e.msg} (linha {e.lineno})")
    if isinstance(dados, dict):
        for chave in ("itens", "items", "notas", "notes", "contatos"):
            if isinstance(dados.get(chave), list):
                dados = dados[chave]
                break
        else:
            dados = [dados]
    if not isinstance(dados, list) or not dados:
        raise ErroMigracao("JSON precisa ser uma lista de objetos")
    itens = []
    for obj in dados:
        if not isinstance(obj, dict):
            raise ErroMigracao("cada item do JSON precisa ser um objeto")
        campos = {str(k): (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
                  for k, v in obj.items()}
        if any(_eh_segredo(k) for k in campos):
            categoria = "senhas"
        elif "email" in campos or "telefone" in campos:
            categoria = "contatos"
        elif "url" in campos:
            categoria = "favoritos"
        else:
            categoria = "notas"
        titulo = (campos.get("titulo") or campos.get("título")
                  or campos.get("nome") or campos.get("servico")
                  or campos.get("serviço") or "item sem título")
        detalhe = campos.get("email") or campos.get("url") \
            or campos.get("usuario") or campos.get("usuário") or categoria
        itens.append(_item(categoria, titulo, detalhe, "json", campos,
                           json.dumps(campos, sort_keys=True)))
    return itens


def parse_favoritos(texto):
    itens = []
    for m in re.finditer(r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                         texto, re.I | re.S):
        url, titulo = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
        itens.append(_item("favoritos", html.unescape(titulo) or url, url,
                           "html", {"url": url}, url + titulo))
    if not itens:
        raise ErroMigracao("nenhum favorito <a href> encontrado")
    return itens


def parse_mbox(texto):
    itens, atual = [], None
    for linha in texto.replace("\r\n", "\n").split("\n"):
        if linha.startswith("From ") and atual is not None:
            itens.append(atual)
            atual = {}
        elif linha.startswith("From ") and atual is None:
            atual = {}
        elif atual is not None:
            for chave in ("Subject", "From", "Date"):
                if linha.startswith(chave + ":"):
                    atual[chave.lower()] = linha.split(":", 1)[1].strip()
    if atual is not None:
        itens.append(atual)
    if not itens:
        raise ErroMigracao("nenhuma mensagem (linha 'From ') no mbox")
    return [_item("emails", c.get("subject", "sem assunto"),
                  c.get("from", "remetente?"), "mbox", c,
                  json.dumps(c, sort_keys=True)) for c in itens]


def analisar(nome, texto):
    """Detecta o formato pelo nome/conteúdo e devolve os itens."""
    if len(texto.encode("utf-8")) > LIMITE_BYTES:
        raise ErroMigracao("arquivo grande demais (limite 2 MB por arquivo)")
    n = nome.lower()
    t = texto.lstrip()
    if n.endswith(".vcf") or "BEGIN:VCARD" in texto:
        return parse_vcf(texto)
    if n.endswith(".ics") or "BEGIN:VEVENT" in texto:
        return parse_ics(texto)
    if n.endswith(".csv"):
        return parse_csv(texto)
    if n.endswith(".json") or t.startswith(("[", "{")):
        return parse_json(texto)
    if n.endswith(".mbox") or t.startswith("From "):
        return parse_mbox(texto)
    if n.endswith((".html", ".htm")) or "<a " in t.lower():
        return parse_favoritos(texto)
    raise ErroMigracao(f"formato não reconhecido em '{nome}' "
                       "(use .vcf, .ics, .csv, .json, .html ou .mbox)")


# ---------------------------------------------------------------- plano

def inventario(itens):
    vistos, unicos, duplicados = {}, [], []
    for it in itens:
        chave = it["sha256"]
        if chave in vistos:
            duplicados.append(it)
        else:
            vistos[chave] = it
            unicos.append(it)
    por_titulo = Counter((i["categoria"], _norm(i["titulo"])) for i in unicos)
    conflitos = [i for i in unicos
                 if por_titulo[(i["categoria"], _norm(i["titulo"]))] > 1]
    return {
        "total": len(itens), "unicos": len(unicos),
        "duplicados": len(duplicados), "conflitos": len(conflitos),
        "bytes": sum(i["bytes"] for i in unicos),
        "por_categoria": dict(sorted(Counter(
            i["categoria"] for i in unicos).items())),
        "itens": unicos,
        "titulos_duplicados": sorted({i["titulo"] for i in duplicados}),
        "titulos_conflito": sorted({i["titulo"] for i in conflitos}),
    }


def _servico(chave):
    k = _norm(chave).replace(" ", "")
    for cod, s in SERVICOS.items():
        if k in (cod, _norm(s["nome"]).replace(" ", "")):
            return cod, s
    raise ErroMigracao("serviço desconhecido: " + chave + " (opções: "
                       + ", ".join(SERVICOS) + ")")


def plano(itens, de, para):
    cod_de, s_de = _servico(de)
    cod_para, s_para = _servico(para)
    if cod_de == cod_para:
        raise ErroMigracao("origem e destino são o mesmo serviço")
    inv = inventario(itens)
    malas, contagem = [], Counter()
    for categoria in sorted(inv["por_categoria"]):
        do_cat = [i for i in inv["itens"] if i["categoria"] == categoria]
        formatos = sorted({i["formato"] for i in do_cat})
        aceitos = s_para["aceita"].get(categoria)
        if categoria == "senhas":
            status, nota = "manual", ("senhas nunca viajam em texto puro: "
                                      "exporte do cofre e importe direto, "
                                      "sem passar por arquivo aberto")
        elif aceitos is None:
            status, nota = "sem-suporte", (f"{s_para['nome']} não importa "
                                           f"{categoria}: guarde no arquivo local")
        elif all(f in aceitos for f in formatos):
            status, nota = "direto", (f"importa {', '.join(formatos)} "
                                      "sem conversão")
        else:
            status, nota = "converter", (f"converter {', '.join(formatos)} "
                                         f"para {aceitos[0]} antes de importar")
        contagem[status] += len(do_cat)
        malas.append({"categoria": categoria, "itens": len(do_cat),
                      "formatos": formatos, "status": status, "nota": nota,
                      "bytes": sum(i["bytes"] for i in do_cat)})
    # Estimativa honesta e determinística: 0,2 s/item + 5 MB/s de transferência.
    segundos = round(inv["unicos"] * 0.2 + inv["bytes"] / 5_000_000, 1)
    passos = [f"1. Exportar de {s_de['nome']} (você, na conta de origem)",
              "2. Conferir o inventário e resolver duplicados/conflitos",
              "3. Converter as malas marcadas 'converter'"]
    passos.append(f"4. Importar em {s_para['nome']} mala a mala, "
                  "conferindo a contagem de cada uma")
    passos.append("5. Só apagar a origem depois de conferir tudo no destino")
    return {"de": s_de["nome"], "para": s_para["nome"], "malas": malas,
            "contagem": dict(sorted(contagem.items())),
            "unicos": inv["unicos"], "duplicados": inv["duplicados"],
            "conflitos": inv["conflitos"], "bytes": inv["bytes"],
            "segundos_estimados": segundos, "passos": passos}


def pacote(itens, de, para):
    """Manifesto JSON da mudança (segredos já mascarados nos itens)."""
    p = plano(itens, de, para)
    inv = inventario(itens)
    return {"agente": "ara626", "de": p["de"], "para": p["para"],
            "malas": p["malas"], "itens": inv["itens"],
            "duplicados_removidos": inv["duplicados"]}


# ---------------------------------------------------------------- demo

DEMO_VCF = """BEGIN:VCARD
VERSION:3.0
FN:Maria Silva
EMAIL:maria@exemplo.org
TEL:+55 11 90000-0001
END:VCARD
BEGIN:VCARD
VERSION:3.0
FN:João Pereira
EMAIL:joao@exemplo.org
TEL:+55 21 90000-0002
END:VCARD
BEGIN:VCARD
VERSION:3.0
FN:Maria Silva
EMAIL:maria@exemplo.org
TEL:+55 11 90000-0001
END:VCARD
BEGIN:VCARD
VERSION:3.0
FN:Ana Costa
EMAIL:ana@exemplo.org
END:VCARD
BEGIN:VCARD
VERSION:3.0
FN:João Pereira
EMAIL:joao.trabalho@exemplo.org
END:VCARD
"""

DEMO_ICS = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
SUMMARY:Dentista
DTSTART:20261220T140000
END:VEVENT
BEGIN:VEVENT
SUMMARY:Reunião de família
DTSTART:20261224T190000
END:VEVENT
BEGIN:VEVENT
SUMMARY:Renovar documento
DTSTART:20270105T090000
END:VEVENT
END:VCALENDAR
"""

DEMO_FAVORITOS = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<DL><p>
<DT><A HREF="https://exemplo.org/receitas">Receitas da família</A>
<DT><A HREF="https://exemplo.org/noticias">Jornal do bairro</A>
<DT><A HREF="https://exemplo.org/mapa">Mapa da cidade</A>
<DT><A HREF="https://exemplo.org/biblioteca">Biblioteca pública</A>
</DL>
"""

DEMO_NOTAS = json.dumps([
    {"titulo": "Lista de compras", "texto": "café, arroz, feijão"},
    {"titulo": "Ideias de presente", "texto": "livro, planta"},
    {"titulo": "Medidas da estante", "texto": "120 x 35 cm"},
], ensure_ascii=False)

DEMO_SENHAS = json.dumps([
    {"servico": "banco-exemplo", "usuario": "maria",
     "senha": "trocar-isto-9876"},
    {"servico": "loja-exemplo", "usuario": "maria.s",
     "senha": "outra-senha-5432"},
], ensure_ascii=False)

DEMO_ARQUIVOS = [("contatos.vcf", DEMO_VCF), ("agenda.ics", DEMO_ICS),
                 ("favoritos.html", DEMO_FAVORITOS),
                 ("notas.json", DEMO_NOTAS), ("cofre.json", DEMO_SENHAS)]


def demo_itens():
    itens = []
    for nome, texto in DEMO_ARQUIVOS:
        itens.extend(analisar(nome, texto))
    return itens


def demo():
    itens = demo_itens()
    inv = inventario(itens)
    p = plano(itens, "google", "proton")
    return {"de": p["de"], "para": p["para"],
            "total": inv["total"], "unicos": inv["unicos"],
            "duplicados": inv["duplicados"], "conflitos": inv["conflitos"],
            "bytes": inv["bytes"], "por_categoria": inv["por_categoria"],
            "titulos_duplicados": inv["titulos_duplicados"],
            "titulos_conflito": inv["titulos_conflito"],
            "malas": p["malas"], "contagem": p["contagem"],
            "segundos_estimados": p["segundos_estimados"],
            "passos": p["passos"],
            "itens": inv["itens"],
            "senhas_mascaradas": [i["campos"].get("senha")
                                  for i in inv["itens"]
                                  if i["categoria"] == "senhas"]}


def relatorio_demo(d=None):
    d = d or demo()
    linhas = [f"ARA 626 · Migração de Contas — embarque {d['de']} → {d['para']}",
              f"Inventário: {d['total']} itens, {d['unicos']} únicos, "
              f"{d['duplicados']} duplicado(s) {d['titulos_duplicados']}, "
              f"{d['conflitos']} em conflito {d['titulos_conflito']}, "
              f"{d['bytes']} bytes",
              "Malas por categoria:"]
    for m in d["malas"]:
        linhas.append(f"  {m['categoria']:<10} {m['itens']} item(ns) "
                      f"[{', '.join(m['formatos'])}] → {m['status']}: {m['nota']}")
    linhas.append(f"Plano: {d['contagem']} · tempo estimado "
                  f"{d['segundos_estimados']} s de transferência")
    linhas.append("Senhas só mascaradas: "
                  + ", ".join(d["senhas_mascaradas"]))
    linhas.append("Simulação local: nada foi enviado a serviço algum.")
    return "\n".join(linhas) + "\n"


def grafico_svg(d=None):
    d = d or demo()
    cats = sorted(d["por_categoria"].items())
    maior = max(v for _, v in cats)
    cores = {"direto": "#2e7d4f", "converter": "#c98a1b",
             "manual": "#8a4b9e", "sem-suporte": "#b03a3a"}
    status = {m["categoria"]: m["status"] for m in d["malas"]}
    partes = ['<svg xmlns="http://www.w3.org/2000/svg" width="820" height="460" '
              'viewBox="0 0 820 460">',
              '<rect width="820" height="460" fill="#f4ecd9"/>',
              '<text x="410" y="44" text-anchor="middle" font-family="Georgia,serif" '
              'font-size="24" fill="#3a2c1c">ARA 626 · Migração de Contas</text>',
              f'<text x="410" y="72" text-anchor="middle" font-family="Georgia,serif" '
              f'font-size="15" fill="#6b543a">malas da demo {d["de"]} → {d["para"]} '
              f'· {d["unicos"]} itens únicos</text>']
    for i, (cat, n) in enumerate(cats):
        y = 110 + i * 62
        w = int(430 * n / maior)
        partes.append(f'<text x="190" y="{y + 22}" text-anchor="end" '
                      f'font-family="Georgia,serif" font-size="16" '
                      f'fill="#3a2c1c">{cat}</text>')
        partes.append(f'<rect x="205" y="{y}" width="{w}" height="32" rx="6" '
                      f'fill="{cores[status[cat]]}"/>')
        partes.append(f'<text x="{215 + w}" y="{y + 22}" '
                      f'font-family="Georgia,serif" font-size="15" '
                      f'fill="#3a2c1c">{n} · {status[cat]}</text>')
    partes.append('<text x="410" y="432" text-anchor="middle" '
                  'font-family="Georgia,serif" font-size="13" fill="#6b543a">'
                  'verde direto · âmbar converter · roxo manual · '
                  'vermelho sem suporte no destino</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
