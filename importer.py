
import csv
import io
from datetime import datetime

import pandas as pd


# Категорії операцій за MCC-кодами
MCC_CATEGORIES = {
    5411: "Супермаркети",
    5499: "Продукти харчування",
    5812: "Кафе та ресторани",
    5813: "Бари",
    5814: "Фастфуд",
    5441: "Солодощі",
    5977: "Косметика",
    5651: "Одяг",
    4215: "Доставка",
    4829: "Грошові перекази",
    6012: "Фінансові операції",
    6011: "Зняття готівки",
    5912: "Аптеки",
    4111: "Транспорт",
    4121: "Таксі",
    5541: "Пальне",
    7832: "Кінотеатри",
    5732: "Електроніка",
    4814: "Мобільний зв'язок",
    4900: "Комунальні послуги"
}


def decode_file(file_bytes):
    """Визначає кодування файлу."""

    for encoding in ["utf-8-sig", "utf-16", "cp1251"]:
        try:
            return file_bytes.decode(encoding)
        except UnicodeError:
            continue

    raise ValueError("Не вдалося прочитати кодування файлу.")


def normalize_row(row):
    """Виправляє рядки, записані в одному полі."""

    if len(row) == 1:
        row = next(csv.reader([row[0]]))

    return row


def parse_number(value):
    """Перетворює текстове значення на число."""

    value = str(value).strip()

    if value in ["", "—", "-", "–"]:
        return 0.0

    value = value.replace(" ", "")
    value = value.replace("\u00a0", "")
    value = value.replace(",", ".")

    return float(value)


def get_category(mcc, description, amount):
    """Визначає категорію фінансової операції."""

    description_lower = description.lower()

    if "кешбек" in description_lower:
        return "Кешбек"

    if "видача готівки" in description_lower:
        return "Зняття готівки"

    if "повернення" in description_lower:
        return "Повернення коштів"

    if mcc in [4829, 6012]:
        return "Перекази та фінансові операції"

    if amount > 0:
        return "Інші надходження"

    return MCC_CATEGORIES.get(mcc, "Інше")


def parse_monobank(file_bytes):
    """Читає та обробляє виписку Monobank."""

    text = decode_file(file_bytes)

    reader = csv.reader(io.StringIO(text))

    rows = [
        normalize_row(row)
        for row in reader
        if row and any(value.strip() for value in row)
    ]

    if len(rows) < 2:
        raise ValueError("Виписка порожня.")

    header = rows[0]

    # Перевірка формату виписки
    if (
        len(header) != 10
        or header[2].strip() != "MCC"
        or header[3].strip() != "Сума в валюті картки (UAH)"
        or header[9].strip() != "Залишок після операції"
    ):
        raise ValueError(
            "Файл не відповідає формату виписки Monobank у гривні."
        )

    transactions = []

    for row_number, row in enumerate(rows[1:], start=2):

        if len(row) != 10:
            raise ValueError(
                f"Неправильний формат рядка {row_number}."
            )

        try:
            operation_date = datetime.strptime(
                row[0].strip(),
                "%d.%m.%Y %H:%M:%S"
            )

            description = row[1].strip()
            mcc = int(row[2]) if row[2].isdigit() else 0

            amount = parse_number(row[3])
            original_amount = parse_number(row[4])
            currency = row[5].strip()
            exchange_rate = parse_number(row[6])
            commission = parse_number(row[7])
            cashback = parse_number(row[8])
            balance = parse_number(row[9])

            if amount > 0:
                operation_type = "Надходження"
            elif amount < 0:
                operation_type = "Списання"
            else:
                operation_type = "Нульова операція"

            category = get_category(
                mcc,
                description,
                amount
            )

            transactions.append({
                "operation_date": operation_date,
                "description": description,
                "mcc": mcc,
                "amount": amount,
                "original_amount": original_amount,
                "currency": currency,
                "exchange_rate": exchange_rate,
                "commission": commission,
                "cashback": cashback,
                "balance": balance,
                "operation_type": operation_type,
                "category": category
            })

        except (ValueError, TypeError) as error:
            raise ValueError(
                f"Помилка в рядку {row_number}: {error}"
            ) from error

    df = pd.DataFrame(transactions)

    df = df.sort_values(
        "operation_date",
        ascending=False
    ).reset_index(drop=True)

    return df
