from aggregation.merge_engine import MergedSection

_CODE_MARKERS = ("def ", "class ", "import ", "return ", "if ", "for ", "SELECT ", "function ", "const ", "#!/")


def _looks_like_code(text: str) -> bool:
    """ponytail: naive first-lines keyword sniff, not a real language
    detector — good enough to fence obvious code snippets, false negatives
    just fall back to plain text (never wrong, just less pretty)."""
    if text.startswith("```"):
        return False
    lines = [line.strip() for line in text.splitlines()[:3] if line.strip()]
    return any(line.startswith(_CODE_MARKERS) for line in lines)


def _format_body(body: str) -> str:
    body = body.strip()
    if _looks_like_code(body):
        return f"```\n{body}\n```"
    return body


def build_response(sections: list[MergedSection]) -> str:
    """Structured markdown, not a string join: one heading per surviving
    task (dependency-ordered), code-fenced where it looks like code,
    conflict notes surfaced as blockquotes."""
    if not sections:
        return ""

    blocks: list[str] = []
    for section in sections:
        blocks.append(f"## {section.heading}")
        if section.conflict_note:
            blocks.append(f"> ⚠️ {section.conflict_note}")
        blocks.append(_format_body(section.body))

    return "\n\n".join(blocks)
