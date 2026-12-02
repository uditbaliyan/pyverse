def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "run_last: transactional tests that flush the DB (clearing the "
        "ContentType cache that some DB-less tests rely on) run after everything else",
    )


def pytest_collection_modifyitems(items):
    items.sort(key=lambda item: item.get_closest_marker("run_last") is not None)
