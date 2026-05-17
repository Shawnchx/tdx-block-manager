"""
通达信板块管理器 - TUI 界面
基于 Textual 框架的终端用户界面
"""

import os
import sys
from pathlib import Path
from typing import List, Optional, Set

from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (
    Button, DataTable, Footer, Header, Input, Label,
    ListItem, ListView, Static, Tree,
)
from textual.widgets.tree import TreeNode

sys.path.insert(0, str(Path(__file__).parent))
from tdx_block import TdxBlockManager, BlockInfo, parse_7digit, format_market

BLKDIR = Path(__file__).parent


class ConfirmDialog(ModalScreen[bool]):
    def __init__(self, title: str, message: str):
        super().__init__()
        self.dlg_title = title
        self.dlg_message = message

    def compose(self) -> ComposeResult:
        yield Static("", id="spacer_top")
        yield Vertical(
            Static(self.dlg_title, id="dialog_title"),
            Static(self.dlg_message, id="dialog_message"),
            Horizontal(
                Button("确认", variant="error", id="confirm_yes"),
                Button("取消", variant="primary", id="confirm_no"),
                id="dialog_buttons",
            ),
            id="dialog",
        )
        yield Static("", id="spacer_bottom")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "confirm_yes")


class InputDialog(ModalScreen[Optional[str]]):
    def __init__(self, title: str, prompt: str, default: str = ""):
        super().__init__()
        self.dlg_title = title
        self.dlg_prompt = prompt
        self.dlg_default = default

    def compose(self) -> ComposeResult:
        yield Static("", id="spacer_top")
        yield Vertical(
            Static(self.dlg_title, id="dialog_title"),
            Static(self.dlg_prompt, id="dialog_prompt"),
            Input(value=self.dlg_default, id="dialog_input"),
            Horizontal(
                Button("确认", variant="primary", id="input_ok"),
                Button("取消", variant="default", id="input_cancel"),
                id="dialog_buttons",
            ),
            id="dialog",
        )
        yield Static("", id="spacer_bottom")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "input_ok":
            val = self.query_one("#dialog_input", Input).value.strip()
            self.dismiss(val if val else None)
        else:
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        val = self.query_one("#dialog_input", Input).value.strip()
        self.dismiss(val if val else None)


class StockTable(DataTable):
    def on_mount(self) -> None:
        self.add_columns("7位编码", "市场", "标准代码")


class BlockDetail(Vertical):
    def __init__(self):
        super().__init__(id="block_detail")
        self._header = Static("选择一个板块查看详情", id="detail_header")
        self._status = Static("", id="detail_status")
        self._total = Static("", id="total_label")
        self._table = StockTable()

    def compose(self) -> ComposeResult:
        yield self._header
        yield self._status
        yield self._total
        yield self._table

    def show_block(self, block: BlockInfo):
        self._header.update(f"{block.name}  ({block.blk_id}.blk)")
        cinfo = f" 颜色: {block.color}" if block.color else ""
        self._status.update(f"股票: {block.stock_count} 只{cinfo}")
        self._total.update(f"共 {len(block.stock_codes)} 只股票" if block.stock_codes else "（空板块）")

        table = self._table
        table.clear()
        codes = block.stock_codes[:500]

        if codes:
            grouped = {'SH': [], 'SZ': [], 'BJ': [], '其他': []}
            for c in codes:
                info = parse_7digit(c)
                g = 'SH' if info.market == 'SH' else ('BJ' if info.market == 'BJ' else 'SZ')
                if not info.market or info.market.startswith('?'):
                    g = '其他'
                grouped[g].append((c, info))

            for market in ['SH', 'SZ', 'BJ', '其他']:
                items = grouped[market]
                if not items:
                    continue
                table.add_row(f"── {market} ({len(items)}只) ──", "", "")
                for c, info in items:
                    c6 = info.code_6 if info.code_6 else c[-6:]
                    fmt = format_market(c)
                    table.add_row(c, info.market or '?', fmt)
        else:
            table.add_row("（空）", "", "")


class BlockTreeWidget(Tree):
    def __init__(self):
        super().__init__("板块列表", id="block_tree")
        self.show_root = False
        self.block_nodes: dict[str, TreeNode] = {}


class BlocknewTUI(App):
    TITLE = "通达信板块管理器"

    CSS = """
    Screen { layout: vertical; }

    #main_container { height: 1fr; }

    #left_panel { width: 40%; min-width: 30; border-right: solid $primary; }
    #right_panel { width: 60%; }

    #tree_scroll { height: 1fr; }
    #block_tree { height: auto; }

    #block_detail { height: 1fr; padding: 0 1; }
    #detail_header { text-style: bold; padding: 1 0; }
    #detail_status { color: $text-muted; padding: 0 0 1 0; }
    #total_label { color: $accent; padding: 0 0 1 0; }
    StockTable { height: 1fr; }

    #stats_bar {
        width: 100%; content-align: center middle;
        color: $text-muted; height: 1;
    }

    ConfirmDialog, InputDialog { align: center middle; }
    #dialog {
        width: 50; height: auto; padding: 2;
        background: $surface; border: thick $primary;
    }
    #dialog_title { text-style: bold; padding: 0 0 1 0; }
    #dialog_message, #dialog_prompt { padding: 0 0 1 0; }
    #dialog_input { margin: 0 0 1 0; }
    #dialog_buttons { align: center middle; height: 3; }
    #dialog_buttons Button { margin: 0 1; }
    #dialog_hint { color: $text-muted; padding: 0 0 1 0; }
    #select_list { height: 16; border: solid $primary; margin: 1 0; }
    #spacer_top { height: 1fr; }
    #spacer_bottom { height: 1fr; }

    """

    BINDINGS = [
        Binding("q", "quit", "退出", priority=True),
        Binding("f5", "refresh", "刷新"),
        Binding("f2", "rename_block", "重命名"),
        Binding("f3", "merge_blocks", "合并"),
        Binding("f4", "delete_block", "删除（单个）"),
        Binding("space", "toggle_select", "✓ 选中/取消", priority=True),
        Binding("d", "batch_delete", "批量删除"),
        Binding("f6", "export_block", "导出"),
        Binding("f7", "import_block", "导入"),
        Binding("f8", "create_block", "新建"),
        Binding("slash", "focus_search", "搜索"),
        Binding("c", "copy_stocks", "复制股票"),
        Binding("m", "move_stocks", "移动股票"),
        Binding("s", "show_stats", "统计"),
        Binding("escape", "focus_tree", "聚焦"),
    ]

    def __init__(self):
        super().__init__()
        self.manager = TdxBlockManager(str(BLKDIR))
        self.blocks: List[BlockInfo] = []
        self.selected_block: Optional[BlockInfo] = None
        self.selected_blocks: Set[str] = set()

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Horizontal(
            Vertical(
                Input(placeholder="筛选板块... (按 / 键)", id="search_input"),
                VerticalScroll(BlockTreeWidget(), id="tree_scroll"),
                id="left_panel",
            ),
            BlockDetail(),
            id="main_container",
        )
        yield Static("", id="stats_bar")
        yield Footer()

    def on_mount(self) -> None:
        self.load_blocks()
        self._build_tree()

    def load_blocks(self):
        self.blocks = self.manager.load_all()
        self._update_stats()

    def _update_stats(self):
        sel = len(self.selected_blocks)
        stats = self.manager.get_stats()
        sel_info = f" | 已选 {sel} 个" if sel else ""
        self.query_one("#stats_bar", Static).update(
            f"板块: {stats['total_blocks']} | 股票: {stats['total_stocks']} | "
            f"空板块: {stats['empty_blocks']}{sel_info}"
        )

    # ── 复选框前缀 ──────────────────────────────────

    def _node_label(self, block: BlockInfo) -> str:
        """生成带复选框的节点标签"""
        cb = "[✓]" if block.blk_id in self.selected_blocks else "[ ]"
        cnt = f" ({block.stock_count})" if block.stock_count > 0 else " (空)"
        return f"{cb} {block.name}{cnt}"

    def _toggle_node_check(self, node: TreeNode, block: BlockInfo):
        """切换节点复选框状态"""
        blk_id = block.blk_id
        if blk_id in self.selected_blocks:
            self.selected_blocks.discard(blk_id)
        else:
            self.selected_blocks.add(blk_id)
        node.label = self._node_label(block)
        self._update_stats()

    def _update_checked_nodes(self):
        """刷新所有节点的复选框状态"""
        tree = self.query_one("#block_tree", BlockTreeWidget)
        for blk_id, node in tree.block_nodes.items():
            if node.data:
                node.label = self._node_label(node.data)

    # ── 构建树 ──────────────────────────────────────

    def _build_tree(self, filter_text: str = ""):
        tree = self.query_one("#block_tree", BlockTreeWidget)
        tree.root.remove_children()
        tree.block_nodes = {}

        filtered = self.blocks
        if filter_text:
            kw = filter_text.lower()
            filtered = [b for b in self.blocks
                       if kw in b.name.lower() or kw in b.blk_id.lower()]

        groups: dict[str, list] = {}
        for block in filtered:
            if block.blk_id in ('0+', '0-', '1+', '1-', '2+', '3+', '4+', '5+', '6+', '7+', '8+', '9+'):
                g = '⚡ 自选板块'
            elif block.blk_id == 'SBZT':
                g = '⚙ 系统-首板'
            elif block.blk_id in ('LB2', 'LB3', 'LB4', 'WLB', 'LBYS'):
                g = '⚙ 系统-连板'
            elif block.blk_id.startswith('ETF'):
                g = '📈 ETF'
            elif block.blk_id == 'FBB':
                g = '⚙ 系统-封板'
            elif block.blk_id in ('QLWY', 'JLZT', 'YLYY', 'FLZT', 'KLYH', 'ZLHY', 'JYJH'):
                g = '⚙ 系统-情绪'
            elif block.name.startswith('【'):
                g = '📁 分类'
            elif block.blk_id == 'CCG':
                g = '💼 持仓'
            elif block.name in ('MA36',):
                g = '📐 技术'
            elif block.stock_count >= 100:
                g = '📦 大板块(≥100)'
            elif block.stock_count == 0:
                g = '📪 空板块'
            else:
                g = '📋 普通'
            groups.setdefault(g, []).append(block)

        group_order = [
            '⚡ 自选板块', '💼 持仓', '⚙ 系统-首板', '⚙ 系统-连板',
            '⚙ 系统-封板', '⚙ 系统-情绪', '📈 ETF',
            '📁 分类', '📐 技术', '📦 大板块(≥100)', '📋 普通', '📪 空板块'
        ]
        sorted_groups = sorted(groups.items(),
            key=lambda x: group_order.index(x[0]) if x[0] in group_order else 99)

        for g_name, g_blocks in sorted_groups:
            g_node = tree.root.add(g_name, expand=g_name in ('⚡ 自选板块',))
            s_blocks = sorted(g_blocks, key=lambda b: (
                0 if b.blk_id in ('0+', '0-', '1+') else 1,
                -b.stock_count if b.stock_count > 0 else 999999,
                b.name
            ))
            for block in s_blocks:
                node = g_node.add(self._node_label(block), data=block)
                tree.block_nodes[block.blk_id] = node

    # ── 事件处理 ────────────────────────────────────

    @on(Tree.NodeSelected, "#block_tree")
    def handle_tree_selected(self, event: Tree.NodeSelected):
        block = event.node.data
        if block is None:
            return
        self.selected_block = block
        self.query_one(BlockDetail).show_block(block)

    @on(Input.Changed, "#search_input")
    def on_search_changed(self, event: Input.Changed):
        self._build_tree(event.value)

    # ── 动作 ────────────────────────────────────────

    def action_focus_search(self):
        try:
            self.query_one("#search_input", Input).focus()
        except:
            pass

    def action_focus_tree(self):
        try:
            self.query_one("#block_tree", BlockTreeWidget).focus()
        except:
            pass

    def action_refresh(self):
        self.selected_blocks.clear()
        self.load_blocks()
        self._build_tree()
        self.query_one("#search_input", Input).value = ""

    def action_toggle_select(self):
        """空格键：切换当前节点复选框"""
        # 如果搜索框有焦点，不拦截空格输入
        try:
            if self.query_one("#search_input", Input).has_focus:
                return
        except:
            pass

        tree = self.query_one("#block_tree", BlockTreeWidget)
        node = tree.cursor_node
        if node is None:
            # 没有高亮节点时，尝试选中第一个有效节点
            for child in tree.root.children:
                if child.data:
                    node = child
                    break
        if node is None or node.data is None:
            # 尝试遍历找到第一个有 data 的子节点
            for group_node in tree.root.children:
                for child in group_node.children:
                    if child.data:
                        node = child
                        break
                if node and node.data:
                    break
        if node is None or node.data is None:
            return
        self._toggle_node_check(node, node.data)

    # ── 单个删除 ────────────────────────────────────

    @work
    async def action_delete_block(self):
        if self.selected_blocks:
            await self.action_batch_delete()
            return
        if not self.selected_block:
            self._notify("请先选择一个板块，或用空格多选后按 D 批量删除")
            return
        b = self.selected_block
        confirm = await self.push_screen_wait(
            ConfirmDialog("确认删除",
                f"确定要删除「{b.name}」({b.blk_id}.blk) 吗？\n"
                f"包含 {b.stock_count} 只股票，此操作不可撤销！")
        )
        if confirm:
            self.manager.delete_block(b.blk_id)
            self._notify(f"已删除: {b.name}")
            self.load_blocks()
            self._build_tree()
            self.selected_block = None

    # ── 批量删除 ────────────────────────────────────

    @work
    async def action_batch_delete(self):
        if not self.selected_blocks:
            self._notify("未选中任何板块，用空格勾选后再按 D")
            return

        blocks_to_delete = []
        for bid in sorted(self.selected_blocks):
            b = self.manager.get_block(bid)
            if b:
                blocks_to_delete.append(b)

        if not blocks_to_delete:
            return

        total_stocks = sum(b.stock_count for b in blocks_to_delete)
        name_list = "\n".join(f"  • {b.name} ({b.stock_count}只)" for b in blocks_to_delete[:15])
        if len(blocks_to_delete) > 15:
            name_list += f"\n  ...及其他 {len(blocks_to_delete)-15} 个"

        confirm = await self.push_screen_wait(
            ConfirmDialog("⚠ 批量删除",
                f"确定要删除以下 {len(blocks_to_delete)} 个板块吗？\n"
                f"{name_list}\n"
                f"共 {total_stocks} 只股票，此操作不可撤销！")
        )
        if not confirm:
            return

        deleted = 0
        for b in blocks_to_delete:
            self.manager.delete_block(b.blk_id)
            deleted += 1

        self.selected_blocks.clear()
        self._notify(f"已批量删除 {deleted} 个板块（{total_stocks} 只股票）")
        self.load_blocks()
        self._build_tree()
        self.selected_block = None

    # ── 其他操作 ────────────────────────────────────

    @work
    async def action_rename_block(self):
        if not self.selected_block:
            self._notify("请先选择一个板块")
            return
        result = await self.push_screen_wait(
            InputDialog("重命名板块",
                       f"输入新名称 (当前: {self.selected_block.name})",
                       default=self.selected_block.name)
        )
        if result and result != self.selected_block.name:
            if self.manager.rename_block(self.selected_block.blk_id, result):
                self._notify(f"已重命名为: {result}")
                self.load_blocks()
                self._build_tree()
                b = self.manager.get_block(self.selected_block.blk_id)
                if b:
                    self.selected_block = b
                    self.query_one(BlockDetail).show_block(b)
            else:
                self._notify("重命名失败", severity="error")

    @work
    async def action_merge_blocks(self):
        if not self.selected_block:
            self._notify("请先选择源板块")
            return
        source = self.selected_block
        result = await self.push_screen_wait(
            InputDialog("合并板块",
                       f"将「{source.name}」合并到目标板块\n输入目标板块名称:",
                       default="")
        )
        if result:
            target = self.manager.get_block_by_name(result)
            if not target:
                self._notify(f"未找到板块: {result}", severity="error")
                return
            count = self.manager.merge_blocks(source.blk_id, target.blk_id)
            self._notify(f"已合并 {count} 只股票到「{target.name}」")
            self.load_blocks()
            self._build_tree()

    @work
    async def action_create_block(self):
        result = await self.push_screen_wait(
            InputDialog("新建板块", "输入板块名称:", default="")
        )
        if not result:
            return
        name = result
        blk_id = ''.join(c for c in name if c.isalnum() or c in '+-_')[:16]
        if not blk_id:
            blk_id = f"BLOCK{len(self.blocks)}"
        base_id = blk_id
        counter = 1
        while blk_id in self.manager._block_map:
            blk_id = f"{base_id}{counter}"
            counter += 1

        block = self.manager.create_block(blk_id, name)
        if block:
            self._notify(f"已创建: {name} ({blk_id}.blk)")
            self.load_blocks()
            self._build_tree()
        else:
            self._notify("创建失败", severity="error")

    @work
    async def action_export_block(self):
        if not self.selected_block:
            self._notify("请先选择一个板块")
            return
        b = self.selected_block
        default_path = str(Path.home() / f"{b.blk_id}.txt")
        result = await self.push_screen_wait(
            InputDialog("导出板块", "输入导出路径:", default=default_path)
        )
        if result:
            count = self.manager.export_to_text(b.blk_id, result)
            self._notify(f"已导出 {count} 只股票到 {result}")

    @work
    async def action_import_block(self):
        if not self.selected_block:
            self._notify("请先选择一个板块")
            return
        b = self.selected_block
        result = await self.push_screen_wait(
            InputDialog("导入股票", "输入文本文件路径:", default="")
        )
        if result and Path(result).exists():
            count = self.manager.import_from_text(b.blk_id, result)
            self._notify(f"已导入 {count} 只股票到「{b.name}」")
            self.load_blocks()
            self._build_tree()
            self.query_one(BlockDetail).show_block(b)

    @work
    async def action_copy_stocks(self):
        if not self.selected_block:
            self._notify("请先选择一个板块")
            return
        source = self.selected_block
        if not source.stock_codes:
            self._notify("源板块为空")
            return
        result = await self.push_screen_wait(
            InputDialog("复制股票",
                       f"将「{source.name}」的 {source.stock_count} 只股票复制到:\n输入目标板块名称:",
                       default="")
        )
        if result:
            target = self.manager.get_block_by_name(result)
            if not target:
                self._notify(f"未找到: {result}", severity="error")
                return
            count = self.manager.add_stocks(target.blk_id, source.stock_codes)
            self._notify(f"已复制 {count} 只股票到「{target.name}」")
            self.load_blocks()
            self._build_tree()

    @work
    async def action_move_stocks(self):
        if not self.selected_block:
            self._notify("请先选择一个板块")
            return
        source = self.selected_block
        if not source.stock_codes:
            self._notify("源板块为空")
            return
        result = await self.push_screen_wait(
            InputDialog("移动股票",
                       f"将「{source.name}」的 {source.stock_count} 只股票移动到:\n输入目标板块名称:",
                       default="")
        )
        if result:
            target = self.manager.get_block_by_name(result)
            if not target:
                self._notify(f"未找到: {result}", severity="error")
                return
            add_count = self.manager.add_stocks(target.blk_id, source.stock_codes)
            rem_count = self.manager.remove_stocks(source.blk_id, source.stock_codes)
            self._notify(f"已移动 {add_count} 只股票到「{target.name}」")
            self.load_blocks()
            self._build_tree()

    def action_show_stats(self):
        stats = self.manager.get_stats()
        lines = [
            "板块统计",
            "━━━━━━━━━━━━━━",
            f"总板块数: {stats['total_blocks']}",
            f"总股票数: {stats['total_stocks']}",
            f"空板块数: {stats['empty_blocks']}",
        ]
        if stats['max_block']:
            mb = stats['max_block']
            lines.append(f"最大板块: {mb.name} ({mb.stock_count}只)")
        if self.selected_blocks:
            lines.append(f"")
            lines.append(f"已选中: {len(self.selected_blocks)} 个板块")
        lines.append("")
        lines.append("市场分布:")
        from tdx_block import MARKET_NAME
        for prefix, count in sorted(stats['market_dist'].items()):
            name = MARKET_NAME.get(prefix, f'其他({prefix})')
            lines.append(f"  {name}: {count}")
        self._notify("\n".join(lines), title="板块统计")

    def _notify(self, message: str, severity: str = "information", title: str = ""):
        try:
            self.notify(message, severity=severity, title=title, timeout=5)
        except Exception:
            pass


def main():
    """启动 TUI
    用法: python blocknew_tui.py [通达信blocknew目录路径]
    如果不传路径，默认使用当前目录
    """
    import argparse
    parser = argparse.ArgumentParser(
        description="通达信板块管理器 TUI",
        epilog='示例: python blocknew_tui.py D:/通达信/T0002/blocknew'
    )
    parser.add_argument("path", nargs="?", default=".",
                       help="通达信 T0002/blocknew 目录路径")
    args = parser.parse_args()

    global BLKDIR
    BLKDIR = Path(args.path).resolve()
    if not BLKDIR.exists():
        print(f"错误: 目录不存在 {BLKDIR}")
        sys.exit(1)
    if not (BLKDIR / "blocknew.cfg").exists():
        print(f"错误: 目录中未找到 blocknew.cfg 文件，请确认是通达信 T0002/blocknew 目录")
        sys.exit(1)

    os.chdir(str(BLKDIR))
    app = BlocknewTUI()
    app.run()


if __name__ == "__main__":
    main()
