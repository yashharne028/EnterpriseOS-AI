import psycopg

from app.core.config import settings


def check_database_connection() -> bool:
    if not settings.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is missing")

    with psycopg.connect(
        settings.DATABASE_URL.get_secret_value(),
        connect_timeout=10,
        sslmode="require",
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() == (1,)


if __name__ == "__main__":
    try:
        if check_database_connection():
            print("Database connection successful!")
            print("Supabase PostgreSQL is responding.")
        else:
            print("Database verification failed.")
            raise SystemExit(1)

    except Exception as error:
        print("Database connection failed.")
        print(f"Error type: {type(error).__name__}")
        raise SystemExit(1)