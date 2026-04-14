"""
Offline SFT training using TRL / SFTTrainer.
Run: python -m backend.training.run_training
"""
import os
import sys
import argparse

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.config import BASE_MODEL_FOR_TRAINING, SFT_DATASET_DIR, CHECKPOINTS_DIR


def parse_args():
    p = argparse.ArgumentParser(description="SFT training for hallucination detection")
    p.add_argument("--model",      default=BASE_MODEL_FOR_TRAINING)
    p.add_argument("--train_file", default=os.path.join(SFT_DATASET_DIR, "sft_train.jsonl"))
    p.add_argument("--valid_file", default=os.path.join(SFT_DATASET_DIR, "sft_valid.jsonl"))
    p.add_argument("--output_dir", default=CHECKPOINTS_DIR)
    p.add_argument("--epochs",     type=int,   default=3)
    p.add_argument("--batch_size", type=int,   default=4)
    p.add_argument("--lr",         type=float, default=2e-5)
    p.add_argument("--max_len",    type=int,   default=2048)
    return p.parse_args()


def main():
    args = parse_args()

    try:
        from datasets import Dataset
        from trl import SFTTrainer, SFTConfig
        from transformers import AutoTokenizer, AutoModelForCausalLM
        import jsonlines
        import torch
    except ImportError as e:
        print(f"Missing dependency: {e}")
        print("Install with: pip install trl transformers datasets torch jsonlines")
        sys.exit(1)

    print(f"Loading model: {args.model}")
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    tokenizer.model_max_length = args.max_len   # controls truncation length
    model     = AutoModelForCausalLM.from_pretrained(
        args.model,
        dtype=torch.bfloat16 if torch.cuda.is_available() else torch.float32,
        device_map="auto",
    )

    def load_jsonl(path):
        with jsonlines.open(path) as reader:
            return list(reader)

    print(f"Loading train data: {args.train_file}")
    train_records = load_jsonl(args.train_file)
    print(f"Loading valid data: {args.valid_file}")
    valid_records = load_jsonl(args.valid_file) if os.path.exists(args.valid_file) else []

    if not train_records:
        print("ERROR: sft_train.jsonl is empty — rebuild the SFT dataset first (Dataset tab → Build SFT).")
        sys.exit(1)
    print(f"Train: {len(train_records)} samples, Valid: {len(valid_records)} samples")

    train_dataset = Dataset.from_list(train_records)
    valid_dataset = Dataset.from_list(valid_records) if valid_records else None

    has_eval = valid_dataset is not None and len(valid_dataset) > 0

    sft_config = SFTConfig(
        output_dir=args.output_dir,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size if has_eval else 1,
        learning_rate=args.lr,
        dataset_text_field="text",
        logging_steps=10,
        eval_strategy="epoch" if has_eval else "no",
        # Avoid intermediate checkpoints: safetensors serialization can spike RAM on CPU.
        save_strategy="no",
        load_best_model_at_end=False,
        dataloader_pin_memory=torch.cuda.is_available(),
        bf16=torch.cuda.is_available(),
        fp16=False,
        report_to="none",
    )

    # trl >= 0.12 renamed tokenizer → processing_class
    import trl as _trl
    _trl_ver = tuple(int(x) for x in _trl.__version__.split(".")[:2])
    trainer_kwargs = dict(
        model=model,
        args=sft_config,
        train_dataset=train_dataset,
    )
    if has_eval:
        trainer_kwargs["eval_dataset"] = valid_dataset
    if _trl_ver >= (0, 12):
        trainer_kwargs["processing_class"] = tokenizer
    else:
        trainer_kwargs["tokenizer"] = tokenizer

    trainer = SFTTrainer(**trainer_kwargs)

    print("Starting training…")
    trainer.train()
    final_dir = os.path.join(args.output_dir, "final")
    os.makedirs(final_dir, exist_ok=True)
    trainer.model.save_pretrained(
        final_dir,
        safe_serialization=False,   # avoid safetensors RAM spikes on low-memory machines
        max_shard_size="500MB",
    )
    tokenizer.save_pretrained(final_dir)
    print(f"Model saved to: {final_dir}")


if __name__ == "__main__":
    main()
