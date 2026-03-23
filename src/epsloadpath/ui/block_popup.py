"""单击弹出卡片 HTML 生成。

用途: 拓扑图中单击模块方块时弹出的信息卡片，展示关键计算结果。
风格: Porsche Engineering 风格，零圆角，#d0ccc6 边框，#cc0000 强调色。
"""

from epsloadpath.schemas.outputs import BearingReaction


def render_bearing_popup(reaction: BearingReaction, arrangement_type: str) -> str:
    """生成轴承弹出卡片 HTML。

    参数:
        reaction: 轴承反力结果（BearingReaction）
        arrangement_type: 轴承布置类型，如 "FIX" 或 "FLOAT"
    返回:
        HTML 字符串
    """
    return (
        f'<div class="block-popup" style="background:#fff;border:1px solid #d0ccc6;'
        f'border-radius:0;padding:12px 14px;box-shadow:0 2px 8px rgba(0,0,0,0.1);'
        f'font-family:PingFang SC,sans-serif;min-width:160px;">'
        f'<div style="font-size:10px;font-weight:700;color:#000;margin-bottom:8px;">'
        f'{reaction.name} · {arrangement_type}</div>'
        f'<div style="border-top:1px solid #d0ccc6;padding-top:8px;">'
        f'{_force_row("Fx", reaction.force_x_N)}'
        f'{_force_row("Fy", reaction.force_y_N)}'
        f'{_force_row("Fz", reaction.force_z_N)}'
        f'</div>'
        f'<div style="border-top:1px solid #d0ccc6;margin-top:8px;padding-top:8px;">'
        f'<button class="pin-btn" style="font-size:9px;color:#cc0000;background:none;'
        f'border:1px solid #cc0000;padding:2px 8px;cursor:pointer;letter-spacing:1px;">'
        f'Pin</button></div></div>'
    )


def render_motor_popup(torque_Nm: float, speed_rpm: float) -> str:
    """生成电机弹出卡片 HTML。

    参数:
        torque_Nm: 电机输出扭矩，单位 Nm
        speed_rpm: 电机转速，单位 rpm
    返回:
        HTML 字符串
    """
    return (
        f'<div class="block-popup" style="background:#fff;border:1px solid #d0ccc6;'
        f'border-radius:0;padding:12px 14px;box-shadow:0 2px 8px rgba(0,0,0,0.1);'
        f'min-width:140px;">'
        f'<div style="font-size:10px;font-weight:700;color:#000;margin-bottom:8px;">Motor</div>'
        f'<div style="border-top:1px solid #d0ccc6;padding-top:8px;">'
        f'{_value_row("T", torque_Nm, "Nm")}'
        f'{_value_row("n", speed_rpm, "rpm")}'
        f'</div>'
        f'<div style="border-top:1px solid #d0ccc6;margin-top:8px;padding-top:8px;">'
        f'<button class="pin-btn" style="font-size:9px;color:#cc0000;background:none;'
        f'border:1px solid #cc0000;padding:2px 8px;cursor:pointer;">Pin</button></div></div>'
    )


def render_rack_popup(rack_force_N: float) -> str:
    """生成齿条弹出卡片 HTML。

    参数:
        rack_force_N: 齿条轴向力，单位 N
    返回:
        HTML 字符串
    """
    return (
        f'<div class="block-popup" style="background:#fff;border:1px solid #d0ccc6;'
        f'border-radius:0;padding:12px 14px;box-shadow:0 2px 8px rgba(0,0,0,0.1);'
        f'min-width:140px;">'
        f'<div style="font-size:10px;font-weight:700;color:#000;margin-bottom:8px;">Rack · 齿条</div>'
        f'<div style="border-top:1px solid #d0ccc6;padding-top:8px;">'
        f'{_value_row("F", rack_force_N, "N")}'
        f'</div>'
        f'<div style="border-top:1px solid #d0ccc6;margin-top:8px;padding-top:8px;">'
        f'<button class="pin-btn" style="font-size:9px;color:#cc0000;background:none;'
        f'border:1px solid #cc0000;padding:2px 8px;cursor:pointer;">Pin</button></div></div>'
    )


def _force_row(label: str, value: float) -> str:
    """生成力分量行 HTML（固定单位 N）。"""
    return (
        f'<div style="display:flex;justify-content:space-between;padding:2px 0;font-size:11px;">'
        f'<span style="color:#888;">{label}</span>'
        f'<span style="font-family:SF Mono,monospace;color:#000;">{value:,.2f}</span>'
        f'<span style="color:#aaa;font-size:9px;">N</span></div>'
    )


def _value_row(label: str, value: float, unit: str) -> str:
    """生成通用数值行 HTML。"""
    return (
        f'<div style="display:flex;justify-content:space-between;padding:2px 0;font-size:11px;">'
        f'<span style="color:#888;">{label}</span>'
        f'<span style="font-family:SF Mono,monospace;color:#000;">{value:.2f}</span>'
        f'<span style="color:#aaa;font-size:9px;">{unit}</span></div>'
    )
