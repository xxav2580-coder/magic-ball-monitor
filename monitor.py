#!/usr/bin/env python3
"""
Surveillance Air Jordan 11 "Magic Ball" (IZ1800-200) – EU 45 / 45.5 / 46 (US W12.5 / W13 / W13.5).

Mails envoyés :
  - 🚨 PAIRE DISPONIBLE : dès qu'une 45 / 45.5 / 46 apparaît au prix retail (rappel toutes les 30 min
    tant qu'elle reste dispo).
  - Récap quotidien : chaque jour à partir de 15h (heure de Paris), avec l'état de chaque site
    et le nombre de vérifications faites depuis la veille (preuve que ça tourne).
  - Récap aussi au lancement manuel (bouton "Run workflow") pour tester.
"""
import json
import os
import re
import smtplib
import ssl
import sys
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

PARIS = ZoneInfo("Europe/Paris")
STATE_FILE = Path(os.environ.get("STATE_FILE", "state/state.json"))
DAILY_HOUR = int(os.environ.get("DAILY_HOUR", "15"))          # heure du récap quotidien (Paris)
REMIND_MINUTES = int(os.environ.get("REMIND_MINUTES", "30"))  # rappel si la paire reste dispo

# Tailles visées. EU 45 / 45.5 / 46 = US femme 12.5 / 13 / 13.5 (jamais confondables avec une pointure EU).
EU_US_SIZES = {"45", "45.5", "46", "12.5", "13", "13.5", "W12.5", "W13", "W13.5", "12.5W", "13W", "13.5W"}
UK_SIZES = {"10", "10.5", "11"}  # UK femme 10 / 10.5 / 11 = EU 45 / 45.5 / 46 (Nike UK)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}

NIKE_API = (
    "https://api.nike.com/product_feed/threads/v3/?filter=marketplace({mk})&filter=language({lang})"
    "&filter=productInfo.merchProduct.styleColor(IZ1800-200)"
    "&filter=channelId(010794e5-35fe-4e32-aaff-cd2c74f89d61)&filter=exclusiveAccess(true,false)"
)

# Chaque site : nom, zone, type de lecture, lien direct, options
#   sizes = tailles visées (défaut EU/US), max = prix max considéré comme retail, cur = devise
SITES = [
    # ---------- France ----------
    dict(name="Nike FR (SNKRS)", zone="France", kind="nike",
         url="https://www.nike.com/fr/launch/t/womens-air-jordan-11-magic-ball-emea",
         mk="FR", lang="fr", max=235, cur="€"),
    dict(name="Noir Fonce", zone="France", kind="shopify",
         url="https://noirfonce.eu/products/air-jordan-11-retro-w-magic-ball-iz1800-200", max=235, cur="€"),
    dict(name="Starcow Paris", zone="France", kind="shopify",
         url="https://www.starcowparis.com/products/nike-w-air-jordan-11-retro-magic-ball-light-british-tan",
         max=235, cur="€"),
    # ---------- Europe (livraison France, sans douane) ----------
    dict(name="BSTN", zone="Europe", kind="jsonld",
         url="https://www.bstn.com/eu_fr/p/jordan-wmns-air-jordan-11-retro-magic-ball-iz1800-200-0361228",
         max=235, cur="€"),
    dict(name="Asphaltgold", zone="Europe", kind="shopify",
         url="https://www.asphaltgold.com/en/products/nike-wmns-air-jordan-11-retro-light-british-tan-off-noir-metallic-silver",
         max=235, cur="€"),
    dict(name="Afew", zone="Europe", kind="shopify",
         url="https://en.afew-store.com/products/air-jordan-wmns-11-retro-lt-british-tan-off-noir-metallic-silver",
         max=235, cur="€"),
    dict(name="Footdistrict", zone="Europe", kind="shopify",
         url="https://footdistrict.com/en/products/air-jordan-womens-11-retro-space-jam-magic-ball-iz1800-200",
         max=235, cur="€"),
    dict(name="Slam Jam", zone="Europe", kind="shopify",
         url="https://slamjam.com/en-fr/products/nike-jordan-footwear-wmns-air-jordan-11-retro-multicolor-j371485",
         max=235, cur="€"),
    dict(name="Kith EU", zone="Europe", kind="shopify",
         url="https://eu.kith.com/products/joriz1800-200", max=235, cur="€"),
    # ---------- Royaume-Uni (livre en France, droits/taxes possibles) ----------
    dict(name="Nike UK (SNKRS)", zone="Royaume-Uni", kind="nike",
         url="https://www.nike.com/gb/launch/t/womens-air-jordan-11-magic-ball-emea",
         mk="GB", lang="en-GB", sizes=UK_SIZES, max=205, cur="£"),
    # ---------- USA (vérifie la livraison France au paiement + douane) ----------
    dict(name="Kith US", zone="USA", kind="shopify",
         url="https://kith.com/products/joriz1800-200", max=300, cur="$/€"),
    dict(name="Sneaker Politics", zone="USA", kind="shopify",
         url="https://sneakerpolitics.com/products/womens-air-jordan-11-magic-ball-light-british-tan-off-noir",
         max=240, cur="$"),
    dict(name="Millennium Shoes", zone="USA", kind="shopify",
         url="https://millenniumshoes.com/products/iz1800-200-air-jordan-11-retro-space-jam-magic-ball-womens-shoes",
         max=240, cur="$"),
]

NOT_AUTOMATED = [
    ("Footshop", "https://www.footshop.fr/fr/baskets-femme/555574-air-jordan-11-retro-magic-ball-lt-british-tan-off-noir-metallic-silver.html",
     "stock non lisible automatiquement – active « Préviens-moi » en 45, 45.5 et 46"),
    ("Kickz", "https://www.kickz.com/en/Jordan-Air-Jordan-11-Retro-Magic-Ball-Sneaker-Women-Brown-C200/p/IZ1800-200",
     "protection anti-bot – à vérifier à la main"),
]


# ------------------------------------------------------------------ lecture des sites
def norm(size) -> str:
    s = str(size).split("/")[0].replace(",", ".")
    s = re.sub(r"\b(EU|EUR|US|UK)\b", "", s, flags=re.I)
    return s.replace(" ", "").strip()


def check_nike(site):
    targets = site.get("sizes", EU_US_SIZES)
    r = requests.get(NIKE_API.format(mk=site["mk"], lang=site["lang"]), headers=HEADERS, timeout=20)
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
        if norm(size) in targets and g and g.get("available"):
            hits.append(norm(size))
    return ("DISPO" if hits else "épuisé en 45/45.5/46"), hits, price


def check_shopify(site):
    targets = site.get("sizes", EU_US_SIZES)
    r = requests.get(site["url"].rstrip("/") + ".js", headers=HEADERS, timeout=20)
    if r.status_code == 404:
        return "fiche retirée du site (surveillée au cas où elle revient)", [], None
    r.raise_for_status()
    hits, price = [], None
    for v in r.json().get("variants", []):
        size = norm(v.get("option1") or v.get("title", ""))
        if size in targets and v.get("available"):
            hits.append(size)
            price = v.get("price", 0) / 100
    return ("DISPO" if hits else "épuisé en 45/45.5/46"), hits, price


def _walk_offers(node, out):
    if isinstance(node, dict):
        if node.get("@type") == "Offer" and "size" in node:
            out.append(node)
        for v in node.values():
            _walk_offers(v, out)
    elif isinstance(node, list):
        for v in node:
            _walk_offers(v, out)


def check_jsonld(site):
    targets = site.get("sizes", EU_US_SIZES)
    r = requests.get(site["url"], headers=HEADERS, timeout=25)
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
        if norm(o.get("size")) in targets and "InStock" in str(o.get("availability", "")):
            hits.append(norm(o.get("size")))
            price = float(o.get("price") or 0) or None
    return ("DISPO" if hits else "épuisé en 45/45.5/46"), hits, price


CHECKERS = {"nike": check_nike, "shopify": check_shopify, "jsonld": check_jsonld}


def run_checks():
    results = []
    for site in SITES:
        try:
            status, hits, price = CHECKERS[site["kind"]](site)
        except Exception as e:  # noqa: BLE001
            status, hits, price = f"ERREUR de lecture ({type(e).__name__}: {str(e)[:70]})", [], None
        retail = bool(hits) and (price is None or price <= site["max"])
        results.append(dict(site=site, status=status, hits=hits, price=price, retail=retail,
                            error=status.startswith("ERREUR") or "introuvable" in status))
    return results


# ------------------------------------------------------------------ mémoire entre passages
def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:  # noqa: BLE001
        return {}


def save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=1, ensure_ascii=False))


# ------------------------------------------------------------------ mails
def site_lines(results):
    lines, zone = [], None
    for r in results:
        s = r["site"]
        if s["zone"] != zone:
            zone = s["zone"]
            lines.append(f"\n— {zone} —")
        mark = "✅" if r["retail"] else ("⚠️" if r["error"] else "❌")
        detail = r["status"]
        if r["hits"]:
            prix = f"{r['price']:.2f} {s['cur']}" if r["price"] else "prix ?"
            detail += f" – taille(s) {', '.join(r['hits'])} – {prix}"
            if not r["retail"]:
                detail += " (au-dessus du prix retail)"
        lines.append(f"{mark} {s['name']} : {detail}")
        lines.append(f"   {s['url']}")
    lines.append("\n— Non surveillés automatiquement —")
    for name, url, why in NOT_AUTOMATED:
        lines.append(f"• {name} : {why}\n   {url}")
    return lines


def build_alert(results, now):
    avail = [r for r in results if r["retail"]]
    subject = f"🚨 PAIRE DISPONIBLE – AJ11 Magic Ball en 45/45.5/46 ({now:%d/%m %H:%M})"
    lines = ["PAIRE DISPONIBLE AU PRIX RETAIL – fonce :\n"]
    for r in avail:
        s = r["site"]
        prix = f"{r['price']:.2f} {s['cur']}" if r["price"] else "prix à vérifier"
        lines.append(f"  ✅ {s['name']} ({s['zone']}) – taille(s) {', '.join(r['hits'])} – {prix}")
        lines.append(f"     👉 {s['url']}\n")
    if any(r["site"]["zone"] == "USA" for r in avail):
        lines.append("⚠️ Site US : vérifie que la livraison en France est proposée au paiement (+ douane).\n")
    lines.append("État de tous les sites :")
    lines += site_lines(results)
    return subject, "\n".join(lines)


def build_recap(results, now, state, reason):
    ok = sum(1 for r in results if not r["error"])
    runs = state.get("runs_since_recap", 0)
    errs = state.get("errors_since_recap", {})
    subject = f"Récap AJ11 Magic Ball – {now:%d/%m} – rien en 45/45.5/46 – {ok}/{len(results)} sites OK"
    if any(r["retail"] for r in results):
        subject = f"Récap AJ11 Magic Ball – {now:%d/%m} – ✅ PAIRE DISPO"
    lines = [f"{reason} – {now:%d/%m/%Y %H:%M} (heure de Paris).",
             "Le script tourne et l'envoi de mails fonctionne (tu lis ce message).",
             f"Vérifications depuis le dernier récap : {runs}"]
    if errs:
        lines.append("Erreurs de lecture depuis le dernier récap : "
                     + ", ".join(f"{k} ({v}×)" for k, v in sorted(errs.items())))
    else:
        lines.append("Aucune erreur de lecture depuis le dernier récap.")
    lines.append(f"\nÉtat actuel ({ok}/{len(results)} sites lus correctement) :")
    lines += site_lines(results)
    lines.append("\nTu recevras une alerte « 🚨 PAIRE DISPONIBLE » dès qu'une 45 / 45.5 / 46 apparaît.")
    return subject, "\n".join(lines)


def send_email(subject, body):
    user = os.environ["SMTP_USER"]
    to = os.environ.get("MAIL_TO", user)
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    with smtplib.SMTP_SSL(os.environ.get("SMTP_HOST", "smtp.gmail.com"),
                          int(os.environ.get("SMTP_PORT", "465")),
                          context=ssl.create_default_context(), timeout=30) as s:
        s.login(user, os.environ["SMTP_PASSWORD"])
        s.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())


# ------------------------------------------------------------------ main
def decide_and_send(results, state, now, manual, send=send_email):
    """Décide quels mails envoyer, met à jour l'état. Retourne la liste des sujets envoyés."""
    sent = []
    state["runs_since_recap"] = state.get("runs_since_recap", 0) + 1
    errs = state.setdefault("errors_since_recap", {})
    for r in results:
        if r["error"]:
            errs[r["site"]["name"]] = errs.get(r["site"]["name"], 0) + 1

    # 1) Alerte paire dispo (nouvelle, ou rappel toutes les REMIND_MINUTES)
    alerted = state.setdefault("alerted", {})
    current = {f"{r['site']['name']}|{h}" for r in results if r["retail"] for h in r["hits"]}
    for k in list(alerted):
        if k not in current:  # repartie : on alertera tout de suite si elle revient
            del alerted[k]
    due = [k for k in current
           if k not in alerted
           or now - datetime.fromisoformat(alerted[k]) >= timedelta(minutes=REMIND_MINUTES)]
    if due:
        subject, body = build_alert(results, now)
        send(subject, body)
        sent.append(subject)
        for k in current:
            alerted[k] = now.isoformat()

    # 2) Récap quotidien (à partir de DAILY_HOUR, une fois par jour) ou lancement manuel
    today = now.strftime("%Y-%m-%d")
    daily_due = now.hour >= DAILY_HOUR and state.get("last_daily") != today
    if manual or daily_due:
        reason = "Récap de test (lancement manuel)" if manual and not daily_due else "Récap quotidien"
        subject, body = build_recap(results, now, state, reason)
        send(subject, body)
        sent.append(subject)
        if daily_due:
            state["last_daily"] = today
        state["runs_since_recap"] = 0
        state["errors_since_recap"] = {}
    return sent


def main():
    now = datetime.now(PARIS)
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    state = load_state()
    results = run_checks()
    for r in results:
        print(f"{'OK ' if not r['error'] else 'ERR'} {r['site']['name']}: {r['status']} {r['hits']}")
    if not os.environ.get("SMTP_PASSWORD"):
        print("SMTP_PASSWORD manquant : aucun mail envoyé.")
        return 1
    sent = decide_and_send(results, state, now, manual)
    save_state(state)
    print("Mails envoyés :", sent or "aucun")
    return 0


if __name__ == "__main__":
    sys.exit(main())
