"""Prepare a deduplicated, section-addressable posting document from HTML and structured
metadata. Size checks and content hashing support model extraction with references
back to original evidence."""

import html
import json
from dataclasses import dataclass
from hashlib import sha256

import extruct  # type: ignore[import-untyped]
from selectolax.lexbor import LexborHTMLParser as HTMLParser

from app.core.errors import AppError


@dataclass(frozen=True)
class PostingSection:
    """Give original text a stable local evidence address and content kind."""

    id: str
    kind: str
    text: str


@dataclass(frozen=True)
class PostingDocument:
    """Keep the requested URL, original sections, and the hash used to cache identical input
    together.
    """

    url: str
    sections: tuple[PostingSection, ...]
    content_hash: str

    def model_input(self) -> str:
        """Serialize evidence-addressable source data without model instructions or
        executable HTML.
        """
        return json.dumps(
            {
                "requested_url": self.url,
                "sections": [
                    {"id": s.id, "kind": s.kind, "text": s.text} for s in self.sections
                ],
            },
            ensure_ascii=False,
        )


def prepare_posting_document(
    url: str, payload: str, max_characters: int
) -> PostingDocument:
    """Preserve structured/visible job evidence, deduplicate sections, then reject
    oversized input.

    Fail rather than silently truncating source sections: dropping evidence can hide
    qualifications or change compensation scope.
    """
    parser = HTMLParser(payload)
    sections: list[PostingSection] = []
    seen: set[str] = set()

    def add(kind: str, value: str) -> None:
        text = " ".join(value.split())
        if kind == "employer_identity":
            if text and not any(
                section.kind == kind and section.text == text for section in sections
            ):
                sections.append(PostingSection(f"s{len(sections) + 1}", kind, text))
            return
        if text and text not in seen:
            seen.add(text)
            sections.append(PostingSection(f"s{len(sections) + 1}", kind, text))

    # These are literal employer labels, not inferred from description keywords.
    # Keep them separately so a model's mistaken citation cannot discard a
    # directly stated company name. Interpretation still belongs to the model.
    for node in parser.css(
        '.topcard__org-name-link, .company-name, [data-testid="inlineHeader-companyName"]'
    ):
        add("employer_identity", node.text(separator=" ", strip=True))

    # Preserve non-visible structured attributes too. Parsing metadata is still
    # deterministic; interpretation belongs to the model, not CSS keyword rules.
    for syntax in ("microdata", "rdfa", "opengraph"):
        try:
            metadata = extruct.extract(
                payload, base_url=url, syntaxes=[syntax], uniform=True
            ).get(syntax)
            if syntax == "rdfa" and isinstance(metadata, list):
                # Extruct includes accessibility roles as RDFa, with random
                # blank-node IDs. They are navigation, not posting evidence.
                cleaned = []
                for record in metadata:
                    if not isinstance(record, dict):
                        continue
                    record = {
                        key: value
                        for key, value in record.items()
                        if key != "http://www.w3.org/1999/xhtml/vocab#role"
                    }
                    if any(key != "@id" for key in record):
                        cleaned.append(record)
                metadata = cleaned
            if metadata:
                add(f"{syntax}_metadata", json.dumps(metadata, ensure_ascii=False))
        except Exception:
            # A malformed syntax must not discard usable HTML or other metadata.
            continue

    # JSON-LD is data. Keep its original identity and section relationships.
    for script in parser.css('script[type="application/ld+json"]'):
        try:
            value = json.loads(script.text())
        except (ValueError, RecursionError):
            continue

        def structured(item: object) -> None:
            if isinstance(item, list):
                for child in item:
                    structured(child)
            elif isinstance(item, dict):
                types = item.get("@type", [])
                if (
                    types == "JobPosting"
                    or isinstance(types, list)
                    and "JobPosting" in types
                ):
                    metadata = {k: v for k, v in item.items() if k != "description"}
                    add(
                        "job_posting_metadata", json.dumps(metadata, ensure_ascii=False)
                    )
                    organization = item.get("hiringOrganization")
                    if isinstance(organization, dict) and isinstance(
                        organization.get("name"), str
                    ):
                        add("employer_identity", organization["name"])
                    elif isinstance(organization, str):
                        add("employer_identity", organization)
                    description = item.get("description")
                    if isinstance(description, str):
                        for kind, text in collect(
                            HTMLParser(html.unescape(description))
                        ):
                            add(kind, text)
                else:
                    for child in item.values():
                        structured(child)

        structured(value)

    for kind, text in collect(parser):
        add(kind, text)
    document = PostingDocument(url, tuple(sections), "")
    content = document.model_input()
    if len(content) > max_characters:
        raise AppError(
            413,
            "job_posting_ai_input_too_large",
            "This posting is too long to analyze completely. Use the direct employer URL or fill the form manually.",
        )
    if not sections:
        raise AppError(
            422,
            "job_posting_not_identifiable",
            "This page has no readable job details. Use a direct posting URL or fill the form manually.",
        )
    return PostingDocument(url, tuple(sections), sha256(content.encode()).hexdigest())


def collect(parser: HTMLParser) -> list[tuple[str, str]]:
    """Walk text nodes into block-owned sections after removing non-posting interface
    noise.

    Inline spans and line breaks can contain real salary/qualification evidence, so
    selecting only paragraph/list tags loses information.
    """
    for node in parser.css(
        'script, style, nav, footer, [class*="recommended"], [class*="related-jobs"], input, select, textarea, button'
    ):
        node.decompose()
    values: list[tuple[str, str]] = []
    if parser.root is None:
        return values
    blocks = {
        "title",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "p",
        "li",
        "dt",
        "dd",
        "div",
        "section",
        "article",
        "label",
        "body",
    }
    owner_id: int | None = None
    kind = "text"
    parts: list[str] = []

    def flush() -> None:
        if parts:
            values.append(
                ("screening_question" if kind == "label" else kind, " ".join(parts))
            )
            parts.clear()

    # Walk text nodes rather than selecting only p/li: real employers also put
    # salary and qualifications in divs, spans, and line breaks. Never execute HTML.
    for node in parser.root.traverse(include_text=True, skip_empty=True):
        if node.tag == "br":
            flush()
        if not node.is_text_node:
            continue
        value = node.text(strip=True)
        if not value:
            continue
        owner = node.parent
        while owner is not None and owner.tag not in blocks:
            owner = owner.parent
        current_id = owner.mem_id if owner else None
        if current_id != owner_id:
            flush()
            owner_id = current_id
            kind = str(owner.tag) if owner else "text"
        parts.append(value)
    flush()
    return values
