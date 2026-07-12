"""`.epsmodel` v1 模型文件的严格序列化与校验。"""

from __future__ import annotations

from copy import deepcopy
import json
from typing import Any

from pydantic import ValidationError

from epsloadpath.schemas.dual_pinion import DualPinionExtras
from epsloadpath.schemas.inputs import Stage1Input
from epsloadpath.ui.topology_model import SceneError, get_dual_pinion_scene, scene_from_json, scene_to_json


EPSMODEL_VERSION = 1


class ModelFileError(ValueError):
    """模型文件损坏、版本不符或内容不兼容。"""


def _reject_non_finite(literal: str) -> float:
    """拒绝 JSON 中的 `NaN`/`Infinity`/`-Infinity` 字面量。

    标准 `json.loads` 默认接受这些非法字面量，会导致载入后输出全为 NaN
    却无任何报警；此处在解析阶段直接拒绝（抛 ModelFileError）。
    """
    raise ModelFileError(f"模型文件包含非法数值字面量：{literal}")


def _validate_case(name: object, form_data: object) -> None:
    """校验单个完整表单快照，不执行求解。"""
    if not isinstance(name, str) or not name.strip() or not isinstance(form_data, dict):
        raise ModelFileError(f"工况名称或数据非法：{name!r}")
    stage1_data = deepcopy(form_data)
    extras_data = stage1_data.pop("dual_extras", None)
    if extras_data is None:
        raise ModelFileError(f"工况 {name} 缺少 dual_extras")
    try:
        Stage1Input.model_validate(stage1_data)
        DualPinionExtras.model_validate(extras_data)
    except ValidationError as exc:
        raise ModelFileError(f"工况 {name} 参数校验失败：{exc}") from exc


def _unique_working_key(name: str, existing: dict[str, Any]) -> str:
    """为脏工作副本生成一个不与既有工况冲突的独立键。"""
    base = f"「{name}·当前」"
    if base not in existing:
        return base
    index = 2
    while f"{base}{index}" in existing:
        index += 1
    return f"{base}{index}"


def dump_model(
    cases: dict[str, dict[str, Any]],
    active_form_data: dict[str, Any],
    active_case_name: str,
) -> str:
    """将命名工况与当前工作副本写成 v1 JSON 文本。

    工作副本保护（P2-5）：若 `active_case_name` 命中一个已保存工况，且当前
    工作副本相对该已保存快照存在未保存改动，则不覆盖已保存快照，而是把
    工作副本另存为一个独立键（形如 `「name·当前」`），并让 `active_case`
    指向该独立键。这样重新导入后既保留用户已保存的原始工况，也保留其
    当前工作状态，避免脏值静默覆盖同名快照。
    """
    merged = deepcopy(cases)
    working = deepcopy(active_form_data)
    saved = merged.get(active_case_name)
    if saved is not None and saved != working:
        active_key = _unique_working_key(active_case_name, merged)
        merged[active_key] = working
    else:
        active_key = active_case_name
        merged[active_case_name] = working
    for name, form_data in merged.items():
        _validate_case(name, form_data)
    payload = {
        "version": EPSMODEL_VERSION,
        "app": "epsloadpath",
        "scene": json.loads(scene_to_json(get_dual_pinion_scene())),
        "cases": merged,
        "active_case": active_key,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)


def load_model(text: str) -> tuple[dict[str, dict[str, Any]], str]:
    """完成全部校验后返回新快照；调用方负责事务式求解与状态提交。"""
    try:
        payload = json.loads(text, parse_constant=_reject_non_finite)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ModelFileError(f"模型文件解析失败：{exc}") from exc
    if not isinstance(payload, dict) or payload.get("app") != "epsloadpath":
        raise ModelFileError("不是 epsloadpath 模型文件")
    if payload.get("version") != EPSMODEL_VERSION:
        raise ModelFileError(f"模型文件版本不受支持：{payload.get('version')}")
    for key in ("scene", "cases", "active_case"):
        if key not in payload:
            raise ModelFileError(f"模型文件缺少字段：{key}")
    cases = payload["cases"]
    active = payload["active_case"]
    if not isinstance(cases, dict) or not isinstance(active, str) or active not in cases:
        raise ModelFileError("模型文件工况数据不完整")
    try:
        scene = scene_from_json(json.dumps(payload["scene"], ensure_ascii=False, allow_nan=False))
    except (SceneError, TypeError, ValueError) as exc:
        raise ModelFileError(f"scene 校验失败：{exc}") from exc
    if scene != get_dual_pinion_scene():
        raise ModelFileError(".epsmodel v1 仅支持当前内置固定模板，scene 不一致")
    for name, form_data in cases.items():
        _validate_case(name, form_data)
    return deepcopy(cases), active
