"""
Day 1 Production Corpus Builder (Rock-Solid HF Hub Download):
Uses official hf_hub_download to cache Parquet files locally with progress bar,
then reads row batches with PyArrow at disk speed to extract 50k passages per language.

Additionally extracts the REAL MS MARCO queries + gold answers for every language,
saving them to `queries_{lang}.jsonl` so benchmarks and the RAG evaluation harness
measure honest retrieval quality (MRR@10 / Recall@k / faithfulness) — never
passage-fragment echoes.
"""

import argparse
import hashlib
import json
import sys
import unicodedata
from pathlib import Path
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download
from tqdm import tqdm

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config

PARQUET_FILE_MAP = {
    "en": "train/hintrain.parquet",          # English passages from the shared stream
    "hi": "train/hintrain.parquet",
    "mr": "train/martrain.parquet",
    "as": "train/asmtrain.parquet",
    "bn": "train/bentrain.parquet",
    "gu": "train/gujtrain.parquet",
    "kn": "train/kantrain.parquet",
    "ml": "train/maltrain.parquet",
    "ne": "train/neptrain.parquet",
    "or": "train/oritrain.parquet",
    "pa": "train/pantrain.parquet",
    "sa": "train/santrain.parquet",
    "ta": "train/tamtrain.parquet",
    "te": "validation/telval.parquet",
    "ur": "train/urdtrain.parquet",
}


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", str(text))
    return " ".join(text.split()).strip()


def extract_passages(row: dict, lang_code: str) -> list[str]:
    passages_obj = row.get("passages")
    extracted = []

    if isinstance(passages_obj, dict):
        if lang_code == "en":
            raw = passages_obj.get("English_passages") or passages_obj.get("passage_text") or []
        else:
            raw = (
                passages_obj.get("Translated_passages")
                or passages_obj.get("translated_passages")
                or passages_obj.get("English_passages")
                or []
            )
        if isinstance(raw, list):
            extracted.extend(raw)
        elif isinstance(raw, str):
            extracted.append(raw)
    elif isinstance(passages_obj, list):
        extracted.extend(passages_obj)
    elif isinstance(passages_obj, str):
        extracted.append(passages_obj)
    else:
        direct = row.get("passage") or row.get("text")
        if direct:
            extracted.append(str(direct))

    return extracted


def extract_query(row: dict, lang_code: str) -> str:
    if lang_code == "en":
        return clean_text(row.get("Eng_Query") or row.get("query") or "")
    return clean_text(row.get("query") or row.get("Eng_Query") or "")


def extract_answer(row: dict, lang_code: str) -> str:
    if lang_code == "en":
        return clean_text(row.get("Eng_Answer") or row.get("Answer") or "")
    return clean_text(row.get("Answer") or row.get("Eng_Answer") or "")


def selected_passage_indices(row: dict) -> list[int]:
    """Indices of passages marked is_selected=1 for this query."""
    passages_obj = row.get("passages")
    if not isinstance(passages_obj, dict):
        return []
    sel = passages_obj.get("is_selected") or []
    if isinstance(sel, list):
        return [i for i, v in enumerate(sel) if v in (1, True, "1", 1.0)]
    return []


def build_corpus(lang_code: str, target_size: int = config.TARGET_CORPUS_SIZE, resume: bool = True):
    out_file = config.DATA_DIR / f"corpus_{lang_code}.jsonl"
    query_file = config.DATA_DIR / f"queries_{lang_code}.jsonl"
    rel_path = PARQUET_FILE_MAP.get(lang_code, "train/hintrain.parquet")

    if resume and out_file.exists() and query_file.exists():
        done_count = sum(1 for _ in open(out_file, "r", encoding="utf-8"))
        if done_count >= target_size:
            print(f"[{lang_code.upper()}] Already complete ({done_count:,} passages) — skipping")
            return

    print(f"\n=======================================================")
    print(f"[{lang_code.upper()}] Fetching dataset file: {rel_path}")
    print(f"=======================================================")

    local_parquet_path = hf_hub_download(
        repo_id="ai4bharat/MSMARCO-XI",
        filename=rel_path,
        repo_type="dataset",
        token=config.HF_TOKEN if config.HF_TOKEN else None
    )

    print(f"[{lang_code.upper()}] Local file ready: {local_parquet_path}")
    print(f"[{lang_code.upper()}] Extracting {target_size:,} passages -> {out_file}")

    parquet_file = pq.ParquetFile(local_parquet_path)
    seen_hashes = set()
    saved_count = 0
    query_skipped = 0

    with open(out_file, "w", encoding="utf-8") as f_out, \
         open(query_file, "w", encoding="utf-8") as f_q:
        with tqdm(total=target_size, desc=f"Building {lang_code.upper()} Corpus", unit="passages") as pbar:
            for batch in parquet_file.iter_batches(batch_size=1000):
                rows = batch.to_pylist()

                for row in rows:
                    query_id = str(row.get("query_id") or row.get("id") or "")
                    passages = extract_passages(row, lang_code)

                    # Persist REAL queries + gold answers for eval/benchmark
                    q_text = extract_query(row, lang_code)
                    if q_text:
                        rel_idx = selected_passage_indices(row)
                        rel_texts = [clean_text(passages[i]) for i in rel_idx if i < len(passages)]
                        rel_texts = [t for t in rel_texts if len(t.split()) >= 5]
                        if rel_texts:
                            q_rec = {
                                "query_id": query_id,
                                "lang": lang_code,
                                "query": q_text,
                                "answer": extract_answer(row, lang_code),
                                "rel_passages": rel_texts[:3],
                            }
                            f_q.write(json.dumps(q_rec, ensure_ascii=False) + "\n")
                        else:
                            query_skipped += 1

                    for idx, p in enumerate(passages):
                        cleaned = clean_text(p)
                        words = cleaned.split()

                        if len(words) < 5 or len(words) > 400:
                            continue

                        chash = hashlib.md5(cleaned.encode("utf-8")).hexdigest()
                        if chash in seen_hashes:
                            continue

                        seen_hashes.add(chash)
                        saved_count += 1

                        record = {
                            "doc_id": f"{lang_code}_{query_id}_{idx:02d}_{saved_count:06d}",
                            "lang": lang_code,
                            "text": cleaned,
                            "token_count": len(words),
                            "hash": chash
                        }
                        f_out.write(json.dumps(record, ensure_ascii=False) + "\n")
                        pbar.update(1)

                        if saved_count >= target_size:
                            break

                    if saved_count >= target_size:
                        break

                if saved_count >= target_size:
                    break

    print(f"[{lang_code.upper()}] Done: {saved_count:,} passages -> {out_file}")
    return saved_count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=config.LANGUAGES + ["all"], default="all")
    parser.add_argument("--target-passages", type=int, default=config.TARGET_CORPUS_SIZE)
    args = parser.parse_args()

    langs = config.LANGUAGES if args.lang == "all" else [args.lang]
    for l in langs:
        build_corpus(l, args.target_passages, resume=True)


if __name__ == "__main__":
    main()
