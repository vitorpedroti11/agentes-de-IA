#!/usr/bin/env python3
"""Audita um site e devolve métricas técnicas reais (não opinião) para `presenca.site.auditoria`.

Uso:
    python3 ferramentas/analisar_site.py https://exemplo.com.br
    python3 ferramentas/analisar_site.py https://exemplo.com.br --saida resultado.json

Dois níveis, automáticos:
  - Básico (sempre funciona, só biblioteca padrão): tempo de resposta, HTTPS,
    status HTTP, <title>, meta description, meta viewport.
  - Completo (só se o pacote `playwright` com Chromium estiver instalado neste
    ambiente): tempo real de carregamento no navegador, erros de console e
    teste de quebra de layout em largura de celular (375px).

O resultado sempre marca `metodo` para deixar claro qual nível rodou — isso
é o que diferencia dado confirmado de indício (ver seção 3 da metodologia).
Nunca inventa métrica: campo que não deu para medir fica `null`.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request


def _extrair(tag_re, html):
    m = tag_re.search(html)
    return m.group(1).strip() if m else None


def analisar_basico(url):
    resultado = {
        "url": url,
        "metodo": "básico (urllib)",
        "https": url.lower().startswith("https://"),
        "carregou": False,
        "status_http": None,
        "tempo_resposta_ms": None,
        "title": None,
        "meta_description": None,
        "tem_viewport_mobile": None,
        "erro": None,
    }
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (adspot-prospector/1.0)"})
    inicio = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            corpo = resp.read(500_000).decode("utf-8", errors="ignore")
            resultado["status_http"] = resp.status
            resultado["carregou"] = 200 <= resp.status < 400
    except urllib.error.HTTPError as e:
        resultado["status_http"] = e.code
        resultado["erro"] = f"HTTP {e.code}"
        return resultado
    except Exception as e:  # noqa: BLE001 - site fora do ar é resultado válido, não falha do script
        resultado["erro"] = type(e).__name__ + ": " + str(e)
        return resultado
    resultado["tempo_resposta_ms"] = round((time.monotonic() - inicio) * 1000)
    resultado["title"] = _extrair(re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S), corpo)
    resultado["meta_description"] = _extrair(
        re.compile(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)', re.I), corpo
    )
    resultado["tem_viewport_mobile"] = bool(
        re.search(r'<meta[^>]+name=["\']viewport["\']', corpo, re.I)
    )
    return resultado


def analisar_completo(url, basico):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return basico

    resultado = dict(basico)
    resultado["metodo"] = "completo (playwright)"
    erros_console = []
    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch()
            pagina = navegador.new_page(viewport={"width": 375, "height": 667})
            pagina.on("console", lambda msg: erros_console.append(msg.text) if msg.type == "error" else None)
            inicio = time.monotonic()
            pagina.goto(url, timeout=20000, wait_until="load")
            resultado["tempo_carregamento_navegador_ms"] = round((time.monotonic() - inicio) * 1000)
            largura_doc = pagina.evaluate("document.documentElement.scrollWidth")
            largura_tela = pagina.evaluate("document.documentElement.clientWidth")
            resultado["quebra_layout_mobile"] = bool(largura_doc and largura_tela and largura_doc > largura_tela + 5)
            resultado["erros_console"] = erros_console[:10]
            navegador.close()
    except Exception as e:  # noqa: BLE001 - mantém o resultado básico se o navegador falhar
        resultado["erro_playwright"] = type(e).__name__ + ": " + str(e)
    return resultado


def main():
    ap = argparse.ArgumentParser(description="Audita tempo de carregamento, HTTPS, SEO on-page e responsividade de um site.")
    ap.add_argument("url", help="URL do site (com http:// ou https://)")
    ap.add_argument("--saida", help="grava o resultado em um arquivo JSON em vez de só imprimir")
    args = ap.parse_args()

    url = args.url if re.match(r"^https?://", args.url, re.I) else "https://" + args.url
    basico = analisar_basico(url)
    resultado = analisar_completo(url, basico) if basico["carregou"] else basico

    saida = json.dumps(resultado, ensure_ascii=False, indent=2)
    print(saida)
    if args.saida:
        with open(args.saida, "w", encoding="utf-8") as f:
            f.write(saida)
        print(f"\ngravado em {args.saida}", file=sys.stderr)


if __name__ == "__main__":
    main()
