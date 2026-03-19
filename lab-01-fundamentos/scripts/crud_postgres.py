"""
crud_postgres.py — Operaciones CRUD sobre PostgreSQL con psycopg2.

Demuestra conexión directa a la base de datos sin ORM, usando el patrón
de context managers para garantizar el cierre de conexiones y cursores.

Ejecutar desde el contenedor:
    docker compose exec app python scripts/crud_postgres.py
"""

import os
import psycopg2
from psycopg2.extras import RealDictCursor


# ---------------------------------------------------------------------------
# Conexión
# ---------------------------------------------------------------------------

def get_connection() -> psycopg2.extensions.connection:
    """Retorna una conexión a PostgreSQL usando variables de entorno."""
    return psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ.get("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )


# ---------------------------------------------------------------------------
# CREATE TABLE
# ---------------------------------------------------------------------------

def create_table(conn: psycopg2.extensions.connection) -> None:
    """Crea la tabla stops si no existe."""
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS stops (
                id         SERIAL PRIMARY KEY,
                code       VARCHAR(20)  NOT NULL UNIQUE,
                name       VARCHAR(100) NOT NULL,
                latitude   NUMERIC(9,6) NOT NULL,
                longitude  NUMERIC(9,6) NOT NULL,
                is_active  BOOLEAN      NOT NULL DEFAULT TRUE
            )
        """)
    conn.commit()
    print("[OK] Tabla 'stops' verificada/creada.")


# ---------------------------------------------------------------------------
# INSERT
# ---------------------------------------------------------------------------

SAMPLE_STOPS = [
    ("STP001", "Terminal Central",         9.934739, -84.087502),
    ("STP002", "Parada Sabana Norte",      9.940512, -84.102345),
    ("STP003", "Parada La Uruca",          9.952801, -84.112987),
    ("STP004", "Parada Hatillo Centro",    9.902345, -84.082341),
    ("STP005", "Terminal San Carlos",      9.921234, -84.091234),
]


def insert_stops(conn: psycopg2.extensions.connection) -> None:
    """Inserta paradas de ejemplo. Omite las que ya existen (ON CONFLICT DO NOTHING)."""
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO stops (code, name, latitude, longitude)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (code) DO NOTHING
            """,
            SAMPLE_STOPS,
        )
        print(f"[OK] {cur.rowcount} parada(s) insertada(s).")
    conn.commit()


# ---------------------------------------------------------------------------
# READ
# ---------------------------------------------------------------------------

def get_all_stops(conn: psycopg2.extensions.connection) -> list[dict]:
    """Retorna todas las paradas ordenadas por código."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("SELECT * FROM stops ORDER BY code")
        return cur.fetchall()


def get_active_stops(conn: psycopg2.extensions.connection) -> list[dict]:
    """Retorna únicamente las paradas activas."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("SELECT * FROM stops WHERE is_active = TRUE ORDER BY code")
        return cur.fetchall()


def get_stop_by_code(conn: psycopg2.extensions.connection, code: str) -> dict | None:
    """Retorna una parada por su código, o None si no existe."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("SELECT * FROM stops WHERE code = %s", (code,))
        return cur.fetchone()


# ---------------------------------------------------------------------------
# UPDATE
# ---------------------------------------------------------------------------

def deactivate_stop(conn: psycopg2.extensions.connection, code: str) -> bool:
    """Marca una parada como inactiva. Retorna True si se actualizó."""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE stops SET is_active = FALSE WHERE code = %s",
            (code,),
        )
        updated = cur.rowcount > 0
    conn.commit()
    return updated


# ---------------------------------------------------------------------------
# DELETE
# ---------------------------------------------------------------------------

def delete_stop(conn: psycopg2.extensions.connection, code: str) -> bool:
    """Elimina una parada por código. Retorna True si se eliminó."""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM stops WHERE code = %s", (code,))
        deleted = cur.rowcount > 0
    conn.commit()
    return deleted


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------

def print_stops(stops: list[dict], title: str) -> None:
    print(f"\n--- {title} ({len(stops)} resultado(s)) ---")
    for stop in stops:
        status = "activa" if stop["is_active"] else "inactiva"
        print(f"  [{stop['code']}] {stop['name']} — "
              f"{stop['latitude']}, {stop['longitude']} ({status})")


def main() -> None:
    print("=== CRUD PostgreSQL — Lab 01 ===\n")

    with get_connection() as conn:
        # CREATE TABLE
        create_table(conn)

        # INSERT
        insert_stops(conn)

        # READ — todas las paradas
        stops = get_all_stops(conn)
        print_stops(stops, "Todas las paradas")

        # READ — búsqueda por código
        stop = get_stop_by_code(conn, "STP002")
        print(f"\n[Búsqueda] STP002 → {stop['name'] if stop else 'no encontrada'}")

        # UPDATE — desactivar una parada
        updated = deactivate_stop(conn, "STP003")
        print(f"\n[Update] Desactivar STP003 → {'OK' if updated else 'no encontrada'}")

        active = get_active_stops(conn)
        print_stops(active, "Paradas activas tras el update")

        # DELETE
        deleted = delete_stop(conn, "STP005")
        print(f"\n[Delete] Eliminar STP005 → {'OK' if deleted else 'no encontrada'}")

        final = get_all_stops(conn)
        print_stops(final, "Estado final de la tabla")

    print("\n[OK] CRUD completado.")


if __name__ == "__main__":
    main()
