
import streamlit as st

from database import (
    init_db,
    save_transactions,
    get_transactions,
    get_imports,
    save_budget,
    get_budgets,
    delete_budget,
    get_user_profile
)

from auth import register_user, login_user, change_password
from importer import parse_monobank, MCC_CATEGORIES
from datetime import date
from budget import (
    calculate_month_expenses,
    calculate_category_expenses,
    calculate_budget_status
)
import pandas as pd
import plotly.express as px

from analytics import (
    filter_by_period,
    calculate_summary,
    expenses_by_category,
    monthly_cash_flow,
    balance_history
)

# Налаштування сторінки
st.set_page_config(
    page_title="FinTrack",
    page_icon="💚",
    layout="wide"
)

# Ініціалізація бази даних
init_db()

# Збереження стану користувача
if "user" not in st.session_state:
    st.session_state.user = None


# Оформлення
st.markdown("""
<style>
    .stApp {
        background-color: #0b0f0e;
        color: #f1f5f3;
    }

    [data-testid="stSidebar"] {
        background-color: #111916;
        border-right: 1px solid #26352e;
    }

    h1, h2, h3 {
        color: #f1f5f3;
    }

    .main-title {
        color: #39d98a;
        font-size: 42px;
        font-weight: 800;
        text-align: center;
        margin-bottom: 5px;
    }

    .subtitle {
        color: #9aa9a1;
        text-align: center;
        margin-bottom: 30px;
    }

    div[data-testid="stForm"] {
        background-color: #141c18;
        border: 1px solid #293b31;
        border-radius: 14px;
        padding: 25px;
    }

    div.stButton > button,
    div.stFormSubmitButton > button {
        background-color: #19a765;
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
        min-height: 42px;
    }

    div.stButton > button:hover,
    div.stFormSubmitButton > button:hover {
        background-color: #22c77a;
        color: white;
        border: none;
    }

    [data-testid="stMetric"] {
        background-color: #141c18;
        border: 1px solid #293b31;
        padding: 18px;
        border-radius: 12px;
    }

    [data-testid="stMetricLabel"],
[data-testid="stMetricLabel"] p,
[data-testid="stMetricLabel"] span {
    color: #E2E8E4 !important;
    font-size: 16px !important;
    font-weight: 500 !important;
}

/* Суми фінансових показників */
[data-testid="stMetricValue"],
[data-testid="stMetricValue"] div {
    color: #39d98a !important;
    font-size: 32px !important;
    font-weight: 600 !important;
}

/* Допоміжні написи */
[data-testid="stCaptionContainer"] p {
    color: #B0BDB5 !important;
}
</style>
""", unsafe_allow_html=True)


# Екран авторизації
if st.session_state.user is None:

    st.markdown('<div class="main-title">FinTrack</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="subtitle">Твій особистий простір для управління фінансами</div>',
        unsafe_allow_html=True
    )

    left, center, right = st.columns([1, 1.2, 1])

    with center:
        tab_login, tab_register = st.tabs(["Вхід", "Реєстрація"])

        # Вхід
        with tab_login:
            st.subheader("Вітаємо знову!")
            st.write("Увійдіть до свого облікового запису.")

            with st.form("login_form"):
                username = st.text_input("Логін")
                password = st.text_input("Пароль", type="password")

                submitted = st.form_submit_button(
                    "Увійти",
                    width="stretch"
                )

            if submitted:
                user = login_user(username, password)

                if user:
                    st.session_state.user = user
                    st.rerun()
                else:
                    st.error("Неправильний логін або пароль.")

        # Реєстрація
        with tab_register:
            st.subheader("Створення акаунта")
            st.write("Зареєструйтеся, щоб почати користуватися FinTrack.")

            with st.form("register_form"):
                new_username = st.text_input("Придумайте логін")
                new_password = st.text_input(
                    "Придумайте пароль",
                    type="password"
                )
                confirm_password = st.text_input(
                    "Повторіть пароль",
                    type="password"
                )

                registered = st.form_submit_button(
                    "Зареєструватися",
                    width="stretch"
                )

            if registered:
                if new_password != confirm_password:
                    st.error("Паролі не збігаються.")
                else:
                    success, message = register_user(
                        new_username,
                        new_password
                    )

                    if success:
                        st.success(
                            "Акаунт створено! Тепер перейдіть на вкладку «Вхід»."
                        )
                    else:
                        st.error(message)


# Головна сторінка після входу
else:
    user = st.session_state.user

    # Бічне меню
    with st.sidebar:
        st.markdown("## 💚 FinTrack")
        st.write(f"Користувач: **{user['username']}**")
        st.divider()

        menu = st.radio(
            "Навігація",
            [
                "Головна",
                "Завантажити виписку",
                "Транзакції",
                "Аналітика",
                "Бюджет",
                "Налаштування"
            ]
        )

        st.divider()

        if st.button("Вийти", width="stretch"):
            st.session_state.user = None
            st.rerun()

   
    # Отримання операцій поточного користувача
    df = get_transactions(user["id"])

    # Форматування грошових сум
    def format_money(value):
        return f"{value:,.2f}".replace(",", " ").replace(".", ",") + " ₴"

    # Підготовка таблиці для відображення
    def prepare_table(data):
        table = data[[
            "operation_date",
            "description",
            "category",
            "amount",
            "balance"
        ]].copy()

        table["operation_date"] = pd.to_datetime(
            table["operation_date"]
        ).dt.strftime("%d.%m.%Y %H:%M")

        return table.rename(columns={
            "operation_date": "Дата операції",
            "description": "Опис операції",
            "category": "Категорія",
            "amount": "Сума, грн",
            "balance": "Залишок, грн"
        })

    # Головна сторінка
   
    if menu == "Головна":

        st.title("Фінансовий огляд")
        st.write(f"Раді бачити вас, {user['username']}!")

        if df.empty:
            st.info(
                "Завантажте банківську виписку, "
                "щоб отримати фінансову статистику."
            )

            col1, col2, col3 = st.columns(3)

            col1.metric("Баланс", "—")
            col2.metric("Надходження", "—")
            col3.metric("Списання", "—")

        else:
            # Розрахунок фінансових показників
            balance = df.iloc[0]["balance"]

            income = df.loc[
                df["amount"] > 0, "amount"
            ].sum()

            expenses = abs(df.loc[
                df["amount"] < 0, "amount"
            ].sum())

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Останній баланс",
                format_money(balance)
            )

            col2.metric(
                "Надходження",
                format_money(income)
            )

            col3.metric(
                "Списання",
                format_money(expenses)
            )

            last_date = pd.to_datetime(
                df.iloc[0]["operation_date"]
            )

            st.caption(
                "Баланс станом на "
                + last_date.strftime("%d.%m.%Y %H:%M")
            )

            st.divider()

            # Графіки головної сторінки
            col1, col2 = st.columns(2)

            with col1:

                st.subheader("Динаміка залишку")

                history = balance_history(df)

                fig_balance = px.line(
                    history,
                    x="operation_date",
                    y="balance",
                    labels={
                        "operation_date": "Дата",
                        "balance": "Залишок, грн"
                    }
                )

                fig_balance.update_traces(
                    line=dict(
                        color="#39D98A",
                        width=3
                    ),
                    fill="tozeroy",
                    fillcolor="rgba(57, 217, 138, 0.12)",
                    hovertemplate=(
                        "%{x|%d.%m.%Y %H:%M}<br>"
                        "%{y:,.2f} грн<extra></extra>"
                    )
                )

                fig_balance.update_layout(
                    template="plotly_dark",
                    paper_bgcolor="#0B0F0E",
                    plot_bgcolor="#0B0F0E",
                    height=330,
                    margin=dict(
                        l=10, r=10, t=20, b=10
                    )
                )

                fig_balance.update_xaxes(
                    showgrid=False,
                    tickformat="%d.%m"
                )

                fig_balance.update_yaxes(
                    gridcolor="#26352D"
                )

                st.plotly_chart(
                    fig_balance,
                    width="stretch"
                )

            with col2:

                st.subheader("Структура списань")

                categories = expenses_by_category(df)

                if not categories.empty:

                    fig_pie = px.pie(
                        categories,
                        names="category",
                        values="amount",
                        hole=0.65,
                        color_discrete_sequence=[
                            "#39D98A",
                            "#19A765",
                            "#247A55",
                            "#8BC9A7",
                            "#D4B76C",
                            "#668CBA",
                            "#A68AC7",
                            "#E08B80",
                            "#829D94"
                        ]
                    )

                    fig_pie.update_traces(
                        textposition="inside",
                        textinfo="percent",
                        hovertemplate=(
                            "%{label}<br>"
                            "%{value:,.2f} грн<br>"
                            "%{percent}<extra></extra>"
                        )
                    )

                    fig_pie.update_layout(
                        template="plotly_dark",
                        paper_bgcolor="#0B0F0E",
                        plot_bgcolor="#0B0F0E",
                        height=330,
                        margin=dict(
                            l=10, r=10, t=20, b=10
                        ),
                        legend=dict(
                            orientation="h",
                            y=-0.15,
                            x=0.5,
                            xanchor="center",
                            font=dict(size=11)
                        ),
                        annotations=[
                            dict(
                                text=(
                                    f"<b>{expenses:,.0f} ₴</b>"
                                    "<br>Списання"
                                ),
                                x=0.5,
                                y=0.5,
                                font=dict(
                                    size=16,
                                    color="#F1F5F3"
                                ),
                                showarrow=False
                            )
                        ]
                    )

                    st.plotly_chart(
                        fig_pie,
                        width="stretch"
                    )

                else:
                    st.info("Списання відсутні.")

            st.divider()

            # Останні фінансові операції
            st.subheader("Останні операції")

            st.dataframe(
                prepare_table(df.head(10)),
                width="stretch",
                hide_index=True
            )


    # Завантаження виписки
    elif menu == "Завантажити виписку":

        st.title("Завантаження виписки")

        st.write(
            "Завантажте виписку Monobank "
            "у форматі CSV."
        )

        uploaded_file = st.file_uploader(
            "Оберіть файл",
            type=["csv"]
        )

        if uploaded_file is not None:

            try:
                imported_df = parse_monobank(
                    uploaded_file.getvalue()
                )

                st.success(
                    "Файл успішно розпізнано!"
                )

                st.metric(
                    "Знайдено операцій",
                    len(imported_df)
                )

                st.subheader("Попередній перегляд")

                st.dataframe(
                    prepare_table(imported_df),
                    width="stretch",
                    hide_index=True
                )

                if st.button(
                    "Зберегти операції",
                    width="stretch"
                ):

                    added, duplicates = save_transactions(
                        user["id"],
                        imported_df,
                        uploaded_file.name
                    )

                    st.success(
                        f"Додано нових операцій: {added}"
                    )

                    if duplicates > 0:
                        st.warning(
                            f"Пропущено дублікатів: {duplicates}"
                        )

            except Exception as error:
                st.error(
                    f"Помилка обробки виписки: {error}"
                )

        st.divider()

        st.subheader("Історія завантажень")

        imports = get_imports(user["id"])

        if imports.empty:
            st.info("Ви ще не завантажували виписки.")

        else:
            imports = imports.rename(columns={
                "filename": "Назва файлу",
                "imported_at": "Дата завантаження"
            })

            st.dataframe(
                imports,
                width="stretch",
                hide_index=True
            )

    # Історія транзакцій
    elif menu == "Транзакції":

        st.title("Фінансові операції")

        if df.empty:
            st.info("Фінансові операції відсутні.")

        else:
            col1, col2 = st.columns(2)

            with col1:
                operation_filter = st.selectbox(
                    "Тип операції",
                    ["Усі операції", "Надходження", "Списання"]
                )

            with col2:
                categories = sorted(
                    df["category"].dropna().unique().tolist()
                )

                category_filter = st.selectbox(
                    "Категорія",
                    ["Усі категорії"] + categories
                )

            filtered_df = df.copy()

            if operation_filter != "Усі операції":
                filtered_df = filtered_df[
                    filtered_df["operation_type"]
                    == operation_filter
                ]

            if category_filter != "Усі категорії":
                filtered_df = filtered_df[
                    filtered_df["category"]
                    == category_filter
                ]

            st.caption(
                f"Знайдено операцій: {len(filtered_df)}"
            )

            st.dataframe(
                prepare_table(filtered_df),
                width="stretch",
                hide_index=True
            )

    # Аналітика
    elif menu == "Аналітика":

        st.title("Фінансова аналітика")
        st.write("Аналізуйте рух коштів та структуру списань.")

        if df.empty:
            st.info("Завантажте банківську виписку для аналізу.")

        else:
            dates = pd.to_datetime(df["operation_date"])

            min_date = dates.min().date()
            max_date = dates.max().date()

            # Вибір періоду
            st.subheader("Період аналізу")

            col1, col2 = st.columns(2)

            with col1:
                start_date = st.date_input(
                    "Дата початку",
                    value=min_date,
                    min_value=min_date,
                    max_value=max_date,
                    format="DD.MM.YYYY"
                )

            with col2:
                end_date = st.date_input(
                    "Дата завершення",
                    value=max_date,
                    min_value=min_date,
                    max_value=max_date,
                    format="DD.MM.YYYY"
                )

            if start_date > end_date:
                st.error(
                    "Дата початку не може бути пізнішою за дату завершення."
                )

            else:
                filtered = filter_by_period(
                    df, start_date, end_date
                )

                if filtered.empty:
                    st.info("За обраний період операції відсутні.")

                else:
                    summary = calculate_summary(filtered)

                    # Основні показники
                    col1, col2, col3, col4 = st.columns(4)

                    col1.metric(
                        "Надходження",
                        format_money(summary["income"])
                    )

                    col2.metric(
                        "Списання",
                        format_money(summary["expenses"])
                    )

                    col3.metric(
                        "Чистий рух коштів",
                        format_money(summary["result"])
                    )

                    col4.metric(
                        "Кількість операцій",
                        summary["count"]
                    )

                    st.divider()

                    # Структура списань
                    st.subheader("Структура списань")

                    categories = expenses_by_category(filtered)

                    if not categories.empty:

                        col1, col2 = st.columns(2)

                        with col1:
                            fig_pie = px.pie(
                                categories,
                                names="category",
                                values="amount",
                                hole=0.55,
                                color_discrete_sequence=[
                                    "#39D98A",
                                    "#19A765",
                                    "#247A55",
                                    "#8BC9A7",
                                    "#D4B76C",
                                    "#668CBA",
                                    "#A68AC7",
                                    "#E08B80",
                                    "#829D94"
                                ]
                            )

                            fig_pie.update_traces(
                                textposition="inside",
                                textinfo="percent",
                                hovertemplate=(
                                    "%{label}<br>"
                                    "%{value:,.2f} грн<br>"
                                    "%{percent}<extra></extra>"
                                )
                            )

                            fig_pie.update_layout(
                                template="plotly_dark",
                                paper_bgcolor="#0B0F0E",
                                plot_bgcolor="#0B0F0E",
                                legend_title_text="Категорії",
                                margin=dict(t=20, b=20, l=10, r=10),
                                height=400
                            )

                            st.plotly_chart(
                                fig_pie,
                                width="stretch"
                            )

                        with col2:
                            fig_bar = px.bar(
                                categories.sort_values("amount"),
                                x="amount",
                                y="category",
                                orientation="h",
                                labels={
                                    "amount": "Сума, грн",
                                    "category": "Категорія"
                                }
                            )

                            fig_bar.update_traces(
                                marker_color="#39D98A"
                            )

                            fig_bar.update_layout(
                                template="plotly_dark",
                                paper_bgcolor="#0B0F0E",
                                plot_bgcolor="#0B0F0E",
                                margin=dict(t=20, b=20, l=10, r=10),
                                height=400
                            )

                            st.plotly_chart(
                                fig_bar,
                                width="stretch"
                            )

                    else:
                        st.info("За обраний період списання відсутні.")

                    st.divider()

                    # Динаміка руху коштів
                    st.subheader("Динаміка надходжень та списань")

                    monthly = monthly_cash_flow(filtered)

                    monthly = monthly.rename(columns={
                        "month": "Місяць",
                        "income": "Надходження",
                        "expenses": "Списання"
                    })

                    fig_monthly = px.bar(
                        monthly,
                        x="Місяць",
                        y=["Надходження", "Списання"],
                        barmode="group",
                        color_discrete_map={
                            "Надходження": "#39D98A",
                            "Списання": "#E57373"
                        },
                        labels={
                            "value": "Сума, грн",
                            "variable": "Тип операції"
                        }
                    )

                    fig_monthly.update_layout(
                        template="plotly_dark",
                        paper_bgcolor="#0B0F0E",
                        plot_bgcolor="#0B0F0E",
                        legend_title_text="",
                        height=380
                    )

                    st.plotly_chart(
                        fig_monthly,
                        width="stretch"
                    )

                    st.divider()

                    # Динаміка залишку
                    st.subheader("Динаміка залишку коштів")

                    history = balance_history(filtered)

                    fig_balance = px.line(
                        history,
                        x="operation_date",
                        y="balance",
                        markers=True,
                        labels={
                            "operation_date": "Дата",
                            "balance": "Залишок, грн"
                        }
                    )

                    fig_balance.update_traces(
                        line=dict(
                            color="#39D98A",
                            width=3
                        ),
                        fill="tozeroy",
                        fillcolor="rgba(57, 217, 138, 0.10)"
                    )

                    fig_balance.update_layout(
                        template="plotly_dark",
                        paper_bgcolor="#0B0F0E",
                        plot_bgcolor="#0B0F0E",
                        height=350
                    )

                    st.plotly_chart(
                        fig_balance,
                        width="stretch"
                    )



    # Бюджет
    elif menu == "Бюджет":

        st.title("Планування бюджету")
        st.write(
            "Встановлюйте фінансові ліміти "
            "та контролюйте свої списання."
        )

        today = date.today()

        months = {
            1: "Січень",
            2: "Лютий",
            3: "Березень",
            4: "Квітень",
            5: "Травень",
            6: "Червень",
            7: "Липень",
            8: "Серпень",
            9: "Вересень",
            10: "Жовтень",
            11: "Листопад",
            12: "Грудень"
        }

        # Вибір періоду
        col1, col2 = st.columns(2)

        with col1:
            year = st.number_input(
                "Рік",
                min_value=2000,
                max_value=2100,
                value=today.year,
                step=1
            )

        with col2:
            month = st.selectbox(
                "Місяць",
                options=list(months.keys()),
                format_func=lambda x: months[x],
                index=today.month - 1
            )

        year = int(year)

        # Отримання збережених бюджетів
        budgets = get_budgets(
            user["id"], year, month
        )

        actual_expenses = calculate_month_expenses(
            df, year, month
        )

        category_expenses = calculate_category_expenses(
            df, year, month
        )

        total_limit = budgets.get("__total__")

        st.divider()

        # Загальний місячний бюджет
        st.subheader("Місячний бюджет")

        with st.form(
            key=f"total_budget_{user['id']}_{year}_{month}"
        ):

            new_limit = st.number_input(
                "Встановіть місячний ліміт, грн",
                min_value=0.0,
                value=float(total_limit or 0),
                step=500.0,
                format="%.2f"
            )

            submitted = st.form_submit_button(
                "Зберегти бюджет",
                type="primary"
            )

            if submitted:
                save_budget(
                    user["id"],
                    year,
                    month,
                    "__total__",
                    new_limit
                )

                st.rerun()

        if total_limit is not None:

            status = calculate_budget_status(
                total_limit,
                actual_expenses
            )

            percentage = status["percentage"]

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Місячний бюджет",
                format_money(total_limit)
            )

            col2.metric(
                "Фактичні списання",
                format_money(actual_expenses)
            )

            col3.metric(
                "Залишок бюджету",
                format_money(status["remaining"])
            )

            col4.metric(
                "Використано",
                f"{percentage:.1f}%"
                if percentage is not None
                else "—"
            )

            progress = (
                min(percentage / 100, 1.0)
                if percentage is not None
                else float(actual_expenses > 0)
            )

            st.progress(progress)

            if status["status"] == "Перевищено":

                st.error(
                    "Бюджет перевищено на "
                    + format_money(status["exceeded"])
                )

            elif status["status"] == "Наближення до ліміту":

                st.warning(
                    "Використано 90% або більше бюджету."
                )

            else:

                st.success(
                    "Списання в межах встановленого бюджету."
                )

            if st.button(
                "Видалити місячний бюджет",
                key="delete_total_budget"
            ):
                delete_budget(
                    user["id"],
                    year,
                    month,
                    "__total__"
                )

                st.rerun()

        else:

            st.info(
                "Місячний бюджет ще не встановлено."
            )

            st.metric(
                "Фактичні списання",
                format_money(actual_expenses)
            )

        st.divider()

        # Бюджет за категоріями
        st.subheader("Бюджет за категоріями")

        categories = sorted(
            set(MCC_CATEGORIES.values())
            | set(category_expenses.keys())
            | {
                category
                for category in budgets
                if category != "__total__"
            }
            | {
                "Інше",
                "Перекази та фінансові операції"
            }
        )

        selected_category = st.selectbox(
            "Оберіть категорію",
            categories
        )

        current_limit = budgets.get(
            selected_category, 0.0
        )

        with st.form(
            key=(
                f"category_budget_{user['id']}_"
                f"{year}_{month}_{selected_category}"
            )
        ):

            category_limit = st.number_input(
                "Ліміт категорії, грн",
                min_value=0.0,
                value=float(current_limit),
                step=100.0,
                format="%.2f"
            )

            category_submitted = st.form_submit_button(
                "Зберегти ліміт категорії",
                type="primary"
            )

            if category_submitted:

                save_budget(
                    user["id"],
                    year,
                    month,
                    selected_category,
                    category_limit
                )

                st.rerun()

        st.divider()

        st.subheader("Використання лімітів")

        category_budgets = {
            category: limit
            for category, limit in budgets.items()
            if category != "__total__"
        }

        if not category_budgets:

            st.info(
                "Ви ще не встановили ліміти за категоріями."
            )

        else:

            for category, limit in sorted(
                category_budgets.items()
            ):

                actual = category_expenses.get(
                    category, 0.0
                )

                status = calculate_budget_status(
                    limit, actual
                )

                percentage = status["percentage"]

                with st.container(border=True):

                    col1, col2 = st.columns([4, 1])

                    with col1:

                        st.markdown(f"**{category}**")

                        st.write(
                            format_money(actual)
                            + " / "
                            + format_money(limit)
                        )

                    with col2:

                        if st.button(
                            "Видалити",
                            key=f"delete_budget_{category}"
                        ):

                            delete_budget(
                                user["id"],
                                year,
                                month,
                                category
                            )

                            st.rerun()

                    progress = (
                        min(percentage / 100, 1.0)
                        if percentage is not None
                        else float(actual > 0)
                    )

                    st.progress(progress)

                    if status["status"] == "Перевищено":

                        st.error(
                            "Перевищення на "
                            + format_money(
                                status["exceeded"]
                            )
                        )

                    elif status["status"] == "Наближення до ліміту":

                        st.warning(
                            f"Використано {percentage:.1f}%"
                        )

                    else:

                        st.caption(
                            "Доступний залишок: "
                            + format_money(
                                status["remaining"]
                            )
                        )

            total_category_limits = sum(
                category_budgets.values()
            )

            st.caption(
                "Загальна сума лімітів за категоріями: "
                + format_money(total_category_limits)
            )

            if (
                total_limit is not None
                and total_category_limits > total_limit
            ):

                st.warning(
                    "Сума лімітів за категоріями "
                    "перевищує загальний місячний бюджет."
                )

    # Налаштування
    elif menu == "Налаштування":
        st.title("Налаштування")
        st.write("Керування обліковим записом та безпекою.")

        profile = get_user_profile(user["id"])
        if profile is None:
            st.error("Обліковий запис не знайдено.")
        else:
            st.subheader("Обліковий запис")
            with st.container(border=True):
                st.write("**Логін:**", profile["username"])
                created = pd.to_datetime(profile["created_at"], errors="coerce")
                registered = created.strftime("%d.%m.%Y") if pd.notna(created) else "—"
                st.write("**Дата реєстрації:**", registered)
                st.write("**Валюта обліку:** UAH (₴)")

            st.subheader("Статистика облікового запису")
            col1, col2 = st.columns(2)
            col1.metric("Збережені операції", len(df))
            col2.metric("Завантаження виписок", len(get_imports(user["id"])))
            st.divider()

            st.subheader("Безпека облікового запису")
            st.caption("Новий пароль має містити щонайменше 8 символів.")
            with st.form(f"change_password_{user['id']}", clear_on_submit=True):
                current_password = st.text_input("Поточний пароль", type="password")
                new_password = st.text_input("Новий пароль", type="password")
                confirm_password = st.text_input("Підтвердження нового пароля", type="password")
                submitted = st.form_submit_button("Змінити пароль", type="primary")

            if submitted:
                if not current_password or not new_password or not confirm_password:
                    st.error("Заповніть усі поля.")
                elif new_password != confirm_password:
                    st.error("Нові паролі не збігаються.")
                else:
                    success, message = change_password(
                        user["id"], current_password, new_password
                    )
                    if success:
                        st.success(message)
                    else:
                        st.error(message)
