"""Baixa os feeds RSS e grava noticias.json."""
import html, json, re, unicodedata, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

# (fonte, endereço) - edite à vontade
FEEDS = [
    ("G1", "https://g1.globo.com/rss/g1/economia/"),
    ("InfoMoney", "https://www.infomoney.com.br/feed/"),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml"),
    ("G1", "https://g1.globo.com/rss/g1/"),
    ("BBC Brasil", "https://feeds.bbci.co.uk/portuguese/rss.xml"),
]

# Só entra a notícia que ajuda numa decisão do Painel Brasil. A primeira regra que casar vale.
# Os termos são escritos sem acento e em minúsculas - edite à vontade.
DECISOES = [
    ("Emprego e renda", r"desemprego|empregos?|caged|salario minimo|salarios?|inss|aposentadorias?|fgts|bolsa familia|pis.?pasep|seguro.desemprego|imposto de renda|restituicao|demissoes|layoffs?"),
    ("Dívidas e crédito", r"dividas?|endividamento|inadimplencia|credito|emprestimos?|consignado|financiamentos?|rotativo|cheque especial|desenrola|serasa"),
    ("Juros e renda fixa", r"selic|copom|juros|tesouro direto|tesouro (selic|ipca|prefixado)|renda fixa|poupanca|cdbs?|lcis?|lcas?|fgc|banco central|boletim focus|fed|federal reserve|treasur(y|ies)"),
    ("Dólar", r"dolar|cambio|moeda americana|tarifaco|tarifas? (de importacao|dos eua|americanas?)"),
    ("Preços e aluguel", r"inflacao|ipca|igp-?m|inpc|aluguel|alugueis|cesta basica|gasolina|diesel|combustiveis|conta de luz|bandeira tarifaria|precos?|reajustes?|petroleo"),
    ("Investimentos", r"ibovespa|bolsa de valores|bolsas? (de|em) (ny|nova york|asia|europa)|b3|wall street|s&p ?500|nasdaq|dow jones|acoes (da|do|de)|dividendos?|proventos|fiis?|fundos? imobiliarios?|etfs?|bitcoin|criptomoedas?|ethereum|balanco (da|do)|lucro (liquido|da|do)|prejuizo (da|do)|petrobras|investidores?|investimentos?|pib|arcabouco|contas publicas|deficit"),
]
# No resumo (e não no título), só termos inequívocos contam
FORTES = r"selic|copom|ipca|igp-?m|ibovespa|tesouro direto|boletim focus"

def limpo(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))

def decisao(titulo, resumo=""):
    """Nome da decisão que a notícia ajuda a tomar, ou "" se não ajuda em nenhuma."""
    for texto, so_fortes in ((limpo(titulo), False), (limpo(resumo), True)):
        for nome, termos in DECISOES:
            achou = re.search(rf"\b({termos})\b", texto)
            if achou and (not so_fortes or re.fullmatch(FORTES, achou.group(1))):
                return nome
    return ""

# Assuntos que você quer fixar, mesmo sem notícia - edite à vontade.
# "ate" é o último dia em que aparece (AAAA-MM-DD); "" não vence. Exemplo (tire o # para usar):
FIXOS = [
    # {"titulo": "Calor no verão", "resumo": "Beba água e evite o sol forte.", "ate": "2027-03-20"},
]

def ler_temas(xml):
    """Fixos primeiro, depois os termos mais buscados (com ou sem notícia)."""
    hoje = (datetime.now(timezone.utc) - timedelta(hours=3)).date().isoformat()
    temas = [dict(tema=True, fixo=True, titulo=t["titulo"], resumo=t.get("resumo", ""))
             for t in FIXOS if not t.get("ate") or t["ate"] >= hoje]
    achados = []
    for i in (ET.fromstring(xml).findall(".//item") if xml else []):
        campos = {e.tag.split("}")[-1]: (e.text or "").strip() for e in i.iter()}
        termo = (i.findtext("title") or "").strip()
        if termo and decisao(termo, campos.get("news_item_title", "")):
            achados.append(dict(tema=True, titulo=termo[0].upper() + termo[1:],
                                buscas=int(re.sub(r"\D", "", campos.get("approx_traffic", "")) or 0),
                                resumo=campos.get("news_item_title", "")))
    achados.sort(key=lambda t: t["buscas"], reverse=True)
    return temas + achados[:8]

ATOM = "{http://www.w3.org/2005/Atom}"

def achar_imagem(item):
    """Foto da notícia: tags de mídia do feed ou a primeira <img> do texto."""
    for e in item.iter():
        url, tipo = e.get("url", ""), e.get("type", "") + e.get("medium", "")
        if e.tag.split("}")[-1] in ("content", "thumbnail", "enclosure") and url.startswith("https") and "video" not in tipo and "audio" not in tipo:
            return url
    for e in item.iter():
        m = re.search(r"""<img[^>]+src=["'](https://[^"']+)""", e.text or "")
        if m:
            return html.unescape(m.group(1))
    return ""

def ler(xml, fonte):
    raiz = ET.fromstring(xml)
    itens = []
    for i in (raiz.findall(".//item") or raiz.findall(f".//{ATOM}entry"))[:100]:
        titulo = (i.findtext("title") or i.findtext(f"{ATOM}title") or "").strip()
        link = (i.findtext("link") or "").strip()
        if not link and i.find(f"{ATOM}link") is not None:
            link = i.find(f"{ATOM}link").get("href", "")
        data = i.findtext("pubDate") or i.findtext(f"{ATOM}updated")
        try:
            try:
                d = parsedate_to_datetime(data)
            except ValueError:
                d = datetime.fromisoformat(data.strip().replace("Z", "+00:00"))
            data = d.astimezone(timezone.utc).isoformat()
        except Exception:
            data = ""
        texto = i.findtext("description") or i.findtext(f"{ATOM}summary") or ""
        resumo = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", texto)).split())
        if len(resumo) > 280:
            resumo = resumo[:280].rsplit(" ", 1)[0] + "…"
        assunto = decisao(titulo, resumo)
        if assunto and link.startswith("http"):
            itens.append(dict(titulo=titulo, link=link, data=data, fonte=fonte, assunto=assunto, resumo=resumo, imagem=achar_imagem(i)))
    return itens

TRENDS = "https://trends.google.com/trending/rss?geo=BR"

def ler_quentes(xml):
    """Assuntos mais buscados no Google no Brasil, com uma notícia de cada."""
    nome = lambda e: e.tag.split("}")[-1]
    itens = []
    for i in ET.fromstring(xml).findall(".//item"):
        campos = {nome(e): (e.text or "").strip() for e in i.iter()}
        titulo = campos.get("news_item_title")
        link = campos.get("news_item_url", "")
        buscas = int(re.sub(r"\D", "", campos.get("approx_traffic", "")) or 0)
        try:
            data = parsedate_to_datetime(campos.get("pubDate")).astimezone(timezone.utc).isoformat()
        except Exception:
            data = ""
        if titulo and link.startswith("http") and decisao(titulo):
            itens.append(dict(titulo=titulo, link=link, data=data, buscas=buscas,
                              fonte=campos.get("news_item_source", ""), assunto="",
                              imagem=campos.get("news_item_picture") or campos.get("picture") or ""))
    return itens

def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()

def main():
    todas, vistos = [], set()
    for fonte, url in FEEDS:
        try:
            itens = ler(baixar(url), fonte)
            print(f"{fonte}: {len(itens)} úteis")
        except Exception as e:
            print(f"Falhou {url}: {e}")
            continue
        for n in itens:
            if n["link"] not in vistos:
                vistos.add(n["link"])
                todas.append(n)
    if not todas:
        raise SystemExit("Nenhuma notícia baixada; o site anterior fica no ar.")
    todas.sort(key=lambda n: n["data"], reverse=True)
    tendencias = None
    try:
        tendencias = baixar(TRENDS)
        todas += ler_quentes(tendencias)
    except Exception as e:
        print(f"Falhou {TRENDS}: {e}")
        tendencias = None
    todas += ler_temas(tendencias)
    with open("noticias.json", "w", encoding="utf-8") as f:
        json.dump(todas, f, ensure_ascii=False)

if __name__ == "__main__":
    main()
