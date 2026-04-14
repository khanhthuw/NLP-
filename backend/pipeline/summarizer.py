"""
Adapted from InFi-Check/InFi-Check construct/summary_gen.py
Generates a Vietnamese summary for a given article body using Groq.
"""
import re
import time
from openai import OpenAI, BadRequestError
from requests.exceptions import RequestException

from backend.config import (
    GROQ_API_KEY, GROQ_BASE_URL,
    SUMMARIZE_MODEL, MIN_WORDS, MAX_WORDS,
)
from backend.pipeline.groq_utils import handle_429

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=GROQ_API_KEY, base_url=GROQ_BASE_URL)
    return _client


def _word_count(text: str) -> int:
    return len(text.split())


def _make_messages(document: str, doc_words: int) -> list[dict]:
    max_summary_words = int(min(200, doc_words / 3 + 10))
    prompt = (
        "Tôi sẽ cung cấp cho bạn một bài báo tiếng Việt. "
        "Nhiệm vụ của bạn là viết một bản tóm tắt ngắn gọn theo các yêu cầu sau:\n"
        f"1. Độ dài tóm tắt từ 80 đến {max_summary_words} từ.\n"
        "2. Mỗi câu trong bản tóm tắt phải được hỗ trợ trực tiếp bởi nội dung bài báo.\n"
        "3. Với mỗi sự kiện, giữ lại các thực thể quan trọng như tên người, "
        "địa điểm và thời gian, đặc biệt khi chúng xuất hiện song song.\n"
        "4. Tránh đơn giản hóa quá mức dẫn đến mâu thuẫn với bài báo gốc.\n\n"
        f"Bài báo:\n{document}\n\n"
        "Hãy xuất trực tiếp bản tóm tắt, không thêm lời giải thích."
    )
    return [
        {"role": "system", "content": "Bạn là trợ lý hữu ích."},
        {"role": "user",   "content": prompt},
    ]


def summarize(document: str, max_retries: int = 5) -> str | None:
    """
    Summarize a Vietnamese news article.
    Returns the summary string, or None if all retries fail.
    """
    doc_words = _word_count(document)
    if not (MIN_WORDS <= doc_words <= MAX_WORDS):
        return None

    messages = _make_messages(document, doc_words)
    client = _get_client()
    retries = 0

    while retries < max_retries:
        try:
            response = client.chat.completions.create(
                model=SUMMARIZE_MODEL,
                messages=messages,
                temperature=0.00001,
            )
            answer = response.choices[0].message.content.strip()

            # Strip <think> tags if present (some models emit them)
            answer = re.sub(r"<think>.*?</think>", "", answer, flags=re.DOTALL).strip()

            # Accept any non-empty summary — 8B models don't reliably hit exact word counts
            if answer:
                return answer
            retries += 1

        except RequestException as e:
            wait = 2 ** retries
            print(f"[summarizer] Network error: {e}. Retry in {wait}s…")
            time.sleep(wait)
            retries += 1

        except BadRequestError as e:
            print(f"[summarizer] Bad request: {e}")
            return None

        except Exception as e:
            if "429" in str(e):
                wait = handle_429(e, "summarizer")
                time.sleep(wait)
                # don't increment retries — not a real failure
            else:
                print(f"[summarizer] Error: {e}")
                retries += 1

    return None
