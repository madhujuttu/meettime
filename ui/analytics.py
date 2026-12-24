"""
Meeting Analytics Dashboard for MeetTime V2.
Displays detailed statistics on scheduled, launched, attended, missed, and cancelled meetings,
platform distribution breakdown, weekly activity charts, and attendance management.
"""
import customtkinter as ctk
from datetime import datetime, date
from typing import Dict, Any, Callable, Optional
from database.database import DatabaseManager
from database.models import Meeting


class AnalyticsView(ctk.CTkFrame):
    def __init__(
        self,
        parent,
        db: DatabaseManager,
        on_navigate: Optional[Callable[[str, Optional[Meeting]], None]] = None
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.on_navigate = on_navigate

        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=24, pady=20)

        # Header Section
        header = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        header.pack(fill="x", pady=(0, 20))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left")

        ctk.CTkLabel(
            title_col,
            text="Meeting Analytics & Attendance",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="Comprehensive insights, attendance tracking, and platform metrics",
            font=ctk.CTkFont(size=13),
            text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w", pady=(2, 0))

        refresh_btn = ctk.CTkButton(
            header,
            text="🔄 Refresh Stats",
            width=110,
            height=34,
            font=ctk.CTkFont(size=12),
            fg_color=("#EEF2F6", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#E2E8F0", "#475569"),
            command=self.refresh_data
        )
        refresh_btn.pack(side="right")

        # Top 4 Primary Metric Cards
        self.metrics_grid1 = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.metrics_grid1.pack(fill="x", pady=(0, 16))
        self.metrics_grid1.columnconfigure((0, 1, 2, 3), weight=1, uniform="m1")

        self.card_total = self._create_stat_card(self.metrics_grid1, 0, "Total Scheduled", "0", "📅", ("#2563EB", "#3B82F6"))
        self.card_launched = self._create_stat_card(self.metrics_grid1, 1, "Links Launched", "0", "🚀", ("#06B6D4", "#0891B2"))
        self.card_attended = self._create_stat_card(self.metrics_grid1, 2, "Verified Attended", "0", "✅", ("#10B981", "#059669"))
        self.card_missed = self._create_stat_card(self.metrics_grid1, 3, "Missed / Cancelled", "0", "⚠️", ("#EF4444", "#DC2626"))

        # Secondary 2 Metric Cards (Total Hours & Attendance Rate)
        self.metrics_grid2 = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.metrics_grid2.pack(fill="x", pady=(0, 20))
        self.metrics_grid2.columnconfigure((0, 1), weight=1, uniform="m2")

        self.card_hours = self._create_stat_card(self.metrics_grid2, 0, "Total Scheduled Hours", "0.0 hrs", "⏱️", ("#8B5CF6", "#7C3AED"))
        self.card_rate = self._create_stat_card(self.metrics_grid2, 1, "Attendance Rate", "0.0%", "📈", ("#F59E0B", "#D97706"))

        # Two-Column Section: Platform Breakdown & Weekly Trends
        charts_row = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        charts_row.pack(fill="x", pady=(0, 20))
        charts_row.columnconfigure((0, 1), weight=1, uniform="charts")

        # Left Column: Platform Breakdown Card
        self.platform_card = ctk.CTkFrame(
            charts_row,
            corner_radius=14,
            fg_color=("#FFFFFF", "#1E293B"),
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        self.platform_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        p_inner = ctk.CTkFrame(self.platform_card, fg_color="transparent")
        p_inner.pack(fill="both", expand=True, padx=20, pady=18)

        ctk.CTkLabel(
            p_inner,
            text="Platform Distribution",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w", pady=(0, 4))

        ctk.CTkLabel(
            p_inner,
            text="Breakdown of meetings by platform",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w", pady=(0, 16))

        self.platform_items_frame = ctk.CTkFrame(p_inner, fg_color="transparent")
        self.platform_items_frame.pack(fill="both", expand=True)

        # Right Column: Weekly Activity Schedule Card
        self.weekly_card = ctk.CTkFrame(
            charts_row,
            corner_radius=14,
            fg_color=("#FFFFFF", "#1E293B"),
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        self.weekly_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        w_inner = ctk.CTkFrame(self.weekly_card, fg_color="transparent")
        w_inner.pack(fill="both", expand=True, padx=20, pady=18)

        ctk.CTkLabel(
            w_inner,
            text="Weekly Activity (Current Week)",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w", pady=(0, 4))

        self.lbl_weekly_sub = ctk.CTkLabel(
            w_inner,
            text="Scheduled distribution Monday through Sunday",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        )
        self.lbl_weekly_sub.pack(anchor="w", pady=(0, 16))

        self.weekly_bars_frame = ctk.CTkFrame(w_inner, fg_color="transparent")
        self.weekly_bars_frame.pack(fill="both", expand=True)

        # Section: Attendance Verification Log
        att_section = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        att_section.pack(fill="x", pady=(10, 10))

        ctk.CTkLabel(
            att_section,
            text="Attendance Verification & Status Log",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(side="left")

        ctk.CTkLabel(
            att_section,
            text="— Verify actual attendance for past and current meetings",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(side="left", padx=8)

        # Attendance Table Container
        self.attendance_list_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.attendance_list_frame.pack(fill="x", pady=(0, 20))

    def _create_stat_card(self, parent, col, title, value, icon, color_tuple) -> ctk.CTkLabel:
        card = ctk.CTkFrame(
            parent,
            corner_radius=14,
            fg_color=("#FFFFFF", "#1E293B"),
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        card.grid(row=0, column=col, padx=6, pady=4, sticky="nsew")

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=16, pady=14)

        top_row = ctk.CTkFrame(inner, fg_color="transparent")
        top_row.pack(fill="x")

        lbl_title = ctk.CTkLabel(
            top_row,
            text=title,
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        )
        lbl_title.pack(side="left")

        lbl_icon = ctk.CTkLabel(top_row, text=icon, font=ctk.CTkFont(size=16))
        lbl_icon.pack(side="right")

        lbl_val = ctk.CTkLabel(
            inner,
            text=value,
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        lbl_val.pack(anchor="w", pady=(8, 0))

        return lbl_val

    def refresh_data(self):
        """Fetch updated analytics from SQLite and re-render."""
        data = self.db.get_analytics_data()

        # Update primary metrics
        self.card_total.configure(text=str(data["total_scheduled"]))
        self.card_launched.configure(text=str(data["launched"]))
        self.card_attended.configure(text=str(data["attended"]))

        missed_or_cancelled = data["missed"] + data["cancelled"]
        self.card_missed.configure(text=f"{missed_or_cancelled} ({data['missed']} missed, {data['cancelled']} cancelled)")

        self.card_hours.configure(text=f"{data['total_hours']} hours")
        self.card_rate.configure(text=f"{data['attendance_rate']}%")

        # Render Platform Distribution
        self._render_platform_bars(data["platform_dist"], data["total_scheduled"])

        # Render Weekly Chart
        self._render_weekly_chart(data["weekly_stats"])

        # Render Attendance Management List
        self._render_attendance_list()

    def _render_platform_bars(self, platform_dist: Dict[str, int], total: int):
        for w in self.platform_items_frame.winfo_children():
            w.destroy()

        platforms_info = [
            ("google_meet", "Google Meet", "📹", ("#4285F4", "#2563EB")),
            ("zoom", "Zoom", "🔵", ("#2D8CFF", "#1D4ED8")),
            ("teams", "Microsoft Teams", "👥", ("#5B5FC7", "#4338CA")),
            ("custom", "Web Meetings", "🔗", ("#10B981", "#059669"))
        ]

        safe_total = max(1, total)

        for key, name, icon, colors in platforms_info:
            count = platform_dist.get(key, 0)
            fraction = count / safe_total
            percent = int(round(fraction * 100))

            row = ctk.CTkFrame(self.platform_items_frame, fg_color="transparent")
            row.pack(fill="x", pady=6)

            info_row = ctk.CTkFrame(row, fg_color="transparent")
            info_row.pack(fill="x", pady=(0, 2))

            ctk.CTkLabel(
                info_row,
                text=f"{icon} {name}",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=("#0F172A", "#F8FAFC")
            ).pack(side="left")

            ctk.CTkLabel(
                info_row,
                text=f"{count} ({percent}%)",
                font=ctk.CTkFont(size=12),
                text_color=("#64748B", "#94A3B8")
            ).pack(side="right")

            p_bar = ctk.CTkProgressBar(
                row,
                height=8,
                corner_radius=4,
                progress_color=colors[0],
                fg_color=("#E2E8F0", "#334155")
            )
            p_bar.pack(fill="x")
            p_bar.set(fraction)

    def _render_weekly_chart(self, weekly_stats: list):
        for w in self.weekly_bars_frame.winfo_children():
            w.destroy()

        chart_frame = ctk.CTkFrame(self.weekly_bars_frame, fg_color="transparent")
        chart_frame.pack(fill="both", expand=True)
        chart_frame.columnconfigure(tuple(range(7)), weight=1, uniform="w_col")

        max_count = max([item["count"] for item in weekly_stats] + [1])

        for idx, item in enumerate(weekly_stats):
            col = ctk.CTkFrame(chart_frame, fg_color="transparent")
            col.grid(row=0, column=idx, sticky="nsew", padx=3)

            # Count label
            ctk.CTkLabel(
                col,
                text=str(item["count"]),
                font=ctk.CTkFont(size=11, weight="bold" if item["count"] > 0 else "normal"),
                text_color=("#2563EB", "#60A5FA") if item["count"] > 0 else ("#94A3B8", "#64748B")
            ).pack(side="top", pady=(0, 4))

            # Vertical bar track
            track_h = 100
            track = ctk.CTkFrame(col, height=track_h, width=28, fg_color=("#EEF2F6", "#0F172A"), corner_radius=6)
            track.pack(side="top")
            track.pack_propagate(False)

            # Fill bar
            bar_height = max(4, int((item["count"] / max_count) * track_h)) if item["count"] > 0 else 0
            if bar_height > 0:
                bar_fg = ("#2563EB", "#3B82F6") if not item["is_today"] else ("#10B981", "#059669")
                bar = ctk.CTkFrame(track, height=bar_height, fg_color=bar_fg, corner_radius=4)
                bar.pack(side="bottom", fill="x", padx=2, pady=2)

            # Day label
            day_text = item["day_name"]
            if item["is_today"]:
                day_text += "\n(Today)"
            ctk.CTkLabel(
                col,
                text=day_text,
                font=ctk.CTkFont(size=11, weight="bold" if item["is_today"] else "normal"),
                text_color=("#10B981", "#34D399") if item["is_today"] else ("#64748B", "#94A3B8")
            ).pack(side="top", pady=(4, 0))

    def _render_attendance_list(self):
        for w in self.attendance_list_frame.winfo_children():
            w.destroy()

        # Retrieve recent meetings
        meetings = self.db.get_all_meetings()
        if not meetings:
            card = ctk.CTkFrame(
                self.attendance_list_frame,
                fg_color=("#FFFFFF", "#1E293B"),
                corner_radius=12,
                border_width=1,
                border_color=("#E2E8F0", "#334155")
            )
            card.pack(fill="x", pady=6)
            ctk.CTkLabel(
                card,
                text="No meetings available to log attendance.",
                font=ctk.CTkFont(size=13),
                text_color=("#64748B", "#94A3B8"),
                pady=24
            ).pack()
            return

        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")

        # Show up to 10 most recent
        for m in sorted(meetings, key=lambda x: (x.meeting_date, x.meeting_time), reverse=True)[:10]:
            card = ctk.CTkFrame(
                self.attendance_list_frame,
                fg_color=("#FFFFFF", "#1E293B"),
                corner_radius=12,
                border_width=1,
                border_color=("#E2E8F0", "#334155")
            )
            card.pack(fill="x", pady=4)

            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(fill="x", padx=16, pady=10)

            # Left Details
            left = ctk.CTkFrame(inner, fg_color="transparent")
            left.pack(side="left", fill="both", expand=True)

            t_row = ctk.CTkFrame(left, fg_color="transparent")
            t_row.pack(anchor="w")

            ctk.CTkLabel(
                t_row,
                text=f"{m.platform_icon()} {m.meeting_name}",
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color=("#0F172A", "#F8FAFC")
            ).pack(side="left")

            # Attendance status pill
            is_attended = m.attended_status == "attended"
            att_bg = ("#DCFCE7", "#064E3B") if is_attended else ("#F1F5F9", "#334155")
            att_fg = ("#15803D", "#34D399") if is_attended else ("#64748B", "#94A3B8")
            att_pill = ctk.CTkFrame(t_row, fg_color=att_bg, corner_radius=6)
            att_pill.pack(side="left", padx=10)
            ctk.CTkLabel(
                att_pill,
                text="ATTENDED" if is_attended else "UNATTENDED / PENDING",
                font=ctk.CTkFont(size=10, weight="bold"),
                text_color=att_fg,
                padx=8,
                pady=1
            ).pack()

            # Date/Time subtext
            sub_str = f"🗓️ {m.formatted_date()} at {m.formatted_time(time_fmt)}   •   Status: {m.status.capitalize()}"
            ctk.CTkLabel(
                left,
                text=sub_str,
                font=ctk.CTkFont(size=11),
                text_color=("#64748B", "#94A3B8")
            ).pack(anchor="w", pady=(2, 0))

            # Right Toggle Attendance Button
            btn_box = ctk.CTkFrame(inner, fg_color="transparent")
            btn_box.pack(side="right")

            att_btn_text = "✓ Mark Attended" if not is_attended else "↺ Unmark Attended"
            att_btn_fg = ("#10B981", "#059669") if not is_attended else ("#E2E8F0", "#334155")
            att_btn_tc = "#FFFFFF" if not is_attended else ("#1E293B", "#F1F5F9")

            att_btn = ctk.CTkButton(
                btn_box,
                text=att_btn_text,
                width=130,
                height=30,
                font=ctk.CTkFont(size=11, weight="bold"),
                fg_color=att_btn_fg,
                text_color=att_btn_tc,
                command=lambda mid=m.id, curr=is_attended: self._toggle_attendance(mid, not curr)
            )
            att_btn.pack(side="right")

    def _toggle_attendance(self, meeting_id: int, attended: bool):
        self.db.set_meeting_attended(meeting_id, attended)
        self.refresh_data()
