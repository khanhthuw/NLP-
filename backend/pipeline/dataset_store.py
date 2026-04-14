"""
JSON-based storage for the hallucination dataset.

Structure:
  data/processed/hallucinations/
      index.json          ← list of {id, title, category, status, created_at}
      <id>.json           ← full entry per article
"""
import os
import json
import uuid
from datetime import datetime, timezone

from backend.config import HALLUCINATIONS_DIR

INDEX_PATH = os.path.join(HALLUCINATIONS_DIR, "index.json")


# ── helpers ───────────────────────────────────────────────────────────────────

def _ensure_dir():
    os.makedirs(HALLUCINATIONS_DIR, exist_ok=True)


def _load_index() -> list[dict]:
    _ensure_dir()
    if not os.path.exists(INDEX_PATH):
        return []
    with open(INDEX_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_index(index: list[dict]):
    _ensure_dir()
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)


def _entry_path(entry_id: str) -> str:
    return os.path.join(HALLUCINATIONS_DIR, f"{entry_id}.json")


# ── public API ────────────────────────────────────────────────────────────────

def list_entries() -> list[dict]:
    """Return the index (lightweight — no document body)."""
    return _load_index()


def get_entry(entry_id: str) -> dict | None:
    path = _entry_path(entry_id)
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_entry(
    document: str,
    summary: str,
    hallucinations: dict,
    find_support_result: list,
    title: str = "",
    category: str = "",
    source: str = "",
) -> dict:
    """
    Create a new entry (status=pending) and add it to the index.
    Returns the saved entry.
    """
    _ensure_dir()
    entry_id  = str(uuid.uuid4())[:8]
    now       = datetime.now(timezone.utc).isoformat()

    # Each hallucination slot gets its own approval state
    hallu_with_status = {}
    for key, val in hallucinations.items():
        hallu_with_status[key] = {
            "label":    val.get("label", key) if isinstance(val, dict) else key,
            "result":   val.get("result") if isinstance(val, dict) else val,
            "approved": None,   # None=pending, True=approved, False=rejected
        }

    entry = {
        "id":                  entry_id,
        "title":               title,
        "category":            category,
        "source":              source,
        "document":            document,
        "summary":             summary,
        "hallucinations":      hallu_with_status,
        "find_support_result": find_support_result,
        "created_at":          now,
        "status":              "pending",   # pending | approved | rejected
    }

    with open(_entry_path(entry_id), "w", encoding="utf-8") as f:
        json.dump(entry, f, ensure_ascii=False, indent=2)

    index = _load_index()
    index.append({
        "id":         entry_id,
        "title":      title or document[:60].replace("\n", " "),
        "category":   category,
        "status":     "pending",
        "created_at": now,
    })
    _save_index(index)
    return entry


def update_hallucination_approval(
    entry_id: str,
    error_type_key: str,
    approved: bool | None,
) -> dict | None:
    """Approve/reject a single hallucination slot. Returns updated entry."""
    entry = get_entry(entry_id)
    if not entry:
        return None
    if error_type_key not in entry["hallucinations"]:
        return None

    entry["hallucinations"][error_type_key]["approved"] = approved

    # Recompute overall status
    approvals = [v["approved"] for v in entry["hallucinations"].values()]
    if all(a is False for a in approvals):
        entry["status"] = "rejected"
    elif all(a is True for a in approvals):
        entry["status"] = "approved"
    else:
        entry["status"] = "pending"

    _save_entry_file(entry)
    _update_index_status(entry_id, entry["status"])
    return entry


def set_entry_status(entry_id: str, status: str) -> dict | None:
    """Set overall status and sync individual hallucination approvals."""
    entry = get_entry(entry_id)
    if not entry:
        return None
    entry["status"] = status
    # Sync per-hallucination approvals so build_from_store picks them up
    if status == "approved":
        for slot in entry["hallucinations"].values():
            slot["approved"] = True
    elif status == "rejected":
        for slot in entry["hallucinations"].values():
            slot["approved"] = False
    elif status == "pending":
        for slot in entry["hallucinations"].values():
            if slot["approved"] is not None:
                slot["approved"] = None
    _save_entry_file(entry)
    _update_index_status(entry_id, status)
    return entry


def delete_entry(entry_id: str) -> bool:
    path = _entry_path(entry_id)
    if not os.path.exists(path):
        return False
    os.remove(path)
    index = [e for e in _load_index() if e["id"] != entry_id]
    _save_index(index)
    return True


def get_approved_entries() -> list[dict]:
    """Return full entries whose status is 'approved'."""
    index   = _load_index()
    results = []
    for meta in index:
        if meta["status"] == "approved":
            entry = get_entry(meta["id"])
            if entry:
                results.append(entry)
    return results


# ── internal ──────────────────────────────────────────────────────────────────

def _save_entry_file(entry: dict):
    with open(_entry_path(entry["id"]), "w", encoding="utf-8") as f:
        json.dump(entry, f, ensure_ascii=False, indent=2)


def _update_index_status(entry_id: str, status: str):
    index = _load_index()
    for item in index:
        if item["id"] == entry_id:
            item["status"] = status
            break
    _save_index(index)
