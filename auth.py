import sqlite3
import hashlib
import secrets
import hmac
from contextlib import closing

from database import get_connection


def hash_password(password):
    """Створює захищений хеш пароля."""
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, 310000
    )
    return salt.hex() + "$" + password_hash.hex()


def verify_password(password, stored_hash):
    """Перевіряє правильність введеного пароля."""
    try:
        salt_hex, hash_hex = stored_hash.split("$")
        salt = bytes.fromhex(salt_hex)
        new_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, 310000
        )
        return hmac.compare_digest(new_hash.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


def register_user(username, password):
    """Реєструє нового користувача."""
    username = username.strip()
    if not username or not password:
        return False, "Заповніть усі поля."
    if len(username) < 3:
        return False, "Логін має містити щонайменше 3 символи."
    if len(password) < 8:
        return False, "Пароль має містити щонайменше 8 символів."
    password_hash = hash_password(password)
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, password_hash)
        )
        conn.commit()
        return True, "Реєстрація успішна!"
    except sqlite3.IntegrityError:
        return False, "Такий логін уже існує."
    finally:
        conn.close()


def login_user(username, password):
    """Перевіряє дані користувача під час входу."""
    username = username.strip()
    conn = get_connection()
    try:
        user = conn.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        if user and verify_password(password, user[2]):
            return {"id": user[0], "username": user[1]}
        return None
    finally:
        conn.close()


def change_password(user_id, current_password, new_password):
    """Змінює пароль після перевірки поточного пароля."""
    if not current_password or not new_password:
        return False, "Заповніть усі поля."
    if len(new_password) < 8:
        return False, "Новий пароль має містити щонайменше 8 символів."
    if current_password == new_password:
        return False, "Новий пароль має відрізнятися від поточного."
    with closing(get_connection()) as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if row is None:
            return False, "Користувача не знайдено."
        if not verify_password(current_password, row[0]):
            return False, "Поточний пароль неправильний."
        cursor = conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ?",
            (hash_password(new_password), user_id, row[0])
        )
        if cursor.rowcount != 1:
            return False, "Пароль було змінено. Спробуйте ще раз."
        conn.commit()
    return True, "Пароль успішно змінено."
