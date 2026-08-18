"""
Day 1 Production Corpus Builder (Rock-Solid HF Hub Download):
Uses official hf_hub_download to cache Parquet files locally with progress bar,
then reads row batches with PyArrow at disk speed to extract 50k passages per language.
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
    "en": "train/hintrain.parquet",
    "hi": "train/hintrain.parquet",
    "mr": "train/martrain.parquet",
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


def build_corpus(lang_code: str, target_size: int = config.TARGET_CORPUS_SIZE):
    out_file = config.DATA_DIR / f"corpus_{lang_code}.jsonl"
    rel_path = PARQUET_FILE_MAP.get(lang_code, "train/hintrain.parquet")
    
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
    
    with open(out_file, "w", encoding="utf-8") as f_out:
        with tqdm(total=target_size, desc=f"Building {lang_code.upper()} Corpus", unit="passages") as pbar:
            for batch in parquet_file.iter_batches(batch_size=1000):
                rows = batch.to_pylist()
                
                for row in rows:
                    query_id = str(row.get("query_id") or row.get("id") or "")
                    passages = extract_passages(row, lang_code)
                    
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
        build_corpus(l, args.target_passages)


if __name__ == "__main__":
    main()
