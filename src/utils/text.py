from __future__ import annotations

import re

DOMAIN_KEYWORDS = {
    "atm",
    "check",
    "deposit",
    "customer",
    "balance",
    "account",
    "pin",
    "review",
    "validate",
    "identity",
    "insert",
    "menu",
    "notification",
    "fraud",
    "capture",
    "image",
    "posting",
    "micr",
    "ocr",
    "quality",
    "summary",
    "debit",
    "details",
    "routing",
    "processing",
    "amount",
    "received",
    "receiving",
    "successful",
}

NOISE_PATTERNS = (
    r"onedrive",
    r"documents/",
    r"file c:/",
    r"\b\d{1,2}:\d{2}\s?(am|pm)\b",
    r"\b\d{1,2}/\d{1,2}/\d{4}\b",
    r"\b\d+\s?k\b",
    r"\b100%\b",
    r"pdf$",
    r"j\.p\.?\s*morgan$",
)


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def sentence_chunks(text: str) -> list[str]:
    raw_parts = re.split(r"[\n\r]+|(?<=[.!?])\s+", text)
    return [normalize_whitespace(part) for part in raw_parts if normalize_whitespace(part)]


def extract_candidate_ocr_lines(text: str) -> tuple[list[str], list[str]]:
    raw_lines = [normalize_whitespace(line) for line in text.splitlines()]
    filtered_lines = [line for line in raw_lines if line]

    merged_lines: list[str] = []
    index = 0
    while index < len(filtered_lines):
        current = filtered_lines[index]
        if (
            index + 1 < len(filtered_lines)
            and len(current.split()) <= 5
            and len(filtered_lines[index + 1].split()) <= 7
            and not current.endswith((".", ":", ";"))
        ):
            merged_lines.append(f"{current} {filtered_lines[index + 1]}")
            index += 2
            continue
        merged_lines.append(current)
        index += 1

    accepted: list[str] = []
    rejected: list[str] = []
    seen = set()
    for line in merged_lines:
        cleaned = normalize_whitespace(line)
        if cleaned.lower() in seen:
            continue
        seen.add(cleaned.lower())
        if _is_useful_ocr_line(cleaned):
            accepted.append(cleaned)
        else:
            rejected.append(cleaned)
    return accepted, rejected


def _is_useful_ocr_line(line: str) -> bool:
    if len(line) < 8:
        return False
    lowered = line.lower()
    if any(re.search(pattern, lowered) for pattern in NOISE_PATTERNS):
        return False
    alpha_count = sum(1 for char in line if char.isalpha())
    total = len(line)
    if alpha_count / max(1, total) < 0.55:
        return False
    if sum(1 for char in line if char in "|{}[]<>~_") > 2:
        return False
    words = [word for word in re.split(r"\s+", lowered) if word]
    if len(words) > 18:
        return False
    if any(keyword in lowered for keyword in DOMAIN_KEYWORDS):
        return True
    title_like = sum(1 for word in line.split() if word[:1].isupper())
    return len(words) >= 3 and title_like >= 2


def slugify(text: str) -> str:
    lowered = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return lowered or "item"


def detect_entities(text: str) -> dict[str, list[str]]:
    systems = []
    actions = []
    channels = []
    objects = []
    lexicon = {
        "systems": ["ATM", "Fraud", "Clearing", "Lockbox", "Posting", "Image", "Archive"],
        "channels": ["ATM", "Lockbox", "Quick Deposit", "QD", "ICL", "Image Cash Letter"],
        "actions": ["validate", "review", "repair", "post", "clear", "route", "reconcile"],
        "objects": ["check", "image", "cash letter", "exception", "deposit"],
    }
    text_lower = text.lower()
    for item in lexicon["systems"]:
        if item.lower() in text_lower:
            systems.append(item)
    for item in lexicon["channels"]:
        if item.lower() in text_lower:
            channels.append(item)
    for item in lexicon["actions"]:
        if item.lower() in text_lower:
            actions.append(item)
    for item in lexicon["objects"]:
        if item.lower() in text_lower:
            objects.append(item)
    return {
        "systems": sorted(set(systems)),
        "actions": sorted(set(actions)),
        "channels": sorted(set(channels)),
        "objects": sorted(set(objects)),
    }
