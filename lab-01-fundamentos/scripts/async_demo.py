"""
async_demo.py — Demostración de programación asíncrona con asyncio y httpx.

Compara el tiempo de ejecución entre fetches secuenciales y concurrentes
sobre una API pública, ilustrando el beneficio del modelo async/await.

Ejecutar desde el contenedor:
    docker compose exec app python scripts/async_demo.py
"""

import asyncio
import time

import httpx


# Endpoints públicos de JSONPlaceholder — API de prueba estable y sin auth.
# Cada URL retorna un objeto JSON con datos de una publicación de ejemplo.
URLS = [
    "https://jsonplaceholder.typicode.com/posts/1",
    "https://jsonplaceholder.typicode.com/posts/2",
    "https://jsonplaceholder.typicode.com/posts/3",
    "https://jsonplaceholder.typicode.com/posts/4",
    "https://jsonplaceholder.typicode.com/posts/5",
    "https://jsonplaceholder.typicode.com/posts/6",
]


# ---------------------------------------------------------------------------
# Fetch individual
# ---------------------------------------------------------------------------

async def fetch(client: httpx.AsyncClient, url: str) -> dict:
    """Realiza un GET a la URL y retorna el JSON de respuesta."""
    response = await client.get(url)
    response.raise_for_status()
    data = response.json()
    print(f"  [OK] {url.split('/')[-1]:>4s} — título: {data['title'][:40]}...")
    return data


# ---------------------------------------------------------------------------
# Secuencial: un request a la vez
# ---------------------------------------------------------------------------

async def fetch_sequential(urls: list[str]) -> list[dict]:
    """
    Espera la respuesta de cada request antes de iniciar el siguiente.
    El event loop queda bloqueado en cada await hasta recibir la respuesta.
    """
    results = []
    async with httpx.AsyncClient(timeout=10.0) as client:
        for url in urls:
            result = await fetch(client, url)
            results.append(result)
    return results


# ---------------------------------------------------------------------------
# Concurrente: todos los requests al mismo tiempo
# ---------------------------------------------------------------------------

async def fetch_concurrent(urls: list[str]) -> list[dict]:
    """
    Lanza todos los requests simultáneamente con asyncio.gather().
    El event loop alterna entre las coroutines mientras cada una espera
    su respuesta — sin bloquear ninguna.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        tasks = [fetch(client, url) for url in urls]
        results = await asyncio.gather(*tasks)
    return list(results)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main() -> None:
    print("=== Async Demo — Lab 01 ===\n")
    print(f"URLs a consultar: {len(URLS)}")

    # --- Secuencial ---
    print(f"\n{'─' * 50}")
    print("Modo SECUENCIAL (un request a la vez):")
    print(f"{'─' * 50}")
    t0 = time.perf_counter()
    await fetch_sequential(URLS)
    sequential_time = time.perf_counter() - t0
    print(f"\n  Tiempo total: {sequential_time:.2f}s")

    # --- Concurrente ---
    print(f"\n{'─' * 50}")
    print("Modo CONCURRENTE (asyncio.gather):")
    print(f"{'─' * 50}")
    t0 = time.perf_counter()
    await fetch_concurrent(URLS)
    concurrent_time = time.perf_counter() - t0
    print(f"\n  Tiempo total: {concurrent_time:.2f}s")

    # --- Comparación ---
    speedup = sequential_time / concurrent_time
    print(f"\n{'─' * 50}")
    print("Comparación:")
    print(f"  Secuencial:  {sequential_time:.2f}s")
    print(f"  Concurrente: {concurrent_time:.2f}s")
    print(f"  Speedup:     {speedup:.1f}x más rápido")
    print(f"{'─' * 50}")
    print("\n[OK] Demo completada.")


if __name__ == "__main__":
    asyncio.run(main())
