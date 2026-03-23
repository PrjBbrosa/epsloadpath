"""导出逻辑测试。"""

import json

from epsloadpath.core.block import BlockResult
from epsloadpath.core.tracing import TraceStep
from epsloadpath.ui.export import export_block_json, export_watch_csv


def test_export_block_json():
    result = BlockResult(
        outputs={"output_torque_Nm": 87.2},
        assumptions=["刚性啮合"],
        trace=[TraceStep(name="step1", expression="T=3.5*5*0.8", value=87.2)],
    )
    json_str = export_block_json(
        block_id="worm_mesh",
        result=result,
        input_info={"torque_input_Nm": 3.5},
    )
    data = json.loads(json_str)
    assert data["block_id"] == "worm_mesh"
    assert data["outputs"]["output_torque_Nm"] == 87.2
    assert len(data["trace"]) == 1
    assert data["assumptions"] == ["刚性啮合"]


def test_export_watch_csv():
    watch_data = {"brg_worm_L.Fy": 456.7, "worm_mesh.T_out": 87.2}
    csv_str = export_watch_csv(watch_data)
    assert "brg_worm_L.Fy" in csv_str
    assert "456.7" in csv_str
