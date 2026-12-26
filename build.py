"""
Auto-update build script for personal website.
Fetches data from Google Scholar (via SerpAPI) and ORCID,
writes JSON data files, then rebuilds index.html from template.
"""

import json
import os
import re
import shutil
import sys
import urllib.request
import urllib.parse
from datetime import datetime
from html import escape
from pathlib import Path

import article_pages


# ── Configuration ──────────────────────────────────────────────
SCHOLAR_ID = "lhY8R2wAAAAJ"
ORCID_ID = "0000-0003-3091-9555"
SERPAPI_KEY = os.environ.get("SERPAPI_KEY", "")

# Allow passing via CLI: python build.py --key YOUR_KEY
if "--key" in sys.argv:
    idx = sys.argv.index("--key")
    if idx + 1 < len(sys.argv):
        SERPAPI_KEY = sys.argv[idx + 1]

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
TEMPLATE_FILE = os.path.join(os.path.dirname(__file__), "template.html")
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "index.html")
SITE_DIR = Path(__file__).resolve().parent


# ── Helpers ────────────────────────────────────────────────────

def fetch_json(url, headers=None):
    """Fetch JSON from a URL."""
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def save_json(filename, data):
    """Save data as JSON in the data/ directory."""
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Saved {path}")


def load_json(filename):
    """Load JSON from the data/ directory."""
    path = os.path.join(DATA_DIR, filename)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


# ── Google Scholar (via SerpAPI) ───────────────────────────────

def fetch_scholar_profile():
    """Fetch author profile: citations, h-index, i10-index."""
    if not SERPAPI_KEY:
        print("  [WARN] SERPAPI_KEY not set, skipping Scholar profile")
        return None

    params = urllib.parse.urlencode({
        "engine": "google_scholar_author",
        "author_id": SCHOLAR_ID,
        "api_key": SERPAPI_KEY,
    })
    url = f"https://serpapi.com/search.json?{params}"
    data = fetch_json(url)

    # Extract citation stats
    cited_by = data.get("cited_by", {})
    table = cited_by.get("table", [])

    stats = {"citations": 0, "h_index": 0, "i10_index": 0}
    for row in table:
        if "citations" in row:
            stats["citations"] = row["citations"].get("all", 0)
        if "h_index" in row:
            stats["h_index"] = row["h_index"].get("all", 0)
        if "i10_index" in row:
            stats["i10_index"] = row["i10_index"].get("all", 0)

    # Extract articles
    articles = []
    for article in data.get("articles", []):
        articles.append({
            "title": article.get("title", ""),
            "authors": article.get("authors", ""),
            "venue": article.get("publication", ""),
            "year": article.get("year", ""),
            "citations": article.get("cited_by", {}).get("value", 0),
            "link": article.get("link", ""),
        })

    result = {
        "stats": stats,
        "articles": articles,
        "fetched_at": datetime.now(tz=None).isoformat() + "Z",
    }
    save_json("scholar.json", result)
    return result


def fetch_scholar_all_articles():
    """Fetch ALL articles with pagination (for complete publication list)."""
    if not SERPAPI_KEY:
        return None

    all_articles = []
    start = 0

    while True:
        params = urllib.parse.urlencode({
            "engine": "google_scholar_author",
            "author_id": SCHOLAR_ID,
            "api_key": SERPAPI_KEY,
            "start": start,
            "num": 100,
        })
        url = f"https://serpapi.com/search.json?{params}"
        data = fetch_json(url)

        articles = data.get("articles", [])
        if not articles:
            break

        for article in articles:
            all_articles.append({
                "title": article.get("title", ""),
                "authors": article.get("authors", ""),
                "venue": article.get("publication", ""),
                "year": article.get("year", ""),
                "citations": article.get("cited_by", {}).get("value", 0),
                "link": article.get("link", ""),
            })

        # Check if there are more pages
        if len(articles) < 100:
            break
        start += 100

    return all_articles


# ── ORCID ──────────────────────────────────────────────────────

def fetch_orcid_works():
    """Fetch publications from ORCID public API."""
    url = f"https://pub.orcid.org/v3.0/{ORCID_ID}/works"
    headers = {"Accept": "application/json"}
    data = fetch_json(url, headers)

    works = []
    for group in data.get("group", []):
        summary = group.get("work-summary", [{}])[0]
        title_obj = summary.get("title", {})
        title = title_obj.get("title", {}).get("value", "") if title_obj else ""

        # Get year
        pub_date = summary.get("publication-date", {}) or {}
        year = ""
        if pub_date and pub_date.get("year"):
            year = pub_date["year"].get("value", "")

        # Get journal
        journal = summary.get("journal-title", {})
        venue = journal.get("value", "") if journal else ""

        # Get DOI from external IDs
        doi = ""
        ext_ids = summary.get("external-ids", {}) or {}
        for eid in ext_ids.get("external-id", []):
            if eid.get("external-id-type") == "doi":
                doi = eid.get("external-id-value", "")
                break

        works.append({
            "title": title,
            "year": year,
            "venue": venue,
            "doi": doi,
            "put_code": summary.get("put-code", ""),
        })

    # Sort by year descending
    works.sort(key=lambda w: w.get("year", "0"), reverse=True)

    result = {
        "works": works,
        "total": len(works),
        "fetched_at": datetime.now(tz=None).isoformat() + "Z",
    }
    save_json("orcid.json", result)
    return result


# ── HTML Builder ───────────────────────────────────────────────

def format_authors(authors_str: str) -> str:
    """Escape the authors string and bold the author name in it.

    Scholar truncates long author lists with "...", which can hide MA Qureshi
    entirely (e.g. Nature Aging Civiletto et al. 2025). When that happens we
    append an explicit credit since articles come from his profile by construction.
    """
    if not authors_str:
        return ""
    result = escape(authors_str, quote=False)
    result = re.sub(
        r"(?:Mohammed\s+)?(?:MAMH|M\.?\s+Adnan\s+|M\.?\s*A\.?\s*|A\.?M\.?\s*|A\s+)Qureshi",
        "<strong>MA Qureshi</strong>",
        result,
    )
    # Fallback: if Scholar truncated authors and "Qureshi" was lost, append it
    if "Qureshi" not in result:
        if result.rstrip().endswith("..."):
            result = result.rstrip(". ,") + ", <strong>MA Qureshi</strong>, et al."
        else:
            result = result.rstrip(" ,") + ", <strong>MA Qureshi</strong>, et al."
    return result


def get_journal_cover(venue: str) -> tuple[str, str, str]:
    """Map a venue string to (css_class, line1, line2) for the cover thumbnail."""
    if not venue:
        return ("generic", "Article", "")
    v = venue.lower()
    if "nature aging" in v:
        return ("nature-aging", "nature", "aging")
    if "nature" in v:
        return ("nature", "nature", "")
    if "plos" in v or "ploS" in v.lower():
        return ("plos", "PLOS", "")
    if "febs" in v:
        return ("febs", "FEBS", "JOURNAL")
    if "biological chemistry" in v or v.startswith("jbc") or "journal of biological chemistry" in v:
        return ("jbc", "JBC", "")
    if "biology open" in v:
        return ("bio-open", "Biology", "Open")
    if "experimental gerontology" in v or "gerontology" in v:
        return ("exp-gerontol", "Exp.", "Gerontol.")
    if "cell reports" in v:
        return ("cell", "Cell", "Reports")
    if "cell" in v:
        return ("cell", "Cell", "")
    if "current developments in nutrition" in v or "nutrition" in v:
        return ("cdn", "Current", "Nutrition")
    return ("generic", "Article", "")


def fill_numbers(html: str, stats: dict | None, pub_count: int) -> str:
    """Put the live paper and citation counts where the template marks them."""
    citations = stats.get("citations", 0) if stats else 0
    for name, value in (("PUB_COUNT", pub_count), ("CITATIONS", citations)):
        html = re.sub(rf"<!--{name}-->\d*", str(value), html)
    return html


def normalize_title(title: str) -> str:
    """Lowercase a title and reduce it to alphanumeric words for matching."""
    return " ".join(re.findall(r"[a-z0-9]+", (title or "").lower()))


def titles_match(a: str, b: str) -> bool:
    """True if two titles are the same paper.

    Scholar sometimes truncates long titles, so a long-enough prefix of the
    other title also counts as a match.
    """
    na, nb = normalize_title(a), normalize_title(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    shorter, longer = sorted((na, nb), key=len)
    return len(shorter) >= 20 and longer.startswith(shorter)


def merge_curated_publications(curated: list[dict], articles: list[dict]) -> list[dict]:
    """Combine the hand-maintained peer-reviewed list with live Scholar data.

    The curated list (data/peer_reviewed.json) decides WHICH papers appear;
    Scholar supplies citation counts, author lists and its fuller venue string.
    A DOI link is preferred over the Scholar link. Papers not (yet) on Scholar
    are still listed from their curated fields.
    """
    merged = []
    for paper in curated:
        match = next((a for a in articles if titles_match(paper.get("title", ""), a.get("title", ""))), None) or {}
        doi = (paper.get("doi") or "").strip().lower()
        merged.append({
            "title": paper.get("title", ""),
            "year": paper.get("year", ""),
            "venue": match.get("venue") or paper.get("venue", ""),
            "authors": match.get("authors") or paper.get("authors", ""),
            "citations": match.get("citations") or 0,
            "link": f"https://doi.org/{doi}" if doi else match.get("link", ""),
            "plain": paper.get("plain", ""),
        })
    merged.sort(key=lambda p: p.get("year") or "0", reverse=True)
    return merged


def build_publications_html(articles: list[dict]) -> str:
    """Build the publications list HTML from Scholar data alone.

    Fallback used when data/peer_reviewed.json is missing: shows the 8 most
    recent Scholar entries, skipping theses and undated items.
    """
    # Filter out dissertations and articles without year
    SKIP_VENUES = ["university of texas", "dissertation", "thesis"]
    filtered = []
    for a in articles:
        if not a.get("year"):
            continue
        venue_lower = (a.get("venue") or "").lower()
        if any(skip in venue_lower for skip in SKIP_VENUES):
            continue
        filtered.append(a)

    # Deduplicate by title, sort by citations
    seen_titles = set()
    top_articles = []
    for a in sorted(filtered, key=lambda x: x.get("citations") or 0, reverse=True):
        title_lower = a["title"].lower().strip()
        if title_lower not in seen_titles:
            seen_titles.add(title_lower)
            top_articles.append(a)

    # Sort by year descending for display
    top_articles.sort(key=lambda x: x.get("year", "0"), reverse=True)

    # Take top 8 publications
    return render_publications_html(top_articles[:8])


def render_publications_html(pubs: list[dict]) -> str:
    """Render publication rows, in the order given."""
    items = []
    for pub in pubs:
        year = escape(pub.get("year", ""), quote=False)
        title = escape(pub.get("title", ""), quote=False)
        title = re.sub(r"C\. elegans", "<em>C. elegans</em>", title)
        if pub.get("link"):
            title = (
                f'<a href="{escape(pub["link"])}" target="_blank" rel="noopener">'
                f'{title}<span class="sr"> (opens in a new tab)</span></a>'
            )

        # Co-first author badge: only for the 2020 PLoS Pathogens paper
        badge = ""
        if "branched-chain amino acid" in pub.get("title", "").lower() and pub.get("year") == "2020":
            badge = ' <span class="tag">Co-first author</span>'

        plain = f'<p class="plain">{escape(pub["plain"], quote=False)}</p>' if pub.get("plain") else ""
        authors = format_authors(pub.get("authors", ""))
        authors_html = f"<p>{authors}</p>" if authors else ""

        # Page ranges take an en dash.
        venue = re.sub(r"(?<=\d)-(?=\d)", "–", escape(pub.get("venue", ""), quote=False))
        citations = pub.get("citations") or 0
        cited = f"{citations} citation{'s' if citations != 1 else ''}" if citations else ""
        source = " · ".join(part for part in (venue, cited) if part)
        source_html = f"<p>{source}</p>" if source else ""

        cover_class, line1, line2 = get_journal_cover(pub.get("venue", ""))
        mark = f"{line1}<br>{line2}" if line2 else line1
        items.append(
            f'<li class="pub"><div class="pub-cover {cover_class}" aria-hidden="true">'
            f'<span class="cover-mark">{mark}</span><span class="cover-issue">{year}</span></div>\n'
            f"<div><h3>{title}{badge}</h3>{plain}{authors_html}{source_html}</div></li>"
        )
    return "\n".join(items)


def link_published_articles(html: str, articles: list[dict]) -> str:
    """Keep <!--IF_ARTICLE:key-->...<!--END_IF--> once an article with that `goes_with:` key is published.

    The template is public, so it must not name an unpublished article.
    """
    live = {a["goes_with"]: f'articles/{a["slug"]}/' for a in articles if a.get("goes_with")}
    return re.sub(
        r"<!--IF_ARTICLE:([a-z0-9-]+)-->(.*?)<!--END_IF-->",
        lambda m: m.group(2).replace("{{ARTICLE_URL}}", live[m.group(1)]) if m.group(1) in live else "",
        html,
        flags=re.DOTALL,
    )


def build_html(output_file: str = OUTPUT_FILE, articles: list[dict] | None = None):
    """Read template.html, inject data and the latest articles, write index.html."""
    site_articles = articles or []
    if not os.path.exists(TEMPLATE_FILE):
        print(f"  [WARN] Template not found: {TEMPLATE_FILE}")
        return False

    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        html = f.read()

    # Articles: section and nav links appear once something is published.
    # Without articles the placeholder lines are dropped entirely.
    home_articles = [a for a in site_articles if a["on_homepage"]]
    nav = '<a href="#articles">Articles</a>' if home_articles else ""
    section = article_pages.render_homepage_section(home_articles, len(site_articles))
    for marker, fragment in (("ARTICLES_NAV", nav), ("ARTICLES_SECTION", section)):
        if fragment:
            html = html.replace(f"<!--{marker}-->", fragment.lstrip())
        else:
            html = re.sub(rf" *<!--{marker}-->\n+", "", html)
    html = link_published_articles(html, site_articles)

    # Load data
    scholar = load_json("scholar.json")
    curated = (load_json("peer_reviewed.json") or {}).get("papers", [])

    if scholar:
        stats = scholar.get("stats", {})
        articles = scholar.get("articles", [])

        if curated:
            # Hand-maintained peer-reviewed list (matches Web of Science).
            pub_count = len(curated)
            pub_html = render_publications_html(merge_curated_publications(curated, articles))
        else:
            # Fallback: count real publications (filter same as pub list)
            SKIP_VENUES = ["university of texas", "dissertation", "thesis"]
            pub_count = len([a for a in articles if a.get("year") and
                            not any(s in (a.get("venue") or "").lower() for s in SKIP_VENUES)])
            pub_html = build_publications_html(articles)

        html = fill_numbers(html, stats, pub_count)

        # Replace publications
        html = re.sub(
            r'<!--PUBS_START-->.*?<!--PUBS_END-->',
            lambda _: f'<!--PUBS_START-->\n{pub_html}\n      <!--PUBS_END-->',
            html,
            flags=re.DOTALL,
        )

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(article_pages.typeset(html))

    print(f"  Built {output_file}")
    return True


def build_site(out_dir: Path, article_dirs: list[Path]) -> bool:
    """Write every generated page: homepage, articles and sitemap."""
    # Load first: a mistake in an article stops the build before anything changes.
    articles = article_pages.load_articles(article_dirs)
    if not build_html(str(out_dir / "index.html"), articles):
        return False
    article_pages.write_article_pages(articles, out_dir)
    article_pages.write_not_found_page(out_dir, bool(articles))
    fetched = (load_json("scholar.json") or {}).get("fetched_at", "")[:10]
    lastmod = max([fetched or datetime.now().date().isoformat(), *(a["updated"] for a in articles)])
    (out_dir / "sitemap.xml").write_text(
        article_pages.build_sitemap(articles, lastmod), encoding="utf-8")
    print(f"  Articles: {len(articles)}")
    return True


def build_preview() -> None:
    """Build a private copy of the site, drafts included, in _preview/."""
    preview = SITE_DIR / "_preview"
    if preview.exists():
        shutil.rmtree(preview)
    preview.mkdir()
    shutil.copytree(SITE_DIR / "assets", preview / "assets")
    for name in ("styles.css", "script.js", "article.js"):
        shutil.copy(SITE_DIR / name, preview / name)
    build_site(preview, [article_pages.PUBLISHED_DIR, article_pages.DRAFTS_DIR])


# ── Main ───────────────────────────────────────────────────────

def main():
    if "--preview" in sys.argv:
        build_preview()
        return
    if "--no-fetch" in sys.argv:
        build_site(SITE_DIR, [article_pages.PUBLISHED_DIR])
        return

    print("[BUILD] Personal website auto-updater")
    print(f"  Scholar ID: {SCHOLAR_ID}")
    print(f"  ORCID ID:   {ORCID_ID}")
    print()

    # Step 1: Fetch Google Scholar data
    print("[SCHOLAR] Fetching Google Scholar data...")
    try:
        scholar = fetch_scholar_profile()
        if scholar:
            stats = scholar["stats"]
            print(f"  Citations: {stats['citations']}, h-index: {stats['h_index']}")
            print(f"  Articles found: {len(scholar['articles'])}")
    except Exception as e:
        print(f"  [ERROR] Scholar fetch failed: {e}")

    # Step 2: Fetch ORCID data
    print("\n[ORCID] Fetching ORCID data...")
    try:
        orcid = fetch_orcid_works()
        if orcid:
            print(f"  Works found: {orcid['total']}")
    except Exception as e:
        print(f"  [ERROR] ORCID fetch failed: {e}")

    # Step 3: Build HTML
    print("\n[HTML] Building pages from templates...")
    try:
        success = build_site(SITE_DIR, [article_pages.PUBLISHED_DIR])
        if success:
            print("\n[DONE] Site updated successfully!")
        else:
            print("\n[WARN] Build skipped (no template found)")
    except Exception as e:
        print(f"\n[ERROR] Build failed: {e}")
        raise

    print()


if __name__ == "__main__":
    main()
