"""
Meetings list and management view for MeetTime V2.
Supports real-time search, multi-criteria and platform filtering, sorting,
enable/disable toggle, preparation workspace, attendance marking, direct joining, editing, and deletion.
"""
import customtkinter as ctk
from datetime import datetime, date
from typing import Optional, Callable, List

from database.models import Meeting
from database.database import DatabaseManager
from services.browser_service import BrowserService


class MeetingsView(ctk.CTkFrame):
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

        self._all_meetings: List[Meeting] = []
        self._current_filter = "All"
        self._current_platform_filter = "All Platforms"
        self._current_sort = "Date & Time (Earliest)"

        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        # Header Bar: Title and "+ Add Meeting" Button
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 16))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left")

        title_lbl = ctk.CTkLabel(
            title_col,
            text="My Scheduled Meetings",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        title_lbl.pack(anchor="w")

        self.count_lbl = ctk.CTkLabel(
            title_col,
            text="Showing all scheduled meetings",
            font=ctk.CTkFont(size=13),
            text_color=("#64748B", "#94A3B8")
        )
        self.count_lbl.pack(anchor="w", pady=(2, 0))

        add_btn = ctk.CTkButton(
            header,
            text="+ Add Meeting",
            font=ctk.CTkFont(size=13, weight="bold"),
            height=36,
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=lambda: self.on_navigate("Add Meeting", None)
        )
        add_btn.pack(side="right")

        # Controls Bar: Search & Filter Tabs & Sort Dropdown
        controls_card = ctk.CTkFrame(
            self,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=12,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        controls_card.pack(fill="x", padx=24, pady=(0, 14))

        controls_inner = ctk.CTkFrame(controls_card, fg_color="transparent")
        controls_inner.pack(fill="x", padx=14, pady=12)

        # Top row: Search entry, Platform filter & Sort
        search_row = ctk.CTkFrame(controls_inner, fg_color="transparent")
        search_row.pack(fill="x", pady=(0, 10))

        self.search_entry = ctk.CTkEntry(
            search_row,
            placeholder_text="🔍 Search meetings by name, link, platform, or notes...",
            height=36,
            font=ctk.CTkFont(size=13)
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.search_entry.bind("<KeyRelease>", lambda e: self._apply_filters())

        # Platform Filter Dropdown
        self.platform_filter_menu = ctk.CTkOptionMenu(
            search_row,
            values=["All Platforms", "Google Meet", "Zoom", "Microsoft Teams", "Web Meetings"],
            height=36,
            width=140,
            font=ctk.CTkFont(size=12),
            command=self._on_platform_filter_changed
        )
        self.platform_filter_menu.pack(side="left", padx=(0, 10))

        # Sort Dropdown
        self.sort_menu = ctk.CTkOptionMenu(
            search_row,
            values=["Date & Time (Earliest)", "Date & Time (Latest)", "Name (A-Z)"],
            height=36,
            width=175,
            font=ctk.CTkFont(size=12),
            command=self._on_sort_changed
        )
        self.sort_menu.pack(side="right")

        # Bottom row: Segmented Filter Buttons
        self.filter_segmented = ctk.CTkSegmentedButton(
            controls_inner,
            values=["All", "Upcoming", "Today", "Completed", "No Fixed End", "Recurring", "Attended", "Disabled"],
            height=32,
            font=ctk.CTkFont(size=12),
            command=self._on_filter_tab_changed
        )
        self.filter_segmented.set("All")
        self.filter_segmented.pack(fill="x")

        # Scrollable Meeting Cards Container
        self.cards_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.cards_scroll.pack(fill="both", expand=True, padx=24, pady=(0, 16))

    def _on_filter_tab_changed(self, choice: str):
        self._current_filter = choice
        self._apply_filters()

    def _on_platform_filter_changed(self, choice: str):
        self._current_platform_filter = choice
        self._apply_filters()

    def _on_sort_changed(self, choice: str):
        self._current_sort = choice
        self._apply_filters()

    def refresh_data(self):
        """Reload all meetings from database."""
        self._all_meetings = self.db.get_all_meetings()
        self._apply_filters()

    def _apply_filters(self):
        query = self.search_entry.get().strip().lower()
        today_str = date.today().strftime("%Y-%m-%d")

        filtered: List[Meeting] = []
        for m in self._all_meetings:
            # 1. Text Search Filter
            if query:
                match_name = query in m.meeting_name.lower()
                match_url = query in m.meet_url.lower()
                match_desc = query in (m.description or "").lower()
                match_plat = query in m.platform_display_name().lower()
                if not (match_name or match_url or match_desc or match_plat):
                    continue

            # 2. Platform Filter
            if self._current_platform_filter != "All Platforms":
                plat_map = {
                    "Google Meet": "google_meet",
                    "Zoom": "zoom",
                    "Microsoft Teams": "teams",
                    "Web Meetings": "custom"
                }
                expected_p = plat_map.get(self._current_platform_filter)
                if expected_p and (m.platform or "google_meet").lower() != expected_p:
                    continue

            # 3. Status / Category Filter
            if self._current_filter == "All":
                pass
            elif self._current_filter == "Upcoming":
                if not (m.is_enabled == 1 and m.status == "upcoming"):
                    continue
            elif self._current_filter == "Today":
                if m.meeting_date != today_str:
                    continue
            elif self._current_filter == "Completed":
                if m.status not in ("completed", "missed"):
                    continue
            elif self._current_filter == "No Fixed End":
                if m.has_fixed_duration():
                    continue
            elif self._current_filter == "Recurring":
                if m.recurrence_type == "none":
                    continue
            elif self._current_filter == "Attended":
                if m.attended_status != "attended":
                    continue
            elif self._current_filter == "Disabled":
                if m.is_enabled == 1:
                    continue

            filtered.append(m)

        # 4. Sort
        if self._current_sort == "Date & Time (Earliest)":
            filtered.sort(key=lambda x: (x.meeting_date, x.meeting_time))
        elif self._current_sort == "Date & Time (Latest)":
            filtered.sort(key=lambda x: (x.meeting_date, x.meeting_time), reverse=True)
        elif self._current_sort == "Name (A-Z)":
            filtered.sort(key=lambda x: x.meeting_name.lower())

        self.count_lbl.configure(text=f"Showing {len(filtered)} of {len(self._all_meetings)} meetings")
        self._render_cards(filtered)

    def _render_cards(self, meetings: List[Meeting]):
        for widget in self.cards_scroll.winfo_children():
            widget.destroy()

        if not meetings:
            empty_frame = ctk.CTkFrame(
                self.cards_scroll,
                fg_color=("#FFFFFF", "#1E293B"),
                corner_radius=14,
                border_width=1,
                border_color=("#E2E8F0", "#334155")
            )
            empty_frame.pack(fill="x", pady=20)

            empty_lbl = ctk.CTkLabel(
                empty_frame,
                text="🔍 No meetings match your current search or filter criteria.",
                font=ctk.CTkFont(size=14),
                text_color=("#64748B", "#94A3B8"),
                pady=32
            )
            empty_lbl.pack()
            return

        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")

        for m in meetings:
            self._render_single_card(self.cards_scroll, m, time_fmt)

    def _render_single_card(self, parent, m: Meeting, time_fmt: str):
        card = ctk.CTkFrame(
            parent,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=14,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        card.pack(fill="x", pady=5)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)

        # Top Row: Name, Platform Badge, Badges, and Toggle Switch
        top_row = ctk.CTkFrame(inner, fg_color="transparent")
        top_row.pack(fill="x")

        # Name
        name_lbl = ctk.CTkLabel(
            top_row,
            text=f"{m.platform_icon()} {m.meeting_name}",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        name_lbl.pack(side="left")

        # Platform Badge
        p_info = BrowserService.get_platform_info(m.platform)
        p_badge = ctk.CTkFrame(top_row, fg_color=p_info["badge_color"], corner_radius=8)
        p_badge.pack(side="left", padx=8)
        ctk.CTkLabel(
            p_badge,
            text=p_info["name"],
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=p_info["text_color"],
            padx=8,
            pady=2
        ).pack()

        # Priority Badge if high or urgent
        if m.priority and m.priority.lower() in ("high", "urgent"):
            p_bg, p_tc = m.priority_colors()
            prio_badge = ctk.CTkFrame(top_row, fg_color=p_bg, corner_radius=8)
            prio_badge.pack(side="left", padx=4)
            ctk.CTkLabel(
                prio_badge,
                text=m.priority.upper(),
                font=ctk.CTkFont(size=10, weight="bold"),
                text_color=p_tc,
                padx=6,
                pady=2
            ).pack()

        # Status Badge
        status_color = self._get_status_colors(m)
        status_badge = ctk.CTkFrame(top_row, fg_color=status_color[0], corner_radius=8)
        status_badge.pack(side="left", padx=4)
        ctk.CTkLabel(
            status_badge,
            text=self._get_status_text(m),
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=status_color[1],
            padx=8,
            pady=2
        ).pack()

        # Active/Pause Switch
        switch_frame = ctk.CTkFrame(top_row, fg_color="transparent")
        switch_frame.pack(side="right")

        switch_var = ctk.IntVar(value=m.is_enabled)
        switch = ctk.CTkSwitch(
            switch_frame,
            text="Active" if m.is_enabled else "Paused",
            font=ctk.CTkFont(size=12),
            variable=switch_var,
            onvalue=1,
            offvalue=0,
            command=lambda mid=m.id, sv=switch_var: self._toggle_enabled(mid, sv)
        )
        switch.pack(side="right")

        # Middle Details Row
        details_row = ctk.CTkFrame(inner, fg_color="transparent")
        details_row.pack(fill="x", pady=(6, 8))

        detail_text = f"🗓️ Date: {m.formatted_date()} ({m.meeting_date})   •   ⏰ Time: {m.formatted_time(time_fmt)}"
        if m.has_fixed_duration():
            detail_text += f" – {m.formatted_end_time(time_fmt)} ({m.duration_minutes}m)"
        else:
            detail_text += " (No fixed end time)"
        detail_text += f"   •   ⏱️ Countdown: {m.countdown_seconds}s"
        if m.prep_time_minutes and m.prep_time_minutes > 0:
            detail_text += f"   •   📝 Prep: {m.prep_time_minutes}m before"

        lbl_details = ctk.CTkLabel(
            details_row,
            text=detail_text,
            font=ctk.CTkFont(size=12),
            text_color=("#475569", "#CBD5E1")
        )
        lbl_details.pack(anchor="w")

        # Description preview if present
        if m.description:
            desc_lbl = ctk.CTkLabel(
                inner,
                text=m.description,
                font=ctk.CTkFont(size=11),
                text_color=("#64748B", "#94A3B8"),
                wraplength=700,
                justify="left"
            )
            desc_lbl.pack(anchor="w", pady=(0, 6))

        # Bottom Row: URL with Copy, and Action Buttons
        bot_row = ctk.CTkFrame(inner, fg_color="transparent")
        bot_row.pack(fill="x", pady=(4, 0))

        # URL preview & copy
        url_frame = ctk.CTkFrame(bot_row, fg_color="transparent")
        url_frame.pack(side="left", fill="x", expand=True)

        url_lbl = ctk.CTkLabel(
            url_frame,
            text=f"🔗 {m.meet_url}",
            font=ctk.CTkFont(size=11),
            text_color=("#2563EB", "#60A5FA"),
            anchor="w"
        )
        url_lbl.pack(side="left")

        copy_btn = ctk.CTkButton(
            url_frame,
            text="Copy",
            width=50,
            height=22,
            font=ctk.CTkFont(size=10),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#334155", "#E2E8F0"),
            hover_color=("#CBD5E1", "#475569"),
            command=lambda u=m.meet_url: self._copy_to_clipboard(u)
        )
        copy_btn.pack(side="left", padx=8)

        # Action Buttons
        actions_frame = ctk.CTkFrame(bot_row, fg_color="transparent")
        actions_frame.pack(side="right")

        # Prep Workspace button
        if self.on_open_prep:
            prep_btn = ctk.CTkButton(
                actions_frame,
                text="📝 Prep",
                width=65,
                height=30,
                font=ctk.CTkFont(size=12),
                fg_color=("#EDE9FE", "#312E81"),
                text_color=("#6D28D9", "#C4B5FD"),
                command=lambda mtg=m: self.on_open_prep(mtg)
            )
            prep_btn.pack(side="left", padx=3)

        # Complete button (Manual completion)
        if m.status != "completed":
            comp_btn = ctk.CTkButton(
                actions_frame,
                text="✔ Complete",
                width=75,
                height=30,
                font=ctk.CTkFont(size=11),
                fg_color=("#F1F5F9", "#334155"),
                text_color=("#475569", "#CBD5E1"),
                hover_color=("#E2E8F0", "#475569"),
                command=lambda mid=m.id: self._mark_completed(mid)
            )
            comp_btn.pack(side="left", padx=3)

        # Attended button
        is_att = (m.attended_status or "").lower() == "attended"
        att_btn = ctk.CTkButton(
            actions_frame,
            text="✓ Attended" if is_att else "Mark Attended",
            width=95,
            height=30,
            font=ctk.CTkFont(size=11),
            fg_color=("#10B981", "#059669") if is_att else ("#E2E8F0", "#334155"),
            text_color="#FFFFFF" if is_att else ("#1E293B", "#F1F5F9"),
            command=lambda mid=m.id, curr=is_att: self._toggle_attended(mid, not curr)
        )
        att_btn.pack(side="left", padx=3)

        # Join button
        join_btn = ctk.CTkButton(
            actions_frame,
            text="🚀 Join",
            width=65,
            height=30,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=lambda mtg=m: self.on_meeting_action("open", mtg)
        )
        join_btn.pack(side="left", padx=3)

        # Edit or Reschedule button
        is_past_status = m.status in ("completed", "missed")
        edit_text = "🔄 Reschedule" if is_past_status else "✏️ Edit"
        edit_btn = ctk.CTkButton(
            actions_frame,
            text=edit_text,
            width=90 if is_past_status else 60,
            height=30,
            font=ctk.CTkFont(size=11 if is_past_status else 12, weight="bold" if is_past_status else "normal"),
            fg_color=("#E0E7FF", "#1E1B4B") if is_past_status else ("#E2E8F0", "#334155"),
            text_color=("#2563EB", "#818CF8") if is_past_status else ("#1E293B", "#F1F5F9"),
            hover_color=("#C7D2FE", "#312E81") if is_past_status else ("#CBD5E1", "#475569"),
            command=lambda mtg=m: self.on_navigate("Add Meeting", mtg)
        )
        edit_btn.pack(side="left", padx=3)

        # Delete button
        del_btn = ctk.CTkButton(
            actions_frame,
            text="🗑️",
            width=36,
            height=30,
            font=ctk.CTkFont(size=12),
            fg_color=("#FEE2E2", "#450A0A"),
            text_color=("#DC2626", "#F87171"),
            hover_color=("#FECACA", "#7F1D1D"),
            command=lambda mtg=m: self._delete_meeting(mtg)
        )
        del_btn.pack(side="left", padx=(3, 0))

    def _mark_completed(self, meeting_id: int):
        """Manually mark meeting as completed."""
        self.db.mark_completed(meeting_id)
        self.refresh_data()

    def _get_status_text(self, m: Meeting) -> str:
        if not m.is_enabled:
            return "PAUSED"
        if m.status == "completed":
            return "COMPLETED"
        if m.status == "missed":
            return "MISSED"
        if m.meeting_date == date.today().strftime("%Y-%m-%d"):
            return "TODAY"
        return "UPCOMING"

    def _get_status_colors(self, m: Meeting):
        if not m.is_enabled:
            return ("#FEF3C7", "#D97706")  # Amber
        if m.status == "completed":
            return ("#E2E8F0", "#64748B")  # Gray
        if m.status == "missed":
            return ("#FEE2E2", "#DC2626")  # Red
        if m.meeting_date == date.today().strftime("%Y-%m-%d"):
            return ("#CFFAFE", "#0891B2")  # Cyan
        return ("#DCFCE7", "#16A34A")      # Green

    def _toggle_enabled(self, meeting_id: int, switch_var: ctk.IntVar):
        self.db.toggle_meeting_enabled(meeting_id)
        m = self.db.get_meeting(meeting_id)
        if m:
            self.on_meeting_action("toggle_enabled", m)
        self.refresh_data()

    def _toggle_attended(self, meeting_id: int, attended: bool):
        self.db.set_meeting_attended(meeting_id, attended)
        self.refresh_data()

    def _delete_meeting(self, m: Meeting):
        self.db.delete_meeting(m.id)
        self.on_meeting_action("delete", m)
        self.refresh_data()

    def _copy_to_clipboard(self, text: str):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
