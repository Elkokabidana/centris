# Centris Listing Watcher 🏠🔔

An automated pipeline that monitors [Centris.ca](https://www.centris.ca) real estate search results, detects new listings, sends real-time Telegram notifications, and archives full listing details (including broker and tax/assessment data) to Google Sheets or CSV.

Built with **Python** and **Playwright** to handle a JavaScript-heavy, paginated site with dynamic cookie-consent overlays.

---

## ✨ Features

- **Automated polling** — checks the search results page on a configurable interval
- **New-listing detection** — tracks previously seen MLS IDs to avoid duplicate alerts
- **Full detail scraping** — visits each new listing's page for price, taxes, assessment, and broker info
- **Instant Telegram notifications** — formatted HTML messages with a link to the listing
- **Google Sheets / CSV export** — every new listing is archived automatically
- **Fault-tolerant** — a failed notification or scrape doesn't cause a listing to be lost; it's simply retried on the next cycle
- **Cookie-consent handling** — automatically dismisses (and force-removes if needed) the Didomi consent banner that can otherwise block navigation

---

## 🏗️ Architecture

```
watcher.py            → main loop: orchestrates polling, dedup, notify, and save
├── config.py          → loads settings from environment variables
├── centris_browser.py → Playwright helpers: page navigation, consent banner dismissal
├── listing_scraper.py → parses search-result pages, handles pagination
├── pipeline.py         → build_full_row(): scrapes full listing + broker detail
├── seen_store.py       → tracks already-notified MLS IDs (JSON-backed)
├── sheets_writer.py    → writes rows to Google Sheets or a CSV fallback
└── telegram_notifier.py→ sends formatted Telegram messages
```

**Flow per cycle:**
1. Load the search results page (`listing_scraper.collect_all_listings`)
2. Compare against `seen_mls.json` to find new listings
3. For each new listing:
   - Scrape full details + broker info (`pipeline.build_full_row`)
   - Append the row to Google Sheets / CSV
   - Send a Telegram notification
   - Mark as "seen" **only if the scrape succeeded** — so failures are retried automatically, not silently dropped

---

## ⚙️ Setup

### 1. Install dependencies

```bash
pip install playwright beautifulsoup4
playwright install chromium

# optional — for Google Sheets output
pip install gspread google-auth

# optional — for auto-loading a .env file
pip install python-dotenv
```

### 2. Configure environment variables

| Variable | Description | Default |
|---|---|---|
| `CENTRIS_SEARCH_URL` | Search results URL to monitor | Terrebonne lots search |
| `MAX_PAGES` | Max result pages to scan per cycle | `2` |
| `MAX_LISTINGS` | Optional cap on listings processed | unlimited |
| `HEADLESS` | Run browser headless | `true` |
| `SCRAPE_DELAY_SECONDS` | Delay between detail-page scrapes | `1.5` |
| `POLL_INTERVAL_SECONDS` | Seconds between watch cycles | `1800` |
| `TELEGRAM_BOT_TOKEN` | Bot token from [@BotFather](https://t.me/BotFather) | — |
| `TELEGRAM_CHAT_ID` | **Your** Telegram user/chat ID (not the bot's ID) | — |
| `GOOGLE_SHEETS_ID` | Spreadsheet ID (omit to use CSV instead) | — |
| `GOOGLE_WORKSHEET_NAME` | Target worksheet name | `Listings` |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Path to service account credentials | — |
| `CSV_OUTPUT` | CSV fallback file path | `centris_export.csv` |
| `SEEN_STORE_PATH` | Path to the seen-listings JSON store | `seen_mls.json` |
| `SEED_ON_FIRST_RUN` | On first run, mark all current listings as seen without notifying | `true` |

Create a `.env` file (if using `python-dotenv`) or export variables directly:

```bash
# Linux / macOS
export TELEGRAM_BOT_TOKEN="your-bot-token"
export TELEGRAM_CHAT_ID="your-chat-id"

# Windows PowerShell
$env:TELEGRAM_BOT_TOKEN="your-bot-token"
$env:TELEGRAM_CHAT_ID="your-chat-id"
```

> ⚠️ Never commit real tokens to the repo — use `.env` and add it to `.gitignore`.

### 3. Run

```bash
# Single run (useful for testing)
python watcher.py --once

# Continuous polling
python watcher.py
```

---

## 🧠 Design notes

- **No lost listings on partial failure** — the seen-store is only updated after a successful scrape, so a Telegram outage or a transient scrape error doesn't permanently skip a listing.
- **Cookie-consent resilience** — the Didomi banner is dismissed both on initial page load *and* before every pagination click, with a JS-based force-removal fallback if the click-based dismissal fails.
- **CSV fallback** — if Google Sheets credentials aren't configured, the sink transparently falls back to a local CSV file with the same schema.

---

## 📦 Tech stack

`Python` · `Playwright` · `BeautifulSoup4` · `gspread` (optional) · `Telegram Bot API`

---

## ⚖️ Disclaimer

This project is for personal, educational use. Scraping any website should respect that site's Terms of Service and `robots.txt`. Use responsibly and at your own risk.
