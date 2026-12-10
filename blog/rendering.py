"""
Rich editorial Markdown + block renderer matching post_detail prose CSS.

Supports standard Markdown, tables, strikethrough, raw HTML tags (<mark>, <kbd>,
<abbr>, <ins>, <del>, <details>, <figure>, etc.), fenced code blocks with
filename headers, and custom `:::block` directives:
  - :::note Title ... :::
  - :::info Title ... :::
  - :::warn Title ... :::
  - :::faq Question ... ::: (or :::faq[open] Question ... :::)
  - :::gallery ... :::
  - :::figure /path/img.png | alt | caption
  - :::video <url_or_mp4> | caption (supports Aparat, YouTube, MP4/WebM)
  - :::dl ... ::: (Term :: Definition)
"""

from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup
from django.utils.text import slugify
from markdown_it import MarkdownIt

_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_CONTAINER_START_RE = re.compile(
    r"^:::(note|info|warn|faq(?:\[open\])?|gallery|dl|figure|video)(?:\s+(.*))?$"
)
_CONTAINER_END_RE = re.compile(r"^:::\s*$")
_MD_IMAGE_RE = re.compile(r'^!\[([^\]]*)\]\(([^\s\)]+)(?:\s+"([^"]*)")?\)$')
_CODE_TITLE_RE = re.compile(r'title=(?:"([^"]+)"|\'([^\']+)\'|(\S+))')


def _build_md() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": True, "linkify": False, "typographer": False})
    md.enable("table")
    md.enable("strikethrough")

    def render_fence(self: Any, tokens: list[Any], idx: int, options: Any, env: Any) -> str:
        token = tokens[idx]
        info = (token.info or "").strip()
        header_label = "code"
        if info:
            title_match = _CODE_TITLE_RE.search(info)
            if title_match:
                header_label = next(g for g in title_match.groups() if g is not None)
            elif ":" in info:
                _, header_label = info.split(":", 1)
                header_label = header_label.strip() or info
            else:
                header_label = info.split()[0]

        escaped_code = html.escape(token.content)
        escaped_label = html.escape(header_label)
        return (
            '<div class="code-block">\n'
            '  <div class="code-block-header">\n'
            '    <div class="code-block-dots" aria-hidden="true">'
            "<span></span><span></span><span></span></div>\n"
            f"    <span>{escaped_label}</span>\n"
            "  </div>\n"
            f"  <pre><code>{escaped_code}</code></pre>\n"
            "</div>\n"
        )

    md.add_render_rule("fence", render_fence)
    return md


_MD = _build_md()


def _render_inner_md(text: str) -> str:
    return _MD.render(text.strip()) if text.strip() else ""


def _parse_pipe_parts(raw: str, expected: int) -> list[str]:
    parts = [part.strip() for part in raw.split("|")]
    while len(parts) < expected:
        parts.append("")
    return parts[:expected]


def _render_figure_html(src: str, alt: str = "", caption: str = "") -> str:
    safe_src = html.escape(src.strip(), quote=True)
    safe_alt = html.escape(alt.strip(), quote=True)
    cap_html = f"<figcaption>{html.escape(caption.strip())}</figcaption>" if caption.strip() else ""
    return (
        '<figure class="prose-figure">\n'
        f'  <img src="{safe_src}" alt="{safe_alt}" width="1200" height="750" '
        'loading="lazy" decoding="async">\n'
        f"  {cap_html}\n"
        "</figure>\n"
    )


def _extract_aparat_id(url: str) -> str | None:
    parsed = urlparse(url)
    if "aparat.com" not in parsed.netloc.lower():
        return None
    parts = [p for p in parsed.path.split("/") if p]
    if "v" in parts:
        idx = parts.index("v")
        if idx + 1 < len(parts):
            return parts[idx + 1]
    if "videohash" in parts:
        idx = parts.index("videohash")
        if idx + 1 < len(parts):
            return parts[idx + 1]
    return None


def _extract_youtube_id(url: str) -> str | None:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "youtu.be" in host:
        vid = parsed.path.strip("/").split("/")[0]
        return vid or None
    if "youtube.com" in host or "youtube-nocookie.com" in host:
        if parsed.path.startswith("/embed/"):
            return parsed.path.split("/embed/")[1].split("/")[0] or None
        qs = parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            return qs["v"][0]
    return None


def _render_video_html(url: str, caption: str = "", poster: str = "") -> str:
    clean_url = url.strip()
    if not clean_url:
        return ""

    aparat_id = _extract_aparat_id(clean_url)
    youtube_id = _extract_youtube_id(clean_url)
    safe_caption = html.escape(caption.strip()) if caption.strip() else ""
    cap_html = f"<figcaption>{safe_caption}</figcaption>" if safe_caption else ""

    if aparat_id:
        embed_url = f"https://www.aparat.com/video/video/embed/videohash/{html.escape(aparat_id, quote=True)}/vt/frame"
        title_attr = html.escape(caption.strip() or "ویدیوی آموزشی آپارات", quote=True)
        inner = (
            '<div class="video-embed">\n'
            f'  <iframe src="{embed_url}" title="{title_attr}" allowfullscreen loading="lazy"></iframe>\n'
            "</div>"
        )
    elif youtube_id:
        embed_url = f"https://www.youtube.com/embed/{html.escape(youtube_id, quote=True)}"
        title_attr = html.escape(caption.strip() or "ویدیوی آموزشی یوتیوب", quote=True)
        inner = (
            '<div class="video-embed">\n'
            f'  <iframe src="{embed_url}" title="{title_attr}" allowfullscreen loading="lazy"></iframe>\n'
            "</div>"
        )
    elif clean_url.startswith("<iframe"):
        inner = f'<div class="video-embed">{clean_url}</div>'
    else:
        safe_url = html.escape(clean_url, quote=True)
        poster_attr = f' poster="{html.escape(poster.strip(), quote=True)}"' if poster.strip() else ""
        ext = clean_url.lower().split("?")[0].rsplit(".", 1)[-1] if "." in clean_url else "mp4"
        mime = {"webm": "video/webm", "ogg": "video/ogg", "ogv": "video/ogg"}.get(ext, "video/mp4")
        inner = (
            f'<video class="video-player" controls preload="metadata"{poster_attr} width="1200" height="675">\n'
            f'  <source src="{safe_url}" type="{mime}">\n'
            "  مرورگر شما از پخش ویدیوی HTML5 پشتیبانی نمی‌کند.\n"
            "</video>"
        )

    return f'<figure class="video-figure">\n  {inner}\n  {cap_html}\n</figure>\n'


def _render_container(kind: str, header: str, body_lines: list[str]) -> str:
    body_text = "\n".join(body_lines).strip()

    if kind in {"note", "info", "warn"}:
        cls = "note-callout"
        if kind == "info":
            cls += " note-callout--info"
        elif kind == "warn":
            cls += " note-callout--warn"
        title_html = f"<strong>{html.escape(header.strip())}</strong>\n" if header.strip() else ""
        inner_html = _render_inner_md(body_text)
        return f'<div class="{cls}">\n{title_html}{inner_html}</div>\n'

    if kind.startswith("faq"):
        is_open = "[open]" in kind
        open_attr = " open" if is_open else ""
        question = html.escape(header.strip() or "پرسش متداول")
        inner_html = _render_inner_md(body_text)
        return (
            f"<details{open_attr}>\n"
            f"  <summary>{question}</summary>\n"
            f'  <div class="details-body">\n{inner_html}  </div>\n'
            "</details>\n"
        )

    if kind == "dl":
        items: list[str] = []
        for line in body_lines:
            stripped = line.strip()
            if not stripped:
                continue
            if "::" in stripped:
                term, desc = stripped.split("::", 1)
                items.append(
                    f"  <dt>{html.escape(term.strip())}</dt>\n"
                    f"  <dd>{html.escape(desc.strip())}</dd>"
                )
        return "<dl>\n" + "\n".join(items) + "\n</dl>\n"

    if kind == "gallery":
        figures: list[str] = []
        for line in body_lines:
            stripped = line.strip()
            if not stripped:
                continue
            m = _MD_IMAGE_RE.match(stripped)
            if m:
                alt, src, cap = m.groups()
                figures.append(_render_figure_html(src, alt or "", cap or alt or ""))
            elif "|" in stripped:
                src, alt, cap = _parse_pipe_parts(stripped, 3)
                figures.append(_render_figure_html(src, alt, cap))
            elif stripped.startswith("<figure"):
                figures.append(stripped)
        return '<div class="media-gallery">\n' + "\n".join(figures) + "</div>\n"

    if kind == "figure":
        raw = header.strip() or body_text
        src, alt, cap = _parse_pipe_parts(raw, 3)
        return _render_figure_html(src, alt, cap)

    if kind == "video":
        raw = header.strip() or body_text
        parts = [p.strip() for p in raw.split("|")]
        url = parts[0] if len(parts) >= 1 else ""
        cap = parts[1] if len(parts) >= 2 else ""
        poster = parts[2] if len(parts) >= 3 else ""
        return _render_video_html(url, cap, poster)

    return _render_inner_md(body_text)


def _preprocess_blocks(source: str) -> str:
    """
    Convert :::directive blocks outside of fenced code blocks into HTML blocks
    while leaving fenced code blocks untouched.
    """
    lines = source.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    in_fence = False
    fence_char = ""
    fence_len = 0

    while i < len(lines):
        line = lines[i]
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and not fence_match.group(2).strip():
                in_fence = False
            out.append(line)
            i += 1
            continue

        if not in_fence:
            start_match = _CONTAINER_START_RE.match(line.strip())
            if start_match:
                kind = start_match.group(1)
                header = (start_match.group(2) or "").strip()

                # Single-line figure/video shorthand: `:::figure url | alt | caption`
                if kind in {"figure", "video"} and header and "|" in header:
                    # Check if closed on next lines or truly single-line
                    if i + 1 >= len(lines) or not _CONTAINER_END_RE.match(lines[i + 1].strip()):
                        has_closing = any(
                            _CONTAINER_END_RE.match(lines[k].strip())
                            for k in range(i + 1, min(i + 8, len(lines)))
                        )
                        if not has_closing:
                            out.append(_render_container(kind, header, []))
                            i += 1
                            continue

                body_lines: list[str] = []
                i += 1
                while i < len(lines):
                    if _CONTAINER_END_RE.match(lines[i].strip()):
                        break
                    body_lines.append(lines[i])
                    i += 1
                out.append(_render_container(kind, header, body_lines))
                i += 1
                continue

        out.append(line)
        i += 1

    return "\n".join(out)


def _postprocess_html(raw_html: str) -> tuple[str, list[dict[str, str]]]:
    """
    Enhance rendered HTML:
      - Demote any accidental <h1> inside prose to <h2> (single-H1 SEO rule)
      - Wrap bare <table> in <div class="table-wrap">
      - Upgrade standalone <p><img ...></p> into <figure class="prose-figure">
      - Convert blockquote attribution lines starting with '— ' into <footer>
      - Add unique IDs to <h2> headings and extract TOC items
      - Ensure lazy loading, CLS dimensions on images, and safe rel on external links
    """
    soup = BeautifulSoup(raw_html, "html.parser")

    # 0. Enforce single H1 per page by demoting prose <h1> to <h2>
    for h1 in soup.find_all("h1"):
        h1.name = "h2"

    # 1. Wrap bare tables in .table-wrap
    for table in list(soup.find_all("table")):
        parent = table.parent
        if not (parent and parent.name == "div" and "table-wrap" in (parent.get("class") or [])):
            wrapper = soup.new_tag("div", attrs={"class": "table-wrap"})
            table.replace_with(wrapper)
            wrapper.append(table)

    # 2. Upgrade standalone paragraph images to .prose-figure
    for p in list(soup.find_all("p")):
        children = [c for c in p.contents if not (isinstance(c, str) and not c.strip())]
        if len(children) == 1 and getattr(children[0], "name", None) == "img":
            img = children[0]
            if not img.get("loading"):
                img["loading"] = "lazy"
            if not img.get("decoding"):
                img["decoding"] = "async"
            if not img.get("width"):
                img["width"] = "1200"
            if not img.get("height"):
                img["height"] = "750"
            caption_text = img.get("title") or img.get("alt") or ""
            figure = soup.new_tag("figure", attrs={"class": "prose-figure"})
            img.extract()
            figure.append(img)
            if caption_text:
                figcap = soup.new_tag("figcaption")
                figcap.string = caption_text
                figure.append(figcap)
            p.replace_with(figure)

    # 3. Ensure all images have lazy decoding and dimensions to prevent CLS
    for img in soup.find_all("img"):
        if not img.get("loading"):
            img["loading"] = "lazy"
        if not img.get("decoding"):
            img["decoding"] = "async"
        if not img.get("width"):
            img["width"] = "1200"
        if not img.get("height"):
            img["height"] = "750"

    # 3b. External links get rel="noopener noreferrer" if missing
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if href.startswith(("http://", "https://")) and not anchor.get("rel"):
            anchor["rel"] = ["noopener", "noreferrer"]

    # 4. Blockquote attribution line starting with "— "
    for bq in soup.find_all("blockquote"):
        if bq.find("footer"):
            continue
        paragraphs = bq.find_all("p", recursive=False)
        if paragraphs:
            last_p = paragraphs[-1]
            text = last_p.get_text().strip()
            if text.startswith("— ") or text.startswith("-- "):
                footer = soup.new_tag("footer")
                footer.string = "— " + text.lstrip("—- ").strip()
                last_p.replace_with(footer)

    # 5. Extract TOC from <h2> and ensure unique IDs
    toc: list[dict[str, str]] = []
    used_ids: set[str] = set()
    for idx, h2 in enumerate(soup.find_all("h2"), start=1):
        heading_text = h2.get_text(" ", strip=True)
        existing_id = (h2.get("id") or "").strip()
        base_id = existing_id or slugify(heading_text, allow_unicode=True) or f"section-{idx}"
        candidate = base_id
        suffix = 2
        while candidate in used_ids:
            candidate = f"{base_id}-{suffix}"
            suffix += 1
        used_ids.add(candidate)
        h2["id"] = candidate
        toc.append({"id": candidate, "text": heading_text})

    return str(soup), toc


def render_article_content(source: str) -> tuple[str, list[dict[str, str]]]:
    """Render article Markdown/Blocks/HTML into sanitized editorial HTML + TOC."""
    if not source or not source.strip():
        return "", []
    preprocessed = _preprocess_blocks(source)
    raw_html = _MD.render(preprocessed)
    return _postprocess_html(raw_html)


def estimate_reading_time(source: str) -> int:
    """Estimate reading time in minutes (~180 words/minute for Persian technical prose)."""
    if not source:
        return 1
    text = re.sub(r"<[^>]+>", " ", source)
    text = re.sub(r"[`#*_:|\[\]\(\)]+", " ", text)
    words = [w for w in text.split() if w.strip()]
    return max(1, round(len(words) / 180))


def count_html_words(rendered_html: str) -> int:
    """Count visible prose words in rendered article HTML for schema.org wordCount."""
    if not rendered_html:
        return 0
    soup = BeautifulSoup(rendered_html, "html.parser")
    text = soup.get_text(" ", strip=True)
    return len([w for w in text.split() if w.strip()])


def extract_faq_items(rendered_html: str) -> list[dict[str, str]]:
    """Extract <details><summary>...</summary><div class='details-body'>...</div></details> for FAQPage JSON-LD."""
    if not rendered_html or "<details" not in rendered_html:
        return []
    soup = BeautifulSoup(rendered_html, "html.parser")
    faqs: list[dict[str, str]] = []
    for details in soup.find_all("details"):
        summary = details.find("summary")
        if not summary:
            continue
        question = summary.get_text(" ", strip=True)
        body_el = details.find(class_="details-body")
        if body_el:
            answer = body_el.get_text(" ", strip=True)
        else:
            parts = [
                el.get_text(" ", strip=True)
                for el in details.contents
                if el is not summary and getattr(el, "name", None) != "summary"
            ]
            answer = " ".join(p for p in parts if p).strip()
        if question and answer:
            faqs.append({"question": question, "answer": answer})
    return faqs
