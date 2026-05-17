'''
通达信板块管理器 - 通用启动脚本
可以在任意目录运行，通过参数指定通达信 T0002/blocknew 目录

用法:
  python launch_tui.py D:/通达信/T0002/blocknew
  python launch_tui.py .        # 当前目录
  python launch_tui.py          # 同上（默认当前目录）
'''

import sys
from pathlib import Path

# 保证能找到同目录下的 tdx_block.py
SCRIPT_DIR = Path(__file__).parent.resolve()
sys.path.insert(0, str(SCRIPT_DIR))

from blocknew_tui import main

if __name__ == '__main__':
    main()
