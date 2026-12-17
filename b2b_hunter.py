import os, re, json, time, urllib.request, urllib.parse
from datetime import datetime

CC_QUERIES = [
    ("Dental Clinics", "dentist"),
    ("HVAC & Plumbing", "plumbing"),
    ("Law Firms", "lawfirm"),
    ("Real Estate", "realty"),
    ("Auto Repair", "autorepair"),
    ("Med Spas", "medspa"),
    ("Roofing & Contractors", "roofing"),
    ("Chiropractic & Clinics", "chiro")
]

def scrape_emails_from_site(domain):
    for proto in ["https://", "http://"]:
        for path in ["", "/contact", "/contact-us"]:
            try:
                req = urllib.request.Request(proto + domain + path, headers={"User-Agent": "Mozilla/5.0 (compatible; MakVetBot/1.0)"})
                html = urllib.request.urlopen(req, timeout=6).read().decode("utf-8", errors="ignore")
                emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html)
                bad = ["sentry", "example", "wix", "wordpress", "png", "jpg", "jpeg", "svg", "noreply", "privacy", "domain.com", "schema", "godaddy", "cloudflare", "email.com", ".gov", ".edu"]
                clean = [e.lower() for e in emails if not any(b in e.lower() for b in bad) and len(e) < 55]
                if clean:
                    return clean[0]
            except Exception:
                pass
    return ""

def hunt_via_common_crawl(keyword):
    leads = []
    cc_url = "https://" + "index." + "commoncrawl" + ".org/CC-MAIN-2024-51-index?url=*.com/*{keyword}*&output=json&limit=45"
    try:
        req = urllib.request.Request(cc_url, headers={"User-Agent": "MakVetB2BHunter/7.0"})
        raw_lines = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore").splitlines()
        seen_domains = set()
        for line in raw_lines:
            rec = json.loads(line)
            u = rec.get("url", "")
            dom = u.split("/")[2].replace("www.", "").lower() if "://" in u else ""
            if not dom or dom in seen_domains or any(s in dom for s in ["yelp", "facebook", "yellowpages", "linkedin", "instagram", "google", "bing", "yahoo", "amazon", "zocdoc", "healthgrades", "avvo", "indeed", "glassdoor"]):
                continue
            seen_domains.add(dom)
            em = scrape_emails_from_site(dom)
            if em:
                biz = dom.split(".")[0].replace("-", " ").title()
                leads.append({"business_name": biz, "email": em, "website": "https://" + dom})
            if len(leads) >= 10:
                break
    except Exception as ex:
        print("CC index note:", ex)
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
    sector, kw = CC_QUERIES[idx % len(CC_QUERIES)]
    owner = os.environ.get("SENDER_EMAIL", "malikanasholdingsllc@gmail.com").strip()

    leads = hunt_via_common_crawl(kw)
    contacted = set(st["contacted"])
    sent = []

    for ld in leads:
        if ld["email"] in contacted:
            continue
        subj = f"Quick question about {ld['business_name']}'s missed calls"
        body = f"<p>Hi {ld['business_name']} Team,</p><p>I'm Malik from <strong>Malik Anas Holdings LLC</strong> (New York). We help {sector} across the US capture 100% of missed calls and book appointments 24/7 using a custom AI Receptionist.</p><p>We'd love to set up a <strong>free 7-day pilot</strong> for {ld['business_name']} with zero obligation. Just reply <strong>YES</strong> if you'd like a quick 5-minute demo!</p><p>Best,<br><strong>Malik Mohamed</strong><br>Founder, Malik Anas Holdings LLC • (607) 222-7048</p>"
        if send_brevo(ld["email"], subj, body, owner):
            contacted.add(ld["email"])
            sent.append(ld)
            time.sleep(1)

    rows = "".join([f"<li><strong>{x['business_name']}</strong> — <code>{x['email']}</code> (<a href='{x['website']}'>site</a>)</li>" for x in sent]) or "<li>Index batch checked; advancing to next sector automatically.</li>"
    rep = f"<h3>Nationwide US B2B Hunter Report ({datetime.utcnow().strftime('%Y-%m-%d')})</h3><p>Sector: <strong>{sector}</strong> | Sent: <strong>{len(sent)}</strong> real pitches</p><ul>{rows}</ul>"
    send_brevo(owner, f"🇺🇸 US B2B Hunter: Pitched {len(sent)} {sector} Companies", rep, owner)

    st["idx"] = idx + 1
    st["contacted"] = list(contacted)[-5000:]
    json.dump(st, open("hunter_state.json", "w"))
    print(f"COMMON_CRAWL_HUNT_OK: Sent {len(sent)} real pitches!")

if __name__ == "__main__":
    main()

