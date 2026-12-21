import os
from pathlib import Path

import nbformat
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

root = Path(__file__).resolve().parents[1]
os.chdir(root)
path = root / "notebooks/zippto_night_owl_analysis.ipynb"
book = nbformat.read(path, as_version=4)
shell = InteractiveShell.instance()
shell.history_manager.enabled = False
for cell in book.cells:
    if cell.cell_type != "code":
        continue
    cell.outputs = []
    with capture_output() as output:
        result = shell.run_cell(cell.source, store_history=True)
    result.raise_error()
    cell.execution_count = result.execution_count
    for stream in ("stdout", "stderr"):
        value = getattr(output, stream)
        if value:
            cell.outputs.append(
                nbformat.v4.new_output("stream", name=stream, text=value)
            )
    for obj in output.outputs:
        cell.outputs.append(
            nbformat.v4.new_output("display_data", data=obj.data, metadata=obj.metadata)
        )
nbformat.validate(book)
nbformat.write(book, path)
