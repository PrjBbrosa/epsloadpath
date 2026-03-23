from epsloadpath.schemas.outputs import BearingReaction
from epsloadpath.ui.block_popup import render_bearing_popup, render_motor_popup, render_rack_popup


def test_bearing_popup_contains_forces():
    reaction = BearingReaction(name="worm_left", force_x_N=-12.3, force_y_N=456.7, force_z_N=-89.0)
    html = render_bearing_popup(reaction, arrangement_type="FIX")
    assert "-12.3" in html or "-12.30" in html
    assert "456.7" in html or "456.70" in html
    assert "FIX" in html
    assert "Pin" in html


def test_motor_popup_contains_values():
    html = render_motor_popup(torque_Nm=3.5, speed_rpm=1500.0)
    assert "3.50" in html or "3.5" in html
    assert "1500" in html
    assert "Pin" in html


def test_rack_popup_contains_force():
    html = render_rack_popup(rack_force_N=4521.0)
    assert "4521" in html or "4,521" in html
    assert "Pin" in html
