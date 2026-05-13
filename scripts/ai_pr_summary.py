"""Generate a pull request summary with OpenAI Responses API or a local fallback."""

from __future__ import annotations

import json
import os
import subprocess
import textwrap
import urllib.error
import urllib.request
from pathlib import Path


def run_git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True, encoding="utf-8", errors="replace")


def diff_text() -> str:
    base = os.getenv("GITHUB_BASE_REF")
    head = os.getenv("GITHUB_HEAD_REF")
    if base and head:
        try:
            return run_git("diff", f"origin/{base}...HEAD", "--", ".")
        except subprocess.CalledProcessError:
            pass
    return run_git("diff", "HEAD~1..HEAD", "--", ".")


def local_summary(diff: str) -> str:
    files = run_git("diff", "--name-only", "HEAD~1..HEAD").strip().splitlines()
    file_list = "\n".join(f"- `{file}`" for file in files) or "- Нет изменённых файлов"
    return textwrap.dedent(
        f"""
        ## AI summary

        OpenAI API key is not configured, so the workflow used a deterministic local fallback.

        Changed files:
        {file_list}

        Basic review checklist:
        - Check authentication and authorization changes carefully.
        - Verify database migrations or schema changes against tests.
        - Confirm new user-facing paths have tests and validation.

        Diff size: {len(diff)} characters.
        """
    ).strip()


def openai_summary(diff: str) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return local_summary(diff)

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    prompt = textwrap.dedent(
        f"""
        You are reviewing a GitHub pull request for a student laboratory project.
        Write a concise Markdown comment in Russian:
        1. summarize the main changes;
        2. list possible risks or missing tests;
        3. mention any obvious code quality issues.

        Unified diff:
        {diff[:60000]}
        """
    )
    payload = {
        "model": model,
        "instructions": "You are a careful CI assistant. Be specific and concise.",
        "input": prompt,
        "max_output_tokens": 900,
    }
    request = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return local_summary(diff) + f"\n\nOpenAI request failed, fallback reason: `{exc}`"

    if body.get("output_text"):
        return body["output_text"].strip()
    chunks: list[str] = []
    for item in body.get("output", []):
        for content in item.get("content", []):
            if content.get("type") == "output_text":
                chunks.append(content.get("text", ""))
    return "\n".join(chunks).strip() or local_summary(diff)


def main() -> None:
    diff = diff_text()
    summary = openai_summary(diff)
    output = Path("pr-comment.md")
    output.write_text(summary + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
