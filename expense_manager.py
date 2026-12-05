"""Keep track of multiple expenses."""

import csv
from datetime import date

from expense import Expense
from validation import ExpenseValidationError


class ExpenseDataError(Exception):
    """Raised when the CSV file cannot be read as expense data."""


class ExpenseManager:
    """Store expenses by ID in insertion order."""

    def __init__(self):
        self._expenses_by_id = {}

    @property
    def expenses(self):
        """Return a list of expenses in insertion order."""
        return list(self._expenses_by_id.values())

    def add_expense(self, expense):
        """Add an expense with a unique ID."""
        if not isinstance(expense, Expense):
            raise TypeError("Only Expense objects can be added.")
        expense_id = expense.expense_id
        if expense_id in self._expenses_by_id:
            raise ExpenseValidationError(f"Expense ID {expense_id} already exists.")
        self._expenses_by_id[expense_id] = expense

    def display_expenses(self):
        """Print each expense in insertion order."""
        if not self._expenses_by_id:
            print("No expenses to display.")
            return

        for expense in self._expenses_by_id.values():
            print(expense)

    def get_all_expenses(self):
        """Return a list of all expenses."""
        return self.expenses

    def total_spending(self):
        """Return the sum of all expense amounts."""
        return sum(expense.amount for expense in self._expenses_by_id.values())

    def load_from_csv(self, filename):
        """Append expenses from a CSV after all its rows pass validation."""
        pending = ExpenseManager()
        try:
            with open(filename, newline="", encoding="utf-8") as file:
                reader = csv.DictReader(file)
                required_columns = {
                    "expense_id",
                    "date",
                    "category",
                    "description",
                    "amount",
                    "payment_method",
                }
                if not required_columns.issubset(reader.fieldnames or []):
                    raise ExpenseDataError("CSV file is missing required columns.")

                for row_number, row in enumerate(reader, start=2):
                    try:
                        expense = Expense(
                            expense_id=int(row["expense_id"]),
                            date=date.fromisoformat(row["date"]),
                            category=row["category"],
                            description=row["description"],
                            amount=float(row["amount"]),
                            payment_method=row["payment_method"],
                        )
                        if expense.expense_id in self._expenses_by_id:
                            raise ExpenseValidationError(
                                f"Expense ID {expense.expense_id} already exists."
                            )
                        pending.add_expense(expense)
                    except (ValueError, TypeError, ExpenseValidationError) as exc:
                        raise ExpenseDataError(
                            f"Invalid expense on CSV row {row_number}: {exc}"
                        ) from exc
        except FileNotFoundError as exc:
            raise ExpenseDataError(f"Could not find CSV file: {filename}") from exc
        except OSError as exc:
            raise ExpenseDataError(f"Could not read CSV file: {exc}") from exc

        self._expenses_by_id.update(pending._expenses_by_id)
