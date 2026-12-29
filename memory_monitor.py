"""Memory Monitor - a GUI tool for watching RAM and virtual memory usage per app.

Requires: Python 3.8+, psutil  (pip install psutil)
Run:      python memory_monitor.py
"""

import ctypes
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from collections import deque
from tkinter import ttk

import psutil

IS_WINDOWS = sys.platform == "win32"

# ---------------------------------------------------------------- helpers


def fmt_bytes(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return f"{n:,.0f} {unit}" if unit in ("B", "KB") else f"{n:,.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def usage_bar(frac, width=20):
    """Text bar for a 0..1 fraction, e.g. '██████▌'."""
    eighths = round(max(0.0, min(frac, 1.0)) * width * 8)
    full, rem = divmod(eighths, 8)
    return "█" * full + ("", "▏", "▎", "▍", "▌", "▋", "▊", "▉")[rem]


class PERFORMANCE_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("CommitTotal", ctypes.c_size_t),
        ("CommitLimit", ctypes.c_size_t),
        ("CommitPeak", ctypes.c_size_t),
        ("PhysicalTotal", ctypes.c_size_t),
        ("PhysicalAvailable", ctypes.c_size_t),
        ("SystemCache", ctypes.c_size_t),
        ("KernelTotal", ctypes.c_size_t),
        ("KernelPaged", ctypes.c_size_t),
        ("KernelNonpaged", ctypes.c_size_t),
        ("PageSize", ctypes.c_size_t),
        ("HandleCount", ctypes.c_ulong),
        ("ProcessCount", ctypes.c_ulong),
        ("ThreadCount", ctypes.c_ulong),
    ]


def commit_info():
    """Return (commit_used, commit_limit, commit_peak, system_cache) in bytes."""
    if IS_WINDOWS:
        pi = PERFORMANCE_INFORMATION()
        pi.cb = ctypes.sizeof(pi)
        if ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(pi), pi.cb):
            ps = pi.PageSize
            return (pi.CommitTotal * ps, pi.CommitLimit * ps,
                    pi.CommitPeak * ps, pi.SystemCache * ps)
    vm, sw = psutil.virtual_memory(), psutil.swap_memory()
    return vm.used + sw.used, vm.total + sw.total, 0, getattr(vm, "cached", 0)


def collect():
    """Gather one snapshot of system + per-process memory info."""
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    c_used, c_limit, c_peak, cache = commit_info()
    procs = []
    for p in psutil.process_iter(["pid", "name", "memory_info", "exe"]):
        mi = p.info.get("memory_info")
        if mi is None:
            continue
        name = p.info.get("name") or f"pid {p.info['pid']}"
        procs.append({
            "pid": p.info["pid"],
            "name": name,
            "exe": p.info.get("exe") or "",
            "rss": mi.rss,
            "commit": getattr(mi, "private", mi.vms),
        })
    return {
        "time": time.time(),
        "ram_total": vm.total, "ram_used": vm.used, "ram_avail": vm.available,
        "ram_pct": vm.percent,
        "swap_total": sw.total, "swap_used": sw.used, "swap_pct": sw.percent,
        "commit_used": c_used, "commit_limit": c_limit, "commit_peak": c_peak,
        "cache": cache,
        "procs": procs,
    }


# ---------------------------------------------------------------- theme

BG = "#16181d"
PANEL = "#1f2229"
PANEL2 = "#272b34"
FG = "#e6e8ec"
MUTED = "#8a909c"
ACCENT = "#4f9cf9"
ACCENT2 = "#b07cf7"
WARN = "#f5a524"
DANGER = "#f2555a"
OK = "#3ecf8e"


def level_color(pct):
    return DANGER if pct >= 90 else WARN if pct >= 75 else OK


# ---------------------------------------------------------------- widgets


class StatCard(tk.Frame):
    """A titled card with a big value, a usage bar and a detail line."""

    def __init__(self, master, title):
        super().__init__(master, bg=PANEL, padx=14, pady=10)
        tk.Label(self, text=title.upper(), bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.value = tk.Label(self, text="--", bg=PANEL, fg=FG,
                              font=("Segoe UI Semibold", 18))
        self.value.pack(anchor="w")
        self.bar = tk.Canvas(self, height=8, bg=PANEL2, highlightthickness=0)
        self.bar.pack(fill="x", pady=(4, 6))
        self.detail = tk.Label(self, text="", bg=PANEL, fg=MUTED,
                               font=("Segoe UI", 9), justify="left")
        self.detail.pack(anchor="w")

    def update_card(self, pct, value, detail):
        self.value.config(text=value, fg=level_color(pct))
        self.detail.config(text=detail)
        self.bar.delete("all")
        w = max(self.bar.winfo_width(), 1)
        self.bar.create_rectangle(0, 0, w * min(pct, 100) / 100, 8,
                                  fill=level_color(pct), width=0)


class HistoryGraph(tk.Canvas):
    """Simple line graph of RAM % and commit % over time."""

    def __init__(self, master, points=120):
        super().__init__(master, height=110, bg=PANEL, highlightthickness=0)
        self.ram = deque(maxlen=points)
        self.commit = deque(maxlen=points)
        self.points = points
        self.bind("<Configure>", lambda e: self.redraw())

    def add(self, ram_pct, commit_pct):
        self.ram.append(ram_pct)
        self.commit.append(commit_pct)
        self.redraw()

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        pad_l, pad_t, pad_b = 34, 22, 8
        gh = h - pad_t - pad_b
        for pct in (0, 50, 100):
            y = pad_t + gh * (1 - pct / 100)
            self.create_line(pad_l, y, w - 8, y, fill=PANEL2)
            self.create_text(pad_l - 6, y, text=f"{pct}%", fill=MUTED,
                             anchor="e", font=("Segoe UI", 7))
        self.create_text(pad_l, 10, anchor="w", fill=ACCENT,
                         text="● Physical RAM", font=("Segoe UI", 8, "bold"))
        self.create_text(pad_l + 110, 10, anchor="w", fill=ACCENT2,
                         text="● Commit (virtual)", font=("Segoe UI", 8, "bold"))
        step = (w - 8 - pad_l) / max(self.points - 1, 1)
        for data, color in ((self.commit, ACCENT2), (self.ram, ACCENT)):
            if len(data) < 2:
                continue
            offset = self.points - len(data)
            coords = []
            for i, v in enumerate(data):
                coords += [pad_l + (offset + i) * step, pad_t + gh * (1 - v / 100)]
            self.create_line(*coords, fill=color, width=2, smooth=True)


class ProcessTable(tk.Frame):
    """Sortable Treeview that updates in place (keeps selection/scroll)."""

    def __init__(self, master, columns, default_sort):
        super().__init__(master, bg=BG)
        self.columns = columns  # list of (key, heading, width, anchor)
        self.sort_key, self.sort_desc = default_sort, True
        self.value_key = default_sort  # the "bar" column sorts by this
        keys = [c[0] for c in columns]
        self.tree = ttk.Treeview(self, columns=keys, show="headings",
                                 selectmode="extended")
        for key, heading, width, anchor in columns:
            self.tree.heading(key, text=heading,
                              command=lambda k=key: self.set_sort(k))
            self.tree.column(key, width=width, anchor=anchor,
                             stretch=(key == "name"))
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.tag_configure("high", foreground=DANGER)
        self.tree.tag_configure("mid", foreground=WARN)
        self.tree.tag_configure("odd", background="#1b1e24")
        self.rows = {}
        self.on_sort_change = None
        self._update_headings()

    def set_grouped(self, grouped):
        """Show the Processes count when grouped, the PID otherwise."""
        hide = "pid" if grouped else "count"
        cols = tuple(c[0] for c in self.columns if c[0] != hide)
        if tuple(self.tree["displaycolumns"]) != cols:
            self.tree["displaycolumns"] = cols
            if self.sort_key == hide:
                self.sort_key, self.sort_desc = self.value_key, True
                self._update_headings()

    def set_sort(self, key):
        if key == "bar":
            key = self.value_key
        if key == self.sort_key:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_key, self.sort_desc = key, key not in ("name",)
        self._update_headings()
        if self.on_sort_change:
            self.on_sort_change()

    def _update_headings(self):
        for key, heading, *_ in self.columns:
            arrow = (" ▼" if self.sort_desc else " ▲") if key == self.sort_key else ""
            self.tree.heading(key, text=heading + arrow)

    def populate(self, rows, formatter, level_key):
        """rows: dict iid -> row dict. formatter(row) -> tuple of display values."""
        self.rows = rows
        key = self.sort_key
        ordered = sorted(
            rows.items(),
            key=lambda kv: (kv[1][key].lower() if isinstance(kv[1][key], str)
                            else kv[1][key]),
            reverse=self.sort_desc)
        existing = set(self.tree.get_children())
        wanted = set()
        for idx, (iid, row) in enumerate(ordered):
            wanted.add(iid)
            pct = row.get(level_key, 0)
            tags = ["high"] if pct >= 10 else ["mid"] if pct >= 3 else []
            if idx % 2:
                tags.append("odd")
            vals = formatter(row)
            if iid in existing:
                self.tree.item(iid, values=vals, tags=tags)
                if self.tree.index(iid) != idx:
                    self.tree.move(iid, "", idx)
            else:
                self.tree.insert("", idx, iid=iid, values=vals, tags=tags)
        stale = existing - wanted
        if stale:
            self.tree.delete(*stale)


# ---------------------------------------------------------------- app


class MemoryMonitor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Memory Monitor")
        self.geometry("1180x780")
        self.minsize(860, 560)
        self.configure(bg=BG)
        self._style()

        self.interval = tk.DoubleVar(value=2.0)
        self.group = tk.BooleanVar(value=True)
        self.paused = False
        self.filter_text = tk.StringVar()
        self.min_mb = tk.IntVar(value=200)
        self.snapshot = None
        self.q = queue.Queue()

        self._build()
        for var in (self.filter_text, self.group, self.min_mb):
            var.trace_add("write", lambda *a: self.render())
        self.after(50, self._poll_queue)
        self._schedule_collect(0)

    # ---------- styling
    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, fieldbackground=PANEL,
                    bordercolor=PANEL2, font=("Segoe UI", 9))
        s.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=FG, rowheight=24, borderwidth=0)
        s.map("Treeview", background=[("selected", "#2d4a70")],
              foreground=[("selected", "#ffffff")])
        s.configure("Treeview.Heading", background=PANEL2, foreground=FG,
                    relief="flat", font=("Segoe UI", 9, "bold"), padding=5)
        s.map("Treeview.Heading", background=[("active", "#323744")])
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", background=PANEL, foreground=MUTED,
                    padding=(16, 7), font=("Segoe UI", 10, "bold"))
        s.map("TNotebook.Tab", background=[("selected", PANEL2)],
              foreground=[("selected", FG)])
        s.configure("TCheckbutton", background=BG, foreground=FG)
        s.map("TCheckbutton", background=[("active", BG)])
        s.configure("TEntry", fieldbackground=PANEL, foreground=FG,
                    insertcolor=FG)
        s.configure("TSpinbox", fieldbackground=PANEL, foreground=FG,
                    arrowcolor=FG, background=PANEL2)
        s.configure("TButton", background=PANEL2, foreground=FG,
                    borderwidth=0, padding=(12, 5))
        s.map("TButton", background=[("active", "#323744")])
        s.configure("Vertical.TScrollbar", background=PANEL2, troughcolor=PANEL,
                    arrowcolor=MUTED, borderwidth=0)

    # ---------- layout
    def _build(self):
        root = tk.Frame(self, bg=BG, padx=14, pady=12)
        root.pack(fill="both", expand=True)

        cards = tk.Frame(root, bg=BG)
        cards.pack(fill="x")
        self.card_ram = StatCard(cards, "Physical memory (RAM)")
        self.card_commit = StatCard(cards, "Committed (virtual memory)")
        self.card_swap = StatCard(cards, "Page file")
        for i, c in enumerate((self.card_ram, self.card_commit, self.card_swap)):
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            cards.columnconfigure(i, weight=1)

        self.graph = HistoryGraph(root)
        self.graph.pack(fill="x", pady=(10, 10))

        bar = tk.Frame(root, bg=BG)
        bar.pack(fill="x", pady=(0, 8))
        tk.Label(bar, text="Search", bg=BG, fg=MUTED).pack(side="left")
        ttk.Entry(bar, textvariable=self.filter_text, width=28).pack(
            side="left", padx=(6, 16))
        ttk.Checkbutton(bar, text="Group by app", variable=self.group).pack(
            side="left", padx=(0, 16))
        tk.Label(bar, text="Hide below (MB)", bg=BG, fg=MUTED).pack(side="left")
        ttk.Spinbox(bar, from_=0, to=100000, increment=50, width=6,
                    textvariable=self.min_mb).pack(side="left", padx=(6, 16))
        tk.Label(bar, text="Refresh (s)", bg=BG, fg=MUTED).pack(side="left")
        ttk.Spinbox(bar, from_=0.5, to=30, increment=0.5, width=5,
                    textvariable=self.interval).pack(side="left", padx=(6, 16))
        self.pause_btn = ttk.Button(bar, text="Pause", command=self.toggle_pause)
        self.pause_btn.pack(side="left")
        ttk.Button(bar, text="Refresh now",
                   command=lambda: self._schedule_collect(0)).pack(
            side="left", padx=(8, 0))

        self.nb = ttk.Notebook(root)
        self.nb.pack(fill="both", expand=True)

        self.ram_table = ProcessTable(self.nb, [
            ("name", "App", 280, "w"),
            ("pid", "PID", 90, "e"),
            ("count", "Processes", 90, "e"),
            ("rss", "RAM Used", 130, "e"),
            ("ram_pct", "% of RAM", 100, "e"),
            ("bar", "", 220, "w"),
        ], "rss")
        self.vm_table = ProcessTable(self.nb, [
            ("name", "App", 280, "w"),
            ("pid", "PID", 90, "e"),
            ("count", "Processes", 90, "e"),
            ("commit", "Virtual Memory", 130, "e"),
            ("commit_pct", "% of Limit", 100, "e"),
            ("bar", "", 220, "w"),
        ], "commit")
        self.nb.add(self.ram_table, text="  RAM Usage  ")
        self.nb.add(self.vm_table, text="  Virtual Memory  ")
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.render())
        for t in (self.ram_table, self.vm_table):
            t.on_sort_change = self.render
            t.tree.bind("<Button-3>", self._context_menu)

        self.status = tk.Label(root, text="Collecting…", bg=BG, fg=MUTED,
                               anchor="w", font=("Segoe UI", 9))
        self.status.pack(fill="x", pady=(8, 0))

        self.menu = tk.Menu(self, tearoff=0, bg=PANEL, fg=FG,
                            activebackground=ACCENT, activeforeground="#fff")
        self.menu.add_command(label="End process(es)", command=self.kill_selected)
        self.menu.add_command(label="Open file location", command=self.open_location)
        self.menu.add_separator()
        self.menu.add_command(label="Copy row", command=self.copy_selected)

    # ---------- data collection (background thread)
    def _schedule_collect(self, delay_ms):
        if getattr(self, "_job", None):
            self.after_cancel(self._job)
        self._job = self.after(delay_ms, self._start_collect)

    def _start_collect(self):
        self._job = None
        def worker():
            try:
                self.q.put(collect())
            except Exception as e:  # keep the UI alive on any odd failure
                self.q.put(e)
        threading.Thread(target=worker, daemon=True).start()

    def _poll_queue(self):
        try:
            while True:
                item = self.q.get_nowait()
                if isinstance(item, Exception):
                    self.status.config(text=f"Error: {item}")
                else:
                    self._ingest(item)
                if not self.paused:
                    try:
                        secs = max(0.5, float(self.interval.get()))
                    except (tk.TclError, ValueError):
                        secs = 2.0
                    self._schedule_collect(int(secs * 1000))
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _ingest(self, snap):
        self.snapshot = snap
        commit_pct = 100 * snap["commit_used"] / max(snap["commit_limit"], 1)
        self.card_ram.update_card(
            snap["ram_pct"], f"{snap['ram_pct']:.0f}%",
            f"{fmt_bytes(snap['ram_used'])} / {fmt_bytes(snap['ram_total'])}  ·  "
            f"{fmt_bytes(snap['ram_avail'])} free")
        self.card_commit.update_card(
            commit_pct, f"{commit_pct:.0f}%",
            f"{fmt_bytes(snap['commit_used'])} / {fmt_bytes(snap['commit_limit'])}")
        self.card_swap.update_card(
            snap["swap_pct"], f"{snap['swap_pct']:.0f}%",
            f"{fmt_bytes(snap['swap_used'])} / {fmt_bytes(snap['swap_total'])}")
        self.graph.add(snap["ram_pct"], commit_pct)
        self.render()

    # ---------- rendering
    def _build_rows(self):
        snap = self.snapshot
        needle = self.filter_text.get().strip().lower()
        grouped = self.group.get()
        rows = {}
        for p in snap["procs"]:
            if needle and needle not in p["name"].lower() and needle not in str(p["pid"]):
                continue
            if grouped:
                iid = "g:" + p["name"].lower()
                r = rows.setdefault(iid, {"name": p["name"], "exe": p["exe"],
                                          "rss": 0, "commit": 0, "pids": []})
                r["rss"] += p["rss"]
                r["commit"] += p["commit"]
                r["pids"].append(p["pid"])
            else:
                rows[str(p["pid"])] = dict(p, pids=[p["pid"]])
        for r in rows.values():
            r["count"] = len(r["pids"])
            r["pid"] = min(r["pids"])
            r["ram_pct"] = 100 * r["rss"] / max(snap["ram_total"], 1)
            r["commit_pct"] = 100 * r["commit"] / max(snap["commit_limit"], 1)
        return rows

    def _min_bytes(self):
        try:
            return max(0, int(self.min_mb.get())) * 1024 * 1024
        except (tk.TclError, ValueError):
            return 0

    def render(self):
        if not self.snapshot:
            return
        rows = self._build_rows()
        grouped = self.group.get()
        floor = self._min_bytes()

        def show(table, key, pct_key):
            visible = {i: r for i, r in rows.items() if r[key] >= floor}
            top = max((r[key] for r in visible.values()), default=1) or 1
            table.set_grouped(grouped)
            table.populate(visible, lambda r: (
                r["name"], r["pid"], r["count"], fmt_bytes(r[key]),
                f"{r[pct_key]:.1f}%", usage_bar(r[key] / top),
            ), pct_key)
            return visible

        ram_rows = show(self.ram_table, "rss", "ram_pct")
        vm_rows = show(self.vm_table, "commit", "commit_pct")

        shown, label = (ram_rows, "RAM") if self.nb.index("current") == 0 else (vm_rows, "virtual memory")
        hidden = len(rows) - len(shown)
        state = "PAUSED  ·  " if self.paused else ""
        self.status.config(text=(
            f"{state}{len(shown)} apps shown  ·  {hidden} hidden under "
            f"{self.min_mb.get() if floor else 0} MB {label}  ·  "
            f"updated {time.strftime('%H:%M:%S', time.localtime(self.snapshot['time']))}"
            "  ·  right-click a row for actions"))

    # ---------- actions
    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_btn.config(text="Resume" if self.paused else "Pause")
        if self.paused:
            if getattr(self, "_job", None):
                self.after_cancel(self._job)
                self._job = None
        else:
            self._schedule_collect(0)
        self.render()

    def _current_table(self):
        return self.ram_table if self.nb.index("current") == 0 else self.vm_table

    def _selected_rows(self):
        t = self._current_table()
        return [t.rows[i] for i in t.tree.selection() if i in t.rows]

    def _context_menu(self, event):
        tree = event.widget
        iid = tree.identify_row(event.y)
        if iid and iid not in tree.selection():
            tree.selection_set(iid)
        if tree.selection():
            self.menu.tk_popup(event.x_root, event.y_root)

    def kill_selected(self):
        rows = self._selected_rows()
        if not rows:
            return
        names = ", ".join(r["name"] for r in rows[:5]) + ("…" if len(rows) > 5 else "")
        n = sum(len(r["pids"]) for r in rows)
        if not self._confirm(f"End {n} process(es)?\n\n{names}\n\nUnsaved data will be lost."):
            return
        failed = []
        for r in rows:
            for pid in r["pids"]:
                try:
                    psutil.Process(pid).terminate()
                except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
                    failed.append(f"{pid}: {type(e).__name__}")
        self.status.config(text="Could not end: " + ", ".join(failed[:6])
                           if failed else f"Ended {n} process(es).")
        self._schedule_collect(300)

    def _confirm(self, message):
        """Small themed yes/no dialog."""
        dlg = tk.Toplevel(self, bg=PANEL, padx=20, pady=16)
        dlg.title("Confirm")
        dlg.transient(self)
        dlg.resizable(False, False)
        result = {"ok": False}
        tk.Label(dlg, text=message, bg=PANEL, fg=FG, justify="left",
                 font=("Segoe UI", 10)).pack(anchor="w")
        btns = tk.Frame(dlg, bg=PANEL)
        btns.pack(anchor="e", pady=(14, 0))
        def done(ok):
            result["ok"] = ok
            dlg.destroy()
        ttk.Button(btns, text="Cancel", command=lambda: done(False)).pack(side="right")
        tk.Button(btns, text="End process", bg=DANGER, fg="white", relief="flat",
                  activebackground="#c9393e", padx=12, pady=4,
                  command=lambda: done(True)).pack(side="right", padx=(0, 8))
        dlg.bind("<Escape>", lambda e: done(False))
        dlg.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dlg.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dlg.winfo_height()) // 3
        dlg.geometry(f"+{x}+{y}")
        dlg.grab_set()
        self.wait_window(dlg)
        return result["ok"]

    def open_location(self):
        for r in self._selected_rows()[:1]:
            exe = r.get("exe")
            if not exe:
                self.status.config(text=f"No path available for {r['name']} (access denied?)")
                return
            if IS_WINDOWS:
                subprocess.Popen(["explorer", "/select,", exe])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", exe])
            else:
                subprocess.Popen(["xdg-open", os.path.dirname(exe)])

    def copy_selected(self):
        t = self._current_table()
        lines = ["\t".join(str(v) for v in t.tree.item(i, "values"))
                 for i in t.tree.selection()]
        if lines:
            self.clipboard_clear()
            self.clipboard_append("\n".join(lines))


if __name__ == "__main__":
    if IS_WINDOWS:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    MemoryMonitor().mainloop()
