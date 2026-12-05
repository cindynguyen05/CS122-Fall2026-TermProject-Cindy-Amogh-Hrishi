"""Set up the SQLite database and work with saved expenses."""

import csv
from datetime import date

from sqlalchemy import (CheckConstraint,
                        Column, 
                        Date, 
                        Float, 
                        ForeignKey,
                        Integer, 
                        String, 
                        create_engine)

from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from expense import Expense
from validation import validate_text


Base = declarative_base()

#uses a new file so old expense.db is not overwritten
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

    expense_id = Column(Integer, primary_key=True)
    expense_date = Column(Date, nullable=False)
    category_id = Column(Integer, ForeignKey("categories.category_id"), nullable=False)
    description = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    payment_method_id = Column(Integer, ForeignKey("payment_methods.payment_method_id"), nullable=False)

    # Relationships to the category and payment method records
    category = relationship("CategoryRecord", back_populates="expenses")
    payment_method = relationship("PaymentMethodRecord", back_populates="expenses")
    
    DEFAULT_CATEGORIES = ["Food", 
                          "Transportation",
                          "Entertainment",
                          "Groceries",
                          "Other"]

    DEFAULT_PAYMENT_METHODS = ["Cash",
                            "Credit Card",
                            "Debit Card",
                            "Other"]



def initialize_database():
    """Create the expenses table if it does not exist."""
    Base.metadata.create_all(engine)

    with Session() as session:
        for name in ExpenseRecord.DEFAULT_CATEGORIES:
            if session.query(CategoryRecord).filter_by(name=name).first() is None:
                session.add(CategoryRecord(name=name))
        for name in ExpenseRecord.DEFAULT_PAYMENT_METHODS:
            if session.query(PaymentMethodRecord).filter_by(name=name).first() is None:
                session.add(PaymentMethodRecord(name=name))
        session.commit()

def _get_or_create_category(session, name):
    """find category by name, create if it does not exist."""
    name = validate_text(name, "Category")
    category = session.query(CategoryRecord).filter_by(name=name).first()

    if category is None:
        category = CategoryRecord(name=name)
        session.add(category)
        session.flush()  # Assign an ID before using this row elsewhere.

    return category

def _get_or_create_payment_method(session, name):
    """find payment method by name, create if it does not exist."""
    name = validate_text(name, "Payment Method")
    payment_method = session.query(PaymentMethodRecord).filter_by(name=name).first()

    if payment_method is None:
        payment_method = PaymentMethodRecord(name=name)
        session.add(payment_method)
        session.flush()  # Assign an ID before using this row elsewhere.

    return payment_method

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
        category = _get_or_create_category(session, expense.category)
        payment_method = _get_or_create_payment_method(
            session, expense.payment_method
        )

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


def load_expenses():
    """Read all expenses, ordered by ID, as Expense objects."""
    with Session() as session:
        records = (
            session.query(ExpenseRecord)
            .order_by(ExpenseRecord.expense_id)
            .all()
        )
        return [_to_expense(record) for record in records]


def update_expense(expense_id, updated_expense):
    """Replace the saved data for an expense with the given ID."""
    with Session() as session:
        record = session.get(ExpenseRecord, expense_id)

        if record is None:
            raise ValueError(f"Expense ID {expense_id} was not found.")

        category = _get_or_create_category(session, updated_expense.category)
        payment_method = _get_or_create_payment_method(
            session, updated_expense.payment_method
        )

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

def import_csv_if_empty(filename):
    """Import the CSV expenses only when the table is empty."""
    with Session() as session:
        if session.query(ExpenseRecord).first() is not None:
            return

        with open(filename, newline="", encoding="utf-8") as file:
            
            reader = csv.DictReader(file)
            required_columns = {"expense_id", "date", "category", "description", "amount", "payment_method"}
            if not required_columns.issubset(reader.fieldnames):
                raise ValueError("CSV file is missing required columns.")

            for row_number, row in enumerate(reader, start=2):
                try:
                    category = _get_or_create_category(session, row["category"])
                    payment_method = _get_or_create_payment_method(
                        session, row["payment_method"]
                    )

                    session.add(
                        ExpenseRecord(
                            expense_id=int(row["expense_id"]),
                            expense_date=date.fromisoformat(row["date"]),
                            category=category,
                            description=row["description"].strip(),
                            amount=float(row["amount"]),
                            payment_method=payment_method,
                        )
                    )
                except (ValueError, TypeError) as error:
                    session.rollback()
                    raise ValueError(
                        f"Invalid expense on CSV row {row_number}: {error}"
                    ) from error

        session.commit()

