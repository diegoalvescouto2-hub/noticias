"""Baixa os feeds RSS e grava noticias.json."""
import json, urllib.request, xml.etree.ElementTree as ET
from datetime import timezone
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
ATOM = "{http://www.w3.org/2005/Atom}"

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
                from datetime import datetime
                d = datetime.fromisoformat(data.strip().replace("Z", "+00:00"))
            data = d.astimezone(timezone.utc).isoformat()
        except Exception:
            data = ""
        if titulo and link.startswith("http"):
            itens.append(dict(titulo=titulo, link=link, data=data, fonte=fonte, assunto=assunto))
    return itens

def main():
    todas, vistos = [], set()
    for assunto, fonte, url in FEEDS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                itens = ler(r.read(), assunto, fonte)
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
    with open("noticias.json", "w", encoding="utf-8") as f:
        json.dump(todas, f, ensure_ascii=False)

if __name__ == "__main__":
    main()
