"""Compliance audit (T22). Proves the hackathon rules hold for this repository. Never prints secrets.

Checks:
 1. No banned package is imported by any .py file, listed in requirements.txt, or installed in this environment.
 2. Only src/ishara/embed.py talks to the model: no other file uses an HTTP library (except the Drive metadata lister),
    and no other file builds model URLs. /v1/rerank and /v1/score are never used.
 3. Every call to embed() in the code, listed by file:function (the README's model-call table).
 4. FAKE_EMBED and OFFLINE are off in this environment and not set in .env.
 5. No API key in the git history or in tracked files; .env is git-ignored and untracked.
 6. Rule 6: no file other than src/evaluation/run_eval.py names the test query files in code.
 7. Model call log summary (logs/model_calls.jsonl): calls per call site and status.

Usage: python src/scripts/audit_model_calls.py [--readme]   (--readme writes the result into README.md)
Exit code 1 if any check FAILS.
"""
import ast
import json
import os
import re
import subprocess
import sys
from collections import Counter
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

BANNED = {"transformers", "sentence_transformers", "torch", "tensorflow", "openai", "anthropic", "google.generativeai",
          "google_generativeai", "langdetect", "langid", "fasttext", "polyglot", "spacy", "stanza", "googletrans",
          "deep_translator", "gtts", "whisper", "easyocr", "pytesseract", "indicnlp", "indic_nlp_library", "keras",
          "jax", "onnxruntime", "sklearn", "cohere", "huggingface_hub", "langchain", "llama_cpp", "vllm", "ollama",
          "nltk", "gensim", "flair", "fairseq", "sentencepiece", "tokenizers", "indic_transliteration"}
BANNED_DISTS = {"transformers", "sentence-transformers", "torch", "tensorflow", "openai", "anthropic",
                "google-generativeai", "langdetect", "langid", "fasttext", "polyglot", "spacy", "stanza", "googletrans",
                "deep-translator", "gtts", "openai-whisper", "easyocr", "pytesseract", "indic-nlp-library", "keras",
                "jax", "onnxruntime", "scikit-learn", "cohere", "huggingface-hub", "langchain", "llama-cpp-python",
                "vllm", "ollama", "nltk", "gensim", "flair", "fairseq", "sentencepiece", "tokenizers",
                "indic-transliteration"}
ALLOWED_REQS = {"streamlit", "numpy", "pandas", "requests", "python-dotenv", "rapidfuzz", "matplotlib"}
HTTP_LIBS = {"requests", "urllib", "urllib3", "http", "httpx", "aiohttp", "socket"}
GATEWAY = "src/ishara/embed.py"
HTTP_ALLOWED = {GATEWAY: "Param 2 /v1/embeddings", "src/scripts/list_drive_files.py": "Google Drive metadata (files.list), not a model"}
SELF = "src/scripts/audit_model_calls.py"


def py_files() -> list[Path]:
    skip = {"__pycache__"}  # plus every hidden folder (.venv, .git, editor settings)
    return sorted(p for p in ROOT.rglob("*.py")
                  if not skip & set(p.relative_to(ROOT).parts)
                  and not any(part.startswith(".") for part in p.relative_to(ROOT).parts))


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def imports(tree: ast.AST) -> set[str]:
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            out.add(n.module)
    return out


def code_strings(tree: ast.AST) -> list[str]:
    """String constants that are not docstrings."""
    docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docs.add(id(first.value))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def embed_call_sites(tree: ast.AST, path: str) -> list[str]:
    sites = []
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for n in ast.walk(fn):
                if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) == "embed":
                    cs = next((k.value.value for k in n.keywords if k.arg == "call_site"
                               and isinstance(k.value, ast.Constant)), "(passed in)")
                    sites.append(f"{path}:{fn.name} (call_site={cs})")
    return sorted(set(sites))


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def env_file_values() -> dict:
    vals = {}
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    results: list[tuple[str, str, str]] = []  # (status, check, detail)
    files = {rel(p): ast.parse(p.read_text(encoding="utf-8"), filename=str(p)) for p in py_files()}

    # 1. banned packages
    bad = sorted({f"{f}: {m}" for f, t in files.items() for m in imports(t)
                  if any(m == b or m.startswith(b + ".") for b in BANNED)})
    results.append(("FAIL" if bad else "PASS", "No banned package imported",
                    "; ".join(bad) if bad else f"{len(files)} Python files scanned (AST imports)"))
    reqs = {re.split(r"[<>=!~\[ ;]", l.strip())[0].lower() for l in (ROOT / "requirements.txt").read_text().splitlines()
            if l.strip() and not l.startswith("#")}
    extra = sorted(reqs - ALLOWED_REQS)
    results.append(("FAIL" if extra else "PASS", "requirements.txt only has allowed packages",
                    f"not allowed: {extra}" if extra else ", ".join(sorted(reqs))))
    installed = sorted({d.metadata["Name"].lower() for d in metadata.distributions()} & BANNED_DISTS)
    results.append(("FAIL" if installed else "PASS", "No banned package installed in this environment",
                    f"installed: {installed}" if installed else f"{len(list(metadata.distributions()))} packages checked"))

    # 2. single model gateway
    http = sorted(f for f, t in files.items() if f != SELF and f not in HTTP_ALLOWED
                  and any(m.split(".")[0] in HTTP_LIBS for m in imports(t)))
    results.append(("FAIL" if http else "PASS", "Only embed.py (and the Drive lister) use an HTTP library",
                    f"also: {http}" if http else "; ".join(f"{k} → {v}" for k, v in HTTP_ALLOWED.items())))
    url_users = sorted(f for f, t in files.items() if f not in (GATEWAY, "src/ishara/config.py", SELF)
                       and any("/v1/" in s or "bharatgen.com" in s for s in code_strings(t)))
    url_users += sorted(f for f, t in files.items() if f not in (GATEWAY, SELF)
                        and any(isinstance(n, ast.Attribute) and n.attr == "EMBED_URL" for n in ast.walk(t)))
    results.append(("FAIL" if url_users else "PASS", "Model URL used only in embed.py (defined in config.py)",
                    f"also: {url_users}" if url_users else "EMBED_URL read only by src/ishara/embed.py"))
    rr = sorted(f for f, t in files.items() if f != SELF and any(re.search(r"/v1/(rerank|score)", s) for s in code_strings(t)))
    results.append(("FAIL" if rr else "PASS", "/v1/rerank and /v1/score never called", f"found in {rr}" if rr else "not referenced in code"))

    # 3. embed() call sites
    sites = [s for f, t in files.items() if f != GATEWAY for s in embed_call_sites(t, f)]
    results.append(("INFO", f"embed() call sites ({len(sites)})", "; ".join(sites)))

    # 4. dev switches off
    envv = env_file_values()
    on = [k for k in ("FAKE_EMBED", "OFFLINE") if os.getenv(k) == "1" or envv.get(k) == "1"]
    from ishara import config
    if config.FAKE_EMBED:
        on.append("config.FAKE_EMBED")
    results.append(("FAIL" if on else "PASS", "FAKE_EMBED and OFFLINE off (env and .env)", f"on: {on}" if on else "both off"))

    # 5. secrets
    tracked = git("ls-files").split()
    ignored = bool(git("check-ignore", ".env").strip())
    results.append(("PASS" if ignored and ".env" not in tracked else "FAIL", ".env is git-ignored and not tracked",
                    "ok" if ignored and ".env" not in tracked else "check .gitignore / git rm --cached .env"))
    secrets = [v for k, v in envv.items() if k.endswith("_KEY") and len(v) >= 12]
    leaks = []
    if secrets:
        history = git("log", "-p", "--all")
        for v in secrets:
            for probe in {v, v[:12]}:
                if probe in history:
                    leaks.append("git history")
        for f in tracked:
            p = ROOT / f
            if p.suffix in {".py", ".md", ".csv", ".toml", ".txt", ".json", ".yml", ".yaml", ".example", ""} and p.is_file():
                txt = p.read_text(encoding="utf-8", errors="ignore")
                if any(v[:12] in txt for v in secrets):
                    leaks.append(f)
    n_commits = git("rev-list", "--all", "--count").strip()
    results.append(("FAIL" if leaks else ("PASS" if secrets else "WARN"), "No API key in git history or tracked files",
                    f"FOUND in {sorted(set(leaks))}" if leaks else
                    (f"{len(secrets)} keys from .env searched (full value and prefix) across {n_commits} commits and "
                     f"{len(tracked)} tracked files" if secrets else "no keys in .env to search for")))

    # 6. rule 6
    q_users = sorted(f for f, t in files.items() if f not in ("src/evaluation/run_eval.py", SELF)
                     and any(re.search(r"queries_(signs|none|phrases|\*)", s) for s in code_strings(t)))
    results.append(("FAIL" if q_users else "PASS", "Only src/evaluation/run_eval.py names the test query files",
                    f"also: {q_users}" if q_users else "checked string constants (docstrings excluded)"))

    # 7. call log
    log = ROOT / "logs" / "model_calls.jsonl"
    if log.exists():
        rows = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
        by = Counter(r["call_site"] for r in rows)
        ok = sum(r["status"] == "200" for r in rows)
        results.append(("INFO", f"Model call log: {len(rows)} API calls, {ok} OK",
                        ", ".join(f"{k} {v}" for k, v in by.most_common())))
    else:
        results.append(("INFO", "Model call log", "logs/model_calls.jsonl not present (git-ignored; local only)"))

    fails = sum(s == "FAIL" for s, _, _ in results)
    lines = [f"| {s} | {c} | {d} |" for s, c, d in results]
    table = "| Result | Check | Detail |\n|---|---|---|\n" + "\n".join(lines)
    head = git("rev-parse", "--short", "HEAD").strip()
    summary = f"Audit of commit `{head}`: {'all checks passed' if not fails else f'{fails} FAILED'}."
    print(summary)
    print(table)
    if "--readme" in sys.argv:
        readme = ROOT / "README.md"
        t = readme.read_text(encoding="utf-8")
        block = f"<!-- audit:start -->\n{summary} Output of `python src/scripts/audit_model_calls.py`:\n\n{table}\n<!-- audit:end -->"
        if "<!-- audit:start -->" in t:
            t = re.sub(r"<!-- audit:start -->.*?<!-- audit:end -->", lambda _: block, t, flags=re.S)
            readme.write_text(t, encoding="utf-8")
            print("README.md updated")
        else:
            print("README.md has no audit markers")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
