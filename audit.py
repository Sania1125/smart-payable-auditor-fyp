"""Create and audit the simulated payment ledger."""

from pathlib import Path
from tempfile import NamedTemporaryFile
import re

import numpy as np
import pandas as pd

VENDORS = [
    "Multan Crescent Supplies", "Lahore Indigo Logistics",
    "Karachi Delta Industrial", "Islamabad Cedar Office Goods",
    "Faisalabad Loom Services", "Sialkot Falcon Equipment",
    "Bahawalpur Desert Electrical", "Rawalpindi Pine Maintenance",
    "Peshawar Khyber Packaging", "Hyderabad Riverline Traders",
]
LIMIT = 100_000
UNKNOWN = "I don't have that information in the audit data."
FIELDS = ["vendor", "invoice_number", "department", "po_number", "amount_pkr",
          "invoice_date", "due_date", "payment_date"]


def simulate():
    rng = np.random.default_rng(421)
    n = 1970
    billed = pd.Timestamp("2026-01-01") + pd.to_timedelta(rng.integers(0, 330, n), unit="D")
    due = billed + pd.to_timedelta(rng.choice([15, 30, 45], n), unit="D")
    invoices = pd.DataFrame({
        "vendor": rng.choice(VENDORS, n),
        "invoice_number": [f"INV-{i:05d}" for i in range(1, n + 1)],
        "department": rng.choice(["Finance", "Operations", "Procurement", "IT", "Facilities"], n),
        "po_number": [f"PO-{i:05d}" for i in range(1, n + 1)],
        "amount_pkr": rng.integers(1200, 160000, n),
        "invoice_date": billed,
        "due_date": due,
        "payment_date": due - pd.to_timedelta(rng.integers(0, 12, n), unit="D"),
    })
    late, no_po, near, unpaid = np.split(rng.choice(n, 310, replace=False), [140, 205, 270])
    invoices.loc[late, "payment_date"] = due[late] + pd.to_timedelta(rng.integers(1, 24, len(late)), unit="D")
    invoices.loc[no_po, "po_number"] = ""
    invoices.loc[near, "amount_pkr"] = rng.integers(98_000, LIMIT, len(near))
    invoices.loc[unpaid, "payment_date"] = pd.NaT
    copies = invoices.loc[rng.choice(late, 30, replace=False)]
    invoices = pd.concat([invoices, copies], ignore_index=True)
    invoices.insert(0, "record_id", [f"ROW-{i:05d}" for i in range(1, len(invoices) + 1)])
    return invoices


def audit(invoices):
    frame = invoices.copy()
    frame["amount_pkr"] = pd.to_numeric(frame["amount_pkr"], errors="raise").round(2)
    for field in ("invoice_date", "due_date", "payment_date"):
        frame[field] = pd.to_datetime(frame[field], errors="raise")
    duplicate_keys = frame[["vendor", "invoice_number"]].apply(lambda col: col.str.strip().str.casefold())
    frame["duplicate"] = duplicate_keys.duplicated(keep="first")
    frame["late"] = frame["payment_date"].gt(frame["due_date"])
    frame["missing_po"] = frame["po_number"].fillna("").str.strip().eq("")
    frame["near_limit"] = frame["amount_pkr"].ge(LIMIT * .98) & frame["amount_pkr"].lt(LIMIT)

    checks = {"duplicate": "Duplicate invoice", "late": "Paid late",
              "missing_po": "Missing PO", "near_limit": "Near approval limit"}
    frame["risk_score"] = frame[list(checks)].mul([3, 1, 2, 1]).sum(axis=1)
    frame["risk_flag"] = np.select(
        [frame["risk_score"].ge(3), frame["risk_score"].gt(0)],
        ["High", "Medium"], default="Low",
    )
    frame["reasons"] = [
        ", ".join(label for flag, label in zip(row, checks.values()) if flag)
        for row in frame[list(checks)].itertuples(index=False, name=None)
    ]
    return frame


def load_ledger(path: Path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        # Publish the complete file only after all rows have been written.
        with NamedTemporaryFile(dir=path.parent, suffix=".csv", delete=False) as temp:
            temporary = Path(temp.name)
        try:
            audit(simulate()).to_csv(temporary, index=False)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return audit(pd.read_csv(path, dtype={"po_number": "string", "invoice_number": "string"}))


def money(series):
    # Sum in paisa to keep totals accurate to two decimal places.
    paisa = int(series.mul(100).round().astype("int64").sum())
    return f"PKR {paisa / 100:,.2f}"


def vendor_counts(frame):
    return (frame.loc[frame["risk_flag"].eq("High")]
            .groupby("vendor").size().rename("high_risk").reset_index()
            .sort_values(["high_risk", "vendor"], ascending=[False, True]))


def answer(question, frame):
    query = " ".join(re.findall(r"[a-z0-9]+", question.lower()))
    total = money(frame["amount_pkr"])
    flagged = int(frame["risk_score"].gt(0).sum())
    high = int(frame["risk_flag"].eq("High").sum())
    late = int(frame["late"].sum())
    duplicates = int(frame["duplicate"].sum())
    missing = int(frame["missing_po"].sum())
    outstanding = money(frame.loc[frame["payment_date"].isna(), "amount_pkr"])
    # Match supported dataset-wide questions only.
    patterns = (
        (r"(summari[sz]e (the )?audit|audit summary|audit overview)",
         f"**Audit summary**\n\n"
         f"- **{len(frame):,}** invoice records totaling **{total}**\n"
         f"- **{flagged:,}** flagged records, including **{high:,}** high risk\n"
         f"- **{late:,}** paid late, **{duplicates:,}** duplicate copies, "
         f"**{missing:,}** missing PO numbers\n"
         f"- **{outstanding}** outstanding"),
        (r"(total payables?|total invoice value|how much (is )?(the )?total payable)",
         f"Total invoice value across **{len(frame):,}** records is **{total}**. "
         f"Unpaid invoice value is **{outstanding}**."),
        (r"(duplicate(s| invoices?)?|how many (duplicate invoices?|duplicates)( are there)?)",
         f"**{duplicates:,}** duplicate invoice copies. The first record for each vendor and invoice number is excluded."),
        (r"(late payments?|paid late|how many (late payments?|invoices were paid late)( are there)?)",
         f"**{late:,}** invoice records were paid after their due date."),
        (r"(missing po( numbers?)?|how many invoices (have|are missing) (missing )?po numbers?)",
         f"**{missing:,}** invoice records have a missing PO number."),
    )
    query = re.sub(r"^(please |show me |tell me (about |the )?|what (is|are) the )", "", query)
    for pattern, response in patterns:
        if re.fullmatch(pattern, query):
            return response
    if re.fullmatch(r"(top )?(high risk|risky) vendors", query):
        counts = vendor_counts(frame).head(5)
        if counts.empty:
            return "There are **0** vendors with high-risk invoices."
        return "**Top vendors by high-risk invoice count**\n\n" + "\n".join(
            f"- {row.vendor}: **{row.high_risk:,}**" for row in counts.itertuples(index=False)
        )
    return UNKNOWN
