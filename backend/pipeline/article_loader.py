"""
Parse Thanh Niên .txt articles and filter by word count.

Format expected:
    TIÊU ĐỀ: <title>
    THỜI GIAN: <datetime>
    NGUỒN: <url>
    --------------------------------------------------
    <body text>
"""
import os
import html
from typing import Optional
from backend.config import THANHNIEN_DATASET_DIR, MIN_WORDS, MAX_WORDS

CATEGORIES = ["Giai_tri", "Kinh_te", "Suc_khoe", "The_gioi",
              "The_thao", "Thoi_su", "Van_hoa"]

SEPARATOR = "-" * 50


def _count_words(text: str) -> int:
    return len(text.split())


def parse_article(filepath: str) -> Optional[dict]:
    """
    Read one .txt file and return a dict with keys:
        title, time, source, body, word_count, filepath
    Returns None if the file cannot be parsed.
    """
    with open(filepath, "r", encoding="utf-8") as f:
        raw = f.read()

    # Decode HTML entities (titles often contain &agrave; etc.)
    raw = html.unescape(raw)

    lines = raw.splitlines()
    title = time_ = source = ""
    sep_idx = None

    for i, line in enumerate(lines):
        if line.startswith("TIÊU ĐỀ:"):
            title = line[len("TIÊU ĐỀ:"):].strip()
        elif line.startswith("THỜI GIAN:"):
            time_ = line[len("THỜI GIAN:"):].strip()
        elif line.startswith("NGUỒN:"):
            source = line[len("NGUỒN:"):].strip()
        elif line.strip() == SEPARATOR:
            sep_idx = i
            break

    if sep_idx is None:
        return None

    body = "\n".join(lines[sep_idx + 1:]).strip()
    if not body:
        return None

    return {
        "title": title,
        "time": time_,
        "source": source,
        "body": body,
        "word_count": _count_words(body),
        "filepath": filepath,
    }


def load_articles(
    dataset_dir: str = THANHNIEN_DATASET_DIR,
    categories: list = None,
    min_words: int = MIN_WORDS,
    max_words: int = MAX_WORDS,
) -> list[dict]:
    """
    Walk the dataset directory and return all articles that pass
    the word-count filter.
    """
    if categories is None:
        categories = CATEGORIES

    articles = []
    for cat in categories:
        cat_dir = os.path.join(dataset_dir, cat)
        if not os.path.isdir(cat_dir):
            continue
        for fname in os.listdir(cat_dir):
            if not fname.endswith(".txt"):
                continue
            fpath = os.path.join(cat_dir, fname)
            art = parse_article(fpath)
            if art is None:
                continue
            if min_words <= art["word_count"] <= max_words:
                art["category"] = cat
                articles.append(art)
    return articles


def parse_article_text(text: str) -> dict:
    """
    Parse raw article text pasted directly (may or may not have header).
    Returns dict with 'body' and 'word_count'.
    """
    text = html.unescape(text)
    if SEPARATOR in text:
        body = text.split(SEPARATOR, 1)[1].strip()
    else:
        body = text.strip()
    return {"body": body, "word_count": _count_words(body)}
