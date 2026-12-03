# Smart Payables Auditor

**[Open the live dashboard and chatbot](https://smart-payable-auditor-sania1125.streamlit.app/)**

Smart Payables Auditor is a BS Mathematics final-year project at Bahauddin Zakariya University, Multan. Inspired by a finance internship at DHA Multan, it studies how audit rules and statistical models can help reviewers prioritize payment records and understand why each record was flagged.

## Working demo

The dashboard shows total invoice value, flagged records, paid-late records and duplicate copies. It includes three charts and a ranked review table. The right-hand assistant answers questions using the same pandas ledger as the dashboard. While the page is open, it checks for changes to the invoice file every five seconds and refreshes the dashboard when the file changes. New replies use the current file and previous replies remain in chat history.

The first launch generates 2,000 reproducible fictional invoice records in `data/payables.csv` if the file is absent. Subsequent launches reuse that file. Keep the file synthetic. Total payable is the gross value across ledger rows, including flagged copies. The dashboard separately shows the unpaid value. A late payment is a settled invoice with a payment date after its due date.

The demo assigns 3 risk points to each duplicate copy, 2 to a missing PO, 1 to a late payment and 1 to an amount from PKR 98,000 up to but below the PKR 100,000 approval limit. Zero points is low risk, 1–2 is medium, and 3 or more is high. The first occurrence of a vendor and invoice-number pair is excluded from the duplicate count.

## Example questions

- Why was ROW-01971 flagged?
- How many invoices are unpaid?
- Total payable for Finance in March 2026
- Flagged invoices by department
- How is the risk score calculated?

The offline assistant handles common ledger lookups, counts, totals, breakdowns, rankings and audit rule explanations. Use the full vendor name, invoice ID, or a full month and year when filtering. When a request falls outside the supported ledger questions, try **Help** for examples.

## Technology

Python 3.10+, Streamlit, pandas, NumPy, Plotly and Three.js. The rule-based assistant runs locally without an API key. The avatar uses Three.js from a CDN when available and an animated CSS avatar offline.

## Run locally

Run these commands from Windows PowerShell or Command Prompt.

```powershell
git clone https://github.com/Sania1125/smart-payable-auditor-fyp.git
cd smart-payable-auditor-fyp
pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit. Try **Summarize the audit** or **High-risk vendors** in the right-hand panel.

## Simulated data and audit interpretation

All payment records, vendor names, transaction labels, tax rates and thresholds in the demo are for simulation. DHA Multan did not provide transaction records. Performance on synthetic data is specific to the simulation assumptions. A flag is a reason for human review. The demo settings are for academic use.

## Author

**Sania Irshad**  
BS Mathematics, CASPAM, Bahauddin Zakariya University, Multan  
[GitHub profile](https://github.com/Sania1125)
