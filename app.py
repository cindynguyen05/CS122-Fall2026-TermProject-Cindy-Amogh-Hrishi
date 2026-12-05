"""Run the expense tracker web application."""

from datetime import date

from flask import Flask, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from database import (
    add_expense,
    delete_expense,
    import_csv_if_empty,
    initialize_database,
    load_expenses,
    update_expense,
)
from expense import Expense


app = Flask(__name__)

# Set the secret key for Flask to enable session management and flash messages
app.secret_key = "expense-tracker-project"

def get_next_expense_id():
    """Choose the next ID after the highest ID currently saved."""
    expenses = load_expenses()
    if not expenses:
        return 1
    return max(expense.expense_id for expense in expenses) + 1


def expense_from_form(expense_id):
    """Validate form values by creating an Expense object."""
    return Expense(
        expense_id=expense_id,
        date=date.fromisoformat(request.form["date"]),
        category=request.form["category"],
        description=request.form["description"],
        amount=request.form["amount"],
        payment_method=request.form["payment_method"],
    )


@app.route("/")
def index():
    """Show all expenses and a total."""
    expenses = load_expenses()
    total = sum(expense.amount for expense in expenses)
    return render_template("index.html", expenses=expenses, total=total)


@app.route("/expenses/add", methods=["GET", "POST"])
def add():
    """Display the add form and save a submitted expense."""
    if request.method == "POST":
        try:
            expense = expense_from_form(get_next_expense_id())
            add_expense(expense)
            flash("Expense added.")
            return redirect(url_for("index"))
        except (ValueError, TypeError, KeyError, SQLAlchemyError) as error:
            flash(f"Could not add expense: {error}")

    return render_template(
        "expense_form.html",
        page_title="Add Expense",
        expense=None,
    )


@app.route("/expenses/<int:expense_id>/edit", methods=["GET", "POST"])
def edit(expense_id):
    """Display the edit form and save changes to an existing expense."""
    expenses = load_expenses()
    expense = next(
        (item for item in expenses if item.expense_id == expense_id),
        None,
    )

    if expense is None:
        flash("Expense not found.")
        return redirect(url_for("index"))

    if request.method == "POST":
        try:
            updated = expense_from_form(expense_id)
            update_expense(expense_id, updated)
            flash("Expense updated.")
            return redirect(url_for("index"))
        except (ValueError, TypeError, KeyError, SQLAlchemyError) as error:
            flash(f"Could not update expense: {error}")

    return render_template(
        "expense_form.html",
        page_title="Edit Expense",
        expense=expense,
    )


@app.route("/expenses/<int:expense_id>/delete", methods=["POST"])
def delete(expense_id):
    """Delete an expense after the user submits the delete button."""
    try:
        delete_expense(expense_id)
        flash("Expense deleted.")
    except (ValueError, SQLAlchemyError) as error:
        flash(f"Could not delete expense: {error}")

    return redirect(url_for("index"))


if __name__ == "__main__":
    # Create the tables and import sample rows the first time the app runs.
    initialize_database()
    import_csv_if_empty("sample_data.csv")

    # Open http://127.0.0.1:5000 in your browser.
    app.run(debug=True)