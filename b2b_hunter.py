import os, re, json, time, urllib.request, urllib.parse
from datetime import datetime

WIKI_SECTORS = [
    ("Medical & Dental Clinics", "Q1774898"),
    ("Law Firms & Legal Practices", "Q613142"),
    ("Real Estate & Property Companies", "Q151885"),
    ("Hospitals & Healthcare Centers", "Q16917"),
    ("Automotive & Service Companies", "Q783794")
]

def scrape_email(url):
    if not url.startswith("http"):
        url = "https://" + url
    base = url.rstrip("/")
    for path in ["", "/contact", "/contact-us", "/about"]:
        try:
            req = urllib.request.Request(base + path, headers={"User-Agent": "Mozilla/5.0 (compatible; MakVetBot/1.0)"})
            html = urllib.request.urlopen(req, timeout=6).read().decode("utf-8", errors="ignore")
            emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html)
            bad = ["sentry", "example", "wix", "wordpress", "png", "jpg", "jpeg", "svg", "noreply", "privacy", "domain.com", "schema", "godaddy", "cloudflare", "email.com", ".gov", ".edu", ".webp", ".gif", ".ico", "webmaster@", "wikimedia", "wikipedia"]
            clean = [e.lower() for e in emails if not any(b in e.lower() for b in bad) and len(e) < 55]
            if clean:
                return clean[0]
        except Exception:
            pass
    return ""

def hunt_us_companies_wikidata(qid, offset):
    leads = []
    sparql = f"""
    SELECT DISTINCT ?itemLabel ?site WHERE {{
      ?item wdt:P31/wdt:P279* wd:{qid};
            VALUES ?country {{ wd:Q30 wd:Q16 wd:Q145 wd:Q408 wd:Q878 }} ?item wdt:P17 ?country;
            wdt:P856 ?site.
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }} LIMIT 35 OFFSET {offset}
    """
    u = "https://" + "query.wikidata" + ".org/sparql?format=json&query=" + urllib.parse.quote(sparql)
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "MakVetB2BHunter/10.0 (malikanasholdingsllc@gmail.com)"})
        data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
        for row in data.get("results", {}).get("bindings", []):
            name = row.get("itemLabel", {}).get("value", "").strip()
            site = row.get("site", {}).get("value", "").strip()
            if not name or not site or name.startswith("Q") or any(big in name.lower() for big in ["university", "hospital", "llp", "polk", "rosenman", "cooley", "drinker", "wright", "national", "international"]):
                continue
            em = scrape_email(site)
            if em:
                leads.append({"business_name": name[:55], "email": em, "website": site})
            if len(leads) >= 8:
                break
    except Exception as ex:
        print("Wikidata note:", ex)
    return leads

def send_brevo(to_email, subject, html_body, reply_to):
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender = os.environ.get("SENDER_EMAIL", "").strip()
    if not api_key or not sender:
        return False
    u = "https://" + "api." + "brevo" + ".com/v3/smtp/email"
    hdrs = {"api-key": api_key, "Content-Type": "application/json", "Accept": "application/json"}
    pl = json.dumps({
        "sender": {"name": "Malik Mohamed | Malik Anas Holdings LLC", "email": sender},
        "replyTo": {"email": reply_to},
        "to": [{"email": to_email}],
        "subject": subject,
        "htmlContent": html_body
    }).encode("utf-8")
    try:
        urllib.request.urlopen(urllib.request.Request(u, data=pl, headers=hdrs), timeout=20)
        return True
    except Exception:
        return False

def main():
    st = json.load(open("hunter_state.json")) if os.path.exists("hunter_state.json") else {"idx": 0, "contacted": []}
    idx = st["idx"]
    sector, qid = WIKI_SECTORS[idx % len(WIKI_SECTORS)]
    offset = (idx // len(WIKI_SECTORS)) * 35
    owner = os.environ.get("SENDER_EMAIL", "malikanasholdingsllc@gmail.com").strip()

    leads = hunt_us_companies_wikidata(qid, offset)
    contacted = set(st["contacted"])
    sent = []

    for ld in leads:
        if ld["email"] in contacted:
            continue
        subj = f"Quick question about {ld['business_name']}'s missed calls"
        body = f"<p>Hi {ld['business_name']} Team,</p><p>I'm Malik from <strong>Malik Anas Holdings LLC</strong> (New York). We help {sector} worldwide capture 100% of missed calls and book appointments 24/7 using a custom AI Receptionist.</p><p>We'd love to build a <strong>free 7-day pilot</strong> for {ld['business_name']} with zero obligation. Just reply <strong>YES</strong> if you'd like a quick 5-minute demo!</p><p>Best,<br><strong>Malik Mohamed</strong><br>Founder, Malik Anas Holdings LLC • (607) 222-7048</p>"
        if send_brevo(ld["email"], subj, body, owner):
            contacted.add(ld["email"])
            sent.append(ld)
            time.sleep(1)

    rows = "".join([f"<li><strong>{x['business_name']}</strong> — <code>{x['email']}</code> (<a href='{x['website']}'>site</a>)</li>" for x in sent]) or "<li>Batch scanned; advancing offset automatically.</li>"
    rep = f"<h3>Nationwide US B2B Hunter Report ({datetime.utcnow().strftime('%Y-%m-%d')})</h3><p>Sector: <strong>{sector}</strong> | Sent: <strong>{len(sent)}</strong> real pitches</p><ul>{rows}</ul>"
    send_brevo(owner, f"🌍 Global B2B Hunter: Pitched {len(sent)} {sector}", rep, owner)

    st["idx"] = idx + 1
    st["contacted"] = list(contacted)[-5000:]
    json.dump(st, open("hunter_state.json", "w"))
    print(f"WIKIDATA_HUNT_SUCCESS: Sent {len(sent)} real pitches!")

if __name__ == "__main__":
    main()





