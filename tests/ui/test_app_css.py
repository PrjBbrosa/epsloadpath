"""工作台全局 CSS 规范断言（Porsche Engineering 精密工程风）。"""

import inspect

import epsloadpath.ui.app as app_module
from epsloadpath.ui.app import APP_CSS


def test_buttons_are_square_cornered():
    """所有按钮直角：覆盖 Quasar 默认 3px 圆角。"""
    assert ".q-btn {" in APP_CSS
    q_btn = APP_CSS.split(".q-btn {", 1)[1].split("}", 1)[0]
    assert "border-radius: 0" in q_btn


def test_diagnostic_rows_have_separator_spacing():
    """诊断条目在中文块名 / 来源标签 / 报警文本间保持间距，避免文字粘连。

    三个 span 嵌在同一个 ui.html 包裹元素内，故分隔靠 span 自身的右外边距，
    而非 flex 行 gap（行 gap 只作用于包裹元素与按钮之间）。
    """
    assert ".diagnostic-row {" in APP_CSS
    row_css = APP_CSS.split(".diagnostic-row {", 1)[1].split("}", 1)[0]
    assert "display: flex" in row_css

    block_css = APP_CSS.split(".diagnostic-block {", 1)[1].split("}", 1)[0]
    source_css = APP_CSS.split(".diagnostic-source {", 1)[1].split("}", 1)[0]
    assert "margin-right" in block_css
    assert "margin-right" in source_css


def test_model_upload_overrides_quasar_blue():
    """载入模型上传控件覆盖为白底 / 暖灰直角边框 / 红强调。"""
    assert ".model-upload.q-uploader {" in APP_CSS
    uploader_css = APP_CSS.split(".model-upload.q-uploader {", 1)[1].split("}", 1)[0]
    assert "border: 1px solid #d0ccc6" in uploader_css
    assert "border-radius: 0" in uploader_css
    assert "background: #ffffff" in uploader_css
    # 上传控件挂载了 model-upload 类，供上述覆盖生效
    assert '.classes("model-upload")' in inspect.getsource(app_module._render_dock)
