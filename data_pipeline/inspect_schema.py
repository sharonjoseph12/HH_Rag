"""
Schema probe script using hf_hub_download.
Reads first row of parquet file locally in milliseconds.
"""

import sys
from pathlib import Path
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config

PARQUET_FILE_MAP = {
    "en": "train/hintrain.parquet",
    "hi": "train/hintrain.parquet",
    "mr": "train/martrain.parquet",
}

def probe(lang: str = "hi"):
    rel_path = PARQUET_FILE_MAP.get(lang, "train/hintrain.parquet")
    print(f"Downloading/loading local cache for {rel_path}...")
    
    local_path = hf_hub_download(
        repo_id="ai4bharat/MSMARCO-XI",
        filename=rel_path,
        repo_type="dataset",
        token=config.HF_TOKEN if config.HF_TOKEN else None
    )
    
    print(f"Cache Path: {local_path}")
    pf = pq.ParquetFile(local_path)
    
    print(f"Total Rows: {pf.metadata.num_rows:,}")
    print(f"Total Row Groups: {pf.num_row_groups}")
    
    batch = next(pf.iter_batches(batch_size=1))
    sample = batch.to_pylist()[0]
    
    print("\n--- SAMPLE ROW KEYS ---")
    print(list(sample.keys()))
    print("\n--- SAMPLE ROW CONTENT ---")
    for k, v in sample.items():
        if isinstance(v, dict):
            print(f"{k}: dict with keys {list(v.keys())}")
            for sub_k, sub_v in v.items():
                if isinstance(sub_v, list):
                    sample_item = sub_v[0] if sub_v else "EMPTY"
                    print(f"  {sub_k}: list of {len(sub_v)} items (sample: {str(sample_item)[:80]}...)")
                else:
                    print(f"  {sub_k}: {sub_v}")
        elif isinstance(v, list):
            sample_item = v[0] if v else "EMPTY"
            print(f"{k}: list of {len(v)} items (sample: {str(sample_item)[:80]}...)")
        else:
            print(f"{k}: {str(v)[:100]}")
            
    return sample

if __name__ == "__main__":
    lang = sys.argv[1] if len(sys.argv) > 1 else "hi"
    probe(lang)
