"""Control de Docker Desktop y WSL2 para fullstack-systems-lab."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent

DOCKER_WAIT_TIMEOUT = 180
DOCKER_CHECK_INTERVAL = 3

DOCKER_DESKTOP_CANDIDATES = [
    Path(r"C:\Program Files\Docker\Docker\Docker Desktop.exe"),
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Docker" / "Docker" / "Docker Desktop.exe",
]


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def print_header(title: str) -> None:
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def run_command(
    cmd: list[str],
    cwd: Path | None = None,
    capture_output: bool = True,
) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            text=True,
            capture_output=capture_output,
            shell=False,
        )
    except FileNotFoundError:
        class _Missing:
            returncode = 127
            stdout = ""
            stderr = f"No se encontró el comando: {cmd[0]}"

        return _Missing()  # type: ignore[return-value]


def command_exists(command: str) -> bool:
    return shutil.which(command) is not None


# ---------------------------------------------------------------------------
# Docker daemon
# ---------------------------------------------------------------------------

def docker_daemon_ready() -> bool:
    if not command_exists("docker"):
        return False
    return run_command(["docker", "info"]).returncode == 0


def wait_for_docker_daemon(timeout: int = DOCKER_WAIT_TIMEOUT) -> bool:
    print("[INFO] Esperando a que Docker Engine esté listo...")
    start = time.time()
    while time.time() - start < timeout:
        if docker_daemon_ready():
            print("[OK]   Docker Engine está listo.")
            return True
        time.sleep(DOCKER_CHECK_INTERVAL)
    print("[ERROR] Docker no estuvo listo dentro del tiempo esperado.")
    return False


# ---------------------------------------------------------------------------
# Docker Desktop
# ---------------------------------------------------------------------------

def find_docker_desktop_executable() -> Path | None:
    for candidate in DOCKER_DESKTOP_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


def start_docker_desktop() -> bool:
    if docker_daemon_ready():
        print("[OK]   Docker ya estaba activo.")
        return True

    docker_exe = find_docker_desktop_executable()
    if docker_exe is None:
        print("[ERROR] No se encontró Docker Desktop.")
        print("        Verifique que esté instalado o ajuste DOCKER_DESKTOP_CANDIDATES.")
        return False

    print(f"[INFO] Iniciando Docker Desktop desde:\n       {docker_exe}")
    try:
        os.startfile(str(docker_exe))  # type: ignore[attr-defined]
    except Exception as exc:
        print(f"[ERROR] No se pudo abrir Docker Desktop: {exc}")
        return False

    return wait_for_docker_daemon()


def show_running_containers() -> None:
    if not docker_daemon_ready():
        return
    result = run_command(["docker", "ps", "--format", "table {{.Names}}\t{{.Status}}\t{{.Ports}}"])
    lines = result.stdout.strip().splitlines()
    if len(lines) <= 1:
        print("[INFO] No hay contenedores activos.")
    else:
        print(f"[INFO] Contenedores activos ({len(lines) - 1}):")
        print(result.stdout.strip())


# ---------------------------------------------------------------------------
# Inicio
# ---------------------------------------------------------------------------

def start_everything() -> bool:
    print_header("INICIO DEL ENTORNO — fullstack-systems-lab")
    print(f"[INFO] Raíz del repositorio: {ROOT_DIR}")

    if not command_exists("docker"):
        print("[ERROR] Docker CLI no está en PATH.")
        return False

    if not start_docker_desktop():
        return False

    show_running_containers()
    print("\n[OK]   Entorno listo. Diríjase al laboratorio correspondiente y ejecute:")
    print("       docker compose up -d")
    return True


# ---------------------------------------------------------------------------
# Apagado
# ---------------------------------------------------------------------------

def try_stop_all_containers() -> None:
    if not command_exists("docker") or not docker_daemon_ready():
        print("[WARN] Docker no disponible. Se omite detención de contenedores.")
        return

    result = run_command(["docker", "ps", "-q"])
    ids = result.stdout.strip()
    if not ids:
        print("[INFO] No hay contenedores corriendo.")
        return

    print("[INFO] Deteniendo todos los contenedores activos...")
    stop_result = run_command(["docker", "stop"] + ids.splitlines(), capture_output=False)
    if stop_result.returncode == 0:
        print("[OK]   Contenedores detenidos.")
    else:
        print("[WARN] Algunos contenedores no se detuvieron limpiamente.")


def try_stop_docker_desktop() -> None:
    if not command_exists("docker"):
        print("[WARN] Docker CLI no está disponible. Se omite docker desktop stop.")
        return

    print("[INFO] Cerrando Docker Desktop...")
    result = run_command(["docker", "desktop", "stop"])
    if result.returncode == 0:
        print("[OK]   Docker Desktop recibió la orden de apagado.")
        return

    print("[WARN] docker desktop stop no funcionó. Intentando cierre por proceso...")
    for cmd in [
        ["taskkill", "/IM", "Docker Desktop.exe",    "/F"],
        ["taskkill", "/IM", "com.docker.backend.exe", "/F"],
        ["taskkill", "/IM", "com.docker.build.exe",   "/F"],
        ["taskkill", "/IM", "docker-sandbox.exe",     "/F"],
    ]:
        run_command(cmd)
    print("[INFO] Procesos de Docker Desktop finalizados.")


def try_shutdown_wsl() -> None:
    if not command_exists("wsl"):
        print("[WARN] WSL no está disponible. Se omite wsl --shutdown.")
        return

    print("[INFO] Apagando WSL2 (libera RAM de vmmem)...")
    result = run_command(["wsl", "--shutdown"])
    if result.returncode == 0:
        print("[OK]   WSL2 apagado. RAM liberada.")
    else:
        print("[WARN] wsl --shutdown devolvió un error (puede que ya estuviera detenido).")
        if result.stderr:
            print(f"       {result.stderr.strip()}")


def stop_everything() -> bool:
    print_header("APAGADO DEL ENTORNO — fullstack-systems-lab")
    print(f"[INFO] Raíz del repositorio: {ROOT_DIR}")

    try_stop_all_containers()
    time.sleep(2)

    try_stop_docker_desktop()
    time.sleep(2)

    try_shutdown_wsl()

    print("\n[OK]   Apagado completo.")
    return True


# ---------------------------------------------------------------------------
# Menú principal
# ---------------------------------------------------------------------------

def main() -> int:
    print_header("CONTROL DEL ENTORNO — fullstack-systems-lab")
    print(f"Raíz del repositorio: {ROOT_DIR}")

    while True:
        print("\nSelecciona una opción:")
        print("  1 → Iniciar entorno (Docker Desktop + daemon)")
        print("  2 → Apagar todo    (contenedores + Docker Desktop + WSL2)")
        print("  0 → Salir")

        option = input("\nOpción: ").strip()

        if option == "1":
            return 0 if start_everything() else 1
        if option == "2":
            return 0 if stop_everything() else 1
        if option == "0":
            print("Saliendo sin cambios.")
            return 0

        print("[WARN] Opción no válida. Intente nuevamente.")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n[INFO] Operación cancelada por el usuario.")
        sys.exit(130)
