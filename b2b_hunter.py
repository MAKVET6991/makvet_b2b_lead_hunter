import os, re, json, time, urllib.request, urllib.parse
from datetime import datetime

TARGET_NICHES = [
    ("Dental Clinics", "dentist"),
    ("HVAC & Plumbing", "plumbing hvac"),
    ("Law Firms", "attorney law firm"),
    ("Real Estate", "real estate"),
    ("Auto Repair", "auto repair")
]
CITIES = ["Binghamton NY", "Endicott NY", "Syracuse NY", "Rochester NY", "Buffalo NY", "Albany NY", "Ithaca NY"]

def find_leads(niche_q, city):
    leads = []
    q = urllib.parse.quote(f'"{city}" "{niche_q}" "@gmail.com" OR "@yahoo.com" OR "info@" OR "contact@"')
    url = "https://" + "www.bing" + f".com/search?q={q}&count=20"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"})
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
        items = re.findall(r'<li class="b_algo"[^>]*>(.*?)</li>', html, re.S)
        for item in items:
            t_m = re.search(r'<h2[^>]*><a[^>]*>(.*?)</a>', item, re.S)
            title = re.sub(r"<[^>]+>", "", t_m.group(1)).strip() if t_m else f"{niche_q.title()} Business"
            emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", item)
            clean = [e.lower() for e in emails if not any(b in e.lower() for b in ["bing.", "microsoft.", "example.", "sentry.", "wix.", "png", "jpg", "noreply"])]
            if clean:
                leads.append({"business_name": title.split("|")[0].split("-")[0].strip()[:55], "email": clean[0], "city": city})
            if len(leads) >= 10:
                break
    except Exception as ex:
        print("Search note:", ex)
    return leads

def send_brevo(to_email, subject, html_body, reply_to):
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender = os.environ.get("SENDER_EMAIL", "").strip()
    if not api_key or not sender:
        print("MISSING_SECRETS: BREVO_API_KEY or SENDER_EMAIL")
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
    niche_label, niche_q = TARGET_NICHES[idx % len(TARGET_NICHES)]
    city = CITIES[(idx // len(TARGET_NICHES)) % len(CITIES)]
    owner = os.environ.get("SENDER_EMAIL", "malikanasholdingsllc@gmail.com").strip()

    leads = find_leads(niche_q, city)
    print(f"FOUND_LEADS_COUNT: {len(leads)} for {niche_label} in {city}")
    contacted = set(st["contacted"])
    sent = []

    for ld in leads:
        if ld["email"] in contacted:
            continue
        subj = f"Quick question about {ld['business_name']}'s missed calls in {city}"
        body = f"<p>Hi {ld['business_name']} Team,</p><p>I'm Malik from <strong>Malik Anas Holdings LLC</strong> in Endicott, NY. We help local {niche_label} businesses in {city} capture 100% of missed calls and book appointments 24/7 with an AI Receptionist.</p><p>We'd love to build a <strong>free 7-day pilot</strong> for {ld['business_name']} with zero obligation. Reply <strong>YES</strong> if you'd like a quick 5-minute demo!</p><p>Best,<br><strong>Malik Mohamed</strong><br>Malik Anas Holdings LLC • (607) 222-7048</p>"
        if send_brevo(ld["email"], subj, body, owner):
            contacted.add(ld["email"])
            sent.append(ld)
            time.sleep(1)

    rows = "".join([f"<li><strong>{x['business_name']}</strong> — {x['email']}</li>" for x in sent]) or "<li>No new uncontacted emails matched today's batch; rotating to next city tomorrow.</li>"
    rep = f"<h3>Daily B2B Hunter Report ({datetime.utcnow().strftime('%Y-%m-%d')})</h3><p>Target: <strong>{niche_label}</strong> in <strong>{city}</strong> | Sent: <strong>{len(sent)}</strong> pitches</p><ul>{rows}</ul>"
    send_brevo(owner, f"🎯 B2B Hunter Report: {len(sent)} {niche_label} Pitched in {city}", rep, owner)

    st["idx"] = idx + 1
    st["contacted"] = list(contacted)[-2000:]
    json.dump(st, open("hunter_state.json", "w"))
    print("B2B_CYCLE_FINISHED_OK")

if __name__ == "__main__":
    main()
