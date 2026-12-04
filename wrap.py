"""Turn a year of posts into a 'wrapped'-style slideshow (one HTML file)."""

import calendar
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from scrapers.common import ROOT, load_posts

PLATFORM_NAMES = {"threads": "Threads", "linkedin": "LinkedIn", "x": "X"}
MODEL = "claude-opus-5-5"


# ── choosing posts ───────────────────────────────────────────────────────────

def _score(p):
    return p["likes"] + 3 * p["replies"] + 2 * p["reposts"] + min(len(p["text"]), 280) / 140


def _caption_from(text: str, words: int = 6) -> str:
    first = re.split(r"(?<=[.!?\n])\s", text.strip(), maxsplit=1)[0]
    w = re.sub(r"[#@]\S+|https?://\S+", "", first).split()
    cap = " ".join(w[:words]).rstrip(",;:-–—")
    return cap[:1].upper() + cap[1:] if cap else ""


def pick_by_engagement(months: dict[int, list[dict]], posts: list[dict]) -> dict:
    """No-AI fallback: each month's most-engaged posts; caption from the top one."""
    story = {"subtitle": "", "months": [], "closing": []}
    for m, items in months.items():
        ranked = sorted((p for p in items if len(p["text"]) >= 20), key=_score, reverse=True) or items
        hero, picks, days = ranked[0], [], {ranked[0]["date"][:10]}
        for p in ranked[1:]:
            if len(picks) == 3:
                break
            if p["date"][:10] not in days:  # spread across the month
                picks.append(p["id"])
                days.add(p["date"][:10])
        likes = sum(p["likes"] for p in items)
        caption = f"{len(items)} posts, {likes:,} likes" if likes else f"{len(items)} posts"
        story["months"].append({"month": m, "caption": caption,
                                "hero": hero["id"], "picks": picks})
    top = sorted(posts, key=_score, reverse=True)
    story["closing"] = [top[0]["id"]] + ([posts[0]["id"]] if posts[0]["id"] != top[0]["id"] else [])
    return story


def pick_with_claude(months: dict[int, list[dict]], year: int, who: str) -> dict:
    """Ask Claude to read the whole year and pick the posts that tell its story."""
    import anthropic
    from pydantic import BaseModel

    class MonthPick(BaseModel):
        month: int
        caption: str
        hero: str
        picks: list[str]

    class Story(BaseModel):
        subtitle: str
        months: list[MonthPick]
        closing: list[str]

    lines = []
    for m, items in months.items():
        lines.append(f"\n## {calendar.month_name[m]} ({len(items)} posts)")
        for p in sorted(items, key=lambda p: p["ts"]):
            text = p["text"].replace("\n", " / ")[:500]
            lines.append(f'[{p["id"]}] {p["date"][:10]} · {p["platform"]} · '
                         f'{p["likes"]} likes, {p["replies"]} replies · {text}')

    prompt = f"""Below is every post {who} published in {year}, grouped by month. Build the
story of their year for a slideshow, one slide per month.

For each month:
- hero: the ID of the single post that best captures that month for them. Prefer
  posts about their own life, work, decisions and turning points over generic
  takes or reshared links. Engagement is a hint, not the rule.
- picks: up to 3 more post IDs from the same month that add different sides of it.
- caption: 2-6 words naming the month, lifted from their own words in that
  month's posts where possible. Never invent facts.

Also give:
- subtitle: one short line for the opening slide, in plain words.
- closing: 1-2 post IDs from anywhere in the year that make a good ending,
  not ones already used as a month's hero.

Only use IDs that appear below. Months with no posts are left out.
{''.join(chr(10) + l for l in lines)}"""

    client = anthropic.Anthropic()
    resp = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        output_config={"effort": "medium"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": prompt}],
        output_format=Story,
    )
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise RuntimeError(f"Claude didn't return picks (stop reason: {resp.stop_reason})")
    return resp.parsed_output.model_dump()


# ── building the page ────────────────────────────────────────────────────────

def _card(p, multi):
    c = {"d": p["date"][:10], "t": p["text"] or "(no text: image or video post)", "u": p["url"]}
    if multi:
        c["pl"] = PLATFORM_NAMES.get(p["platform"], p["platform"])
    return c


def build(platforms: list[str], year: int, name: str = "", use_ai: bool = True,
          out: str | None = None, posts: list[dict] | None = None, story: dict | None = None) -> Path:
    if posts is None:
        posts = [p for pl in platforms for p in load_posts(pl)]
    posts = [p for p in posts
             if p["ts"] and datetime.fromtimestamp(p["ts"], tz=timezone.utc).year == year]
    if not posts:
        raise SystemExit(f"No {year} posts found for {', '.join(platforms)}. Run `scrape` or `import` first.")
    posts.sort(key=lambda p: p["ts"], reverse=True)
    by_id = {p["id"]: p for p in posts}
    months: dict[int, list[dict]] = {}
    for p in sorted(posts, key=lambda p: p["ts"]):
        months.setdefault(int(p["date"][5:7]), []).append(p)

    if story is None and use_ai:
        try:
            print(f"Asking Claude to read {len(posts)} posts and pick the story...")
            story = pick_with_claude(months, year, name or "this person")
        except ImportError:
            print("The anthropic package isn't installed; picking by engagement instead.")
        except TypeError as e:
            if "authentication" not in str(e):
                raise
            print("No Anthropic API key found (see .env.example); picking by engagement instead.")
        except Exception as e:
            print(f"Claude step failed ({e.__class__.__name__}: {e}); picking by engagement instead.")
    fallback = pick_by_engagement(months, posts)
    if story is None:
        story = fallback

    multi = len({p["platform"] for p in posts}) > 1
    chosen = {s["month"]: s for s in story["months"] if s["month"] in months}
    slides = []
    for m, items in months.items():
        s = chosen.get(m) or next(f for f in fallback["months"] if f["month"] == m)
        month_ids = {p["id"] for p in items}
        hero = by_id.get(s["hero"]) if s["hero"] in month_ids else None
        if hero is None:  # model gave an ID from another month or a typo
            s = next(f for f in fallback["months"] if f["month"] == m)
            hero = by_id[s["hero"]]
        picks = [by_id[i] for i in dict.fromkeys(s["picks"]) if i in month_ids and i != hero["id"]][:3]
        picks.sort(key=lambda p: p["ts"])
        slides.append({"m": calendar.month_name[m], "c": s["caption"] or _caption_from(hero["text"]),
                       "k": calendar.month_abbr[m], "h": _card(hero, multi),
                       "p": [_card(p, multi) for p in picks]})

    closing = [by_id[i] for i in story["closing"] if i in by_id][:2] or \
              [by_id[i] for i in fallback["closing"]]
    end = {"a": _card(closing[0], multi), "b": _card(closing[-1] if len(closing) > 1 else posts[-1], multi)}

    where = " + ".join(PLATFORM_NAMES.get(p, p) for p in platforms)
    last = datetime.fromtimestamp(posts[0]["ts"], tz=timezone.utc)
    busiest = max(months, key=lambda m: len(months[m]))
    meta = " · ".join(x for x in [
        name,
        f"{len(posts)} posts",
        f"busiest month: {calendar.month_name[busiest]}",
        f"1 January to {last.day} {calendar.month_name[last.month]}" if last.year == year else "",
    ] if x)
    data = {
        "INTRO": {"big": str(year), "sub": story.get("subtitle") or f"A year on {where}, read back",
                  "meta": meta, "k": str(year)},
        "M": slides,
        "END": end,
    }

    js = "".join(f"const {k}={json.dumps(v, ensure_ascii=False)};" for k, v in data.items())
    js = js.replace("</", "<\\/")  # keep post text from closing the <script> tag
    title = f"{year}, in {where}"
    html = (ROOT / "template.html").read_text()
    html = html.replace("__TITLE__", title).replace("/*__DATA__*/", js)

    out_path = Path(out) if out else ROOT / "output" / f"{year}-{'-'.join(platforms)}.html"
    out_path.parent.mkdir(exist_ok=True)
    out_path.write_text(html)
    print(f"\nSlideshow ready: {out_path}")
    return out_path
