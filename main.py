"""Demonstrate classes"""

from expense_manager import ExpenseManager
from expense_manager import ExpenseDataError
from visualizations import create_spending_visualizations
from sqlalchemy.exc import SQLAlchemyError
from database import initialize_database, import_csv_if_empty, load_expenses


def main():
    manager = ExpenseManager()
    try:
        initialize_database()
        import_csv_if_empty("sample_data.csv")

        for expense in load_expenses():
            manager.add_expense(expense)

        manager.display_expenses()
        category_chart, monthly_chart = create_spending_visualizations(
            manager.get_all_expenses()
        )
        print(f"\nCharts saved to {category_chart} and {monthly_chart}.")
    except (OSError, ValueError) as error:
        print(f"Error: {error}")
    except SQLAlchemyError as error:
        print(f"Database error: {error}")

if __name__ == "__main__":
    main()
