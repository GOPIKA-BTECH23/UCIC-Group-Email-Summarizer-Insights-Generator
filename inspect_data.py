from pathlib import Path

import pandas as pd


EXCEL_PATH = Path("data/UCIC_synthetic_email_dataset_candidate.xlsx")
FALLBACK_EXCEL_PATH = Path("UCIC_synthetic_email_dataset_candidate.xlsx")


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


def main() -> None:
    excel_path = get_excel_path()
    candidate_emails = pd.read_excel(excel_path, sheet_name="Candidate_Input_Emails")
    data_dictionary = pd.read_excel(excel_path, sheet_name="Data_Dictionary")

    print("=== Data_Dictionary ===")
    print(data_dictionary.to_string(index=False))

    print("\n=== Candidate_Input_Emails columns ===")
    print(list(candidate_emails.columns))

    print("\n=== Candidate_Input_Emails dtypes ===")
    print(candidate_emails.dtypes)

    print("\n=== Candidate_Input_Emails first 3 rows ===")
    print(candidate_emails.head(3).to_string(index=False))

    print("\n=== Thread_ID summary ===")
    print(f"Unique Thread_IDs: {candidate_emails['Thread_ID'].nunique()}")
    print("\nRow count per thread:")
    print(candidate_emails["Thread_ID"].value_counts().sort_index())


if __name__ == "__main__":
    main()
