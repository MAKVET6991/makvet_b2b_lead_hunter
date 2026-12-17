import os, re, json, time, urllib.request, urllib.parse
from datetime import datetime

CITIES_COORDS = [
    ("Binghamton & Endicott, NY", 42.0987, -75.9180),
    ("Syracuse, NY", 43.0481, -76.1474),
    ("Rochester, NY", 43.1566, -77.6088),
    ("Buffalo, NY", 42.8864, -78.8784),
    ("Albany, NY", 42.6526, -73.7562),
    ("Ithaca, NY", 42.4440, -76.5019)
]

SECTORS = [
    ("Dental & Medical Clinics", '["amenity"~"dentist|clinic|doctors"]'),
    ("Law Firms & Offices", '["office"~"lawyer|accountant|insurance|estate_agent"]'),
    ("Auto Repair & Services", '["shop"~"car_repair|tyres|car"]'),
    ("Home Contractors & Craft", '["craft"~"hvac|plumber|electrician|roofer"]')
]

def extract_email(base_url):
    if not base_url.startswith("http"):
        base_url = "https://" + base_url
    base_url = base_url.rstrip("/")
    for path in ["", "/contact", "/contact-us"]:
        try:
            req = urllib.request.Request(base_url + path, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            html = urllib.request.urlopen(req, timeout=6).read().decode("utf-8", errors="ignore")
            emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html)
            clean = [e.lower() for e in emails if not any(b in e.lower() for b in ["sentry", "example", "wix", "wordpress", "png", "jpg", "jpeg", "svg", "noreply", "privacy", "domain.com", "schema.org"])]
            if clean:
                return clean[0]
        except Exception:
            pass
    return ""

def hunt_local_leads(osm_filter, lat, lon):
    leads = []
    q = f'[out:json][timeout:15];(node(around:30000,{lat},{lon}){osm_filter}["name"];way(around:30000,{lat},{lon}){osm_filter}["name"];);out tags 40;'
    u = "https://" + "overpass-api" + ".de/api/interpreter"
    try:
        req = urllib.request.Request(u, data=f"data={urllib.parse.quote(q)}".encode("utf-8"), headers={"User-Agent": "MakVetHunter/4.0"})
        res = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
        for el in res.get("elements", []):
            tags = el.get("tags", {})
            name = tags.get("name", "").strip()
            email = tags.get("email", tags.get("contact:email", "")).strip().lower()
            site = tags.get("website", tags.get("contact:website", "")).strip()
            if not email and site:
                email = extract_email(site)
            if name and email and "@" in email:
                leads.append({"business_name": name[:55], "email": email, "website": site})
            if len(leads) >= 10:
                break
    except Exception as ex:
        print("Query note:", ex)
    return leads

def send_brevo(to_email, subject, html_body, reply_to):
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender = os.environ.get("SENDER_EMAIL", "").strip()
    if not api_key or not sender:
        return False
    u = "https://" + "api.brevo" + ".com/v3/smtp/email"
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
    sector_name, osm_filter = SECTORS[idx % len(SECTORS)]
    city_name, lat, lon = CITIES_COORDS[(idx // len(SECTORS)) % len(CITIES_COORDS)]
    owner = os.environ.get("SENDER_EMAIL", "malikanasholdingsllc@gmail.com").strip()

    leads = hunt_local_leads(osm_filter, lat, lon)
    contacted = set(st["contacted"])
    sent = []

    for ld in leads:
        if ld["email"] in contacted:
            continue
        subj = f"Quick question about {ld['business_name']}'s missed calls"
        body = f"<p>Hi {ld['business_name']} Team,</p><p>I'm Malik from <strong>Malik Anas Holdings LLC</strong> right here in Endicott, NY. We help {sector_name} in {city_name} capture 100% of missed calls and book appointments 24/7 using a custom AI Receptionist.</p><p>We'd love to build a <strong>free 7-day pilot</strong> for {ld['business_name']} with zero obligation. Just reply <strong>YES</strong> if you'd like a quick 5-minute demo!</p><p>Best,<br><strong>Malik Mohamed</strong><br>Founder, Malik Anas Holdings LLC • (607) 222-7048</p>"
        if send_brevo(ld["email"], subj, body, owner):
            contacted.add(ld["email"])
            sent.append(ld)
            time.sleep(1)

    rows = "".join([f"<li><strong>{x['business_name']}</strong> — <code>{x['email']}</code></li>" for x in sent]) or "<li>No new uncontacted businesses in this radius; advancing to next sector tomorrow.</li>"
    rep = f"<h3>Daily B2B Hunter Report ({datetime.utcnow().strftime('%Y-%m-%d')})</h3><p>Area: <strong>{city_name}</strong> | Sector: <strong>{sector_name}</strong> | Sent: <strong>{len(sent)}</strong> pitches</p><ul>{rows}</ul>"
    send_brevo(owner, f"🎯 B2B Hunter: Pitched {len(sent)} {sector_name} in {city_name}", rep, owner)

    st["idx"] = idx + 1
    st["contacted"] = list(contacted)[-3000:]
    json.dump(st, open("hunter_state.json", "w"))
    print(f"GEO_HUNT_SUCCESS: Pitched {len(sent)} businesses!")

if __name__ == "__main__":
    main()
