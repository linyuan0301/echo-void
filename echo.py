#!/usr/bin/env python3
"""echo-void — track things you sent that got no reply."""

import sqlite3
import sys
import os
import random
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, IntPrompt, Confirm
from rich.progress import Progress, BarColumn, TextColumn
from rich.text import Text
from rich import box

# ─── Config ──────────────────────────────────────────────────────────────────

DB_DIR = Path.home() / ".echo-void"
DB_PATH = DB_DIR / "data.db"

TYPES = ["memo", "doc", "feedback", "email", "pr", "other"]
STATUSES = ["waiting", "responded", "ignored", "partial"]

STATUS_COLORS = {
    "waiting": "yellow",
    "responded": "green",
    "ignored": "red",
    "partial": "blue",
}

VOID_QUOTES = [
    "回声：无。",
    "你的声音消失在宇宙中。",
    "发送成功，接收：未知。",
    "石头落水，无波纹。",
    "已读 0 人。",
    "对方正在输入… （二十年后）",
    "宇宙很大，但没人回你消息。",
    "也许他们在等你先说话。",
    "信息素：已扩散。回应素：缺失。",
    "世界回响空洞，仅余自己的声音。",
    "发出去的话，都变成了暗物质。",
    "错误代码 404：对方未找到你的消息。",
]

# ─── ASCII big digits for percentage display ──────────────────────────────────

BIG_DIGITS = {
    "0": ["█████", "█   █", "█   █", "█   █", "█████"],
    "1": ["  █  ", "  █  ", "  █  ", "  █  ", "  █  "],
    "2": ["█████", "    █", "█████", "█    ", "█████"],
    "3": ["█████", "    █", "█████", "    █", "█████"],
    "4": ["█   █", "█   █", "█████", "    █", "    █"],
    "5": ["█████", "█    ", "█████", "    █", "█████"],
    "6": ["█████", "█    ", "█████", "█   █", "█████"],
    "7": ["█████", "    █", "    █", "    █", "    █"],
    "8": ["█████", "█   █", "█████", "█   █", "█████"],
    "9": ["█████", "█   █", "█████", "    █", "█████"],
    "%": ["█    ", " █   ", "  █  ", "   █ ", "    █"],
    ".": ["     ", "     ", "     ", "     ", "  █  "],
}


def render_big_text(text: str) -> str:
    rows = ["", "", "", "", ""]
    for ch in text:
        glyph = BIG_DIGITS.get(ch, ["     "] * 5)
        for i in range(5):
            rows[i] += glyph[i] + "  "
    return "\n".join(rows)


# ─── Database ─────────────────────────────────────────────────────────────────

def get_conn() -> sqlite3.Connection:
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS echoes (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            title            TEXT NOT NULL,
            type             TEXT NOT NULL DEFAULT 'other',
            sent_to          TEXT NOT NULL DEFAULT '',
            sent_at          TEXT NOT NULL,
            content_summary  TEXT NOT NULL DEFAULT '',
            status           TEXT NOT NULL DEFAULT 'waiting',
            response_quality INTEGER NOT NULL DEFAULT 0,
            response_note    TEXT NOT NULL DEFAULT '',
            updated_at       TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def days_ago(iso: str) -> int:
    dt = datetime.fromisoformat(iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta = datetime.now(timezone.utc) - dt
    return delta.days


def relative_time(iso: str) -> str:
    d = days_ago(iso)
    if d == 0:
        return "今天"
    if d == 1:
        return "昨天"
    return f"{d} 天前"


def is_void(row: sqlite3.Row) -> bool:
    if row["status"] == "ignored":
        return True
    if row["status"] == "waiting" and days_ago(row["sent_at"]) > 7:
        return True
    return False


# ─── Commands ─────────────────────────────────────────────────────────────────

console = Console()


def cmd_add():
    console.print(Panel("[bold cyan]添加新记录[/bold cyan]", expand=False))

    title = Prompt.ask("[yellow]标题[/yellow]")

    type_list = " / ".join(f"[cyan]{i}[/cyan]. {t}" for i, t in enumerate(TYPES, 1))
    console.print(f"类型: {type_list}")
    type_idx = IntPrompt.ask("选择类型编号", default=6)
    type_idx = max(1, min(type_idx, len(TYPES)))
    record_type = TYPES[type_idx - 1]

    sent_to = Prompt.ask("[yellow]发给谁[/yellow]", default="")
    content_summary = Prompt.ask("[yellow]内容摘要[/yellow]", default="")
    sent_at_str = Prompt.ask("[yellow]发出时间（留空=现在）[/yellow]", default="")

    if sent_at_str.strip():
        try:
            sent_at = datetime.fromisoformat(sent_at_str).replace(tzinfo=timezone.utc).isoformat()
        except ValueError:
            console.print("[red]时间格式有误，使用当前时间。[/red]")
            sent_at = now_iso()
    else:
        sent_at = now_iso()

    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO echoes (title, type, sent_to, sent_at, content_summary, status, updated_at)
           VALUES (?, ?, ?, ?, ?, 'waiting', ?)""",
        (title, record_type, sent_to, sent_at, content_summary, now_iso()),
    )
    conn.commit()
    row_id = cur.lastrowid
    console.print(Panel(f"[green]已添加记录 #{row_id}：{title}[/green]", expand=False))


def cmd_list():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM echoes ORDER BY sent_at DESC").fetchall()
    if not rows:
        console.print("[dim]还没有记录。运行 [cyan]python echo.py add[/cyan] 添加第一条。[/dim]")
        return

    table = Table(
        title="echo-void 记录",
        box=box.ROUNDED,
        show_lines=True,
        header_style="bold magenta",
    )
    table.add_column("ID", style="dim", width=4)
    table.add_column("标题", min_width=16)
    table.add_column("类型", width=8)
    table.add_column("发给谁", width=12)
    table.add_column("发出", width=10)
    table.add_column("状态", width=10)
    table.add_column("质量", width=6)
    table.add_column("备注", min_width=14)

    for row in rows:
        color = STATUS_COLORS.get(row["status"], "white")
        void_mark = " 🕳" if is_void(row) else ""
        table.add_row(
            str(row["id"]),
            row["title"] + void_mark,
            row["type"],
            row["sent_to"] or "—",
            relative_time(row["sent_at"]),
            Text(row["status"], style=color),
            str(row["response_quality"]) if row["response_quality"] else "—",
            row["response_note"] or "—",
        )

    console.print(table)
    console.print(
        f"[dim]共 {len(rows)} 条  ·  "
        f"[yellow]等待中[/yellow] [red]已忽略[/red] [green]已回应[/green] [blue]部分回应[/blue][/dim]"
    )


def cmd_update(row_id: int):
    conn = get_conn()
    row = conn.execute("SELECT * FROM echoes WHERE id = ?", (row_id,)).fetchone()
    if not row:
        console.print(f"[red]找不到 ID={row_id} 的记录。[/red]")
        return

    console.print(Panel(f"[bold]更新记录 #{row_id}：{row['title']}[/bold]", expand=False))
    console.print(f"当前状态：[{STATUS_COLORS[row['status']]}]{row['status']}[/]  质量：{row['response_quality']}")

    status_list = " / ".join(f"[cyan]{i}[/cyan]. {s}" for i, s in enumerate(STATUSES, 1))
    console.print(f"新状态: {status_list}")
    cur_idx = STATUSES.index(row["status"]) + 1
    status_idx = IntPrompt.ask("选择状态编号", default=cur_idx)
    status_idx = max(1, min(status_idx, len(STATUSES)))
    new_status = STATUSES[status_idx - 1]

    new_quality = IntPrompt.ask("回应质量 (0=无回应, 1-5)", default=row["response_quality"])
    new_quality = max(0, min(new_quality, 5))

    new_note = Prompt.ask("回应备注", default=row["response_note"] or "")

    conn.execute(
        """UPDATE echoes SET status=?, response_quality=?, response_note=?, updated_at=?
           WHERE id=?""",
        (new_status, new_quality, new_note, now_iso(), row_id),
    )
    conn.commit()
    color = STATUS_COLORS[new_status]
    console.print(f"[green]已更新：[/green][{color}]{new_status}[/]  质量：{new_quality}")


def cmd_stats():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM echoes").fetchall()

    if not rows:
        console.print("[dim]还没有数据。[/dim]")
        return

    total = len(rows)
    void_rows = [r for r in rows if is_void(r)]
    void_count = len(void_rows)
    void_rate = void_count / total if total else 0
    pct_str = f"{void_rate * 100:.1f}%"

    # Big text percentage
    big = render_big_text(pct_str.replace("%", "%"))
    console.print()
    console.print(Panel(
        f"[bold red]{big}[/bold red]\n[dim]石沉大海率（waiting>7天 + ignored）/ 总数[/dim]",
        title="[bold red]石沉大海率[/bold red]",
        border_style="red",
    ))

    # Per-type void rate bar chart
    console.print()
    console.print("[bold magenta]按类型的石沉率[/bold magenta]")

    type_data: dict[str, dict] = {}
    for r in rows:
        t = r["type"]
        if t not in type_data:
            type_data[t] = {"total": 0, "void": 0}
        type_data[t]["total"] += 1
        if is_void(r):
            type_data[t]["void"] += 1

    with Progress(
        TextColumn("[cyan]{task.description:<12}[/cyan]"),
        BarColumn(bar_width=30),
        TextColumn("{task.percentage:>5.1f}%  ({task.completed}/{task.total})"),
        console=console,
        auto_refresh=False,
    ) as prog:
        for t, d in sorted(type_data.items()):
            task = prog.add_task(t, total=d["total"], completed=d["void"])
            prog.refresh()

    # Avg quality
    quality_rows = [r for r in rows if r["response_quality"] > 0]
    avg_q = sum(r["response_quality"] for r in quality_rows) / len(quality_rows) if quality_rows else 0.0
    console.print(f"\n[bold]平均回应质量：[/bold][cyan]{avg_q:.2f}[/cyan] / 5")

    # Longest wait
    waiting_rows = [r for r in rows if r["status"] == "waiting"]
    if waiting_rows:
        longest = max(waiting_rows, key=lambda r: days_ago(r["sent_at"]))
        console.print(
            f"[bold]最长等待：[/bold][yellow]{longest['title']}[/yellow]  "
            f"[red]已等 {days_ago(longest['sent_at'])} 天[/red]"
        )

    # This month vs last month void rate
    now = datetime.now(timezone.utc)
    this_month = (now.year, now.month)
    last_month_dt = datetime(now.year, now.month - 1 if now.month > 1 else 12, 1,
                             tzinfo=timezone.utc) if now.month > 1 else \
                   datetime(now.year - 1, 12, 1, tzinfo=timezone.utc)
    last_month = (last_month_dt.year, last_month_dt.month)

    def month_key(iso: str):
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (dt.year, dt.month)

    this_m = [r for r in rows if month_key(r["sent_at"]) == this_month]
    last_m = [r for r in rows if month_key(r["sent_at"]) == last_month]

    def rate_str(subset):
        if not subset:
            return "—"
        v = sum(1 for r in subset if is_void(r))
        return f"{v / len(subset) * 100:.1f}% ({v}/{len(subset)})"

    console.print(
        f"\n[bold]本月石沉率：[/bold]{rate_str(this_m)}  "
        f"[bold]上月：[/bold]{rate_str(last_m)}"
    )
    console.print()


def cmd_void():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM echoes ORDER BY sent_at ASC").fetchall()
    void_rows = [r for r in rows if is_void(r)]

    console.print()
    if not void_rows:
        console.print(Panel(
            "[green]太好了，没有石沉大海的消息！[/green]",
            title="🕳 虚空",
            border_style="green",
        ))
        return

    table = Table(
        title=f"🕳 石沉大海 — {len(void_rows)} 条",
        box=box.HEAVY,
        border_style="red",
        header_style="bold red",
        show_lines=True,
    )
    table.add_column("ID", style="dim", width=4)
    table.add_column("标题", min_width=18)
    table.add_column("类型", width=8)
    table.add_column("发给谁", width=14)
    table.add_column("发出", width=10)
    table.add_column("状态", width=10)
    table.add_column("等了多久", width=10)

    for row in void_rows:
        color = STATUS_COLORS.get(row["status"], "red")
        d = days_ago(row["sent_at"])
        table.add_row(
            str(row["id"]),
            Text(row["title"], style="bold red"),
            row["type"],
            row["sent_to"] or "—",
            relative_time(row["sent_at"]),
            Text(row["status"], style=color),
            Text(f"{d} 天", style="red" if d > 30 else "yellow"),
        )

    console.print(table)
    quote = random.choice(VOID_QUOTES)
    console.print()
    console.print(Panel(
        f"[dim italic]{quote}[/dim italic]",
        border_style="dim red",
        expand=False,
    ))
    console.print()


# ─── Entry point ──────────────────────────────────────────────────────────────

def usage():
    console.print(Panel(
        "[bold cyan]echo-void[/bold cyan] — 追踪发出去但没有回应的内容\n\n"
        "  [yellow]python echo.py add[/yellow]          交互式添加记录\n"
        "  [yellow]python echo.py list[/yellow]         列出所有记录\n"
        "  [yellow]python echo.py update <id>[/yellow]  更新某条记录\n"
        "  [yellow]python echo.py stats[/yellow]        统计与可视化\n"
        "  [yellow]python echo.py void[/yellow]         查看石沉大海的记录",
        title="使用说明",
        border_style="cyan",
    ))


def main():
    args = sys.argv[1:]
    if not args:
        usage()
        return

    cmd = args[0]

    if cmd == "add":
        cmd_add()
    elif cmd == "list":
        cmd_list()
    elif cmd == "update":
        if len(args) < 2:
            console.print("[red]用法：python echo.py update <id>[/red]")
            sys.exit(1)
        try:
            cmd_update(int(args[1]))
        except ValueError:
            console.print("[red]ID 必须是整数。[/red]")
            sys.exit(1)
    elif cmd == "stats":
        cmd_stats()
    elif cmd == "void":
        cmd_void()
    else:
        console.print(f"[red]未知命令：{cmd}[/red]")
        usage()
        sys.exit(1)


if __name__ == "__main__":
    main()
