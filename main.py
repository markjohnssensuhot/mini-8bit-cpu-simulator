"""
main.py
Entry point and dark-themed Tkinter / ttk GUI for the Mini 8-Bit CPU Simulator.

Layout:
    TOP:    Header (Application title, subtitle, live CPU status badge)
    LEFT:   Line-numbered Program Editor and Execution Controls
    CENTER: Program Counter (PC) display and General-Purpose Registers (R0-R3)
    RIGHT:  Scrollable 256-Byte Memory Table (Addresses 0-255)
    BOTTOM: Scrollable color-coded Execution Log

Quick Repair Map:
    - LOAD PROGRAM button -> on_load_program()  (calls cpu.load_program, then refresh_ui)
    - STEP button         -> on_step()          (calls cpu.step, then refresh_ui)
    - RUN button          -> on_run() & _run_next_step() (non-blocking root.after loop)
    - RESET button        -> on_reset()         (stops timer, calls cpu.reset, refresh_ui)
    - CLEAR button        -> on_clear_editor()  (confirms, clears editor & CPU state)
    - Screen updates      -> refresh_ui()       (updates status, PC, R0-R3, memory, log)
"""

import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from cpu import (
    CPU,
    MEMORY_SIZE,
    REGISTER_NAMES,
    STATUS_ERROR,
    STATUS_HALTED,
    STATUS_READY,
    STATUS_RUNNING,
    to_8bit_binary,
)
from instruction_parser import InstructionError


# ==============================
# GUI CONSTANTS & DARK THEME
# ==============================

APP_TITLE = "MINI 8-BIT CPU SIMULATOR"
APP_SUBTITLE = "Educational CPU Architecture and Instruction Execution"
APP_ICON_FILE = "app_icon.ico"
DEFAULT_DELAY_MS = 500

BG_MAIN = "#0f172a"
BG_PANEL = "#1e293b"
BG_HEADER = "#162234"
BG_CARD = "#111827"
BG_GUTTER = "#0b1220"
BORDER = "#334155"

TEXT_LIGHT = "#f1f5f9"
TEXT_MUTED = "#94a3b8"
TEXT_ACCENT = "#38bdf8"

HL_NEXT_LINE = "#1e3a5f"
HL_EXEC_LINE = "#143528"
HL_ERROR_LINE = "#4c1d24"
HL_CHANGED_BG = "#14532d"
HL_CHANGED_BORDER = "#22c55e"

STATUS_COLORS = {
    STATUS_READY: "#16a34a",    # Green
    STATUS_RUNNING: "#0284c7",  # Blue
    STATUS_HALTED: "#d97706",   # Amber
    STATUS_ERROR: "#dc2626",    # Red
}

DEFAULT_PROGRAM = (
    "LOAD R1, 10\n"
    "LOAD R2, 5\n"
    "ADD R3, R1, R2\n"
    "STORE R3, 10\n"
    "HALT"
)


# ==============================
# CPU SIMULATOR GUI CLASS
# ==============================

class CPUSimulatorGUI:
    """Desktop GUI for editing, validating, stepping, and running 8-bit programs."""

    def __init__(self, root):
        self.root = root
        self.cpu = CPU()

        self.is_running = False
        self.is_program_valid = False
        self.run_timer_id = None
        self.run_delay_ms = tk.IntVar(value=DEFAULT_DELAY_MS)
        self.loaded_source = ""
        self.last_failed_source = None
        self.error_line = None
        self.log_count = 0
        self.register_cards = {}
        self._rendered_memory = [0] * MEMORY_SIZE
        self._rendered_changed_mem = None

        self._setup_window_and_styles()
        self._build_ui()

        # Load required default sample program at startup
        self.editor.insert("1.0", DEFAULT_PROGRAM)
        self._sync_line_numbers()
        self.on_load_program(show_popup=False)

    # ==============================
    # WINDOW & TTK THEME SETUP
    # ==============================

    def _setup_window_and_styles(self):
        """Configure responsive window geometry, icon, and dark ttk styles."""
        self.root.title(APP_TITLE)
        self._set_window_icon()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        win_w = min(1240, max(980, screen_w - 60))
        win_h = min(740, max(640, screen_h - 80))
        self.root.geometry(f"{win_w}x{win_h}")
        self.root.minsize(960, 640)
        self.root.configure(bg=BG_MAIN)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=3)
        self.root.rowconfigure(2, weight=2)

        style = ttk.Style(self.root)
        style.theme_use("clam")

        # Styled control buttons
        button_colors = {
            "Run.TButton": ("#16a34a", "#15803d"),
            "Step.TButton": ("#0284c7", "#0369a1"),
            "Reset.TButton": ("#d97706", "#b45309"),
            "Load.TButton": ("#4f46e5", "#4338ca"),
            "Clear.TButton": ("#475569", "#dc2626"),
        }
        for name, (bg, hover) in button_colors.items():
            style.configure(name, background=bg, foreground="#ffffff",
                            font=("Segoe UI", 9, "bold"), padding=(8, 6), relief="flat")
            style.map(name,
                      background=[("disabled", "#334155"), ("active", hover)],
                      foreground=[("disabled", "#64748b")])

        style.configure("Dark.Vertical.TScrollbar", background="#334155",
                        troughcolor=BG_CARD, arrowcolor=TEXT_LIGHT)
        style.configure("Dark.Horizontal.TScale", background=BG_PANEL, troughcolor=BG_CARD)

        style.configure("Memory.Treeview", background=BG_CARD, foreground=TEXT_LIGHT,
                        fieldbackground=BG_CARD, rowheight=22, font=("Consolas", 10))
        style.configure("Memory.Treeview.Heading", background=BG_MAIN, foreground=TEXT_ACCENT,
                        font=("Segoe UI", 9, "bold"), relief="flat")

    def _set_window_icon(self):
        """Load the custom '8bit CPU' window icon (works in Python and PyInstaller EXE)."""
        base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        icon_path = os.path.join(base_dir, APP_ICON_FILE)
        if os.path.exists(icon_path):
            try:
                self.root.iconbitmap(icon_path)
            except tk.TclError:
                pass

    # ==============================
    # LAYOUT BUILDERS
    # ==============================

    def _make_panel(self, parent, title, subtitle=""):
        """Create a bordered dark card panel with a header strip."""
        outer = tk.Frame(parent, bg=BG_PANEL, highlightbackground=BORDER, highlightthickness=1)
        hdr = tk.Frame(outer, bg=BG_HEADER, padx=10, pady=6)
        hdr.pack(fill="x")
        tk.Label(hdr, text=title, bg=BG_HEADER, fg=TEXT_ACCENT,
                 font=("Segoe UI", 10, "bold")).pack(side="left")
        if subtitle:
            tk.Label(hdr, text=subtitle, bg=BG_HEADER, fg=TEXT_MUTED,
                     font=("Segoe UI", 8)).pack(side="right")
        body = tk.Frame(outer, bg=BG_PANEL, padx=10, pady=8)
        body.pack(fill="both", expand=True)
        return outer, body

    def _build_ui(self):
        """Assemble top header, 3-column workspace, and bottom execution log."""
        self._build_header()

        workspace = tk.Frame(self.root, bg=BG_MAIN)
        workspace.grid(row=1, column=0, sticky="nsew", padx=12, pady=(4, 8))
        workspace.columnconfigure(0, weight=4, minsize=330)
        workspace.columnconfigure(1, weight=4, minsize=340)
        workspace.columnconfigure(2, weight=3, minsize=280)
        workspace.rowconfigure(0, weight=1)

        self._build_editor_panel(workspace)
        self._build_cpu_panel(workspace)
        self._build_memory_panel(workspace)
        self._build_log_panel()

    def _build_header(self):
        """TOP: Title, subtitle, and color-coded CPU status badge."""
        bar = tk.Frame(self.root, bg=BG_GUTTER, highlightbackground=BORDER,
                       highlightthickness=1, padx=16, pady=8)
        bar.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 4))

        left = tk.Frame(bar, bg=BG_GUTTER)
        left.pack(side="left")
        tk.Label(left, text=APP_TITLE, bg=BG_GUTTER, fg=TEXT_LIGHT,
                 font=("Segoe UI", 15, "bold")).pack(anchor="w")
        tk.Label(left, text=APP_SUBTITLE, bg=BG_GUTTER, fg=TEXT_MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w")

        right = tk.Frame(bar, bg=BG_GUTTER)
        right.pack(side="right")
        tk.Label(right, text="CPU STATUS", bg=BG_GUTTER, fg=TEXT_MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="e")
        self.status_badge = tk.Label(right, text=f"● {STATUS_READY}",
                                     bg=STATUS_COLORS[STATUS_READY], fg="#ffffff",
                                     font=("Segoe UI", 10, "bold"), padx=14, pady=4, width=15)
        self.status_badge.pack(anchor="e", pady=(2, 0))

    def _build_editor_panel(self, parent):
        """LEFT: Line-numbered Program Editor, execution buttons, and run delay slider."""
        outer, body = self._make_panel(parent, "PROGRAM EDITOR", "Assembly (; for comments)")
        outer.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        body.columnconfigure(0, weight=1)
        body.rowconfigure(1, weight=1)  # Only the editor area stretches vertically

        self.editor_status_label = tk.Label(body, text="Status: Loaded", bg=BG_PANEL,
                                            fg="#4ade80", font=("Segoe UI", 8, "bold"), anchor="w")
        self.editor_status_label.grid(row=0, column=0, sticky="ew", pady=(0, 4))

        # Line-numbered editor area (explicit compact height prevents clipping controls)
        ed_box = tk.Frame(body, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1)
        ed_box.grid(row=1, column=0, sticky="nsew")

        self.ed_scroll = ttk.Scrollbar(ed_box, orient="vertical",
                                       style="Dark.Vertical.TScrollbar",
                                       command=self._on_editor_scroll)
        self.ed_scroll.pack(side="right", fill="y")

        self.line_numbers = tk.Text(ed_box, width=4, height=6, padx=6, pady=6, border=0, takefocus=0,
                                    bg=BG_GUTTER, fg="#64748b", font=("Consolas", 10),
                                    state="disabled", wrap="none")
        self.line_numbers.pack(side="left", fill="y")

        self.editor = tk.Text(ed_box, height=6, padx=8, pady=6, border=0, bg=BG_CARD, fg=TEXT_LIGHT,
                              insertbackground=TEXT_ACCENT, selectbackground="#1d4ed8",
                              font=("Consolas", 10), undo=True, wrap="none",
                              yscrollcommand=self._on_editor_yview)
        self.editor.pack(side="left", fill="both", expand=True)

        self.editor.tag_configure("next_line", background=HL_NEXT_LINE)
        self.editor.tag_configure("exec_line", background=HL_EXEC_LINE)
        self.editor.tag_configure("error_line", background=HL_ERROR_LINE)

        self.editor.bind("<KeyRelease>", self._on_editor_key)
        self.editor.bind("<ButtonRelease-1>", self._sync_line_numbers)
        self.editor.bind("<MouseWheel>", self._on_editor_wheel)
        self.line_numbers.bind("<MouseWheel>", self._on_editor_wheel)

        # Execution controls (fixed rows below editor so they are never clipped)
        row1 = tk.Frame(body, bg=BG_PANEL)
        row1.grid(row=2, column=0, sticky="ew", pady=(8, 5))
        for col in range(3):
            row1.columnconfigure(col, weight=1)

        self.run_btn = ttk.Button(row1, text="▶ RUN", style="Run.TButton", command=self.on_run)
        self.step_btn = ttk.Button(row1, text="⏭ STEP", style="Step.TButton", command=self.on_step)
        self.reset_btn = ttk.Button(row1, text="↺ RESET", style="Reset.TButton", command=self.on_reset)
        self.run_btn.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.step_btn.grid(row=0, column=1, sticky="ew", padx=4)
        self.reset_btn.grid(row=0, column=2, sticky="ew", padx=(4, 0))

        row2 = tk.Frame(body, bg=BG_PANEL)
        row2.grid(row=3, column=0, sticky="ew", pady=(0, 6))
        row2.columnconfigure(0, weight=1)
        row2.columnconfigure(1, weight=1)

        self.load_btn = ttk.Button(row2, text="LOAD PROGRAM", style="Load.TButton", command=self.on_load_program)
        self.clear_btn = ttk.Button(row2, text="CLEAR EDITOR", style="Clear.TButton", command=self.on_clear_editor)
        self.load_btn.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.clear_btn.grid(row=0, column=1, sticky="ew", padx=(4, 0))

        # Run speed delay slider
        speed_row = tk.Frame(body, bg=BG_PANEL)
        speed_row.grid(row=4, column=0, sticky="ew")
        self.delay_label = tk.Label(speed_row, text=f"Run Delay: {DEFAULT_DELAY_MS} ms",
                                    bg=BG_PANEL, fg=TEXT_MUTED, font=("Segoe UI", 8), width=17, anchor="w")
        self.delay_label.pack(side="left")
        ttk.Scale(speed_row, from_=100, to=1500, orient="horizontal",
                  variable=self.run_delay_ms, style="Dark.Horizontal.TScale",
                  command=self._on_delay_change).pack(side="left", fill="x", expand=True)

    def _build_cpu_panel(self, parent):
        """CENTER: Program Counter (PC) card and 2x2 Register cards (R0-R3)."""
        col = tk.Frame(parent, bg=BG_MAIN)
        col.grid(row=0, column=1, sticky="nsew", padx=4)
        col.columnconfigure(0, weight=1)
        col.rowconfigure(1, weight=1)

        # Program Counter card
        pc_outer, pc_body = self._make_panel(col, "PROGRAM COUNTER (PC)", "Next-Instruction Index")
        pc_outer.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        pc_row = tk.Frame(pc_body, bg=BG_PANEL)
        pc_row.pack(fill="x")

        pc_tile = tk.Frame(pc_row, bg=BG_CARD, highlightbackground="#0284c7",
                           highlightthickness=1, padx=14, pady=6)
        pc_tile.pack(side="left", padx=(0, 10), fill="y")
        tk.Label(pc_tile, text="PC (NEXT)", bg=BG_CARD, fg=TEXT_ACCENT,
                 font=("Segoe UI", 8, "bold")).pack()
        self.pc_label = tk.Label(pc_tile, text="00", bg=BG_CARD, fg=TEXT_LIGHT,
                                 font=("Consolas", 20, "bold"))
        self.pc_label.pack()

        info = tk.Frame(pc_row, bg=BG_PANEL)
        info.pack(side="left", fill="both", expand=True)

        tk.Label(info, text="Next Instruction to Execute:", bg=BG_PANEL,
                 fg=TEXT_MUTED, font=("Segoe UI", 8)).pack(anchor="w")
        self.next_instr_label = tk.Label(info, text="[00] ---", bg=BG_CARD, fg=TEXT_ACCENT,
                                         font=("Consolas", 10, "bold"), anchor="w", padx=8, pady=3)
        self.next_instr_label.pack(fill="x", pady=(1, 4))

        tk.Label(info, text="Last Executed Instruction:", bg=BG_PANEL,
                 fg=TEXT_MUTED, font=("Segoe UI", 8)).pack(anchor="w")
        self.last_instr_label = tk.Label(info, text="None", bg=BG_CARD, fg="#4ade80",
                                         font=("Consolas", 10), anchor="w", padx=8, pady=3)
        self.last_instr_label.pack(fill="x")

        # 4 General-Purpose Registers (2x2 grid)
        reg_outer, reg_body = self._make_panel(col, "REGISTERS (R0 - R3)", "8-Bit Unsigned (0-255)")
        reg_outer.grid(row=1, column=0, sticky="nsew")

        grid = tk.Frame(reg_body, bg=BG_PANEL)
        grid.pack(fill="both", expand=True)
        for i in range(2):
            grid.columnconfigure(i, weight=1)
            grid.rowconfigure(i, weight=1)

        for idx, reg_name in enumerate(REGISTER_NAMES):
            card = tk.Frame(grid, bg=BG_CARD, highlightbackground=BORDER,
                            highlightthickness=2, padx=10, pady=6)
            card.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=4, pady=4)

            name_lbl = tk.Label(card, text=reg_name, bg=BG_CARD, fg=TEXT_ACCENT,
                                font=("Consolas", 11, "bold"), anchor="w")
            name_lbl.pack(fill="x")
            dec_lbl = tk.Label(card, text="Decimal: 0", bg=BG_CARD, fg=TEXT_LIGHT,
                               font=("Consolas", 13, "bold"), anchor="w")
            dec_lbl.pack(fill="x", pady=(3, 1))
            bin_lbl = tk.Label(card, text="Binary:  00000000", bg=BG_CARD, fg=TEXT_MUTED,
                               font=("Consolas", 9), anchor="w")
            bin_lbl.pack(fill="x")

            self.register_cards[reg_name] = (card, name_lbl, dec_lbl, bin_lbl)

    def _build_memory_panel(self, parent):
        """RIGHT: Scrollable 256-byte Memory Table (Address, Decimal, Binary)."""
        outer, body = self._make_panel(parent, "MEMORY", "256 Locations (0-255)")
        outer.grid(row=0, column=2, sticky="nsew", padx=(8, 0))

        self.memory_tree = ttk.Treeview(body, columns=("addr", "dec", "bin"),
                                        show="headings", style="Memory.Treeview")
        self.memory_tree.heading("addr", text="Address")
        self.memory_tree.heading("dec", text="Decimal")
        self.memory_tree.heading("bin", text="Binary")
        self.memory_tree.column("addr", width=70, anchor="center", stretch=False)
        self.memory_tree.column("dec", width=70, anchor="center", stretch=False)
        self.memory_tree.column("bin", width=105, anchor="center", stretch=True)

        scroll = ttk.Scrollbar(body, orient="vertical", style="Dark.Vertical.TScrollbar",
                               command=self.memory_tree.yview)
        self.memory_tree.configure(yscrollcommand=scroll.set)
        self.memory_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.memory_tree.tag_configure("even", background=BG_CARD, foreground=TEXT_MUTED)
        self.memory_tree.tag_configure("odd", background="#162032", foreground=TEXT_MUTED)
        self.memory_tree.tag_configure("nonzero", background="#0f2942", foreground="#7dd3fc")
        self.memory_tree.tag_configure("changed", background=HL_CHANGED_BG, foreground="#dcfce7")

        for addr in range(MEMORY_SIZE):
            tag = "even" if addr % 2 == 0 else "odd"
            self.memory_tree.insert("", "end", iid=str(addr),
                                    values=(f"{addr:03d}", "0", "00000000"), tags=(tag,))

    def _build_log_panel(self):
        """BOTTOM: Full-width scrollable Fetch-Decode-Execute Execution Log."""
        outer, body = self._make_panel(self.root, "EXECUTION LOG", "Fetch - Decode - Execute Trace")
        outer.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0, 12))

        scroll = ttk.Scrollbar(body, orient="vertical", style="Dark.Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")

        self.log_box = tk.Text(body, bg=BG_CARD, fg=TEXT_LIGHT, font=("Consolas", 9),
                               padx=10, pady=6, border=0, height=6, state="disabled",
                               wrap="word", yscrollcommand=scroll.set)
        self.log_box.pack(side="left", fill="both", expand=True)
        scroll.configure(command=self.log_box.yview)

        self.log_box.tag_configure("fetch", foreground="#38bdf8")
        self.log_box.tag_configure("decode", foreground="#c084fc")
        self.log_box.tag_configure("execute", foreground="#4ade80")
        self.log_box.tag_configure("pc", foreground=TEXT_MUTED)
        self.log_box.tag_configure("halt", foreground="#fbbf24", font=("Consolas", 9, "bold"))
        self.log_box.tag_configure("error", foreground="#f87171", font=("Consolas", 9, "bold"))
        self.log_box.tag_configure("system", foreground="#22d3ee")

    # ==============================
    # EDITOR SCROLL & LINE NUMBERS
    # ==============================

    def _on_editor_scroll(self, *args):
        self.editor.yview(*args)
        self.line_numbers.yview(*args)

    def _on_editor_yview(self, first, last):
        self.ed_scroll.set(first, last)
        self.line_numbers.yview_moveto(first)

    def _on_editor_wheel(self, event):
        """Scroll editor and line numbers smoothly (supports Windows precision touchpads)."""
        if event.delta == 0:
            return "break"
        steps = int(-event.delta / 120)
        if steps == 0:
            steps = -1 if event.delta > 0 else 1
        self.editor.yview_scroll(steps, "units")
        self.line_numbers.yview_scroll(steps, "units")
        return "break"

    def _is_editor_modified(self):
        """Return True when the editor text differs from the currently loaded program."""
        return self.editor.get("1.0", "end-1c") != self.loaded_source

    def _on_editor_key(self, _event=None):
        """Sync line numbers, clear stale error highlights, and update button/status cues."""
        self._sync_line_numbers()
        if self.error_line is not None and self._is_editor_modified():
            self.error_line = None
            self.editor.tag_remove("error_line", "1.0", "end")
        self._update_editor_status()
        self._update_button_states()

    def _sync_line_numbers(self, _event=None):
        total = int(self.editor.index("end-1c").split(".")[0])
        self.line_numbers.configure(state="normal")
        self.line_numbers.delete("1.0", "end")
        self.line_numbers.insert("1.0", "\n".join(str(i) for i in range(1, total + 1)))
        self.line_numbers.configure(state="disabled")
        self.line_numbers.yview_moveto(self.editor.yview()[0])

    def _on_delay_change(self, value):
        delay = int(float(value))
        self.run_delay_ms.set(delay)
        self.delay_label.configure(text=f"Run Delay: {delay} ms")

    # ==============================
    # EXECUTION CONTROL HANDLERS
    # ==============================

    def _stop_timer(self):
        if self.run_timer_id is not None:
            self.root.after_cancel(self.run_timer_id)
            self.run_timer_id = None
        self.is_running = False

    def on_load_program(self, show_popup=True):
        """Parse, validate, and load the editor's program into the CPU."""
        self._stop_timer()
        source = self.editor.get("1.0", "end-1c")
        self.error_line = None

        try:
            self.cpu.load_program(source)
            self.is_program_valid = True
            self.loaded_source = source
            self.last_failed_source = None
            self._clear_log_box()
            self.refresh_ui()
            return True

        except InstructionError as error:
            self.is_program_valid = False
            self.last_failed_source = source
            self.error_line = error.line_number
            self.cpu.status = STATUS_ERROR
            self.cpu.execution_log = []
            self._clear_log_box()
            self.cpu.execution_log.append(f"[ERROR] {error}")
            self.cpu.execution_log.append(f"CPU STATUS: {STATUS_ERROR}.")
            self.refresh_ui()
            if show_popup:
                messagebox.showerror("Invalid Program", str(error))
            return False

    def _sync_before_execute(self, show_popup=True, prompt_mid_run=True):
        """
        Ensure editor changes are validated and loaded before STEP or RUN.
        - Before start (PC == 0) or after HALT/ERROR: auto-validates & reloads.
        - Mid-run (PC > 0): asks to reload from PC = 0 instead of running stale code.
        """
        if not self._is_editor_modified():
            return self.is_program_valid

        if self.cpu.pc == 0 or self.cpu.status in (STATUS_HALTED, STATUS_ERROR) or not self.cpu.program:
            return self.on_load_program(show_popup=show_popup)

        if prompt_mid_run:
            reload_now = messagebox.askyesno(
                "Program Modified",
                "The program was edited while paused mid-run.\n"
                "Reload the modified program and restart from PC = 0?",
            )
            if reload_now:
                return self.on_load_program(show_popup=show_popup)
        return False

    def on_step(self, show_popup=True, prompt_mid_run=True):
        """
        STEP button:
            1. Sync editor changes if modified.
            2. Execute ONE instruction with self.cpu.step().
            3. Halt cleanly if PC reached the end of a non-HALT program.
            4. Update all GUI panels with self.refresh_ui().
        """
        if self.is_running:
            return
        if not self._sync_before_execute(show_popup=show_popup, prompt_mid_run=prompt_mid_run):
            return
        if self.cpu.status in (STATUS_HALTED, STATUS_ERROR):
            return

        executed = self.cpu.step()
        if executed and self.cpu.status == STATUS_READY and self.cpu.pc >= len(self.cpu.program):
            self.cpu.halt_at_program_end()

        self.refresh_ui()
        if self.cpu.status == STATUS_ERROR and self.cpu.last_error and show_popup:
            messagebox.showerror("Execution Error", self.cpu.last_error)

    def on_run(self, show_popup=True, prompt_mid_run=True):
        """Start continuous non-blocking execution using Tkinter's root.after()."""
        if self.is_running:
            return
        if not self._sync_before_execute(show_popup=show_popup, prompt_mid_run=prompt_mid_run):
            return
        if not self.is_program_valid or self.cpu.status in (STATUS_HALTED, STATUS_ERROR):
            return

        self.is_running = True
        self.cpu.status = STATUS_RUNNING
        self.refresh_ui()
        self.run_timer_id = self.root.after(self.run_delay_ms.get(), self._run_next_step)

    def _run_next_step(self):
        """
        Continuous RUN tick (non-blocking via root.after):
            1. If PC reached end of program -> halt_at_program_end() and stop.
            2. Call self.cpu.step(); stop if HALTED or ERROR.
            3. Keep STATUS_RUNNING, call refresh_ui(), and schedule next tick.
        """
        if not self.is_running:
            return

        if self.cpu.pc >= len(self.cpu.program):
            self.cpu.halt_at_program_end()
            self._stop_timer()
            self.refresh_ui()
            return

        executed = self.cpu.step()
        if not executed or self.cpu.status in (STATUS_HALTED, STATUS_ERROR):
            self._stop_timer()
            self.refresh_ui()
            if self.cpu.status == STATUS_ERROR and self.cpu.last_error:
                messagebox.showerror("Execution Error", self.cpu.last_error)
            return

        self.cpu.status = STATUS_RUNNING
        self.refresh_ui()
        self.run_timer_id = self.root.after(self.run_delay_ms.get(), self._run_next_step)

    def on_reset(self):
        """
        RESET button:
            1. Stop active RUN timer (_stop_timer).
            2. Call self.cpu.reset() to zero registers, memory, PC, and log.
            3. Clear log widget and call self.refresh_ui().
        """
        self._stop_timer()
        self.error_line = None
        self.last_failed_source = None
        self.cpu.reset()
        self.is_program_valid = bool(self.cpu.program)
        self._clear_log_box()
        self.cpu.execution_log.append(f"[SYSTEM] CPU reset. STATUS: {STATUS_READY}.")
        self.refresh_ui()

    def on_clear_editor(self):
        """Clear the program editor after user confirmation."""
        if self.editor.get("1.0", "end-1c").strip():
            if not messagebox.askyesno("Clear Editor", "Clear all instructions in the editor?"):
                return

        self._stop_timer()
        self.editor.delete("1.0", "end")
        self._sync_line_numbers()
        self.is_program_valid = False
        self.loaded_source = ""
        self.last_failed_source = None
        self.error_line = None
        self.cpu.program = []
        self.cpu.reset()
        self._clear_log_box()
        self.refresh_ui()

    def _on_close(self):
        self._stop_timer()
        self.root.destroy()

    # ==============================
    # DISPLAY REFRESH METHODS
    # ==============================

    def refresh_ui(self):
        """Synchronize every GUI widget with the current CPU state."""
        # 1. Status badge
        status = self.cpu.status
        if status == STATUS_READY and not self.cpu.program:
            self.status_badge.configure(text="● READY (EMPTY)", bg="#475569")
        else:
            self.status_badge.configure(text=f"● {status}",
                                        bg=STATUS_COLORS.get(status, "#475569"))

        # 2. Program Counter & Next / Last Executed instructions
        self.pc_label.configure(text=f"{self.cpu.pc:02d}")
        next_entry = self.cpu.get_next_instruction()
        if status == STATUS_ERROR:
            self.next_instr_label.configure(text="None (Fix Program Error)", fg="#f87171")
        elif status == STATUS_HALTED:
            self.next_instr_label.configure(text="None (CPU Halted)", fg="#fbbf24")
        elif not self.cpu.program:
            self.next_instr_label.configure(text="None (No Program Loaded)", fg=TEXT_MUTED)
        elif next_entry:
            self.next_instr_label.configure(
                text=f"[{self.cpu.pc:02d}] {next_entry['raw_text']}", fg=TEXT_ACCENT
            )
        else:
            self.next_instr_label.configure(text="None (End of Program)", fg=TEXT_MUTED)

        if self.cpu.last_executed_instruction:
            self.last_instr_label.configure(
                text=f"[{self.cpu.last_executed_pc:02d}] {self.cpu.last_executed_instruction}",
                fg="#4ade80",
            )
        else:
            self.last_instr_label.configure(text="None", fg=TEXT_MUTED)

        # 3. General-purpose registers (R0-R3)
        for reg_name in REGISTER_NAMES:
            val = self.cpu.registers[reg_name]
            card, name_lbl, dec_lbl, bin_lbl = self.register_cards[reg_name]
            changed = (reg_name == self.cpu.last_changed_register)

            bg = "#102d20" if changed else BG_CARD
            border = HL_CHANGED_BORDER if changed else BORDER
            card.configure(bg=bg, highlightbackground=border)
            name_lbl.configure(bg=bg)
            dec_lbl.configure(text=f"Decimal: {val}", bg=bg,
                              fg="#4ade80" if changed else TEXT_LIGHT)
            bin_lbl.configure(text=f"Binary:  {to_8bit_binary(val)}", bg=bg,
                              fg="#bbf7d0" if changed else TEXT_MUTED)

        # 4. 256-byte memory table (updates only changed rows; auto-scrolls on STORE)
        changed_mem = self.cpu.last_changed_memory
        prev_changed = self._rendered_changed_mem
        for addr in range(MEMORY_SIZE):
            val = self.cpu.memory[addr]
            needs_update = (
                val != self._rendered_memory[addr]
                or addr == changed_mem
                or addr == prev_changed
            )
            if not needs_update:
                continue
            if addr == changed_mem:
                tag = "changed"
            elif val != 0:
                tag = "nonzero"
            else:
                tag = "even" if addr % 2 == 0 else "odd"
            self.memory_tree.item(str(addr),
                                  values=(f"{addr:03d}", str(val), to_8bit_binary(val)),
                                  tags=(tag,))
            self._rendered_memory[addr] = val
        self._rendered_changed_mem = changed_mem
        if changed_mem is not None:
            self.memory_tree.see(str(changed_mem))

        # 5. Program editor line highlights
        for tag in ("next_line", "exec_line", "error_line"):
            self.editor.tag_remove(tag, "1.0", "end")

        if self.error_line is not None:
            self.editor.tag_add("error_line", f"{self.error_line}.0", f"{self.error_line}.end+1c")
            self.editor.see(f"{self.error_line}.0")
        elif not self._is_editor_modified() and status != STATUS_ERROR:
            if self.cpu.last_executed_line is not None:
                ln = self.cpu.last_executed_line
                self.editor.tag_add("exec_line", f"{ln}.0", f"{ln}.end+1c")
            if next_entry and next_entry.get("line_number"):
                ln = next_entry["line_number"]
                self.editor.tag_add("next_line", f"{ln}.0", f"{ln}.end+1c")
                self.editor.see(f"{ln}.0")

        # 6. Execution log, editor status strip, and button states
        self._append_new_logs()
        self._update_editor_status()
        self._update_button_states()

    def _update_editor_status(self):
        """Show whether the editor is Loaded, Modified, Empty, or has a Validation Error."""
        raw_text = self.editor.get("1.0", "end-1c")
        if self.cpu.status == STATUS_ERROR and raw_text == self.last_failed_source:
            self.editor_status_label.configure(text="Status: Validation Error", fg="#f87171")
        elif not raw_text.strip():
            self.editor_status_label.configure(text="Status: Empty", fg=TEXT_MUTED)
        elif self._is_editor_modified():
            self.editor_status_label.configure(
                text="Status: Modified (click LOAD PROGRAM, STEP, or RUN)", fg="#fbbf24"
            )
        else:
            self.editor_status_label.configure(text="Status: Loaded", fg="#4ade80")

    def _update_button_states(self):
        """Enable or disable execution buttons according to CPU and editor state."""
        status = self.cpu.status
        raw_text = self.editor.get("1.0", "end-1c")
        is_same_failed_code = (status == STATUS_ERROR and raw_text == self.last_failed_source)
        edited_reloadable = (
            bool(raw_text.strip())
            and self._is_editor_modified()
            and not is_same_failed_code
        )

        can_run = not self.is_running and (
            (self.is_program_valid and status not in (STATUS_HALTED, STATUS_ERROR))
            or edited_reloadable
        )
        state = "normal" if can_run else "disabled"
        self.run_btn.configure(state=state)
        self.step_btn.configure(state=state)
        self.load_btn.configure(state="disabled" if self.is_running else "normal")
        self.clear_btn.configure(state="disabled" if self.is_running else "normal")

    def _clear_log_box(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        self.log_count = 0

    def _append_new_logs(self):
        entries = self.cpu.execution_log
        if len(entries) < self.log_count:
            self._clear_log_box()
        if len(entries) == self.log_count:
            return

        new_lines = entries[self.log_count:]
        self.log_box.configure(state="normal")
        for idx, line in enumerate(new_lines):
            tag = self._get_log_tag(line)
            self.log_box.insert("end", line + "\n", tag)
            next_line = new_lines[idx + 1] if idx + 1 < len(new_lines) else ""
            if ("PC UPDATED." in line and not next_line.startswith("CPU STATUS:")) or line.startswith("CPU STATUS:"):
                self.log_box.insert("end", "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")
        self.log_count = len(entries)

    def _get_log_tag(self, line):
        if "[ERROR]" in line or "STATUS: ERROR" in line:
            return "error"
        if "STATUS: HALTED" in line or "End of program" in line or "[BLOCKED]" in line:
            return "halt"
        if "FETCH:" in line:
            return "fetch"
        if "DECODE:" in line:
            return "decode"
        if "EXECUTE:" in line:
            return "execute"
        if "PC UPDATED" in line:
            return "pc"
        return "system"


# ==============================
# APPLICATION ENTRY POINT
# ==============================

def main():
    root = tk.Tk()
    CPUSimulatorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
