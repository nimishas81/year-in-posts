# Year in Posts

Scrape your own posts from Threads, LinkedIn or X, and turn a year of them into a
slideshow that plays itself, like a "wrapped" for what you wrote.

![The opening slide](docs/intro.png)

| A month | Later in the year |
|---|---|
| ![A month slide](docs/month.png) | ![Late in the year](docs/month-late.png) |

The screenshots show a made-up person's year. Run `python3 yip.py demo` to see it
play before you scrape anything.

Each month gets a short title, one main post and up to three more, all linked
back to the original. The sky moves from dawn in January to dusk in December.
It runs on your own computer. Your posts stay on your machine.

---

## How it works

1. **Collect your posts.** `scrape` opens a browser window. You log in yourself
   (CAPTCHA and 2FA are fine), and it scrolls your profile and saves every post
   it sees to `data/<platform>.json` and `.csv`. You only log in the first time;
   the browser profile in `.browser/` keeps you signed in. Your password is never
   stored.
2. **Run it again later** and new posts are added. Posts from earlier runs are
   kept even if a later scroll misses them.
3. **Build the slideshow.** `wrap` reads one year of posts and writes a single
   HTML file to `output/`. Open it in any browser, or send it to someone.
   - **With an Anthropic API key**, Claude reads the whole year, picks the posts
     that tell its story (your own decisions and turning points over generic
     takes), and writes each month's title from your own words.
   - **Without a key**, it picks each month's most-engaged posts and titles the
     month with its numbers.

---

## Setup

You need Python 3.10+.

```bash
git clone https://github.com/nimishas81/year-in-posts
cd year-in-posts
pip install -r requirements.txt
python3 -m playwright install chromium
cp .env.example .env        # optional: paste your Anthropic API key
```

Get a key at [console.anthropic.com](https://console.anthropic.com/). Building a
slideshow is one request that reads all of that year's posts.

---

## Use

```bash
# 1. collect (pick any)
python3 yip.py scrape threads  --handle yourname
python3 yip.py scrape linkedin --handle your-profile-slug     # from linkedin.com/in/<slug>
python3 yip.py scrape x        --handle yourname

# 2. build
python3 yip.py wrap threads --year 2026 --name "Your Name"
python3 yip.py wrap threads linkedin x --year 2026            # all in one; each post is labelled

# or just look first
python3 yip.py demo                                          # a made-up year, no login needed
```

Options:

| Flag | Does |
|---|---|
| `scrape --since 2026` | stop scrolling once posts are older than 2026 (faster) |
| `wrap --year 2025` | any year you have posts for (default: this year) |
| `wrap --name "..."` | shown on the opening slide |
| `wrap --no-ai` | pick by engagement even if a key is set |
| `wrap --out file.html` | write somewhere else |

Already have your posts in a spreadsheet? Load it instead of scraping:

```bash
python3 yip.py import linkedin ~/Downloads/Shares.csv
python3 yip.py import threads my_posts.xlsx
```

It looks for a date column and a text column (and URL, likes, replies and reposts
if present), so LinkedIn's data export and most spreadsheets work as they are.

---

## Limits

- **LinkedIn** stops loading your activity feed after about 200–250 posts. For a
  longer history, request your data (Settings → Data privacy → Get a copy of
  your data) and `import` the `Shares.csv` file. Like and comment counts are read
  from the page and may be missing.
- **X** shows roughly your latest 800–3,200 posts on your profile. Retweets and
  replies to other people are left out; your own threads are kept. For older
  posts, download your archive.
- **Threads** loads your full history, but a long scroll sometimes skips a few
  posts. Running `scrape` again fills them in, since nothing already saved is
  dropped.
- Sites change their pages. If a scraper stops finding posts, that's usually why.
- Use it on your own account. Scraping is against these sites' terms in general;
  this reads only what you can already see when logged in, at a human pace.

---

## Files

```
yip.py              the command line: scrape, import, wrap
scrapers/threads.py Threads: reads the post data the page loads as you scroll
scrapers/linkedin.py LinkedIn: reads each post card on your activity feed
scrapers/x.py       X: reads the tweet data the page loads as you scroll
scrapers/common.py  browser, login wait, saving and merging posts
importer.py         CSV / Excel → posts
wrap.py             picks the posts (Claude or engagement) and fills the template
template.html       the slideshow design
examples/           the made-up year used by `demo` and the screenshots
```

`data/`, `output/`, `.browser/` and `.env` are git-ignored.

---

## Licence

MIT. See [LICENSE](LICENSE).
