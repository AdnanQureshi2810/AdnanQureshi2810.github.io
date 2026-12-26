# Publishing articles

1. Write a Markdown file in `_drafts/` (private, never committed). The file name becomes the
   address: `my-topic.md` → `/articles/my-topic/`.
2. Start the file with:

       ---
       title: The headline
       description: One or two sentences, used in search results and on cards.
       date: 2026-12-31
       tag: Preclinical
       ---

   Optional: `points:` adds a Key points box. Put one point per line, with every line after the
   first indented four spaces. Use `*C. elegans*` for italics in any of these fields.

   Photos and charts go in a folder with the same name as the article (`_drafts/my-topic/`):

   - Main photo: `photo: name.jpg`, plus `photo_alt:` (what it shows) and `photo_caption:`.
   - Photo in the text: `![Description](name.jpg)`
   - Chart in the text: `<!-- chart: name.svg -->`
   - `credits:` lists photo sources, one per line, with later lines indented four spaces:
     `What it shows | Who made it | Licence | https://link`

   The build stops with a message if a file is missing or a credit is incomplete.

   Other optional lines: `homepage: no` keeps the article off the homepage (it stays on the
   Articles page). `goes_with: thyme-study` adds a link to it beside the thyme study.
   `my-topic.jpg` (1200×630), next to the article, is the image shown when the link is shared.

   `tag` is optional. Add `updated: 2027-02-01` after a significant revision.
   Use `##` for headings; the title is the page's only top-level heading.
3. Preview: `python build.py --preview`, then
   `python -m http.server 8000 --directory _preview` and open http://localhost:8000.
4. Publish: run `git pull` first (a weekly job also commits to this repo), move the file and
   its folder to `content/articles/`, run `python build.py --no-fetch`, check `git status`, then commit and push.

First time only: `pip install -r requirements.txt`.

To unpublish, move the file and its folder back to `_drafts/` and rebuild. It stays in the public git history.
