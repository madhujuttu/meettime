"""
Dashboard view for MeetTime V2.
Displays real-time metric cards, live ticking digital clock and hero timer,
weekly activity timeline preview, and upcoming meetings with platform badges and prep workspace actions.
"""
import customtkinter as ctk
from datetime import datetime, date, timedelta
from typing import Optional, Callable

from database.models import Meeting
from database.database import DatabaseManager
from services.browser_service import BrowserService


class DashboardView(ctk.CTkFrame):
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

        self._clock_timer = None
        self._build_ui()
        self.refresh_data()
        self._start_live_clock()

    def _build_ui(self):
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=24, pady=20)

        # Top Header Section: Welcome, Live Clock & Status Badge
        header_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 20))

        title_col = ctk.CTkFrame(header_frame, fg_color="transparent")
        title_col.pack(side="left")

        greeting = ctk.CTkLabel(
            title_col,
            text="MeetTime Dashboard",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        greeting.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            title_col,
            text="Smart Multi-Platform Meeting Scheduler & Preparation Assistant",
            font=ctk.CTkFont(size=13),
            text_color=("#64748B", "#94A3B8")
        )
        subtitle.pack(anchor="w", pady=(2, 0))

        # Right Header: Status Badge & Live Clock
        right_header = ctk.CTkFrame(header_frame, fg_color="transparent")
        right_header.pack(side="right")

        self.status_badge = ctk.CTkFrame(right_header, fg_color=("#DCFCE7", "#064E3B"), corner_radius=16)
        self.status_badge.pack(side="top", anchor="e", pady=(0, 6))

        self.status_label = ctk.CTkLabel(
            self.status_badge,
            text="● Engine Active",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#16A34A", "#34D399"),
            padx=14,
            pady=4
        )
        self.status_label.pack()

        self.clock_label = ctk.CTkLabel(
            right_header,
            text="",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#334155", "#CBD5E1")
        )
        self.clock_label.pack(side="top", anchor="e")

        # Hero Banner: Next Meeting Live Countdown Card
        self.hero_card = ctk.CTkFrame(
            self.scroll_frame,
            corner_radius=16,
            fg_color=("#2563EB", "#1E1B4B"),
            border_width=1,
            border_color=("#3B82F6", "#4338CA")
        )
        self.hero_card.pack(fill="x", pady=(0, 20))

        hero_inner = ctk.CTkFrame(self.hero_card, fg_color="transparent")
        hero_inner.pack(fill="x", padx=24, pady=20)

        hero_left = ctk.CTkFrame(hero_inner, fg_color="transparent")
        hero_left.pack(side="left", fill="both", expand=True)

        self.hero_badge_label = ctk.CTkLabel(
            hero_left,
            text="NEXT SCHEDULED MEETING",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("#BFDBFE", "#A5B4FC")
        )
        self.hero_badge_label.pack(anchor="w")

        self.next_meeting_name = ctk.CTkLabel(
            hero_left,
            text="No upcoming meetings",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#FFFFFF"
        )
        self.next_meeting_name.pack(anchor="w", pady=(4, 2))

        self.next_meeting_time_info = ctk.CTkLabel(
            hero_left,
            text="Schedule a meeting to get automated alerts and preparation tools",
            font=ctk.CTkFont(size=13),
            text_color=("#DBEAFE", "#C7D2FE")
        )
        self.next_meeting_time_info.pack(anchor="w")

        # Live Countdown Right Block
        self.countdown_block = ctk.CTkFrame(hero_inner, fg_color=("#1D4ED8", "#312E81"), corner_radius=12)
        self.countdown_block.pack(side="right", padx=(20, 0))

        cd_inner = ctk.CTkFrame(self.countdown_block, fg_color="transparent")
        cd_inner.pack(padx=20, pady=12)

        ctk.CTkLabel(
            cd_inner,
            text="STARTS IN",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=("#93C5FD", "#A5B4FC")
        ).pack()

        self.countdown_timer_label = ctk.CTkLabel(
            cd_inner,
            text="--:--:--",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color="#FFFFFF"
        )
        self.countdown_timer_label.pack()

        # 5 Metric Cards Grid (Total, Upcoming, Today, Attended, Missed)
        metrics_container = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        metrics_container.pack(fill="x", pady=(0, 20))
        metrics_container.columnconfigure((0, 1, 2, 3, 4), weight=1, uniform="metric")

        self.card_total = self._create_metric_card(metrics_container, 0, "Total Meetings", "0", "📅", ("#3B82F6", "#2563EB"))
        self.card_upcoming = self._create_metric_card(metrics_container, 1, "Upcoming", "0", "⏳", ("#8B5CF6", "#7C3AED"))
        self.card_today = self._create_metric_card(metrics_container, 2, "Today's Meetings", "0", "🎯", ("#06B6D4", "#0891B2"))
        self.card_attended = self._create_metric_card(metrics_container, 3, "Attended", "0", "✅", ("#10B981", "#059669"))
        self.card_missed = self._create_metric_card(metrics_container, 4, "Missed", "0", "⚠️", ("#EF4444", "#DC2626"))

        # Section Header: Upcoming Schedule + Quick Add Button
        schedule_hdr = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        schedule_hdr.pack(fill="x", pady=(10, 12))

        sec_title = ctk.CTkLabel(
            schedule_hdr,
            text="Upcoming Schedule & Preparation",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        sec_title.pack(side="left")

        btn_box = ctk.CTkFrame(schedule_hdr, fg_color="transparent")
        btn_box.pack(side="right")

        analytics_btn = ctk.CTkButton(
            btn_box,
            text="📈 View Analytics",
            font=ctk.CTkFont(size=12),
            height=34,
            fg_color=("#EEF2F6", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=lambda: self.on_navigate("Analytics", None)
        )
        analytics_btn.pack(side="left", padx=(0, 8))

        add_btn = ctk.CTkButton(
            btn_box,
            text="+ Add Meeting",
            font=ctk.CTkFont(size=13, weight="bold"),
            height=34,
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=lambda: self.on_navigate("Add Meeting", None)
        )
        add_btn.pack(side="left")

        # Upcoming Meetings List Container
        self.meetings_list_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.meetings_list_frame.pack(fill="x")

        # Section Header: Recently Completed Meetings (V3)
        completed_hdr = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        completed_hdr.pack(fill="x", pady=(24, 10))

        comp_title = ctk.CTkLabel(
            completed_hdr,
            text="Recently Completed Meetings",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        comp_title.pack(side="left")

        # Completed Meetings List Container
        self.completed_list_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.completed_list_frame.pack(fill="x")

    def _create_metric_card(self, parent, col, title, value, icon, color_tuple):
        card = ctk.CTkFrame(
            parent,
            corner_radius=14,
            fg_color=("#FFFFFF", "#1E293B"),
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        card.grid(row=0, column=col, padx=4, pady=4, sticky="nsew")

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=14, pady=12)

        top_row = ctk.CTkFrame(inner, fg_color="transparent")
        top_row.pack(fill="x")

        lbl_title = ctk.CTkLabel(
            top_row,
            text=title,
            font=ctk.CTkFont(size=11),
            text_color=("#64748B", "#94A3B8")
        )
        lbl_title.pack(side="left")

        ctk.CTkLabel(top_row, text=icon, font=ctk.CTkFont(size=14)).pack(side="right")

        lbl_val = ctk.CTkLabel(
            inner,
            text=value,
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        lbl_val.pack(anchor="w", pady=(6, 0))

        return lbl_val

    def _start_live_clock(self):
        now = datetime.now()
        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")
        if time_fmt == "12-hour":
            clock_str = now.strftime("%A, %b %d, %Y  •  %I:%M:%S %p")
        else:
            clock_str = now.strftime("%A, %b %d, %Y  •  %H:%M:%S")

        self.clock_label.configure(text=clock_str)
        self._update_next_meeting_countdown(now)

        self._clock_timer = self.after(1000, self._start_live_clock)

    def _update_next_meeting_countdown(self, now: datetime):
        if not hasattr(self, "_cached_next_meeting") or not self._cached_next_meeting:
            self.countdown_timer_label.configure(text="--:--:--")
            return

        dt = self._cached_next_meeting.get_datetime()
        if not dt or dt < now:
            self.refresh_data()
            return

        delta = dt - now
        total_seconds = int(delta.total_seconds())
        if total_seconds < 0:
            total_seconds = 0

        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        if hours > 24:
            days = hours // 24
            rem_hours = hours % 24
            self.countdown_timer_label.configure(text=f"{days}d {rem_hours:02d}h {minutes:02d}m")
        else:
            self.countdown_timer_label.configure(text=f"{hours:02d}:{minutes:02d}:{seconds:02d}")

    def refresh_data(self):
        """Reload database statistics and upcoming meetings list."""
        stats = self.db.get_dashboard_stats()
        self.card_total.configure(text=str(stats["total"]))
        self.card_upcoming.configure(text=str(stats["upcoming"]))
        self.card_today.configure(text=str(stats["today"]))
        self.card_attended.configure(text=str(stats.get("attended", 0)))
        self.card_missed.configure(text=str(stats.get("missed", 0)))

        next_m: Optional[Meeting] = stats.get("next_meeting")
        self._cached_next_meeting = next_m
        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")

        if next_m:
            p_name = next_m.platform_display_name()
            self.hero_badge_label.configure(text=f"NEXT SCHEDULED MEETING • {next_m.platform_icon()} {p_name.upper()}")
            self.next_meeting_name.configure(text=next_m.meeting_name)
            if next_m.has_fixed_duration():
                info_str = f"{next_m.formatted_date()} at {next_m.formatted_time(time_fmt)} – {next_m.formatted_end_time(time_fmt)} ({next_m.duration_minutes}m)"
            else:
                info_str = f"{next_m.formatted_date()} at {next_m.formatted_time(time_fmt)} • No fixed end time"
            if next_m.recurrence_type != "none":
                info_str += f"  ({next_m.recurrence_display_text()})"
            self.next_meeting_time_info.configure(text=info_str)
            self.countdown_block.pack(side="right", padx=(20, 0))
        else:
            self.hero_badge_label.configure(text="NEXT SCHEDULED MEETING")
            self.next_meeting_name.configure(text="No upcoming meetings")
            self.next_meeting_time_info.configure(text="All caught up! Click '+ Add Meeting' to schedule.")
            self.countdown_timer_label.configure(text="--:--:--")

        for widget in self.meetings_list_frame.winfo_children():
            widget.destroy()

        upcoming = self.db.get_upcoming_meetings()[:5]

        if not upcoming:
            empty_frame = ctk.CTkFrame(
                self.meetings_list_frame,
                fg_color=("#FFFFFF", "#1E293B"),
                corner_radius=12,
                border_width=1,
                border_color=("#E2E8F0", "#334155")
            )
            empty_frame.pack(fill="x", pady=8)

            ctk.CTkLabel(
                empty_frame,
                text="🎉 You have no upcoming meetings scheduled.",
                font=ctk.CTkFont(size=14),
                text_color=("#64748B", "#94A3B8"),
                pady=24
            ).pack()
        else:
            for m in upcoming:
                self._render_meeting_row(self.meetings_list_frame, m, time_fmt)

        # Populate Recently Completed Meetings (V3)
        for widget in self.completed_list_frame.winfo_children():
            widget.destroy()

        recent_completed = self.db.get_recently_completed_meetings(5)
        if not recent_completed:
            comp_empty = ctk.CTkFrame(
                self.completed_list_frame,
                fg_color=("#FFFFFF", "#1E293B"),
                corner_radius=12,
                border_width=1,
                border_color=("#E2E8F0", "#334155")
            )
            comp_empty.pack(fill="x", pady=8)

            ctk.CTkLabel(
                comp_empty,
                text="No recently completed meetings to display.",
                font=ctk.CTkFont(size=13),
                text_color=("#64748B", "#94A3B8"),
                pady=16
            ).pack()
        else:
            for cm in recent_completed:
                self._render_completed_row(self.completed_list_frame, cm, time_fmt)

    def _render_completed_row(self, parent, meeting: Meeting, time_fmt: str):
        row = ctk.CTkFrame(
            parent,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=10,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        row.pack(fill="x", pady=3)

        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=10)

        left = ctk.CTkFrame(inner, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True)

        t_row = ctk.CTkFrame(left, fg_color="transparent")
        t_row.pack(anchor="w")

        ctk.CTkLabel(
            t_row,
            text=f"{meeting.platform_icon()} {meeting.meeting_name}",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#334155", "#E2E8F0")
        ).pack(side="left")

        # Status badge (Attended / Completed)
        is_att = (meeting.attended_status or "").lower() == "attended"
        bg_col = ("#DCFCE7", "#064E3B") if is_att else ("#F1F5F9", "#334155")
        fg_col = ("#16A34A", "#34D399") if is_att else ("#64748B", "#CBD5E1")
        badge_txt = "✓ Attended" if is_att else "Completed"

        s_badge = ctk.CTkFrame(t_row, fg_color=bg_col, corner_radius=6)
        s_badge.pack(side="left", padx=8)
        ctk.CTkLabel(s_badge, text=badge_txt, font=ctk.CTkFont(size=10, weight="bold"), text_color=fg_col, padx=6, pady=1).pack()

        # Date subtext
        sub_str = f"Date: {meeting.formatted_date()} ({meeting.meeting_date}) at {meeting.formatted_time(time_fmt)}"
        ctk.CTkLabel(left, text=sub_str, font=ctk.CTkFont(size=11), text_color=("#64748B", "#94A3B8")).pack(anchor="w", pady=(2, 0))

        # Reopen / Join Link action
        rejoin_btn = ctk.CTkButton(
            inner,
            text="Open Link",
            width=80,
            height=28,
            font=ctk.CTkFont(size=11),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=lambda m=meeting: self.on_meeting_action("open", m)
        )
        rejoin_btn.pack(side="right")

    def _render_meeting_row(self, parent, meeting: Meeting, time_fmt: str):
        row = ctk.CTkFrame(
            parent,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=12,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        row.pack(fill="x", pady=4)

        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)

        # Left Info
        left = ctk.CTkFrame(inner, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True)

        title_box = ctk.CTkFrame(left, fg_color="transparent")
        title_box.pack(anchor="w")

        ctk.CTkLabel(
            title_box,
            text=f"{meeting.platform_icon()} {meeting.meeting_name}",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(side="left")

        # Platform badge
        p_info = BrowserService.get_platform_info(meeting.platform)
        p_badge = ctk.CTkFrame(title_box, fg_color=p_info["badge_color"], corner_radius=6)
        p_badge.pack(side="left", padx=8)
        ctk.CTkLabel(p_badge, text=p_info["name"], font=ctk.CTkFont(size=10, weight="bold"), text_color=p_info["text_color"], padx=6, pady=1).pack()

        # Recurrence badge if recurring
        if meeting.recurrence_type != "none":
            rec_badge = ctk.CTkFrame(title_box, fg_color=("#EDE9FE", "#2E1065"), corner_radius=6)
            rec_badge.pack(side="left", padx=4)
            ctk.CTkLabel(
                rec_badge,
                text=meeting.recurrence_display_text(),
                font=ctk.CTkFont(size=10, weight="bold"),
                text_color=("#7C3AED", "#C4B5FD"),
                padx=6,
                pady=1
            ).pack()

        # Date & URL subtext
        sub_text = f"🗓️ {meeting.formatted_date()}  •  ⏰ {meeting.formatted_time(time_fmt)}"
        if meeting.has_fixed_duration():
            sub_text += f" – {meeting.formatted_end_time(time_fmt)} ({meeting.duration_minutes}m)"
        else:
            sub_text += "  •  No fixed end time"
        sub_text += f"  •  🔗 {meeting.meet_url}"
        ctk.CTkLabel(
            left,
            text=sub_text,
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w", pady=(3, 0))

        # Right Action Buttons
        actions = ctk.CTkFrame(inner, fg_color="transparent")
        actions.pack(side="right")

        if self.on_open_prep:
            prep_btn = ctk.CTkButton(
                actions,
                text="📝 Prep",
                width=65,
                height=30,
                font=ctk.CTkFont(size=12),
                fg_color=("#EDE9FE", "#312E81"),
                text_color=("#6D28D9", "#C4B5FD"),
                command=lambda m=meeting: self.on_open_prep(m)
            )
            prep_btn.pack(side="left", padx=4)

        open_btn = ctk.CTkButton(
            actions,
            text="🚀 Join",
            width=65,
            height=30,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=lambda m=meeting: self.on_meeting_action("open", m)
        )
        open_btn.pack(side="left", padx=4)

        edit_btn = ctk.CTkButton(
            actions,
            text="✏️ Edit",
            width=60,
            height=30,
            font=ctk.CTkFont(size=12),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=lambda m=meeting: self.on_navigate("Add Meeting", m)
        )
        edit_btn.pack(side="left", padx=4)

    def set_scheduler_status(self, is_active: bool):
        if is_active:
            self.status_badge.configure(fg_color=("#DCFCE7", "#064E3B"))
            self.status_label.configure(text="● Engine Active", text_color=("#16A34A", "#34D399"))
        else:
            self.status_badge.configure(fg_color=("#FEE2E2", "#7F1D1D"))
            self.status_label.configure(text="○ Engine Paused", text_color=("#DC2626", "#F87171"))

    def destroy(self):
        if self._clock_timer:
            try:
                self.after_cancel(self._clock_timer)
            except Exception:
                pass
        super().destroy()
