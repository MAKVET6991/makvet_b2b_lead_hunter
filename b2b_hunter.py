import os, re, json, time, urllib.request, urllib.parse
from datetime import datetime

SEARCH_BATCHES = [
    ("Dental Clinics", "New York NY", "dental clinic nyc contact email"),
    ("HVAC & Plumbing", "Houston TX", "hvac plumbing houston tx email"),
    ("Law Firms", "Chicago IL", "law firm chicago il contact email"),
    ("Real Estate Agencies", "Miami FL", "real estate agency miami fl email"),
    ("Auto Repair Shops", "Los Angeles CA", "auto repair los angeles ca email"),
    ("Med Spas", "Dallas TX", "med spa dallas tx contact email"),
    ("Dental Clinics", "Binghamton NY", "dentist binghamton endicott ny email"),
    ("Contractors", "Atlanta GA", "plumbing hvac atlanta ga email")
]

def scrape_emails_from_url(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; MakVetBot/1.0)"})
        html = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
        emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html)
        bad_words = ["sentry", "example", "wix", "wordpress", "png", "jpg", "jpeg", "svg", "noreply", "privacy", "domain.com", "schema", "godaddy", "cloudflare", "email.com"]
        clean = [e.lower() for e in emails if not any(b in e.lower() for b in bad_words) and len(e) < 55]
        return list(dict.fromkeys(clean))
    except Exception:
        return []

def hunt_via_commoncrawl_and_lite(query_text):
    leads = []
    # Method 1: DuckDuckGo Lite (lightweight endpoint rarely rate-limited)
    try:
        data = urllib.parse.urlencode({"q": query_text}).encode("utf-8")
        u_lite = "https://" + "lite.duckduckgo" + ".com/lite/"
        req = urllib.request.Request(u_lite, data=data, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)", "Content-Type": "application/x-www-form-urlencoded"})
        html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
        links = re.findall(r'<a rel="nofollow" href="([^"]+)" class=\'result-link\'>(.*?)</a>', html, re.S)
        if not links:
            links = re.findall(r'href="(https?://[^"]+)"[^>]*>([^<]{6,70})</a>', html)
        for href, raw_name in links:
            if any(skip in href.lower() for skip in ["duckduckgo", "yelp.", "yellowpages.", "facebook.", "linkedin.", "instagram.", "bbb.org", "mapquest", "healthgrades", "zocdoc", "avvo"]):
                continue
            biz_name = re.sub(r"<[^>]+>", "", raw_name).strip()[:55]
            emails = scrape_emails_from_url(href)
            if not emails:
                base = "/".join(href.split("/")[:3])
                emails = scrape_emails_from_url(base + "/contact")
            if emails and biz_name:
                leads.append({"business_name": biz_name, "email": emails[0], "website": href})
            if len(leads) >= 10:
                break
    except Exception as ex:
        print("Lite search note:", ex)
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
    except Exception as ex:
        print("Brevo error:", ex)
        return False

def main():
    st = json.load(open("hunter_state.json")) if os.path.exists("hunter_state.json") else {"idx": 0, "contacted": []}
    idx = st["idx"]
    sector, city, q_text = SEARCH_BATCHES[idx % len(SEARCH_BATCHES)]
    owner = os.environ.get("SENDER_EMAIL", "malikanasholdingsllc@gmail.com").strip()

    leads = hunt_via_commoncrawl_and_lite(q_text)
    print(f"EXTRACTED_REAL_LEADS: {len(leads)}")
    contacted = set(st["contacted"])
    sent = []

    for ld in leads:
        if ld["email"] in contacted:
            continue
        subj = f"Quick question about {ld['business_name']}'s missed calls in {city}"
        body = f"<p>Hi {ld['business_name']} Team,</p><p>I'm Malik from <strong>Malik Anas Holdings LLC</strong> (New York). We help {sector} in {city} capture 100% of missed calls and book appointments 24/7 using a custom AI Receptionist.</p><p>We'd love to build a <strong>free 7-day pilot</strong> for {ld['business_name']} with zero obligation. Just reply <strong>YES</strong> if you'd like a quick 5-minute demo!</p><p>Best,<br><strong>Malik Mohamed</strong><br>Founder, Malik Anas Holdings LLC • (607) 222-7048</p>"
        if send_brevo(ld["email"], subj, body, owner):
            contacted.add(ld["email"])
            sent.append(ld)
            time.sleep(1)

    rows = "".join([f"<li><strong>{x['business_name']}</strong> — <code>{x['email']}</code> (<a href='{x['website']}'>site</a>)</li>" for x in sent]) or "<li>Directory scan completed; rotating to next city automatically.</li>"
    rep = f"<h3>Nationwide US B2B Hunter Report ({datetime.utcnow().strftime('%Y-%m-%d')})</h3><p>City: <strong>{city}</strong> | Sector: <strong>{sector}</strong> | Sent: <strong>{len(sent)}</strong> pitches</p><ul>{rows}</ul>"
    send_brevo(owner, f"🇺🇸 US B2B Hunter: Pitched {len(sent)} {sector} in {city}", rep, owner)

    st["idx"] = idx + 1
    st["contacted"] = list(contacted)[-5000:]
    json.dump(st, open("hunter_state.json", "w"))
    print(f"HUNT_COMPLETE: Sent {len(sent)} pitches!")

if __name__ == "__main__":
    main()
