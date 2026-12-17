import os, re, json, time, urllib.request, urllib.parse
from datetime import datetime

TARGET_NICHES = [
    ("Dental Clinics", "dentist clinic", "New York"),
    ("HVAC & Plumbing Companies", "hvac plumbing contractor", "New York"),
    ("Law Firms & Attorneys", "law firm attorney", "New York"),
    ("Real Estate Agencies", "real estate agency", "New York"),
    ("Auto Repair & Body Shops", "auto repair shop", "New York"),
    ("Med Spas & Aesthetic Clinics", "med spa clinic", "New York")
]

CITIES = ["Binghamton", "Endicott", "Syracuse", "Rochester", "Buffalo", "Albany", "Ithaca", "Utica"]

def search_local_businesses(niche_query, city, state):
    q = urllib.parse.quote(f"{niche_query} {city} {state} email contact")
    url = "https://" + "html.duckduckgo" + f".com/html/?q={q}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    leads = []
    try:
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
        blocks = re.findall(r'<a class="result__a" href="([^"]+)"[^>]*>(.*?)</a>.*?<a class="result__snippet"[^>]*>(.*?)</a>', html, re.S)
        for href, raw_title, raw_snip in blocks:
            title = re.sub(r"<[^>]+>", "", raw_title).strip()
            snip = re.sub(r"<[^>]+>", "", raw_snip).strip()
            emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", snip)
            real_url = urllib.parse.unquote(href.split("uddg=")[-1].split("&")[0]) if "uddg=" in href else href
            if not emails and real_url.startswith("http") and not any(x in real_url for x in ["yelp.", "facebook.", "yellowpages.", "bbb.", "linkedin."]):
                try:
                    site_html = urllib.request.urlopen(urllib.request.Request(real_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10).read().decode("utf-8", errors="ignore")
                    emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", site_html)
                except Exception:
                    pass
            clean_emails = [e.lower() for e in emails if not any(bad in e.lower() for bad in ["sentry", "example", "wix", "wordpress", "png", "jpg", "jpeg", "svg", "noreply", "privacy"])]
            if clean_emails:
                leads.append({
                    "business_name": title.split("|")[0].split("-")[0].strip()[:60],
                    "email": clean_emails[0],
                    "city": city,
                    "website": real_url[:100]
                })
            if len(leads) >= 8:
                break
    except Exception as ex:
        print("Search note:", ex)
    return leads
def build_b2b_pitch_email(biz_name, niche_label, city):
    subject = f"Quick question about {biz_name}'s missed calls in {city}"
    html = f"""<!DOCTYPE html>
<html><body style="font-family:Arial,sans-serif;color:#1e293b;line-height:1.6;max-width:600px;margin:20px auto;padding:20px;">
  <p>Hi {biz_name} Team,</p>
  <p>I'm reaching out from <strong>Malik Anas Holdings LLC</strong> right here in Endicott, NY.</p>
  <p>Most <strong>{niche_label}</strong> in {city} lose 35%–50% of incoming inquiries simply because the front desk is busy with a client or after-hours calls go to voicemail—and those callers immediately call the next business on Google.</p>
  <p>We built a <strong>24/7 AI Receptionist & Instant Booking Assistant</strong> specifically for {city} businesses that:</p>
  <ul>
    <li>Answers & texts back missed callers within <strong>5 seconds</strong></li>
    <li>Books appointments directly onto your calendar 24/7</li>
    <li>Costs less than a single lost client per month</li>
  </ul>
  <p><strong>Free 7-Day Pilot:</strong> We'd love to set up a custom AI Receptionist demo trained on <em>{biz_name}</em> completely free for 7 days so you can see the booked appointments yourself—zero obligation.</p>
  <p>Would you be open to a quick 5-minute demo this week? Just reply <strong>"YES"</strong> to this email or call/text us at <strong>(607) 222-7048</strong>.</p>
  <p>Best regards,<br>
  <strong>Malik Mohamed</strong><br>
  Founder, Malik Anas Holdings LLC<br>
  2006 E Main St, Endicott, NY 13760 • <a href="https://makvetmarket.com">MakVetMarket.com</a></p>
  <p style="font-size:11px;color:#64748b;margin-top:24px;">If you prefer not to receive local business outreach from us, simply reply "Unsubscribe".</p>
</body></html>"""
    return subject, html

def send_brevo_email(to_email, subject, html_content, reply_to):
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender_email = os.environ.get("SENDER_EMAIL", "").strip()
    if not api_key or not sender_email:
        return False
    u_send = "https://" + "api.brevo" + ".com/v3/smtp/email"
    hdrs = {"api-key": api_key, "Content-Type": "application/json", "Accept": "application/json"}
    pl = json.dumps({
        "sender": {"name": "Malik Mohamed | Malik Anas Holdings LLC", "email": sender_email},
        "replyTo": {"email": reply_to},
        "to": [{"email": to_email}],
        "subject": subject,
        "htmlContent": html_content
    }).encode("utf-8")
    try:
        urllib.request.urlopen(urllib.request.Request(u_send, data=pl, headers=hdrs), timeout=20)
        return True
    except Exception:
        return False

def main():
    st_file = "hunter_state.json"
    st = json.load(open(st_file)) if os.path.exists(st_file) else {"idx": 0, "contacted": []}
    idx = st["idx"]
    niche_label, niche_query, state = TARGET_NICHES[idx % len(TARGET_NICHES)]
    city = CITIES[(idx // len(TARGET_NICHES)) % len(CITIES)]

    print(f"HUNTING_LEADS: {niche_label} in {city}, {state}")
    leads = search_local_businesses(niche_query, city, state)
    contacted_set = set(st["contacted"])
    sent_today = []
    owner_email = os.environ.get("SENDER_EMAIL", "malikanasholdingsllc@gmail.com").strip()

    for lead in leads:
        em = lead["email"]
        if em in contacted_set:
            continue
        subj, body = build_b2b_pitch_email(lead["business_name"], niche_label, city)
        if send_brevo_email(em, subj, body, owner_email):
            contacted_set.add(em)
            sent_today.append(lead)
            time.sleep(2)

    if sent_today:
        rows = "".join([f"<li><strong>{x['business_name']}</strong> ({x['email']}) — {x['city']}</li>" for x in sent_today])
        rep_html = f"<h3>Daily B2B Lead Hunter Report ({datetime.utcnow().strftime('%Y-%m-%d')})</h3><p>Successfully pitched <strong>{len(sent_today)}</strong> new {niche_label} in {city}, NY:</p><ul>{rows}</ul>"
        send_brevo_email(owner_email, f"🎯 B2B Hunter: Pitched {len(sent_today)} {niche_label} in {city}", rep_html, owner_email)

    st["idx"] = idx + 1
    st["contacted"] = list(contacted_set)[-2000:]
    json.dump(st, open(st_file, "w"))
    print(f"B2B_HUNT_COMPLETE: Sent {len(sent_today)} pitches today!")

if __name__ == "__main__":
    main()
