#!/usr/bin/env python3
"""
GitHub Trending Digest
Fetches trending Python repos (daily + weekly), analyzes with Claude,
and sends a clean HTML email digest.
"""

import os
import json
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime

import requests
from bs4 import BeautifulSoup
import anthropic

# ── Config ────────────────────────────────────────────────────────────────────
RECIPIENT_EMAIL = "i@amshiva.com"
LANGUAGE        = "python"
TIMEFRAMES      = ["daily", "weekly"]       # monthly barely changes day-to-day
TOP_N           = 20                        # repos to fetch per timeframe
CLAUDE_MODEL    = "claude-sonnet-4-6"       # Sonnet is plenty for this; saves cost


# ── 1. Scrape GitHub Trending ─────────────────────────────────────────────────
def fetch_trending(language: str, since: str) -> list[dict]:
    url     = f"https://github.com/trending/{language}?since={since}"
    headers = {"User-Agent": "Mozilla/5.0 (GitHub Trending Digest Bot)"}

    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    repos = []
    for article in soup.select("article.Box-row"):
        h2 = article.select_one("h2 a")
        if not h2:
            continue

        full_name = h2.get("href", "").strip("/")
        desc_el   = article.select_one("p")
        stars_el  = article.select_one("a[href*='stargazers']")
        gained_el = article.select_one("span.d-inline-block.float-sm-right")
        forks_el  = article.select("a.Link--muted")  # second link = forks

        repos.append({
            "full_name":    full_name,
            "url":          f"https://github.com/{full_name}",
            "description":  desc_el.get_text(strip=True) if desc_el else "",
            "stars":        stars_el.get_text(strip=True).replace(",", "") if stars_el else "?",
            "stars_gained": gained_el.get_text(strip=True) if gained_el else "",
            "forks":        forks_el[1].get_text(strip=True).replace(",", "") if len(forks_el) > 1 else "?",
        })

        if len(repos) >= TOP_N:
            break

    return repos


# ── 2. Analyse with Claude ────────────────────────────────────────────────────
def analyze_with_claude(repos: list[dict], timeframe: str) -> dict:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    repo_list = "\n".join([
        f"- [{r['full_name']}]({r['url']}) | ⭐ {r['stars']} ({r['stars_gained']}) | 🍴 {r['forks']}\n"
        f"  {r['description']}"
        for r in repos
    ])

    prompt = f"""You are a sharp startup scout reviewing today's {timeframe} trending GitHub Python repos.

REPOS:
{repo_list}

Categorise into TWO buckets:

**BUCKET 1 – 💰 Clone & Monetize**
Projects you could fork and turn into a product/SaaS. Criteria:
- Solves a real pain point people pay for
- No dominant commercial version yet
- Could add auth + billing + hosted version on top
- Clear B2B or developer-tool angle

**BUCKET 2 – 🔬 Drill Down**
Technically novel or intellectually interesting. Criteria:
- New AI/ML technique or architecture
- Infrastructure paradigm shift
- Interesting problem framing worth deeper exploration
- Could influence your own projects

For each pick:
- Why it belongs in that bucket (2-3 sentences, be specific)
- Bucket 1: concrete monetization angle
- Bucket 2: what specifically to explore deeper
- Build difficulty: Easy / Medium / Hard

Select TOP 4 for each bucket (fewer if none qualify — be strict).

Respond ONLY in valid JSON — no markdown fences, no preamble:
{{
  "monetize": [
    {{
      "name": "owner/repo",
      "url": "https://github.com/owner/repo",
      "description": "one line",
      "why": "specific reason it fits",
      "angle": "concrete monetization idea",
      "difficulty": "Easy|Medium|Hard"
    }}
  ],
  "drill_down": [
    {{
      "name": "owner/repo",
      "url": "https://github.com/owner/repo",
      "description": "one line",
      "why": "why it's interesting",
      "what_to_explore": "specific thread to pull on",
      "difficulty": "Easy|Medium|Hard"
    }}
  ],
  "trend_summary": "2-3 sentence take on what themes dominate this {timeframe}'s trending list"
}}"""

    msg = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = msg.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]

    return json.loads(raw)


# ── 3. Build HTML email ───────────────────────────────────────────────────────
DIFF_STYLE = {
    "Easy":   ("background:#e6f4ea;color:#1e7e34", "🟢"),
    "Medium": ("background:#fff8e1;color:#856404", "🟡"),
    "Hard":   ("background:#fce8e6;color:#c0392b", "🔴"),
}

def diff_badge(difficulty: str) -> str:
    style, emoji = DIFF_STYLE.get(difficulty, ("background:#eee;color:#555", "⚪"))
    return (f'<span style="{style};padding:2px 8px;border-radius:12px;'
            f'font-size:12px;font-weight:500;">{emoji} {difficulty}</span>')


def repo_row(r: dict, bucket: str) -> str:
    if bucket == "monetize":
        extra = f'<div style="color:#1a7f37;font-size:12px;margin-top:3px;">💡 {r["angle"]}</div>'
    else:
        extra = f'<div style="color:#6f42c1;font-size:12px;margin-top:3px;">🔭 {r["what_to_explore"]}</div>'

    return f"""
    <tr>
      <td style="padding:12px 10px;border-bottom:1px solid #f0f0f0;vertical-align:top;">
        <a href="{r['url']}" style="color:#0366d6;font-weight:600;text-decoration:none;font-size:14px;">{r['name']}</a>
        <div style="color:#586069;font-size:13px;margin-top:2px;">{r['description']}</div>
        <div style="color:#24292e;font-size:13px;margin-top:5px;">{r['why']}</div>
        {extra}
      </td>
      <td style="padding:12px 10px;border-bottom:1px solid #f0f0f0;vertical-align:top;text-align:center;">
        {diff_badge(r['difficulty'])}
      </td>
    </tr>"""


def section_table(rows_html: str, header_label: str) -> str:
    return f"""
    <h3 style="color:#24292e;font-size:15px;margin:20px 0 8px 0;">{header_label}</h3>
    <table width="100%" cellpadding="0" cellspacing="0"
           style="border-collapse:collapse;border:1px solid #e1e4e8;border-radius:6px;overflow:hidden;margin-bottom:8px;">
      <thead>
        <tr style="background:#f6f8fa;">
          <th style="padding:10px;text-align:left;font-size:12px;color:#586069;font-weight:600;text-transform:uppercase;letter-spacing:.5px;">Project</th>
          <th style="padding:10px;text-align:center;font-size:12px;color:#586069;font-weight:600;text-transform:uppercase;letter-spacing:.5px;white-space:nowrap;">Difficulty</th>
        </tr>
      </thead>
      <tbody>{rows_html}</tbody>
    </table>"""


def build_email(analyses: dict[str, dict]) -> str:
    date_str = datetime.now().strftime("%B %d, %Y")
    body = ""

    for timeframe, data in analyses.items():
        monetize_rows  = "".join(repo_row(r, "monetize")   for r in data.get("monetize", []))
        drilldown_rows = "".join(repo_row(r, "drill_down") for r in data.get("drill_down", []))

        body += f"""
        <div style="margin-bottom:44px;">
          <div style="display:flex;align-items:center;gap:10px;border-bottom:2px solid #e1e4e8;padding-bottom:8px;margin-bottom:12px;">
            <h2 style="color:#24292e;font-size:19px;margin:0;">
              {"📅" if timeframe == "daily" else "📆"} {timeframe.capitalize()} Trending
            </h2>
          </div>
          <div style="background:#f6f8fa;border-left:3px solid #0366d6;padding:10px 14px;border-radius:0 4px 4px 0;
                      color:#444;font-size:13px;line-height:1.6;margin-bottom:18px;">
            {data.get("trend_summary", "")}
          </div>
          {section_table(monetize_rows,  "💰 Clone &amp; Monetize")}
          {section_table(drilldown_rows, "🔬 Drill Down")}
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;
             color:#24292e;max-width:720px;margin:0 auto;padding:24px;background:#fff;">

  <!-- Header -->
  <div style="background:linear-gradient(135deg,#0366d6 0%,#6f42c1 100%);
              padding:28px 24px;border-radius:10px;margin-bottom:32px;">
    <div style="font-size:28px;margin-bottom:4px;">🐙</div>
    <h1 style="color:#fff;margin:0;font-size:22px;font-weight:700;">GitHub Trending Digest</h1>
    <p style="color:rgba(255,255,255,0.8);margin:6px 0 0 0;font-size:14px;">
      {date_str} &nbsp;·&nbsp; Python &nbsp;·&nbsp; Curated by Claude
    </p>
  </div>

  <!-- Content -->
  {body}

  <!-- Footer -->
  <div style="border-top:1px solid #e1e4e8;padding-top:16px;
              color:#586069;font-size:12px;text-align:center;margin-top:16px;">
    GitHub Trending Digest · Runs daily at 9:30 AM Taipei time · Powered by Claude {CLAUDE_MODEL}
  </div>
</body>
</html>"""


# ── 4. Send via Gmail SMTP ────────────────────────────────────────────────────
def send_email(html: str, subject: str):
    sender   = os.environ["GMAIL_ADDRESS"]
    password = os.environ["GMAIL_APP_PASSWORD"]

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"GitHub Digest <{sender}>"
    msg["To"]      = RECIPIENT_EMAIL
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(sender, password)
        server.sendmail(sender, RECIPIENT_EMAIL, msg.as_string())

    print(f"✅ Email sent to {RECIPIENT_EMAIL}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    analyses = {}

    for timeframe in TIMEFRAMES:
        print(f"\n📦 Fetching {timeframe} trending Python repos...")
        repos = fetch_trending(LANGUAGE, timeframe)
        print(f"   → {len(repos)} repos fetched")

        print(f"   🤖 Analysing with Claude ({CLAUDE_MODEL})...")
        analysis = analyze_with_claude(repos, timeframe)
        analyses[timeframe] = analysis

        m = len(analysis.get("monetize", []))
        d = len(analysis.get("drill_down", []))
        print(f"   ✅ {m} monetize picks, {d} drill-down picks")

    date_str = datetime.now().strftime("%b %d")
    subject  = f"🐙 GitHub Digest · Python · {date_str}"
    html     = build_email(analyses)
    send_email(html, subject)
    print("\n🎉 Done!")


if __name__ == "__main__":
    main()
