#!/usr/bin/env python3
"""Envia os canais dos leads de uma prospecção para o AdSpot Prospect.

Cada lead com CNPJ vira um item em POST /_api/agente/canais: Instagram da
empresa, perfil no Google Maps, site e LinkedIn da empresa, mais os dados da
empresa (nome, cidade, WhatsApp, nota, oferta). No site, o lead aparece em
"Achados pelo agente", com botões que abrem direto cada perfil.

Uso:
    python3 ferramentas/enviar_adspot_prospect.py clientes/adspot/prospeccoes/<arquivo>.json
    python3 ferramentas/enviar_adspot_prospect.py --todos          # todas as prospecções
    python3 ferramentas/enviar_adspot_prospect.py <json> --simular # mostra o que iria, sem enviar

Chave do agente (nunca gravar no repositório, que é público):
    1. variável de ambiente ADSPOT_AGENT_KEY; ou
    2. arquivo ~/.config/adspot/agent_key; ou
    3. nenhuma: numa sessão na nuvem do Claude Code com o segredo de rede
       configurado para adspot-prospect.pages.dev, o proxy coloca a chave sozinho.

Só envia o que o lead já tem com fonte: não procura nada e não inventa link.
Só usa biblioteca padrão do Python.
"""
import argparse
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.request

URL_PADRAO = "https://adspot-prospect.pages.dev"
PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "clientes", "adspot", "prospeccoes")
FONTE = "prospector-adspot"

# Mesmas regras que o site aplica (functions/_api, CHANNEL_RULES).
REGRAS = {
    "instagram": re.compile(r"^https://(www\.)?instagram\.com/[A-Za-z0-9_.]{1,30}/?$"),
    "linkedin": re.compile(r"^https://([a-z]{2,3}\.)?(www\.)?linkedin\.com/(company|school)/[^\s?#]{1,120}/?$"),
    "google_perfil": re.compile(r"^https://((www\.)?google\.[a-z.]{2,6}/maps/|maps\.google\.[a-z.]{2,6}/|maps\.app\.goo\.gl/|g\.page/|goo\.gl/maps/|g\.co/kgs/)\S{1,500}$"),
    "website": re.compile(r"^https?://[a-z0-9.-]+\.[a-z]{2,}(/\S{0,300})?$", re.I),
}
# Endereços que não são o site da própria empresa.
NAO_E_SITE = ("instagram.com", "facebook.com", "wa.me", "whatsapp.com", "google.", "goo.gl", "linkedin.com",
              "linktr.ee", "tiktok.com", "youtube.com", "ifood.com.br")
SEM_VALOR = ("", "não encontrado", "nao encontrado", "não confirmado", "nao confirmado", "inexistente", "n/a", "-")


def limpar_cnpj(v):
    return re.sub(r"[^0-9A-Z]", "", str(v or "").upper())


def normalizar(tipo, v):
    if not isinstance(v, str):
        return None
    s = v.strip()
    if s.lower() in SEM_VALOR:
        return None
    if tipo == "website":
        m = re.search(r"(https?://)?[a-z0-9][a-z0-9.-]*\.[a-z]{2,}(/[^\s,;]*)?", s, re.I)  # "x.com.br e y.com.br" -> o primeiro
        if not m:
            return None
        s = m.group(0)
        if not s.lower().startswith("http"):
            s = "https://" + s
        if any(d in s.lower() for d in NAO_E_SITE):
            return None
    if tipo == "instagram":
        if re.fullmatch(r"@?[A-Za-z0-9_.]{1,30}", s):
            s = f"https://www.instagram.com/{s.lstrip('@')}/"
        s = re.sub(r"^https?://(www\.)?instagram\.com/", "https://www.instagram.com/", s).split("?")[0]
    if tipo != "website" and s.startswith("http://"):
        s = "https://" + s[7:]
    return s if REGRAS[tipo].match(s) else None


def linkedin_da_empresa(lead):
    """LinkedIn só se for página de empresa (/company/ ou /school/) citada nas fontes do lead."""
    candidatos = [((lead.get("presenca") or {}).get("linkedin") or {}).get("url")] + list(lead.get("fontes") or [])
    for u in candidatos:
        v = normalizar("linkedin", u) if isinstance(u, str) else None
        if v:
            return v
    return None


def cidade_uf(lead, prosp):
    """Cidade/UF pelo endereço do CNPJ; senão pelo bairro ("Centro, Divinópolis/MG"); senão pela prospecção."""
    for texto in ((lead.get("cnpj") or {}).get("endereco"), lead.get("bairro"), prosp.get("cidade")):
        achados = re.findall(r"([A-Za-zÀ-ÿ' .]{2,40}?)\s*[-/]\s*([A-Z]{2})\b", str(texto or ""))
        if achados:
            cidade, uf = achados[-1]
            cidade = re.sub(r"^(.*\b(em|de|na|no)\s+)", "", cidade.strip(" ,.").split(",")[-1].strip())
            return cidade, uf
    return None, None


def empresa_do_lead(lead, prosp, pagina=None):
    """Dados para o site mostrar a empresa mesmo fora da base carregada nele (só dados da empresa, nada pessoal)."""
    c = lead.get("cnpj") or {}
    contato = lead.get("contato") or {}
    produto = lead.get("produto") or {}
    cidade, uf = cidade_uf(lead, prosp)
    cnae = str(c.get("cnae") or "")
    cep = re.search(r"\d{2}\.?\d{3}-?\d{3}", str(c.get("endereco") or ""))
    resumo = ". ".join(str(x).rstrip(". ") for x in [lead.get("gancho"), produto.get("justificativa") and f"Por que {produto.get('recomendado', 'a oferta')}: {produto['justificativa']}"] if x)
    e = {
        "razao_social": c.get("razao_social"), "nome_fantasia": lead.get("nome_fantasia"), "cidade": cidade, "uf": uf,
        "bairro": str(lead.get("bairro") or "").split(",")[0].strip() or None, "endereco": c.get("endereco"),
        "cep": re.sub(r"\D", "", cep.group(0)) if cep else None,
        "whatsapp": contato.get("whatsapp") if re.search(r"\d{8}", re.sub(r"\D", "", str(contato.get("whatsapp") or ""))) else None,
        "email": contato.get("email") if contato.get("email") and contato.get("email_fonte") else None,
        "cnae": re.sub(r"\D", "", cnae.split(" ")[0]) or None, "cnae_descricao": cnae.split(" - ", 1)[1].strip() if " - " in cnae else None,
        "porte": next((x for x in re.findall(r"[A-Za-z]+", str(c.get("porte") or "").upper()) if x in ("ME", "MEI", "EPP", "DEMAIS")), None), "data_inicio": c.get("abertura"), "capital_social": c.get("capital_social"), "nicho": lead.get("nicho"),
        "score": lead.get("score"), "prioridade": lead.get("prioridade"), "produto": produto.get("recomendado"), "resumo": resumo or None,
        "pagina": pagina,
    }
    return {k: v for k, v in e.items() if v not in (None, "")}


def itens_da_prospeccao(dados, pagina=None):
    p = dados.get("prospeccao") or {}
    if p.get("demonstracao"):
        return [], [("(arquivo)", "prospecção de demonstração, nada enviado")]
    itens, pulados = [], []
    for lead in dados.get("leads") or []:
        nome = lead.get("nome_fantasia") or lead.get("id") or "?"
        cnpj = limpar_cnpj((lead.get("cnpj") or {}).get("numero"))
        if not re.fullmatch(r"[0-9A-Z]{12}\d{2}", cnpj) or cnpj == cnpj[0] * 14:
            pulados.append((nome, "sem CNPJ válido"))
            continue
        pres = lead.get("presenca") or {}
        site = pres.get("site") or {}
        item = {"cnpj": cnpj, "fonte": FONTE}
        canais = {
            "instagram": normalizar("instagram", (pres.get("instagram") or {}).get("url")),
            "google_perfil": normalizar("google_perfil", (pres.get("google") or {}).get("url")),
            "website": None if str(site.get("status", "")).lower() in ("inexistente", "não confirmado", "nao confirmado")
            else normalizar("website", site.get("url")),
            "linkedin": linkedin_da_empresa(lead),
        }
        item.update({k: v for k, v in canais.items() if v})
        item["empresa"] = empresa_do_lead(lead, p, pagina)
        conf = str(lead.get("confianca_geral") or "").split()[0:1]
        if conf:
            item["confianca"] = conf[0].strip("—-").lower().replace("media", "média")
        itens.append(item)
    return itens, pulados


def ler_chave():
    k = os.environ.get("ADSPOT_AGENT_KEY", "").strip()
    if k:
        return k
    caminho = os.path.expanduser("~/.config/adspot/agent_key")
    if os.path.exists(caminho):
        return open(caminho, encoding="utf-8").read().strip()
    return None


def enviar(url, itens, chave):
    corpo = json.dumps({"itens": itens}).encode("utf-8")
    req = urllib.request.Request(url.rstrip("/") + "/_api/agente/canais", data=corpo, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "prospector-adspot/1.0"})
    if chave:
        req.add_header("Authorization", f"Bearer {chave}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        texto = e.read().decode("utf-8", "replace")[:300]
        if e.code == 401:
            sys.exit("Erro 401: chave do agente ausente ou errada. Defina ADSPOT_AGENT_KEY, grave a chave em "
                     "~/.config/adspot/agent_key ou configure o segredo de rede do ambiente (ver README).")
        sys.exit(f"Erro {e.code} do site: {texto}")
    except urllib.error.URLError as e:
        sys.exit(f"Não consegui acessar {url}: {e.reason}. Na nuvem, libere o host adspot-prospect.pages.dev na rede do ambiente.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arquivos", nargs="*", help="JSON(s) de prospecção")
    ap.add_argument("--todos", action="store_true", help="enviar todas as prospecções da pasta")
    ap.add_argument("--simular", action="store_true", help="só mostrar o que seria enviado")
    ap.add_argument("--url", default=os.environ.get("ADSPOT_URL", URL_PADRAO))
    ap.add_argument("--pagina", help="link da página publicada da prospecção (aparece no site como 'análise completa')")
    a = ap.parse_args()

    arquivos = sorted(glob.glob(os.path.join(PASTA, "*.json"))) if a.todos else a.arquivos
    if not arquivos:
        ap.error("informe um JSON de prospecção ou use --todos")

    por_cnpj = {}  # o mesmo CNPJ em várias listas vai uma vez só, com os dados da lista mais recente
    for f in arquivos:
        with open(f, encoding="utf-8") as fh:
            itens, pulados = itens_da_prospeccao(json.load(fh), a.pagina if len(arquivos) == 1 else None)
        print(f"{os.path.basename(f)}: {len(itens)} lead(s), {len(pulados)} pulado(s)")
        for nome, motivo in pulados:
            print(f"   - pulado: {nome} ({motivo})")
        for it in itens:
            por_cnpj.pop(it["cnpj"], None)
            por_cnpj[it["cnpj"]] = it
    todos = list(por_cnpj.values())

    if a.simular or not todos:
        print(json.dumps({"itens": todos}, ensure_ascii=False, indent=2))
        print(f"\n{len(todos)} empresa(s) {'seriam enviadas' if todos else 'para enviar'}.")
        return

    gravados, ignorados = 0, []
    for i in range(0, len(todos), 500):
        r = enviar(a.url, todos[i:i + 500], ler_chave())
        gravados += r.get("gravados", 0)
        ignorados += r.get("ignorados", [])
    print(f"\nEnviado ao AdSpot Prospect: {gravados} empresa(s) gravada(s).")
    for ig in ignorados:
        print(f"   - recusado: {ig.get('cnpj')} ({ig.get('motivo')})")


if __name__ == "__main__":
    main()
