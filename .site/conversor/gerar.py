#!/usr/bin/env python3
"""Gera as notas do vault a partir de .site/omnibus.json (cópia do Google Docs).

Uso: python3 .site/conversor/gerar.py   (rodar na raiz do vault)

- Cada aba do Omnibus vira uma nota; abas com sub-abas viram pastas.
- As notas de .site/extras.yaml completam o que não tem aba.
- Os nomes citados no texto viram [[links]] (primeira menção em cada nota).
- Só mexe nos arquivos que ele mesmo gerou (lista em .site/gerados.json).
  A pasta Extras/ e qualquer nota criada à mão ficam intactas.
"""
import json, os, re, sys

import yaml

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SITE = os.path.join(RAIZ, ".site")
INDICE = "index"
TITULO_INDICE = "Domínio dos Monarcas"

cfg = yaml.safe_load(open(os.path.join(SITE, "extras.yaml"), encoding="utf-8")) or {}
omni = json.load(open(os.path.join(SITE, "omnibus.json"), encoding="utf-8"))

PASTAS = cfg.get("pastas") or {}
NOMES = cfg.get("nomes") or {}
APELIDOS = cfg.get("apelidos") or {}
TAGS = cfg.get("tags_por_pasta") or {}


# ---------- Google Docs -> Markdown ----------
def runs_md(runs):
    s = ""
    for r in runs:
        c = r["t"].replace("\x0b", "\n").replace("\n", "")
        if not c.strip():
            s += c
            continue
        lead = len(c) - len(c.lstrip())
        trail = len(c) - len(c.rstrip())
        core = c.strip()
        if r.get("b") and r.get("i"):
            core = f"***{core}***"
        elif r.get("b"):
            core = f"**{core}**"
        elif r.get("i"):
            core = f"*{core}*"
        s += c[:lead] + core + (c[len(c) - trail:] if trail else "")
    return s


def aba_md(paragrafos):
    linhas = []
    primeiro = True
    for p in paragrafos:
        plano = "".join(r["t"] for r in p["r"]).strip()
        txt = runs_md(p["r"]).strip()
        st = p.get("s", "NORMAL_TEXT")
        if not plano:
            linhas.append("")
            continue
        if plano == "…":
            continue
        if st.startswith("HEADING") or st in ("TITLE", "SUBTITLE"):
            nivel = {"TITLE": 1, "SUBTITLE": 2}.get(st) or int(st[-1])
            h = re.sub(r"\*+", "", txt).strip()
            if nivel == 1 and primeiro:
                primeiro = False  # o título da página vem do nome da nota
                continue
            if len(h) > 90:  # texto corrido formatado como título no Docs
                linhas += [txt.replace("\n", " "), ""]
            else:
                linhas += ["#" * nivel + " " + h, ""]
        elif p.get("l"):
            linhas.append("- " + txt.replace("\n", " "))
        else:
            linhas += [txt, ""]
        primeiro = False
    md = "\n".join(linhas)
    return re.sub(r"\n{3,}", "\n\n", md).strip()


# ---------- montar a lista de notas ----------
notas = {}  # nome -> dict(pasta, md, apelidos, tags)


def nome_da_aba(titulo):
    if titulo in NOMES:
        return NOMES[titulo]
    return titulo.split(",")[0].replace(":", " -").strip()


def tag_da_pasta(pasta):
    return TAGS.get(pasta.split("/")[0]) if pasta else None


def adicionar(nome, pasta, md, apelidos=(), subtitulo=None):
    if nome in notas:
        nome = f"{nome} ({pasta.split('/')[-1]})"
    if subtitulo:
        md = f"*{subtitulo}*\n\n{md}".strip()
    tag = tag_da_pasta(pasta)
    notas[nome] = dict(pasta=pasta, md=md, apelidos=list(apelidos), tags=[tag] if tag else [])


def visitar(aba, pasta):
    titulo = aba["titulo"].strip()
    md = aba_md(aba["paragrafos"])
    filhas = aba.get("filhas") or []
    if filhas:
        sub = PASTAS.get(titulo, titulo) if not pasta else f"{pasta}/{titulo}"
        if md:  # a própria aba também tem texto
            nome = nome_da_aba(titulo)
            adicionar(nome, sub, md, subtitulo=titulo if "," in titulo else None)
        for f in filhas:
            visitar(f, sub)
    else:
        destino = pasta or PASTAS.get(titulo, "")
        nome = nome_da_aba(titulo)
        adicionar(nome, destino, md, subtitulo=titulo if "," in titulo else None)


for aba in omni["abas"]:
    visitar(aba, "")

for e in cfg.get("notas_extras") or []:
    if e["nome"] in notas:
        continue  # já existe uma aba com esse nome no Docs
    adicionar(e["nome"], e["pasta"], e.get("texto", ""), e.get("apelidos", []))

for nome, ap in APELIDOS.items():
    if nome in notas:
        notas[nome]["apelidos"] = list(dict.fromkeys(notas[nome]["apelidos"] + list(ap)))

# arcos em sequência (a pasta da aba "Omnibus")
pasta_arcos = PASTAS.get("Omnibus", "Arcos")
arcos = [n for n, v in notas.items() if v["pasta"] == pasta_arcos]
for i, n in enumerate(arcos):
    partes = []
    if i > 0:
        partes.append(f"← [[{arcos[i-1]}]]")
    partes.append(f"[[{INDICE}|Índice]]")
    if i < len(arcos) - 1:
        partes.append(f"[[{arcos[i+1]}]] →")
    notas[n]["md"] += "\n\n---\n\n" + " · ".join(partes)

# ---------- links automáticos ----------
termos = {}
for n, v in notas.items():
    termos[n] = [n] + v["apelidos"]
ordem = sorted(termos, key=lambda alvo: -max(len(t) for t in termos[alvo]))
W = r"[\w'’]"


def linkar(nome, md):
    partes = re.split(r"(\[\[.*?\]\])", md)
    for alvo in ordem:
        if alvo == nome:
            continue
        melhor = None
        for k in range(0, len(partes), 2):
            seg = partes[k]
            for t in termos[alvo]:
                for m in re.finditer(rf"(?<!{W}){re.escape(t)}(?!{W})", seg):
                    ini = seg.rfind("\n", 0, m.start()) + 1
                    if seg[ini:ini + 1] == "#":
                        continue
                    chave = (k, m.start(), -len(t))
                    if melhor is None or chave < melhor[0]:
                        melhor = (chave, k, m)
                    break
            if melhor and melhor[1] == k:
                break
        if melhor:
            _, k, m = melhor
            seg = partes[k]
            link = f"[[{alvo}]]" if m.group() == alvo else f"[[{alvo}|{m.group()}]]"
            partes[k:k + 1] = [seg[:m.start()], link, seg[m.end():]]
    return "".join(partes)


for n, v in notas.items():
    v["md"] = linkar(n, v["md"])

# ---------- índice ----------
por_pasta = {}
for n, v in notas.items():
    por_pasta.setdefault(v["pasta"], []).append(n)
ind = ["Mapa da campanha, a partir do Omnibus.", "", "## Arcos", ""] + [f"- [[{n}]]" for n in arcos]
for p in sorted(por_pasta):
    if p == pasta_arcos:
        continue
    ind += ["", f"## {p.split('/')[-1]}", ""] + [f"- [[{n}]]" for n in sorted(por_pasta[p])]


# ---------- gravar ----------
def seguro(n):
    return re.sub(r'[\\/:*?"<>|]', "-", n)


def frontmatter(v, titulo=None):
    fm = ["---"]
    if titulo:
        fm.append(f'title: "{titulo}"')
    if v.get("apelidos"):
        fm.append("aliases:")
        fm += [f'  - "{a}"' for a in dict.fromkeys(v["apelidos"])]
    if v.get("tags"):
        fm.append("tags:")
        fm += [f"  - {t}" for t in v["tags"]]
    fm.append("---")
    return "\n".join(fm)


arquivos = {}
for n, v in notas.items():
    caminho = os.path.join(v["pasta"], seguro(n) + ".md") if v["pasta"] else seguro(n) + ".md"
    arquivos[caminho] = frontmatter(v) + "\n\n" + v["md"].strip() + "\n"
arquivos[INDICE + ".md"] = frontmatter({"apelidos": ["Home", "Omnibus"], "tags": ["índice"]}, TITULO_INDICE) + "\n\n" + "\n".join(ind) + "\n"

manifesto = os.path.join(SITE, "gerados.json")
antigos = set(json.load(open(manifesto))) if os.path.exists(manifesto) else set()
mudou = 0
for caminho, texto in arquivos.items():
    p = os.path.join(RAIZ, caminho)
    if os.path.exists(p) and open(p, encoding="utf-8").read() == texto:
        continue
    os.makedirs(os.path.dirname(p) or RAIZ, exist_ok=True)
    open(p, "w", encoding="utf-8").write(texto)
    mudou += 1
removidos = 0
for caminho in sorted(antigos - set(arquivos)):
    p = os.path.join(RAIZ, caminho)
    if os.path.exists(p):
        os.remove(p)
        removidos += 1
        pasta = os.path.dirname(p)
        while pasta != RAIZ and os.path.isdir(pasta) and not os.listdir(pasta):
            os.rmdir(pasta)
            pasta = os.path.dirname(pasta)
json.dump(sorted(arquivos), open(manifesto, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(arquivos)} notas; {mudou} criadas ou alteradas; {removidos} removidas.")
