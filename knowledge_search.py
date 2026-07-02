import json
from pathlib import Path

import pandas as pd
import streamlit as st
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


THREADS_PATH = Path("processed_threads_clean.json")
MAX_RESULTS = 8


@st.cache_data
def load_threads() -> list[dict]:
    return json.loads(THREADS_PATH.read_text(encoding="utf-8"))


def owner_label(owner: str | None) -> str:
    return owner if owner else "Unassigned"


def task_line(task: dict) -> str:
    parts = [
        task.get("task", ""),
        f"Owner: {owner_label(task.get('owner'))}",
        f"Status: {task.get('status', '')}",
    ]
    if task.get("due_date"):
        parts.append(f"Due: {task['due_date']}")
    return " | ".join(parts)


@st.cache_data
def build_repository(threads: list[dict]) -> pd.DataFrame:
    rows = []
    for thread in threads:
        tasks = thread.get("tasks", [])
        task_text = "\n".join(task_line(task) for task in tasks)
        overdue_tasks = [
            task.get("task", "")
            for task in tasks
            if task.get("status") == "overdue"
        ]
        open_tasks = [
            task.get("task", "")
            for task in tasks
            if task.get("status") == "open"
        ]

        searchable_text = "\n".join(
            [
                str(thread.get("thread_title", "")),
                str(thread.get("topic", "")),
                str(thread.get("department", "")),
                str(thread.get("priority", "")),
                str(thread.get("summary", "")),
                task_text,
            ]
        )

        rows.append(
            {
                "thread_id": thread.get("thread_id", ""),
                "thread_title": thread.get("thread_title", ""),
                "department": thread.get("department", ""),
                "topic": thread.get("topic", ""),
                "priority": thread.get("priority", ""),
                "summary": thread.get("summary", ""),
                "tasks": task_text,
                "open_tasks": "\n".join(open_tasks),
                "overdue_tasks": "\n".join(overdue_tasks),
                "search_text": searchable_text,
            }
        )
    return pd.DataFrame(rows)


@st.cache_resource
def build_search_index(search_texts: tuple[str, ...]):
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(search_texts)
    return vectorizer, matrix


def search_repository(
    repo_df: pd.DataFrame,
    query: str,
    department: str,
    priority: str,
    max_results: int = MAX_RESULTS,
) -> pd.DataFrame:
    filtered_df = repo_df.copy()
    if department != "All":
        filtered_df = filtered_df[filtered_df["department"] == department]
    if priority != "All":
        filtered_df = filtered_df[filtered_df["priority"] == priority]

    if filtered_df.empty:
        return filtered_df

    if not query.strip():
        return filtered_df.head(max_results).assign(score=0.0)

    vectorizer, matrix = build_search_index(tuple(filtered_df["search_text"].tolist()))
    query_vector = vectorizer.transform([query])
    scores = cosine_similarity(query_vector, matrix).flatten()

    results = filtered_df.assign(score=scores)
    results = results[results["score"] > 0].sort_values("score", ascending=False)
    return results.head(max_results)


def render_result(row: pd.Series) -> None:
    title = f"{row['thread_title']} ({row['thread_id']})"
    with st.container(border=True):
        cols = st.columns([3, 1, 1])
        cols[0].subheader(title)
        cols[1].metric("Department", row["department"])
        cols[2].metric("Priority", row["priority"])
        st.caption(f"Topic: {row['topic']} | Relevance: {row['score']:.2f}")
        st.write(row["summary"])
        if row["tasks"]:
            st.markdown("**Tasks and Follow-Ups**")
            st.text(row["tasks"])


def render_insights(repo_df: pd.DataFrame) -> None:
    all_tasks = []
    for _, row in repo_df.iterrows():
        if row["overdue_tasks"]:
            all_tasks.append(
                {
                    "Theme": "Overdue follow-ups",
                    "Thread": row["thread_title"],
                    "Department": row["department"],
                    "Evidence": row["overdue_tasks"],
                }
            )
        if any(
            keyword in row["search_text"].lower()
            for keyword in ["pending", "delay", "blocked", "missing", "overdue"]
        ):
            all_tasks.append(
                {
                    "Theme": "Operational bottleneck",
                    "Thread": row["thread_title"],
                    "Department": row["department"],
                    "Evidence": row["summary"],
                }
            )
        if any(
            keyword in row["search_text"].lower()
            for keyword in ["confirmed", "approved", "decided", "signed", "received"]
        ):
            all_tasks.append(
                {
                    "Theme": "Decision or commitment",
                    "Thread": row["thread_title"],
                    "Department": row["department"],
                    "Evidence": row["summary"],
                }
            )

    insights_df = pd.DataFrame(all_tasks).drop_duplicates()
    if insights_df.empty:
        st.info("No recurring insights found in the current processed threads.")
        return

    theme_counts = insights_df["Theme"].value_counts().rename_axis("Theme").reset_index(
        name="Count"
    )
    st.dataframe(theme_counts, hide_index=True, width="stretch")
    st.dataframe(insights_df, hide_index=True, width="stretch")


def main() -> None:
    st.set_page_config(page_title="UCIC Knowledge Search", layout="wide")
    st.title("UCIC Knowledge Search")
    st.caption("Search historical email threads for insights, decisions, tasks, and bottlenecks.")

    threads = load_threads()
    repo_df = build_repository(threads)

    search_tab, insights_tab = st.tabs(["Search Repository", "Insights Library"])

    with search_tab:
        prompt_cols = st.columns(3)
        examples = [
            "Which clients had repayment delays?",
            "What are the overdue follow-ups?",
            "Which threads mention missing documents?",
        ]
        for col, example in zip(prompt_cols, examples):
            if col.button(example, width="stretch"):
                st.session_state["query"] = example

        query = st.text_input(
            "Search question",
            value=st.session_state.get("query", ""),
            placeholder="Ask about decisions, bottlenecks, owners, overdue tasks, or topics",
        )

        filter_cols = st.columns(3)
        departments = ["All"] + sorted(repo_df["department"].dropna().unique().tolist())
        priorities = ["All"] + sorted(repo_df["priority"].dropna().unique().tolist())
        department = filter_cols[0].selectbox("Department", departments)
        priority = filter_cols[1].selectbox("Priority", priorities)
        max_results = filter_cols[2].slider("Results", 3, 12, MAX_RESULTS)

        results = search_repository(repo_df, query, department, priority, max_results)
        st.caption(f"Showing {len(results)} matching threads")

        if results.empty:
            st.warning("No matching threads found. Try a broader query.")
        else:
            for _, row in results.iterrows():
                render_result(row)

    with insights_tab:
        st.subheader("Reusable Knowledge From Historical Threads")
        render_insights(repo_df)


if __name__ == "__main__":
    main()
