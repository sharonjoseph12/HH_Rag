"""
Day 1 Verification Suite:
Validates JSONL line counts, Devanagari Unicode script integrity, and executes all 3 chunking strategies on real passages.
"""

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from chunking.passage_native import chunk_passage_native
from chunking.sentence_window import chunk_sentence_window
from chunking.semantic import chunk_semantic


def has_devanagari(text: str) -> bool:
    """Check if text contains characters in the Devanagari Unicode block (U+0900 to U+097F)."""
    return any("\u0900" <= ch <= "\u097f" for ch in text)


def verify():
    print("\n=======================================================")
    print("           HH GOA 2026 — DAY 1 VERIFICATION            ")
    print("=======================================================")
    
    total_docs = 0
    all_passed = True
    
    for lang in config.LANGUAGES:
        fpath = config.DATA_DIR / f"corpus_{lang}.jsonl"
        if not fpath.exists():
            # Check processed subfolder fallback
            fpath_alt = config.PROCESSED_DATA_DIR / f"corpus_{lang}.jsonl"
            if fpath_alt.exists():
                fpath = fpath_alt
            else:
                print(f"[FAIL] Missing corpus file for '{lang}': {fpath}")
                all_passed = False
                continue
                
        line_count = 0
        first_doc = None
        has_script_error = False
        
        with open(fpath, "r", encoding="utf-8") as f:
            for line in f:
                line_count += 1
                if line_count <= 3:
                    doc = json.loads(line.strip())
                    if not first_doc:
                        first_doc = doc
                    # Script check for Hindi & Marathi
                    if lang in ["hi", "mr"] and not has_devanagari(doc.get("text", "")):
                        has_script_error = True
                        
        size_mb = fpath.stat().st_size / (1024 * 1024)
        total_docs += line_count
        
        if line_count < config.TARGET_CORPUS_SIZE * 0.9:
            print(f"[FAIL] {lang.upper()} count ({line_count:,}) is below target ({config.TARGET_CORPUS_SIZE:,})")
            all_passed = False
            continue
            
        if has_script_error:
            print(f"[FAIL] {lang.upper()} sample rows missing Devanagari characters (encoding corruption)")
            all_passed = False
            continue
            
        # Test Chunking Strategies on sample row
        assert first_doc is not None, "No data parsed"
        native_chunks = chunk_passage_native(first_doc)
        sw_chunks = chunk_sentence_window(first_doc)
        sem_chunks = chunk_semantic(first_doc)
        
        print(f"[{lang.upper()}] PASS: {line_count:,} passages ({size_mb:.1f} MB)")
        print(f"       Sample preview: \"{first_doc['text'][:65]}...\"")
        print(f"       Chunking matrix: Native={len(native_chunks)} | Window={len(sw_chunks)} | Semantic={len(sem_chunks)}")
        
    print("-------------------------------------------------------")
    if all_passed:
        print(f"STATUS: ALL DAY 1 CRITERIA MET. Total {total_docs:,} passages verified.")
        print("READY: Commit data/*.jsonl and hand off for Day 2 Colab GPU embedding generation.")
    else:
        print("STATUS: Verification issues found. Review failures above.")
        
    return all_passed


if __name__ == "__main__":
    verify()
