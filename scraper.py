import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

COMMUNES_CIBLES = [
    "genève", "geneve", "petit-lancy", "grand-lancy", "onex",
    "bernex", "confignon", "conches", "vessy", "plan-les-ouates"
]
MOTS_CLES_NEUF = ["neuf", "neuve", "promotion", "projet", "construction", "livraison", "sur plan"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "fr-CH,fr;q=0.9,en;q=0.8",
}

URLS_RECHERCHE = [
    ("Homegate", "https://www.homegate.ch/acheter/immobilier/canton-geneve/liste-annonces?ac=5&ah=2500000&aj=110"),
    ("Immoscout24", "https://www.immoscout24.ch/fr/immobilier/acheter/canton-geneve?nrf=5&pt=2500000&slf=110"),
    ("Immobilier.ch", "https://www.immobilier.ch/fr/acheter/appartement-maison/geneve/page-1?t=res&c=1;2&p=c3543&nb=5&s=110&pm=2500000"),
    ("Neho", "https://neho.ch/fr/biens-a-vendre"),
    ("Dreamo", "https://www.dreamo.ch/fr/acheter"),
]

def est_neuf(texte):
    t = (texte or "").lower()
    return any(m in t for m in MOTS_CLES_NEUF)

def extraire_commune(texte):
    t = (texte or "").lower()
    for c in COMMUNES_CIBLES:
        if c in t:
            return c.replace("geneve", "Genève").title()
    return None

def extraire_nombre(texte, pattern):
    m = re.search(pattern, texte.replace("'", "").replace("\u202f", "").replace(" ", ""))
    return float(m.group(1).replace(",", ".")) if m else None

def charger_existant(chemin="annonces.json"):
    if not os.path.exists(chemin):
        return []
    try:
        with open(chemin, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("annonces", [])
    except Exception:
        return []

def scraper_generique(nom_source, url):
    trouvees = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        if r.status_code != 200:
            print(f"[{nom_source}] Ignoré (HTTP {r.status_code})")
            return []
        soup = BeautifulSoup(r.text, "html.parser")
        liens = soup.find_all("a", href=True)
        vus = set()

        for a in liens:
            href = urljoin(url, a["href"])
            if href in vus or len(a.get_text(" ", strip=True)) < 20:
                continue
            texte = a.get_text(" ", strip=True)
            commune = extraire_commune(texte)
            if not commune:
                continue

            pieces = extraire_nombre(texte, r"(\d(?:[.,]\d)?)\s*(?:pces|pi[eè]ces|p\.)")
            surface = extraire_nombre(texte, r"(\d{2,4})\s*m[²2]")
            prix = extraire_nombre(texte, r"(?:CHF|Fr\.?)\s*(\d{6,7})")

            # Filtres stricts si la donnée est lisible
            if pieces and pieces < 5:
                continue
            if surface and surface < 110:
                continue
            if prix and prix > 2500000:
                continue

            vus.add(href)
            identifiant = f"{nom_source.lower()}_{abs(hash(href))}"
            trouvees.append({
                "id": identifiant,
                "titre": texte[:90].strip(),
                "commune": commune,
                "pieces": pieces or 5,
                "surface": int(surface) if surface else 110,
                "prix": int(prix) if prix else 0,
                "source": nom_source,
                "url": href,
                "nouveauProgramme": est_neuf(texte),
            })
        print(f"[{nom_source}] {len(trouvees)} annonce(s) candidate(s)")
    except Exception as e:
        print(f"[{nom_source}] Erreur : {e}")
    return trouvees

def main():
    existantes = charger_existant()
    par_id = {a["id"]: a for a in existantes}

    ajouts = 0
    for nom, url in URLS_RECHERCHE:
        for item in scraper_generique(nom, url):
            if item["id"] not in par_id:
                existantes.insert(0, item)
                par_id[item["id"]] = item
                ajouts += 1

    sortie = {
        "derniere_maj": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "annonces": existantes[:150],
    }
    with open("annonces.json", "w", encoding="utf-8") as f:
        json.dump(sortie, f, ensure_ascii=False, indent=2)
    print(f"Terminé. {ajouts} nouvelle(s) annonce(s) ajoutée(s).")

if __name__ == "__main__":
    main()
