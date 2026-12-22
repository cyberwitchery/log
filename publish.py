import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request

from email import utils
from datetime import date, datetime, time, timezone

import pystache
import pypandoc
import yaml


BASE_URL = "https://cyberwitchery.com/log"

# indexnow tells bing, yandex and the other participating engines which pages
# changed. the key file lives at the site root, deployed with the web repo.
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"
INDEXNOW_KEY = "80d6f4e59af064a81bf88bcd96f903fb"
INDEXNOW_STATE = ".indexnow.json"
SITE_NAME = "cyberwitchery lab"
# the organization node the main site declares; the same @id makes the log's
# publisher and the site's organization one entity.
ORG = {
    "@type": "Organization",
    "@id": "https://cyberwitchery.com/#org",
    "name": "cyberwitchery",
    "url": "https://cyberwitchery.com/",
}
BLOG_ID = f"{BASE_URL}/#blog"
OG_IMAGE = "https://cyberwitchery.com/og.png"
# a post tagged with a product links to that product's page.
PRODUCT_PAGES = {"alembic": "/alembic"}
AUTHOR_URLS = {
    "veit heller": "https://veitheller.de",
    "erik svedäng": "https://eriksvedang.com",
}
INDEX_DESCRIPTION = (
    "the cyberwitchery lab log: notes on network automation, security "
    "tooling, and the projects we ship, including alembic."
)


def text_from_html(s):
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def truncate(s, limit=160):
    if len(s) <= limit:
        return s
    return s[:limit].rsplit(" ", 1)[0].rstrip() + "…"


def summary_prose(summary_html):
    # a summary may close with a line of code after a <br/> (an install
    # command, an advisory id). the prose before it is the description.
    return text_from_html(re.split(r"<br\s*/?>", summary_html, maxsplit=1)[0])


def author_entities(author):
    # "a, b" in the frontmatter is two people.
    people = []
    for name in (n.strip() for n in author.split(",")):
        if not name:
            continue
        person = {"@type": "Person", "name": name}
        url = AUTHOR_URLS.get(name.lower())
        if url:
            person["url"] = url
        people.append(person)
    return people[0] if len(people) == 1 else people


def json_ld_script(data):
    # ensure_ascii=False keeps utf-8; escape "<" so a value can't break out
    # of the surrounding <script> element
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def upload_files():
    from webdav3.client import Client
    from webdav3.exceptions import ConnectionException, NoConnection, WebDavException

    from config import opts, remote_root

    c = Client(opts)
    failed = []
    for root_dir, _dirs, files in os.walk("out"):
        rel_dir = os.path.relpath(root_dir, "out")
        if rel_dir != ".":
            remote_dir = f"{remote_root}/{rel_dir}"
            try:
                if not c.check(remote_dir):
                    c.mkdir(remote_dir)
            except (ConnectionException, NoConnection) as e:
                print(
                    f"ERROR: connection lost creating {rel_dir}: {e}", file=sys.stderr
                )
                sys.exit(1)
            except WebDavException as e:
                print(
                    f"ERROR: failed to create remote dir {rel_dir}: {e}",
                    file=sys.stderr,
                )
                failed.append(rel_dir)
                continue
        for filename in files:
            rel_path = os.path.normpath(os.path.join(rel_dir, filename))
            local_path = os.path.join(root_dir, filename)
            remote_path = f"{remote_root}/{rel_path}"
            try:
                c.upload_sync(remote_path=remote_path, local_path=local_path)
            except (ConnectionException, NoConnection) as e:
                print(
                    f"ERROR: connection lost uploading {rel_path}: {e}", file=sys.stderr
                )
                sys.exit(1)
            except WebDavException as e:
                print(f"ERROR: failed to upload {rel_path}: {e}", file=sys.stderr)
                failed.append(rel_path)
    if failed:
        print(
            f"ERROR: {len(failed)} file(s) failed to upload: {', '.join(failed)}",
            file=sys.stderr,
        )
        sys.exit(1)


def published_pages():
    """every page in out/ by its public url, with a hash of what was uploaded."""
    pages = {}
    for name in sorted(os.listdir("out")):
        if not name.endswith((".html", ".md")):
            continue
        with open(os.path.join("out", name), "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        url = f"{BASE_URL}/" if name == "index.html" else f"{BASE_URL}/{name}"
        pages[url] = digest
    return pages


def notify_indexnow(pages):
    """submit the pages that changed since the last accepted submission."""
    try:
        with open(INDEXNOW_STATE, encoding="utf-8") as f:
            previous = json.load(f)
    except FileNotFoundError:
        previous = {}
    changed = [url for url, digest in pages.items() if previous.get(url) != digest]
    if not changed:
        print("indexnow: no changed pages")
        return

    body = json.dumps(
        {
            "host": "cyberwitchery.com",
            "key": INDEXNOW_KEY,
            "keyLocation": f"https://cyberwitchery.com/{INDEXNOW_KEY}.txt",
            "urlList": changed,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        INDEXNOW_ENDPOINT,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status = resp.status
    except urllib.error.HTTPError as e:
        status = e.code
    except urllib.error.URLError as e:
        print(f"WARNING: indexnow not reached: {e.reason}", file=sys.stderr)
        return

    # 200 is accepted; 202 is accepted while the key file is still being checked
    if status not in (200, 202):
        print(
            f"WARNING: indexnow refused the submission: HTTP {status}", file=sys.stderr
        )
        return
    with open(INDEXNOW_STATE, "w", encoding="utf-8") as f:
        json.dump(pages, f, indent=2, sort_keys=True)
    print(f"indexnow: submitted {len(changed)} page(s), HTTP {status}")


def from_path(f):
    return os.path.basename(f)[:-3]


def out_file(f):
    return "{}.html".format(from_path(f))


FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def split_frontmatter(md):
    m = FM_RE.match(md)
    if not m:
        return {}, md
    meta_raw = m.group(1)
    meta = yaml.safe_load(meta_raw) or {}
    body = md[m.end() :]
    return meta, body


def render_sitemap(tpl, posts):
    with open("out/sitemap.xml", "w+", encoding="utf-8") as f:
        f.write(
            pystache.render(
                tpl,
                {
                    "today": date.today().isoformat(),
                    "posts": posts,
                },
            )
        )


def render_feed(tpl, posts):
    with open("out/feed.rss", "w+", encoding="utf-8") as f:
        f.write(
            pystache.render(
                tpl,
                {
                    "date": utils.format_datetime(datetime.now(timezone.utc)),
                    "posts": posts,
                },
            )
        )


def render_post(tpl, args):
    with open(f"out/{args['out_file']}", "w+", encoding="utf-8") as f:
        f.write(pystache.render(tpl, args))


def render_post_markdown(args):
    # the post's own markdown source, with the frontmatter folded into a plain
    # header so the file reads on its own.
    header = f"# {args['title']}\n\n{args['date_iso']} · {args['author']} · {args['canonical']}\n\n"
    with open(f"out/{args['md_file']}", "w+", encoding="utf-8") as f:
        f.write(header + args["markdown"].lstrip("\n"))


def render_index_markdown(posts):
    # the index as markdown: every post with its date, a link to its markdown
    # file, its author, and its summary.
    lines = [f"# {SITE_NAME} log", "", f"{INDEX_DESCRIPTION} {BASE_URL}/", ""]
    for p in posts:
        line = f"- {p['date_iso']}: [{p['title']}]({BASE_URL}/{p['md_file']}), {p['author']}"
        if p["description_text"]:
            line += f": {p['description_text']}"
        lines.append(line)
    with open("out/index.md", "w+", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def render_index(tpl, posts, alltags):
    blog_posts = [
        {
            "@type": "BlogPosting",
            "headline": p.get("title", ""),
            "url": p["canonical"],
            "datePublished": p["date_iso"],
            "author": p["author_entity"],
        }
        for p in posts
    ]
    json_ld = json_ld_script(
        {
            "@context": "https://schema.org",
            "@type": "Blog",
            "@id": BLOG_ID,
            "name": f"{SITE_NAME} log",
            "url": f"{BASE_URL}/",
            "description": INDEX_DESCRIPTION,
            "inLanguage": "en",
            "publisher": ORG,
            "blogPost": blog_posts,
        }
    )
    ctx = {
        "posts": posts,
        "alltags": alltags,
        "index_description": INDEX_DESCRIPTION,
        "og_image": OG_IMAGE,
        "json_ld": json_ld,
    }
    with open("out/index.html", "w+", encoding="utf-8") as f:
        f.write(pystache.render(tpl, ctx))


def get_post(target):
    with open(f"posts/{target}", encoding="utf-8") as f:
        contents = f.read()

    try:
        args, content = split_frontmatter(contents)
    except yaml.YAMLError as e:
        print(
            f"WARNING: skipping {target}: frontmatter YAML parse error: {e}",
            file=sys.stderr,
        )
        return None

    missing_fields = [
        field for field in ("title", "date", "author") if not args.get(field)
    ]
    if missing_fields:
        print(
            f"WARNING: skipping {target}: missing required frontmatter field(s): "
            f"{', '.join(missing_fields)}",
            file=sys.stderr,
        )
        return None

    if not isinstance(args["author"], str):
        print(
            f"WARNING: skipping {target}: 'author' must be a string",
            file=sys.stderr,
        )
        return None

    if isinstance(args["date"], str):
        try:
            args["date"] = date.fromisoformat(args["date"])
        except ValueError:
            print(
                f"WARNING: skipping {target}: invalid date format: {args['date']}",
                file=sys.stderr,
            )
            return None

    slug = args.get("slug", from_path(target))
    args["filename"] = target
    args["out_file"] = f"{slug}.html"
    args["md_file"] = f"{slug}.md"
    args["markdown"] = content
    args["date_iso"] = args["date"].strftime("%Y-%m-%d")
    args["date_and_time"] = utils.format_datetime(
        datetime.combine(args["date"], time(tzinfo=timezone.utc))
    )
    args["summary"] = pypandoc.convert_text(
        args.get("summary", ""), "html", format="md"
    )
    args["content"] = pypandoc.convert_text(content, "html", format="md")

    raw_tags = args.get("tags", [])
    args["data_tags"] = ",".join(raw_tags)
    if raw_tags:
        args["has_tags"] = True
        args["tags"] = [{"name": t} for t in raw_tags]
    product_links = [
        {"label": t, "url": PRODUCT_PAGES[t]} for t in raw_tags if t in PRODUCT_PAGES
    ]
    if product_links:
        args["links"] = product_links + (args.get("links") or [])
        args["links?"] = True

    canonical = f"{BASE_URL}/{slug}.html"
    args["canonical"] = canonical
    args["og_image"] = OG_IMAGE
    args["author_entity"] = author_entities(args["author"])
    # description is what search results and link previews show. the summary
    # stays the visible lede, and stands in when there is no description.
    description = (args.get("description") or "").strip()
    if not description:
        description = summary_prose(args["summary"])
    args["description_text"] = description
    args["meta_description"] = truncate(description)
    args["json_ld"] = json_ld_script(
        {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": args.get("title", ""),
            "description": args["meta_description"],
            "image": OG_IMAGE,
            "inLanguage": "en",
            "url": canonical,
            "mainEntityOfPage": canonical,
            "isPartOf": {"@id": BLOG_ID},
            "datePublished": args["date_iso"],
            "dateModified": args["date_iso"],
            "author": args["author_entity"],
            "publisher": ORG,
            "keywords": ", ".join(raw_tags),
        }
    )

    return args


def build_alltags(posts):
    counts = {}
    for post in posts:
        for tag in post.get("tags", []):
            name = tag["name"]
            counts[name] = counts.get(name, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"name": name} for name, _ in ordered]


def copy_assets():
    if os.path.isdir("assets"):
        shutil.copytree("assets", "out/assets", dirs_exist_ok=True)


def get_posts():
    today = date.today()
    posts = [get_post(f) for f in os.listdir("posts") if f.endswith(".md")]
    posts = [p for p in posts if p is not None and p["date"] <= today]
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts


TEMPLATES = [
    "templates/index_layout.html",
    "templates/layout.html",
    "templates/feed_tpl.rss",
    "templates/sitemap_tpl.xml",
]


def main(dry_run=False):
    missing = [t for t in TEMPLATES if not os.path.isfile(t)]
    if missing:
        print(f"ERROR: missing template file(s): {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)

    os.makedirs("out", exist_ok=True)
    posts = get_posts()

    copy_assets()

    with open("templates/index_layout.html", encoding="utf-8") as f:
        tpl = f.read()

    render_index(tpl, posts, build_alltags(posts))
    render_index_markdown(posts)

    with open("templates/layout.html", encoding="utf-8") as f:
        tpl = f.read()

    for i, post in enumerate(posts):
        neighbours = {
            "newer": posts[i - 1] if i > 0 else None,
            "older": posts[i + 1] if i + 1 < len(posts) else None,
        }
        for key, other in neighbours.items():
            if other:
                neighbours[key] = {
                    "title": other["title"],
                    "out_file": other["out_file"],
                }
        render_post(tpl, dict(post, **neighbours))
        render_post_markdown(post)

    with open("templates/feed_tpl.rss", encoding="utf-8") as f:
        tpl = f.read()

    render_feed(tpl, posts)

    with open("templates/sitemap_tpl.xml", encoding="utf-8") as f:
        tpl = f.read()

    render_sitemap(tpl, posts)

    if dry_run:
        file_count = sum(len(files) for _, _, files in os.walk("out"))
        print(f"dry run: wrote {file_count} file(s) to out/, skipping upload")
        return

    upload_files()
    notify_indexnow(published_pages())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="build and upload the cyberwitchery log"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="build all files into out/ but do not upload",
    )
    args = parser.parse_args()
    main(dry_run=args.dry_run)
