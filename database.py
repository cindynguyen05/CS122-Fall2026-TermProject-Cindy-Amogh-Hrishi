"""Set up the SQLite database and work with saved expenses."""

import csv
from datetime import date

from sqlalchemy import Column, Date, Float, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from expense import Expense


Base = declarative_base()

engine = create_engine("sqlite:///expenses.db")
Session = sessionmaker(bind=engine)


class ExpenseRecord(Base):
    """A row in the expenses table."""

    __tablename__ = "expenses"

    expense_id = Column(Integer, primary_key=True)
    date = Column(Date, nullable=False)
    category = Column(String, nullable=False)
    description = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    payment_method = Column(String, nullable=False)


def initialize_database():
    """Create the expenses table if it does not exist."""
    Base.metadata.create_all(engine)


def import_csv_if_empty(filename):
    """Import the CSV expenses only when the table is empty."""
    with Session() as session:
        first_expense = session.query(ExpenseRecord).first()

        if first_expense is not None:
            return

        records = []

        with open(filename, newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)

            for row in reader:
                records.append(
                    ExpenseRecord(
                        expense_id=int(row["expense_id"]),
                        date=date.fromisoformat(row["date"]),
                        category=row["category"],
                        description=row["description"],
                        amount=float(row["amount"]),
                        payment_method=row["payment_method"],
                    )
                )

        session.add_all(records)
        session.commit()


def load_expenses():
    """Load database rows as the project's Expense objects."""
    with Session() as session:
        records = (
            session.query(ExpenseRecord)
            .order_by(ExpenseRecord.expense_id)
            .all()
        )

        return [
            Expense(
                expense_id=record.expense_id,
                date=record.date,
                category=record.category,
                description=record.description,
                amount=record.amount,
                payment_method=record.payment_method,
            )
            for record in records
        ]
