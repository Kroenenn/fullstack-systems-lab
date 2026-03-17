"""
tui_dashboard.py — Dashboard de paradas de transporte en la terminal con Textual.

Muestra los datos cargados en PostgreSQL por crud_postgres.py en una interfaz
interactiva de terminal: tabla de paradas, estadísticas y navegación con teclado.

Ejecutar desde el contenedor:
    docker compose exec app python scripts/tui_dashboard.py

Controles:
    Q / Ctrl+C   Salir
    R            Recargar datos desde la base
"""

import os

import psycopg2
from psycopg2.extras import RealDictCursor
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import DataTable, Footer, Header, Label


# ---------------------------------------------------------------------------
# Conexión a PostgreSQL
# ---------------------------------------------------------------------------

def get_stops() -> list[dict]:
    """Retorna todas las paradas desde PostgreSQL."""
    conn = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ.get("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("SELECT * FROM stops ORDER BY code")
        return cur.fetchall()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class StopsDashboard(App):
    """Dashboard de paradas de transporte público."""

    CSS = """
    Screen {
        layout: vertical;
    }

    #stats-bar {
        height: 3;
        background: $panel;
        padding: 0 2;
        content-align: left middle;
        color: $text-muted;
    }

    #stops-table {
        height: 1fr;
        border: solid $primary;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Salir"),
        Binding("r", "reload", "Recargar"),
    ]

    TITLE = "Lab 01 — Dashboard de Paradas"
    SUB_TITLE = "Transporte Público · PostgreSQL + Textual"

    def compose(self) -> ComposeResult:
        """Define el árbol de widgets de la interfaz."""
        yield Header()
        yield Label("Cargando datos...", id="stats-bar")
        yield DataTable(id="stops-table", cursor_type="row")
        yield Footer()

    def on_mount(self) -> None:
        """Inicializa la tabla y carga los datos al montar la app."""
        table = self.query_one(DataTable)
        table.add_columns("Código", "Nombre", "Latitud", "Longitud", "Estado", "")
        self._load_data()

    def _load_data(self) -> None:
        """Carga las paradas desde PostgreSQL y actualiza la interfaz."""
        try:
            stops = get_stops()
        except Exception as e:
            self.query_one("#stats-bar", Label).update(
                f"[red]Error al conectar con la base de datos: {e}[/red]"
            )
            return

        table = self.query_one(DataTable)
        table.clear()

        active = 0
        for stop in stops:
            status = "✓ activa" if stop["is_active"] else "✗ inactiva"
            style = "green" if stop["is_active"] else "red"
            table.add_row(
                stop["code"],
                stop["name"],
                str(stop["latitude"]),
                str(stop["longitude"]),
                f"[{style}]{status}[/{style}]",
                "",
            )
            if stop["is_active"]:
                active += 1

        total = len(stops)
        inactive = total - active
        self.query_one("#stats-bar", Label).update(
            f"Total: {total}  |  "
            f"[green]Activas: {active}[/green]  |  "
            f"[red]Inactivas: {inactive}[/red]"
        )

    def action_reload(self) -> None:
        """Recarga los datos desde la base al presionar R."""
        self.query_one("#stats-bar", Label).update("Recargando...")
        self._load_data()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    StopsDashboard().run()
