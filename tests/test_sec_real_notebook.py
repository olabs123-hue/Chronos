"""Check that the shipped real-SEC Jupyter notebook executes without network access."""
from __future__ import annotations

import json
from pathlib import Path


def test_real_sec_notebook_executes_all_cells() -> None:
    source = Path(__file__).resolve().parents[1] / "notebooks" / "sec_edgar_apple_microsoft_real_filings.ipynb"
    notebook = json.loads(source.read_text(encoding="utf-8"))
    namespace: dict[str, object] = {"__name__": "__chronos_notebook_test__"}
    cells = notebook["cells"]
    assert notebook["nbformat"] == 4
    assert sum(cell["cell_type"] == "code" for cell in cells) >= 3
    for cell in cells:
        if cell["cell_type"] == "code":
            snippet = "".join(cell["source"])
            code = compile(snippet, str(source), "exec")
            exec(code, namespace)
