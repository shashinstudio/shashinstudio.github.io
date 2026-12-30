"""Builds the published site: every page in English plus one real page per language.

    /about/  ->  /about/   /ja/about/   /zh-cn/about/   /ko/about/   /fr/about/   /de/about/   /es/about/

You do not need to touch or run this. Edit the English pages as usual. GitHub runs it after every change to main.
Translations live in translations.json. Text without a translation yet stays in English, so nothing breaks.

    python3 i18n/build.py _site      build the site into the folder _site
    python3 i18n/build.py --check    list the text that has no translation yet
"""
import html
import json
import pathlib
import re
import shutil
import sys
from html.parser import HTMLParser
from urllib.parse import urljoin

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = "https://" + (ROOT / "CNAME").read_text("utf-8").strip()
HOST = SITE.split("//")[1]
DATA = json.loads((HERE / "translations.json").read_text("utf-8"))
LANGS = DATA["languages"]  # code, label, folder ("" is English, at the top of the site), locale
VOID = set("area base br col embed hr img input link meta source track wbr".split())
TEXT_TAGS = {"title", "h1", "h2", "h3", "p", "li", "th", "td", "figcaption"}
TEXT_CLASSES = {"eyebrow", "card-tags", "spec-label", "spec-val"}
ATTRS = ("alt", "title", "aria-label")
META = {"description", "og:title", "og:description", "twitter:title", "twitter:description"}
LINK = re.compile(r"<a(?:\s[^>]*)?>")


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def key(s):  # links can change without losing the translation
    return LINK.sub("<a>", norm(s))


def esc(s):
    return s.replace("&", "&amp;").replace("\u00a0", "&nbsp;").replace("<", "&lt;").replace(">", "&gt;")


class Node:
    def __init__(self, tag, attrs, parent, start, open_end):
        self.tag, self.attrs, self.parent, self.kids = tag, dict(attrs), parent, []
        self.start, self.open_end, self.close = start, open_end, None  # positions in the file

    def classes(self):
        return (self.attrs.get("class") or "").split()

    def parents(self):
        n = self.parent
        while n:
            yield n
            n = n.parent

    def inner(self):  # the element's content as a browser reports it
        out = []
        for k in self.kids:
            if isinstance(k, str):
                out.append(k if self.tag in ("script", "style") else esc(k))
            else:
                attrs = "".join(' %s="%s"' % (a, (v or "").replace("&", "&amp;").replace("\u00a0", "&nbsp;").replace('"', "&quot;"))
                                for a, v in k.attrs.items())
                out.append("<%s%s>" % (k.tag, attrs) + ("" if k.tag in VOID else k.inner() + "</%s>" % k.tag))
        return "".join(out)


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.text, self.all = text, []
        self.lines = [0] + [m.end() for m in re.finditer("\n", text)]
        self.root = self.cur = Node("#", [], None, 0, 0)
        self.feed(text)
        self.close()

    def here(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        at = self.here()
        n = Node(tag, attrs, self.cur, at, at + len(self.get_starttag_text()))
        self.cur.kids.append(n)
        self.all.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        n = self.cur
        while n.parent and n.tag != tag:
            n = n.parent
        if n.parent:
            n.close = self.here()
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.kids.append(data)


def is_text(n):  # the elements whose content is translated as one piece
    if any(p.attrs.get("translate") == "no" for p in [n, *n.parents()]):
        return False  # names, such as the projects in a table
    inside = lambda c: any(c in p.classes() for p in n.parents())
    in_footer = any(p.tag == "footer" for p in n.parents())
    return (n.tag in TEXT_TAGS or bool(TEXT_CLASSES & set(n.classes()))
            or n.tag == "a" and (inside("nav-links") or inside("card-footer") or in_footer)
            or n.tag == "span" and (inside("card-footer") or
                                    n.parent.tag == "footer" and [k for k in n.parent.kids if not isinstance(k, str)][0] is n))


def is_meta(n):
    return n.tag == "meta" and (n.attrs.get("name") or n.attrs.get("property")) in META


def texts(source):  # everything on a page that a reader or a search engine sees
    for n in Page(source).all:
        if is_text(n):
            yield norm(n.inner())
        for a in ATTRS:
            if n.attrs.get(a):
                yield norm(n.attrs[a])
        if is_meta(n):
            yield norm(n.attrs.get("content") or "")


def table(lang):
    return {key(s["en"]): s[lang] for s in DATA["strings"] if s.get(lang)}


def known_keys():
    return {key(s["en"]) for s in DATA["strings"]} | {key(k) for k in DATA["kept_in_english"]}


def plain(strings, value):  # translation of an attribute, which may be stored as text or as HTML
    v = norm(value or "")
    hit = strings.get(key(v))
    return hit if hit else html.unescape(strings[key(esc(v))]) if key(esc(v)) in strings else None


def untranslated(pages):
    have, need = known_keys(), {}
    for name, source in pages.items():
        for t in texts(source):
            if re.search(r"[^\W\d_]", html.unescape(re.sub(r"<[^>]*>", "", t))) and key(t) not in have and key(esc(t)) not in have:
                need.setdefault(t, name)
    return need


def apply(text, edits):
    out, at = [], 0
    for start, end, new in sorted(edits, key=lambda e: (e[0], e[1])):
        if start < at:
            raise ValueError("two changes overlap")
        out += [text[at:start], new]
        at = end
    return "".join(out + [text[at:]])


def set_attrs(tag, values):  # change or add attributes in the source of one start tag
    for name, value in values.items():
        new = '%s="%s"' % (name, value.replace("&", "&amp;").replace('"', "&quot;"))
        tag, n = re.subn(r"""(?<=\s)%s\s*=\s*("[^"]*"|'[^']*'|[^\s"'>]+)""" % re.escape(name), lambda m: new, tag, count=1, flags=re.I)
        if not n:
            tag = re.sub(r"\s*/?>$", lambda m: " " + new + m.group(), tag)
    return tag


def translate(source, strings):
    page, edits, done = Page(source), [], []
    for n in page.all:
        if any(a <= n.start < b for a, b in done):
            continue  # inside a piece that is already translated
        changed = {a: plain(strings, n.attrs[a]) for a in ATTRS if n.attrs.get(a)}
        if is_meta(n):
            changed["content"] = plain(strings, n.attrs.get("content"))
        changed = {a: v for a, v in changed.items() if v}
        if changed:
            edits.append((n.start, n.open_end, set_attrs(source[n.start:n.open_end], changed)))
        if is_text(n) and n.close is not None:
            new = strings.get(key(n.inner()))
            if new:
                old = source[n.open_end:n.close]
                own = iter(LINK.findall(old))  # keep the page's own links
                new = LINK.sub(lambda m: next(own, m.group()), new)
                body = old.strip()
                edits.append((n.open_end, n.close, old.replace(body, new, 1) if body else new))
                done.append((n.open_end, n.close))
    return apply(source, edits)


def url_of(name):  # about/index.html -> /about/
    return "/" + (name[:-len("index.html")] if name.split("/")[-1] == "index.html" else name)


def finish(source, lang, name, urls):  # links, page address, links between languages, menu
    here, prefix = url_of(name), "/" + lang["folder"] if lang["folder"] else ""
    page, edits = Page(source), []
    first = {}
    for n in page.all:
        first.setdefault(n.tag, n)
    address = lambda l: SITE + ("/" + l["folder"] if l["folder"] else "") + here

    def link(value, is_a):
        v = value.strip()
        if not v or v.startswith("#"):
            return value
        if not re.match(r"[a-z][a-z0-9+.-]*:|//", v, re.I):
            v = urljoin(here, v)
        path = v[len(SITE):] or "/" if is_a and re.match(re.escape(SITE) + r"(?=[/?#]|$)", v) else v
        m = re.match(r"([^?#]*)(.*)", path, re.S)
        for p in (m[1], m[1] + "/"):
            if is_a and p in urls:
                return prefix + p + m[2]
        return v

    social = False
    canonical = og_url = False
    for n in page.all:
        tag, change = source[n.start:n.open_end], {}
        if n.tag == "html":
            change["lang"] = lang["code"]
        elif n.tag == "link" and (n.attrs.get("rel") or "").lower() == "canonical":
            change["href"], canonical = address(lang), True
        elif n.tag == "link" and n.attrs.get("hreflang"):
            edits.append((n.start, n.open_end, ""))
            continue
        elif n.tag == "meta" and (n.attrs.get("property") or "").startswith("og:"):
            social = True
            if n.attrs["property"] == "og:url":
                change["content"], og_url = address(lang), True
        elif prefix:
            for a in ("href", "src", "poster"):
                if n.attrs.get(a) and link(n.attrs[a], n.tag == "a") != n.attrs[a]:
                    change[a] = link(n.attrs[a], n.tag == "a")
        if change:
            edits.append((n.start, n.open_end, set_attrs(tag, change)))
        if prefix and n.tag == "script" and "pannellum" in (n.attrs.get("src") or "") and n.close is not None:
            t = table(lang["code"])
            words = {"loadButtonLabel": t.get("Click to<br>Load<br>Panorama"), "loadingLabel": t.get("Loading...")}
            edits.append((n.close + len("</script>"),) * 2 + (
                "\n  <script>(function (view) { pannellum.viewer = function (id, set) { set.strings = Object.assign(%s, set.strings);"
                " return view(id, set); }; })(pannellum.viewer);</script>" % json.dumps({k: v for k, v in words.items() if v}, ensure_ascii=False),))

    head = [] if canonical else ['<link rel="canonical" href="%s" />' % address(lang)]
    head += ['<link rel="alternate" hreflang="%s" href="%s" />' % (l["code"], address(l)) for l in LANGS]
    head += ['<link rel="alternate" hreflang="x-default" href="%s" />' % address(LANGS[0])]
    if social:
        head += [] if og_url else ['<meta property="og:url" content="%s" />' % address(lang)]
        head += ['<meta property="og:locale" content="%s" />' % lang["locale"]]
    head += ['<link rel="stylesheet" href="/assets/languages.css" />']
    end = first["head"].close
    edits.append((end, end, "".join("  " + h + "\n" for h in head)))

    items = "".join('<a href="%s" lang="%s" hreflang="%s"%s>%s</a>' % (
        address(l)[len(SITE):], l["code"], l["code"], ' aria-current="true"' if l is lang else "", l["label"]) for l in LANGS)
    menu = '<details class="languages"><summary aria-label="Language: %s">%s</summary><div>%s</div></details>' % (lang["label"], lang["label"], items)
    spot = next((n for n in page.all if "nav-links" in n.classes() and n.close is not None), first.get("nav"))
    at = spot.close if spot and spot.close is not None else first["body"].open_end
    edits.append((at, at, menu))
    return apply(source, edits)


def site_files():
    for p in sorted(ROOT.rglob("*")):
        parts = p.relative_to(ROOT).parts
        if p.is_file() and parts[0] not in ("i18n", "_site") and not any(x.startswith((".", "_")) for x in parts if x != ".well-known"):
            yield p, "/".join(parts)


def load_pages():  # whole pages only; a 404 page has no address of its own
    pages = {}
    for p, name in site_files():
        if name.endswith(".html") and name != "404.html":
            source = p.read_bytes().decode("utf-8", "replace")
            if re.search(r"</head>", source, re.I) and re.search(r"<body", source, re.I):
                pages[name] = source
    return pages


def write(out, name, text):
    f = out / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(text.encode("utf-8"))


def build(out):
    pages = load_pages()
    urls = {url_of(n) for n in pages}
    if out.exists():
        shutil.rmtree(out)
    for p, name in site_files():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, out / name)
    shutil.copyfile(HERE / "languages.css", out / "assets" / "languages.css")
    listed = []
    for name, source in pages.items():
        try:
            versions = [(l["folder"], finish(translate(source, table(l["code"])) if l["folder"] else source, l, name, urls)) for l in LANGS]
        except Exception as e:  # the page is published exactly as written, in English only
            print("::warning file=%s::No translated pages for this page: %r" % (name, e))
            continue
        for folder, text in versions:
            write(out, (folder + "/" if folder else "") + name, text)
        if not re.search(r"""<meta[^>]+name=["']robots["'][^>]+noindex""", source, re.I):
            listed.append(url_of(name))
    rows = []
    for u in sorted(listed):
        each = [(l["code"], SITE + ("/" + l["folder"] if l["folder"] else "") + u) for l in LANGS]
        alt = "".join('\n    <xhtml:link rel="alternate" hreflang="%s" href="%s"/>' % x for x in each + [("x-default", each[0][1])])
        rows += ["  <url>\n    <loc>%s</loc>%s\n  </url>\n" % (address, alt) for _, address in each]
    write(out, "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
          'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "".join(rows) + "</urlset>\n")
    need = untranslated(pages)
    print("%d pages in %d languages. Pieces of text still in English on the translated pages: %d" % (len(listed), len(LANGS), len(need)))
    for t, name in need.items():
        print("  %s: %s" % (name, t[:140]))


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        print(json.dumps(untranslated(load_pages()), ensure_ascii=False, indent=1))
    elif len(sys.argv) == 2:
        build(pathlib.Path(sys.argv[1]).resolve())
    else:
        sys.exit(__doc__)
