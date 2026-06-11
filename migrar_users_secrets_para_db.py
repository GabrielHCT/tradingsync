import streamlit as st

from src.db import init_db, get_conn, hash_password


def migrar():
    init_db()

    users = st.secrets.get("users", {})

    if not users:
        print("Nenhum usuário encontrado no secrets.toml")
        return

    conn = get_conn()
    cur = conn.cursor()

    for user_id, user in users.items():
        nome = user.get("name", user_id)
        username = user.get("username", user_id)
        password = user.get("password", "123456")
        admin = 1 if user.get("admin", False) else 0

        cur.execute(
            """
            INSERT INTO users (
                user_id,
                nome,
                username,
                password_hash,
                admin,
                ativo,
                publico,
                public_slug
            )
            VALUES (?, ?, ?, ?, ?, 1, 0, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                nome = excluded.nome,
                username = excluded.username,
                password_hash = excluded.password_hash,
                admin = excluded.admin,
                ativo = 1
            """,
            (
                user_id,
                nome,
                username,
                hash_password(password),
                admin,
                user_id,
            ),
        )

        print(f"Usuário migrado: {username}")

    conn.commit()
    conn.close()

    print("Migração finalizada.")


if __name__ == "__main__":
    migrar()