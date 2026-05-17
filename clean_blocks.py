"""
通达信板块 CFG 文件空洞诊断与修复工具

问题诊断：
1. CFG 中的全零记录（空洞）—— 占用位置但不显示
2. CFG 中有 ID 但无名称的记录 —— 导致通达信显示"空板块占位"
3. CFG 中有名称但无对应 .blk 文件的记录 —— 显示为空板块
4. 有 .blk 文件但无 CFG 记录的 —— 通达信无法识别

使用方法：
  python clean_blocks.py scan     仅扫描诊断
  python clean_blocks.py fix      修复（清理空洞和无效记录）
  python clean_blocks.py fix-hard 强力修复（包括整理 CFG 文件大小）
"""

import os
import sys
import shutil
from pathlib import Path

BLKDIR = Path(__file__).parent
CFG_PATH = BLKDIR / 'blocknew.cfg'
CLR_PATH = BLKDIR / 'blocknew.clr'
BACKUP_DIR = BLKDIR / '_blocknew_backup'

REC_SIZE = 0x78  # 120
ID_OFFSET = 0x32


def scan():
    """扫描 CFG 文件，报告所有问题"""
    data = CFG_PATH.read_bytes()
    total_recs = len(data) // REC_SIZE

    problems = {
        'all_zero': [],          # 全零记录
        'has_id_no_name': [],    # 有ID无名称
        'has_name_no_id': [],    # 有名称无ID
        'has_id_name_no_blk': [],  # 有ID有名称但无blk文件
        'orphan_blk': [],        # 有blk文件但无CFG记录
        'valid': [],             # 正常
    }

    # 收集所有 CFG 中的 blk_id
    cfg_ids = set()

    for i in range(0, len(data), REC_SIZE):
        rec = data[i:i + REC_SIZE]
        rec_num = i // REC_SIZE

        is_all_zero = all(b == 0 for b in rec)

        # 读取 ID
        id_raw = rec[ID_OFFSET:ID_OFFSET + 16]
        id_null = id_raw.find(b'\x00')
        blk_id = id_raw[:id_null].decode('gbk', errors='replace') if id_null > 0 else ''

        # 读取名称
        name = ''
        for skip in range(0, 16, 2):
            nb = rec[skip:48]
            np = nb.find(b'\x00')
            if np > 0 and np % 2 == 0:
                try:
                    c = nb[:np].decode('gbk')
                    if c.strip() and len(c) >= 2:
                        if len(c) > len(name):
                            name = c
                except:
                    continue

        has_blk_file = (BLKDIR / f'{blk_id}.blk').exists() if blk_id else False
        has_dat_file = (BLKDIR / f'{blk_id}.dat').exists() if blk_id else False

        if blk_id:
            cfg_ids.add(blk_id)

        if is_all_zero:
            problems['all_zero'].append((rec_num, i, ''))
        elif blk_id and not name:
            problems['has_id_no_name'].append((rec_num, i, blk_id, has_blk_file))
        elif name and not blk_id:
            problems['has_name_no_id'].append((rec_num, i, name))
        elif blk_id and name and not has_blk_file:
            problems['has_id_name_no_blk'].append((rec_num, i, name, blk_id))
        else:
            problems['valid'].append((rec_num, name, blk_id))

    # 检查孤儿 .blk 文件（有文件但无 CFG 记录）
    for f in sorted(BLKDIR.glob('*.blk')):
        bid = f.stem
        if bid not in cfg_ids and bid not in ('blocknew',):
            sz = f.stat().st_size
            problems['orphan_blk'].append((bid, sz))

    # ===== 输出报告 =====
    print("=" * 60)
    print(f"  通达信板块 CFG 诊断报告")
    print(f"  文件: {CFG_PATH}")
    print(f"  大小: {len(data)} 字节, {total_recs} 个记录槽位")
    print("=" * 60)

    az = problems['all_zero']
    if az:
        print(f"\n[空洞] 全零记录: {len(az)} 个 (占用空间但不显示)")
        if len(az) <= 20:
            for rn, off, _ in az:
                print(f"  记录 #{rn:3d}  偏移 {off:#x}")
        else:
            for rn, off, _ in az[:10]:
                print(f"  记录 #{rn:3d}  偏移 {off:#x}")
            print(f"  ... 及 {len(az)-10} 个")
    else:
        print("\n[空洞] 全零记录: 0 个 [OK]")

    hn = problems['has_id_no_name']
    if hn:
        print(f"\n[异常] 有ID无名称: {len(hn)} 个 (这是导致空板块占位的主因!)")
        for rn, off, bid, has_blk in hn:
            blk_status = "有blk文件" if has_blk else "无blk文件"
            print(f"  记录 #{rn:3d}  偏移 {off:#x}  ID=\"{bid}\" ({blk_status})")
    else:
        print("\n[异常] 有ID无名称: 0 个 [OK]")

    ni = problems['has_name_no_id']
    if ni:
        print(f"\n[异常] 有名称无ID: {len(ni)} 个")
        for rn, off, name in ni:
            print(f"  记录 #{rn:3d}  偏移 {off:#x}  name=\"{name}\"")
    else:
        print("\n[异常] 有名称无ID: 0 个 [OK]")

    nb = problems['has_id_name_no_blk']
    if nb:
        print(f"\n[警告] 有ID名称但缺blk文件: {len(nb)} 个 (显示为空板块)")
        for rn, off, name, bid in nb:
            print(f"  记录 #{rn:3d}  偏移 {off:#x}  \"{name}\" ({bid})")
    else:
        print("\n[警告] 有ID名称但缺blk文件: 0 个 [OK]")

    ob = problems['orphan_blk']
    if ob:
        print(f"\n[孤儿] 无CFG记录的.blk文件: {len(ob)} 个 (通达信不识别)")
        for bid, sz in ob[:15]:
            print(f"  {bid}.blk ({sz} 字节)")
        if len(ob) > 15:
            print(f"  ... 及 {len(ob)-15} 个")
    else:
        print("\n[孤儿] 无CFG记录的.blk文件: 0 个 [OK]")

    print(f"\n正常记录: {len(problems['valid'])} 个")
    print()

    return problems


def backup():
    """备份原始文件"""
    BACKUP_DIR.mkdir(exist_ok=True)
    for f in ['blocknew.cfg', 'blocknew.clr']:
        src = BLKDIR / f
        dst = BACKUP_DIR / f
        if src.exists():
            shutil.copy2(src, dst)
            print(f"  已备份: {f} -> {dst}")
    print(f"  备份目录: {BACKUP_DIR}")


def fix_soft():
    """软修复：清理有ID无名称的记录（零风险）"""
    data = bytearray(CFG_PATH.read_bytes())
    fixed = 0

    for i in range(0, len(data), REC_SIZE):
        if i + REC_SIZE > len(data):
            break
        rec = data[i:i + REC_SIZE]

        # 跳过全零
        if all(b == 0 for b in rec):
            continue

        # 读取 ID
        id_raw = data[i + ID_OFFSET:i + ID_OFFSET + 16]
        id_null = id_raw.find(b'\x00')
        blk_id = id_raw[:id_null].decode('gbk', errors='replace') if id_null > 0 else ''

        # 读取名称
        name = ''
        for skip in range(0, 16, 2):
            nb = data[i + skip:i + 48]
            np = nb.find(b'\x00')
            if np > 0 and np % 2 == 0:
                try:
                    c = nb[:np].decode('gbk')
                    if c.strip() and len(c) >= 2:
                        if len(c) > len(name):
                            name = c
                except:
                    continue

        # 有ID无名称 → 清空记录
        if blk_id and not name:
            for j in range(i, min(i + REC_SIZE, len(data))):
                data[j] = 0
            fixed += 1
            print(f"  [OK] 已清理: 记录 #{i // REC_SIZE:3d} ID=\"{blk_id}\"")

    if fixed:
        CFG_PATH.write_bytes(bytes(data))
        print(f"\n已清理 {fixed} 个异常记录，CFG 文件已更新")
    else:
        print("无需清理")

    return fixed


def fix_hard():
    """强力修复：压缩 CFG 文件，移除所有空洞（有一定风险）"""
    backup()

    data = CFG_PATH.read_bytes()
    valid_records = []

    for i in range(0, len(data), REC_SIZE):
        if i + REC_SIZE > len(data):
            break
        rec = data[i:i + REC_SIZE]

        # 跳过全零
        if all(b == 0 for b in rec):
            continue

        # 读取 ID
        id_raw = rec[ID_OFFSET:ID_OFFSET + 16]
        id_null = id_raw.find(b'\x00')
        blk_id = id_raw[:id_null].decode('gbk', errors='replace') if id_null > 0 else ''

        # 读取名称
        name = ''
        for skip in range(0, 16, 2):
            nb = rec[skip:48]
            np = nb.find(b'\x00')
            if np > 0 and np % 2 == 0:
                try:
                    c = nb[:np].decode('gbk')
                    if c.strip() and len(c) >= 2:
                        if len(c) > len(name):
                            name = c
                except:
                    continue

        # 有效记录：必须有ID 且有名称
        if blk_id and name:
            valid_records.append(rec)

    # 重建 CFG
    new_data = b''.join(valid_records)
    CFG_PATH.write_bytes(new_data)

    old_count = len(data) // REC_SIZE
    new_count = len(new_data) // REC_SIZE
    print(f"CFG 文件: {len(data)} 字节 ({old_count} 槽位) → {len(new_data)} 字节 ({new_count} 记录)")
    print(f"已移除 {old_count - new_count} 个空洞记录")

    # 同时清理孤儿 .blk 文件
    cfg_ids = set()
    for rec in valid_records:
        id_raw = rec[ID_OFFSET:ID_OFFSET + 16]
        id_null = id_raw.find(b'\x00')
        if id_null > 0:
            bid = id_raw[:id_null].decode('gbk', errors='replace')
            cfg_ids.add(bid)

    cleaned = 0
    for f in sorted(BLKDIR.glob('*.blk')):
        bid = f.stem
        if bid not in cfg_ids and bid not in ('blocknew',):
            # 移到备份目录
            backup_blk = BACKUP_DIR / f.name
            shutil.move(str(f), str(backup_blk))
            cleaned += 1
            print(f"  已移除孤儿blk: {f.name} -> {backup_blk}")

    if cleaned:
        print(f"已清理 {cleaned} 个孤儿 .blk 文件")

    return new_count


if __name__ == '__main__':
    # 解析路径参数: clean_blocks.py [路径] scan|fix|fix-hard
    args = sys.argv[1:]
    path_arg = '.'
    cmd = 'scan'

    if args and args[0] in ('scan', 'fix', 'fix-hard'):
        cmd = args[0]
    elif len(args) >= 2 and args[1] in ('scan', 'fix', 'fix-hard'):
        path_arg = args[0]
        cmd = args[1]
    elif args and not args[0] in ('scan', 'fix', 'fix-hard'):
        path_arg = args[0]

    # 更新路径
    BLKDIR = Path(path_arg).resolve()
    CFG_PATH = BLKDIR / 'blocknew.cfg'
    CLR_PATH = BLKDIR / 'blocknew.clr'
    BACKUP_DIR = BLKDIR / '_blocknew_backup'

    if not BLKDIR.exists():
        print(f"错误: 目录不存在 {BLKDIR}")
        sys.exit(1)
    if not CFG_PATH.exists():
        print(f"错误: 未找到 blocknew.cfg，请确认是通达信 T0002/blocknew 目录")
        sys.exit(1)

    print(f"目标目录: {BLKDIR}")

    if cmd == 'scan':
        scan()
    elif cmd == 'fix':
        backup()
        fix_soft()
        print("\n诊断结果：")
        scan()
    elif cmd == 'fix-hard':
        fix_hard()
        print("\n诊断结果：")
        scan()
    else:
        print(f"未知命令: {cmd}")
        print("用法: python clean_blocks.py [scan|fix|fix-hard]")
