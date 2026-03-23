from epsloadpath.ui.app import build_initial_state, recalculate_from_form_data


def test_build_initial_state_returns_example_result():
    state = build_initial_state()

    assert state.error_message is None
    assert state.result is not None
    assert state.view.summary_cards


def test_recalculate_from_form_data_keeps_last_successful_result_on_validation_error():
    state = build_initial_state()
    form_data = state.form_data
    form_data["helical_mesh"]["mesh_efficiency"] = 0.0

    next_state = recalculate_from_form_data(form_data, state)

    assert next_state.error_message is not None
    assert next_state.result == state.result
    assert next_state.view == state.view
