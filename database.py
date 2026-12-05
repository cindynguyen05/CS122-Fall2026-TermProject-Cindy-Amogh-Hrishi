"""Set up the SQLite database and work with saved expenses."""

import csv
from datetime import date
from math import isfinite

from sqlalchemy import (
    Column,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Index,
    create_engine,
    func,
    or_,
)

from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import declarative_base, relationship, joinedload, sessionmaker

from expense import Expense
from validation import ExpenseValidationError, validate_text

Base = declarative_base()

# uses a new file so old expense.db is not overwritten
# avoids overwriting the existing expense.db file
engine = create_engine("sqlite:///expenses_normalized.db")
Session = sessionmaker(bind=engine)


# Define the database models for categories, payment methods, and expenses
class CategoryRecord(Base):
    """A category that can be shared by many expenses."""

    __tablename__ = "categories"

    category_id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)

    expenses = relationship("ExpenseRecord", back_populates="category")


# Define the database model for payment methods
class PaymentMethodRecord(Base):
    """A payment method that can be shared by many expenses."""

    __tablename__ = "payment_methods"

    payment_method_id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)

    expenses = relationship("ExpenseRecord", back_populates="payment_method")


# Define the database model for expenses
class ExpenseRecord(Base):
    """A row in the expenses table."""

    __tablename__ = "expenses"
    __table_args__ = (
        Index("idx_expenses_date", "expense_date"),
        Index("idx_expenses_category", "category_id"),
        Index("idx_expenses_payment_method", "payment_method_id"),
        Index("idx_expenses_amount", "amount"),
    )

    expense_id = Column(Integer, primary_key=True)
    expense_date = Column(Date, nullable=False)
    category_id = Column(Integer, ForeignKey("categories.category_id"), nullable=False)
    description = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    payment_method_id = Column(
        Integer, ForeignKey("payment_methods.payment_method_id"), nullable=False
    )

    # Relationships to the category and payment method records
    category = relationship("CategoryRecord", back_populates="expenses")
    payment_method = relationship("PaymentMethodRecord", back_populates="expenses")

    DEFAULT_CATEGORIES = [
        "Food",
        "Transportation",
        "Entertainment",
        "Groceries",
        "Other",
    ]

    DEFAULT_PAYMENT_METHODS = ["Cash", "Credit Card", "Debit Card", "Other"]


def initialize_database():
    """Create tables and seed the default lookup values."""
    Base.metadata.create_all(engine)
    for index in ExpenseRecord.__table__.indexes:
        index.create(engine, checkfirst=True)

    with Session.begin() as session:
        for model, names in (
            (CategoryRecord, ExpenseRecord.DEFAULT_CATEGORIES),
            (PaymentMethodRecord, ExpenseRecord.DEFAULT_PAYMENT_METHODS),
        ):
            statement = insert(model).values([{"name": name} for name in names])
            session.execute(statement.on_conflict_do_nothing(index_elements=["name"]))


def _get_category(session, name):
    name = validate_text(name, "Category")
    category = session.query(CategoryRecord).filter_by(name=name).one_or_none()
    if category is None:
        raise ValueError(f"Unknown category: {name}")
    return category


def _get_payment_method(session, name):
    name = validate_text(name, "Payment Method")
    method = session.query(PaymentMethodRecord).filter_by(name=name).one_or_none()
    if method is None:
        raise ValueError(f"Unknown payment method: {name}")
    return method


def _to_expense(record):
    """Convert a database ExpenseRecord to an Expense object."""
    return Expense(
        expense_id=record.expense_id,
        date=record.expense_date,
        category=record.category.name,
        description=record.description,
        amount=record.amount,
        payment_method=record.payment_method.name,
    )


def add_expense(expense):
    """Save one Expense object to the database."""
    with Session() as session:
        category = _get_category(session, expense.category)
        payment_method = _get_payment_method(session, expense.payment_method)

        record = ExpenseRecord(
            expense_id=expense.expense_id,
            expense_date=expense.date,
            category=category,
            description=expense.description,
            amount=expense.amount,
            payment_method=payment_method,
        )
        session.add(record)
        session.commit()


def get_expense(expense_id):
    """Return one expense by ID, or None if it doesn't exist."""
    with Session() as session:
        record = session.get(
            ExpenseRecord,
            expense_id,
            options=(
                joinedload(ExpenseRecord.category),
                joinedload(ExpenseRecord.payment_method),
            ),
        )
        return _to_expense(record) if record is not None else None


def load_expenses():
    """Read all expenses, ordered by ID, as Expense objects."""
    with Session() as session:
        records = (
            session.query(ExpenseRecord)
            .options(
                joinedload(ExpenseRecord.category),
                joinedload(ExpenseRecord.payment_method),
            )
            .order_by(ExpenseRecord.expense_id)
            .all()
        )
        return [_to_expense(record) for record in records]


def query_expenses(
    *,
    search="",
    category="",
    payment_method="",
    start=None,
    end=None,
    minimum=None,
    maximum=None,
    sort="date_desc",
    page=1,
    page_size=25,
):
    """Return one page, category totals, match count, and effective page."""
    sort_options = {
        "date_desc": ExpenseRecord.expense_date.desc(),
        "date_asc": ExpenseRecord.expense_date.asc(),
        "amount_desc": ExpenseRecord.amount.desc(),
        "amount_asc": ExpenseRecord.amount.asc(),
    }

    with Session() as session:
        # Keep the summary and page reads on the same SQLite snapshot.
        session.connection().exec_driver_sql("BEGIN")
        query = session.query(ExpenseRecord.expense_id, ExpenseRecord.category_id, ExpenseRecord.amount)

        if search or category:
            query = query.join(ExpenseRecord.category)

        if search:
            term = search.lower()
            query = query.filter(
                or_(
                    func.instr(func.lower(ExpenseRecord.description), term) > 0,
                    func.instr(func.lower(CategoryRecord.name), term) > 0,
                )
            )

        if category:
            query = query.filter(CategoryRecord.name == category)
        if payment_method:
            query = query.join(ExpenseRecord.payment_method).filter(
                PaymentMethodRecord.name == payment_method
            )
        if start is not None:
            query = query.filter(ExpenseRecord.expense_date >= start)
        if end is not None:
            query = query.filter(ExpenseRecord.expense_date <= end)
        if minimum is not None:
            query = query.filter(ExpenseRecord.amount >= minimum)
        if maximum is not None:
            query = query.filter(ExpenseRecord.amount <= maximum)

        matching = query.cte("matching_expenses")
        summary = (
            session.query(
                CategoryRecord.name,
                func.sum(matching.c.amount).label("spending"),
                func.count().label("expense_count"),
            )
            .select_from(matching)
            .join(CategoryRecord, CategoryRecord.category_id == matching.c.category_id)
            .group_by(CategoryRecord.category_id, CategoryRecord.name)
            .order_by(func.sum(matching.c.amount).desc(), CategoryRecord.name)
            .all()
        )
        match_count = sum(row.expense_count for row in summary)
        last_page = max(1, (match_count + page_size - 1) // page_size)
        page = min(max(1, page), last_page)

        rows = (
            session.query(ExpenseRecord)
            .join(matching, matching.c.expense_id == ExpenseRecord.expense_id)
            .options(
                joinedload(ExpenseRecord.category),
                joinedload(ExpenseRecord.payment_method),
            )
            .order_by(
                sort_options.get(sort, sort_options["date_desc"]),
                ExpenseRecord.expense_id,
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        expenses = [_to_expense(record) for record in rows]
        category_totals = [(row.name, row.spending) for row in summary]
        return expenses, category_totals, match_count, page


def update_expense(expense_id, updated_expense):
    """Replace the saved data for an expense with the given ID."""
    with Session() as session:
        record = session.get(ExpenseRecord, expense_id)

        if record is None:
            raise ValueError(f"Expense ID {expense_id} was not found.")

        category = _get_category(session, updated_expense.category)
        payment_method = _get_payment_method(session, updated_expense.payment_method)

        record.expense_date = updated_expense.date
        record.category = category
        record.description = updated_expense.description
        record.amount = updated_expense.amount
        record.payment_method = payment_method
        session.commit()


def delete_expense(expense_id):
    """Delete the expense with the given ID."""
    with Session() as session:
        record = session.get(ExpenseRecord, expense_id)

        if record is None:
            raise ValueError(f"Expense ID {expense_id} was not found.")

        session.delete(record)
        session.commit()


def get_categories():
    with Session() as session:
        rows = (
            session.query(CategoryRecord)
            .order_by(CategoryRecord.name == "Other", CategoryRecord.name)
            .all()
        )
        return [row.name for row in rows]


def get_payment_methods():
    with Session() as session:
        rows = (
            session.query(PaymentMethodRecord)
            .order_by(
                PaymentMethodRecord.name == "Other",
                PaymentMethodRecord.name,
            )
            .all()
        )
        return [row.name for row in rows]


def import_csv_if_empty(filename):
    """Validate and import the whole CSV if the expenses table is empty."""
    with Session.begin() as session:
        if session.query(ExpenseRecord).first() is not None:
            return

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
                raise ValueError("CSV file is missing required columns.")

            categories = {record.name: record for record in session.query(CategoryRecord)}
            methods = {record.name: record for record in session.query(PaymentMethodRecord)}
            seen_ids = set()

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
                    if not isfinite(expense.amount) or expense.amount <= 0:
                        raise ValueError("Amount must be a finite number greater than zero.")
                    if expense.expense_id in seen_ids:
                        raise ValueError(f"Expense ID {expense.expense_id} already exists.")
                    if expense.category not in categories:
                        raise ValueError(f"Unknown category: {expense.category}")
                    if expense.payment_method not in methods:
                        raise ValueError(f"Unknown payment method: {expense.payment_method}")

                    session.add(
                        ExpenseRecord(
                            expense_id=expense.expense_id,
                            expense_date=expense.date,
                            category=categories[expense.category],
                            description=expense.description,
                            amount=expense.amount,
                            payment_method=methods[expense.payment_method],
                        )
                    )
                    seen_ids.add(expense.expense_id)
                except (ValueError, TypeError, ExpenseValidationError) as error:
                    raise ValueError(
                        f"Invalid expense on CSV row {row_number}: {error}"
                    ) from error
