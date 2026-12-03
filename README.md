# Smart Payables Auditor

Smart Payables Auditor is a BS Mathematics final-year project at Bahauddin Zakariya University, Multan. Inspired by a finance internship at DHA Multan, it studies how audit rules and statistical models can help reviewers prioritize payment records and understand why each record was flagged.

## Project status

Stage 2 contains the repository setup and Python dependencies. The dashboard entry point, audit modules and demo dataset will be added during implementation.

## Planned features

- Generate reproducible synthetic payment records with labeled audit cases.
- Validate gross, tax and net amounts against configurable demonstration rates and filer statuses.
- Detect exact and near duplicates, possible split payments and unusually large or small payments.
- Compare a fixed-rule baseline with statistical anomaly detection and a logistic regression risk model on independently generated synthetic test data.
- Review ranked payment flags and reasons in Streamlit, filter by flag type and export the results to Excel.
- Ask a local rule-based chatbot about the audit results. The 3D avatar loads Three.js from a CDN. An optional LLM integration may be enabled using a separately configured API key.

## Technology

| Component | Tools |
| --- | --- |
| Language | Python 3.10+ |
| Dashboard and charts | Streamlit, Plotly |
| Data and Excel files | Pandas, NumPy, openpyxl |
| Statistical models | scikit-learn |
| Chat interface | Streamlit chat and a Three.js avatar |

## Screenshots

- Dashboard overview — screenshot to be added in `docs/screenshots/`.
- Flagged payment detail and chatbot — screenshot to be added in `docs/screenshots/`.

## Local setup

Open a terminal in the project folder. The commands below use Git Bash on Windows.

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

On macOS or Linux, use `source .venv/bin/activate` and use `python3` to create the virtual environment if your system uses that command.

When `app.py` is added, start the dashboard and open the local URL shown in the terminal.

```bash
python -m streamlit run app.py
```

The planned default chatbot will work locally without an API key. The CDN-hosted avatar requires an internet connection.

## Simulated data and audit interpretation

All payment records, vendor names, transaction labels, tax rates and thresholds in the demo are for simulation. DHA Multan did not provide transaction records. Performance on synthetic data is specific to the simulation assumptions. A flag is a reason for human review. The demo settings are for academic use.

## Author

**Sania Irshad**  
BS Mathematics, CASPAM, Bahauddin Zakariya University, Multan  
[GitHub profile](https://github.com/Sania1125)
