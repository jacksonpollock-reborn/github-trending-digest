# 🐙 GitHub Trending Digest

Daily email digest of trending Python repos — curated by Claude into two actionable buckets:
**💰 Clone & Monetize** and **🔬 Drill Down**.

Runs every morning at **9:30 AM Taipei time** via GitHub Actions.

---

## Setup (5 minutes)

### 1. Create a new GitHub repo and push these files

```bash
git init github-trending-digest
cd github-trending-digest
# copy main.py and .github/workflows/daily_digest.yml here
git add .
git commit -m "initial commit"
git remote add origin https://github.com/YOUR_USERNAME/github-trending-digest.git
git push -u origin main
```

### 2. Add 3 GitHub Secrets

Go to your repo → **Settings → Secrets and variables → Actions → New repository secret**

| Secret name        | Value                                      |
|--------------------|--------------------------------------------|
| `ANTHROPIC_API_KEY`  | Your Anthropic API key from console.anthropic.com |
| `GMAIL_ADDRESS`      | Your Gmail address (e.g. you@gmail.com)   |
| `GMAIL_APP_PASSWORD` | Gmail App Password (NOT your regular password) |

**To get a Gmail App Password:**
1. Go to myaccount.google.com → Security
2. Enable 2-Step Verification (if not already)
3. Search "App passwords" → Create one → name it "GitHub Digest"
4. Copy the 16-character password → paste as `GMAIL_APP_PASSWORD`

### 3. Test it manually

Go to your repo → **Actions → GitHub Trending Digest → Run workflow** → click green button.

Check your inbox within ~60 seconds.

---

## What you get

Each morning email contains:

**Daily Trending** + **Weekly Trending** sections, each with:

- **💰 Clone & Monetize** — top 4 projects you could productize, with a specific monetization angle and build difficulty rating
- **🔬 Drill Down** — top 4 technically interesting projects with a specific thread to explore

---

## Customization

Edit `main.py`:

| Variable | Default | Change to... |
|----------|---------|--------------|
| `LANGUAGE` | `"python"` | Any GitHub language slug, e.g. `"typescript"` |
| `TIMEFRAMES` | `["daily", "weekly"]` | Add `"monthly"` if you want |
| `TOP_N` | `20` | Repos fetched per timeframe (more = better coverage, slightly higher API cost) |
| `CLAUDE_MODEL` | `claude-sonnet-4-6` | Switch to `claude-opus-4-6` for deeper analysis |
| `RECIPIENT_EMAIL` | `i@amshiva.com` | Your email |

---

## Cost

~$0.03–0.08 per day using Sonnet (two Claude API calls analyzing ~20 repos each).
