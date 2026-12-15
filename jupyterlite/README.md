# jupyterlite/

Inputs for the JupyterLab served at `/practice/sheets/`. See *Building the sheets* in
`docs/howto.rst`.

- `jupyter-lite.json`: app settings (committed).
- `overlay/`: optional; notebooks of your own, copied next to the upstream ones.
- everything else here (`files/`, `pypi/`, `static/`, `.cache/`) is generated and gitignored.

```
make jupyterlite                                  # build, ~1 min, needs network once
uv run python utility/build_jupyterlite.py --check
```
