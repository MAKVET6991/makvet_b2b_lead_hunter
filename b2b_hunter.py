import os, re, json, time, urllib.request, urllib.parse
from datetime import datetime

TARGETS = [
    ("Dental Clinics", '["amenity"="dentist"]', "New York"),
    ("Medical & Aesthetic Clinics", '["amenity"="clinic"]', "New York"),
    ("Law Firms & Attorneys", '["office"="lawyer"]', "New York"),
    ("Real Estate Agencies", '["office"="estate_agent"]', "New York"),
    ("Auto Repair Shops", '["shop"="car_repair"]', "New York"),
    ("HVAC & Plumbing", '["craft"~"hvac|plumber"]', "New York")
]

def scrape_email_from_site(url):
    if not url.startswith("http"):
        url = "https://" + url
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        html = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
        emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html)
        clean = [e.lower() for e in emails if not any(b in e.lower() for b in ["sentry", "example", "wix", "wordpress", "png", "jpg", "svg", "noreply", "privacy", "domain.com"])]
        if clean:
            return clean[0]
    except Exception:
        pass
    return ""

def hunt_osm_businesses(osm_filter, state_name):
    leads = []
    query = f'[out:json][timeout:25];area["name"="{state_name}"]["admin_level"="4"]->.a;(node{osm_filter}["website"](area.a);way{osm_filter}["website"](area.a););out tags 45;'
    u = "https://" + "overpass-api" + ".de/api/interpreter"
    try:
        req = urllib.request.Request(u, data=f"data={urllib.parse.quote(query)}".encode("utf-8"), headers={"User-Agent": "MakVetB2BHunter/3.0"})
        res = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
        for el in res.get("elements", []):
            tags = el.get("tags", {})
            name = tags.get("name", "").strip()
            site = tags.get("website", tags.get("contact:website", "")).strip()
            city = tags.get("addr:city", state_name).strip()
            email = tags.get("email", tags.get("contact:email", "")).strip().lower()
            if not name:
                continue
            if not email and site:
                email = scrape_email_from_site(site)
            if email and "@" in email:
                leads.append({"business_name": name[:55], "email": email, "city": city, "website": site})
            if len(leads) >= 12:
                break
    except Exception as ex:
        print("OSM API note:", ex)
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
    niche_label, osm_filter, state_name = TARGETS[idx % len(TARGETS)]
    owner = os.environ.get("SENDER_EMAIL", "malikanasholdingsllc@gmail.com").strip()

    leads = hunt_osm_businesses(osm_filter, state_name)
    contacted = set(st["contacted"])
    sent = []

    for ld in leads:
        if ld["email"] in contacted:
            continue
        subj = f"Quick question about {ld['business_name']}'s missed calls in {ld['city']}"
        body = f"<p>Hi {ld['business_name']} Team,</p><p>I'm Malik from <strong>Malik Anas Holdings LLC</strong> in Endicott, NY. We help local {niche_label} in {ld['city']} capture 100% of missed calls and book appointments 24/7 with an AI Receptionist.</p><p>We'd love to set up a <strong>free 7-day pilot</strong> for {ld['business_name']} with zero obligation. Reply <strong>YES</strong> if you'd like a quick 5-minute demo!</p><p>Best,<br><strong>Malik Mohamed</strong><br>Malik Anas Holdings LLC • (607) 222-7048</p>"
        if send_brevo(ld["email"], subj, body, owner):
            contacted.add(ld["email"])
            sent.append(ld)
            time.sleep(1.5)

    rows = "".join([f"<li><strong>{x['business_name']}</strong> ({x['city']}) — {x['email']}</li>" for x in sent]) or "<li>Checked directory; rotating to next sector tomorrow.</li>"
    rep = f"<h3>Daily B2B Hunter Report ({datetime.utcnow().strftime('%Y-%m-%d')})</h3><p>Sector: <strong>{niche_label} ({state_name})</strong> | Sent: <strong>{len(sent)}</strong> real pitches</p><ul>{rows}</ul>"
    send_brevo(owner, f"🎯 B2B Hunter: Pitched {len(sent)} {niche_label} in {state_name}", rep, owner)

    st["idx"] = idx + 1
    st["contacted"] = list(contacted)[-3000:]
    json.dump(st, open("hunter_state.json", "w"))
    print(f"OSM_HUNT_DONE: Sent {len(sent)} real pitches!")

if __name__ == "__main__":
    main()
