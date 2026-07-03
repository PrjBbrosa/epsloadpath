"""详情顶部关键量规格测试。"""

from types import SimpleNamespace

import pytest

from epsloadpath.ui.detail_metrics import BLOCK_KEY_METRICS, key_metrics_for_block


def test_rack_metrics_have_pin_targets():
    outputs = {
        "net_travel_force_N": 4000.0,
        "tie_rod_left_N": 2000.0,
        "tie_rod_right_N": 2000.0,
    }

    metrics = key_metrics_for_block("rack", outputs)

    assert [metric.label for metric in metrics] == ["F_net", "tie_L", "tie_R"]
    assert metrics[0].value == 4000.0
    assert metrics[0].unit == "N"
    assert metrics[0].watch_port == "net_travel_force_N"
    assert metrics[0].watch_sub is None


def test_input_pinion_mesh_force_component_can_be_pinned():
    outputs = {
        "rack_force_N": 360.0,
        "shaft_load": SimpleNamespace(force_x_N=-145.0, force_z_N=186.0),
    }

    metrics = key_metrics_for_block("input_pinion_mesh", outputs)
    axial = next(metric for metric in metrics if metric.label == "Fa")

    assert axial.value == pytest.approx(-145.0)
    assert axial.watch_port == "shaft_load"
    assert axial.watch_sub == "force_x_N"


def test_shaft_reaction_magnitude_is_not_pinnable():
    outputs = {
        "left_reaction": SimpleNamespace(force_x_N=0.0, force_y_N=300.0, force_z_N=400.0),
        "right_reaction": SimpleNamespace(force_x_N=0.0, force_y_N=0.0, force_z_N=0.0),
    }

    first_metric = key_metrics_for_block("worm_shaft", outputs)[0]

    assert first_metric.label == "R_L"
    assert first_metric.value == pytest.approx(500.0)
    assert first_metric.watch_port is None


def test_every_compute_block_has_key_metrics():
    block_ids = {
        "driver_input",
        "motor",
        "worm_mesh",
        "worm_shaft",
        "wheel_shaft",
        "input_pinion_mesh",
        "assist_pinion_mesh",
        "input_pinion_shaft",
        "rack",
    }

    assert block_ids <= BLOCK_KEY_METRICS.keys()
    assert all(BLOCK_KEY_METRICS[block_id] for block_id in block_ids)
