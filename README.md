# UCIC Group Email Summarizer & Insights Generator

This project converts synthetic group email threads into structured summaries, tasks, dashboards, and a searchable knowledge repository.

## What Is Included

- `inspect_data.py` - inspects the Excel workbook and prints sheet metadata.
- `extract_threads.py` - groups emails by thread and calls Groq to extract summaries and tasks.
- `normalize_dates.py` - cleans task due dates and marks overdue tasks.
- `dashboard.py` - Streamlit dashboard for task and conversation insights.
- `knowledge_search.py` - Streamlit searchable knowledge repository.
- `processed_threads.json` - raw AI extraction output.
- `processed_threads_clean.json` - cleaned output used by the apps.
- `n8n/workflow_export.json` - exported n8n scheduled workflow.
- `n8n/workflow_canvas.png` - screenshot proof of the n8n workflow.

## Data Flow

```text
Excel / Google Sheets email rows
  -> n8n scheduled workflow or Python extraction
  -> Groq LLM structured JSON extraction
  -> cleaned task/thread data
  -> Streamlit dashboard + knowledge search
```

## Setup

Create and activate a Python virtual environment, then install the required packages:

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install pandas openpyxl streamlit plotly groq python-dotenv python-dateutil scikit-learn
```

Create a `.env` file with your Groq API key:

```text
GROQ_API_KEY=your_groq_api_key_here
```

Do not share or submit the `.env` file.

## Run The Data Pipeline

Inspect the workbook:

```powershell
.\venv\Scripts\python.exe inspect_data.py
```

Extract thread summaries and tasks:

```powershell
.\venv\Scripts\python.exe extract_threads.py
```

Normalize dates and recompute overdue status:

```powershell
.\venv\Scripts\python.exe normalize_dates.py
```

## Run The Dashboard

```powershell
.\venv\Scripts\streamlit.exe run dashboard.py --server.port 8501
```

Open:

```text
http://127.0.0.1:8501
```

The dashboard includes:

- Total threads
- Open tasks
- Overdue tasks
- Distinct departments
- Tasks by owner
- Overdue task table
- Thread count by department
- Active discussion topics
- Email volume per day

## Run The Knowledge Search App

```powershell
.\venv\Scripts\streamlit.exe run knowledge_search.py --server.port 8502
```

Open:

```text
http://127.0.0.1:8502
```

Try searches such as:

```text
repayment delay
missing documents
overdue follow-ups
portfolio risk
KYC
automation bottlenecks
```

## n8n Workflow

The n8n workflow demonstrates scheduled ingestion and processing:

```text
Schedule Trigger -> Google Sheets Read -> Limit -> HTTP Request to Groq -> Google Sheets Append Row
```

Files:

```text
n8n/workflow_export.json
n8n/workflow_canvas.png
```

The workflow is configured to read rows from Google Sheets, send email text to Groq, and append structured output to a `Processed_Output` sheet.

## Final Submission Notes

Before submitting:

- Include source files, processed JSON files, dataset, n8n export, n8n screenshot, and this README.
- Exclude `.env`, `venv/`, `__pycache__/`, and any API keys.
- Regenerate any exposed Groq API key before recording or submitting.
- Record a short demo showing the n8n workflow, dashboard, and knowledge search app.
