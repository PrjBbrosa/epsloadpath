from epsloadpath.ui.module_tree import build_module_tree_html


def test_module_tree_outputs_real_block_selection_attributes():
    html = build_module_tree_html(
        selected_block_id="worm_shaft",
        block_values={"worm_shaft": {"fa_N": 2985.6}},
    )

    assert 'data-tree-block="worm_shaft"' in html
    assert 'data-sel=' not in html
    assert 'class="module-tree-item active"' in html
    assert "蜗杆轴" in html


def test_module_tree_supports_nested_metric_values():
    html = build_module_tree_html(
        selected_block_id=None,
        block_values={"worm_shaft": {"fa_N": 2985.6}},
    )

    assert "FA" in html
    assert "2,985.6" in html
    assert "N" in html


def test_module_tree_includes_reaction_nodes_and_navigation_sections():
    html = build_module_tree_html(selected_block_id="brg_worm_L", block_values={})

    assert "系统模板" in html
    assert "模块树" in html
    assert 'data-tree-block="brg_worm_L"' in html
    assert "BRG WORM L" in html
    assert 'class="col-left-rail"' in html
