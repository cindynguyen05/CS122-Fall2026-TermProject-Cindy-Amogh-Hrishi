"""Demonstrate classes"""

from sqlalchemy.exc import SQLAlchemyError

from database import (
    import_csv_if_empty,
    initialize_database,
    load_expenses,
)
from expense_manager import ExpenseDataError, ExpenseManager
from visualizations import create_spending_visualizations


def main():
    """Start the app's current command-line workflow."""
    manager = ExpenseManager()

    try:
        # Create the normalized tables and starter lookup rows.
        initialize_database()

        # Load sample data on the first run only.
        import_csv_if_empty("sample_data.csv")

        # Put database expenses into the manager for display and analysis.
        for expense in load_expenses():
            manager.add_expense(expense)

        manager.display_expenses()
        print(f"\nTotal spending: ${manager.total_spending():.2f}")

        # Create charts from the loaded Expense objects.
        category_chart, monthly_chart = create_spending_visualizations(
            manager.get_all_expenses()
        )
        print(f"Charts saved to {category_chart} and {monthly_chart}.")

    except (ExpenseDataError, OSError, ValueError) as error:
        print(f"Error: {error}")
    except SQLAlchemyError as error:
        print(f"Database error: {error}")


if __name__ == "__main__":
    main()
