"""
Inference using the locally-trained hallucination detection model.
Lazy-loads the most recently modified checkpoint automatically.
"""
import os
import re

from backend.config import CHECKPOINTS_DIR, PROMPTS_DIR

# ── Global model cache ────────────────────────────────────────────────────────
_model     = None
_tokenizer = None
_ckpt_path = None


def get_latest_checkpoint() -> str | None:
    """Return the most recently modified checkpoint dir under CHECKPOINTS_DIR."""
    final = os.path.join(CHECKPOINTS_DIR, "final")
    if os.path.isdir(final):
        return final
    # Fall back: any subdirectory sorted by mtime
    try:
        dirs = [
            os.path.join(CHECKPOINTS_DIR, d)
            for d in os.listdir(CHECKPOINTS_DIR)
            if os.path.isdir(os.path.join(CHECKPOINTS_DIR, d))
        ]
        if dirs:
            return max(dirs, key=os.path.getmtime)
    except Exception:
        pass
    return None


def _load_sft_prompt() -> str:
    path = os.path.join(PROMPTS_DIR, "sft_prompt_vi.txt")
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()


def _get_model():
    global _model, _tokenizer, _ckpt_path
    ckpt = get_latest_checkpoint()
    if ckpt is None:
        raise RuntimeError("Chưa có model. Hãy train trước ở tab Training.")
    # Reload if checkpoint changed (new training run finished)
    if _model is None or _ckpt_path != ckpt:
        try:
            import torch
            from transformers import AutoTokenizer, AutoModelForCausalLM
        except ImportError as e:
            raise RuntimeError(
                "Thiếu thư viện cho Model Check (torch/transformers). "
                "Hãy chạy setup.bat để cài dependencies."
            ) from e
        print(f"[model_checker] Loading {ckpt}")
        _tokenizer = AutoTokenizer.from_pretrained(ckpt)
        _model = AutoModelForCausalLM.from_pretrained(
            ckpt,
            dtype=torch.bfloat16 if torch.cuda.is_available() else torch.float32,
            device_map="auto",
        )
        _model.eval()
        _ckpt_path = ckpt
        print(f"[model_checker] Model ready on {next(_model.parameters()).device}")
    return _model, _tokenizer


def _parse_output(text: str, summary: str) -> dict:
    """Extract structured metrics from model output."""
    text = text.strip()

    # Verdict
    has_hallucination = bool(
        re.search(r"câu trả lời là CÓ", text, re.IGNORECASE)
        or re.search(r"\bCÓ\b\.?\s*$", text)
        or re.search(r"\bYES\b", text, re.IGNORECASE)
    )

    # Count sentences in summary (rough)
    summary_sentences = [s.strip() for s in re.split(r'[.!?]', summary) if s.strip()]
    total_sentences   = max(len(summary_sentences), 1)

    # Positive case: count "Câu tóm tắt X được hỗ trợ"
    supported_matches = re.findall(r"câu tóm tắt \d+ được hỗ trợ", text, re.IGNORECASE)
    supported_count   = len(supported_matches)

    # Negative case: extract error fields
    def _extract(label):
        m = re.search(rf"{label}:(.+?)(?:\n|$)", text, re.IGNORECASE)
        return m.group(1).strip() if m else None

    error_location    = _extract("Vị trí")
    error_explanation = _extract("Giải thích")
    error_fix         = _extract("Sửa lỗi")
    error_type        = _extract("Loại lỗi")

    if has_hallucination:
        hallucination_rate = 100
        support_rate       = 0
    elif supported_count > 0:
        support_rate       = round(supported_count / total_sentences * 100)
        hallucination_rate = 100 - support_rate
    else:
        support_rate       = 100
        hallucination_rate = 0

    return {
        "verdict":            "CÓ" if has_hallucination else "KHÔNG",
        "has_hallucination":  has_hallucination,
        "support_rate":       support_rate,
        "hallucination_rate": hallucination_rate,
        "total_sentences":    total_sentences,
        "supported_count":    supported_count if not has_hallucination else 0,
        "error_location":     error_location,
        "error_explanation":  error_explanation,
        "error_fix":          error_fix,
        "error_type":         error_type,
        "raw_output":         text,
    }


def run_check(document: str, summary: str) -> dict:
    ckpt = get_latest_checkpoint()
    if not ckpt:
        raise RuntimeError("Chưa có model. Hãy train trước ở tab Training.")
    try:
        import torch
    except ImportError as e:
        raise RuntimeError(
            "Thiếu thư viện torch cho Model Check. Hãy chạy setup.bat để cài dependencies."
        ) from e

    model, tokenizer = _get_model()
    sft_prompt       = _load_sft_prompt()

    input_text = f"{sft_prompt}\nBài báo:\n{document}\nBản tóm tắt:\n{summary}"
    prompt     = f"<|start_header_id|>:{input_text}\n<|end_header_id|>:"

    max_len = getattr(tokenizer, "model_max_length", 2048) or 2048
    inputs  = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=max_len)
    inputs  = {k: v.to(model.device) for k, v in inputs.items()}

    gen_cfg = model.generation_config
    gen_cfg.do_sample = False
    # Normalize sampling fields to safe defaults for greedy decoding.
    # Avoid None here because some transformers versions compare numeric values.
    if hasattr(gen_cfg, "temperature"):
        gen_cfg.temperature = 1.0
    if hasattr(gen_cfg, "top_p"):
        gen_cfg.top_p = 1.0
    if hasattr(gen_cfg, "top_k"):
        gen_cfg.top_k = 50
    # CPU inference can be slow; keep generation short for responsive UI.
    gen_cfg.max_new_tokens = 128
    gen_cfg.pad_token_id = tokenizer.eos_token_id
    if hasattr(gen_cfg, "eos_token_id"):
        gen_cfg.eos_token_id = tokenizer.eos_token_id

    try:
        with torch.no_grad():
            out = model.generate(
                **inputs,
                generation_config=gen_cfg,
            )
    except Exception as e:
        raise RuntimeError(f"Lỗi khi chạy Model Check: {e}") from e

    new_tokens = out[0][inputs["input_ids"].shape[1]:]
    response   = tokenizer.decode(new_tokens, skip_special_tokens=True)

    result = _parse_output(response, summary)
    result["checkpoint"]  = os.path.basename(ckpt)
    result["checkpoint_path"] = ckpt
    result["device"] = str(next(model.parameters()).device)
    return result
