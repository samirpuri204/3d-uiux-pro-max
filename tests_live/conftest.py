import os
import pytest


def pytest_collection_modifyitems(config, items):
    """Live tests are opt-in: pytest tests_live with 3DPM_LIVE=1."""
    if os.environ.get("3DPM_LIVE") != "1":
        skip = pytest.mark.skip(reason="set 3DPM_LIVE=1 to run live network tests")
        for item in items:
            item.add_marker(skip)
        return
    for item in items:
        item.add_marker(pytest.mark.live)
