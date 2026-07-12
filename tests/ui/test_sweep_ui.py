import pandas as pd
import epsloadpath.ui.sweep as sweep_module
from epsloadpath.ui.sweep import render_sweep_chart_html


def test_sweep_module_docstring_describes_actual_implementation():
    """模块 docstring 应如实描述手写 SVG + CSV，而非 Plotly。"""
    doc = sweep_module.__doc__ or ""
    assert "Plotly" not in doc
    assert "SVG" in doc
    assert "CSV" in doc


def test_sweep_chart_html_contains_safe_svg():
    df = pd.DataFrame({"torque_Nm": [1.0, 2.0, 3.0], "motor.T": [1.0, 2.0, 3.0]})
    html = render_sweep_chart_html(df, x_param="torque_Nm")
    assert "<svg" in html
    assert "<script" not in html.lower()


def test_sweep_chart_html_multiple_series():
    df = pd.DataFrame({
        "torque_Nm": [1.0, 2.0],
        "motor.T": [1.0, 2.0],
        "brg.Fy": [100.0, 200.0],
    })
    html = render_sweep_chart_html(df, x_param="torque_Nm")
    assert "motor.T" in html
    assert "brg.Fy" in html


def test_sweep_runs_overlay_only_same_param_and_visible():
    from epsloadpath.ui.sweep import SweepRun, overlayable_runs, render_sweep_runs_chart_html

    df = pd.DataFrame({"param": [1.0, 2.0], "out": [10.0, 20.0]})
    runs = [
        SweepRun("r1", "a", "param", "a.param", "run1", df, True),
        SweepRun("r2", "a", "param", "a.param", "run2", df * 2, True),
        SweepRun("r3", "a", "param", "a.param", "hidden", df, False),
        SweepRun("r4", "c", "param", "c.param", "other-x", df, True),
    ]

    assert [run.id for run in overlayable_runs(runs, "a.param")] == ["r1", "r2"]
    html = render_sweep_runs_chart_html(runs, "a.param")
    assert "run1" in html and "run2" in html
    assert "hidden" not in html and "other-x" not in html
    assert 'data-sweep-output="out"' in html


def test_sweep_runs_render_one_chart_per_output():
    from epsloadpath.ui.sweep import SweepRun, render_sweep_runs_chart_html

    df = pd.DataFrame({"param": [1.0, 2.0], "force": [10.0, 20.0], "torque": [2.0, 4.0]})
    html = render_sweep_runs_chart_html(
        [SweepRun("r1", "a", "param", "a.param", "run1", df)],
        "a.param",
    )

    assert html.count("data-sweep-output=") == 2
    assert "force" in html and "torque" in html


def test_sweep_runs_to_csv_includes_only_visible_runs():
    from epsloadpath.ui.sweep import SweepRun, sweep_runs_to_csv

    df = pd.DataFrame({"param": [1.0], "out": [10.0]})
    runs = [
        SweepRun("r1", "a", "param", "a.param", "run1", df, True),
        SweepRun("r2", "a", "param", "a.param", "hidden", df, False),
    ]

    csv_text = sweep_runs_to_csv(runs)

    assert csv_text.splitlines()[0].startswith("run_label,param_path")
    assert "run1" in csv_text
    assert "hidden" not in csv_text
