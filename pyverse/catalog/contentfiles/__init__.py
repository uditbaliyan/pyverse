"""Content as files: one TOML file per item under ``content/items/``.

``toml_io`` writes TOML deterministically, ``schema`` holds one frozen
dataclass per kind, ``vocab`` the controlled vocabularies, ``files`` reads and
validates a content tree without a database, ``export`` and ``loader`` move
items between the database and the files.
"""
