"""
Adapted from InFi-Check/training_dataset_construct/prepare_dataset_base.py
Builds the SFT JSONL dataset from processed summaries and hallucinations.
"""
import os
import json
import random
import jsonlines

from backend.config import (
    SUMMARIES_DIR, HALLUCINATIONS_DIR, SFT_DATASET_DIR, PROMPTS_DIR
)

random.seed(312)

ERROR_TYPE_ORDER = [
    "entity", "predicate", "circumstance", "co-reference", "discourse link"
]

POSITIVE_RESPONSES = [
    "Tất cả các câu đều được hỗ trợ bởi bài báo gốc.",
    "Mỗi câu trong bản tóm tắt được hỗ trợ hoàn toàn bởi bài báo.",
    "Tất cả thông tin trong bản tóm tắt đều nhất quán với nội dung bài báo.",
    "Các câu trong bản tóm tắt phản ánh trung thực bài báo gốc.",
    "Không tìm thấy sự khác biệt nào; bản tóm tắt hoàn toàn nhất quán với bài báo.",
    "Tất cả thông tin trong bản tóm tắt đều được xác nhận bởi bài báo gốc.",
    "Bản tóm tắt hoàn toàn phù hợp với bài báo gốc.",
    "Mọi chi tiết trong bản tóm tắt đều có nguồn gốc từ nội dung bài báo.",
]


def _load_sft_prompt() -> str:
    path = os.path.join(PROMPTS_DIR, "sft_prompt_vi.txt")
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()


def _make_base_data(input_text: str, output_text: str) -> dict:
    return {"text": f"<|start_header_id|>:{input_text}\n<|end_header_id|>:{output_text}"}


def _make_positive(document: str, summary: str,
                   find_support_result: list[dict],
                   sft_prompt: str) -> dict:
    input_text = f"{sft_prompt}\nBài báo:\n{document}\nBản tóm tắt:\n{summary}"
    output_lines = []
    for i, item in enumerate(find_support_result):
        refs = item.get("reference", [])
        if len(refs) == 1:
            output_lines.append(
                f"Câu tóm tắt {i+1} được hỗ trợ bởi câu sau:\n- {refs[0]}\n"
            )
        else:
            ref_str = "\n- ".join(refs)
            output_lines.append(
                f"Câu tóm tắt {i+1} được hỗ trợ bởi các câu sau:\n- {ref_str}\n"
            )
    output_text = "\n".join(output_lines)
    output_text += f"\n{random.choice(POSITIVE_RESPONSES)}\nDo đó, câu trả lời là KHÔNG."
    return _make_base_data(input_text, output_text)


def _make_negative(document: str, error_dict: dict, sft_prompt: str) -> dict | None:
    modified_summary = error_dict.get("full text of modified summary")
    if isinstance(modified_summary, list):
        modified_summary = " ".join(modified_summary)
    if not modified_summary:
        return None

    wrong_info = error_dict.get("wrong information", "")
    if not wrong_info or "No wrong information" in wrong_info or "no wrong information" in wrong_info:
        return None

    modified_text  = error_dict.get("modified text", "")
    explanation    = wrong_info
    original_text  = error_dict.get("original text in summary", "")
    error_type     = error_dict.get("error_type", "")

    input_text  = f"{sft_prompt}\nBài báo:\n{document}\nBản tóm tắt:\n{modified_summary}"
    output_text = (
        f"Phần sau không được hỗ trợ bởi bài báo gốc:\n"
        f"- Vị trí: Lỗi xuất hiện trong câu sau: {modified_text}\n"
        f"- Giải thích: {explanation}\n"
        f"- Sửa lỗi: {original_text}\n"
        f"- Loại lỗi: {error_type}\n"
        f"Do đó, câu trả lời là CÓ."
    )
    return _make_base_data(input_text, output_text)


def build_sft_dataset(articles: list[dict]) -> dict:
    """
    articles: list of dicts with keys: id, document, summary,
              find_support_result, hallucinations (dict of error_type→error_dict)

    Returns {id: {positive, negatives: [...]}}
    """
    sft_prompt = _load_sft_prompt()
    full_data  = {}

    for art in articles:
        art_id   = art["id"]
        document = art["document"]
        summary  = art["summary"]
        fsr      = art.get("find_support_result", [])
        hallucs  = art.get("hallucinations", {})

        positive = None
        if fsr:
            positive = _make_positive(document, summary, fsr, sft_prompt)

        negatives = []
        for et_key in ERROR_TYPE_ORDER:
            err = hallucs.get(et_key)
            if err and isinstance(err, dict):
                neg = _make_negative(document, err, sft_prompt)
                if neg:
                    negatives.append({"data": neg, "error_type": err.get("error_type", et_key)})

        full_data[art_id] = {"positive": positive, "negatives": negatives}

    return full_data


def save_jsonl(data: list[dict], path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with jsonlines.open(path, mode="w") as writer:
        for item in data:
            writer.write(item)


def prepare_and_save(articles: list[dict],
                     train_ratio: float = 0.8,
                     valid_ratio: float = 0.1):
    """
    Build the full dataset, split train/valid/test, save as JSONL.
    """
    full_data = build_sft_dataset(articles)
    keys      = list(full_data.keys())
    random.shuffle(keys)

    n       = len(keys)
    n_train = int(n * train_ratio)
    n_valid = int(n * valid_ratio)

    train_keys = keys[:n_train]
    valid_keys = keys[n_train:n_train + n_valid]
    test_keys  = keys[n_train + n_valid:]

    def collect(key_list):
        items = []
        for k in key_list:
            d = full_data[k]
            if d.get("positive"):
                items.append(d["positive"])
            for neg in d.get("negatives", []):
                items.append(neg["data"])
        random.shuffle(items)
        return items

    train_data = collect(train_keys)
    valid_data = collect(valid_keys)
    test_data  = collect(test_keys)

    save_jsonl(train_data, os.path.join(SFT_DATASET_DIR, "sft_train.jsonl"))
    save_jsonl(valid_data, os.path.join(SFT_DATASET_DIR, "sft_valid.jsonl"))
    save_jsonl(test_data,  os.path.join(SFT_DATASET_DIR, "sft_test.jsonl"))

    return {
        "train": len(train_data),
        "valid": len(valid_data),
        "test":  len(test_data),
    }


def build_from_store(train_ratio: float = 0.8, valid_ratio: float = 0.1) -> dict:
    """
    Build SFT JSONL from all approved entries in the dataset store.
    Converts store format → articles list → prepare_and_save.
    """
    from backend.pipeline.dataset_store import get_approved_entries

    approved = get_approved_entries()
    if not approved:
        return {"train": 0, "valid": 0, "test": 0, "entries": 0}

    # Convert store entries to the format build_sft_dataset expects
    articles = []
    for entry in approved:
        # Only include hallucinations that were individually approved
        filtered_hallucs = {}
        for key, slot in entry.get("hallucinations", {}).items():
            if slot.get("approved") is True and slot.get("result"):
                filtered_hallucs[key] = slot["result"]
                filtered_hallucs[key]["error_type"] = slot["label"]

        articles.append({
            "id":                  entry["id"],
            "document":            entry["document"],
            "summary":             entry["summary"],
            "find_support_result": entry.get("find_support_result", []),
            "hallucinations":      filtered_hallucs,
        })

    stats = prepare_and_save(articles, train_ratio, valid_ratio)
    stats["entries"] = len(articles)
    return stats
