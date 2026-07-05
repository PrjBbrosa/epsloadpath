"""打包运行时辅助函数测试：跨平台缓存目录与 ui.run 参数开关。"""

import inspect
from pathlib import Path
import tempfile
import tomllib

from epsloadpath.ui.app import _prepare_cache_env, _run_kwargs, main


def test_prepare_cache_env_uses_tempdir_and_creates_dirs():
    import os

    mpl_dir, cache_dir = _prepare_cache_env()

    tmp_root = tempfile.gettempdir()
    assert mpl_dir.startswith(tmp_root)
    assert cache_dir.startswith(tmp_root)
    assert os.path.isdir(mpl_dir)
    assert os.path.isdir(cache_dir)
    assert os.environ["MPLCONFIGDIR"] == mpl_dir
    assert os.environ["XDG_CACHE_HOME"] == cache_dir


def test_run_kwargs_web_mode_matches_legacy_behavior():
    kwargs = _run_kwargs(native=False)

    assert kwargs == {
        "title": "EPS Stage1 Workbench",
        "reload": False,
        "host": "127.0.0.1",
        "show": False,
    }


def test_run_kwargs_native_mode_opens_desktop_window():
    kwargs = _run_kwargs(native=True)

    assert kwargs["native"] is True
    assert kwargs["reload"] is False
    assert kwargs["title"] == "EPS Stage1 Workbench"
    assert "host" not in kwargs
    assert "show" not in kwargs


def test_main_accepts_native_keyword_only_arg():
    sig = inspect.signature(main)
    assert "native" in sig.parameters
    param = sig.parameters["native"]
    assert param.kind is inspect.Parameter.KEYWORD_ONLY
    assert param.default is False


def test_pyproject_includes_bearing_json_package_data():
    pyproject = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))

    assert pyproject["tool"]["setuptools"]["package-data"]["epsloadpath"] == ["data/**/*.json"]
