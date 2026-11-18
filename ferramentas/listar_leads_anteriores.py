#!/usr/bin/env python3
"""Lista, de forma determinística, todo lead e descarte já registrado — para não repetir
empresa/CNPJ/cidade numa prospecção nova. Lê, não decide: a decisão de repetir ou não
continua sendo do agente, mas a lista deixa de depender de memória.

Uso:
    python3 ferramentas/listar_leads_anteriores.py                       # tudo
    python3 ferramentas/listar_leads_anteriores.py --nicho dentista      # só um nicho
    python3 ferramentas/listar_leads_anteriores.py --cidade guarulhos    # busca por texto na cidade/região
"""
import argparse
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "clientes/adspot/prospeccoes"


def carregar_tudo():
    itens = []
    for arquivo in sorted(PASTA.glob("*.json")):
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        p = dados.get("prospeccao") or {}
        contexto = {"arquivo": arquivo.name, "cidade": p.get("cidade", ""), "regiao": p.get("regiao", ""), "data": p.get("data", "")}
        for lead in dados.get("leads") or []:
            itens.append({
                **contexto, "status": "lead", "nome": lead.get("nome_fantasia", ""),
                "nicho": lead.get("nicho", ""), "cnpj": (lead.get("cnpj") or {}).get("numero", ""),
                "bairro": lead.get("bairro", ""),
            })
        for d in dados.get("descartados") or []:
            itens.append({
                **contexto, "status": "descartado", "nome": d.get("nome", ""),
                "nicho": d.get("nicho", ""), "cnpj": "", "bairro": "", "motivo": d.get("motivo", ""),
            })
    return itens


def main():
    ap = argparse.ArgumentParser(description="Lista leads e descartados já registrados, para checar duplicata antes de uma prospecção nova.")
    ap.add_argument("--nicho", help="filtra por nicho exato")
    ap.add_argument("--cidade", help="filtra por texto contido em cidade ou região (sem acentuar, case-insensitive)")
    args = ap.parse_args()

    itens = carregar_tudo()
    if args.nicho:
        itens = [i for i in itens if i["nicho"] == args.nicho]
    if args.cidade:
        alvo = args.cidade.lower()
        itens = [i for i in itens if alvo in i["cidade"].lower() or alvo in i["regiao"].lower()]

    if not itens:
        print("Nenhum lead/descarte encontrado com esse filtro — pode prospectar sem risco de repetir.")
        return

    print(f"{len(itens)} registro(s) já existente(s):\n")
    for i in itens:
        cnpj = f" · CNPJ {i['cnpj']}" if i.get("cnpj") else ""
        motivo = f" · motivo: {i['motivo']}" if i.get("motivo") else ""
        print(f"[{i['status']:>10}] {i['nome']} — {i['nicho']} — {i['cidade']}{cnpj}{motivo}  ({i['arquivo']})")


if __name__ == "__main__":
    main()
