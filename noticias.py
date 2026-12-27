"""Baixa os feeds RSS e grava noticias.json."""
import html, json, re, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

# (assunto, fonte, endereço) - edite à vontade
FEEDS = [
    ("Brasil", "G1", "https://g1.globo.com/rss/g1/"),
    ("Brasil", "Agência Brasil", "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml"),
    ("Mundo", "BBC Brasil", "https://feeds.bbci.co.uk/portuguese/rss.xml"),
    ("Economia", "G1", "https://g1.globo.com/rss/g1/economia/"),
    ("Tecnologia", "G1", "https://g1.globo.com/rss/g1/tecnologia/"),
    ("Esportes", "ge", "https://ge.globo.com/rss/ge/"),
]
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
        if termo:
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

def ler(xml, assunto, fonte):
    raiz = ET.fromstring(xml)
    itens = []
    for i in (raiz.findall(".//item") or raiz.findall(f".//{ATOM}entry"))[:30]:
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
        if titulo and link.startswith("http"):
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
        if titulo and link.startswith("http"):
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
    for assunto, fonte, url in FEEDS:
        try:
            itens = ler(baixar(url), assunto, fonte)
            print(f"{fonte} {assunto}: {len(itens)}")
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
