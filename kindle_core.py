# -*- coding: utf-8 -*-
"""kindle_core — turn plain text into an EPUB and ferry it to a Kindle.

Two halves:
  build_epub(...)  text -> EPUB3 bytes (chapter detection for zh + en)
  send_epub(...)   email the EPUB to a @kindle.com address over SMTP

Pure standard library. Settings persist in ~/.kindle_sender.json.
"""
import io, os, re, json, uuid, html, zipfile, smtplib, ssl
from email.message import EmailMessage
from email.utils import formatdate

SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".kindle_sender.json")

DEFAULT_SETTINGS = {
    "kindle_email": "",
    "smtp_user": "",
    "smtp_pass": "",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 465,
}


def load_settings():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    out = dict(DEFAULT_SETTINGS)
    out.update({k: v for k, v in data.items() if k in DEFAULT_SETTINGS})
    return out


def save_settings(data):
    cur = load_settings()
    cur.update({k: v for k, v in data.items() if k in DEFAULT_SETTINGS})
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False, indent=2)
    return cur


# ---------------------------------------------------------------- chapters --

CH_RE = re.compile(
    r"^\s*("
    r"第\s*[0-9一二三四五六七八九十百千零两〇]+\s*[章回节節卷部集篇话話](?:[ \t　:：·\-—].*)?"
    r"|(?:Chapter|CHAPTER|Chap\.?)\s+[IVXLCDM0-9]+\b.*"
    r"|(?:PART|Part|BOOK|Book)\s+[IVXLC0-9]+\b.*"
    r"|[卷]\s*[一二三四五六七八九十0-9]+(?:[ \t　].*)?"
    r")\s*$",
    re.M,
)

CJK_RE = re.compile(r"[一-鿿]")


def detect_lang(text):
    sample = text[:4000]
    cjk = len(CJK_RE.findall(sample))
    return "zh" if cjk > len(sample) * 0.05 else "en"


def split_chapters(text):
    """Return [(title, body), ...]. Falls back to a single chapter."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    marks = [(m.start(), m.end(), m.group(1).strip()) for m in CH_RE.finditer(text)]
    # keep only plausible heading lines (short-ish)
    marks = [m for m in marks if len(m[2]) <= 80]
    if len(marks) < 2:
        return [(None, text)]
    chapters = []
    intro = text[: marks[0][0]].strip()
    if len(intro) >= 200:
        chapters.append((None, intro))
    for i, (s, e, title) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        body = text[e:end].strip()
        if body or title:
            chapters.append((title, body))
    return chapters or [(None, text)]


# -------------------------------------------------------------------- epub --

XHTML_HEAD = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="%(lang)s">\n'
    "<head><title>%(title)s</title>"
    '<link rel="stylesheet" type="text/css" href="style.css"/></head>\n<body>\n'
)

CSS = """
body{margin:1em;line-height:1.75;font-family:serif}
h1,h2{font-weight:normal;line-height:1.4;margin:1.6em 0 1em}
h1{font-size:1.5em}h2{font-size:1.25em}
p{margin:0 0 .1em;text-indent:2em}
p.noindent{text-indent:0}
"""


def _paras(body, lang):
    """Body text -> xhtml <p> blocks. Blank-line or single-newline paragraphs."""
    body = body.strip()
    if not body:
        return ""
    if "\n\n" in body:
        chunks = [c.strip().replace("\n", " " if lang == "en" else "") for c in body.split("\n\n")]
    else:
        chunks = [c.strip() for c in body.split("\n")]
    out = []
    for c in chunks:
        if c:
            out.append("<p>%s</p>" % html.escape(c))
    return "\n".join(out)


def build_epub(text, title=None, author=None):
    """Return (epub_bytes, meta_dict)."""
    text = (text or "").strip()
    if not text:
        raise ValueError("empty text")
    lang = detect_lang(text)
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if not title:
        title = lines[0][:60] if lines else "Untitled"
    if not author:
        author = "Unknown"
    chapters = split_chapters(text)
    uid = "urn:uuid:" + str(uuid.uuid4())

    buf = io.BytesIO()
    z = zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED)
    z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
    z.writestr(
        "META-INF/container.xml",
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
        "</rootfiles></container>",
    )
    z.writestr("OEBPS/style.css", CSS)

    manifest, spine, navlis = [], [], []
    for i, (ch_title, body) in enumerate(chapters, 1):
        fn = "chap%03d.xhtml" % i
        shown = ch_title or (title if len(chapters) == 1 else "· %d ·" % i)
        page = XHTML_HEAD % {"lang": lang, "title": html.escape(shown)}
        page += "<h2>%s</h2>\n" % html.escape(shown)
        page += _paras(body, lang)
        page += "\n</body></html>"
        z.writestr("OEBPS/" + fn, page)
        manifest.append('<item id="c%d" href="%s" media-type="application/xhtml+xml"/>' % (i, fn))
        spine.append('<itemref idref="c%d"/>' % i)
        navlis.append('<li><a href="%s">%s</a></li>' % (fn, html.escape(shown)))

    nav = XHTML_HEAD % {"lang": lang, "title": "Contents"}
    nav += ('<nav epub:type="toc"><h1>%s</h1><ol>%s</ol></nav>\n</body></html>'
            % ("目录" if lang == "zh" else "Contents", "\n".join(navlis)))
    z.writestr("OEBPS/nav.xhtml", nav)

    opf = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="%(lang)s">\n'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        '<dc:identifier id="uid">%(uid)s</dc:identifier>\n'
        "<dc:title>%(title)s</dc:title>\n<dc:creator>%(author)s</dc:creator>\n"
        "<dc:language>%(lang)s</dc:language>\n"
        '<meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>\n'
        "</metadata>\n<manifest>\n"
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>\n'
        '<item id="css" href="style.css" media-type="text/css"/>\n'
        "%(items)s\n</manifest>\n<spine>\n%(spine)s\n</spine>\n</package>"
    ) % {
        "lang": lang, "uid": uid,
        "title": html.escape(title), "author": html.escape(author),
        "items": "\n".join(manifest), "spine": "\n".join(spine),
    }
    z.writestr("OEBPS/content.opf", opf)
    z.close()

    meta = {"title": title, "author": author, "lang": lang,
            "chapters": len(chapters), "bytes": buf.tell()}
    return buf.getvalue(), meta


def safe_filename(title):
    name = re.sub(r'[\\/:*?"<>|]+', "_", title).strip() or "book"
    return name[:80] + ".epub"


# -------------------------------------------------------------------- send --

def send_epub(epub_bytes, filename, settings, subject=None):
    """Email the EPUB to the configured @kindle.com address. Raises on failure."""
    s = settings
    for k in ("kindle_email", "smtp_user", "smtp_pass"):
        if not s.get(k):
            raise ValueError("missing setting: " + k)
    msg = EmailMessage()
    msg["From"] = s["smtp_user"]
    msg["To"] = s["kindle_email"]
    msg["Subject"] = subject or filename.rsplit(".", 1)[0]
    msg["Date"] = formatdate(localtime=True)
    msg.set_content("Sent by kindle-sender.")
    msg.add_attachment(epub_bytes, maintype="application",
                       subtype="epub+zip", filename=filename)
    ctx = ssl.create_default_context()
    port = int(s.get("smtp_port") or 465)
    host = s.get("smtp_host") or "smtp.gmail.com"
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=30, context=ctx)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        server.starttls(context=ctx)
    try:
        server.login(s["smtp_user"], s["smtp_pass"])
        server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:
            pass
