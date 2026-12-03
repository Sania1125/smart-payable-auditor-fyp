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


def answer_overview(question, frame):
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


def answer(question, frame):
    """Answer common audit questions from the current ledger and audit settings."""
    query = " ".join(re.findall(r"[a-z0-9]+", question.lower()))
    if not query:
        return UNKNOWN

    if re.search(r"\b(?:forecast|predict|tax|fraud|legal|tomorrow|yesterday|last month|this month|next month|last year|this year)\b", query):
        return UNKNOWN

    if re.search(r"\b(risk score|approval limit|risk rules|risk flags|audit rules|duplicate rule)\b", query) and re.match(
        r"(how|what|why|explain|define)", query
    ) and not re.search(r"\b(how many|how much|which)\b", query) and not re.search(r"\b(?:inv|row) \d+", query):
        return (f"The demo approval limit is **PKR {LIMIT:,}**. Amounts from "
                f"**PKR {int(LIMIT * .98):,}** up to that limit receive 1 point. "
                "Duplicate copies receive 3 points, missing POs 2, and late payments 1. "
                "A score of 0 is Low, 1–2 is Medium, and 3 or more is High. "
                "Duplicate copies are counted after the first matching vendor and invoice number.")

    if re.fullmatch(r"(help|what can (i ask|you do)|show (me )?(examples|questions))", query):
        return ("Try **Why was ROW-01971 flagged?**, **How many invoices are unpaid?**, "
                "**Total payable for Finance in March 2026**, **Flagged invoices by department**, "
                "or **How is the risk score calculated?** Use a month and year for date filters.")

    refs = re.findall(r"\b(inv|row) (\d+)\b", query)
    if refs:
        if len(refs) != 1:
            return UNKNOWN
        prefix, number = refs[0]
        ref = f"{prefix.upper()}-{number.zfill(5)}"
        column = "invoice_number" if prefix == "inv" else "record_id"
        rows = frame.loc[frame[column].str.upper().eq(ref)]
        if rows.empty:
            return f"**{ref}** does not appear in the current ledger."
        details = []
        for row in rows.head(5).itertuples(index=False):
            paid = row.payment_date.strftime("%d %b %Y") if pd.notna(row.payment_date) else "Unpaid"
            po = row.po_number if pd.notna(row.po_number) and str(row.po_number).strip() else "Missing"
            details.append(
                f"- **{row.record_id} · {row.invoice_number}** — {row.vendor}, {row.department}. "
                f"**PKR {row.amount_pkr:,.2f}**; PO {po}; due {row.due_date:%d %b %Y}; "
                f"payment {paid}; **{row.risk_flag}** risk ({row.risk_score} points). "
                f"{row.reasons or 'No flags.'}"
            )
        return f"**{len(rows):,} matching ledger rows**\n\n" + "\n".join(details)

    overview = answer_overview(question, frame)
    if overview != UNKNOWN:
        return overview

    selected = frame
    filters = []
    if re.search(r"\b(?:overdue|past due)\b", query):
        today = pd.Timestamp.now(tz="Asia/Karachi").tz_localize(None).normalize()
        selected = selected.loc[selected["payment_date"].isna() & selected["due_date"].lt(today)]
        filters.append(f"unpaid and past due as of {today:%d %b %Y}, Pakistan time")
    terms = {
        "duplicate": (r"\bduplicates?\b", "duplicate copies"),
        "late": (r"\b(?:paid late|late payments?|late invoices?)\b", "paid late"),
        "missing_po": (r"\b(?:missing|without|no) (?:a )?(?:po|purchase orders?)\b", "missing PO"),
        "near_limit": (r"\b(?:near|below|under|close to) (?:the )?(?:approval (?:limit|threshold)|limit)\b", "near approval limit"),
    }
    for column, (pattern, label) in terms.items():
        if re.search(pattern, query):
            selected = selected.loc[selected[column]]
            filters.append(label)
    if re.search(r"\b(?:unpaid|outstanding|open invoices?)\b", query):
        selected = selected.loc[selected["payment_date"].isna()]
        filters.append("unpaid")
    for level in ("high", "medium", "low"):
        if re.search(rf"\b{level} risk\b", query):
            selected = selected.loc[selected["risk_flag"].eq(level.title())]
            filters.append(f"{level} risk")
    if re.search(r"\bflagged\b", query):
        selected = selected.loc[selected["risk_score"].gt(0)]
        filters.append("flagged")

    match = re.search(r"\b(january|february|march|april|may|june|july|august|september|october|november|december) (20\d{2})\b", query)
    if match:
        period = pd.to_datetime(match.group(), format="%B %Y").to_period("M")
        selected = selected.loc[selected["invoice_date"].dt.to_period("M").eq(period)]
        filters.append(f"invoice month {period}")
    elif re.search(r"\b20\d{2}\b", query):
        years = set(re.findall(r"\b20\d{2}\b", query))
        if len(years) != 1 or re.search(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|before|after|between|from|since)\b", query):
            return UNKNOWN
        year = int(years.pop())
        selected = selected.loc[selected["invoice_date"].dt.year.eq(year)]
        filters.append(f"invoice year {year}")

    has_entity = False
    for column in ("vendor", "department"):
        names = [
            name for name in frame[column].dropna().unique()
            if re.search(rf"\b{re.escape(str(name).lower())}\b", query)
        ]
        if len(names) > 1:
            return UNKNOWN
        if names:
            selected = selected.loc[selected[column].eq(names[0])]
            filters.append(str(names[0]))
            has_entity = True

    group = re.search(r"\bby (vendor|department)s?\b", query)
    scoped_entity = re.search(r"\b(?:for|from) ([a-z][a-z ]*)", query)
    if scoped_entity and not has_entity and not re.match(
        r"(the (ledger|dataset|audit)|all invoices)\b", scoped_entity.group(1)
    ):
        return UNKNOWN

    total = re.search(r"\b(?:amount|total|value|how much|sum|balance|payables?)\b", query)
    count = re.search(r"\b(?:count|how many|number of|list|show|which|breakdown)\b", query)
    if re.search(r"\b(?:average|median|minimum|maximum|oldest|newest|without duplicates|exclude|excluding|not| or )\b", query):
        return UNKNOWN
    if not (total or count or filters or group):
        return UNKNOWN
    if not re.search(
        r"\b(?:invoices?|invoice|payables?|payments?|paid|unpaid|outstanding|overdue|duplicates?|flagged|"
        r"po|purchase orders?|risk|ledger|audit|approval|balance|vendors?|departments?)\b", query
    ):
        return UNKNOWN

    scope = f" ({', '.join(filters)})" if filters else ""
    if group:
        grouped = selected.groupby(group.group(1))["amount_pkr"]
        stats = grouped.sum() if total else grouped.size()
        top = stats.sort_values(ascending=False).head(10)
        if top.empty:
            return f"**0** matching invoice records{scope}."
        return f"**Top {len(top)} by {group.group(1)}{scope}**\n\n" + "\n".join(
            f"- {name}: **{'PKR ' + format(value, ',.2f') if total else format(value, ',d') + ' records'}**"
            for name, value in top.items()
        )
    if re.match(r"(list|show|which)\b", query) and "invoice" in query and not total:
        rows = selected.sort_values(["risk_score", "amount_pkr"], ascending=False).head(5)
        if rows.empty:
            return f"**0** matching invoice records{scope}."
        return f"**{len(selected):,} matching invoice records{scope}. First {len(rows)} by risk and value.**\n\n" + "\n".join(
            f"- **{row.record_id} · {row.invoice_number}** — {row.vendor}, PKR {row.amount_pkr:,.2f}, {row.reasons or 'no flags'}"
            for row in rows.itertuples(index=False)
        )
    return f"**{len(selected):,}** matching invoice records{scope}, totaling **{money(selected['amount_pkr'])}**."
