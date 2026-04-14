import os
from dotenv import load_dotenv

load_dotenv()

# ── Groq API ────────────────────────────────────────────────────────────────
GROQ_API_KEY  = os.getenv("GROQ_API_KEY", "")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# ── Models ───────────────────────────────────────────────────────────────────
SUMMARIZE_MODEL = "llama-3.1-8b-instant"        # 500k TPD free tier

VOTER_MODELS = [
    {"name": "llama-3.1-8b-instant",                      "revise": False},  # 500k TPD
    {"name": "meta-llama/llama-4-scout-17b-16e-instruct", "revise": False},  # separate quota
    {"name": "qwen/qwen3-32b",                            "revise": False},  # separate quota
]

HALLUCINATION_MODEL = "llama-3.1-8b-instant"   # 500k TPD free tier

# ── Article filter ───────────────────────────────────────────────────────────
MIN_WORDS = 300
MAX_WORDS = 1000

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR      = os.path.join(BASE_DIR, "data")
ARTICLES_DIR  = os.path.join(DATA_DIR, "articles")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")

SUMMARIES_DIR      = os.path.join(PROCESSED_DIR, "summaries")
HALLUCINATIONS_DIR = os.path.join(PROCESSED_DIR, "hallucinations")
SFT_DATASET_DIR    = os.path.join(PROCESSED_DIR, "sft_dataset")
CHECKPOINTS_DIR    = os.path.join(PROCESSED_DIR, "checkpoints")

THANHNIEN_DATASET_DIR = os.path.join(
    os.path.dirname(BASE_DIR), "ThanhNien_Dataset_ToanBo"
)

PROMPTS_DIR = os.path.join(BASE_DIR, "backend", "training", "prompts")

# ── Training ─────────────────────────────────────────────────────────────────
BASE_MODEL_FOR_TRAINING = "Qwen/Qwen2.5-1.5B-Instruct"
