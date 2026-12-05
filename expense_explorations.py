import csv
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

Expense = dict[str, object]


def _parse_date(value: str | date) -> date:
    """Return a date from YYYY-MM-DD input, or raise ValueError."""
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError) as error:
        raise ValueError("Dates must use YYYY-MM-DD format.") from error


def _parse_amount(value: str | int | float | Decimal) -> Decimal:
    """Return a positive Decimal amount, or raise ValueError."""
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError("Amount must be a valid number.") from error
    if amount <= 0:
        raise ValueError("Amount must be positive.")
    return amount


def load_expenses(csv_path: str | Path) -> list[Expense]:
    """Load CSV records and convert dates and amounts to useful Python types."""
    with open(csv_path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required_columns = {
            "expense_id",
            "date",
            "category",
            "description",
            "amount",
            "payment_method",
        }
        if reader.fieldnames is None or not required_columns.issubset(
            reader.fieldnames
        ):
            raise ValueError(f"CSV must include: {', '.join(sorted(required_columns))}")

        expenses: list[Expense] = []
        for row in reader:
            expenses.append(
                {
                    "expense_id": int(row["expense_id"]),
                    "date": _parse_date(row["date"]),
                    "category": row["category"].strip(),
                    "description": row["description"].strip(),
                    "amount": _parse_amount(row["amount"]),
                    "payment_method": row["payment_method"].strip(),
                }
            )
    return expenses


def search_expenses(
    expenses: Iterable[Expense],
    *,
    category: str | None = None,
    description: str | None = None,
) -> list[Expense]:
    """Find expenses by category and/or a case-insensitive description phrase.

    If both arguments are given, a record must match both.
    """
    category_query = category.strip().casefold() if category else None
    description_query = description.strip().casefold() if description else None

    return [
        expense
        for expense in expenses
        if (
            category_query is None
            or str(expense["category"]).casefold() == category_query
        )
        and (
            description_query is None
            or description_query in str(expense["description"]).casefold()
        )
    ]


def sort_expenses(
    expenses: Iterable[Expense], *, by: str = "date", descending: bool = False
) -> list[Expense]:
    """Sort expenses by 'date' or 'amount' without changing the original collection."""
    if by not in {"date", "amount"}:
        raise ValueError("Sort field must be 'date' or 'amount'.")
    return sorted(expenses, key=lambda expense: expense[by], reverse=descending)


def calculate_spending_by_category(expenses: Iterable[Expense]) -> dict[str, Decimal]:
    """Return total spending per category, alphabetized by category name."""
    totals: defaultdict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for expense in expenses:
        totals[str(expense["category"])] += expense["amount"]  # type: ignore[operator]
    return dict(sorted(totals.items()))
