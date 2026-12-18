from concurrent.futures import ThreadPoolExecutor

import pytest

from maskyard_cspdk.cells.rings import ring_single
from maskyard_cspdk.cells.vias import via_stack_heater_mtop
from maskyard_cspdk.cells.waveguides import straight


def test_parallel_and_cache(cluster):
    with ThreadPoolExecutor(4) as pool:
        refs = list(pool.map(lambda n: straight.remote(length=n), [31.0, 32.0, 31, 32]))
    ids = cluster.get(refs)
    assert ids[:2] == ids[2:] and ids[0] != ids[1]
    assert len(ring_single.get_cell(ring_single.remote()).instances) == 9
    via = via_stack_heater_mtop.get_cell(via_stack_heater_mtop.remote())
    assert via.instances[0].virtual_instance is not None


def test_failure_retry(cluster):
    first = straight.remote(length=-1.0)
    with pytest.raises(Exception, match="Invalid straight"):
        cluster.get(first)
    retry = straight.remote(length=-1.0)
    assert first is not retry
    with pytest.raises(Exception, match="Invalid straight"):
        cluster.get(retry)
    assert straight.get_cell(straight.remote(length=7.0)).bbox().width() == 7000


def test_structured_doe(cluster):
    from maskyard_cspdk.cells.containers import pack_doe_grid

    ref = pack_doe_grid.remote(
        settings={"length": [10.0, 18.0]}, function="add_fiber_single"
    )
    cell = pack_doe_grid.get_cell(ref)
    assert len(cell.instances) == 2
    assert {p.name for p in cell.ports if p.name.endswith("o1")} == {"0_o1", "1_o1"}
