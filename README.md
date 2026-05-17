# TDX Block Manager (通达信板块管理器)

通达信自定义板块批量管理工具。提供 TUI 图形界面和批处理菜单，支持跨版本独立运行。

## 功能

- **TUI 管理器** — Textual 图形界面，树形浏览、搜索、批量删除、合并板块、重命名等
- **CFG 诊断扫描** — 检测空洞记录、ID异常、孤儿 .blk 文件
- **软修复** — 清理有 ID 无名称的异常记录
- **硬修复** — 压缩 CFG 文件、移除空洞、清理孤儿 .blk
- **详细统计** — 板块分布、市场分布、股票数直方图
- **跨版本支持** — 可管理任意通达信安装目录下的 blocknew

## 文件说明

| 文件 | 说明 |
|------|------|
| `tdx_block.py` | 数据层 — CFG/CLR/BLK 二进制解析与读写 |
| `blocknew_tui.py` | TUI 界面 — Textual 图形化管理器 |
| `clean_blocks.py` | 诊断/修复工具 |
| `batch_helper.py` | 批处理辅助函数 |
| `launch_tui.py` | Python 入口（`python launch_tui.py <路径>`） |
| `TDX_Manager.bat` | Windows 菜单（双击运行） |

## 使用方法

### Windows 双击运行

```
双击 TDX_Manager.bat
```

首次运行会自动检测 Python 和 Textual 依赖。

### 命令行

```bash
# 启动 TUI 管理器
python launch_tui.py D:/path/to/T0002/blocknew

# 扫描诊断
python clean_blocks.py D:/path/to/T0002/blocknew scan

# 软修复
python clean_blocks.py D:/path/to/T0002/blocknew fix

# 硬修复（压缩 CFG）
python clean_blocks.py D:/path/to/T0002/blocknew fix-hard

# 统计
python batch_helper.py D:/path/to/T0002/blocknew stats
```

## 环境要求

- Python 3.8+
- [Textual](https://github.com/Textualize/textual)（首次运行自动安装）
