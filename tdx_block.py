"""
通达信板块管理器 - 数据层
解析 blocknew.cfg, blocknew.clr, *.blk 文件
"""

import os
import struct
from dataclasses import dataclass, field
from typing import List, Optional
from pathlib import Path

# CFG 记录结构
CFG_RECORD_SIZE = 0x78  # 120 bytes
CFG_ID_OFFSET = 0x32     # ID 在记录中的偏移

# 市场前缀映射
MARKET_MAP = {
    '0': 'SZ',  # 深圳主板
    '1': 'SH',  # 上海
    '3': 'SZ',  # 创业板
    '4': 'BJ',  # 北交所
    '5': 'SH',  # 上海
    '8': 'BJ',  # 北交所
}

MARKET_NAME = {
    '0': '深圳主板',
    '1': '上海',
    '3': '创业板',
    '4': '北交所',
    '5': '上海(5)',
    '8': '北交所(8)',
}


@dataclass
class BlockInfo:
    """单个板块信息"""
    name: str          # 中文名称
    blk_id: str        # 文件名（不含 .blk）
    stock_codes: List[str] = field(default_factory=list)  # 7位编码
    color: str = ''    # 颜色 #RRGGBB
    stock_count: int = 0


@dataclass
class StockInfo:
    """股票信息"""
    code_7: str          # 7位编码 (如 1600186)
    market: str          # 市场代码 (SH/SZ/BJ)
    code_6: str          # 6位代码
    market_prefix: str   # 1位市场前缀 (0/1/3/4/5/8)


def parse_7digit(code_7: str) -> StockInfo:
    """解析7位编码"""
    code_7 = code_7.strip()
    if len(code_7) < 6:
        return StockInfo(code_7, '', code_7, '')
    market_prefix = code_7[0]
    code_6 = code_7[-6:]
    market = MARKET_MAP.get(market_prefix, f'?({market_prefix})')
    return StockInfo(code_7, market, code_6, market_prefix)


class TdxBlockManager:
    """通达信板块数据管理器"""

    def __init__(self, blkdir: str):
        self.blkdir = Path(blkdir)
        self.cfg_path = self.blkdir / 'blocknew.cfg'
        self.clr_path = self.blkdir / 'blocknew.clr'
        self.blocks: List[BlockInfo] = []
        self._block_map: dict[str, BlockInfo] = {}  # blk_id -> BlockInfo
        self._name_map: dict[str, BlockInfo] = {}   # name -> BlockInfo

    def load_all(self) -> List[BlockInfo]:
        """加载所有板块数据"""
        self.blocks = []
        self._block_map = {}
        self._name_map = {}

        # 1. 解析 CFG 获取板块列表
        cfg_entries = self._parse_cfg()

        # 2. 解析 CLR 获取颜色
        clr_colors = self._parse_clr()

        # 3. 读取 .blk 文件
        for name, blk_id in cfg_entries:
            color = clr_colors.get(name, '')
            blk_path = self.blkdir / f'{blk_id}.blk'
            codes = self._read_blk(blk_path)
            info = BlockInfo(
                name=name,
                blk_id=blk_id,
                stock_codes=codes,
                color=color,
                stock_count=len(codes),
            )
            self.blocks.append(info)
            self._block_map[blk_id] = info
            self._name_map[name] = info

        return self.blocks

    def _parse_cfg(self) -> List[tuple[str, str]]:
        """解析 blocknew.cfg，返回 [(name, blk_id), ...]"""
        if not self.cfg_path.exists():
            return []

        data = self.cfg_path.read_bytes()
        entries = []

        for i in range(0, len(data), CFG_RECORD_SIZE):
            rec = data[i:i + CFG_RECORD_SIZE]
            if len(rec) < CFG_RECORD_SIZE:
                break

            # 解析 ID
            id_raw = rec[CFG_ID_OFFSET:CFG_ID_OFFSET + 16]
            id_null = id_raw.find(b'\x00')
            if id_null < 0:
                continue
            blk_id = id_raw[:id_null].decode('gbk', errors='replace')
            if not blk_id.strip():
                continue

            # 解析名称：48字节 GBK，跳过可能的偏移
            name_raw = rec[:48]
            name = ''
            for skip in range(0, 16, 2):
                nb = name_raw[skip:]
                null_pos = nb.find(b'\x00')
                if null_pos > 0 and null_pos % 2 == 0:
                    try:
                        candidate = nb[:null_pos].decode('gbk')
                        if candidate.strip() and len(candidate) >= 2:
                            if len(candidate) > len(name):
                                name = candidate
                    except:
                        continue
            # fallback: use blk_id as name if none found
            if not name:
                name = blk_id

            entries.append((name, blk_id))

        return entries

    def _parse_clr(self) -> dict[str, str]:
        """解析 blocknew.clr，返回 {name: #RRGGBB}"""
        if not self.clr_path.exists():
            return {}

        data = self.clr_path.read_bytes()
        colors: dict[str, str] = {}

        i = 0
        while i < len(data) - 64:
            name_bytes = data[i:i + 48]
            null_pos = name_bytes.find(b'\x00')
            if null_pos > 0:
                try:
                    name = name_bytes[:null_pos].decode('gbk')
                    if name.strip() and len(name.strip()) >= 2 and any(ord(c) > 127 for c in name):
                        color_val = struct.unpack('<I', data[i + 48:i + 52])[0]
                        r = (color_val >> 16) & 0xFF
                        g = (color_val >> 8) & 0xFF
                        b = color_val & 0xFF
                        colors[name] = f'#{r:02X}{g:02X}{b:02X}'
                        i += 0x40  # 64 bytes per record
                        continue
                except:
                    pass
            i += 1

        return colors

    def _read_blk(self, path: Path) -> List[str]:
        """读取 .blk 文件，返回 7位编码列表"""
        if not path.exists() or path.stat().st_size == 0:
            return []
        try:
            text = path.read_text('gbk')
            codes = [line.strip() for line in text.split('\n') if line.strip()]
            return codes
        except Exception:
            return []

    def get_block(self, blk_id: str) -> Optional[BlockInfo]:
        return self._block_map.get(blk_id)

    def get_block_by_name(self, name: str) -> Optional[BlockInfo]:
        return self._name_map.get(name)

    def search_blocks(self, keyword: str) -> List[BlockInfo]:
        """按名称搜索板块"""
        kw = keyword.lower()
        return [b for b in self.blocks
                if kw in b.name.lower() or kw in b.blk_id.lower()]

    def search_stocks_across_blocks(self, keyword: str) -> dict[str, List[str]]:
        """在所有板块中搜索股票代码"""
        kw = keyword.lower()
        result = {}
        for block in self.blocks:
            matched = [c for c in block.stock_codes if kw in c]
            if matched:
                result[block.name] = matched[:20]  # limit display
        return result

    # ==== Write Operations ====

    def rename_block(self, old_id: str, new_name: str) -> bool:
        """重命名板块（更新 CFG + CLR）"""
        block = self._block_map.get(old_id)
        if not block or not new_name:
            return False

        old_name = block.name
        data = self.cfg_path.read_bytes()
        new_name_encoded = new_name.encode('gbk')

        for i in range(0, len(data), CFG_RECORD_SIZE):
            rec = data[i:i + CFG_RECORD_SIZE]
            if len(rec) < CFG_RECORD_SIZE:
                break
            id_raw = rec[CFG_ID_OFFSET:CFG_ID_OFFSET + 16]
            id_null = id_raw.find(b'\x00')
            if id_null < 0:
                continue
            blk_id = id_raw[:id_null].decode('gbk', errors='replace')
            if blk_id == old_id:
                new_data = bytearray(data)
                # Write name at offset 0 (within 48 bytes)
                name_padded = new_name_encoded + b'\x00' * (48 - len(new_name_encoded))
                new_data[i:i + 48] = name_padded[:48]
                self.cfg_path.write_bytes(bytes(new_data))
                block.name = new_name
                self._name_map = {b.name: b for b in self.blocks}
                # Also update CLR if old name existed
                self._update_clr_name(old_name, new_name)
                return True
        return False

    def _update_clr_name(self, old_name: str, new_name: str):
        """更新 CLR 文件中的板块名称"""
        if not self.clr_path.exists():
            return
        try:
            data = bytearray(self.clr_path.read_bytes())
            old_encoded = old_name.encode('gbk')
            new_encoded = new_name.encode('gbk')

            i = 0
            while i < len(data) - 64:
                name_bytes = data[i:i + 48]
                null_pos = name_bytes.find(b'\x00')
                if null_pos > 0 and name_bytes[:null_pos] == old_encoded:
                    new_padded = new_encoded + b'\x00' * (48 - len(new_encoded))
                    data[i:i + 48] = new_padded[:48]
                    self.clr_path.write_bytes(bytes(data))
                    return
                i += 0x40  # 64 byte records
        except Exception:
            pass

    def delete_block(self, blk_id: str) -> bool:
        """删除板块（移除CFG记录 + 删除 .blk/.dat 文件）"""
        block = self._block_map.get(blk_id)
        if not block:
            return False

        old_name = block.name

        # 删除 .blk 文件
        blk_path = self.blkdir / f'{blk_id}.blk'
        if blk_path.exists():
            blk_path.unlink()

        # 删除对应的 .dat 文件
        dat_path = self.blkdir / f'{blk_id}.dat'
        if dat_path.exists():
            dat_path.unlink()

        # 从 CFG 中移除记录（置空）
        data = bytearray(self.cfg_path.read_bytes())
        found = False
        for i in range(0, len(data), CFG_RECORD_SIZE):
            if i + CFG_RECORD_SIZE > len(data):
                break
            id_raw = data[i + CFG_ID_OFFSET:i + CFG_ID_OFFSET + 16]
            id_null = id_raw.find(b'\x00')
            if id_null < 0:
                continue
            if id_raw[:id_null].decode('gbk', errors='replace') == blk_id:
                for j in range(i, min(i + CFG_RECORD_SIZE, len(data))):
                    data[j] = 0
                found = True
                break

        if found:
            self.cfg_path.write_bytes(bytes(data))

        # 从 CLR 中移除
        self._remove_from_clr(old_name)

        # 从内存中移除
        self.blocks = [b for b in self.blocks if b.blk_id != blk_id]
        self._block_map.pop(blk_id, None)
        self._name_map = {b.name: b for b in self.blocks}

        return True

    def _remove_from_clr(self, name: str):
        """从 CLR 文件中移除板块颜色记录"""
        if not self.clr_path.exists():
            return
        try:
            data = bytearray(self.clr_path.read_bytes())
            name_encoded = name.encode('gbk')
            i = 0
            while i < len(data) - 64:
                name_bytes = data[i:i + 48]
                null_pos = name_bytes.find(b'\x00')
                if null_pos > 0 and name_bytes[:null_pos] == name_encoded:
                    for j in range(i, min(i + 0x40, len(data))):
                        data[j] = 0
                    self.clr_path.write_bytes(bytes(data))
                    return
                i += 0x40
        except Exception:
            pass

    def create_block(self, blk_id: str, name: str) -> Optional[BlockInfo]:
        """创建新板块"""
        if not blk_id or not name:
            return None
        if blk_id in self._block_map:
            return None

        # 创建空的 .blk 文件
        blk_path = self.blkdir / f'{blk_id}.blk'
        blk_path.write_text('', 'gbk')

        # 追加到 CFG
        data = bytearray(self.cfg_path.read_bytes())
        name_encoded = name.encode('gbk')
        id_encoded = blk_id.encode('gbk')

        rec = bytearray(CFG_RECORD_SIZE)
        # Name
        rec[:len(name_encoded)] = name_encoded
        # ID at offset 0x32
        rec[CFG_ID_OFFSET:CFG_ID_OFFSET + len(id_encoded)] = id_encoded

        data.extend(rec)
        self.cfg_path.write_bytes(bytes(data))

        info = BlockInfo(name=name, blk_id=blk_id, stock_codes=[])
        self.blocks.append(info)
        self._block_map[blk_id] = info
        self._name_map[name] = info
        return info

    def add_stocks(self, blk_id: str, codes: List[str]) -> int:
        """向板块添加股票"""
        block = self._block_map.get(blk_id)
        if not block:
            return 0

        # 去重
        existing = set(block.stock_codes)
        new_codes = [c.strip() for c in codes if c.strip() and c.strip() not in existing]
        if not new_codes:
            return 0

        block.stock_codes.extend(new_codes)
        self._write_blk(blk_id)

        block.stock_count = len(block.stock_codes)
        return len(new_codes)

    def remove_stocks(self, blk_id: str, codes: List[str]) -> int:
        """从板块移除股票"""
        block = self._block_map.get(blk_id)
        if not block:
            return 0

        remove_set = set(codes)
        before = len(block.stock_codes)
        block.stock_codes = [c for c in block.stock_codes if c not in remove_set]
        removed = before - len(block.stock_codes)

        if removed > 0:
            self._write_blk(blk_id)
            block.stock_count = len(block.stock_codes)

        return removed

    def merge_blocks(self, source_id: str, target_id: str, delete_source: bool = False) -> int:
        """合并板块：将源板块的股票合并到目标板块"""
        source = self._block_map.get(source_id)
        target = self._block_map.get(target_id)
        if not source or not target:
            return 0

        existing = set(target.stock_codes)
        to_add = [c for c in source.stock_codes if c not in existing]
        if not to_add:
            return 0

        target.stock_codes.extend(to_add)
        self._write_blk(target_id)
        target.stock_count = len(target.stock_codes)

        if delete_source:
            self.delete_block(source_id)

        return len(to_add)

    def _write_blk(self, blk_id: str):
        """将内存中的股票列表写回 .blk 文件"""
        block = self._block_map.get(blk_id)
        if not block:
            return
        content = '\n'.join(block.stock_codes)
        if content:
            content += '\n'
        (self.blkdir / f'{blk_id}.blk').write_text(content, 'gbk')

    def get_stats(self) -> dict:
        """获取统计数据"""
        total_blocks = len(self.blocks)
        total_stocks = sum(b.stock_count for b in self.blocks)
        empty_blocks = sum(1 for b in self.blocks if b.stock_count == 0)
        max_block = max(self.blocks, key=lambda b: b.stock_count) if self.blocks else None

        # 按市场统计
        market_dist = {}
        for b in self.blocks:
            for code in b.stock_codes:
                m = code[0]
                market_dist[m] = market_dist.get(m, 0) + 1

        return {
            'total_blocks': total_blocks,
            'total_stocks': total_stocks,
            'empty_blocks': empty_blocks,
            'max_block': max_block,
            'market_dist': market_dist,
        }

    def export_to_text(self, blk_id: str, filepath: str) -> int:
        """导出板块到文本文件（标准格式 SH600000）"""
        block = self._block_map.get(blk_id)
        if not block:
            return 0

        lines = []
        for code_7 in block.stock_codes:
            info = parse_7digit(code_7)
            if info.market and info.code_6:
                lines.append(f'{info.market}{info.code_6}')
            else:
                lines.append(code_7)

        content = '\n'.join(lines)
        Path(filepath).write_text(content, 'utf-8')
        return len(lines)

    def import_from_text(self, blk_id: str, filepath: str) -> int:
        """从文本文件导入股票（支持标准格式 SH600000 或 7位编码）"""
        block = self._block_map.get(blk_id)
        if not block:
            return 0

        content = Path(filepath).read_text('utf-8', errors='replace')
        codes_7 = []
        for line in content.split('\n'):
            line = line.strip()
            if not line:
                continue
            # Try to parse various formats
            code_7 = self._normalize_code(line)
            if code_7:
                codes_7.append(code_7)

        return self.add_stocks(blk_id, codes_7)

    def _normalize_code(self, code_str: str) -> Optional[str]:
        """标准化股票代码为7位格式"""
        code_str = code_str.strip().upper()

        # Already 7-digit
        if len(code_str) == 7 and code_str.isdigit():
            return code_str

        # SH600000 or SZ000001 format
        if len(code_str) >= 8 and code_str[:2] in ('SH', 'SZ', 'BJ'):
            market = code_str[:2]
            code_6 = code_str[2:]
            if len(code_6) == 6 and code_6.isdigit():
                prefix = {'SH': '1', 'SZ': '0', 'BJ': '4'}.get(market, '0')
                if code_6.startswith('3'):
                    prefix = '3'
                elif code_6.startswith('68'):
                    prefix = '1'
                elif code_6.startswith('8'):
                    prefix = '4'
                elif code_6.startswith('4'):
                    prefix = '4'
                return prefix + code_6

        # 6-digit code only
        if len(code_str) == 6 and code_str.isdigit():
            # Try to determine market prefix
            if code_str.startswith(('60', '68')):
                return '1' + code_str
            elif code_str.startswith(('30', '00', '001', '002')):
                prefix = '3' if code_str.startswith('30') else '0'
                return prefix + code_str
            elif code_str.startswith(('8', '4')):
                return '4' + code_str
            return '0' + code_str

        # With market prefix but shorter (e.g. 6000186 without prefix)
        if code_str.isdigit() and 5 <= len(code_str) <= 6:
            return self._normalize_code(code_str.zfill(6))

        return None


def format_market(code_7: str) -> str:
    """格式化7位编码为显示格式"""
    si = parse_7digit(code_7)
    if si.market and si.code_6:
        return f'{si.market}{si.code_6}'
    return code_7
