#!/usr/bin/env python3
"""
Surveillance Air Jordan 11 "Magic Ball" (IZ1800-200) en EU 45.5 / 46 (US W13 / W13.5).

- Les 5 premiers passages : mail de récap (preuve que tout marche + état de chaque site).
- Ensuite : mail UNIQUEMENT si une paire 45.5 / 46 est dispo au prix retail, avec le lien direct.
"""
import json
import os
import re
import smtplib
import ssl
import sys
from datetime import datetime
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

import requests

# EU 45.5 / 46 = US W13 / W13.5. Un "13" ne peut pas être une pointure EU, donc on accepte les deux.
TARGET_SIZES = {"45.5", "46", "13", "13.5", "W13", "W13.5", "13W", "13.5W"}
MAX_PRICE = float(os.environ.get("MAX_PRICE", "235"))      # au-dessus = pas du retail
RECAP_RUNS = int(os.environ.get("RECAP_RUNS", "5"))        # nb de passages avec récap

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}

NIKE_URL = "https://www.nike.com/fr/launch/t/womens-air-jordan-11-magic-ball-emea"
NIKE_API = (
    "https://api.nike.com/product_feed/threads/v3/?filter=marketplace(FR)&filter=language(fr)"
    "&filter=productInfo.merchProduct.styleColor(IZ1800-200)"
    "&filter=channelId(010794e5-35fe-4e32-aaff-cd2c74f89d61)&filter=exclusiveAccess(true,false)"
)

# (nom, type, url)
SHOPS = [
    ("Nike FR (SNKRS)", "nike", NIKE_URL),
    ("Noir Fonce (FR)", "shopify", "https://noirfonce.eu/products/air-jordan-11-retro-w-magic-ball-iz1800-200"),
    ("Starcow Paris (FR)", "shopify", "https://www.starcowparis.com/products/nike-w-air-jordan-11-retro-magic-ball-light-british-tan"),
    ("BSTN (DE, site FR)", "jsonld", "https://www.bstn.com/eu_fr/p/jordan-wmns-air-jordan-11-retro-magic-ball-iz1800-200-0361228"),
    ("Asphaltgold (DE)", "shopify", "https://www.asphaltgold.com/en/products/nike-wmns-air-jordan-11-retro-light-british-tan-off-noir-metallic-silver"),
    ("Afew (DE)", "shopify", "https://en.afew-store.com/products/air-jordan-wmns-11-retro-lt-british-tan-off-noir-metallic-silver"),
    ("Footdistrict (ES)", "shopify", "https://footdistrict.com/en/products/air-jordan-womens-11-retro-space-jam-magic-ball-iz1800-200"),
    ("Slam Jam (IT)", "shopify", "https://slamjam.com/en-fr/products/nike-jordan-footwear-wmns-air-jordan-11-retro-multicolor-j371485"),
    ("Kith EU", "shopify", "https://eu.kith.com/products/joriz1800-200"),
]

NOT_AUTOMATED = [
    ("Footshop", "https://www.footshop.fr/fr/baskets-femme/555574-air-jordan-11-retro-magic-ball-lt-british-tan-off-noir-metallic-silver.html",
     "stock chargé par une API interne – active « Notify Me » en 45.5 et 46"),
    ("Kickz", "https://www.kickz.com/en/Jordan-Air-Jordan-11-Retro-Magic-Ball-Sneaker-Women-Brown-C200/p/IZ1800-200",
     "protection anti-bot – à vérifier à la main"),
]


def norm(size) -> str:
    s = str(size).split("/")[0].replace(",", ".")
    s = re.sub(r"\b(EU|EUR|US|UK)\b", "", s, flags=re.I)
    return s.replace(" ", "").strip()


def check_nike(url):
    r = requests.get(NIKE_API, headers=HEADERS, timeout=20)
    r.raise_for_status()
    objs = r.json().get("objects", [])
    if not objs:
        return "produit introuvable", [], None
    infos = objs[0].get("productInfo", [])
    p = next((x for x in infos if x.get("merchProduct", {}).get("styleColor") == "IZ1800-200"), infos[0])
    price = p.get("merchPrice", {}).get("currentPrice")
    gtins = {g.get("gtin"): g for g in p.get("availableGtins", [])}
    hits = []
    for s in p.get("skus", []):
        size = (s.get("countrySpecifications") or [{}])[0].get("localizedSize") or s.get("nikeSize", "")
        g = gtins.get(s.get("gtin"))
        if norm(size) in TARGET_SIZES and g and g.get("available"):
            hits.append(norm(size))
    return ("DISPO" if hits else "épuisé en 45.5/46"), hits, price


def check_shopify(url):
    r = requests.get(url.rstrip("/") + ".js", headers=HEADERS, timeout=20)
    if r.status_code == 404:
        return "fiche retirée du site (surveillée au cas où elle revient)", [], None
    r.raise_for_status()
    hits, price = [], None
    for v in r.json().get("variants", []):
        size = norm(v.get("option1") or v.get("title", ""))
        if size in TARGET_SIZES and v.get("available"):
            hits.append(size)
            price = v.get("price", 0) / 100
    return ("DISPO" if hits else "épuisé en 45.5/46"), hits, price


def _walk_offers(node, out):
    if isinstance(node, dict):
        if node.get("@type") == "Offer" and "size" in node:
            out.append(node)
        for v in node.values():
            _walk_offers(v, out)
    elif isinstance(node, list):
        for v in node:
            _walk_offers(v, out)


def check_jsonld(url):
    r = requests.get(url, headers=HEADERS, timeout=25)
    r.raise_for_status()
    offers = []
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', r.text, re.S):
        try:
            _walk_offers(json.loads(block), offers)
        except json.JSONDecodeError:
            continue
    if not offers:
        return "données de stock introuvables (page modifiée ?)", [], None
    hits, price = [], None
    for o in offers:
        if norm(o.get("size")) in TARGET_SIZES and "InStock" in str(o.get("availability", "")):
            hits.append(norm(o.get("size")))
            price = float(o.get("price") or 0) or None
    return ("DISPO" if hits else "épuisé en 45.5/46"), hits, price


CHECKERS = {"nike": check_nike, "shopify": check_shopify, "jsonld": check_jsonld}


def run_checks():
    results = []
    for name, kind, url in SHOPS:
        try:
            st, hits, price = CHECKERS[kind](url)
        except Exception as e:  # noqa: BLE001
            st, hits, price = f"ERREUR de vérification ({type(e).__name__}: {str(e)[:80]})", [], None
        results.append((name, url, st, hits, price))
    return results


def build_email(results, run_number):
    now = datetime.now(ZoneInfo("Europe/Paris")).strftime("%d/%m/%Y %H:%M")
    available = [r for r in results if r[3] and (r[4] is None or r[4] <= MAX_PRICE)]
    ok = sum(1 for r in results if not r[2].startswith("ERREUR"))
    lines = []
    if available:
        subject = f"🚨 PAIRE DISPONIBLE – AJ11 Magic Ball en 45.5/46 ({now})"
        lines.append("PAIRE DISPONIBLE AU PRIX RETAIL – fonce :\n")
        for name, url, _, hits, price in available:
            prix = f"{price:.2f} €" if price else "prix à vérifier"
            lines.append(f"  ✅ {name} – taille(s) {', '.join(hits)} – {prix}")
            lines.append(f"     👉 {url}\n")
    else:
        subject = f"Récap {run_number}/{RECAP_RUNS} – AJ11 Magic Ball : rien en 45.5/46 ({now})"
        lines.append("Rien de disponible en 45.5 / 46 pour l'instant.")
        lines.append("Le serveur mail fonctionne bien (tu lis ce message).\n")

    lines.append(f"Vérification n°{run_number} du {now} (heure de Paris) – {ok}/{len(results)} sites lus correctement :\n")
    for name, url, st, hits, price in results:
        mark = "✅" if hits else ("⚠️" if st.startswith("ERREUR") or "introuvable" in st else "❌")
        lines.append(f"{mark} {name} : {st}" + (f" – {', '.join(hits)}" if hits else ""))
        lines.append(f"   {url}")
    lines.append("\nNon surveillés automatiquement :")
    for name, url, why in NOT_AUTOMATED:
        lines.append(f"• {name} : {why}\n   {url}")
    if run_number < RECAP_RUNS:
        lines.append(f"\n(Encore {RECAP_RUNS - run_number} récap(s), ensuite tu ne recevras un mail QUE si une paire est dispo.)")
    elif run_number == RECAP_RUNS:
        lines.append("\nC'était le dernier récap : désormais, mail UNIQUEMENT si une 45.5 / 46 est dispo.")
    return subject, "\n".join(lines), bool(available)


def send_email(subject, body):
    user = os.environ["SMTP_USER"]
    to = os.environ.get("MAIL_TO", user)
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    with smtplib.SMTP_SSL(os.environ.get("SMTP_HOST", "smtp.gmail.com"), int(os.environ.get("SMTP_PORT", "465")),
                          context=ssl.create_default_context(), timeout=30) as s:
        s.login(user, os.environ["SMTP_PASSWORD"])
        s.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())


def main():
    run_number = int(os.environ.get("GITHUB_RUN_NUMBER", "1"))
    results = run_checks()
    subject, body, available = build_email(results, run_number)
    print(subject + "\n\n" + body)
    if available or run_number <= RECAP_RUNS:
        if os.environ.get("SMTP_PASSWORD"):
            send_email(subject, body)
            print("\n→ Mail envoyé.")
        else:
            print("\n→ SMTP_PASSWORD manquant : pas d'envoi.")
            return 1
    else:
        print("\n→ Rien de dispo, pas de mail (récaps terminés).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
