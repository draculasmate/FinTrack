import pandas as pd


def get_month_transactions(df, year, month):
    """Отримує операції за вибраний місяць."""

    data = df.copy()

    if data.empty:
        return data

    data["operation_date"] = pd.to_datetime(
        data["operation_date"]
    )

    return data[
        (data["operation_date"].dt.year == year)
        & (data["operation_date"].dt.month == month)
    ]


def calculate_month_expenses(df, year, month):
    """Розраховує загальну суму списань за місяць."""

    data = get_month_transactions(df, year, month)

    if data.empty:
        return 0.0

    expenses = abs(
        data.loc[data["amount"] < 0, "amount"].sum()
    )

    return round(float(expenses), 2)


def calculate_category_expenses(df, year, month):
    """Розраховує списання за категоріями."""

    data = get_month_transactions(df, year, month)

    if data.empty:
        return {}

    expenses = data[data["amount"] < 0].copy()

    expenses["amount"] = expenses["amount"].abs()

    expenses["category"] = expenses["category"].fillna(
        "Інше"
    )

    result = expenses.groupby("category")["amount"].sum()

    return {
        category: round(float(amount), 2)
        for category, amount in result.items()
    }


def calculate_budget_status(limit_amount, actual_amount):
    """Розраховує стан використання бюджету."""

    limit_amount = round(float(limit_amount), 2)
    actual_amount = round(float(actual_amount), 2)

    remaining = round(limit_amount - actual_amount, 2)

    if limit_amount > 0:
        percentage = actual_amount / limit_amount * 100
    else:
        percentage = None

    if actual_amount > limit_amount:
        status = "Перевищено"
    elif percentage is not None and percentage >= 90:
        status = "Наближення до ліміту"
    else:
        status = "У межах бюджету"

    return {
        "limit": limit_amount,
        "actual": actual_amount,
        "remaining": remaining,
        "percentage": (
            round(percentage, 1)
            if percentage is not None
            else None
        ),
        "exceeded": max(0.0, -remaining),
        "status": status
    }
