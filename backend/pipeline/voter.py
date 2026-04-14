"""
Adapted from InFi-Check/InFi-Check construct/eval_and_reference_gen.py
Multi-model voting to verify whether each summary sentence is supported
by the source document.

Voting rule: if > 50% of responding models say YES → sentence is supported.
"""
import re
import time
from openai import OpenAI, BadRequestError
from requests.exceptions import RequestException

from backend.config import GROQ_API_KEY, GROQ_BASE_URL, VOTER_MODELS, SUMMARIZE_MODEL
from backend.pipeline.groq_utils import handle_429

_client: OpenAI | None = None

# ── Vietnamese prompts ────────────────────────────────────────────────────────
_CRITICS_PROMPT = (
    "Đây là một số đoạn từ bài báo Thanh Niên và một câu tóm tắt. "
    "Nhiệm vụ của bạn là so sánh câu tóm tắt với bài báo và xác định "
    "liệu câu tóm tắt có được hỗ trợ hoàn toàn bởi nội dung trong bài báo không. "
    "Cụ thể, hãy xác minh liệu tất cả các điểm chính trong bản tóm tắt có thể "
    "truy ngược lại câu trong bài báo không. "
    "Nêu rõ liệu bản tóm tắt có được hỗ trợ hoàn toàn hay không bằng 'YES' hoặc 'NO'."
)

_CRITICS_FORMAT = (
    "Chỉ trả lời theo định dạng sau. Không trả về gì thêm. BẮT ĐẦU VỚI '{'\n"
    "Trả kết quả dưới dạng từ điển Python với các khóa:\n"
    '"reasoning": Lý do tại sao câu tóm tắt được hoặc không được hỗ trợ. '
    "Cung cấp bằng chứng cụ thể.\n"
    '"support or not": \'YES\' nếu câu tóm tắt được hỗ trợ hoàn toàn, ngược lại \'NO\'.\n'
    "Thay thế dấu xuống dòng trong giá trị bằng '\\n'."
)

_FIND_SUPPORT_PROMPT = (
    "Đây là một bài báo và bản tóm tắt tương ứng. "
    "Nhiệm vụ của bạn là phân tích bản tóm tắt từng câu một. "
    "Với mỗi câu trong bản tóm tắt, hãy cung cấp các câu chính xác từ bài báo "
    "hỗ trợ câu tóm tắt đó. Nếu câu tóm tắt đến từ nhiều câu, báo cáo tất cả.\n"
    "Coi mỗi câu tóm tắt kết thúc tại dấu chấm (.), dấu hỏi (?) hoặc dấu chấm than (!)."
)

_FIND_SUPPORT_FORMAT = (
    "Chỉ trả lời theo định dạng sau. Không trả về gì thêm. BẮT ĐẦU VỚI '['\n"
    "Trả kết quả dưới dạng danh sách Python gồm các từ điển, mỗi từ điển có:\n"
    '"summary sentence": Câu từ bản tóm tắt.\n'
    '"sentences from the document": Danh sách Python các câu từ bài báo hỗ trợ câu tóm tắt.'
)


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=GROQ_API_KEY, base_url=GROQ_BASE_URL)
    return _client


def _clean_and_parse(raw: str):
    # Strip <think>...</think> blocks (qwen3, some llama variants)
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    # Strip markdown fences
    raw = re.sub(r"^```(?:python|json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = raw.strip()
    try:
        return eval(raw)
    except Exception:
        return None


def _split_sentences(text: str) -> list[str]:
    """Naive sentence splitter for Vietnamese (split on . ? !)."""
    import re
    sentences = re.split(r"(?<=[.?!])\s+", text.strip())
    return [s.strip() for s in sentences if s.strip()]


# ── Find support ──────────────────────────────────────────────────────────────

def find_support(
    document: str,
    summary: str,
    max_retries: int = 5,
) -> tuple[list[dict], list[dict]]:
    """
    Use the primary model (first in VOTER_MODELS) to map each summary sentence
    to supporting document sentences.

    Returns (find_support_result, errors)
    find_support_result: list of {summary_sentence, document_context, reference}
    errors: list of dicts describing parsing problems
    """
    client  = _get_client()
    # Use the summarize model for find_support — it's more reliable for structured output
    model   = SUMMARIZE_MODEL
    retries = 0
    errors  = []

    summary_sentences = _split_sentences(summary)

    while retries < max_retries:
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system",
                     "content": "Bạn là trợ lý hữu ích chuyên phân tích văn bản."},
                    {"role": "user",
                     "content": (
                         f"{_FIND_SUPPORT_PROMPT}\n\n"
                         f"Bài báo: {document}\n"
                         f"Bản tóm tắt: {summary}\n\n"
                         f"{_FIND_SUPPORT_FORMAT}"
                     )},
                ],
            )
            raw    = resp.choices[0].message.content
            result = _clean_and_parse(raw)

            if not isinstance(result, list):
                retries += 1
                continue
            if len(result) != len(summary_sentences):
                errors.append({
                    "error": "Mismatch sentence number",
                    "info": [result, summary_sentences],
                })

            find_support_result = [
                {
                    "document":         " ".join(r.get("sentences from the document", [])),
                    "summary sentence": r.get("summary sentence", ""),
                    "reference":        r.get("sentences from the document", []),
                }
                for r in result
            ]
            return find_support_result, errors

        except RequestException as e:
            wait = 2 ** retries
            print(f"[voter] find_support network error: {e}. Retry in {wait}s…")
            time.sleep(wait)
            retries += 1
        except BadRequestError as e:
            print(f"[voter] find_support bad request: {e}")
            return [], [{"error": "BAD_REQUEST", "info": str(e)}]
        except Exception as e:
            if "429" in str(e):
                wait = handle_429(e, "voter/find_support")
                time.sleep(wait)
            else:
                print(f"[voter] find_support error: {e}")
                retries += 1

    return [], [{"error": "MAX_RETRIES", "info": "find_support failed"}]


# ── Critics (voting) ──────────────────────────────────────────────────────────

def _critics_one_model(
    model_cfg: dict,
    doc_context: str,
    summary_sentence: str,
    max_retries: int = 5,
) -> tuple[str, str]:
    """
    Ask one model whether summary_sentence is supported by doc_context.
    Returns (support_or_not, reasoning).  "YES" or "NO".
    """
    client   = _get_client()
    retries  = 0
    model    = model_cfg["name"]

    while retries < max_retries:
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system",
                     "content": "Bạn là trợ lý hữu ích chuyên kiểm tra độ chính xác."},
                    {"role": "user",
                     "content": (
                         f"{_CRITICS_PROMPT}\n\n"
                         f"Đoạn từ bài báo:\n{doc_context}\n"
                         f"Câu tóm tắt:\n{summary_sentence}\n\n"
                         f"{_CRITICS_FORMAT}"
                     )},
                ],
            )
            raw    = resp.choices[0].message.content
            result = _clean_and_parse(raw)
            if isinstance(result, dict) and "support or not" in result:
                return result["support or not"], result.get("reasoning", "")
            retries += 1

        except RequestException as e:
            wait = 2 ** retries
            print(f"[voter] critics ({model}) network error. Retry in {wait}s…")
            time.sleep(wait)
            retries += 1
        except BadRequestError as e:
            print(f"[voter] critics ({model}) bad request: {e}")
            return "ERROR", str(e)
        except Exception as e:
            if "429" in str(e):
                wait = handle_429(e, f"voter/critics/{model}")
                time.sleep(wait)
            else:
                print(f"[voter] critics ({model}) error: {e}")
                retries += 1

    return "ERROR", "max retries exceeded"


def vote_sentence(
    doc_context: str,
    summary_sentence: str,
) -> dict:
    """
    Run all VOTER_MODELS on a single (doc_context, summary_sentence) pair.
    Returns:
        {
            "summary_sentence": str,
            "votes": [{"model": str, "verdict": str, "reasoning": str}, …],
            "supported_num": int,
            "response_num": int,
            "verdict": "SUPPORTED" | "HALLUCINATION",
        }
    """
    votes         = []
    supported_num = 0
    response_num  = 0

    for m in VOTER_MODELS:
        verdict, reasoning = _critics_one_model(m, doc_context, summary_sentence)
        votes.append({"model": m["name"], "verdict": verdict, "reasoning": reasoning})
        if verdict not in ("ERROR",):
            response_num += 1
            if verdict == "YES":
                supported_num += 1

    final = "SUPPORTED" if (response_num > 0 and supported_num > 0.5 * response_num) \
            else "HALLUCINATION"

    return {
        "summary_sentence": summary_sentence,
        "votes":            votes,
        "supported_num":    supported_num,
        "response_num":     response_num,
        "verdict":          final,
    }


def evaluate_summary(
    document: str,
    summary: str,
) -> dict:
    """
    Full evaluation pipeline:
    1. find_support → map each sentence to doc context
    2. vote each sentence

    Returns:
        {
            "sentences": [vote_sentence_result, …],
            "errors": [parsing errors],
            "overall": "OK" | "HAS_HALLUCINATION",
        }
    """
    find_support_result, errors = find_support(document, summary)
    if not find_support_result:
        return {"sentences": [], "errors": errors, "overall": "ERROR"}

    sentence_results = []
    has_hallucination = False

    for r in find_support_result:
        result = vote_sentence(r["document"], r["summary sentence"])
        result["reference"] = r["reference"]
        sentence_results.append(result)
        if result["verdict"] == "HALLUCINATION":
            has_hallucination = True

    return {
        "sentences": sentence_results,
        "errors":    errors,
        "overall":   "HAS_HALLUCINATION" if has_hallucination else "OK",
    }
