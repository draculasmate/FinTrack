import pandas as pd


# Фільтрація операцій за періодом
def filter_by_period(df, start_date, end_date):
    data = df.copy()

    data["operation_date"] = pd.to_datetime(
        data["operation_date"]
    )

    return data[
        (data["operation_date"].dt.date >= start_date)
        & (data["operation_date"].dt.date <= end_date)
    ]


# Розрахунок основних фінансових показників
def calculate_summary(df):
    income = df.loc[df["amount"] > 0, "amount"].sum()

    expenses = abs(
        df.loc[df["amount"] < 0, "amount"].sum()
    )

    return {
        "income": round(float(income), 2),
        "expenses": round(float(expenses), 2),
        "result": round(float(income - expenses), 2),
        "count": len(df)
    }


# Структура списань за категоріями
def expenses_by_category(df):
    expenses = df[df["amount"] < 0].copy()

    expenses["amount"] = expenses["amount"].abs()

    expenses["category"] = expenses["category"].fillna(
        "Інше"
    )

    result = (
        expenses.groupby("category")["amount"]
        .sum()
        .reset_index()
        .sort_values("amount", ascending=False)
    )

    return result


# Динаміка надходжень та списань за місяцями
def monthly_cash_flow(df):
    data = df.copy()

    data["operation_date"] = pd.to_datetime(
        data["operation_date"]
    )

    data["month"] = (
        data["operation_date"]
        .dt.to_period("M")
        .astype(str)
    )

    data["income"] = data["amount"].clip(lower=0)

    data["expenses"] = (
        -data["amount"].clip(upper=0)
    )

    result = (
        data.groupby("month")[["income", "expenses"]]
        .sum()
        .reset_index()
        .sort_values("month")
    )

    return result


# Динаміка залишку коштів
def balance_history(df):
    data = df.copy()

    data["operation_date"] = pd.to_datetime(
        data["operation_date"]
    )

    return data.sort_values(
        "operation_date",
        kind="stable"
    )[["operation_date", "balance"]]
