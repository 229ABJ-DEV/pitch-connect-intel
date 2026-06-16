import httpx
import feedparser
from bs4 import BeautifulSoup
from datetime import date
from ai_scorer import score_project
from database import save_project
import asyncio
import re

# ── Mots-clés de détection ──
KEYWORDS = [
    "startup", "financement", "levée de fonds", "entrepreneur",
    "incubateur", "accélérateur", "investissement", "porteur de projet",
    "innovation", "pitch", "seed", "série a", "business plan",
    "recherche investisseur", "projet", "lancement", "création d'entreprise",
    "agritech", "fintech", "edtech", "healthtech", "solution numérique",
    "application mobile", "plateforme", "bénin", "cotonou", "abomey",
    "afrique de l'ouest", "west africa", "togo", "sénégal", "côte d'ivoire", 
    "agricole", "agriculture", "besoin de financement", "porto-novo", "agroalimentaire", "elevage", "parakou",  "cosmetique"
]

def contains_keywords(text: str) -> bool:
    text_lower = text.lower()
    return any(kw in text_lower for kw in KEYWORDS)

def extract_email(text: str) -> str:
    emails = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text)
    return emails[0] if emails else ""

def extract_phone(text: str) -> str:
    phones = re.findall(r'(?:\+?229|00229|\+?221|00221|\+?225|00225)[\s\-]?(?:\d[\s\-]?){8,9}', text)
    if not phones:
        phones = re.findall(r'\b(?:\+?\d{1,3}[\s\-]?)?\(?\d{2,4}\)?[\s\-]?\d{2,4}[\s\-]?\d{2,4}\b', text)
    return phones[0].strip() if phones else ""

def extract_website(text: str) -> str:
    urls = re.findall(r'https?://(?:www\.)?([a-zA-Z0-9\-]+\.[a-zA-Z]{2,})', text)
    for url in urls:
        if not any(skip in url for skip in ['facebook', 'twitter', 'linkedin', 'instagram', 'youtube']):
            return "https://" + url
    return ""

# ── SOURCE 1 : Flux RSS médias africains ──
RSS_SOURCES = [
    {"url": "https://www.icilome.com/feed/", "name": "IciTogo"},
    {"url": "https://www.afriqueitnews.com/feed/", "name": "Afrique IT News"},
    {"url": "https://bj.jolome.com/feed/", "name": "Jolome BJ"},
    {"url": "https://www.levenementprecis.com/feed/", "name": "L'Evénement Précis"},
    {"url": "https://www.latribuneafrique.com/feed/", "name": "La Tribune Afrique"},
    {"url": "https://www.financialafrik.com/feed/", "name": "Financial Afrik"},
    {"url": "https://www.jeuneafrique.com/feed/", "name": "Jeune Afrique"},
    {"url": "https://www.agenceecofin.com/feed", "name": "Agence Ecofin"},
]

async def scrape_rss():
    """Scrape les flux RSS des médias économiques africains"""
    projects = []
    print("📰 Scraping flux RSS...")

    for source in RSS_SOURCES:
        try:
            feed = feedparser.parse(source["url"])
            for entry in feed.entries[:20]:
                title = entry.get("title", "")
                summary = entry.get("summary", "")
                link = entry.get("link", "")
                full_text = f"{title} {summary}"

                if not contains_keywords(full_text):
                    continue

                project = {
                    "entreprise": title[:200],
                    "description": summary[:500],
                    "source_platform": source["name"],
                    "source_url": link,
                    "email": extract_email(full_text),
                    "telephone": extract_phone(full_text),
                    "site_web": extract_website(full_text),
                    "ville": "Afrique de l'Ouest",
                    "texte_source": full_text,
                    "date_detection": str(date.today()),
                }
                projects.append(project)
                print(f"  ✓ Détecté via {source['name']}: {title[:60]}")

        except Exception as e:
            print(f"  ⚠️ Erreur RSS {source['name']}: {e}")

    return projects

# ── SOURCE 2 : Pages web directes ──
WEB_SOURCES = [
    {"url": "https://cipmen.org/startups/", "name": "CIPMEN"},
    {"url": "https://www.bj.undp.org/content/benin/fr/home/presscenter/pressreleases.html", "name": "PNUD Bénin"},
    {"url": "https://www.entrepreneursdumond.com/afrique/", "name": "Entrepreneurs du Monde"},
    {"url": "https://www.africaincubators.org/", "name": "Africa Incubators"},
]

async def scrape_web():
    """Scrape les pages web d'incubateurs et organisations"""
    projects = []
    print("🌐 Scraping pages web...")

    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        for source in WEB_SOURCES:
            try:
                res = await client.get(source["url"], headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                })
                soup = BeautifulSoup(res.text, "lxml")

                # Extraire les paragraphes et titres
                texts = []
                for tag in soup.find_all(["h1","h2","h3","h4","p","article"]):
                    texts.append(tag.get_text(strip=True))

                full_text = " ".join(texts)
                chunks = [full_text[i:i+800] for i in range(0, min(len(full_text), 4000), 800)]

                for chunk in chunks:
                    if not contains_keywords(chunk):
                        continue
                    project = {
                        "entreprise": soup.title.string[:200] if soup.title else source["name"],
                        "description": chunk[:500],
                        "source_platform": source["name"],
                        "source_url": source["url"],
                        "email": extract_email(full_text),
                        "telephone": extract_phone(full_text),
                        "site_web": extract_website(chunk),
                        "ville": "Bénin",
                        "texte_source": chunk,
                        "date_detection": str(date.today()),
                    }
                    projects.append(project)
                    break  # 1 projet par source web

                print(f"  ✓ Scraped: {source['name']}")

            except Exception as e:
                print(f"  ⚠️ Erreur web {source['name']}: {e}")

    return projects

# ── SOURCE 3 : Twitter/X via Nitter (miroir public) ──
NITTER_QUERIES = [
    "startup+bénin",
    "entrepreneur+cotonou",
    "financement+projet+bénin",
    "innovation+afrique+ouest",
    "levée+fonds+startup+afrique",
]

async def scrape_twitter():
    """Scrape Twitter/X via instances Nitter publiques"""
    projects = []
    print("🐦 Scraping Twitter/X via Nitter...")

    nitter_instances = [
        "https://nitter.poast.org",
        "https://nitter.privacydev.net",
    ]

    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        for query in NITTER_QUERIES:
            for instance in nitter_instances:
                try:
                    url = f"{instance}/search?q={query}&f=tweets"
                    res = await client.get(url, headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
                    })
                    if res.status_code != 200:
                        continue

                    soup = BeautifulSoup(res.text, "lxml")
                    tweets = soup.find_all("div", class_="tweet-content")

                    for tweet in tweets[:5]:
                        text = tweet.get_text(strip=True)
                        if not contains_keywords(text):
                            continue

                        # Chercher l'auteur
                        author_tag = tweet.find_previous("a", class_="username")
                        author = author_tag.get_text(strip=True) if author_tag else "Inconnu"

                        project = {
                            "entreprise": f"Projet détecté — {author}",
                            "nom": author.replace("@",""),
                            "description": text[:500],
                            "source_platform": "Twitter/X",
                            "source_url": f"https://twitter.com/search?q={query}",
                            "email": extract_email(text),
                            "telephone": extract_phone(text),
                            "ville": "Afrique de l'Ouest",
                            "texte_source": text,
                            "date_detection": str(date.today()),
                        }
                        projects.append(project)
                        print(f"  ✓ Tweet détecté: {text[:60]}")

                    break  # Instance trouvée, pas besoin d'essayer les autres

                except Exception as e:
                    print(f"  ⚠️ Nitter {instance}: {e}")
                    continue

    return projects

# ── ORCHESTRATEUR PRINCIPAL ──
async def run_all_scrapers():
    """Lance tous les scrapers et sauvegarde les résultats dans Supabase"""
    print("\n🚀 ========== SCAN DÉMARRÉ ==========")
    all_projects = []

    # Lancer tous les scrapers en parallèle
    results = await asyncio.gather(
        scrape_rss(),
        scrape_web(),
        scrape_twitter(),
        return_exceptions=True
    )

    for result in results:
        if isinstance(result, list):
            all_projects.extend(result)

    print(f"\n🎯 {len(all_projects)} projets détectés — analyse IA en cours...")

    # Score IA + sauvegarde pour chaque projet
    saved_count = 0
    for project in all_projects:
        try:
            # Score Gemini
            scores = await score_project(project)
            project.update(scores)

            # Supprimer le champ temporaire
            project.pop("texte_source", None)

            # Sauvegarder en DB
            result = await save_project(project)
            if result:
                saved_count += 1

            await asyncio.sleep(1)  # Respecter les limites API

        except Exception as e:
            print(f"⚠️ Erreur traitement projet: {e}")

    print(f"\n✅ ========== SCAN TERMINÉ ==========")
    print(f"   Détectés : {len(all_projects)}")
    print(f"   Sauvegardés : {saved_count}")
    print(f"   Doublons ignorés : {len(all_projects) - saved_count}")
    return {"detected": len(all_projects), "saved": saved_count}
