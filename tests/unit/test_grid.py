from unittest.mock import Mock

import pytest
from maskyard import settings

from maskyard_cspdk.geometry import dbu, snap
from maskyard_cspdk.routing import place


def test_maskyard_grid(monkeypatch):
    monkeypatch.setitem(vars(settings), "dbu", 0.005)

    assert dbu(0.013) == 3
    assert snap(0.013) == pytest.approx(0.015)

    parent = Mock()
    place(parent, Mock(), x=0.013, y=-0.009)
    displacement = parent.add_instance.call_args.kwargs["trans"].disp
    assert (displacement.x, displacement.y) == (3, -2)
