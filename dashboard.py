import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


THREADS_PATH = Path("processed_threads_clean.json")
EXCEL_PATH = Path("data/UCIC_synthetic_email_dataset_candidate.xlsx")
FALLBACK_EXCEL_PATH = Path("UCIC_synthetic_email_dataset_candidate.xlsx")


def get_excel_path() -> Path:
    try:
        with EXCEL_PATH.open("rb"):
            return EXCEL_PATH
    except PermissionError:
        if FALLBACK_EXCEL_PATH.exists():
            st.warning(
                f"{EXCEL_PATH} is locked; using {FALLBACK_EXCEL_PATH} instead."
            )
            return FALLBACK_EXCEL_PATH
        raise


@st.cache_data
def load_threads() -> list[dict]:
    return json.loads(THREADS_PATH.read_text(encoding="utf-8"))


@st.cache_data
def load_email_volume() -> pd.DataFrame:
    emails = pd.read_excel(get_excel_path(), sheet_name="Candidate_Input_Emails")
    emails["email_date"] = pd.to_datetime(emails["Sent_Timestamp"]).dt.date
    volume = (
        emails.groupby("email_date", as_index=False)
        .size()
        .rename(columns={"size": "email_count"})
        .sort_values("email_date")
    )
    return volume


def build_task_table(threads: list[dict]) -> pd.DataFrame:
    rows = []
    for thread in threads:
        for task in thread.get("tasks", []):
            owner = task.get("owner")
            rows.append(
                {
                    "thread_id": thread.get("thread_id"),
                    "thread_title": thread.get("thread_title"),
                    "department": thread.get("department"),
                    "task": task.get("task"),
                    "owner": owner if owner else "Unassigned",
                    "due_date": task.get("due_date"),
                    "status": task.get("status"),
                }
            )
    return pd.DataFrame(rows)


def build_thread_table(threads: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "thread_id": thread.get("thread_id"),
                "thread_title": thread.get("thread_title"),
                "department": thread.get("department"),
                "priority": thread.get("priority"),
                "topic": thread.get("topic"),
                "summary": thread.get("summary"),
            }
            for thread in threads
        ]
    )


def make_bar_chart(
    data: pd.DataFrame,
    x: str,
    y: str,
    title: str,
    color: str,
    x_title: str,
    y_title: str,
):
    fig = px.bar(
        data,
        x=x,
        y=y,
        text=y,
        color_discrete_sequence=[color],
        title=title,
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(
        height=360,
        margin=dict(l=20, r=20, t=55, b=20),
        xaxis_title=x_title,
        yaxis_title=y_title,
        showlegend=False,
    )
    return fig


def main() -> None:
    st.set_page_config(page_title="UCIC Email Operations Dashboard", layout="wide")
    st.title("UCIC Email Operations Dashboard")
    st.caption("Threads, tasks, and email activity from the cleaned extraction.")

    threads = load_threads()
    task_df = build_task_table(threads)
    thread_df = build_thread_table(threads)
    email_volume_df = load_email_volume()

    total_threads = len(threads)
    open_tasks = int((task_df["status"] == "open").sum())
    overdue_tasks = int((task_df["status"] == "overdue").sum())
    department_count = int(thread_df["department"].nunique())

    overview_tab, task_details_tab = st.tabs(["Overview", "Task Details"])

    with overview_tab:
        kpi_cols = st.columns(4)
        kpi_cols[0].metric("Total threads", total_threads)
        kpi_cols[1].metric("Open tasks", open_tasks)
        kpi_cols[2].metric("Overdue tasks", overdue_tasks)
        kpi_cols[3].metric("Departments", department_count)

        owner_counts = (
            task_df.groupby("owner", as_index=False)
            .size()
            .rename(columns={"size": "task_count"})
            .sort_values(["task_count", "owner"], ascending=[False, True])
        )
        dept_counts = (
            thread_df.groupby("department", as_index=False)
            .size()
            .rename(columns={"size": "thread_count"})
            .sort_values(["thread_count", "department"], ascending=[False, True])
        )
        topic_counts = (
            thread_df.groupby("topic", as_index=False)
            .size()
            .rename(columns={"size": "thread_count"})
            .sort_values(["thread_count", "topic"], ascending=[False, True])
        )

        chart_cols = st.columns(2)
        with chart_cols[0]:
            st.plotly_chart(
                make_bar_chart(
                    owner_counts,
                    "owner",
                    "task_count",
                    "Task Count by Owner",
                    "#2563EB",
                    "Owner",
                    "Tasks",
                ),
                width="stretch",
            )
        with chart_cols[1]:
            st.plotly_chart(
                make_bar_chart(
                    dept_counts,
                    "department",
                    "thread_count",
                    "Thread Count by Department",
                    "#059669",
                    "Department",
                    "Threads",
                ),
                width="stretch",
            )

        st.plotly_chart(
            make_bar_chart(
                topic_counts,
                "topic",
                "thread_count",
                "Active Discussion Topics",
                "#7C3AED",
                "Topic",
                "Threads",
            ),
            width="stretch",
        )

        email_fig = px.line(
            email_volume_df,
            x="email_date",
            y="email_count",
            markers=True,
            title="Email Volume per Day",
            color_discrete_sequence=["#DC2626"],
        )
        email_fig.update_layout(
            height=360,
            margin=dict(l=20, r=20, t=55, b=20),
            xaxis_title="Date",
            yaxis_title="Emails",
        )
        st.plotly_chart(email_fig, width="stretch")

    with task_details_tab:
        overdue_df = task_df[task_df["status"] == "overdue"].copy()
        overdue_df["due_date_sort"] = pd.to_datetime(overdue_df["due_date"])
        overdue_df = overdue_df.sort_values("due_date_sort")[
            ["thread_title", "task", "owner", "due_date", "department"]
        ]

        st.subheader("Overdue Tasks")
        st.dataframe(
            overdue_df,
            hide_index=True,
            width="stretch",
            column_config={
                "thread_title": "Thread",
                "task": "Task",
                "owner": "Owner",
                "due_date": "Due date",
                "department": "Department",
            },
        )


if __name__ == "__main__":
    main()
