"""
FastAPI backend for ThanhNien NLP hallucination detection pipeline.
Run: uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
"""
import os
import sys
import json
import asyncio
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.pipeline.article_loader import parse_article_text, load_articles
from backend.pipeline.summarizer import summarize
from backend.pipeline.hallucination_gen import generate_all_hallucinations, ERROR_TYPES
from backend.pipeline.voter import evaluate_summary, vote_sentence
from backend.pipeline.model_checker import run_check, get_latest_checkpoint
from backend.pipeline.dataset_builder import prepare_and_save, build_from_store
from backend.pipeline.dataset_store import (
    list_entries, get_entry, save_entry,
    update_hallucination_approval, set_entry_status,
    delete_entry,
)
from backend.config import THANHNIEN_DATASET_DIR, SFT_DATASET_DIR, CHECKPOINTS_DIR

app = FastAPI(title="ThanhNien NLP API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Training state ────────────────────────────────────────────────────────────
_training_state = {"status": "idle", "log": ""}
_dataset_state  = {"status": "idle", "log": ""}

# ── Global thread pool (keeps background jobs off the event loop) ─────────────
_executor = ThreadPoolExecutor(max_workers=2)

# ── Background job tracker ────────────────────────────────────────────────────
import uuid as _uuid
_jobs: dict[str, dict] = {}   # job_id → {status, total, done, failed, entries[]}

def _new_job(total: int) -> str:
    jid = str(_uuid.uuid4())[:8]
    _jobs[jid] = {"status": "running", "total": total, "done": 0, "failed": 0, "entries": []}
    return jid

def _job_tick(jid: str, entry_id: str | None):
    j = _jobs.get(jid)
    if not j: return
    if entry_id:
        j["done"] += 1
        j["entries"].append(entry_id)
    else:
        j["failed"] += 1
    if j["done"] + j["failed"] >= j["total"]:
        j["status"] = "done"

def _job_error(jid: str, msg: str):
    j = _jobs.get(jid)
    if j:
        j["status"] = "error"
        j["error"]  = msg


# ── Pydantic models ───────────────────────────────────────────────────────────

class ArticleRequest(BaseModel):
    text: str  # raw article body (or full text with header)


class SummarizeResponse(BaseModel):
    summary: str
    word_count: int


class HallucinationRequest(BaseModel):
    document: str
    summary: str


class VoteRequest(BaseModel):
    doc_context: str
    summary_sentence: str


class SaveToDatasetRequest(BaseModel):
    document: str
    summary: str
    hallucinations: dict
    find_support_result: list = []
    title: str = ""
    category: str = ""
    source: str = ""


class AddArticleRequest(BaseModel):
    text: str
    title: str = ""
    category: str = ""
    source: str = ""


class AddFolderRequest(BaseModel):
    files: list[dict]   # [{filename, text}, ...]


class ApprovalRequest(BaseModel):
    approved: bool | None   # True=approve, False=reject, None=reset


class StatusRequest(BaseModel):
    status: str  # "approved" | "rejected" | "pending"


class PipelineRequest(BaseModel):
    text: str


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"message": "ThanhNien NLP API is running"}


@app.post("/api/summarize", response_model=SummarizeResponse)
def api_summarize(req: ArticleRequest):
    parsed  = parse_article_text(req.text)
    body    = parsed["body"]
    summary = summarize(body)
    if summary is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "Không thể tạo tóm tắt. "
                "Bài báo có thể quá ngắn/dài (yêu cầu 300–1000 từ)."
            ),
        )
    return SummarizeResponse(summary=summary, word_count=len(summary.split()))


@app.post("/api/generate-hallucinations")
def api_generate_hallucinations(req: HallucinationRequest):
    results = generate_all_hallucinations(req.document, req.summary)
    # Format for frontend
    output = []
    for key, val in results.items():
        output.append({
            "error_type_key":   key,
            "error_type_label": ERROR_TYPES[key]["label"],
            "result":           val,
        })
    return {"hallucinations": output}


@app.post("/api/vote")
def api_vote(req: VoteRequest):
    result = vote_sentence(req.doc_context, req.summary_sentence)
    return result


@app.post("/api/run-pipeline")
def api_run_pipeline(req: PipelineRequest):
    """Run the full pipeline on a single article."""
    parsed  = parse_article_text(req.text)
    document = parsed["body"]

    # Step 1: summarize
    summary = summarize(document)
    if summary is None:
        raise HTTPException(
            status_code=422,
            detail="Không thể tạo tóm tắt. Kiểm tra độ dài bài báo (300–1000 từ).",
        )

    # Step 2: generate hallucinations
    hallucinations = generate_all_hallucinations(document, summary)

    # Step 3: evaluate original summary
    evaluation = evaluate_summary(document, summary)

    return {
        "document":      document,
        "summary":       summary,
        "hallucinations": {
            k: {
                "label":  ERROR_TYPES[k]["label"],
                "result": v,
            }
            for k, v in hallucinations.items()
        },
        "evaluation": evaluation,
    }


# ── Dataset store endpoints ───────────────────────────────────────────────────

@app.post("/api/dataset/save")
def api_dataset_save(req: SaveToDatasetRequest):
    """Save a pipeline result to the hallucination dataset."""
    entry = save_entry(
        document=req.document,
        summary=req.summary,
        hallucinations=req.hallucinations,
        find_support_result=req.find_support_result,
        title=req.title,
        category=req.category,
        source=req.source,
    )
    return {"id": entry["id"], "status": entry["status"]}


@app.get("/api/dataset/list")
def api_dataset_list():
    return {"entries": list_entries()}


@app.get("/api/dataset/jobs")
def api_dataset_jobs():
    return {"jobs": _jobs}


@app.get("/api/dataset/jobs/{jid}")
def api_dataset_job(jid: str):
    j = _jobs.get(jid)
    if not j:
        raise HTTPException(status_code=404, detail="Job không tồn tại.")
    return j


@app.get("/api/dataset/{entry_id}")
def api_dataset_get(entry_id: str):
    entry = get_entry(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry không tồn tại.")
    return entry


@app.patch("/api/dataset/{entry_id}/hallucination/{error_type_key}")
def api_dataset_approve_hallucination(
    entry_id: str, error_type_key: str, req: ApprovalRequest
):
    entry = update_hallucination_approval(entry_id, error_type_key, req.approved)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry hoặc error type không tồn tại.")
    return {"id": entry_id, "status": entry["status"],
            "hallucinations": {k: v["approved"] for k, v in entry["hallucinations"].items()}}


@app.patch("/api/dataset/{entry_id}/status")
def api_dataset_set_status(entry_id: str, req: StatusRequest):
    entry = set_entry_status(entry_id, req.status)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry không tồn tại.")
    return {"id": entry_id, "status": entry["status"]}


@app.delete("/api/dataset/{entry_id}")
def api_dataset_delete(entry_id: str):
    if not delete_entry(entry_id):
        raise HTTPException(status_code=404, detail="Entry không tồn tại.")
    return {"deleted": entry_id}


def _run_regenerate(entry_id: str, jid: str):
    """Background worker: re-run pipeline for a single existing entry."""
    from backend.pipeline.dataset_store import _save_entry_file, _update_index_status
    try:
        entry = get_entry(entry_id)
        if not entry:
            _job_tick(jid, None)
            return

        doc     = entry["document"]
        summary = entry["summary"]

        hallucs = generate_all_hallucinations(doc, summary)
        eval_r  = evaluate_summary(doc, summary)

        for key, val in hallucs.items():
            label  = ERROR_TYPES[key]["label"]
            result = val if isinstance(val, dict) else None
            entry["hallucinations"][key] = {
                "label":    label,
                "result":   result,
                "approved": None,
            }

        entry["find_support_result"] = eval_r.get("sentences", [])
        entry["status"] = "pending"
        _save_entry_file(entry)
        _update_index_status(entry_id, "pending")
        _job_tick(jid, entry_id)
    except Exception as e:
        print(f"[regenerate] {entry_id} error: {e}")
        _job_tick(jid, None)


@app.post("/api/dataset/{entry_id}/regenerate")
def api_dataset_regenerate(entry_id: str):
    """Queue re-generation of hallucinations for an existing entry (background)."""
    if not get_entry(entry_id):
        raise HTTPException(status_code=404, detail="Entry không tồn tại.")
    jid = _new_job(1)
    _executor.submit(_run_regenerate, entry_id, jid)
    return {"job_id": jid, "entry_id": entry_id}


@app.post("/api/dataset/build-sft")
def api_build_sft():
    """Build SFT JSONL from all approved entries."""
    stats = build_from_store()
    return stats


# ── Background add jobs ───────────────────────────────────────────────────────

def _run_add_one(text: str, title: str, category: str, source: str, jid: str):
    """Worker: pipeline → save. Called in thread pool."""
    try:
        parsed  = parse_article_text(text)
        doc     = parsed["body"]
        summary = summarize(doc)
        if not summary:
            _job_tick(jid, None)
            return
        hallucs = generate_all_hallucinations(doc, summary)
        eval_r  = evaluate_summary(doc, summary)
        entry   = save_entry(
            document=doc, summary=summary,
            hallucinations={
                k: {"label": v.get("label", k) if isinstance(v, dict) else k,
                    "result": v.get("result") if isinstance(v, dict) else v}
                for k, v in hallucs.items()
            },
            find_support_result=eval_r.get("sentences", []),
            title=title, category=category, source=source,
        )
        _job_tick(jid, entry["id"])
    except Exception as e:
        print(f"[add_job] error: {e}")
        _job_tick(jid, None)


@app.post("/api/dataset/add")
def api_dataset_add(req: AddArticleRequest):
    """Queue single article for background pipeline + save."""
    jid = _new_job(1)
    _executor.submit(_run_add_one, req.text, req.title, req.category, req.source, jid)
    return {"job_id": jid, "total": 1}


@app.post("/api/dataset/add-folder")
def api_dataset_add_folder(req: AddFolderRequest):
    """Queue multiple articles (folder) for background processing."""
    files = [f for f in req.files if f.get("text", "").strip()]
    if not files:
        raise HTTPException(status_code=400, detail="Không có file hợp lệ.")
    jid = _new_job(len(files))

    def _run_all():
        # Sequential (max_workers=1) to avoid Groq TPM spikes
        for f in files:
            _run_add_one(
                f["text"],
                f.get("filename", ""),
                f.get("category", ""),
                "",
                jid,
            )

    _executor.submit(_run_all)
    return {"job_id": jid, "total": len(files)}


# ── Dataset building (batch from ThanhNien corpus) ────────────────────────────

def _process_one_article(art: dict) -> dict | None:
    """Process a single article through the full pipeline. Returns None on failure."""
    label = f"{art.get('category','?')}/{os.path.basename(art.get('filepath','?'))}"
    try:
        doc = art["body"]
        print(f"[dataset] {label} — summarizing ({len(doc.split())} words)…")
        summary = summarize(doc)
        if not summary:
            print(f"[dataset] {label} — summarize returned None (word count or API fail)")
            return None

        print(f"[dataset] {label} — generating hallucinations…")
        hallucs = generate_all_hallucinations(doc, summary)

        print(f"[dataset] {label} — evaluating…")
        eval_r  = evaluate_summary(doc, summary)

        print(f"[dataset] {label} — DONE ✓")
        return {
            "id":                  label,
            "document":            doc,
            "summary":             summary,
            "find_support_result": eval_r.get("sentences", []),
            "hallucinations":      hallucs,
        }
    except Exception as e:
        print(f"[dataset] {label} — FAILED: {e}")
        return None


def _build_dataset_task():
    global _dataset_state
    _dataset_state = {"status": "running", "log": "Đang tải bài báo…"}
    try:
        articles_raw = load_articles(THANHNIEN_DATASET_DIR)[:20]
        total = len(articles_raw)
        _dataset_state["log"] = f"Đã tải {total} bài báo. Đang xử lý…"

        processed = []
        done_count = 0

        # 1 worker = sequential; avoids Groq free-tier TPM (6000/min) spikes
        with ThreadPoolExecutor(max_workers=1) as pool:
            futures = {pool.submit(_process_one_article, art): art for art in articles_raw}
            for fut in as_completed(futures):
                done_count += 1
                result = fut.result()
                if result:
                    processed.append(result)
                _dataset_state["log"] = (
                    f"Đã xử lý {done_count}/{total} bài "
                    f"({len(processed)} thành công)…"
                )

        stats = prepare_and_save(processed)
        _dataset_state = {
            "status": "done",
            "log": (
                f"Hoàn thành! {len(processed)}/{total} bài thành công. "
                f"Train={stats['train']}, Valid={stats['valid']}, Test={stats['test']}"
            ),
        }
    except Exception as e:
        _dataset_state = {"status": "error", "log": str(e)}


@app.post("/api/build-dataset")
def api_build_dataset(background_tasks: BackgroundTasks):
    if _dataset_state["status"] == "running":
        raise HTTPException(status_code=409, detail="Dataset build đang chạy.")
    background_tasks.add_task(_build_dataset_task)
    return {"message": "Dataset build đã bắt đầu."}


@app.get("/api/dataset-status")
def api_dataset_status():
    return _dataset_state


# ── Training ──────────────────────────────────────────────────────────────────

def _training_task():
    global _training_state
    _training_state = {"status": "running", "log": "Đang khởi động training…\n"}
    try:
        proc = subprocess.Popen(
            [sys.executable, "-X", "utf8", "-m", "backend.training.run_training"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,   # merge stderr into stdout
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONUTF8": "1"},
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        )
        log_lines: list[str] = []
        for line in proc.stdout:
            line = line.rstrip()
            if not line:
                continue
            log_lines.append(line)
            # Keep last 60 lines so the frontend doesn't get flooded
            if len(log_lines) > 60:
                log_lines = log_lines[-60:]
            _training_state["log"] = "\n".join(log_lines)

        proc.wait()
        if proc.returncode == 0:
            _training_state["status"] = "done"
        else:
            _training_state["status"] = "error"
    except Exception as e:
        _training_state = {"status": "error", "log": str(e)}


@app.post("/api/start-training")
def api_start_training(background_tasks: BackgroundTasks):
    if _training_state["status"] == "running":
        raise HTTPException(status_code=409, detail="Training đang chạy.")
    train_file = os.path.join(SFT_DATASET_DIR, "sft_train.jsonl")
    if not os.path.exists(train_file):
        raise HTTPException(
            status_code=400,
            detail="Chưa có dataset. Hãy build dataset trước.",
        )
    background_tasks.add_task(_training_task)
    return {"message": "Training đã bắt đầu."}


@app.get("/api/training-status")
def api_training_status():
    return _training_state


# ── Model check ───────────────────────────────────────────────────────────────

class ModelCheckRequest(BaseModel):
    document: str
    summary:  str


@app.get("/api/model/info")
def api_model_info():
    import os
    ckpt = get_latest_checkpoint()
    if not ckpt:
        return {"available": False, "checkpoint": None}
    mtime = os.path.getmtime(ckpt)
    import datetime
    return {
        "available":   True,
        "checkpoint":  os.path.basename(ckpt),
        "path":        ckpt,
        "trained_at":  datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M"),
    }


@app.post("/api/model/check")
def api_model_check(req: ModelCheckRequest):
    try:
        result = run_check(req.document, req.summary)
        return result
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
