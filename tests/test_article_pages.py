"""Tests for the articles section (article_pages.py)."""

import json
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import article_pages as ap  # noqa: E402
import build  # noqa: E402

VALID = """---
title: Worms & "wellness"
description: What worms tell you.
date: 2026-12-01
tag: Preclinical
---

First paragraph.

## A heading

| A | B |
|---|---|
| 1 | 2 |
"""


def write(folder: Path, name: str, text: str = VALID) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


# ── Loading ────────────────────────────────────────────────────


def test_parses_metadata_and_body(tmp_path: Path) -> None:
    article = ap.parse_article(write(tmp_path, "worm-study.md"))
    assert article["slug"] == "worm-study"
    assert article["title"] == 'Worms & "wellness"'
    assert article["date"] == article["updated"] == "2026-12-01"
    assert article["minutes"] == 1
    assert "<h2" in article["body"] and "<table>" in article["body"]


@pytest.mark.parametrize("field", ["title", "description", "date"])
def test_missing_required_field_is_an_error(tmp_path: Path, field: str) -> None:
    text = re.sub(rf"^{field}:.*\n", "", VALID, flags=re.MULTILINE)
    with pytest.raises(ValueError, match=field):
        ap.parse_article(write(tmp_path, "x.md", text))


def test_bad_date_and_bad_slug_are_errors(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="date"):
        ap.parse_article(write(tmp_path, "x.md", VALID.replace("2026-12-01", "Dec 1")))
    with pytest.raises(ValueError, match="date"):
        ap.parse_article(write(tmp_path, "x.md", VALID.replace("2026-12-01", "20261201")))
    with pytest.raises(ValueError, match="file name"):
        ap.parse_article(write(tmp_path, "Bad Name.md"))


def test_articles_load_newest_first_and_missing_folder_is_empty(tmp_path: Path) -> None:
    write(tmp_path, "old.md", VALID.replace("2026-12-01", "2025-01-01"))
    write(tmp_path, "new.md")
    assert [a["slug"] for a in ap.load_articles([tmp_path])] == ["new", "old"]
    assert ap.load_articles([tmp_path / "nope"]) == []


# ── Pages ──────────────────────────────────────────────────────


def test_article_page_has_escaped_metadata_and_valid_json_ld(tmp_path: Path) -> None:
    write(tmp_path / "src", "worm-study.md")
    ap.write_article_pages(ap.load_articles([tmp_path / "src"]), tmp_path)
    html = (tmp_path / "articles/worm-study/index.html").read_text(encoding="utf-8")
    assert "Worms &amp; &quot;wellness&quot;" in html
    assert f'<link rel="canonical" href="{ap.SITE_URL}/articles/worm-study/">' in html
    assert 'href="../../styles.css"' in html
    assert "{{" not in html
    data = json.loads(re.search(r'ld\+json">(.*?)</script>', html, re.DOTALL).group(1))
    assert data["@type"] == "BlogPosting"
    assert data["headline"] == 'Worms & "wellness"'


def test_list_page_links_to_articles(tmp_path: Path) -> None:
    write(tmp_path / "src", "worm-study.md")
    ap.write_article_pages(ap.load_articles([tmp_path / "src"]), tmp_path)
    html = (tmp_path / "articles/index.html").read_text(encoding="utf-8")
    assert 'href="worm-study/"' in html
    assert 'href="../styles.css"' in html


def test_unpublished_article_pages_are_removed(tmp_path: Path) -> None:
    write(tmp_path / "src", "worm-study.md")
    ap.write_article_pages(ap.load_articles([tmp_path / "src"]), tmp_path)
    ap.write_article_pages([], tmp_path)
    assert not (tmp_path / "articles").exists()


def test_json_ld_cannot_close_its_script_tag() -> None:
    assert "</script>" not in ap.json_ld({"headline": "</script><b>"})


# ── Homepage and sitemap ───────────────────────────────────────


def test_homepage_hides_articles_until_one_is_published(tmp_path: Path) -> None:
    out = tmp_path / "index.html"
    build.build_html(str(out), [])
    html = out.read_text(encoding="utf-8")
    assert 'id="articles"' not in html
    assert 'href="articles/"' not in html
    assert "ARTICLES" not in html


def test_homepage_shows_latest_four_and_a_menu_link(tmp_path: Path) -> None:
    for i in range(1, 6):
        write(tmp_path / "src", f"post-{i}.md", VALID.replace("2026-12-01", f"2026-12-0{i}"))
    out = tmp_path / "index.html"
    build.build_html(str(out), ap.load_articles([tmp_path / "src"]))
    html = out.read_text(encoding="utf-8")
    assert re.findall(r'<h3><a href="articles/(post-\d)/"', html) == ["post-5", "post-4", "post-3", "post-2"]
    assert html.count('<a href="#articles">Articles</a>') == 1
    assert '<a href="articles/">All articles</a>' in html


def test_article_can_stay_off_the_homepage(tmp_path: Path) -> None:
    write(tmp_path / "src", "quiet.md", VALID.replace("tag: Preclinical", "tag: Preclinical\nhomepage: no"))
    write(tmp_path / "src", "loud.md")
    articles = ap.load_articles([tmp_path / "src"])
    out = tmp_path / "index.html"
    build.build_html(str(out), articles)
    html = out.read_text(encoding="utf-8")
    assert "articles/loud/" in html and "articles/quiet/" not in html
    assert "All articles" in html  # the way to reach the other one
    assert 'href="quiet/"' in ap.render_list_page(articles)


def test_homepage_has_no_leftover_markers_or_missing_files(tmp_path: Path) -> None:
    out = tmp_path / "index.html"
    build.build_html(str(out), [])
    html = out.read_text(encoding="utf-8")
    assert not re.search(r"<!--(?!\s)(?!PUBS_)|\{\{", html)
    for path in re.findall(r'(?:src|poster|srcset)="(assets/[^"]+)"', html):
        assert (ap.ROOT / path).exists(), path


def test_sitemap_lists_home_and_articles(tmp_path: Path) -> None:
    write(tmp_path, "worm-study.md")
    xml = ap.build_sitemap(ap.load_articles([tmp_path]), "2026-12-20")
    assert f"<loc>{ap.SITE_URL}/</loc>" in xml and "<lastmod>2026-12-20</lastmod>" in xml
    assert f"<loc>{ap.SITE_URL}/articles/worm-study/</loc>" in xml
    assert "/articles/" not in ap.build_sitemap([], "2026-12-20")


# ── Drafts ─────────────────────────────────────────────────────


@pytest.mark.parametrize("args", [[], ["--no-fetch"]])
def test_public_builds_leave_drafts_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, args: list[str]) -> None:
    write(tmp_path / "live", "public-post.md")
    write(tmp_path / "drafts", "secret-draft.md")
    monkeypatch.setattr(ap, "PUBLISHED_DIR", tmp_path / "live")
    monkeypatch.setattr(ap, "DRAFTS_DIR", tmp_path / "drafts")
    monkeypatch.setattr(build, "SITE_DIR", tmp_path)
    monkeypatch.setattr(build, "fetch_scholar_profile", lambda: None)
    monkeypatch.setattr(build, "fetch_orcid_works", lambda: None)
    monkeypatch.setattr(sys, "argv", ["build.py", *args])
    build.main()
    assert (tmp_path / "articles/public-post/index.html").exists()
    assert not (tmp_path / "articles/secret-draft").exists()
    for name in ("index.html", "sitemap.xml", "articles/index.html"):
        assert "secret-draft" not in (tmp_path / name).read_text(encoding="utf-8")


# ── Presentation ───────────────────────────────────────────────


def test_italics_points_art_and_share_image(tmp_path: Path) -> None:
    text = VALID.replace('title: Worms & "wellness"', "title: What *C. elegans* <shows>").replace(
        "tag: Preclinical\n", "tag: Preclinical\npoints: First *point*.\n    Second point.\n")
    md = write(tmp_path / "src", "worm-study.md", text)
    md.with_suffix(".svg").write_text("<svg></svg>", encoding="utf-8")
    md.with_suffix(".jpg").write_bytes(b"jpg")
    ap.write_article_pages(ap.load_articles([tmp_path / "src"]), tmp_path)
    html = (tmp_path / "articles/worm-study/index.html").read_text(encoding="utf-8")
    assert "<h1>What <em>C. elegans</em> &lt;shows&gt;</h1>" in html
    assert "<title>What C. elegans &lt;shows&gt;" in html
    assert "<li>First <em>point</em>.</li>" in html and "<li>Second point.</li>" in html
    assert "<svg></svg>" in html
    assert f'og:image" content="{ap.SITE_URL}/articles/worm-study/share.jpg"' in html
    assert (tmp_path / "articles/worm-study/share.jpg").read_bytes() == b"jpg"


def test_page_without_extras_uses_default_share_image(tmp_path: Path) -> None:
    write(tmp_path / "src", "worm-study.md")
    ap.write_article_pages(ap.load_articles([tmp_path / "src"]), tmp_path)
    html = (tmp_path / "articles/worm-study/index.html").read_text(encoding="utf-8")
    assert ap.DEFAULT_SHARE_IMAGE in html
    assert "article-photo" not in html and 'class="points"' not in html


def test_each_article_links_to_another_unless_it_is_alone(tmp_path: Path) -> None:
    write(tmp_path / "src", "old.md", VALID.replace("2026-12-01", "2025-01-01"))
    ap.write_article_pages(ap.load_articles([tmp_path / "src"]), tmp_path)
    page = tmp_path / "articles/old/index.html"
    assert "Read next" not in page.read_text(encoding="utf-8")
    write(tmp_path / "src", "new.md")
    ap.write_article_pages(ap.load_articles([tmp_path / "src"]), tmp_path)
    assert 'href="../new/"' in page.read_text(encoding="utf-8")
    assert 'href="../old/"' in (tmp_path / "articles/new/index.html").read_text(encoding="utf-8")


def test_quotes_become_curly_in_text_but_not_in_tags_or_scripts() -> None:
    out = ap.typeset("""<a title="it's">It's "fine" (don't)</a><script>a = 'b'</script><p>&quot;x&#x27;s&quot;</p>""")
    assert out == """<a title="it's">It’s “fine” (don’t)</a><script>a = 'b'</script><p>“x’s”</p>"""


def test_curly_quotes_leave_tags_with_markup_inside_an_attribute_alone() -> None:
    icon = """<link rel="icon" href="data:image/svg+xml,<svg xmlns='x'><text y='2'>Q</text></svg>">"""
    assert ap.typeset(icon + "\n<body class=\"living\">") == icon + "\n<body class=\"living\">"


def test_templates_do_not_name_unpublished_articles() -> None:
    published = {p.stem for p in ap.PUBLISHED_DIR.glob("*.md")}
    for name in ("template.html", "article_template.html"):
        linked = re.findall(r"articles/([a-z0-9-]+)/", (ap.ROOT / name).read_text(encoding="utf-8"))
        assert set(linked) <= published


def test_not_found_page_works_from_any_address(tmp_path: Path) -> None:
    ap.write_not_found_page(tmp_path, False)
    html = (tmp_path / "404.html").read_text(encoding="utf-8")
    assert 'href="/styles.css"' in html and 'src="/article.js"' in html
    assert 'content="noindex"' in html
    assert "articles/" not in html
    ap.write_not_found_page(tmp_path, True)
    assert 'href="/articles/"' in (tmp_path / "404.html").read_text(encoding="utf-8")


def test_photo_credits_are_shown_and_checked(tmp_path: Path) -> None:
    good = "credits: Adult *C. elegans* | Zeynep & Co | CC BY 2.0 | https://example.org/a"
    article = ap.parse_article(write(tmp_path, "a.md", VALID.replace("tag: Preclinical", good)))
    page = ap.render_article_page(article)
    assert 'Images: Adult <em>C. elegans</em>: <a href="https://example.org/a">Zeynep &amp; Co</a>, CC BY 2.0.' in page
    with pytest.raises(ValueError, match="credit"):
        ap.parse_article(write(tmp_path, "b.md", VALID.replace("tag: Preclinical", "credits: A photo by someone")))


# ── Photos and charts ──────────────────────────────────────────

PHOTO_META = "tag: Preclinical\nphoto: hero.jpg\nphoto_alt: A thyme flower\nphoto_caption: Thyme. *Photo:* someone"


def write_with_media(folder: Path) -> Path:
    text = VALID.replace("tag: Preclinical", PHOTO_META) + "\n<!-- chart: dose.svg -->\n"
    write(folder / "worm-study", "dose.svg", "<svg><title>Dose chart</title></svg>")
    write(folder / "worm-study", "notes.txt", "private")
    (folder / "worm-study" / "hero.jpg").write_bytes(b"jpg")
    return write(folder, "worm-study.md", text)


def test_photo_and_chart_appear_on_page_and_card(tmp_path: Path) -> None:
    article = ap.parse_article(write_with_media(tmp_path))
    page = ap.render_article_page(article)
    assert '<img src="hero.jpg" alt="A thyme flower">' in page
    assert "Thyme. <em>Photo:</em> someone" in page
    assert "<title>Dose chart</title>" in page
    assert 'src="articles/worm-study/hero.jpg"' in ap.render_cards([article], "articles/", "h3")


def test_only_photos_are_copied_to_the_site(tmp_path: Path) -> None:
    article = ap.parse_article(write_with_media(tmp_path / "in"))
    ap.write_article_pages([article], tmp_path / "out")
    names = {p.name for p in (tmp_path / "out" / "articles" / "worm-study").iterdir()}
    assert names == {"index.html", "hero.jpg"}


def test_missing_photo_or_chart_is_an_error(tmp_path: Path) -> None:
    text = VALID.replace("tag: Preclinical", "photo: nope.jpg")
    with pytest.raises(ValueError, match="nope.jpg"):
        ap.parse_article(write(tmp_path, "a.md", text))
    with pytest.raises(ValueError, match="gone.svg"):
        ap.parse_article(write(tmp_path, "b.md", VALID + "\n<!-- chart: gone.svg -->\n"))


def test_table_cells_carry_their_column_name():
    body = '<table><thead><tr><th>Stage</th><th>What "you" need</th></tr></thead><tbody><tr><td>One</td><td>Two</td></tr></tbody></table><p>x</p>'
    # Python-Markdown escapes quotes only in attributes, so the label must do it.
    out = ap.label_cells(body)
    assert '<td data-label="Stage">One</td>' in out
    assert '<td data-label="What &quot;you&quot; need">Two</td>' in out
    assert "<th>Stage</th>" in out and out.endswith("<p>x</p>")


def article_with(tmp_path, head="", body="Text.", files=()):
    (tmp_path / "a-post").mkdir()
    for name in files:
        (tmp_path / "a-post" / name).write_bytes(b"x")
    path = tmp_path / "a-post.md"
    path.write_text(f"---\ntitle: T\ndescription: D\ndate: 2027-01-05\n{head}---\n\n{body}\n", encoding="utf-8")
    return path


@pytest.mark.parametrize(("photo", "on_disk"), [
    ("Hero.jpg", "hero.jpg"),  # works on Windows, broken on the live site
    ("hero.gif", "hero.gif"),  # a type that is never copied to the site
    ("../a-post/hero.jpg", "hero.jpg"),
])
def test_photo_that_would_break_online_is_rejected(tmp_path, photo, on_disk):
    with pytest.raises(ValueError, match="photo"):
        ap.parse_article(article_with(tmp_path, f"photo: {photo}\n", files=[on_disk]))


def test_missing_picture_in_the_text_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="plate.jpg"):
        ap.parse_article(article_with(tmp_path, body='<figure><img src="plate.jpg" alt=""></figure>'))


def test_mistyped_chart_name_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Dose_1.svg"):
        ap.parse_article(article_with(tmp_path, body="<!-- chart: Dose_1.svg -->", files=["dose-1.svg"]))
