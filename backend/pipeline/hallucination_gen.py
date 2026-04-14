"""
Adapted from InFi-Check/InFi-Check construct/structured_dataset_gen.py
Injects hallucination errors into a Vietnamese summary.
"""
import re
import time
from openai import OpenAI, BadRequestError
from requests.exceptions import RequestException

from backend.config import GROQ_API_KEY, GROQ_BASE_URL, HALLUCINATION_MODEL
from backend.pipeline.groq_utils import handle_429

_client: OpenAI | None = None

ERROR_TYPES = {
    "entity": {
        "label": "Entity Error",
        "instruction": (
            "1. Chọn một thực thể ngẫu nhiên (tên người, địa điểm, tổ chức) trong bản tóm tắt.\n"
            "2. Thay thế thực thể đó bằng một thực thể khác xuất hiện trong bài báo."
        ),
        "format": (
            '"original text in summary": Câu gốc chứa thực thể được chọn.\n'
            '"chosen element": Thực thể được chọn trong văn bản gốc.\n'
            '"modification explanation": Mô tả sự thay đổi.\n'
            '"modified element": Thực thể mới thay thế thực thể được chọn.\n'
            '"modified text": Câu đầy đủ sau khi thay đổi.\n'
            '"explanation": Giải thích rõ ràng cách nghĩa của văn bản gốc đã bị thay đổi.\n'
            '"full text of modified summary": Toàn bộ văn bản tóm tắt đã sửa đổi. Tách tóm tắt theo câu thành danh sách.\n'
            '"wrong information": Chỉ ra thông tin sai cụ thể được đưa vào tóm tắt sau khi sửa đổi.'
        ),
    },
    "predicate": {
        "label": "Predicate Error",
        "instruction": (
            "1. Chọn một động từ hoặc vị ngữ ngẫu nhiên trong bản tóm tắt.\n"
            "2. Thay thế nó bằng một động từ/vị ngữ khác có nghĩa khác nhưng phù hợp ngữ pháp."
        ),
        "format": (
            '"original text in summary": Câu gốc chứa động từ/vị ngữ được chọn.\n'
            '"chosen element": Động từ/vị ngữ được chọn.\n'
            '"modification explanation": Mô tả sự thay đổi.\n'
            '"modified element": Động từ/vị ngữ mới.\n'
            '"modified text": Câu đầy đủ sau khi thay đổi.\n'
            '"explanation": Giải thích rõ ràng cách nghĩa đã bị thay đổi.\n'
            '"full text of modified summary": Toàn bộ văn bản tóm tắt đã sửa đổi. Tách tóm tắt theo câu thành danh sách.\n'
            '"wrong information": Chỉ ra thông tin sai cụ thể được đưa vào tóm tắt.'
        ),
    },
    "circumstance": {
        "label": "Circumstance Error",
        "instruction": (
            "1. Chọn một thông tin về thời gian, địa điểm hoặc hoàn cảnh trong bản tóm tắt.\n"
            "2. Thay thế nó bằng một thông tin hoàn cảnh khác xuất hiện trong bài báo hoặc sai lệch."
        ),
        "format": (
            '"original text in summary": Câu gốc chứa thông tin hoàn cảnh được chọn.\n'
            '"chosen element": Thông tin hoàn cảnh được chọn.\n'
            '"modification explanation": Mô tả sự thay đổi.\n'
            '"modified element": Thông tin hoàn cảnh mới thay thế.\n'
            '"modified text": Câu đầy đủ sau khi thay đổi.\n'
            '"explanation": Giải thích rõ ràng cách nghĩa đã bị thay đổi.\n'
            '"full text of modified summary": Toàn bộ văn bản tóm tắt đã sửa đổi. Tách tóm tắt theo câu thành danh sách.\n'
            '"wrong information": Chỉ ra thông tin sai cụ thể được đưa vào tóm tắt.'
        ),
    },
    "co-reference": {
        "label": "Co-reference Error",
        "instruction": (
            "1. Tìm một đại từ hoặc cụm danh từ tham chiếu đến thực thể đã được đề cập trước đó.\n"
            "2. Thay thế nó để tham chiếu đến một thực thể khác không đúng trong ngữ cảnh."
        ),
        "format": (
            '"original text in summary": Câu gốc chứa đại từ/cụm danh từ tham chiếu.\n'
            '"chosen element": Đại từ/cụm danh từ được chọn.\n'
            '"modification explanation": Mô tả sự thay đổi.\n'
            '"modified element": Đại từ/cụm danh từ mới.\n'
            '"modified text": Câu đầy đủ sau khi thay đổi.\n'
            '"explanation": Giải thích rõ ràng cách tham chiếu đã bị sai lệch.\n'
            '"full text of modified summary": Toàn bộ văn bản tóm tắt đã sửa đổi. Tách tóm tắt theo câu thành danh sách.\n'
            '"wrong information": Chỉ ra thông tin sai cụ thể được đưa vào tóm tắt.'
        ),
    },
    "discourse link": {
        "label": "Discourse Link Error",
        "instruction": (
            "1. Tìm một quan hệ logic giữa hai mệnh đề trong bản tóm tắt (nhân quả, đối lập, bổ sung…).\n"
            "2. Thay thế kết nối logic đó bằng một quan hệ sai lệch."
        ),
        "format": (
            '"original text in summary": Câu hoặc cặp câu gốc thể hiện quan hệ logic.\n'
            '"chosen element": Phần thể hiện quan hệ logic được chọn.\n'
            '"modification explanation": Mô tả sự thay đổi.\n'
            '"modified element": Phần thay thế thể hiện quan hệ sai.\n'
            '"modified text": Câu/cặp câu đầy đủ sau khi thay đổi.\n'
            '"explanation": Giải thích rõ ràng cách quan hệ logic đã bị sai lệch.\n'
            '"full text of modified summary": Toàn bộ văn bản tóm tắt đã sửa đổi. Tách tóm tắt theo câu thành danh sách.\n'
            '"wrong information": Chỉ ra thông tin sai cụ thể được đưa vào tóm tắt.'
        ),
    },
}


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=GROQ_API_KEY, base_url=GROQ_BASE_URL)
    return _client


def _parse_dict_response(raw: str) -> dict | None:
    # Strip <think>...</think> blocks
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    raw = raw.replace("```python", "").replace("```json", "").replace("```", "")
    start = raw.find("{")
    end   = raw.rfind("}") + 1
    if start < 0 or end <= start:
        return None
    try:
        return eval(raw[start:end])
    except Exception:
        return None


def _build_prompt(document: str, summary_sentences: list[str],
                  instruction: str, fmt: str) -> list[dict]:
    summary_list = "[" + ", ".join(f'"{s}"' for s in summary_sentences) + "]"
    user_content = (
        "Đây là một bài báo và bản tóm tắt (dưới dạng danh sách Python, "
        "mỗi phần tử là một câu). Hãy tạo một bản tóm tắt giả dựa trên "
        "bản tóm tắt gốc theo các bước sau:\n"
        f"{instruction}\n"
        "Đảm bảo bản tóm tắt mới không được hỗ trợ hoàn toàn bởi bài báo, "
        "và không thay đổi bất kỳ phần nào khác ngoài phần liên quan.\n\n"
        f"Bài báo:\n{document}\n\nBản tóm tắt:\n{summary_list}\n\n"
        "Chỉ trả lời theo định dạng sau. Không trả về gì thêm. "
        "BẮT ĐẦU PHẢN HỒI CỦA BẠN VỚI '{'\n\n"
        f"Trả kết quả dưới dạng từ điển Python với các khóa sau:\n{fmt}\n"
        "Thay thế dấu xuống dòng trong giá trị bằng '\\n'. "
        "Bọc chuỗi bằng dấu nháy kép, thay nháy kép bên trong bằng nháy đơn."
    )
    return [
        {"role": "system", "content": "Bạn là trợ lý hữu ích."},
        {"role": "user",   "content": user_content},
    ]


def generate_hallucination(
    document: str,
    summary: str,
    error_type: str,
    max_retries: int = 3,
) -> dict | None:
    """
    Generate one hallucinated version of summary for the given error_type.
    error_type: one of 'entity', 'predicate', 'circumstance', 'co-reference', 'discourse link'
    Returns the parsed dict from the LLM, or None on failure.
    """
    if error_type not in ERROR_TYPES:
        raise ValueError(f"Unknown error_type: {error_type}")

    cfg = ERROR_TYPES[error_type]
    # Split summary into sentences (simple split by Vietnamese sentence endings)
    sentences = [s.strip() for s in summary.replace("!", ".").replace("?", ".").split(".") if s.strip()]
    messages = _build_prompt(document, sentences, cfg["instruction"], cfg["format"])
    client   = _get_client()
    retries  = 0

    while retries < max_retries:
        try:
            resp = client.chat.completions.create(
                model=HALLUCINATION_MODEL,
                messages=messages,
                temperature=0.3,
            )
            raw    = resp.choices[0].message.content
            result = _parse_dict_response(raw)
            if isinstance(result, dict):
                result["error_type"] = cfg["label"]
                return result
            retries += 1

        except RequestException as e:
            wait = 2 ** retries
            print(f"[hallucination_gen] Network error: {e}. Retry in {wait}s…")
            time.sleep(wait)
            retries += 1

        except BadRequestError as e:
            print(f"[hallucination_gen] Bad request: {e}")
            return None

        except Exception as e:
            if "429" in str(e):
                wait = handle_429(e, "hallucination_gen")
                time.sleep(wait)
            else:
                print(f"[hallucination_gen] Error: {e}")
                retries += 1

    return None


def generate_all_hallucinations(document: str, summary: str) -> dict[str, dict | None]:
    """
    Generate one hallucinated summary per error type.
    Returns dict: {error_type_key: result_dict_or_None}
    """
    results = {}
    for key in ERROR_TYPES:
        results[key] = generate_hallucination(document, summary, key)
    return results
