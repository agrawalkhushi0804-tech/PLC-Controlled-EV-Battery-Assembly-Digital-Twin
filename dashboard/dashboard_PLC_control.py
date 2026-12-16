#!/usr/bin/env python3

"""

SMART EV BATTERY ASSEMBLY

Reference-style production dashboard.



Connects to:

    ~/EV_Battery_Status.json



Run:

    python dashboard_reference_design.py



Or:

    python dashboard_reference_design.py "C:\\\path\\\to\\\EV_Battery_Status.json"



No external Python packages are required.

"""



import json

import os

import sys

import time

import tkinter as tk

from tkinter import ttk





STATUS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(

    os.path.expanduser("~"), "EV_Battery_Status.json"

)






CONTROL = os.path.join(os.path.expanduser("~"), "EV_Battery_Control.json")
# ---------------------------------------------------------------------------

# THEME

# Inspired by the supplied reference: clean white cards, soft blue background,

# left navigation rail, compact KPI cards, charts and data tables.

# ---------------------------------------------------------------------------



C = {

    "page": "#f4f7fb",

    "sidebar": "#ffffff",

    "card": "#ffffff",

    "header": "#ffffff",

    "line": "#e4e9f0",

    "text": "#1d2738",

    "muted": "#7a8799",

    "blue": "#3b82f6",

    "blue_dark": "#2563eb",

    "blue_soft": "#eaf2ff",

    "cyan": "#06b6d4",

    "green": "#22c55e",

    "green_soft": "#eaf9f0",

    "red": "#ef4444",

    "red_soft": "#fff0f0",

    "orange": "#f59e0b",

    "orange_soft": "#fff7e7",

    "purple": "#8b5cf6",

    "purple_soft": "#f2edff",

    "teal": "#14b8a6",

    "dark": "#172033",

    "sidebar_active": "#edf4ff",

    "white": "#ffffff",

    "chart_grid": "#edf1f5",

}



STATE_COL = {

    "idle": C["muted"],

    "busy": C["green"],

    "blocked": C["orange"],

    "fault": C["red"],

}



STATE_TXT = {

    "idle": "IDLE",

    "busy": "RUNNING",

    "blocked": "WAITING",

    "fault": "FAULT",

}



STN_ORDER = ["FEED", "ASM1", "ASM2", "TEST", "INSP"]



STN_NAME = {

    "FEED": "FEEDING",

    "ASM1": "ASSEMBLY 1",

    "ASM2": "ASSEMBLY 2",

    "TEST": "ELECTRICAL TEST",

    "INSP": "INSPECTION",

}



STN_SUB = {

    "FEED": "Component feeding",

    "ASM1": "Cell insertion",

    "ASM2": "BMS + cover",

    "TEST": "Electrical validation",

    "INSP": "Final inspection",

}



CAUSE = {

    "V_OUT_OF_RANGE": "Voltage out of range",

    "BMS_COMM": "BMS communication fault",

    "INSULATION": "Insulation fault",

    "CELL_COUNT": "Missing cell",

    "COVER_ALIGN": "Cover misalignment",

}



VARIANT_COL = {"A": C["blue"], "B": C["green"]}





def font(size, weight="normal"):

    return ("Segoe UI", size, weight)





def safe_float(value, default=0.0):

    try:

        return float(value)

    except Exception:

        return default





def mmss(seconds):

    try:

        seconds = int(float(seconds))

    except Exception:

        seconds = 0



    return "%02d:%02d:%02d" % (

        seconds // 3600,

        (seconds % 3600) // 60,

        seconds % 60,

    )





class Dashboard(tk.Tk):

    def __init__(self):

        super().__init__()



        self.title("Smart EV Battery Assembly | Production Control Center")

        self.geometry("1480x930")

        self.minsize(1180, 760)

        self.configure(bg=C["page"])



        self.data = {}

        self.history = []

        self.last_sim_time = -1

        self.connection_age = 999

        self.selected_nav = "Dashboard"
        self.control_file = CONTROL
        self.last_command = "—"



        self.protocol("WM_DELETE_WINDOW", self.destroy)



        self.build_styles()

        self.build_layout()

        self.poll()



    # -----------------------------------------------------------------------

    # GENERAL UI HELPERS

    # -----------------------------------------------------------------------



    def card(self, parent, **kwargs):

        return tk.Frame(

            parent,

            bg=C["card"],

            highlightbackground=C["line"],

            highlightthickness=1,

            bd=0,

            **kwargs,

        )



    def text(self, parent, value="", size=10, weight="normal",

             fg=None, bg=None, **kwargs):

        return tk.Label(

            parent,

            text=value,

            font=font(size, weight),

            fg=fg or C["text"],

            bg=bg or C["card"],

            **kwargs,

        )



    def rounded_status(self, parent, value, bg, fg=C["white"]):

        return tk.Label(

            parent,

            text=value,

            font=font(8, "bold"),

            fg=fg,

            bg=bg,

            padx=9,

            pady=4,

        )



    def build_styles(self):

        style = ttk.Style(self)

        try:

            style.theme_use("clam")

        except Exception:

            pass



        style.configure(

            "Dashboard.Horizontal.TProgressbar",

            troughcolor="#edf1f5",

            background=C["blue"],

            borderwidth=0,

            thickness=7,

        )



        style.configure(

            "Treeview",

            font=font(9),

            rowheight=29,

            background=C["white"],

            fieldbackground=C["white"],

            foreground=C["text"],

            borderwidth=0,

        )



        style.configure(

            "Treeview.Heading",

            font=font(8, "bold"),

            background="#f5f7fa",

            foreground=C["muted"],

            relief="flat",

        )



    # -----------------------------------------------------------------------

    # PAGE STRUCTURE

    # -----------------------------------------------------------------------



    def build_layout(self):

        self.sidebar = tk.Frame(

            self,

            width=218,

            bg=C["sidebar"],

            highlightbackground=C["line"],

            highlightthickness=1,

        )

        self.sidebar.pack(side="left", fill="y")

        self.sidebar.pack_propagate(False)



        self.main = tk.Frame(self, bg=C["page"])

        self.main.pack(side="left", fill="both", expand=True)



        self.build_sidebar()

        self.build_topbar()

        self.build_control_bar()
        self.build_content()

        self.select_nav("Dashboard")



    # -----------------------------------------------------------------------

    # SIDEBAR

    # -----------------------------------------------------------------------



    def build_sidebar(self):

        brand = tk.Frame(self.sidebar, bg=C["sidebar"], height=92)

        brand.pack(fill="x")

        brand.pack_propagate(False)



        icon = tk.Canvas(

            brand, width=42, height=42,

            bg=C["sidebar"], highlightthickness=0

        )

        icon.place(x=18, y=22)

        icon.create_oval(2, 2, 40, 40, fill=C["blue"], outline="")

        icon.create_rectangle(

            15, 11, 27, 31, fill=C["white"], outline=""

        )

        icon.create_line(

            11, 20, 31, 20, fill=C["blue"], width=2

        )



        self.text(

            brand, "EV ASSEMBLY", 12, "bold",

            C["dark"], C["sidebar"]

        ).place(x=70, y=24)



        self.text(

            brand, "PRODUCTION CONTROL", 7, "normal",

            C["muted"], C["sidebar"]

        ).place(x=70, y=44)



        self.text(

            self.sidebar, "MAIN MENU", 8, "bold",

            C["muted"], C["sidebar"]

        ).pack(anchor="w", padx=22, pady=(15, 8))



        nav_items = [

            ("Dashboard", "▦"),

            ("Production", "▥"),

            ("Quality", "✓"),

            ("Inventory", "▤"),

            ("Traceability", "⌕"),

        ]



        self.nav_buttons = {}



        for name, symbol in nav_items:

            btn = tk.Frame(

                self.sidebar,

                bg=C["sidebar"],

                height=42,

                cursor="hand2",

            )

            btn.pack(fill="x", padx=10, pady=2)



            accent = tk.Frame(btn, bg=C["sidebar"], width=3)

            accent.pack(side="left", fill="y")



            ico = self.text(

                btn, symbol, 14, "bold",

                C["muted"], C["sidebar"]

            )

            ico.pack(side="left", padx=(13, 12))



            label = self.text(

                btn, name, 9, "bold",

                C["muted"], C["sidebar"]

            )

            label.pack(side="left")



            for widget in (btn, ico, label, accent):

                widget.bind(

                    "<Button-1>",

                    lambda e, n=name: self.select_nav(n)

                )



            self.nav_buttons[name] = (btn, accent, ico, label)



        self.text(

            self.sidebar, "SYSTEM", 8, "bold",

            C["muted"], C["sidebar"]

        ).pack(anchor="w", padx=22, pady=(24, 8))



        settings = tk.Frame(

            self.sidebar, bg=C["sidebar"], height=42, cursor="hand2"

        )

        settings.pack(fill="x", padx=10, pady=2)



        self.text(

            settings, "⚙", 14, "bold",

            C["muted"], C["sidebar"]

        ).pack(side="left", padx=(13, 12))



        self.text(

            settings, "Settings", 9, "bold",

            C["muted"], C["sidebar"]

        ).pack(side="left")



        self.text(

            self.sidebar,

            "SMART FACTORY\nEV BATTERY LINE",

            8, "bold", C["blue"], C["sidebar"],

            justify="left"

        ).pack(side="left", padx=22, pady=22)





    def select_nav(self, name):

        """Switch the visible dashboard section and update the active menu item."""

        self.selected_nav = name



        for item, (btn, accent, ico, label) in self.nav_buttons.items():

            active = item == name

            bg = C["sidebar_active"] if active else C["sidebar"]



            btn.configure(bg=bg)

            accent.configure(bg=C["blue"] if active else bg)

            ico.configure(bg=bg, fg=C["blue"] if active else C["muted"])

            label.configure(

                bg=bg,

                fg=C["blue_dark"] if active else C["muted"],

            )



        # Navigation is also safe if called before the content is built.

        if not hasattr(self, "row1"):

            return



        # Dashboard = complete overview.

        # Other menu items show only the relevant operational panels.

        if name == "Dashboard":

            self.show_section(self.row1, True)

            self.show_section(self.row2, True)

            self.show_section(self.trace_section, True)

            self.top_title.config(text="Production Dashboard")

            self.top_subtitle.config(

                text="Smart EV Battery Assembly • Real-time manufacturing overview"

            )



        elif name == "Production":

            self.show_section(self.row1, True)

            self.show_section(self.row2, False)

            self.show_section(self.trace_section, False)

            self.top_title.config(text="Production")

            self.top_subtitle.config(

                text="Live production flow, station status and output trend"

            )



        elif name == "Quality":

            self.show_section(self.row1, False)

            self.show_section(self.row2, True)

            self.show_section(self.trace_section, True)

            self.top_title.config(text="Quality Control")

            self.top_subtitle.config(

                text="Reject analysis, quality causes and recent decisions"

            )



        elif name == "Inventory":

            self.show_section(self.row1, False)

            self.show_section(self.row2, True)

            self.show_section(self.trace_section, False)

            self.top_title.config(text="Inventory")

            self.top_subtitle.config(

                text="Component stock levels and batch monitoring"

            )



        elif name == "Traceability":

            self.show_section(self.row1, False)

            self.show_section(self.row2, False)

            self.show_section(self.trace_section, True)

            self.top_title.config(text="Traceability")

            self.top_subtitle.config(

                text="Recent battery serials, batches, results and cycle times"

            )



    def show_section(self, widget, visible):

        if visible:

            widget.pack(fill="both", expand=True, pady=(12, 0))

        else:

            widget.pack_forget()



    # -----------------------------------------------------------------------

    # TOP BAR

    # -----------------------------------------------------------------------



    def build_topbar(self):

        self.topbar = tk.Frame(

            self.main,

            bg=C["header"],

            height=78,

            highlightbackground=C["line"],

            highlightthickness=1,

        )

        self.topbar.pack(fill="x")

        self.topbar.pack_propagate(False)



        left = tk.Frame(self.topbar, bg=C["header"])

        left.pack(side="left", padx=25, pady=12)



        self.top_title = self.text(

            left, "Production Dashboard", 17, "bold",

            C["dark"], C["header"]

        )

        self.top_title.pack(anchor="w")



        self.top_subtitle = self.text(

            left,

            "Smart EV Battery Assembly • Real-time manufacturing overview",

            8, "normal", C["muted"], C["header"]

        )

        self.top_subtitle.pack(anchor="w", pady=(2, 0))



        right = tk.Frame(self.topbar, bg=C["header"])

        right.pack(side="right", padx=22)



        self.clock_label = self.text(

            right, "SIM 00:00:00", 9, "bold",

            C["muted"], C["header"]

        )

        self.clock_label.pack(side="left", padx=(0, 18))



        self.status_pill = tk.Label(

            right,

            text="●  WAITING",

            font=font(9, "bold"),

            fg=C["muted"],

            bg="#f1f4f8",

            padx=13,

            pady=7,

        )

        self.status_pill.pack(side="left")



    # -----------------------------------------------------------------------

    # CONTENT

    # -----------------------------------------------------------------------

    # -----------------------------------------------------------------------
    # PLC CONTROL BAR
    # -----------------------------------------------------------------------

    def build_control_bar(self):
        bar = tk.Frame(self.main, bg=C["page"], height=58)
        bar.pack(fill="x", padx=18, pady=(10, 0))
        bar.pack_propagate(False)

        card = self.card(bar)
        card.pack(fill="both", expand=True)

        self.text(card, "PLC CONTROL", 9, "bold", C["dark"]).pack(
            side="left", padx=(14, 10)
        )

        self.plc_command_label = self.text(
            card, "Ready", 8, "normal", C["muted"]
        )
        self.plc_command_label.pack(side="left", padx=(0, 12))

        def make_button(label, command, bg):
            return tk.Button(
                card,
                text=label,
                command=lambda: self.send_plc_command(command),
                font=font(8, "bold"),
                bg=bg,
                fg=C["white"],
                activebackground=bg,
                activeforeground=C["white"],
                relief="flat",
                bd=0,
                padx=14,
                pady=6,
                cursor="hand2",
            )

        make_button("START", "START", C["green"]).pack(
            side="right", padx=(5, 10)
        )
        make_button("STOP", "STOP", C["orange"]).pack(
            side="right", padx=5
        )
        make_button("RESET", "RESET", C["blue"]).pack(
            side="right", padx=5
        )
        make_button("EMERGENCY STOP", "EMERGENCY", C["red"]).pack(
            side="right", padx=5
        )

        self.plc_state_label = self.text(
            card, "PLC: waiting", 8, "bold", C["muted"]
        )
        self.plc_state_label.pack(side="right", padx=(0, 14))

    def send_plc_command(self, command):
        payload = {
            "version": 1,
            "command": command,
            "timestamp": time.time(),
            "command_id": "%d_%s" % (time.time_ns(), command),
        }

        tmp = self.control_file + ".tmp"

        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, separators=(",", ":"))
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.control_file)

            self.last_command = command
            self.plc_command_label.config(
                text="Command sent: " + command,
                fg=(
                    C["green"] if command == "START"
                    else C["red"] if command == "EMERGENCY"
                    else C["blue"]
                ),
            )
        except Exception as exc:
            self.plc_command_label.config(
                text="Command failed: " + str(exc)[:45],
                fg=C["red"],
            )

    def update_plc_state(self, d):
        plc = d.get("plc", {}) if isinstance(d, dict) else {}
        mem = plc.get("memory", {}) if isinstance(plc, dict) else {}

        connected = bool(plc.get("connected", False))
        m0 = bool(mem.get("M0", False))
        m1 = bool(mem.get("M1", False))
        m50 = bool(mem.get("M50", False))

        if not connected:
            self.plc_state_label.config(text="PLC: OFFLINE", fg=C["red"])
        elif m1:
            self.plc_state_label.config(text="PLC: EMERGENCY FAULT", fg=C["red"])
        elif m50:
            self.plc_state_label.config(text="PLC: BATCH COMPLETE", fg=C["orange"])
        elif m0:
            self.plc_state_label.config(text="PLC: RUNNING", fg=C["green"])
        else:
            self.plc_state_label.config(text="PLC: STOPPED", fg=C["muted"])




    def build_content(self):

        self.content = tk.Frame(self.main, bg=C["page"])

        self.content.pack(fill="both", expand=True, padx=18, pady=15)



        # KPI cards

        kpi = tk.Frame(self.content, bg=C["page"])

        kpi.pack(fill="x")



        self.kpis = {}



        definitions = [

            ("good", "GOOD UNITS", "Accepted production", C["blue"]),

            ("rejected", "REJECTED", "Quality rejects", C["red"]),

            ("rej_rate", "REJECTION RATE", "Finished units", C["orange"]),

            ("wip", "WORK IN PROCESS", "Units on line", C["purple"]),

            ("throughput", "THROUGHPUT", "Units / hour", C["cyan"]),

            ("avg_cycle", "AVG CYCLE", "Feed to decision", C["green"]),

        ]



        for i, (key, title, sub, accent) in enumerate(definitions):

            kpi.columnconfigure(i, weight=1, uniform="kpi")



            box = self.card(kpi)

            box.grid(row=0, column=i, sticky="nsew", padx=4)



            top = tk.Frame(box, bg=accent, height=4)

            top.pack(fill="x")

            top.pack_propagate(False)



            self.text(

                box, title, 8, "bold", C["muted"]

            ).pack(anchor="w", padx=13, pady=(10, 1))



            value = self.text(

                box, "—", 20, "bold", C["dark"]

            )

            value.pack(anchor="w", padx=13)



            subtitle = self.text(

                box, sub, 7, "normal", C["muted"]

            )

            subtitle.pack(anchor="w", padx=13, pady=(0, 9))



            self.kpis[key] = (value, subtitle)



        # Main row 1: trend + production status

        row1 = tk.Frame(self.content, bg=C["page"])

        row1.pack(fill="both", expand=True, pady=(12, 0))

        self.row1 = row1

        row1.columnconfigure(0, weight=5)

        row1.columnconfigure(1, weight=3)

        row1.rowconfigure(0, weight=1)



        self.build_trend_card(row1)

        self.build_production_card(row1)



        # Main row 2: quality + inventory

        row2 = tk.Frame(self.content, bg=C["page"])

        row2.pack(fill="both", expand=True, pady=(12, 0))

        self.row2 = row2

        row2.columnconfigure(0, weight=4)

        row2.columnconfigure(1, weight=4)

        row2.columnconfigure(2, weight=3)

        row2.rowconfigure(0, weight=1)



        self.build_quality_card(row2)

        self.build_inventory_card(row2)

        self.build_batch_card(row2)



        # Bottom traceability

        trace = self.card(self.content)

        trace.pack(fill="both", expand=True, pady=(12, 0))

        self.trace_section = trace



        self.text(

            trace, "RECENT TRACEABILITY", 10, "bold", C["dark"]

        ).pack(anchor="w", padx=15, pady=(10, 4))



        self.build_trace_table(trace)



        footer = tk.Frame(self.content, bg=C["page"])

        footer.pack(fill="x", pady=(7, 0))



        self.source_label = self.text(

            footer,

            "Data: " + STATUS + "  •  Control: " + CONTROL,

            7, "normal", C["muted"], C["page"]

        )

        self.source_label.pack(side="left")



        self.text(

            footer,

            "LIVE • Auto refresh 250 ms",

            7, "bold", C["green"], C["page"]

        ).pack(side="right")



    # -----------------------------------------------------------------------

    # TREND CARD

    # -----------------------------------------------------------------------



    def build_trend_card(self, parent):

        box = self.card(parent)

        box.grid(row=0, column=0, sticky="nsew", padx=(0, 6))



        header = tk.Frame(box, bg=C["card"])

        header.pack(fill="x", padx=15, pady=(11, 0))



        self.text(

            header, "PRODUCTION TREND", 10, "bold", C["dark"]

        ).pack(side="left")



        self.text(

            header, "Accepted vs rejected", 7, "normal", C["muted"]

        ).pack(side="right")



        self.trend = tk.Canvas(

            box, bg=C["card"], highlightthickness=0

        )

        self.trend.pack(fill="both", expand=True, padx=8, pady=6)

        self.trend.bind("<Configure>", lambda e: self.draw_trend())



    # -----------------------------------------------------------------------

    # PRODUCTION PIPELINE CARD

    # -----------------------------------------------------------------------



    def build_production_card(self, parent):

        box = self.card(parent)

        box.grid(row=0, column=1, sticky="nsew", padx=(6, 0))



        header = tk.Frame(box, bg=C["card"])

        header.pack(fill="x", padx=15, pady=(11, 6))



        self.text(

            header, "LINE STATUS", 10, "bold", C["dark"]

        ).pack(side="left")



        self.line_summary = self.text(

            header, "5 stations", 7, "bold", C["blue"]

        )

        self.line_summary.pack(side="right")



        self.station_list = tk.Frame(box, bg=C["card"])

        self.station_list.pack(fill="both", expand=True, padx=12, pady=(0, 8))



        self.station_widgets = {}



        for key in STN_ORDER:

            row = tk.Frame(

                self.station_list,

                bg=C["card"],

                height=43,

            )

            row.pack(fill="x", pady=2)

            row.pack_propagate(False)



            dot = tk.Canvas(

                row, width=18, height=18,

                bg=C["card"], highlightthickness=0

            )

            dot.pack(side="left", padx=(3, 7))

            circle = dot.create_oval(

                4, 4, 14, 14, fill=C["muted"], outline=""

            )



            names = tk.Frame(row, bg=C["card"])

            names.pack(side="left", fill="both", expand=True)



            name = self.text(

                names, STN_NAME[key], 8, "bold", C["dark"]

            )

            name.pack(anchor="w")



            serial = self.text(

                names, "No active unit", 7, "normal", C["muted"]

            )

            serial.pack(anchor="w")



            state = self.text(

                row, "IDLE", 7, "bold", C["muted"]

            )

            state.pack(side="right", padx=5)



            self.station_widgets[key] = {

                "row": row,

                "dot": dot,

                "circle": circle,

                "serial": serial,

                "state": state,

            }



    # -----------------------------------------------------------------------

    # QUALITY CARD

    # -----------------------------------------------------------------------



    def build_quality_card(self, parent):

        box = self.card(parent)

        box.grid(row=0, column=0, sticky="nsew", padx=(0, 6))



        header = tk.Frame(box, bg=C["card"])

        header.pack(fill="x", padx=15, pady=(11, 0))



        self.text(

            header, "QUALITY ANALYSIS", 10, "bold", C["dark"]

        ).pack(side="left")



        self.quality_summary = self.text(

            header, "0 rejects", 7, "bold", C["red"]

        )

        self.quality_summary.pack(side="right")



        self.causes = tk.Canvas(

            box, bg=C["card"], highlightthickness=0

        )

        self.causes.pack(fill="both", expand=True, padx=8, pady=5)

        self.causes.bind("<Configure>", lambda e: self.draw_causes())



    # -----------------------------------------------------------------------

    # INVENTORY CARD

    # -----------------------------------------------------------------------



    def build_inventory_card(self, parent):

        box = self.card(parent)

        box.grid(row=0, column=1, sticky="nsew", padx=6)



        self.text(

            box, "COMPONENT INVENTORY", 10, "bold", C["dark"]

        ).pack(anchor="w", padx=15, pady=(11, 4))



        self.stock_widgets = {}



        for key, title in [

            ("cells", "Battery Cells"),

            ("bms", "BMS Boards"),

            ("covers", "Covers"),

            ("housings", "Housings"),

        ]:

            row = tk.Frame(box, bg=C["card"])

            row.pack(fill="x", padx=15, pady=5)



            self.text(

                row, title, 8, "bold", C["dark"]

            ).pack(anchor="w")



            line = tk.Frame(row, bg=C["card"])

            line.pack(fill="x", pady=(4, 0))



            bar = ttk.Progressbar(

                line,

                orient="horizontal",

                style="Dashboard.Horizontal.TProgressbar",

                maximum=100,

            )

            bar.pack(side="left", fill="x", expand=True)



            value = self.text(

                line, "—", 8, "bold", C["muted"]

            )

            value.pack(side="right", padx=(8, 0))



            self.stock_widgets[key] = (bar, value)



        self.stock_state = self.text(

            box, "Inventory status: waiting for telemetry",

            7, "normal", C["muted"]

        )

        self.stock_state.pack(anchor="w", padx=15, pady=(4, 8))



    # -----------------------------------------------------------------------

    # BATCH CARD

    # -----------------------------------------------------------------------



    def build_batch_card(self, parent):

        box = self.card(parent)

        box.grid(row=0, column=2, sticky="nsew", padx=(6, 0))



        self.text(

            box, "BATCH MONITORING", 10, "bold", C["dark"]

        ).pack(anchor="w", padx=15, pady=(11, 6))



        self.batch_name = self.text(

            box, "B001", 17, "bold", C["blue_dark"]

        )

        self.batch_name.pack(anchor="w", padx=15)



        self.batch_count = self.text(

            box, "0 / 10 units", 8, "normal", C["muted"]

        )

        self.batch_count.pack(anchor="w", padx=15, pady=(1, 7))



        self.batch_bar = ttk.Progressbar(

            box,

            orient="horizontal",

            style="Dashboard.Horizontal.TProgressbar",

            maximum=10,

        )

        self.batch_bar.pack(fill="x", padx=15, pady=(0, 11))



        self.variant_title = self.text(

            box, "VARIANT MIX", 7, "bold", C["muted"]

        )

        self.variant_title.pack(anchor="w", padx=15, pady=(0, 4))



        self.variant_labels = {}



        for v in ("A", "B"):

            row = tk.Frame(box, bg=C["card"])

            row.pack(fill="x", padx=15, pady=3)



            dot = self.text(

                row, "●", 11, "bold", VARIANT_COL[v]

            )

            dot.pack(side="left")



            label = self.text(

                row, "Variant %s" % v, 8, "normal", C["dark"]

            )

            label.pack(side="left", padx=7)



            self.variant_labels[v] = label



        self.last_event = self.text(

            box,

            "Last completed: —",

            7, "normal", C["muted"],

            wraplength=210,

            justify="left",

        )

        self.last_event.pack(anchor="w", padx=15, pady=(9, 10))



    # -----------------------------------------------------------------------

    # TRACEABILITY TABLE

    # -----------------------------------------------------------------------



    def build_trace_table(self, parent):

        cols = ("serial", "batch", "variant", "result", "reason", "cycle")



        self.tree = ttk.Treeview(

            parent,

            columns=cols,

            show="headings",

            height=6,

        )



        headings = {

            "serial": "SERIAL",

            "batch": "BATCH",

            "variant": "VARIANT",

            "result": "RESULT",

            "reason": "REJECT REASON",

            "cycle": "CYCLE TIME",

        }



        widths = {

            "serial": 155,

            "batch": 70,

            "variant": 75,

            "result": 90,

            "reason": 360,

            "cycle": 100,

        }



        for col in cols:

            self.tree.heading(col, text=headings[col])

            self.tree.column(

                col,

                width=widths[col],

                anchor="w",

                stretch=(col == "reason"),

            )



        self.tree.tag_configure(

            "ACCEPT",

            background=C["green_soft"],

            foreground="#15803d",

        )

        self.tree.tag_configure(

            "REJECT",

            background=C["red_soft"],

            foreground="#b91c1c",

        )



        self.tree.pack(

            fill="both",

            expand=True,

            padx=10,

            pady=(0, 10),

        )



    # -----------------------------------------------------------------------

    # POLLING / DATA

    # -----------------------------------------------------------------------



    def poll(self):

        try:

            stat = os.stat(STATUS)



            with open(STATUS, "r", encoding="utf-8") as f:

                data = json.load(f)



            age = time.time() - stat.st_mtime

            self.connection_age = age

            self.render(data, age)



        except FileNotFoundError:

            self.set_status("●  WAITING FOR SIMULATION", C["muted"])

        except (json.JSONDecodeError, PermissionError, OSError):

            # Atomic JSON replacement may briefly make the file unavailable.

            pass

        except Exception as exc:

            self.set_status("●  DASHBOARD ERROR", C["red"])

            self.source_label.config(text="Data source error: " + str(exc))



        self.after(250, self.poll)



    def set_status(self, label, color):

        self.status_pill.config(

            text=label,

            bg=color,

            fg=C["white"] if color != C["muted"] else C["dark"],

        )



    def render(self, d, age):

        self.data = d



        sim_time = safe_float(d.get("sim_time", 0))



        if self.last_sim_time >= 0 and sim_time < self.last_sim_time - 1:

            self.history.clear()



        self.last_sim_time = sim_time



        running = bool(d.get("running", False))

        refilling = bool(d.get("refilling", False))

        live = running and age < 4



        if not live:

            self.set_status("●  SIMULATION OFFLINE / PAUSED", C["red"])

        elif refilling:

            self.set_status("●  REPLENISHING", C["orange"])

        else:

            self.set_status("●  LIVE SIMULATION", C["green"])



        self.clock_label.config(text="SIM " + mmss(sim_time))



        good = int(d.get("good", 0))

        rejected = int(d.get("rejected", 0))

        wip = int(d.get("wip", 0))

        finished = good + rejected



        self.set_kpi("good", str(good), "Accepted production")

        self.set_kpi("rejected", str(rejected), "Quality rejects")

        self.set_kpi(

            "rej_rate",

            "%.1f%%" % safe_float(d.get("rej_rate")),

            "Finished units",

        )

        self.set_kpi("wip", str(wip), "Units on line")

        self.set_kpi(

            "throughput",

            "%.1f /h" % safe_float(d.get("throughput")),

            "Units / hour",

        )

        self.set_kpi(

            "avg_cycle",

            "%.1f s" % safe_float(d.get("avg_cycle")),

            "Feed to decision",

        )



        if not self.history or sim_time - self.history[-1][0] >= 1.5:

            self.history.append((sim_time, good, rejected))

            self.history = self.history[-500:]



        self.update_stations(d.get("stations", {}))

        self.update_inventory(d)

        self.update_batch(d)

        self.update_traceability(d)
        self.update_plc_state(d)



        self.quality_summary.config(

            text="%d rejects / %d finished" % (rejected, finished)

        )



        self.draw_trend()

        self.draw_causes()



    def set_kpi(self, key, value, subtitle):

        if key in self.kpis:

            value_label, subtitle_label = self.kpis[key]

            value_label.config(text=value)

            subtitle_label.config(text=subtitle)



    # -----------------------------------------------------------------------

    # STATION UPDATE

    # -----------------------------------------------------------------------



    def update_stations(self, stations):

        active = 0



        for key in STN_ORDER:

            s = stations.get(key, {})



            state = s.get("state", "idle")

            if state not in STATE_COL:

                state = "idle"



            color = STATE_COL[state]



            if state == "busy":

                active += 1



            widget = self.station_widgets[key]



            widget["dot"].itemconfigure(

                widget["circle"], fill=color

            )



            widget["serial"].config(

                text=s.get("serial") or "No active unit",

                fg=C["dark"] if s.get("serial") else C["muted"],

            )



            widget["state"].config(

                text=STATE_TXT[state],

                fg=color,

            )



        self.line_summary.config(

            text="%d / 5 active" % active

        )



    # -----------------------------------------------------------------------

    # INVENTORY UPDATE

    # -----------------------------------------------------------------------



    def update_inventory(self, d):

        stock = d.get("stock", {})

        full = d.get("stock_full", {})



        low_count = 0



        for key, (bar, value_label) in self.stock_widgets.items():

            current = safe_float(stock.get(key, 0))

            maximum = max(1, safe_float(full.get(key, 100)))



            bar.configure(

                maximum=maximum,

                value=max(0, min(current, maximum)),

            )



            value_label.config(

                text="%d / %d" % (current, maximum),

                fg=C["red"] if current <= maximum * 0.2 else C["muted"],

            )



            if current <= maximum * 0.2:

                low_count += 1



        if low_count:

            self.stock_state.config(

                text="Inventory alert: %d component stock level(s) low"

                % low_count,

                fg=C["red"],

            )

        else:

            self.stock_state.config(

                text="Inventory status: healthy",

                fg=C["green"],

            )



    # -----------------------------------------------------------------------

    # BATCH UPDATE

    # -----------------------------------------------------------------------



    def update_batch(self, d):

        batch = d.get("batch", "B001")

        count = int(d.get("batch_count", 0))

        size = max(1, int(d.get("batch_size", 10)))



        self.batch_name.config(text=batch)

        self.batch_count.config(

            text="%d / %d units" % (count, size)

        )

        self.batch_bar.configure(

            maximum=size,

            value=min(count, size),

        )



        variants = d.get("variants", {})



        for v in ("A", "B"):

            item = variants.get(v, {})

            name = item.get("name", "Variant " + v)

            good = int(item.get("good", 0))

            reject = int(item.get("rej", 0))



            self.variant_labels[v].config(

                text="Variant %s  •  %s  •  %d good / %d reject"

                % (v, name, good, reject)

            )



        self.last_event.config(

            text="Last completed:\n%s\n%s"

            % (

                d.get("last_serial", "—"),

                d.get("last_result", "—"),

            )

        )



    # -----------------------------------------------------------------------

    # TRACEABILITY UPDATE

    # -----------------------------------------------------------------------



    def update_traceability(self, d):

        self.tree.delete(*self.tree.get_children())



        for item in d.get("recent", []):

            result = item.get("result", "-")

            reasons = item.get("reasons", "")



            if isinstance(reasons, list):

                reasons = ", ".join(

                    CAUSE.get(x, x) for x in reasons

                )

            elif reasons:

                reasons = str(reasons).replace(";", ", ")



            self.tree.insert(

                "",

                "end",

                tags=(result,),

                values=(

                    item.get("serial", "-"),

                    item.get("batch", "-"),

                    item.get("variant", "-"),

                    result,

                    reasons or "-",

                    "%.1f s" % safe_float(item.get("cycle", 0)),

                ),

            )



    # -----------------------------------------------------------------------

    # PRODUCTION TREND

    # -----------------------------------------------------------------------



    def draw_trend(self):

        cv = self.trend

        cv.delete("all")



        w = max(cv.winfo_width(), 400)

        h = max(cv.winfo_height(), 180)



        if len(self.history) < 2:

            cv.create_text(

                w / 2,

                h / 2,

                text="Waiting for production data...",

                font=font(9),

                fill=C["muted"],

            )

            return



        left = 42

        right = 18

        top = 28

        bottom = 28



        points = self.history

        t0 = points[0][0]

        t1 = max(points[-1][0], t0 + 1)



        ymax = max(

            5,

            max(

                max(p[1], p[2])

                for p in points

            ) * 1.15,

        )



        def X(t):

            return (

                left

                + (t - t0) / (t1 - t0)

                * (w - left - right)

            )



        def Y(v):

            return (

                h - bottom

                - v / ymax

                * (h - top - bottom)

            )



        # Grid

        for i in range(5):

            value = ymax * i / 4

            y = Y(value)



            cv.create_line(

                left, y, w - right, y,

                fill=C["chart_grid"]

            )



            cv.create_text(

                left - 7,

                y,

                text=str(int(value)),

                anchor="e",

                font=font(7),

                fill=C["muted"],

            )



        # Lines

        accepted = []

        rejected = []



        for p in points:

            accepted.extend([X(p[0]), Y(p[1])])

            rejected.extend([X(p[0]), Y(p[2])])



        cv.create_line(

            *accepted,

            fill=C["blue"],

            width=2,

            smooth=True,

        )



        cv.create_line(

            *rejected,

            fill=C["red"],

            width=2,

            smooth=True,

        )



        # End dots

        for p, color, index in (

            (points[-1], C["blue"], 1),

            (points[-1], C["red"], 2),

        ):

            x = X(p[0])

            y = Y(p[index])



            cv.create_oval(

                x - 4, y - 4, x + 4, y + 4,

                fill=color, outline=C["white"], width=2

            )



        # Legend

        lx = max(left + 5, w - 190)



        cv.create_line(

            lx, 13, lx + 18, 13,

            fill=C["blue"], width=3

        )

        cv.create_text(

            lx + 24, 13,

            text="Accepted",

            anchor="w",

            font=font(7),

            fill=C["muted"],

        )



        cv.create_line(

            lx + 86, 13, lx + 104, 13,

            fill=C["red"], width=3

        )

        cv.create_text(

            lx + 110, 13,

            text="Rejected",

            anchor="w",

            font=font(7),

            fill=C["muted"],

        )



    # -----------------------------------------------------------------------

    # QUALITY BAR CHART

    # -----------------------------------------------------------------------



    def draw_causes(self):

        cv = self.causes

        cv.delete("all")



        w = max(cv.winfo_width(), 360)

        h = max(cv.winfo_height(), 150)



        causes = self.data.get("causes", {}) if self.data else {}



        items = sorted(

            causes.items(),

            key=lambda x: -safe_float(x[1])

        )



        if not items or max(safe_float(v) for _, v in items) <= 0:

            cv.create_text(

                w / 2,

                h / 2,

                text="✓  No rejection causes recorded",

                font=font(9, "bold"),

                fill=C["green"],

            )

            return



        maximum = max(

            safe_float(v) for _, v in items

        ) or 1



        row_h = max(

            25,

            min(35, (h - 8) / max(1, len(items)))

        )



        for i, (key, value) in enumerate(items):

            amount = safe_float(value)

            y = 6 + i * row_h



            cv.create_text(

                8,

                y + row_h / 2,

                text=CAUSE.get(key, key),

                anchor="w",

                font=font(7),

                fill=C["dark"],

            )



            bar_x = min(185, w * 0.48)

            bar_w = max(80, w - bar_x - 34)



            cv.create_rectangle(

                bar_x,

                y + 7,

                bar_x + bar_w,

                y + row_h - 7,

                fill="#f0f3f7",

                outline="",

            )



            fill_w = bar_w * amount / maximum



            cv.create_rectangle(

                bar_x,

                y + 7,

                bar_x + fill_w,

                y + row_h - 7,

                fill=C["red"],

                outline="",

            )



            cv.create_text(

                bar_x + bar_w + 7,

                y + row_h / 2,

                text=str(int(amount)),

                anchor="w",

                font=font(7, "bold"),

                fill=C["dark"],

            )





if __name__ == "__main__":

    Dashboard().mainloop()
