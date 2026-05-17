"""
批处理辅助脚本 — 被 TDX_Manager.bat 调用
用法: python batch_helper.py <命令> <blocknew目录路径>
"""

import sys
import os
from pathlib import Path


def overview(tdx_path: str):
    """在批处理菜单中显示板块概览"""
    sys.path.insert(0, str(Path(__file__).parent))
    from tdx_block import TdxBlockManager
    try:
        mgr = TdxBlockManager(tdx_path)
        blocks = mgr.load_all()
        stats = mgr.get_stats()
        total = stats['total_blocks']
        stocks = stats['total_stocks']
        empty = stats['empty_blocks']
        print("║  板块数: {:>4d}    股票总数: {:>6d}    空板块: {:>4d}              ║".format(
            total, stocks, empty))
        mb = stats['max_block']
        if mb:
            max_name = mb.name
            max_cnt = mb.stock_count
            print("║  最大板块: {} ({}只)".format(max_name, max_cnt))
    except Exception as e:
        print("║  数据加载失败: {}".format(e))


def stats(tdx_path: str):
    """显示详细统计"""
    sys.path.insert(0, str(Path(__file__).parent))
    from tdx_block import TdxBlockManager, MARKET_NAME
    import os as _os

    mgr = TdxBlockManager(tdx_path)
    blocks = mgr.load_all()
    stats = mgr.get_stats()

    cfg_path = Path(tdx_path) / 'blocknew.cfg'

    print("  目标目录:      " + tdx_path)
    print("  CFG 文件大小:  {} 字节".format(_os.path.getsize(cfg_path) if cfg_path.exists() else 0))
    print("  板块总数:      {}".format(stats['total_blocks']))
    print("  股票总数:      {}".format(stats['total_stocks']))
    print("  空板块数:      {}".format(stats['empty_blocks']))
    if stats['max_block']:
        mb = stats['max_block']
        print("  最大板块:      {} ({}只)".format(mb.name, mb.stock_count))

    print()
    print("  ── 市场分布 ──")
    total = 0
    for prefix, count in sorted(stats['market_dist'].items()):
        name = MARKET_NAME.get(prefix, '其他({})'.format(prefix))
        pct = count / stats['total_stocks'] * 100 if stats['total_stocks'] > 0 else 0
        print("    {:12s}  {:>6d}  ({:.1f}%)".format(name, count, pct))
        total += count
    print("    {:12s}  {:>6d}".format("合计", total))

    print()
    print("  ── 板块按股票数分布 ──")
    bins = {'0': 0, '1-10': 0, '11-50': 0, '51-200': 0, '201-1000': 0, '1000+': 0}
    for b in blocks:
        c = b.stock_count
        if c == 0:
            bins['0'] += 1
        elif c <= 10:
            bins['1-10'] += 1
        elif c <= 50:
            bins['11-50'] += 1
        elif c <= 200:
            bins['51-200'] += 1
        elif c <= 1000:
            bins['201-1000'] += 1
        else:
            bins['1000+'] += 1
    maxv = max(bins.values()) if bins else 1
    for k, v in bins.items():
        bar = '#' * (v * 30 // maxv)
        print("    {:>8s}: {:>4d}  {}".format(k, v, bar))


def env_check(tdx_path: str):
    """检查环境和文件结构"""
    errors = []

    # Python
    v = sys.version_info
    if v.major < 3 or (v.major == 3 and v.minor < 8):
        errors.append("需要 Python 3.8+，当前: {}.{}".format(v.major, v.minor))

    # Textual
    try:
        import textual
        tv = getattr(textual, '__version__', '?')
    except ImportError:
        errors.append("缺少 Textual 库，请执行: pip install textual")

    # CFG 文件
    cfg = Path(tdx_path) / 'blocknew.cfg'
    if not cfg.exists():
        errors.append("未找到 blocknew.cfg，请确认目录正确")

    print("环境检查结果:")
    print("  Python:       {}.{}".format(v.major, v.minor))
    print("  Textual:      {}".format(tv if 'tv' in dir() else '未安装'))
    print("  CFG 文件:     {} ({} 字节)".format(
        "✓" if cfg.exists() else "✗",
        cfg.stat().st_size if cfg.exists() else 0))
    print("  脚本目录:     " + str(Path(__file__).parent))
    print("  目标目录:     " + tdx_path)

    if errors:
        print("\n  ⚠ 发现 {} 个问题:".format(len(errors)))
        for e in errors:
            print("    - " + e)
        return False
    return True


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("用法: python batch_helper.py <命令> <路径>")
        sys.exit(1)

    cmd = sys.argv[1]
    path = sys.argv[2]

    if cmd == 'overview':
        overview(path)
    elif cmd == 'stats':
        stats(path)
    elif cmd == 'env':
        env_check(path)
    else:
        print("未知命令: " + cmd)
        sys.exit(1)
