"""Universal language detection and English translation for descriptions, summaries, and READMEs."""

from __future__ import annotations

import asyncio
import hashlib
import re
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from backend.cache_service import get_cached_json, set_cached_json

GTX_URL = "https://translate.googleapis.com/translate_a/single"

LANGUAGE_NAMES: dict[str, str] = {
    "zh": "Chinese",
    "zh-CN": "Chinese",
    "zh-TW": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "te": "Telugu",
    "hi": "Hindi",
    "ta": "Tamil",
    "bn": "Bengali",
    "mr": "Marathi",
    "gu": "Gujarati",
    "kn": "Kannada",
    "ml": "Malayalam",
    "pa": "Punjabi",
    "ur": "Urdu",
    "ru": "Russian",
    "uk": "Ukrainian",
    "ar": "Arabic",
    "fa": "Persian",
    "he": "Hebrew",
    "th": "Thai",
    "vi": "Vietnamese",
    "id": "Indonesian",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "it": "Italian",
    "tr": "Turkish",
    "pl": "Polish",
    "nl": "Dutch",
}

# Matches non-ASCII scripts (CJK, Hangul, Kana, Indic/Telugu/Devanagari, Cyrillic, Arabic, Thai, accented Latin)
NON_ASCII_LETTER_RE = re.compile(
    r"[\u00C0-\u024F\u0370-\u05FF\u0600-\u06FF\u0900-\u0D7F\u0E00-\u0E7F\u3040-\u30FF\u3400-\u9FFF\uAC00-\uD7AF]"
)

# Common non-English Latin stopwords for unaccented European/Indonesian descriptions
FOREIGN_LATIN_STOPWORDS_RE = re.compile(
    r"\b(para|como|una|este|esta|proyecto|avec|pour|dans|cette|einer|dieses|projekt|untuk|dengan|adalah)\b",
    re.IGNORECASE,
)


def has_foreign_text(text: Optional[str]) -> bool:
    """Quickly check if text likely contains non-English characters or prose."""
    if not text or not text.strip():
        return False
    non_ascii_hits = NON_ASCII_LETTER_RE.findall(text)
    if len(non_ascii_hits) >= 2:
        return True
    if len(FOREIGN_LATIN_STOPWORDS_RE.findall(text)) >= 2:
        return True
    return False


def format_lang_code(code: Optional[str]) -> Optional[str]:
    if not code or code.lower().startswith("en"):
        return None
    if code in LANGUAGE_NAMES:
        return LANGUAGE_NAMES[code]
    base = code.split("-")[0]
    return LANGUAGE_NAMES.get(base, code.upper())


async def _gtx_translate_chunk(
    client: httpx.AsyncClient, text: str
) -> tuple[str, Optional[str]]:
    """Translate a single text block to English via Google GTX, returning (english_text, src_lang)."""
    stripped = text.strip()
    if not stripped:
        return text, None
    try:
        resp = await client.post(
            GTX_URL,
            params={
                "client": "gtx",
                "sl": "auto",
                "tl": "en",
                "dt": "t",
            },
            data={"q": stripped},
        )
        if resp.status_code == 200:
            payload = resp.json()
            src_lang = payload[2] if isinstance(payload, list) and len(payload) > 2 else None
            if isinstance(payload, list) and isinstance(payload[0], list):
                translated = "".join(
                    seg[0] for seg in payload[0] if isinstance(seg, list) and seg and seg[0]
                )
                if translated.strip():
                    lang_out = None if (src_lang and str(src_lang).lower().startswith("en")) else (str(src_lang) if src_lang else None)
                    return translated.strip(), lang_out
    except Exception:
        pass
    return text, None


async def translate_text_to_english(
    db: Session,
    text: Optional[str],
    client: Optional[httpx.AsyncClient] = None,
) -> tuple[str, Optional[str]]:
    """Translate short text (description, bullet, paragraph) to English with SQLite caching."""
    if not text or not text.strip():
        return "", None

    if not has_foreign_text(text):
        return text.strip(), None

    digest = hashlib.sha256(text.strip()[:1500].encode("utf-8", errors="ignore")).hexdigest()[:28]
    cache_key = f"tr_text:v1:{digest}"
    cached = get_cached_json(db, cache_key, allow_stale=True)
    if cached and isinstance(cached, dict) and "text" in cached:
        return cached["text"], cached.get("lang")

    clipped = text.strip()[:1500]
    owns_client = client is None
    http_client = client or httpx.AsyncClient(timeout=10.0)
    try:
        translated, src_code = await _gtx_translate_chunk(http_client, clipped)
    finally:
        if owns_client:
            await http_client.aclose()

    lang_label = format_lang_code(src_code)
    if lang_label and translated != clipped:
        set_cached_json(
            db,
            cache_key,
            {"text": translated, "lang": lang_label},
            ttl_seconds=7 * 86400,
        )
        return translated, lang_label
    return text.strip(), None


async def translate_markdown_readme_to_english(
    db: Session,
    repo_full_name: str,
    raw_markdown: Optional[str],
    client: Optional[httpx.AsyncClient] = None,
) -> tuple[str, Optional[str]]:
    """
    Translate a foreign-language Markdown README into English while preserving
    fenced code blocks, inline code, URLs, images, headings, lists, and tables.
    """
    if not raw_markdown or not raw_markdown.strip():
        return "", None

    # Strip code blocks temporarily before testing whether prose is non-English
    prose_sample = re.sub(r"```[\s\S]*?```", " ", raw_markdown[:8000])
    if not has_foreign_text(prose_sample):
        return raw_markdown, None

    digest = hashlib.sha256(raw_markdown[:8000].encode("utf-8", errors="ignore")).hexdigest()[:24]
    cache_key = f"tr_readme:v1:{repo_full_name}:{digest}"
    cached = get_cached_json(db, cache_key, allow_stale=True)
    if cached and isinstance(cached, dict) and "md" in cached:
        return cached["md"], cached.get("lang")

    working = raw_markdown[:15000]
    fenced_blocks: list[str] = []
    inline_codes: list[str] = []
    protected_urls: list[str] = []

    def _stash_fenced(m: re.Match) -> str:
        idx = len(fenced_blocks)
        fenced_blocks.append(m.group(0))
        return f"@@DSFENCE{idx}@@"

    def _stash_inline(m: re.Match) -> str:
        idx = len(inline_codes)
        inline_codes.append(m.group(0))
        return f"@@DSCODE{idx}@@"

    def _stash_url(m: re.Match) -> str:
        idx = len(protected_urls)
        protected_urls.append(m.group(1))
        return f"](@@DSURL{idx}@@)"

    working = re.sub(r"```[\s\S]*?```", _stash_fenced, working)
    working = re.sub(r"`[^`\n]+`", _stash_inline, working)
    working = re.sub(r"\]\(([^\)\s]+)\)", _stash_url, working)

    # Split into ~1,600 character line-aligned chunks so Markdown line structure stays intact
    chunks: list[str] = []
    current_lines: list[str] = []
    current_len = 0

    for line in working.split("\n"):
        if current_len + len(line) + 1 > 1600 and current_lines:
            chunks.append("\n".join(current_lines))
            current_lines = [line]
            current_len = len(line)
        else:
            current_lines.append(line)
            current_len += len(line) + 1
    if current_lines:
        chunks.append("\n".join(current_lines))

    owns_client = client is None
    http_client = client or httpx.AsyncClient(timeout=14.0)
    detected_lang_label: Optional[str] = None

    try:
        # Translate chunks in parallel (up to 10 chunks = ~16k chars of prose)
        target_chunks = chunks[:10]
        remainder_chunks = chunks[10:]

        tasks = [
            _gtx_translate_chunk(http_client, ch) if has_foreign_text(ch) else asyncio.sleep(0, result=(ch, None))
            for ch in target_chunks
        ]
        results = await asyncio.gather(*tasks)

        translated_parts: list[str] = []
        for orig_ch, (tr_ch, src_code) in zip(target_chunks, results):
            label = format_lang_code(src_code)
            if label and not detected_lang_label:
                detected_lang_label = label
            translated_parts.append(tr_ch if tr_ch else orig_ch)

        translated_parts.extend(remainder_chunks)
        rebuilt = "\n".join(translated_parts)
    finally:
        if owns_client:
            await http_client.aclose()

    # Restore URLs, inline codes, and fenced code blocks (tolerant to whitespace added by translator)
    def _restore_url(m: re.Match) -> str:
        i = int(m.group(1))
        return protected_urls[i] if 0 <= i < len(protected_urls) else m.group(0)

    def _restore_inline(m: re.Match) -> str:
        i = int(m.group(1))
        return inline_codes[i] if 0 <= i < len(inline_codes) else m.group(0)

    def _restore_fenced(m: re.Match) -> str:
        i = int(m.group(1))
        return fenced_blocks[i] if 0 <= i < len(fenced_blocks) else m.group(0)

    rebuilt = re.sub(r"@@\s*DSURL\s*(\d+)\s*@@", _restore_url, rebuilt, flags=re.IGNORECASE)
    rebuilt = re.sub(r"@@\s*DSCODE\s*(\d+)\s*@@", _restore_inline, rebuilt, flags=re.IGNORECASE)
    rebuilt = re.sub(r"@@\s*DSFENCE\s*(\d+)\s*@@", _restore_fenced, rebuilt, flags=re.IGNORECASE)

    if detected_lang_label:
        set_cached_json(
            db,
            cache_key,
            {"md": rebuilt, "lang": detected_lang_label},
            ttl_seconds=7 * 86400,
        )
    return rebuilt, detected_lang_label
