#!/usr/bin/env python3
"""Gera os lembretes (.ics) e o app (index.html) a partir de dados/rotina.json.

Uso: python3 scripts/gerar.py [caminho/rotina.json]
Saída: dist/minha-rotina.ics e dist/index.html
"""
import datetime as dt
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIAS_SEMANA = {"seg-sex": "MO,TU,WE,TH,FR", "seg-sab": "MO,TU,WE,TH,FR,SA"}


def esc(texto):
    return (texto.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def dobrar(linha):
    """Quebra linhas com mais de 75 bytes (RFC 5545)."""
    dados = linha.encode("utf-8")
    if len(dados) <= 75:
        return [linha]
    partes, atual = [], b""
    for ch in linha:
        b = ch.encode("utf-8")
        limite = 75 if not partes else 74
        if len(atual) + len(b) > limite:
            partes.append(atual.decode("utf-8"))
            atual = b""
        atual += b
    partes.append(atual.decode("utf-8"))
    return [partes[0]] + [" " + p for p in partes[1:]]


def data_br(iso):
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def primeiro_dia(inicio, regra):
    d = inicio
    limite = {"seg-sex": 4, "seg-sab": 5}.get(regra)
    if limite is not None:
        while d.weekday() > limite:
            d += dt.timedelta(days=1)
    return d


def gerar_ics(rot):
    cfg = rot["config"]
    tz = cfg["fuso"]
    inicio = dt.date.fromisoformat(cfg["inicio_lembretes"])
    agora = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    L = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//minha-rotina//PT-BR",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Minha rotina",
        f"X-WR-TIMEZONE:{tz}",
        "BEGIN:VTIMEZONE", f"TZID:{tz}", "BEGIN:STANDARD",
        "DTSTART:19700101T000000", "TZOFFSETFROM:-0300", "TZOFFSETTO:-0300",
        "TZNAME:-03", "END:STANDARD", "END:VTIMEZONE",
    ]

    def evento(uid, dia, hora, resumo, descricao, rrule, minutos=15):
        h, m = hora.split(":")
        L.extend([
            "BEGIN:VEVENT", f"UID:{uid}@minha-rotina", f"DTSTAMP:{agora}",
            f"DTSTART;TZID={tz}:{dia:%Y%m%d}T{h}{m}00",
            f"DURATION:PT{minutos}M", f"RRULE:{rrule}",
            f"SUMMARY:{esc(resumo)}", f"DESCRIPTION:{esc(descricao)}",
            "TRANSP:TRANSPARENT",
            "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:PT0M",
            f"DESCRIPTION:{esc(resumo)}", "END:VALARM", "END:VEVENT",
        ])

    BYDAY = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    for h in rot["horarios"]:
        if h["id"] == "treino" and rot.get("treinos"):
            # um evento por ficha, nos dias da semana dela
            for fid, f in rot["fichas"].items():
                dias = sorted(int(k) for k, v in rot["treinos"].items() if v == fid)
                dia = inicio
                while dia.isoweekday() not in dias:
                    dia += dt.timedelta(days=1)
                ex = [e["n"] + (f" ({e['o']})" if e.get("o") else "")
                      for b in f["blocos"] for e in b["ex"]]
                desc = (f"{f['metodo']}\n" + (f"Aquecimento: {f['aquecimento']}\n" if f.get("aquecimento") else "")
                        + "\n".join("• " + e for e in ex) + f"\n{f['cardio']}")
                regra = "FREQ=WEEKLY;BYDAY=" + ",".join(BYDAY[i - 1] for i in dias)
                evento(f"treino-{fid}", dia, h["hora"], f"Treino: {f['nome']}", desc,
                       regra, h.get("duracao", 15))
            continue
        itens = [rot["itens"][i] for i in h["itens"]]
        linhas = []
        for it in itens:
            fim = f" (até {data_br(it['fim'])})" if it.get("fim") else ""
            linhas.append(f"• {it['t']}{fim}\n  {it['d']}")
        descricao = "\n".join(linhas)
        if h["dias"] == "quinzenal":
            dia = dt.date.fromisoformat(h["ancora"])
            rrule = "FREQ=WEEKLY;INTERVAL=2;BYDAY=WE"
        elif h["dias"] in DIAS_SEMANA:
            dia = primeiro_dia(inicio, h["dias"])
            rrule = f"FREQ=WEEKLY;BYDAY={DIAS_SEMANA[h['dias']]}"
        else:
            dia = inicio
            rrule = "FREQ=DAILY"
        fins = [it.get("fim") for it in itens]
        if fins and all(fins):
            fim = dt.date.fromisoformat(max(fins)) + dt.timedelta(days=1)
            # 23:59:59 em -03:00 = 02:59:59 UTC do dia seguinte
            rrule += f";UNTIL={fim:%Y%m%d}T025959Z"
        evento(h["id"], dia, h["hora"], h["aviso"], descricao, rrule,
               h.get("duracao", 15))

    n = len(rot["agua"])
    copo = rot["config"]["meta_agua_ml"] // n
    for i, hora in enumerate(rot["agua"], 1):
        evento(f"agua{i}", inicio, hora, f"Beber água: {copo} ml ({i}/{n})",
               f"Meta do dia: {rot['config']['meta_agua_ml'] / 1000:g} L",
               "FREQ=DAILY", 5)

    L.append("END:VCALENDAR")
    saida = []
    for linha in L:
        saida.extend(dobrar(linha))
    return "\r\n".join(saida) + "\r\n"


def main():
    origem = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "dados/rotina.json"
    rot = json.loads(origem.read_text(encoding="utf-8"))
    dist = RAIZ / "dist"
    dist.mkdir(exist_ok=True)
    ics = gerar_ics(rot)
    (dist / "minha-rotina.ics").write_text(ics, encoding="utf-8", newline="")
    modelo = (RAIZ / "app/template.html").read_text(encoding="utf-8")
    js = lambda v: json.dumps(v, ensure_ascii=False).replace("<", "\\u003c")
    html = (modelo.replace("/*ROTINA*/null", js(rot))
            .replace("/*ICS*/null", js(ics)))
    (dist / "index.html").write_text(html, encoding="utf-8")
    import shutil
    if (RAIZ / "app/img").is_dir():
        shutil.copytree(RAIZ / "app/img", dist / "img", dirs_exist_ok=True)
    print(f"ok: {ics.count('BEGIN:VEVENT')} lembretes, app {len(html) // 1024} KB")


if __name__ == "__main__":
    main()
