import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv
from groq import Groq


EXCEL_PATH = Path("data/UCIC_synthetic_email_dataset_candidate.xlsx")
FALLBACK_EXCEL_PATH = Path("UCIC_synthetic_email_dataset_candidate.xlsx")
OUTPUT_PATH = Path("processed_threads.json")
MODEL = "llama-3.3-70b-versatile"

EXPECTED_KEYS = {
    "thread_id",
    "thread_title",
    "department",
    "summary",
    "tasks",
    "topic",
    "priority",
}
VALID_STATUSES = {"open", "overdue", "done"}


def get_excel_path() -> Path:
    try:
        with EXCEL_PATH.open("rb"):
            return EXCEL_PATH
    except PermissionError:
        if FALLBACK_EXCEL_PATH.exists():
            print(
                f"Warning: {EXCEL_PATH} is locked; using {FALLBACK_EXCEL_PATH} instead."
            )
            return FALLBACK_EXCEL_PATH
        raise


def strip_markdown_fences(text: str) -> str:
    stripped = text.strip()
    fence_match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", stripped, re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()
    return stripped


def format_timestamp(value: Any) -> str:
    if pd.isna(value):
        return ""
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value)


def build_thread_text(thread_rows: pd.DataFrame) -> str:
    blocks = []
    for _, row in thread_rows.iterrows():
        blocks.append(
            "\n".join(
                [
                    f"Subject: {row.get('Subject', '')}",
                    f"From_Name: {row.get('From_Name', '')}",
                    f"Sent_Timestamp: {format_timestamp(row.get('Sent_Timestamp'))}",
                    f"Email_Body: {row.get('Email_Body', '')}",
                ]
            )
        )
    return "\n\n---\n\n".join(blocks)


def make_prompt(thread_id: str, thread_rows: pd.DataFrame, thread_text: str) -> str:
    first_row = thread_rows.iloc[0]
    return f"""
You are extracting operational thread summaries from synthetic company emails.

Return STRICT JSON only. Do not include markdown, comments, prose, or code fences.

Use exactly this schema:
{{
  "thread_id": str,
  "thread_title": str,
  "department": str,
  "summary": str,
  "tasks": [
    {{
      "task": str,
      "owner": str or null,
      "due_date": str or null,
      "status": "open"|"overdue"|"done"
    }}
  ],
  "topic": str,
  "priority": str
}}

Rules:
- The summary must be 2-3 sentences.
- Do not hallucinate owners or dates. Use null unless an owner or date is explicitly stated in the emails.
- Use "overdue" only when the emails explicitly say something is overdue or past due.
- Use "done" only when the emails explicitly show the task has been completed.
- Use "open" for unresolved tasks.
- Preserve the provided Thread_ID exactly.
- If there are no actionable tasks, return an empty tasks list.

Thread metadata:
thread_id: {thread_id}
thread_title: {first_row.get("Thread_Title", "")}
department: {first_row.get("Department", "")}
topic: {first_row.get("Client_Project_or_Topic", "")}
priority: {first_row.get("Priority", "")}

Emails:
{thread_text}
""".strip()


def validate_result(result: dict[str, Any], thread_id: str) -> dict[str, Any]:
    missing = EXPECTED_KEYS - set(result)
    if missing:
        raise ValueError(f"Response missing keys for {thread_id}: {sorted(missing)}")

    result["thread_id"] = str(result["thread_id"])
    if result["thread_id"] != thread_id:
        raise ValueError(
            f"Response thread_id mismatch: expected {thread_id}, got {result['thread_id']}"
        )

    if not isinstance(result["tasks"], list):
        raise ValueError(f"Response tasks must be a list for {thread_id}")

    for task in result["tasks"]:
        if not isinstance(task, dict):
            raise ValueError(f"Task entry must be an object for {thread_id}")
        if task.get("status") not in VALID_STATUSES:
            raise ValueError(
                f"Invalid task status for {thread_id}: {task.get('status')}"
            )
        task.setdefault("owner", None)
        task.setdefault("due_date", None)

    return {key: result[key] for key in EXPECTED_KEYS}


def extract_thread(client: Groq, thread_id: str, thread_rows: pd.DataFrame) -> dict[str, Any]:
    thread_text = build_thread_text(thread_rows)
    prompt = make_prompt(thread_id, thread_rows, thread_text)

    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": "You return strict JSON only and never invent facts.",
            },
            {"role": "user", "content": prompt},
        ],
    )

    content = response.choices[0].message.content or ""
    result = json.loads(strip_markdown_fences(content))
    return validate_result(result, thread_id)


def main() -> None:
    load_dotenv()
    client = Groq()

    excel_path = get_excel_path()
    emails = pd.read_excel(excel_path, sheet_name="Candidate_Input_Emails")
    emails = emails.sort_values(["Thread_ID", "Thread_Sequence"])

    grouped_threads = list(emails.groupby("Thread_ID", sort=True))
    results = []
    failures = []

    for index, (thread_id, thread_rows) in enumerate(grouped_threads, start=1):
        print(f"Processing thread {index}/{len(grouped_threads)}")
        try:
            results.append(extract_thread(client, str(thread_id), thread_rows))
        except Exception as exc:
            failures.append({"thread_id": str(thread_id), "error": str(exc)})
            print(f"Failed thread {thread_id}: {exc}")

    OUTPUT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Saved {len(results)} thread results to {OUTPUT_PATH}")
    if failures:
        print(f"Failures: {len(failures)}")
        print(json.dumps(failures, indent=2))


if __name__ == "__main__":
    main()
