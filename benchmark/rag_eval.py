"""
HH Goa 2026 — RAG Quality Evaluation Harness.

Proves ANSWER QUALITY, not just speed. Evaluates against the REAL MS MARCO
queries + gold relevant passages + gold answers extracted at corpus build time:

    Recall@10   — fraction of gold passages retrieved in top-10 (hybrid RRF)
    MRR@10      — mean reciprocal rank of first gold passage
    Faithfulness— lexical grounding of the synthesized answer in retrieved evidence
    Gold Overlap— lexical agreement between synthesized answer and gold answer

Usage:
    python -m benchmark.rag_eval [max_queries_per_lang]
"""

import asyncio
import json
import sys
from pathlib import Path
from collections import defaultdict
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from retrieval.embed import get_embedder
from retrieval.index_faiss import get_index_manager
from retrieval.rerank import HybridBM25Index, reciprocal_rank_fusion
from pipeline.orchestrator import get_orchestrator
from pipeline.schemas import QueryRequest
from guardrails.post_generation import verify_grounding


def jaccard_overlap(a: str, b: str) -> float:
    wa = set(a.lower().split())
    wb = set(b.lower().split())
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def load_queries(lang: str) -> list[dict]:
    qp = config.DATA_DIR / f"queries_{lang}.jsonl"
    if not qp.exists():
        return []
    out = []
    with open(qp, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                out.append(json.loads(line))
    return out


def retrieve_top_k(embedder, index_manager, bm25_manager, query: str, lang: str, k: int = 10):
    qvec = embedder.encode_queries(query)
    dense = index_manager.search(qvec, lang_code=lang, top_k=k)
    sparse = bm25_manager.search_bm25(query, lang_code=lang, top_k=k)
    fused = reciprocal_rank_fusion(dense, sparse, k=60, top_n=k)
    return fused


def passage_hit(chunk_text: str, gold_texts: list[str], threshold: float = 0.80) -> bool:
    for gt in gold_texts:
        if chunk_text == gt or jaccard_overlap(chunk_text, gt) >= threshold:
            return True
    return False


async def run_eval(max_queries_per_lang: int = 50):
    print("\n" + "=" * 72)
    print("   HH GOA 2026 — RAG QUALITY EVALUATION (MRR@10 / Recall@10 / Faithfulness)")
    print("=" * 72)

    embedder = get_embedder()
    index_manager = get_index_manager()
    bm25_manager = HybridBM25Index()
    orchestrator = get_orchestrator()

    for lang in config.LANGUAGES:
        index_manager.load_index(lang)
        bm25_manager.load_bm25(lang)

    per_lang = {}
    totals = defaultdict(list)

    for lang in config.LANGUAGES:
        queries = load_queries(lang)[:max_queries_per_lang]
        if not queries:
            print(f"[{lang.upper()}] no queries file, skipping")
            continue

        mrr_list, recall10_list, faithfulness_list, gold_overlap_list = [], [], [], []
        declined, answered = 0, 0
        ret_stats = {"hit": 0, "miss": 0}

        for qrec in queries:
            query = qrec["query"]
            gold_texts = qrec.get("rel_passages", [])

            # 1. Pure retrieval quality (bypasses answer gates)
            hits = retrieve_top_k(embedder, index_manager, bm25_manager, query, lang, k=10)
            hit_flags = [passage_hit(c.get("text", ""), gold_texts) for c in hits]

            if any(hit_flags):
                ret_stats["hit"] += 1
                rr = 1.0 / (next(i for i, h in enumerate(hit_flags) if h) + 1)
                mrr_list.append(rr)
            else:
                ret_stats["miss"] += 1
                mrr_list.append(0.0)

            hit_count = sum(hit_flags)
            recall10_list.append(hit_count / max(1, len(gold_texts)))

            # 2. Answer faithfulness + gold agreement (full pipeline, cold)
            resp = await orchestrator.execute(
                QueryRequest(text=query, language_hint=lang), bypass_cache=True
            )
            if resp.is_declined:
                declined += 1
                continue
            answered += 1

            grounded, overlap = verify_grounding(resp.answer, [c.model_dump() for c in resp.top_chunks])
            faithfulness_list.append(overlap)
            gold_overlap_list.append(jaccard_overlap(resp.answer, qrec.get("answer", "")))

        def stat(lst):
            return round(float(np.mean(lst)), 4) if lst else 0.0

        per_lang[lang] = {
            "queries": len(queries),
            "mrr@10": stat(mrr_list),
            "recall@10": stat(recall10_list),
            "retrieval_hit_rate": round(ret_stats["hit"] / max(1, len(queries)), 4),
            "answer_faithfulness": stat(faithfulness_list),
            "gold_answer_overlap": stat(gold_overlap_list),
            "answered": answered,
            "declined": declined,
        }
        for k in per_lang[lang]:
            if isinstance(per_lang[lang][k], float):
                totals[k].append(per_lang[lang][k])
        totals["queries"].append(len(queries))
        totals["answered"].append(answered)
        totals["declined"].append(declined)

        print(f"[{lang.upper():<3}] q={len(queries):<4} MRR@10={per_lang[lang]['mrr@10']:.4f} "
              f"Recall@10={per_lang[lang]['recall@10']:.4f} HitRate={per_lang[lang]['retrieval_hit_rate']:.4f} "
              f"Faithfulness={per_lang[lang]['answer_faithfulness']:.4f} GoldOverlap={per_lang[lang]['gold_answer_overlap']:.4f} "
              f"Ans={answered} Dec={declined}")

    avg = {
        "mrr@10": round(float(np.mean(totals["mrr@10"])), 4) if totals["mrr@10"] else 0.0,
        "recall@10": round(float(np.mean(totals["recall@10"])), 4) if totals["recall@10"] else 0.0,
        "answer_faithfulness": round(float(np.mean(totals["answer_faithfulness"])), 4) if totals["answer_faithfulness"] else 0.0,
        "gold_answer_overlap": round(float(np.mean(totals["gold_answer_overlap"])), 4) if totals["gold_answer_overlap"] else 0.0,
    }

    report = _render_report(per_lang, avg, sum(totals.get("queries", [])),
                            sum(totals.get("answered", [])), sum(totals.get("declined", [])))
    out = BASE_DIR / "rag_eval_report.md"
    with open(out, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"\nGenerated RAG quality report -> {out}")


def _render_report(per_lang: dict, avg: dict, total_q: int, total_ans: int, total_dec: int) -> str:
    rows = "".join(
        f"| **{lang.upper()}** | {v['queries']} | {v['mrr@10']:.4f} | {v['recall@10']:.4f} | "
        f"{v['retrieval_hit_rate']:.4f} | {v['answer_faithfulness']:.4f} | {v['gold_answer_overlap']:.4f} | {v['answered']} | {v['declined']} |\n"
        for lang, v in per_lang.items()
    )
    return f"""# HH Goa 2026 — RAG Quality Evaluation Report

**Dataset**: `ai4bharat/MSMARCO-XI` real queries + gold passages + gold answers
**Evaluation**: Hybrid FAISS(HNSW)+BM25 RRF retrieval + Groq LLM grounded synthesis (TextRank fallback), grounding verification
**Queries Evaluated**: {total_q} ({total_ans} answered · {total_dec} declined by guardrails)

## Retrieval & Answer Quality (per language)

| Lang | Queries | MRR@10 | Recall@10 | Retrieval Hit Rate | Answer Faithfulness | Gold Answer Overlap | Answered | Declined |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
{rows}
## Cross-Language Averages

| Metric | Value |
|:---|:---:|
| **MRR@10** | {avg['mrr@10']:.4f} |
| **Recall@10** | {avg['recall@10']:.4f} |
| **Answer Faithfulness** (grounded in retrieved evidence) | {avg['answer_faithfulness']:.4f} |
| **Gold Answer Overlap** (agreement with MS MARCO gold answer) | {avg['gold_answer_overlap']:.4f} |

## Interpretation

- **MRR@10 / Recall@10** measure whether the hybrid retriever surfaces the *correct*
  MS MARCO passages — proof that speed is not bought at the cost of relevance.
- **Answer Faithfulness** is the lexical grounding of the synthesized answer inside
  retrieved evidence (hallucination guardrail), validated by the post-generation
  grounding verifier.
- **Gold Answer Overlap** measures how closely the synthesized answer agrees with the
  dataset's gold answer — the closest available proxy for answer correctness.
- **Declines** are the system *knowing when not to answer* (guardrail behavior),
  which is a feature, not a bug.
"""


if __name__ == "__main__":
    n = 50 if len(sys.argv) <= 1 else int(sys.argv[1])
    asyncio.run(run_eval(n))