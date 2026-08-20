"""
deploy_hf.py — One-command HF Spaces deployment for VAANI.

Creates (or reuses) a Docker-SDK Space, injects the API secrets, and pushes the
full repo (code + corpora + 15-language FAISS indexes) via git-lfs.

Prereqs:
  - HF token with WRITE scope (https://huggingface.co/settings/tokens)
  - git-lfs installed (`git lfs version`)

Usage:
    set HF_TOKEN=<write-token>   (or pass --token)
    python -m scripts.deploy_hf                      # deploy to sharonjoseph12/vaani-hhgoa
    python -m scripts.deploy_hf --repo user/vaani    # custom namespace/repo
    python -m scripts.deploy_hf --push-only          # skip create + secrets (Space already exists)
    python -m scripts.deploy_hf --no-secrets         # don't touch Space secrets

What it pushes (Space repo = build context for the multi-stage Dockerfile):
  - app/, pipeline/, retrieval/, chunking/, generation/, guardrails/, stt/,
    benchmark/, config.py, Dockerfile, requirements.txt, data/ (indexes + corpora)
Excluded: .env (secrets never leave this machine), .git, __pycache__, dead ONNX exports.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DEFAULT = "sharonjoseph12/vaani-hhgoa"

SECRETS = ("GROQ_API_KEY", "SARVAM_API_KEY", "HF_TOKEN", "RERANKER_ENABLED")

LFS_PATTERNS = [
    "*.faiss",
    "*.jsonl",
    "*.onnx",
    "*.onnx.data",
    "*.pkl",
    "*.parquet",
]

EXCLUDE_DIRS = {".git", ".env", "__pycache__", "venv", ".ipynb_checkpoints", ".agents", ".gemini"}
EXCLUDE_FILES = {".env", ".gitignore"}
EXCLUDE_GLOB = ["*.pyc", "*.log", "e2e_out.txt"]
# Dead ONNX experiment (prompt_guard live model under data/onnx_models/prompt_guard stays)
EXCLUDE_LFS_FILES = [
    BASE_DIR / "data" / "onnx_models" / "e5_small.onnx",
    BASE_DIR / "data" / "onnx_models" / "e5_small.onnx.data",
]


def run(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        print(f"[FAIL] {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}")
        sys.exit(1)
    return proc


def load_env_secrets() -> dict:
    try:
        import dotenv

        dotenv.load_dotenv(BASE_DIR / ".env")
    except Exception:
        pass
    return {k: os.getenv(k, "") for k in SECRETS}


def get_api():
    import dotenv

    dotenv.load_dotenv(BASE_DIR / ".env")
    token = os.getenv("HF_TOKEN", "")
    if not token:
        print("[FAIL] HF_TOKEN not set (write-scope token required).")
        sys.exit(1)
    from huggingface_hub import HfApi

    api = HfApi(token=token)
    who = api.whoami()
    print(f"[ok] authenticated as {who['name']}")
    return api, token


def copy_tree(src: Path, dst: Path) -> None:
    for item in src.iterdir():
        if item.name in EXCLUDE_DIRS:
            continue
        if item.name in EXCLUDE_FILES:
            continue
        if any(item.name.endswith(g[1:]) for g in EXCLUDE_GLOB):
            continue
        if item in EXCLUDE_LFS_FILES:
            continue
        if item.is_dir():
            shutil.copytree(item, dst / item.name, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git"))
        else:
            shutil.copy2(item, dst / item.name)


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy VAANI to an HF Spaces Docker SDK.")
    parser.add_argument("--repo", default=REPO_DEFAULT, help="HF repo_id (default sharonjoseph12/vaani-hhgoa)")
    parser.add_argument("--push-only", action="store_true", help="Skip create + secrets; only push code/data")
    parser.add_argument("--no-secrets", action="store_true", help="Skip setting Space secrets")
    parser.add_argument("--keep", action="store_true", help="Keep the staging clone (temp dir) for inspection")
    args = parser.parse_args()

    # 0. Preflight
    lfs = run(["git", "lfs", "version"], check=False)
    if lfs.returncode != 0:
        print("[FAIL] git-lfs is required (install from https://git-lfs.com)")
        sys.exit(1)
    print(f"[ok] git-lfs {lfs.stdout.strip()}")

    api, token = get_api()

    # 1. Create Space (Docker SDK) unless push-only
    if not args.push_only:
        print(f"[..] ensuring Space {args.repo} exists (Docker SDK)")
        api.create_repo(repo_id=args.repo, repo_type="space", space_sdk="docker", private=False, exist_ok=True)
        print("[ok] Space ready")

    # 2. Secrets
    if not args.no_secrets and not args.push_only:
        secrets = load_env_secrets()
        for k, v in secrets.items():
            if not v:
                print(f"[..] skipping secret {k} (not set locally)")
                continue
            api.add_space_secret(args.repo, k, v)
            print(f"[ok] secret {k} set")
    else:
        print("[..] secrets untouched")

    # 3. Stage a clean copy of the repo
    print("[..] staging repo (this may take a minute — copying ~4GB of data/)")
    staging_root = Path(tempfile.mkdtemp(prefix="vaani_space_"))
    if args.keep:
        print(f"[..] keeping staging root: {staging_root}")

    # 4. Clone the (possibly empty) Space repo, then lay our tree over it
    space_url = f"https://user:{token}@huggingface.co/spaces/{args.repo}"
    clone = staging_root / "vaani_space"
    run(["git", "clone", space_url, str(clone)])
    copy_tree(BASE_DIR, clone)
    run(["git", "lfs", "install"], cwd=clone)
    attrs = clone / ".gitattributes"
    with open(attrs, "w", encoding="utf-8") as f:
        f.write("".join(f"{p} filter=lfs diff=lfs merge=lfs -text\n" for p in LFS_PATTERNS))
    # Ensure large files are picked up as LFS even if .gitattributes comes after add
    run(["git", "add", "--renormalize", "."], cwd=clone)
    run(["git", "add", "."], cwd=clone)

    # 5. Commit + push (git-lfs uploads large blobs)
    status = run(["git", "status", "--porcelain"], cwd=clone).stdout.strip()
    if status:
        run(["git", "-c", "user.name=VAANI Deploy", "-c", "user.email=deploy@vaani.hhgoa",
             "commit", "-m", "Deploy VAANI — HH Goa 2026 (code + corpora + 15-lang indexes)"], cwd=clone)
    else:
        print("[..] no changes to push")
    print("[..] pushing via git-lfs (this uploads ~3.6GB on first deploy — please wait)")
    run(["git", "push"], cwd=clone)

    print(f"""
[OK] Deployment pushed: https://huggingface.co/spaces/{args.repo}
[..] Docker image build runs automatically on HF (multi-stage, ~5-10 min).
[..] Watch the build log at the Space page. When the badge shows 'Running':
       GET https://{args.repo.replace('/', '-')}.hf.space/readyz  -> expect {"status": "ready"}
       GET https://{args.repo.replace('/', '-')}.hf.space/metrics -> histograms + circuit gauges
""")


if __name__ == "__main__":
    main()