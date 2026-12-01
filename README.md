# Agentes de IA — Adspot

Agentes do Claude Code da Adspot, montados no padrão de quatro arquivos: **agente, método, estado e memória**.

## ADSPOT AI — central única

`central/adspot-ai.html` é uma página central que reúne os agentes já existentes num só lugar — Dashboard, Agente de Prospecção, Agente de Criação de Conteúdo, Clientes e Configurações, com menu lateral no computador e menu hambúrguer no celular. Ela **não recria nem altera nenhum agente**: cada agente abre dentro da central com a própria interface e os próprios dados (via iframe), exatamente como já funcionava sozinho. Clientes hoje só redireciona para a área de clientes que já existe dentro do Conteúdo Adspot. Configurações é só uma estrutura inicial, ainda sem funcionalidade. Há também 3 cards "Em breve" (Atendimento, Métricas, Financeiro) só para mostrar que a central já está preparada para receber novos agentes no futuro — nenhum deles foi desenvolvido.

### Como abrir
**Online (recomendado):** a central fica publicada no Cloudflare Pages, atrás de login restrito (Cloudflare Access). Funciona de qualquer lugar — Wi‑Fi, 4G/5G, computador ou celular — sem precisar do computador ligado. Link e detalhes de acesso: ver mensagem fixada / última publicação no chat.

**Local (sem internet):** abra `central/adspot-ai.html` direto no navegador (duplo clique ou `Ctrl/Cmd+O`). Para acessar pelo celular na mesma rede, sirva a pasta do repositório localmente:
```
python3 -m http.server 8000   # rodar na raiz do repositório
```
e abrir, no navegador do celular (mesma rede Wi‑Fi), `http://<IP do computador>:8000/central/adspot-ai.html`.

### Publicação online (Cloudflare)
O site é 100% estático (HTML/JS/Python só localmente, sem lógica de servidor) — por isso é publicado como **assets estáticos no Cloudflare** (projeto "agentes-de-ia" em Workers & Pages), sem nenhum código de servidor: `wrangler.toml` só aponta a raiz do repositório como pasta de arquivos (`[assets] directory = "."`). Fluxo:
- O projeto está conectado ao repositório do GitHub; todo `git push` na branch de produção gera um novo deploy automático, sem precisar de nenhuma máquina ligada.
- `_redirects` faz a raiz do domínio (`/`) abrir `central/adspot-ai.html` direto — link único.
- `_headers` e `robots.txt` deixam o site fora de buscadores e com cabeçalhos básicos de segurança.
- O acesso é restrito por **Cloudflare Access** (login só para o e-mail autorizado) — nenhuma chave de API ou token fica exposta no frontend (o projeto não usa nenhuma).
- Preparado para futuramente trocar o domínio `*.workers.dev` por `ai.adspot.com.br` nas configurações do projeto no Cloudflare (aba Domains), sem mudar nada no repositório.

### Regenerar
Sempre que uma prospecção nova for gerada (`gerar_html.py`) ou o painel de conteúdo for atualizado (`gerar_conteudo_html.py`), rode de novo:
```
python3 ferramentas/gerar_central.py
```
Isso só lê os `.html` que os dois agentes já geram — não mexe em nenhum `.json` de origem nem nos templates dos agentes.

### Adicionar um novo agente no futuro
1. Criar o agente normalmente (padrão dos 4 arquivos) com sua própria entrega em HTML.
2. Em `ferramentas/gerar_central.py`, adicionar uma função que leia essa entrega (como `dados_conteudo()` já faz) e inclua os dados no `manifesto`.
3. Em `ferramentas/modelo-central.html`, trocar um dos cards "Em breve" por um card real (mesmo padrão dos dois já existentes) e adicionar a view/iframe dele.
4. Rodar `python3 ferramentas/gerar_central.py` de novo.

| Peça | Prospector Adspot | Conteúdo Adspot |
|---|---|---|
| O agente | `.claude/agents/prospector-adspot.md` | `.claude/agents/conteudo-adspot.md` |
| O método | `metodologia/prospeccao.md` | `metodologia/conteudo.md` |
| O estado | `clientes/adspot/oferta.md` | `clientes/adspot/conteudo/<cliente>/cliente.json` (um por cliente da agência) |
| A memória | `.claude/agent-memory/prospector-adspot/MEMORY.md` | `.claude/agent-memory/conteudo-adspot/MEMORY.md` |
| Ferramentas | `ferramentas/consulta_cnpj.py`, `ferramentas/analisar_site.py`, `ferramentas/listar_leads_anteriores.py`, `ferramentas/gerar_html.py`, `ferramentas/enviar_adspot_prospect.py`, `ferramentas/modelo-prospeccao.html` | `ferramentas/gerar_conteudo_html.py`, `ferramentas/modelo-conteudo.html` |

## Prospector Adspot

Encontra restaurantes, colégios, salões de beleza, estética, dentistas e psicólogos com presença digital fraca, identifica o dono pelo CNPJ (quadro de sócios), pontua pelo ICP, recomenda **Site (R$ 1.000–1.500)** ou **Pacote Inicial (R$ 1.500/mês × 3)** e escreve a primeira abordagem. A entrega é uma página HTML feita para o celular, com filtros, status de cada lead, mensagens prontas para abrir no WhatsApp ou no Direct e cópia da lista para planilha.

### Como usar
No Claude Code, dentro deste repositório:

```
@prospector-adspot prospecte 10 leads de colégios e dentistas no bairro X, cidade Y
```

O resultado fica em `clientes/adspot/prospeccoes/` (um `.json` e um `.html`). A página é feita primeiro para o celular: botões de WhatsApp, Direct e Ligar em cada lead. Para abrir no telefone, o agente publica a lista como página privada no claude.ai e entrega o link.
Veja o formato em `clientes/adspot/prospeccoes/exemplo-ficticio.html` (dados fictícios).

### Ferramentas avulsas
```
python3 ferramentas/consulta_cnpj.py 12.345.678/0001-90     # dados da Receita + sócios + decisor sugerido
python3 ferramentas/analisar_site.py https://site-do-lead.com.br         # tempo de resposta, HTTPS, SEO on-page, responsividade
python3 ferramentas/listar_leads_anteriores.py --nicho dentista          # evita repetir empresa/CNPJ já prospectado
python3 ferramentas/gerar_html.py <prospeccao>.json         # gera a página visual
python3 ferramentas/gerar_html.py <prospeccao>.json --pagina saida.html   # + versão para publicar (celular)
python3 ferramentas/enviar_adspot_prospect.py <prospeccao>.json            # manda os leads para o AdSpot Prospect
python3 ferramentas/enviar_adspot_prospect.py --todos --simular            # mostra o que iria, sem enviar
```

### Ligação com o AdSpot Prospect
O agente envia cada lead para https://adspot-prospect.pages.dev (aba **Buscar empresas → Achados pelo agente**). O envio precisa da chave do agente, que **nunca** vai para este repositório (ele é público). Use uma das opções:
- **Sessão na nuvem do Claude Code:** guarde a chave como segredo de rede do ambiente para o host `adspot-prospect.pages.dev` (cabeçalho `Authorization`, prefixo `Bearer`). O proxy coloca a chave sozinho e o script não precisa saber dela. Libere também o host `adspot-prospect.pages.dev` na rede do ambiente, se ela for limitada.
- **No seu computador:** `mkdir -p ~/.config/adspot && nano ~/.config/adspot/agent_key` (cole a chave e salve), ou a variável `ADSPOT_AGENT_KEY`.
Só usam a biblioteca padrão do Python 3 (`analisar_site.py` usa Playwright automaticamente só se já estiver instalado no ambiente — sem isso, cai sozinho num modo básico com métrica real mesmo assim).

### Antes da primeira rodada
Preencha em `clientes/adspot/oferta.md`: região de atuação, Instagram/WhatsApp da Adspot, cases e se a verba de anúncio está inclusa no pacote.

### Refinamento
Toda correção vira regra escrita: fato da Adspot → `oferta.md`; método → `metodologia/prospeccao.md`; jeito do agente trabalhar → memória do agente.

## Conteúdo Adspot

Cadastra clientes da agência com o perfil completo de marca (segmento, produtos, público, diferenciais, objetivos, tom de voz, identidade visual, palavras a usar/evitar, informações importantes) e usa esse perfil sempre que aquele cliente for selecionado. Cria posts, carrosséis, Reels, stories, legendas e roteiros; monta e desenvolve semanas e meses de conteúdo balanceados pelos sete pilares (autoridade, educação, engajamento, branding, prova social, vendas, conversão); mantém banco de ideias e histórico por cliente para nunca repetir gancho, tema ou CTA. A entrega é um painel único em HTML, no mesmo padrão visual do prospector, com Dashboard, Clientes, Criar Conteúdo, Criar Semana, Planejamento, Banco de Ideias e Histórico.

### Como usar
```
@conteudo-adspot cadastre o cliente <nome> com [perfil...]
@conteudo-adspot crie um reel para <cliente> sobre [tema]
@conteudo-adspot crie uma semana para <cliente> com 3 posts, 2 reels e stories de segunda a sexta
@conteudo-adspot desenvolva a semana completa / desenvolva o conteúdo de <dia>
@conteudo-adspot planejamento mensal de <mês> para <cliente>
@conteudo-adspot me dê 20 ideias de reels para <cliente>
```

O resultado fica em `clientes/adspot/conteudo/<cliente>/cliente.json` (um por cliente) e no painel único `clientes/adspot/conteudo/painel.html`, que junta todos os clientes. Veja o formato em `clientes/adspot/conteudo/studio-bela-exemplo/cliente.json` (dados fictícios).

**Importante:** o painel HTML não gera conteúdo sozinho — é o agente, aqui no chat, quem escreve. Os botões "🪄" do painel montam o pedido certo e copiam para você colar na conversa com o `@conteudo-adspot`; depois que o agente responde, ele já grava o resultado no `cliente.json` e regenera o painel. O painel guarda no navegador (localStorage) o cliente selecionado, aprovações e cadastros feitos direto na tela — cadastro feito só na tela precisa ser confirmado ao agente para virar arquivo no repositório (o botão "Copiar JSON do cliente" existe para isso).

### Ferramentas avulsas
```
python3 ferramentas/gerar_conteudo_html.py                                 # junta clientes/adspot/conteudo/*/cliente.json no painel
python3 ferramentas/gerar_conteudo_html.py --pagina saida.html             # + versão para publicar (celular)
```
Só usa a biblioteca padrão do Python 3.

### Refinamento
Fato de um cliente específico → dentro do `cliente.json` dele; método (pilares, formatos, regras de repetição) → `metodologia/conteudo.md`; jeito do agente trabalhar → memória do agente.
