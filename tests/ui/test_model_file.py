"""`.epsmodel` 模型文件序列化测试。"""

from copy import deepcopy
import json

import pytest

from epsloadpath.ui.app import build_initial_state
from epsloadpath.ui.model_file import ModelFileError, dump_model, load_model


def _form() -> dict:
    return deepcopy(build_initial_state().form_data)


def test_model_round_trip():
    active_form = _form()
    active_form["worm_mesh"]["torque_input_Nm"] = 5.0

    text = dump_model({"高载": _form()}, active_form, "当前")
    cases, active = load_model(text)

    assert active == "当前"
    assert set(cases) == {"高载", "当前"}
    assert cases["当前"]["worm_mesh"]["torque_input_Nm"] == 5.0


def test_dump_model_preserves_saved_case_when_working_copy_is_dirty():
    """P2-5：脏工作副本不得静默覆盖已保存同名快照。"""
    baseline = _form()
    baseline["worm_mesh"]["torque_input_Nm"] = 3.5
    dirty = deepcopy(baseline)
    dirty["worm_mesh"]["torque_input_Nm"] = 99.0

    text = dump_model({"基准": baseline}, dirty, "基准")
    cases, active = load_model(text)

    # 已保存的『基准』被完整保留
    assert cases["基准"]["worm_mesh"]["torque_input_Nm"] == 3.5
    # 脏工作副本另存为独立键，且成为 active
    assert active == "「基准·当前」"
    assert cases["「基准·当前」"]["worm_mesh"]["torque_input_Nm"] == 99.0
    assert set(cases) == {"基准", "「基准·当前」"}


def test_dump_model_no_split_when_working_copy_matches_saved():
    """P2-5：工作副本与已保存同名快照一致时维持单条目、active 仍为原名。"""
    baseline = _form()
    baseline["worm_mesh"]["torque_input_Nm"] = 7.0

    text = dump_model({"基准": baseline}, deepcopy(baseline), "基准")
    cases, active = load_model(text)

    assert active == "基准"
    assert set(cases) == {"基准"}
    assert cases["基准"]["worm_mesh"]["torque_input_Nm"] == 7.0


def test_load_model_rejects_bad_inputs():
    good = json.loads(dump_model({}, _form(), "当前"))

    with pytest.raises(ModelFileError):
        load_model(json.dumps(dict(good, version=99)))
    with pytest.raises(ModelFileError):
        load_model("{broken")
    with pytest.raises(ModelFileError):
        load_model({key: value for key, value in good.items() if key != "cases"}.__repr__())

    different_scene = deepcopy(good)
    different_scene["scene"]["world"]["width"] = 961
    with pytest.raises(ModelFileError, match="内置固定模板"):
        load_model(json.dumps(different_scene))

    invalid_non_active = deepcopy(good)
    invalid_non_active["cases"]["坏工况"] = {"worm_mesh": {"torque_input_Nm": "not-a-number"}}
    with pytest.raises(ModelFileError, match="坏工况"):
        load_model(json.dumps(invalid_non_active))


def test_load_model_rejects_nan_and_infinity_literals():
    """P2-4：load_model 必须拒绝 NaN/Infinity 字面量而非静默放行。"""
    good = json.loads(dump_model({}, _form(), "当前"))

    nan_payload = deepcopy(good)
    nan_payload["cases"]["当前"]["worm_mesh"]["torque_input_Nm"] = float("nan")
    with pytest.raises(ModelFileError, match="非法数值字面量"):
        load_model(json.dumps(nan_payload))  # 默认 allow_nan=True 产生 NaN 字面量

    inf_payload = deepcopy(good)
    inf_payload["cases"]["当前"]["worm_mesh"]["torque_input_Nm"] = float("inf")
    with pytest.raises(ModelFileError, match="非法数值字面量"):
        load_model(json.dumps(inf_payload))


def test_dump_model_raises_bare_valueerror_on_non_finite():
    """P2-4：含 NaN 的工况经 pydantic 校验后仍会在 json.dumps 抛裸 ValueError。

    这正是 _download_model 需要兜底捕获 ValueError（而非仅 ModelFileError）的原因。
    """
    form = _form()
    form["worm_mesh"]["torque_input_Nm"] = float("nan")
    with pytest.raises(ValueError) as excinfo:
        dump_model({}, form, "当前")
    assert not isinstance(excinfo.value, ModelFileError)
