import inspect

import epsloadpath.ui.app as app_module
from epsloadpath.ui.app import build_initial_state, recalculate_from_form_data


def test_build_initial_state_returns_example_result():
    state = build_initial_state()

    assert state.error_message is None
    assert state.dual_result is not None


def test_recalculate_from_form_data_keeps_last_successful_result_on_validation_error():
    state = build_initial_state()
    form_data = state.form_data
    form_data["helical_mesh"]["mesh_efficiency"] = 0.0

    next_state = recalculate_from_form_data(form_data, state)

    assert next_state.error_message is not None
    assert next_state.dual_result == state.dual_result


def test_shaft_detail_view_embeds_shaft_svg_for_shaft_block():
    src = inspect.getsource(app_module._render_shaft_detail_view)

    assert "build_shaft_layout" in src
    assert "render_shaft_svg" in src
    assert "shaft-detail-breadcrumb" in src


def test_dock_render_wires_export_buttons():
    src = inspect.getsource(app_module._render_dock)

    assert "export_block_markdown" in src
    assert "export_block_json" in src
    assert "export_watch_csv" in src
    assert "download" in src
    assert "build_dual_pinion_block_results(state.dual_input_data, state.dual_result)" in src


def test_dock_render_wires_sweep_to_dual_pinion_graph():
    src = inspect.getsource(app_module._render_dock)
    helper_src = inspect.getsource(app_module._run_sweep_safely)

    assert "build_sweep_param_options" in src
    assert "_run_sweep_safely" in src
    assert "render_sweep_runs_chart_html" in src
    assert "return df" in helper_src
    assert "execute_sweep" in helper_src
    assert "_build_dual_pinion_graph_structure" in src
    assert "_set_static_inputs" in src
