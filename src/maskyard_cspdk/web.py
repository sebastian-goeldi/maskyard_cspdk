import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import HTTPException, Response
from maskyard import Cell
from maskyard.engine import session_context
from maskyard.web import create_app

from .registry import cells

app = create_app(pcells=cells)
app.state.dashboard_url = os.getenv("DASHBOARD_URL", "http://localhost:8265")
app.state.pcell_groups = {
    n: f.__wrapped__.__module__.split(".")[-1] for n, f in cells.items()
}


@app.get("/cells/{cell_id}/download/{fmt}", name="download_layout")
def download(cell_id: int, fmt: Literal["gds", "oas"]):
    with session_context() as session, TemporaryDirectory() as tmp:
        cell = session.get(Cell, cell_id)
        if cell is None:
            raise HTTPException(404)
        dest = Path(tmp) / f"cell-{cell_id}.{fmt}"
        cell.write(dest)
        return Response(
            dest.read_bytes(),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{dest.name}"'},
        )


app.state.layout_downloads = True
