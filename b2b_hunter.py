import os, re, json, time, urllib.request, urllib.parse
from datetime import datetime

US_CITIES = [
    ("New York City, NY", 40.7128, -74.0060),
    ("Los Angeles, CA", 34.0522, -118.2437),
    ("Chicago, IL", 41.8781, -87.6298),
    ("Houston, TX", 29.7604, -95.3698),
    ("Phoenix, AZ", 33.4484, -112.0740),
    ("Philadelphia, PA", 39.9526, -75.1652),
    ("San Antonio, TX", 29.4241, -98.4936),
    ("San Diego, CA", 32.7157, -117.1611),
    ("Dallas, TX", 32.7767, -96.7970),
    ("Austin, TX", 30.2672, -97.7431),
    ("Miami, FL", 25.7617, -80.1918),
    ("Orlando, FL", 28.5383, -81.3792),
    ("Tampa, FL", 27.9506, -82.4572),
    ("Atlanta, GA", 33.7490, -84.3880),
    ("Seattle, WA", 47.6062, -122.3321),
    ("Denver, CO", 39.7392, -104.9903),
    ("Boston, MA", 42.3601, -71.0589),
    ("Charlotte, NC", 35.2271, -80.8431),
    ("Las Vegas, NV", 36.1699, -115.1398),
    ("Binghamton & Endicott, NY", 42.0987, -75.9180)
]

SECTORS = [
    ("Dental & Medical Clinics", '["amenity"~"dentist|clinic|doctors"]'),
    ("Law Firms & Professional Offices", '["office"~"lawyer|accountant|insurance|estate_agent"]'),
    ("Auto Repair & Service Centers", '["shop"~"car_repair|tyres|car"]'),
    ("Home Contractors & HVAC/Plumbing", '["craft"~"hvac|plumber|electrician|roofer"]')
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
    q = f'[out:json][timeout:18];(node(around:35000,{lat},{lon}){osm_filter}["name"]["website"];way(around:35000,{lat},{lon}){osm_filter}["name"]["website"];);out tags 45;'
    u = "https://" + "overpass-api" + ".de/api/interpreter"
    try:
        req = urllib.request.Request(u, data=f"data={urllib.parse.quote(q)}".encode("utf-8"), headers={"User-Agent": "Mozilla/5.0", "Referer": "https://makvetmarket.com"})
        res = json.loads(urllib.request.urlopen(req, timeout=22).read().decode("utf-8"))
        for el in res.get("elements", []):
            tags = el.get("tags", {})
            name = tags.get("name", "").strip()
            email = tags.get("email", tags.get("contact:email", "")).strip().lower()
            site = tags.get("website", tags.get("contact:website", "")).strip()
            if not email and site:
                email = extract_email(site)
            if name and email and "@" in email:
                leads.append({"business_name": name[:55], "email": email, "website": site})
            if len(leads) >= 12:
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
    city_name, lat, lon = US_CITIES[(idx // len(SECTORS)) % len(US_CITIES)]
    owner = os.environ.get("SENDER_EMAIL", "malikanasholdingsllc@gmail.com").strip()

    leads = hunt_local_leads(osm_filter, lat, lon)
    contacted = set(st["contacted"])
    sent = []

    for ld in leads:
        if ld["email"] in contacted:
            continue
        subj = f"Quick question about {ld['business_name']}'s missed calls"
        body = f"<p>Hi {ld['business_name']} Team,</p><p>I'm Malik from <strong>Malik Anas Holdings LLC</strong> (New York). We help {sector_name} across {city_name} capture 100% of missed calls and book appointments 24/7 using a custom AI Receptionist.</p><p>We'd love to set up a <strong>free 7-day pilot</strong> for {ld['business_name']} with zero obligation. Just reply <strong>YES</strong> if you'd like a quick 5-minute demo!</p><p>Best,<br><strong>Malik Mohamed</strong><br>Founder, Malik Anas Holdings LLC • (607) 222-7048</p>"
        if send_brevo(ld["email"], subj, body, owner):
            contacted.add(ld["email"])
            sent.append(ld)
            time.sleep(1)

    rows = "".join([f"<li><strong>{x['business_name']}</strong> — <code>{x['email']}</code></li>" for x in sent]) or "<li>Checked directory; rotating to next US city automatically.</li>"
    rep = f"<h3>Nationwide US B2B Hunter Report ({datetime.utcnow().strftime('%Y-%m-%d')})</h3><p>City: <strong>{city_name}</strong> | Sector: <strong>{sector_name}</strong> | Sent: <strong>{len(sent)}</strong> pitches</p><ul>{rows}</ul>"
    send_brevo(owner, f"🇺🇸 US B2B Hunter: Pitched {len(sent)} {sector_name} in {city_name}", rep, owner)

    st["idx"] = idx + 1
    st["contacted"] = list(contacted)[-5000:]
    json.dump(st, open("hunter_state.json", "w"))
    print(f"NATIONWIDE_HUNT_SUCCESS: Pitched {len(sent)} businesses in {city_name}!")

if __name__ == "__main__":
    main()


