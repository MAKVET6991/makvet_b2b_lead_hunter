import os, re, json, time, string, urllib.request
from datetime import datetime

SECTORS = [
    ("Dental Clinics", "dental"),
    ("HVAC & Plumbing", "plumbing"),
    ("Law Firms", "law"),
    ("Real Estate", "realty"),
    ("Auto Repair", "auto"),
    ("Med Spas", "medspa"),
    ("Roofing & Contractors", "roofing"),
    ("Chiropractic", "chiro")
]

def scrape_email(domain):
    for proto in ["https://", "http://"]:
        for path in ["", "/contact", "/contact-us"]:
            try:
                req = urllib.request.Request(proto + domain + path, headers={"User-Agent": "Mozilla/5.0 (compatible; MakVetBot/1.0)"})
                html = urllib.request.urlopen(req, timeout=5).read().decode("utf-8", errors="ignore")
                emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html)
                bad = ["sentry", "example", "wix", "wordpress", "png", "jpg", "jpeg", "svg", "noreply", "privacy", "domain.com", "schema", "godaddy", "cloudflare", "email.com", ".gov", ".edu", "126.com", "163.com", "qq.com"]
                clean = [e.lower() for e in emails if not any(b in e.lower() for b in bad) and len(e) < 55]
                if clean:
                    return clean[0]
            except Exception:
                pass
    return ""

def hunt_clean_us_companies(kw, letter):
    leads = []
    cc_host = "index." + "commoncrawl" + ".org"
    try:
        colls = json.loads(urllib.request.urlopen("https://" + cc_host + "/collinfo.json", timeout=15).read().decode())
        api_base = colls[0]["cdx-api"]
        q_url = f"{api_base}?url=*.com/*{kw}*&from={letter}&to={letter}z&output=json&limit=60&filter=status:200&filter=mime:text/html"
        lines = urllib.request.urlopen(urllib.request.Request(q_url, headers={"User-Agent": "MakVetHunter/9.0"}), timeout=20).read().decode("utf-8", errors="ignore").splitlines()
        seen = set()
        for ln in lines:
            u = json.loads(ln).get("url", "")
            dom = u.split("/")[2].replace("www.", "").lower() if "://" in u else ""
            if not dom or dom in seen or any(s in dom for s in ["yelp", "facebook", "yellowpages", "linkedin", "instagram", "google", "bing", "yahoo", "amazon", "zocdoc", "healthgrades", "avvo", "indeed", "glassdoor"]):
                continue
            seen.add(dom)
            em = scrape_email(dom)
            if em:
                leads.append({"business_name": dom.split(".")[0].replace("-", " ").title(), "email": em, "website": "https://" + dom})
            if len(leads) >= 8:
                break
    except Exception as ex:
        print("Query note:", ex)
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
    sector, kw = SECTORS[idx % len(SECTORS)]
    letter = string.ascii_lowercase[(idx // len(SECTORS)) % 26]
    owner = os.environ.get("SENDER_EMAIL", "malikanasholdingsllc@gmail.com").strip()

    leads = hunt_clean_us_companies(kw, letter)
    contacted = set(st["contacted"])
    sent = []

    for ld in leads:
        if ld["email"] in contacted:
            continue
        subj = f"Quick question about {ld['business_name']}'s missed calls"
        body = f"<p>Hi {ld['business_name']} Team,</p><p>I'm Malik from <strong>Malik Anas Holdings LLC</strong> (New York). We help {sector} across the US capture 100% of missed calls and book appointments 24/7 using a custom AI Receptionist.</p><p>We'd love to build a <strong>free 7-day pilot</strong> for {ld['business_name']} with zero obligation. Just reply <strong>YES</strong> if you'd like a quick 5-minute demo!</p><p>Best,<br><strong>Malik Mohamed</strong><br>Founder, Malik Anas Holdings LLC • (607) 222-7048</p>"
        if send_brevo(ld["email"], subj, body, owner):
            contacted.add(ld["email"])
            sent.append(ld)
            time.sleep(1)

    rows = "".join([f"<li><strong>{x['business_name']}</strong> — <code>{x['email']}</code> (<a href='{x['website']}'>site</a>)</li>" for x in sent]) or "<li>Batch scanned; advancing to next letter automatically.</li>"
    rep = f"<h3>Nationwide US B2B Hunter Report ({datetime.utcnow().strftime('%Y-%m-%d')})</h3><p>Sector: <strong>{sector} (Letter {letter.upper()})</strong> | Sent: <strong>{len(sent)}</strong> real pitches</p><ul>{rows}</ul>"
    send_brevo(owner, f"🇺🇸 US B2B Hunter: Pitched {len(sent)} {sector} Companies", rep, owner)

    st["idx"] = idx + 1
    st["contacted"] = list(contacted)[-5000:]
    json.dump(st, open("hunter_state.json", "w"))
    print(f"ALPHABET_CDX_HUNT_OK: Sent {len(sent)} real pitches!")

if __name__ == "__main__":
    main()

