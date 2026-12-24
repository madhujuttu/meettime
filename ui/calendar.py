"""
Advanced Calendar view for MeetTime V2.
Supports Monthly Calendar grid, Weekly Agenda view, and Daily Timeline schedule,
with platform labels, status badges, and clickable meeting actions.
"""
import calendar
import customtkinter as ctk
from datetime import datetime, date, timedelta
from typing import Optional, Callable, Dict, List

from database.models import Meeting
from database.database import DatabaseManager
from services.browser_service import BrowserService


class CalendarView(ctk.CTkFrame):
    def __init__(
        self,
        parent,
        db: DatabaseManager,
        on_navigate: Callable[[str, Optional[Meeting]], None],
        on_meeting_action: Callable[[str, Meeting], None],
        on_open_prep: Optional[Callable[[Meeting], None]] = None
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.on_navigate = on_navigate
        self.on_meeting_action = on_meeting_action
        self.on_open_prep = on_open_prep

        today = date.today()
        self.current_year = today.year
        self.current_month = today.month
        self.selected_date = today
        self.view_mode = "Month"  # "Month", "Week", "Day"

        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        # Top Controls Bar: View Mode Switcher, Navigation, and Jump to Today
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=24, pady=(20, 14))

        left_nav = ctk.CTkFrame(top_bar, fg_color="transparent")
        left_nav.pack(side="left")

        prev_btn = ctk.CTkButton(
            left_nav,
            text="◀",
            width=36,
            height=32,
            font=ctk.CTkFont(size=12),
            fg_color=("#EEF2F6", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=self._on_prev
        )
        prev_btn.pack(side="left")

        self.calendar_title_lbl = ctk.CTkLabel(
            left_nav,
            text="",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        self.calendar_title_lbl.pack(side="left", padx=16)

        next_btn = ctk.CTkButton(
            left_nav,
            text="▶",
            width=36,
            height=32,
            font=ctk.CTkFont(size=12),
            fg_color=("#EEF2F6", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=self._on_next
        )
        next_btn.pack(side="left")

        today_btn = ctk.CTkButton(
            left_nav,
            text="Today",
            height=32,
            width=65,
            font=ctk.CTkFont(size=12),
            fg_color=("#E0E7FF", "#1E1B4B"),
            text_color=("#4F46E5", "#A5B4FC"),
            hover_color=("#C7D2FE", "#312E81"),
            command=self._jump_today
        )
        today_btn.pack(side="left", padx=12)

        # Right View Mode Segmented Button (Month / Week / Day)
        self.view_segmented = ctk.CTkSegmentedButton(
            top_bar,
            values=["Month", "Week", "Day"],
            height=32,
            font=ctk.CTkFont(size=12),
            command=self._on_view_mode_changed
        )
        self.view_segmented.set("Month")
        self.view_segmented.pack(side="right")

        # Container Area for Active Calendar View Mode
        self.content_container = ctk.CTkFrame(self, fg_color="transparent")
        self.content_container.pack(fill="both", expand=True, padx=24, pady=(0, 16))

    def _on_view_mode_changed(self, mode: str):
        self.view_mode = mode
        self.refresh_data()

    def _on_prev(self):
        if self.view_mode == "Month":
            if self.current_month == 1:
                self.current_month = 12
                self.current_year -= 1
            else:
                self.current_month -= 1
        elif self.view_mode == "Week":
            self.selected_date -= timedelta(days=7)
            self.current_year = self.selected_date.year
            self.current_month = self.selected_date.month
        elif self.view_mode == "Day":
            self.selected_date -= timedelta(days=1)
            self.current_year = self.selected_date.year
            self.current_month = self.selected_date.month
        self.refresh_data()

    def _on_next(self):
        if self.view_mode == "Month":
            if self.current_month == 12:
                self.current_month = 1
                self.current_year += 1
            else:
                self.current_month += 1
        elif self.view_mode == "Week":
            self.selected_date += timedelta(days=7)
            self.current_year = self.selected_date.year
            self.current_month = self.selected_date.month
        elif self.view_mode == "Day":
            self.selected_date += timedelta(days=1)
            self.current_year = self.selected_date.year
            self.current_month = self.selected_date.month
        self.refresh_data()

    def _jump_today(self):
        today = date.today()
        self.current_year = today.year
        self.current_month = today.month
        self.selected_date = today
        self.refresh_data()

    def refresh_data(self):
        """Re-render active calendar view mode."""
        for w in self.content_container.winfo_children():
            w.destroy()

        if self.view_mode == "Month":
            self._render_month_view()
        elif self.view_mode == "Week":
            self._render_week_view()
        elif self.view_mode == "Day":
            self._render_day_view()

    # ================= 1. MONTH VIEW =================

    def _render_month_view(self):
        month_name = calendar.month_name[self.current_month]
        self.calendar_title_lbl.configure(text=f"{month_name} {self.current_year}")

        # Two-column layout: Left = Grid, Right = Day meetings
        self.content_container.columnconfigure(0, weight=3)
        self.content_container.columnconfigure(1, weight=2)
        self.content_container.rowconfigure(0, weight=1)

        cal_card = ctk.CTkFrame(
            self.content_container,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=16,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        cal_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        inner = ctk.CTkFrame(cal_card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=16, pady=16)

        # Weekdays header row
        weekdays_frame = ctk.CTkFrame(inner, fg_color="transparent")
        weekdays_frame.pack(fill="x", pady=(0, 8))
        weekdays_frame.columnconfigure(tuple(range(7)), weight=1, uniform="m_col")

        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for col_idx, d_name in enumerate(day_names):
            ctk.CTkLabel(
                weekdays_frame,
                text=d_name,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=("#64748B", "#94A3B8")
            ).grid(row=0, column=col_idx, sticky="ew")

        # Days Grid
        grid_frame = ctk.CTkFrame(inner, fg_color="transparent")
        grid_frame.pack(fill="both", expand=True)
        grid_frame.columnconfigure(tuple(range(7)), weight=1, uniform="m_col")

        all_meetings = self.db.get_all_meetings()
        meetings_by_date: Dict[str, List[Meeting]] = {}
        for m in all_meetings:
            meetings_by_date.setdefault(m.meeting_date, []).append(m)

        cal_matrix = calendar.monthcalendar(self.current_year, self.current_month)
        today = date.today()

        for row_idx, week in enumerate(cal_matrix):
            grid_frame.rowconfigure(row_idx, weight=1)
            for col_idx, day_num in enumerate(week):
                if day_num == 0:
                    ctk.CTkFrame(grid_frame, fg_color="transparent").grid(row=row_idx, column=col_idx, padx=2, pady=2, sticky="nsew")
                    continue

                cell_date = date(self.current_year, self.current_month, day_num)
                date_str = cell_date.strftime("%Y-%m-%d")
                day_meetings = meetings_by_date.get(date_str, [])
                has_meetings = bool(day_meetings)
                is_selected = cell_date == self.selected_date
                is_today = cell_date == today

                if is_selected:
                    btn_fg = ("#2563EB", "#3B82F6")
                    btn_tc = "#FFFFFF"
                elif is_today:
                    btn_fg = ("#DBEAFE", "#1E1B4B")
                    btn_tc = ("#1D4ED8", "#93C5FD")
                elif has_meetings:
                    btn_fg = ("#F0FDF4", "#064E3B")
                    btn_tc = ("#15803D", "#34D399")
                else:
                    btn_fg = ("#F8FAFC", "#0F172A")
                    btn_tc = ("#0F172A", "#F8FAFC")

                # Build cell label
                cell_text = str(day_num)
                if has_meetings:
                    # Platform icon summary
                    icons = set(m.platform_icon() for m in day_meetings)
                    cell_text += f"\n{' '.join(icons)} {len(day_meetings)}"

                day_btn = ctk.CTkButton(
                    grid_frame,
                    text=cell_text,
                    font=ctk.CTkFont(size=11, weight="bold" if (is_selected or is_today) else "normal"),
                    fg_color=btn_fg,
                    text_color=btn_tc,
                    hover_color=("#93C5FD", "#4338CA"),
                    corner_radius=8,
                    command=lambda d=cell_date: self._select_date(d)
                )
                day_btn.grid(row=row_idx, column=col_idx, padx=2, pady=2, sticky="nsew")

        # Right Panel: Selected Day Details
        self._render_selected_day_panel(meetings_by_date)

    def _select_date(self, cell_date: date):
        self.selected_date = cell_date
        self.refresh_data()

    def _render_selected_day_panel(self, meetings_by_date: Dict[str, List[Meeting]]):
        panel_card = ctk.CTkFrame(
            self.content_container,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=16,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        panel_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        inner = ctk.CTkFrame(panel_card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=18, pady=16)

        date_str = self.selected_date.strftime("%Y-%m-%d")
        friendly = self.selected_date.strftime("%A, %b %d, %Y")

        ctk.CTkLabel(inner, text=friendly, font=ctk.CTkFont(size=17, weight="bold"), text_color=("#0F172A", "#F8FAFC")).pack(anchor="w")

        day_meetings = meetings_by_date.get(date_str, [])
        ctk.CTkLabel(
            inner,
            text=f"{len(day_meetings)} meeting(s) scheduled for this day",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w", pady=(2, 10))

        # Quick Add Button
        ctk.CTkButton(
            inner,
            text="+ Schedule on This Day",
            font=ctk.CTkFont(size=12, weight="bold"),
            height=34,
            fg_color=("#2563EB", "#3B82F6"),
            command=lambda: self.on_navigate("Add Meeting", Meeting(meeting_date=date_str, meeting_time="09:00"))
        ).pack(fill="x", pady=(0, 10))

        # Meetings scroll
        scroll = ctk.CTkScrollableFrame(inner, fg_color="transparent")
        scroll.pack(fill="both", expand=True)

        if not day_meetings:
            ctk.CTkLabel(scroll, text="No meetings on this day.", font=ctk.CTkFont(size=12), text_color=("#64748B", "#94A3B8"), pady=20).pack()
            return

        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")

        for m in sorted(day_meetings, key=lambda x: x.meeting_time):
            self._render_meeting_mini_card(scroll, m, time_fmt)

    # ================= 2. WEEK VIEW =================

    def _render_week_view(self):
        # Calculate Monday of current week
        start_of_week = self.selected_date - timedelta(days=self.selected_date.weekday())
        end_of_week = start_of_week + timedelta(days=6)

        title_str = f"Week of {start_of_week.strftime('%b %d')} – {end_of_week.strftime('%b %d, %Y')}"
        self.calendar_title_lbl.configure(text=title_str)

        card = ctk.CTkFrame(
            self.content_container,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=16,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        card.pack(fill="both", expand=True)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=14, pady=14)

        # 7-column layout for days of the week
        inner.columnconfigure(tuple(range(7)), weight=1, uniform="w_col")
        inner.rowconfigure(0, weight=1)

        all_meetings = self.db.get_all_meetings()
        meetings_by_date: Dict[str, List[Meeting]] = {}
        for m in all_meetings:
            meetings_by_date.setdefault(m.meeting_date, []).append(m)

        today = date.today()
        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")

        for i in range(7):
            d = start_of_week + timedelta(days=i)
            d_str = d.strftime("%Y-%m-%d")
            is_today = d == today
            is_sel = d == self.selected_date

            col_frame = ctk.CTkFrame(
                inner,
                fg_color=("#F8FAFC", "#0F172A") if not is_today else ("#EFF6FF", "#172554"),
                corner_radius=10,
                border_width=1 if is_sel else 0,
                border_color=("#3B82F6", "#60A5FA")
            )
            col_frame.grid(row=0, column=i, sticky="nsew", padx=3, pady=2)

            # Day Header
            d_header = ctk.CTkFrame(col_frame, fg_color="transparent")
            d_header.pack(fill="x", padx=8, pady=(8, 6))

            ctk.CTkLabel(
                d_header,
                text=d.strftime("%a"),
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=("#1D4ED8", "#93C5FD") if is_today else ("#64748B", "#94A3B8")
            ).pack()

            ctk.CTkLabel(
                d_header,
                text=d.strftime("%d"),
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color=("#0F172A", "#F8FAFC")
            ).pack()

            # Column meetings scroll
            m_scroll = ctk.CTkScrollableFrame(col_frame, fg_color="transparent")
            m_scroll.pack(fill="both", expand=True, padx=4, pady=(0, 6))

            day_m_list = meetings_by_date.get(d_str, [])
            for m in sorted(day_m_list, key=lambda x: x.meeting_time):
                m_box = ctk.CTkFrame(m_scroll, fg_color=("#FFFFFF", "#1E293B"), corner_radius=6)
                m_box.pack(fill="x", pady=3)

                b_inner = ctk.CTkFrame(m_box, fg_color="transparent")
                b_inner.pack(fill="x", padx=6, pady=6)

                ctk.CTkLabel(
                    b_inner,
                    text=f"{m.platform_icon()} {m.meeting_name}",
                    font=ctk.CTkFont(size=11, weight="bold"),
                    text_color=("#0F172A", "#F8FAFC"),
                    wraplength=100
                ).pack(anchor="w")

                ctk.CTkLabel(
                    b_inner,
                    text=m.formatted_time(time_fmt),
                    font=ctk.CTkFont(size=10),
                    text_color=("#2563EB", "#60A5FA")
                ).pack(anchor="w")

                # Action buttons
                act_row = ctk.CTkFrame(b_inner, fg_color="transparent")
                act_row.pack(fill="x", pady=(4, 0))

                ctk.CTkButton(
                    act_row,
                    text="🚀",
                    width=24,
                    height=20,
                    font=ctk.CTkFont(size=10),
                    fg_color=("#2563EB", "#3B82F6"),
                    command=lambda mtg=m: self.on_meeting_action("open", mtg)
                ).pack(side="left", padx=(0, 2))

                if self.on_open_prep:
                    ctk.CTkButton(
                        act_row,
                        text="📝",
                        width=24,
                        height=20,
                        font=ctk.CTkFont(size=10),
                        fg_color=("#EDE9FE", "#312E81"),
                        text_color=("#6D28D9", "#C4B5FD"),
                        command=lambda mtg=m: self.on_open_prep(mtg)
                    ).pack(side="left")

    # ================= 3. DAY VIEW =================

    def _render_day_view(self):
        friendly = self.selected_date.strftime("%A, %B %d, %Y")
        self.calendar_title_lbl.configure(text=friendly)

        card = ctk.CTkFrame(
            self.content_container,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=16,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        card.pack(fill="both", expand=True)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=20, pady=16)

        date_str = self.selected_date.strftime("%Y-%m-%d")
        meetings = self.db.get_meetings_by_date(date_str)

        # Header with Add Meeting button
        top = ctk.CTkFrame(inner, fg_color="transparent")
        top.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            top,
            text=f"Daily Schedule ({len(meetings)} meetings)",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(side="left")

        ctk.CTkButton(
            top,
            text="+ Add Meeting for This Day",
            font=ctk.CTkFont(size=12, weight="bold"),
            height=32,
            fg_color=("#2563EB", "#3B82F6"),
            command=lambda: self.on_navigate("Add Meeting", Meeting(meeting_date=date_str, meeting_time="09:00"))
        ).pack(side="right")

        scroll = ctk.CTkScrollableFrame(inner, fg_color="transparent")
        scroll.pack(fill="both", expand=True)

        if not meetings:
            ctk.CTkLabel(
                scroll,
                text="No meetings scheduled for this day.",
                font=ctk.CTkFont(size=14),
                text_color=("#64748B", "#94A3B8"),
                pady=30
            ).pack()
            return

        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")

        for m in sorted(meetings, key=lambda x: x.meeting_time):
            self._render_meeting_detailed_card(scroll, m, time_fmt)

    # --- CARD RENDER HELPERS ---

    def _render_meeting_mini_card(self, parent, m: Meeting, time_fmt: str):
        card = ctk.CTkFrame(
            parent,
            fg_color=("#F8FAFC", "#0F172A"),
            corner_radius=10,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        card.pack(fill="x", pady=4)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=10)

        t_row = ctk.CTkFrame(inner, fg_color="transparent")
        t_row.pack(fill="x")

        ctk.CTkLabel(
            t_row,
            text=f"{m.platform_icon()} {m.meeting_name}",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(side="left")

        dur_str = f"({m.duration_minutes}m)" if m.has_fixed_duration() else "(No fixed end time)"
        ctk.CTkLabel(
            t_row,
            text=f"{m.formatted_time(time_fmt)} {dur_str}",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#2563EB", "#60A5FA")
        ).pack(side="right")

        b_row = ctk.CTkFrame(inner, fg_color="transparent")
        b_row.pack(fill="x", pady=(6, 0))

        ctk.CTkButton(
            b_row,
            text="🚀 Join",
            width=65,
            height=26,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            command=lambda mtg=m: self.on_meeting_action("open", mtg)
        ).pack(side="left", padx=(0, 6))

        if self.on_open_prep:
            ctk.CTkButton(
                b_row,
                text="📝 Prep",
                width=65,
                height=26,
                font=ctk.CTkFont(size=11),
                fg_color=("#EDE9FE", "#312E81"),
                text_color=("#6D28D9", "#C4B5FD"),
                command=lambda mtg=m: self.on_open_prep(mtg)
            ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            b_row,
            text="Edit",
            width=50,
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            command=lambda mtg=m: self.on_navigate("Add Meeting", mtg)
        ).pack(side="left")

    def _render_meeting_detailed_card(self, parent, m: Meeting, time_fmt: str):
        card = ctk.CTkFrame(
            parent,
            fg_color=("#F8FAFC", "#0F172A"),
            corner_radius=12,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        card.pack(fill="x", pady=6)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)

        # Top Row
        t_row = ctk.CTkFrame(inner, fg_color="transparent")
        t_row.pack(fill="x")

        ctk.CTkLabel(
            t_row,
            text=f"{m.platform_icon()} {m.meeting_name}",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(side="left")

        # Time range
        if m.has_fixed_duration():
            time_span = f"⏰ {m.formatted_time(time_fmt)} – {m.formatted_end_time(time_fmt)} ({m.duration_minutes}m)"
        else:
            time_span = f"⏰ {m.formatted_time(time_fmt)} (No fixed end time)"
        ctk.CTkLabel(
            t_row,
            text=time_span,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#2563EB", "#60A5FA")
        ).pack(side="right")

        # Details
        sub_str = f"Platform: {m.platform_display_name()}   •   Priority: {m.priority.capitalize()}   •   Link: {m.meet_url}"
        ctk.CTkLabel(inner, text=sub_str, font=ctk.CTkFont(size=11), text_color=("#64748B", "#94A3B8")).pack(anchor="w", pady=(4, 8))

        # Action Buttons
        btn_row = ctk.CTkFrame(inner, fg_color="transparent")
        btn_row.pack(fill="x")

        ctk.CTkButton(
            btn_row,
            text="🚀 Open Meeting Now",
            height=30,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            command=lambda mtg=m: self.on_meeting_action("open", mtg)
        ).pack(side="left", padx=(0, 8))

        if self.on_open_prep:
            ctk.CTkButton(
                btn_row,
                text="📝 Preparation Workspace",
                height=30,
                font=ctk.CTkFont(size=12),
                fg_color=("#EDE9FE", "#312E81"),
                text_color=("#6D28D9", "#C4B5FD"),
                command=lambda mtg=m: self.on_open_prep(mtg)
            ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row,
            text="✏️ Edit",
            width=65,
            height=30,
            font=ctk.CTkFont(size=12),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            command=lambda mtg=m: self.on_navigate("Add Meeting", mtg)
        ).pack(side="left")
