import pytest

from foodorder import Cart


@pytest.fixture
def cart():
    return Cart()


# Επιλογή tests με βάση την απαίτηση (Εβδομάδα 9): pytest --req FR-03
def pytest_addoption(parser):
    parser.addoption("--req", action="append", default=[],
                     help="τρέχει μόνο tests με marker req για αυτή την απαίτηση")


def pytest_collection_modifyitems(config, items):
    wanted = set(config.getoption("--req"))
    if not wanted:
        return
    keep, drop = [], []
    for item in items:
        reqs = {a for m in item.iter_markers("req") for a in m.args}
        (keep if reqs & wanted else drop).append(item)
    config.hook.pytest_deselected(items=drop)
    items[:] = keep
