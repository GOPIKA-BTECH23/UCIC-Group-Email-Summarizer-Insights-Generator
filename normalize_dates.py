import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
from dateutil import parser


INPUT_PATH = Path("processed_threads.json")
OUTPUT_PATH = Path("processed_threads_clean.json")
EXCEL_PATH = Path("data/UCIC_synthetic_email_dataset_candidate.xlsx")
FALLBACK_EXCEL_PATH = Path("UCIC_synthetic_email_dataset_candidate.xlsx")
TODAY = date(2026, 7, 2)
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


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


def load_thread_reference_dates() -> dict[str, date]:
    emails = pd.read_excel(get_excel_path(), sheet_name="Candidate_Input_Emails")
    last_timestamps = emails.groupby("Thread_ID")["Sent_Timestamp"].max()
    return {
        str(thread_id): timestamp.date()
        for thread_id, timestamp in last_timestamps.items()
        if not pd.isna(timestamp)
    }


def normalize_due_date(value: Any, reference_date: date | None) -> str | None:
    if value is None or pd.isna(value):
        return None

    text = str(value).strip()
    if not text:
        return None

    if ISO_DATE_RE.fullmatch(text):
        return text

    relative_text = text.lower()
    if reference_date is not None:
        if relative_text == "today":
            return reference_date.isoformat()
        if relative_text == "tomorrow":
            return (reference_date + timedelta(days=1)).isoformat()
        if relative_text == "yesterday":
            return (reference_date - timedelta(days=1)).isoformat()

    try:
        return parser.parse(text, dayfirst=True, fuzzy=False).date().isoformat()
    except (parser.ParserError, OverflowError, ValueError):
        return None


def main() -> None:
    threads = json.loads(INPUT_PATH.read_text(encoding="utf-8"))
    reference_dates = load_thread_reference_dates()

    normalized_due_dates = 0
    set_to_null = 0
    marked_overdue = 0

    for thread in threads:
        thread_id = str(thread.get("thread_id", ""))
        reference_date = reference_dates.get(thread_id)

        for task in thread.get("tasks", []):
            original_due_date = task.get("due_date")
            cleaned_due_date = normalize_due_date(original_due_date, reference_date)

            if original_due_date is not None and cleaned_due_date is not None:
                normalized_due_dates += 1
            elif original_due_date is not None and cleaned_due_date is None:
                set_to_null += 1

            task["due_date"] = cleaned_due_date

            if (
                cleaned_due_date is not None
                and task.get("status") == "open"
                and date.fromisoformat(cleaned_due_date) < TODAY
            ):
                task["status"] = "overdue"
                marked_overdue += 1

    OUTPUT_PATH.write_text(json.dumps(threads, indent=2), encoding="utf-8")

    print(f"Due dates normalized: {normalized_due_dates}")
    print(f"Due dates set to null: {set_to_null}")
    print(f"Tasks marked overdue: {marked_overdue}")
    print(f"Saved cleaned results to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
