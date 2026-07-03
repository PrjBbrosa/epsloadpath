"""EPSloadPath 打包冻结入口。

以独立桌面窗口（NiceGUI native / pywebview）启动工作台。
freeze_support 供 PyInstaller 冻结环境下的多进程正确初始化。
"""

import multiprocessing

from epsloadpath.ui.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main(native=True)
