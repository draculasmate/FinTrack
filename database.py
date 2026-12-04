import sqlite3
import hashlib
import json
from pathlib import Path
from contextlib import closing

DB_PATH = Path(__file__).parent / 'fintrack.db'


def get_connection():
    """Створює підключення до бази даних."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def init_db():
    """Створює та оновлює структуру бази даних."""
    with closing(get_connection()) as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            operation_date TEXT NOT NULL,
            description TEXT,
            amount REAL NOT NULL,
            operation_type TEXT NOT NULL,
            category TEXT,
            mcc INTEGER,
            original_amount REAL,
            currency TEXT,
            exchange_rate REAL,
            commission REAL,
            cashback REAL,
            balance REAL,
            transaction_hash TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS imports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )''')
        # Таблиця планування бюджету
        conn.execute('''CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            category TEXT NOT NULL,
            limit_amount REAL NOT NULL CHECK (limit_amount >= 0),
            UNIQUE (user_id, year, month, category),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )''')
        # Оновлення вже створеної таблиці
        existing_columns = {row[1] for row in conn.execute('PRAGMA table_info(transactions)')}
        new_columns = {
            'mcc': 'INTEGER', 'original_amount': 'REAL',
            'currency': 'TEXT', 'exchange_rate': 'REAL',
            'commission': 'REAL', 'cashback': 'REAL',
            'balance': 'REAL', 'transaction_hash': 'TEXT'
        }
        for column, column_type in new_columns.items():
            if column not in existing_columns:
                conn.execute(f'ALTER TABLE transactions ADD COLUMN {column} {column_type}')
        conn.execute('''CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_transaction
            ON transactions (user_id, transaction_hash)''')
        conn.commit()


def create_transaction_hash(row):
    """Створює ідентифікатор фінансової операції."""
    values = [
        row['operation_date'].strftime('%Y-%m-%d %H:%M:%S'),
        str(row['description']), int(row['mcc']),
        round(float(row['amount']), 2), str(row['currency']),
        round(float(row['original_amount']), 2), round(float(row['balance']), 2)
    ]
    data = json.dumps(values, ensure_ascii=False)
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def save_transactions(user_id, df, filename):
    """Зберігає операції користувача без дублікатів."""
    added = 0
    duplicates = 0
    with closing(get_connection()) as conn:
        for _, row in df.iterrows():
            transaction_hash = create_transaction_hash(row)
            cursor = conn.execute('''INSERT INTO transactions (
                user_id, operation_date, description, amount, operation_type,
                category, mcc, original_amount, currency, exchange_rate,
                commission, cashback, balance, transaction_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, transaction_hash) DO NOTHING''', (
                user_id, row['operation_date'].strftime('%Y-%m-%d %H:%M:%S'),
                str(row['description']), float(row['amount']),
                str(row['operation_type']), str(row['category']), int(row['mcc']),
                float(row['original_amount']), str(row['currency']),
                float(row['exchange_rate']), float(row['commission']),
                float(row['cashback']), float(row['balance']), transaction_hash
            ))
            if cursor.rowcount == 1:
                added += 1
            else:
                duplicates += 1
        conn.execute('INSERT INTO imports (user_id, filename) VALUES (?, ?)', (user_id, filename))
        conn.commit()
    return added, duplicates


def get_transactions(user_id):
    """Отримує фінансові операції користувача."""
    import pandas as pd
    with closing(get_connection()) as conn:
        return pd.read_sql_query('''SELECT * FROM transactions
            WHERE user_id = ? ORDER BY operation_date DESC, id DESC''', conn, params=(user_id,))


def get_imports(user_id):
    """Отримує історію завантаження виписок."""
    import pandas as pd
    with closing(get_connection()) as conn:
        return pd.read_sql_query('''SELECT filename, imported_at FROM imports
            WHERE user_id = ? ORDER BY imported_at DESC''', conn, params=(user_id,))


def save_budget(user_id, year, month, category, limit_amount):
    """Зберігає або оновлює бюджет користувача."""
    with closing(get_connection()) as conn:
        conn.execute('''INSERT INTO budgets (user_id, year, month, category, limit_amount)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, year, month, category)
            DO UPDATE SET limit_amount = excluded.limit_amount''',
            (user_id, year, month, category, float(limit_amount)))
        conn.commit()


def get_budgets(user_id, year, month):
    """Отримує бюджет користувача за обраний місяць."""
    with closing(get_connection()) as conn:
        rows = conn.execute('''SELECT category, limit_amount FROM budgets
            WHERE user_id = ? AND year = ? AND month = ?''', (user_id, year, month)).fetchall()
    return {category: float(limit_amount) for category, limit_amount in rows}


def delete_budget(user_id, year, month, category):
    """Видаляє встановлений ліміт бюджету."""
    with closing(get_connection()) as conn:
        conn.execute('''DELETE FROM budgets WHERE user_id = ? AND year = ?
            AND month = ? AND category = ?''', (user_id, year, month, category))
        conn.commit()


def get_user_profile(user_id):
    """Отримує інформацію про обліковий запис."""
    with closing(get_connection()) as conn:
        row = conn.execute('''SELECT id, username, created_at FROM users
            WHERE id = ?''', (user_id,)).fetchone()
    if row is None:
        return None
    return {'id': row[0], 'username': row[1], 'created_at': row[2]}
