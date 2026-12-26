"""
Articles section: turns Markdown files into pages, homepage cards and sitemap
entries. Called from build.py; see content/README.md for how to publish.
"""

import json
import math
import re
import shutil
from datetime import date
from html import escape, unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PUBLISHED_DIR = ROOT / "content" / "articles"
DRAFTS_DIR = ROOT / "_drafts"  # git-ignored: the repo and the site are both public
PAGE_TEMPLATE = ROOT / "article_template.html"

SITE_URL = "https://adnanqureshi2810.github.io"
AUTHOR = "Mohammed Adnan Qureshi"
WORDS_PER_MINUTE = 220
HOMEPAGE_LIMIT = 4
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
DEFAULT_SHARE_IMAGE = f"{SITE_URL}/assets/og-card.jpg?v=3"

LIST_TITLE = "Articles on ingredient science"
LIST_DESCRIPTION = "Practical notes for people who choose, make and sell ingredients. Every number links to its source."
NOTE = (
    "I work in preclinical ingredient research as Director of Innovation at NemaLife. I write here in a "
    "personal capacity, and the views are my own. This is general information, not medical or regulatory advice."
)


# ── Loading ────────────────────────────────────────────────────

def plain(text: str) -> str:
    """Drop *emphasis* marks, for places that can't show italics."""
    return re.sub(r"\*([^*]+)\*", r"\1", text)


def inline_html(text: str) -> str:
    """Escape text and turn *emphasis* into italics (species names, mostly)."""
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escape(text))


def typeset(html: str) -> str:
    """Curly quotes and apostrophes in the text, leaving tags, scripts and styles alone."""
    out = []
    for part in re.split(r"(<!--.*?-->|<script.*?</script>|<style.*?</style>|</?[a-zA-Z!](?:[^<>\"']|\"[^\"]*\"|'[^']*')*>)", html, flags=re.S):
        if not part.startswith("<"):
            part = part.replace("&#x27;", "'").replace("&#39;", "'").replace("&quot;", '"')
            part = re.sub(r'(^|[\s(\[])"(?=\S)', "\\1“", part).replace('"', "”")
            part = re.sub(r"(^|[\s(\[])'(?=[^\W\d])", "\\1‘", part).replace("'", "’")
        out.append(part)
    return "".join(out)


def parse_credit(line: str, where: str) -> dict:
    """Read one photo credit: what | who | licence | link."""
    parts = [p.strip() for p in line.split(" | ")]
    if len(parts) != 4 or not all(parts) or not parts[3].startswith("https://"):
        raise ValueError(f"{where}: credit '{line}' must look like: what | who | licence | https://link")
    return dict(zip(("what", "by", "licence", "link"), parts))


def read_optional(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def check_media(folder: Path, name: str, kind: str, types: set[str]) -> None:
    """Stop the build if a file is missing or misspelled. Capitals count online, though not on Windows."""
    names = {p.name for p in folder.iterdir()} if folder.is_dir() else set()
    if name not in names or Path(name).suffix.lower() not in types:
        raise ValueError(f"{folder.name}: {kind} '{name}' not found (check spelling, capitals and file type)")


def insert_charts(body: str, folder: Path) -> str:
    """Swap each <!-- chart: name.svg --> for that file, so charts use the page's fonts and colors."""
    def load(match: re.Match) -> str:
        check_media(folder, match.group(1), "chart", {".svg"})
        return (folder / match.group(1)).read_text(encoding="utf-8").strip()
    return re.sub(r"<!--\s*chart:\s*(.*?)\s*-->", load, body)


def label_cells(body: str) -> str:
    """Give each table cell its column's name, so phones can stack rows and still show it."""
    def label_table(match: re.Match) -> str:
        table = match.group(0)
        names = [escape(unescape(re.sub(r"<[^>]+>", "", h)).strip()) for h in re.findall(r"<th[^>]*>(.*?)</th>", table, re.S)]
        def label_row(row: re.Match) -> str:
            cells = iter(names)
            return re.sub(r"<td", lambda _: f'<td data-label="{next(cells, "")}"', row.group(0))
        return re.sub(r"<tr>.*?</tr>", label_row, table, flags=re.S)
    return re.sub(r"<table>.*?</table>", label_table, body, flags=re.S)


def parse_article(path: Path) -> dict:
    """Read one Markdown file. The file name becomes the page address."""
    slug = path.stem
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        raise ValueError(f"{path.name}: file name must be lowercase-words-with-dashes.md")

    import markdown  # only needed once there are articles, so the weekly refresh runs without it

    md = markdown.Markdown(extensions=["meta", "extra", "sane_lists"])
    # Photos and charts live in a folder with the same name as the article.
    media = path.with_suffix("")
    body = md.convert(path.read_text(encoding="utf-8-sig"))
    points = [line.strip() for line in md.Meta.get("points", []) if line.strip()]
    credits = [parse_credit(line, path.name) for line in md.Meta.get("credits", []) if line.strip()]
    meta = {key: " ".join(lines).strip() for key, lines in md.Meta.items()}

    for field in ("title", "description", "date"):
        if not meta.get(field):
            raise ValueError(f"{path.name}: missing '{field}:' at the top of the file")
    updated = meta.get("updated") or meta["date"]
    for value in (meta["date"], updated):
        try:
            # Dates are sorted as text, so only the dashed form is accepted.
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError
        except ValueError:
            raise ValueError(f"{path.name}: date '{value}' must look like 2026-12-31") from None

    pictures = re.findall(r'<img[^>]*\ssrc="([^"]+)"', body)
    for name in [meta.get("photo"), *(src for src in pictures if "://" not in src)]:
        if name:
            check_media(media, name, "photo", PHOTO_TYPES)

    words = len(unescape(re.sub(r"<[^>]+>", " ", body)).split())
    return {
        "slug": slug,
        "title": plain(meta["title"]),
        "title_html": inline_html(meta["title"]),
        "description": plain(meta["description"]),
        "description_html": inline_html(meta["description"]),
        "points": points,
        "credits": credits,
        "goes_with": meta.get("goes_with", ""),
        "on_homepage": meta.get("homepage", "yes").lower() != "no",
        "date": meta["date"],
        "updated": updated,
        "tag": meta.get("tag", ""),
        "minutes": max(1, math.ceil(words / WORDS_PER_MINUTE)),
        "body": insert_charts(label_cells(body), media),
        "media": media if media.is_dir() else None,
        "photo": meta.get("photo", ""),
        "photo_alt": meta.get("photo_alt", ""),
        "photo_caption": meta.get("photo_caption", ""),
        # Optional companions with the same file name: line art and share image.
        "art": read_optional(path.with_suffix(".svg")),
        "share_image": path.with_suffix(".jpg") if path.with_suffix(".jpg").exists() else None,
    }


def load_articles(folders: list[Path]) -> list[dict]:
    """Load every article in the given folders, newest first."""
    articles = [parse_article(p) for folder in folders for p in sorted(folder.glob("*.md"))]
    return sorted(articles, key=lambda a: a["date"], reverse=True)


# ── Fragments ──────────────────────────────────────────────────

def format_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%b} {d.day}, {d.year}"


def render_meta(article: dict) -> str:
    return (
        f'<time datetime="{article["date"]}">{format_date(article["date"])}</time>'
        f' · {article["minutes"]} min read'
    )


def card_picture(article: dict, link_prefix: str) -> str:
    """The card's photo, or its line art if there is no photo. Decorative: the title says it all."""
    if article["photo"]:
        src = f'{link_prefix}{article["slug"]}/{escape(article["photo"])}'
        return f'<div class="story-pic"><img src="{src}" alt="" loading="lazy"></div>\n'
    if article["art"]:
        return f'<div class="story-pic" aria-hidden="true">{article["art"]}</div>\n'
    return ""


def render_tag(article: dict) -> str:
    return f'<span class="tag">{escape(article["tag"])}</span>\n' if article["tag"] else ""


def render_cards(articles: list[dict], link_prefix: str, heading: str) -> str:
    """Two columns of cards. With an odd number, the newest one spans both."""
    items = [
        f'''<li class="panel story">{card_picture(a, link_prefix)}<div class="story-text">{render_tag(a)}\
<{heading}><a href="{link_prefix}{a["slug"]}/">{a["title_html"]}</a></{heading}>
<p>{a["description_html"]}</p>
<p class="meta">{render_meta(a)}</p></div></li>'''
        for a in articles
    ]
    return '<ul class="stories">\n' + "\n".join(items) + "\n</ul>"


def render_homepage_section(articles: list[dict], total: int | None = None) -> str:
    """Homepage block with the latest articles; empty until one is published."""
    if not articles:
        return ""
    shown = articles[:HOMEPAGE_LIMIT]
    more = ""
    if (len(articles) if total is None else total) > len(shown):
        more = '\n<p class="all-pubs"><a href="articles/">All articles</a></p>'
    return f'''<section id="articles"><h2>Articles</h2>
<p class="intro">{escape(LIST_DESCRIPTION)}</p>
{render_cards(shown, "articles/", "h3")}{more}
</section>'''


def json_ld(data: dict) -> str:
    """Serialize for a <script> tag; '<' is escaped so text can't close it."""
    return json.dumps(data, ensure_ascii=False, indent=2).replace("<", "\\u003c")


# ── Pages ──────────────────────────────────────────────────────

def share_image_url(article: dict) -> str:
    if article["share_image"]:
        return f"{SITE_URL}/articles/{article['slug']}/share.jpg"
    return DEFAULT_SHARE_IMAGE


def render_page(*, root: str, url: str, title: str, description: str, og_type: str,
                data: dict, content: str, image: str, nav: str | None = None, robots: str = "index, follow") -> str:
    """Fill the shared page template. `nav` is the Articles menu entry, current by default."""
    values = {
        "ROOT": root,
        "URL": url,
        "TITLE": escape(title),
        "DESCRIPTION": escape(description),
        "OG_TYPE": og_type,
        "IMAGE": image,
        "JSON_LD": json_ld(data),
        "CONTENT": content,
        "ARTICLES_NAV": f'<a href="{root}articles/" aria-current="true">Articles</a>' if nav is None else nav,
        "ROBOTS": robots,
    }
    template = PAGE_TEMPLATE.read_text(encoding="utf-8")
    # One pass, so article text that happens to contain {{...}} is left alone.
    return typeset(re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: values[m.group(1)], template))


def render_next(article: dict) -> str:
    """Link to another article at the end of the page."""
    return f'''
<aside class="next panel" aria-label="Read next">{card_picture(article, "../")}<div class="story-text"><span class="tag">Read next</span>
<h2><a href="../{article["slug"]}/">{article["title_html"]}</a></h2><p>{article["description_html"]}</p></div></aside>'''


def render_article_page(article: dict, following: dict | None = None) -> str:
    url = f"{SITE_URL}/articles/{article['slug']}/"
    updated = ""
    if article["updated"] != article["date"]:
        updated = f" · Updated {format_date(article['updated'])}"
    if article["photo"]:
        caption = f'<figcaption>{inline_html(article["photo_caption"])}</figcaption>' if article["photo_caption"] else ""
        art = (f'\n<figure class="article-photo"><img src="{escape(article["photo"])}" '
               f'alt="{escape(article["photo_alt"])}">{caption}</figure>')
    elif article["art"]:
        art = f'\n<div class="article-photo" aria-hidden="true">{article["art"]}</div>'
    else:
        art = ""
    points = ""
    if article["points"]:
        rows = "\n".join(f"<li>{inline_html(p)}</li>" for p in article["points"])
        points = f'<aside class="points" aria-labelledby="key-points"><h2 id="key-points">In short</h2>\n<ul>\n{rows}\n</ul></aside>\n'
    images = ""
    if article["credits"]:
        links = "; ".join(
            f'{inline_html(c["what"])}: <a href="{escape(c["link"])}">{escape(c["by"])}</a>, {escape(c["licence"])}'
            for c in article["credits"]
        )
        images = f"\n<p>Images: {links}.</p>"
    content = f'''<article class="article">
<header class="article-head"><div><a class="back" href="../">All articles</a>{render_tag(article)}
<h1>{article["title_html"]}</h1>
<p class="lead">{article["description_html"]}</p>
<p class="meta">By {AUTHOR}, PhD · {render_meta(article)}{updated}</p></div>{art}</header>
<div class="article-main panel">{points}<div class="article-body">
{article["body"]}
</div>
<footer class="article-foot"><p>{escape(NOTE)}</p>{images}</footer></div>
</article>{render_next(following) if following else ""}'''
    person = {"@type": "Person", "name": AUTHOR, "url": f"{SITE_URL}/"}
    data = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": article["title"],
        "description": article["description"],
        "datePublished": article["date"],
        "dateModified": article["updated"],
        "image": share_image_url(article),
        "mainEntityOfPage": url,
        "author": person,
    }
    return render_page(root="../../", url=url, title=article["title"],
                       description=article["description"], og_type="article",
                       data=data, content=content, image=share_image_url(article))


def render_list_page(articles: list[dict]) -> str:
    url = f"{SITE_URL}/articles/"
    content = f'''<section class="article-index"><h1>Articles</h1>
<p class="intro">{escape(LIST_DESCRIPTION)}</p>
{render_cards(articles, "", "h2")}
</section>'''
    data = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": LIST_TITLE,
        "description": LIST_DESCRIPTION,
        "url": url,
    }
    return render_page(root="../", url=url, title=LIST_TITLE,
                       description=LIST_DESCRIPTION, og_type="website",
                       data=data, content=content, image=DEFAULT_SHARE_IMAGE)


def write_not_found_page(out_dir: Path, has_articles: bool) -> None:
    """GitHub Pages shows 404.html at any wrong address, so its links start from the site's root."""
    content = '''<section class="lost"><p class="tag">Page not found</p>
<h1>Nothing here, <em>which is also a result.</em></h1>
<p class="lead">The page may have moved, or the address may have a typo in it.</p>
<div class="actions"><a class="btn" href="/">Go to the homepage</a><a class="btn ghost" href="/#contact">Contact me</a></div>
</section>'''
    html = render_page(root="/", url=f"{SITE_URL}/404.html", title="Page not found",
                       description="This page does not exist.", og_type="website",
                       data={"@context": "https://schema.org", "@type": "WebPage", "name": "Page not found"},
                       content=content, image=DEFAULT_SHARE_IMAGE, robots="noindex",
                       nav='<a href="/articles/">Articles</a>' if has_articles else "")
    (Path(out_dir) / "404.html").write_text(html, encoding="utf-8")


def write_article_pages(articles: list[dict], out_dir: Path) -> None:
    """Regenerate out_dir/articles/ from scratch, so removed articles go away."""
    pages = {}
    if articles:
        pages["index.html"] = render_list_page(articles)
        others = articles[1:] + articles[:1] if len(articles) > 1 else [None]
        pages.update({f"{a['slug']}/index.html": render_article_page(a, n) for a, n in zip(articles, others)})

    target = Path(out_dir) / "articles"
    if target.exists():
        shutil.rmtree(target)
    for name, html in pages.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
    for a in articles:
        if a["media"]:
            for item in a["media"].iterdir():
                if item.suffix.lower() in PHOTO_TYPES:
                    shutil.copy(item, target / a["slug"] / item.name)
        if a["share_image"]:
            shutil.copy(a["share_image"], target / a["slug"] / "share.jpg")


def build_sitemap(articles: list[dict], home_lastmod: str) -> str:
    entries = [("/", home_lastmod)]
    if articles:
        entries.append(("/articles/", max(a["updated"] for a in articles)))
        entries += [(f"/articles/{a['slug']}/", a["updated"]) for a in articles]
    urls = "\n".join(
        f"  <url>\n    <loc>{SITE_URL}{path}</loc>\n    <lastmod>{lastmod}</lastmod>\n  </url>"
        for path, lastmod in entries
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n</urlset>\n"
    )
