import pandas as pd
from epsloadpath.ui.sweep import render_sweep_chart_html


def test_sweep_chart_html_contains_plotly():
    df = pd.DataFrame({"torque_Nm": [1.0, 2.0, 3.0], "motor.T": [1.0, 2.0, 3.0]})
    html = render_sweep_chart_html(df, x_param="torque_Nm")
    assert "plotly" in html.lower() or "<div" in html


def test_sweep_chart_html_multiple_series():
    df = pd.DataFrame({
        "torque_Nm": [1.0, 2.0],
        "motor.T": [1.0, 2.0],
        "brg.Fy": [100.0, 200.0],
    })
    html = render_sweep_chart_html(df, x_param="torque_Nm")
    assert "motor.T" in html
    assert "brg.Fy" in html
