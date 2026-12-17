"""Local AI engine: Ollama if available, else rule-based text tools."""
from __future__ import annotations

import json
import re
import threading
import urllib.request

OLLAMA_URL = "http://localhost:11434"


def ollama_available() -> bool:
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def ollama_chat(model: str, messages: list[dict], callback, temperature=0.7, max_tokens=2048):
    def worker():
        payload = json.dumps({
            "model": model, "messages": messages,
            "stream": False, "temperature": temperature, "num_predict": max_tokens,
        }).encode()
        req = urllib.request.Request(OLLAMA_URL + "/api/chat", data=payload,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read())
            callback(data.get("message", {}).get("content", ""))
        except Exception as e:
            callback(f"[Ollama error: {e}]")
    threading.Thread(target=worker, daemon=True).start()


def list_models() -> list[str]:
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=2) as r:
            data = json.loads(r.read())
            return [m["name"] for m in data.get("models", [])]
    except Exception:
        return []


# ------------------------------------------------------- local fallback tools
def local_summarize(text: str, max_sentences: int = 3) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    if len(sentences) <= max_sentences:
        return text.strip()
    # score by word frequency (stopwords removed)
    stop = set("the a an and or but of to in for on with is are was were be been this that it as at by from".split())
    words = [w.lower() for w in re.findall(r"\w+", text) if w.lower() not in stop and len(w) > 2]
    freq = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1
    scored = []
    for s in sentences:
        sw = [w for w in re.findall(r"\w+", s.lower()) if w in freq]
        score = sum(freq[w] for w in sw) / max(1, len(sw))
        scored.append((score, len(s), s))
    top = sorted(scored, key=lambda x: (-x[0], x[1]))[:max_sentences]
    ordered = sorted(top, key=lambda x: sentences.index(x[2]))
    return " ".join(s[2].strip() for s in ordered)


def local_rewrite(text: str) -> str:
    """Light grammar/style pass without external AI."""
    out = text.strip()
    replacements = [
        (r"\bgonna\b", "going to"), (r"\bwanna\b", "want to"), (r"\bgotta\b", "have to"),
        (r"\bain't\b", "is not"), (r"\breal good\b", "excellent"), (r"\bvery big\b", "large"),
        (r"\bthings\b", "aspects"), (r"\bget\b", "obtain"),
    ]
    for pattern, repl in replacements:
        out = re.sub(pattern, repl, out, flags=re.IGNORECASE)
    out = re.sub(r"\s{2,}", " ", out)
    return out


def local_grammar_issues(text: str) -> list[str]:
    issues = []
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    for s in sentences:
        if s and s[0].islower():
            issues.append(f"Start with a capital letter: \u201C{s[:40]}\u2026\u201D")
    for m in re.finditer(r"\b(a)\s+([aeiou]\w+)", text, re.IGNORECASE):
        issues.append(f"Use \u201Can\u201D instead of \u201Ca\u201D before \u201C{m.group(2)}\u201D")
    for m in re.finditer(r"\b([^.!?]*\b(i|me|my)\b[^.!?]*)\s?[.!?]", text):
        pass
    for m in re.finditer(r"(\w+)\s+\1\b", text, re.IGNORECASE):
        issues.append(f"Repeated word: \u201C{m.group(1)}\u201D")
    if not issues:
        issues.append("No obvious issues found.")
    return issues[:6]


def local_explain_code(code: str) -> str:
    lines = [l for l in code.splitlines() if l.strip()]
    if not lines:
        return "No code provided."
    report = [f"Code analysis: {len(lines)} lines.", ""]
    import_kw = {"import ": "imports", "def ": "function definitions", "class ": "classes",
                 "if ": "conditionals", "for ": "loops", "while ": "loops", "return ": "returns",
                 "lambda": "lambdas", "try": "error handling", "async ": "async functions"}
    found = {v: 0 for v in import_kw.values()}
    for line in lines:
        for kw, label in import_kw.items():
            if kw in line:
                found[label] += 1
    for label, count in found.items():
        if count:
            report.append(f"\u2022 {label}: {count}")
    if "print(" in code or "logger" in code:
        report.append("\u2022 output/logging present")
    report.append("")
    report.append("Quick stats: " + ", ".join(f"{k} {v}" for k, v in found.items() if v) or "simple script")
    return "\n".join(report)


ACTIONS = {
    "Summarize": lambda t: local_summarize(t),
    "Rewrite": lambda t: local_rewrite(t),
    "Grammar check": lambda t: "\n".join(f"\u2022 {i}" for i in local_grammar_issues(t)),
    "Explain code": lambda t: local_explain_code(t),
    "Keywords": lambda t: _keywords(t),
    "Word count": lambda t: _word_count(t),
    "Reverse": lambda t: t[::-1],
}


def _keywords(text: str, n: int = 8) -> str:
    stop = set("the a an and or but of to in for on with is are was were be been this that it as at by from".split())
    freq = {}
    for w in re.findall(r"\w{3,}", text.lower()):
        if w not in stop:
            freq[w] = freq.get(w, 0) + 1
    top = sorted(freq.items(), key=lambda x: -x[1])[:n]
    return ", ".join(w for w, c in top) or "No keywords found."


def _word_count(text: str) -> str:
    words = len(re.findall(r"\w+", text))
    return f"{words} words, {len(text)} characters, {len(text.splitlines())} lines."
