"""
io_formats.py — Lectura de CSV, transformación
con Polars y escritura de Parquet.

Flujo:
    1. Genera un CSV de paradas de transporte (datos de ejemplo)
    2. Lo lee con Polars y explora el schema
    3. Aplica transformaciones: filtros, columnas calculadas, renombrado
    4. Exporta el resultado como Parquet
    5. Lee el Parquet de vuelta y verifica integridad

Ejecutar desde el contenedor:
    docker compose exec app python scripts/io_formats.py
"""

import polars as pl
from pathlib import Path


DATA_DIR = Path("/app/data")
CSV_PATH = DATA_DIR / "stops_raw.csv"
PARQUET_PATH = DATA_DIR / "stops_clean.parquet"

RAW_CSV_CONTENT = """\
code,name,latitude,longitude,is_active,route_count
STP001,Terminal Central,9.934739,-84.087502,true,12
STP002,Parada Sabana Norte,9.940512,-84.102345,true,5
STP003,Parada La Uruca,9.952801,-84.112987,false,3
STP004,Parada Hatillo Centro,9.902345,-84.082341,true,8
STP005,Terminal San Carlos,9.921234,-84.091234,true,6
STP006,Parada Curridabat,9.912876,-84.049823,true,4
STP007,Parada Tibás,9.961234,-84.078901,true,7
STP008,Parada Desamparados,9.888765,-84.071234,false,2
STP009,Terminal Alajuela,9.998234,-84.212345,true,9
STP010,Parada San Pedro,9.931234,-84.051234,true,11
"""


# ---------------------------------------------------------------------------
# Paso 1 — Generar CSV de ejemplo
# ---------------------------------------------------------------------------

def generate_csv() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CSV_PATH.write_text(RAW_CSV_CONTENT, encoding="utf-8")
    print(f"[OK] CSV generado en: {CSV_PATH}")


# ---------------------------------------------------------------------------
# Paso 2 — Leer y explorar con Polars
# ---------------------------------------------------------------------------

def read_and_explore() -> pl.DataFrame:
    df = pl.read_csv(CSV_PATH)

    print("\n[INFO] Schema del CSV:")
    for name, dtype in df.schema.items():
        print(f"       {name:20s} {dtype}")

    print(f"\n[INFO] Dimensiones: {df.shape[0]} "
          f"filas × {df.shape[1]} columnas")

    print("\n[INFO] Estadísticas de route_count:")
    stats = df.select(
        pl.col("route_count").mean().alias("promedio"),
        pl.col("route_count").min().alias("mínimo"),
        pl.col("route_count").max().alias("máximo"),
        pl.col("route_count").sum().alias("total"),
    )
    print(f"       {stats.to_dicts()[0]}")

    return df


# ---------------------------------------------------------------------------
# Paso 3 — Transformaciones
# ---------------------------------------------------------------------------

def transform(df: pl.DataFrame) -> pl.DataFrame:
    print("\n[INFO] Aplicando transformaciones...")

    # Filtrar solo paradas activas
    df_active = df.filter(pl.col("is_active"))
    print(f"       Paradas activas: {len(df_active)} de {len(df)}")

    # Agregar columna de zona geográfica según latitud
    # (clasificación simplificada para el dominio de ejemplo)
    df_transformed = df_active.with_columns(
        pl.when(pl.col("latitude") >= 9.95)
          .then(pl.lit("norte"))
          .when(pl.col("latitude") >= 9.92)
          .then(pl.lit("centro"))
          .otherwise(pl.lit("sur"))
          .alias("zone")
    )

    # Renombrar columnas a convención snake_case más descriptiva
    df_transformed = df_transformed.rename({
        "route_count": "total_routes",
    })

    # Reordenar columnas
    df_transformed = df_transformed.select([
        "code", "name", "zone", "latitude", "longitude",
        "is_active", "total_routes",
    ])

    print("       Columna 'zone' agregada.")
    print("       Distribución por zona:")
    zone_counts = df_transformed.group_by("zone").len().sort("zone")
    for row in zone_counts.to_dicts():
        print(f"         {row['zone']:10s} → {row['len']} parada(s)")

    return df_transformed


# ---------------------------------------------------------------------------
# Paso 4 — Exportar como Parquet
# ---------------------------------------------------------------------------

def write_parquet(df: pl.DataFrame) -> None:
    df.write_parquet(PARQUET_PATH, compression="snappy")
    size_kb = PARQUET_PATH.stat().st_size / 1024
    print(f"\n[OK] Parquet escrito en: {PARQUET_PATH} ({size_kb:.1f} KB)")


# ---------------------------------------------------------------------------
# Paso 5 — Leer Parquet y verificar integridad
# ---------------------------------------------------------------------------

def verify_parquet(original: pl.DataFrame) -> None:
    df_loaded = pl.read_parquet(PARQUET_PATH)

    print("\n[INFO] Verificación del Parquet:")
    print(f"       Filas:    {len(df_loaded)} (esperado: {len(original)})")
    print(f"       Columnas: {df_loaded.columns}")

    # Comparar que los datos son idénticos al DataFrame transformado
    if df_loaded.equals(original):
        print("[OK]   Integridad verificada: el Parquet "
              "es idéntico al DataFrame transformado.")
    else:
        print("[WARN] Diferencias detectadas "
              "entre el DataFrame y el Parquet leído.")

    print("\n[INFO] Muestra del Parquet:")
    print(df_loaded)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print("=== IO Formats — Lab 01 ===\n")

    generate_csv()
    df_raw = read_and_explore()
    df_clean = transform(df_raw)
    write_parquet(df_clean)
    verify_parquet(df_clean)

    print("\n[OK] Pipeline CSV → Polars → Parquet completado.")


if __name__ == "__main__":
    main()
