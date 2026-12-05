"""Run the expense tracker web application."""

from base64 import b64encode
from datetime import date
from functools import lru_cache
from io import BytesIO
from math import isfinite
from pathlib import Path
from threading import Lock
import os
from dotenv import load_dotenv

import seaborn as sns
from flask import Flask, flash, redirect, render_template, request, url_for
from matplotlib.figure import Figure
from sqlalchemy.exc import SQLAlchemyError

from database import (
    add_expense,
    delete_expense,
    get_categories,
    get_expense,
    get_payment_methods,
    import_csv_if_empty,
    initialize_database,
    query_expenses,
    update_expense,
)
from expense import Expense

app = Flask(__name__)
load_dotenv(Path(__file__).resolve().with_name(".env"))
app.secret_key = os.environ["FLASK_SECRET_KEY"]
_chart_lock = Lock()


def expense_from_form(expense_id):
    """Validate form values by creating an Expense object."""
    expense_date = date.fromisoformat(request.form["date"])
    if expense_date > date.today():
        raise ValueError("Expense date cannot be in the future.")

    return Expense(
        expense_id=expense_id,
        date=expense_date,
        category=request.form["category"],
        description=request.form["description"],
        amount=request.form["amount"],
        payment_method=request.form["payment_method"],
    )


@lru_cache(maxsize=32)
def build_category_chart(category_totals):
    """Cache a Seaborn chart for each distinct set of category totals."""
    if not category_totals:
        return None

    categories, amounts = zip(*category_totals)
    with _chart_lock:
        figure = Figure(figsize=(6, 3), layout="constrained")
        axes = figure.subplots()
        sns.barplot(
            x=list(amounts),
            y=list(categories),
            order=list(categories),
            orient="h",
            color="#116458",
            ax=axes,
        )
        axes.set_xlabel("Spending ($)")
        axes.set_ylabel("")

        with BytesIO() as image:
            figure.savefig(image, format="png")
            return b64encode(image.getvalue()).decode("ascii")


@app.route("/")
def index():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    sort = request.args.get("sort", "date_desc")
    if sort not in {"date_desc", "date_asc", "amount_desc", "amount_asc"}:
        sort = "date_desc"

    payment_method = request.args.get("payment_method", "")
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    min_amount = request.args.get("min_amount", "")
    max_amount = request.args.get("max_amount", "")

    try:
        start = date.fromisoformat(date_from) if date_from else None
        end = date.fromisoformat(date_to) if date_to else None
        minimum = float(min_amount) if min_amount else None
        maximum = float(max_amount) if max_amount else None

        if start is not None and end is not None and start > end:
            raise ValueError("Start date must be on or before the end date.")
        for amount in (minimum, maximum):
            if amount is not None and (not isfinite(amount) or amount < 0):
                raise ValueError("Enter a valid, nonnegative amount.")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError("Minimum amount must be at most the maximum amount.")
    except ValueError as error:
        flash(f"Could not apply date or amount filters. {error}")
        start = end = minimum = maximum = None

    page_size = 25
    expenses, category_totals, match_count, page = query_expenses(
        search=search,
        category=category,
        payment_method=payment_method,
        start=start,
        end=end,
        minimum=minimum,
        maximum=maximum,
        sort=sort,
        page=request.args.get("page", 1, type=int),
        page_size=page_size,
    )

    page_count = max(1, (match_count + page_size - 1) // page_size)
    page_args = {
        key: request.args[key]
        for key in ("q", "category", "payment_method", "sort", "date_from", "date_to", "min_amount", "max_amount")
        if request.args.get(key)
    }

    return render_template(
        "index.html",
        expenses=expenses,
        match_count=match_count,
        page=page,
        page_count=page_count,
        first_result=(page - 1) * page_size + 1 if match_count else 0,
        last_result=min(page * page_size, match_count),
        page_args=page_args,
        total=sum(amount for _, amount in category_totals),
        categories=get_categories(),
        search=search,
        selected_category=category,
        sort=sort,
        payment_methods=get_payment_methods(),
        has_filters=any(
            (search, category, payment_method, date_from, date_to, min_amount, max_amount)
        ),
        category_totals=category_totals,
        category_chart=build_category_chart(tuple(category_totals)),
    )


@app.route("/expenses/add", methods=["GET", "POST"])
def add():
    """Display the add form and save a submitted expense."""
    if request.method == "POST":
        try:
            expense = expense_from_form(None)
            add_expense(expense)
            flash("Expense added.")
            return redirect(url_for("index"))
        except (ValueError, TypeError, KeyError, SQLAlchemyError) as error:
            flash(f"Could not add expense: {error}")

    return render_template(
        "expense_form.html",
        page_title="Add Expense",
        expense=None,
        categories=get_categories(),
        payment_methods=get_payment_methods(),
        today=date.today().isoformat(),
    )


@app.route("/expenses/<int:expense_id>/edit", methods=["GET", "POST"])
def edit(expense_id):
    """Display the edit form and save changes to an existing expense."""
    expense = get_expense(expense_id)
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
        categories=get_categories(),
        payment_methods=get_payment_methods(),
        today=date.today().isoformat(),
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
    initialize_database()
    project_dir = Path(__file__).resolve().parent
    sample_csv = project_dir / "data" / "sample_data.csv"
    if not sample_csv.is_file():
        sample_csv = project_dir / "sample_data.csv"
    if sample_csv.is_file():
        import_csv_if_empty(sample_csv)

    app.run(debug=True, port = 5001)
