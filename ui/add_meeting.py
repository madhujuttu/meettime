"""
Add / Edit Meeting form view for MeetTime V2.
Handles multi-platform validation, date/time pickers, recurrence rules,
duration, preparation lead time, priority, early reminder intervals,
and scheduling conflict detection.
"""
import customtkinter as ctk
from datetime import datetime, date, timedelta
from typing import Optional, Callable, Dict, List

from database.models import Meeting, MeetingNotes
from database.database import DatabaseManager
from services.browser_service import BrowserService
from services.conflict_service import ConflictService
from .conflict_dialog import ConflictDialog


class AddMeetingView(ctk.CTkFrame):
    def __init__(
        self,
        parent,
        db: DatabaseManager,
        meeting_to_edit: Optional[Meeting] = None,
        on_saved: Optional[Callable[[Meeting], None]] = None,
        on_cancel: Optional[Callable[[], None]] = None
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.meeting_to_edit = meeting_to_edit
        self.on_saved = on_saved
        self.on_cancel = on_cancel

        self._day_checkboxes: Dict[str, ctk.CTkCheckBox] = {}
        self._build_ui()

        if self.meeting_to_edit:
            self._load_meeting_data(self.meeting_to_edit)
        else:
            self._load_defaults()

    def _build_ui(self):
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=24, pady=20)

        # Header Title
        title_text = "Edit Scheduled Meeting" if self.meeting_to_edit else "Schedule a New Meeting"
        sub_text = "Modify scheduled meeting details" if self.meeting_to_edit else "Configure platform, date, time, preparation, and reminders"

        header_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 16))

        title_lbl = ctk.CTkLabel(
            header_frame,
            text=title_text,
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        title_lbl.pack(anchor="w")

        sub_lbl = ctk.CTkLabel(
            header_frame,
            text=sub_text,
            font=ctk.CTkFont(size=13),
            text_color=("#64748B", "#94A3B8")
        )
        sub_lbl.pack(anchor="w", pady=(2, 0))

        # Error banner (hidden initially)
        self.error_banner = ctk.CTkFrame(self.scroll_frame, fg_color=("#FEE2E2", "#7F1D1D"), corner_radius=8)
        self.error_label = ctk.CTkLabel(
            self.error_banner,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#DC2626", "#FCA5A5"),
            padx=16,
            pady=8
        )
        self.error_label.pack(anchor="w")

        # Form Card Container
        form_card = ctk.CTkFrame(
            self.scroll_frame,
            corner_radius=16,
            fg_color=("#FFFFFF", "#1E293B"),
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        form_card.pack(fill="x", pady=(8, 16))

        inner = ctk.CTkFrame(form_card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=24, pady=24)

        # 1. Meeting Name
        lbl_name = ctk.CTkLabel(
            inner,
            text="Meeting Name *",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        )
        lbl_name.pack(anchor="w", pady=(0, 4))

        self.name_entry = ctk.CTkEntry(
            inner,
            placeholder_text="e.g. Weekly Product Sync, Client Demo, Team Standup",
            height=38,
            font=ctk.CTkFont(size=13)
        )
        self.name_entry.pack(fill="x", pady=(0, 16))

        # 2. Meeting URL & Platform Detection
        url_label_row = ctk.CTkFrame(inner, fg_color="transparent")
        url_label_row.pack(fill="x", pady=(0, 4))

        lbl_url = ctk.CTkLabel(
            url_label_row,
            text="Meeting Link (Google Meet, Zoom, Teams, Web) *",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        )
        lbl_url.pack(side="left")

        # Live Platform Indicator Badge
        self.platform_badge = ctk.CTkFrame(url_label_row, fg_color=("#E0E7FF", "#1E1B4B"), corner_radius=6)
        self.platform_badge.pack(side="right")
        self.platform_badge_label = ctk.CTkLabel(
            self.platform_badge,
            text="📹 Google Meet",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("#4338CA", "#A5B4FC"),
            padx=8,
            pady=2
        )
        self.platform_badge_label.pack()

        url_input_frame = ctk.CTkFrame(inner, fg_color="transparent")
        url_input_frame.pack(fill="x", pady=(0, 6))

        self.url_entry = ctk.CTkEntry(
            url_input_frame,
            placeholder_text="https://meet.google.com/abc-defg-hij or https://zoom.us/j/... or Teams link",
            height=38,
            font=ctk.CTkFont(size=13)
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.url_entry.bind("<KeyRelease>", lambda e: self._on_url_typed())

        paste_btn = ctk.CTkButton(
            url_input_frame,
            text="📋 Paste",
            width=80,
            height=38,
            font=ctk.CTkFont(size=12),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=self._paste_clipboard
        )
        paste_btn.pack(side="right")

        # Platform selector override row
        platform_select_row = ctk.CTkFrame(inner, fg_color="transparent")
        platform_select_row.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(
            platform_select_row,
            text="Platform Override:",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(side="left", padx=(0, 8))

        self.platform_menu = ctk.CTkOptionMenu(
            platform_select_row,
            values=["Auto-detect", "Google Meet", "Zoom", "Microsoft Teams", "Web Meeting"],
            width=160,
            height=30,
            font=ctk.CTkFont(size=12),
            command=self._on_platform_override_changed
        )
        self.platform_menu.pack(side="left")

        # 3. Date & Time Row (Two Columns)
        datetime_row = ctk.CTkFrame(inner, fg_color="transparent")
        datetime_row.pack(fill="x", pady=(0, 16))
        datetime_row.columnconfigure((0, 1), weight=1, uniform="dt")

        # Left Column: Date
        date_col = ctk.CTkFrame(datetime_row, fg_color="transparent")
        date_col.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        lbl_date = ctk.CTkLabel(
            date_col,
            text="Meeting Date (YYYY-MM-DD) *",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        )
        lbl_date.pack(anchor="w", pady=(0, 4))

        self.date_entry = ctk.CTkEntry(
            date_col,
            placeholder_text="YYYY-MM-DD",
            height=38,
            font=ctk.CTkFont(size=13)
        )
        self.date_entry.pack(fill="x", pady=(0, 6))

        # Quick Date Buttons
        quick_dates = ctk.CTkFrame(date_col, fg_color="transparent")
        quick_dates.pack(fill="x")

        btn_today = ctk.CTkButton(
            quick_dates,
            text="Today",
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color=("#EEF2F6", "#334155"),
            text_color=("#334155", "#E2E8F0"),
            hover_color=("#E2E8F0", "#475569"),
            command=lambda: self._set_date_offset(0)
        )
        btn_today.pack(side="left", padx=(0, 4))

        btn_tomorrow = ctk.CTkButton(
            quick_dates,
            text="Tomorrow",
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color=("#EEF2F6", "#334155"),
            text_color=("#334155", "#E2E8F0"),
            hover_color=("#E2E8F0", "#475569"),
            command=lambda: self._set_date_offset(1)
        )
        btn_tomorrow.pack(side="left", padx=(0, 4))

        btn_next_week = ctk.CTkButton(
            quick_dates,
            text="+1 Week",
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color=("#EEF2F6", "#334155"),
            text_color=("#334155", "#E2E8F0"),
            hover_color=("#E2E8F0", "#475569"),
            command=lambda: self._set_date_offset(7)
        )
        btn_next_week.pack(side="left")

        # Right Column: Time Pickers
        time_col = ctk.CTkFrame(datetime_row, fg_color="transparent")
        time_col.grid(row=0, column=1, sticky="nsew", padx=(12, 0))

        lbl_time = ctk.CTkLabel(
            time_col,
            text="Meeting Time *",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        )
        lbl_time.pack(anchor="w", pady=(0, 4))

        time_select_frame = ctk.CTkFrame(time_col, fg_color="transparent")
        time_select_frame.pack(fill="x")

        # Hour dropdown (1-12)
        hours = [f"{h:02d}" for h in range(1, 13)]
        self.hour_menu = ctk.CTkComboBox(
            time_select_frame,
            values=hours,
            width=70,
            height=38,
            font=ctk.CTkFont(size=13)
        )
        self.hour_menu.pack(side="left", padx=(0, 6))

        colon_lbl = ctk.CTkLabel(time_select_frame, text=":", font=ctk.CTkFont(size=16, weight="bold"))
        colon_lbl.pack(side="left", padx=(0, 6))

        # Minute dropdown (every minute 00 to 59)
        minutes = [f"{m:02d}" for m in range(60)]
        self.min_menu = ctk.CTkComboBox(
            time_select_frame,
            values=minutes,
            width=75,
            height=38,
            font=ctk.CTkFont(size=13)
        )
        self.min_menu.pack(side="left", padx=(0, 6))

        # AM/PM dropdown
        self.ampm_menu = ctk.CTkOptionMenu(
            time_select_frame,
            values=["AM", "PM"],
            width=75,
            height=38,
            font=ctk.CTkFont(size=13)
        )
        self.ampm_menu.pack(side="left")

        # Quick Time Offset Buttons (e.g. Now, +1m, +2m, +5m, +15m)
        quick_times = ctk.CTkFrame(time_col, fg_color="transparent")
        quick_times.pack(fill="x", pady=(6, 0))

        for label, offset in [("Now", 0), ("+1m", 1), ("+2m", 2), ("+5m", 5), ("+15m", 15)]:
            ctk.CTkButton(
                quick_times,
                text=label,
                height=26,
                width=38,
                font=ctk.CTkFont(size=11),
                fg_color=("#EEF2F6", "#334155"),
                text_color=("#334155", "#E2E8F0"),
                hover_color=("#E2E8F0", "#475569"),
                command=lambda off=offset: self._set_time_offset(off)
            ).pack(side="left", padx=(0, 4))

        # 4. Duration, Priority, & Preparation Lead Time Row (V3)
        dur_prep_row = ctk.CTkFrame(inner, fg_color="transparent")
        dur_prep_row.pack(fill="x", pady=(0, 16))
        dur_prep_row.columnconfigure((0, 1, 2), weight=1, uniform="dp")

        # Duration (Optional with "No fixed end time" support)
        dur_col = ctk.CTkFrame(dur_prep_row, fg_color="transparent")
        dur_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        
        ctk.CTkLabel(
            dur_col,
            text="Duration (Optional)",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        ).pack(anchor="w", pady=(0, 4))

        self.duration_menu = ctk.CTkOptionMenu(
            dur_col,
            values=["15 mins", "30 mins", "45 mins", "60 mins", "90 mins", "120 mins"],
            height=36,
            font=ctk.CTkFont(size=12)
        )
        self.duration_menu.pack(fill="x", pady=(0, 6))
        self.duration_menu.set("30 mins")

        self.no_fixed_end_cb = ctk.CTkCheckBox(
            dur_col,
            text="No fixed end time",
            font=ctk.CTkFont(size=12),
            checkbox_width=18,
            checkbox_height=18,
            command=self._on_no_fixed_end_toggle
        )
        self.no_fixed_end_cb.pack(anchor="w")

        # Preparation Mode Lead Time
        prep_col = ctk.CTkFrame(dur_prep_row, fg_color="transparent")
        prep_col.grid(row=0, column=1, sticky="nsew", padx=4)
        ctk.CTkLabel(
            prep_col,
            text="Prep Workspace Lead Time",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        ).pack(anchor="w", pady=(0, 4))
        self.prep_menu = ctk.CTkOptionMenu(
            prep_col,
            values=["Disabled (0m)", "2 mins before", "5 mins before", "10 mins before", "15 mins before", "30 mins before"],
            height=36,
            font=ctk.CTkFont(size=12)
        )
        self.prep_menu.pack(fill="x")
        self.prep_menu.set("5 mins before")

        # Priority
        prio_col = ctk.CTkFrame(dur_prep_row, fg_color="transparent")
        prio_col.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        ctk.CTkLabel(
            prio_col,
            text="Priority",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        ).pack(anchor="w", pady=(0, 4))
        self.priority_menu = ctk.CTkOptionMenu(
            prio_col,
            values=["Normal", "High", "Urgent", "Low"],
            height=36,
            font=ctk.CTkFont(size=12)
        )
        self.priority_menu.pack(fill="x")
        self.priority_menu.set("Normal")

        # 5. Recurrence Section
        lbl_rec = ctk.CTkLabel(
            inner,
            text="Recurrence Schedule",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        )
        lbl_rec.pack(anchor="w", pady=(0, 4))

        self.recurrence_menu = ctk.CTkOptionMenu(
            inner,
            values=["One-time", "Daily", "Weekly", "Weekdays (Mon-Fri)", "Custom Days"],
            height=38,
            font=ctk.CTkFont(size=13),
            command=self._on_recurrence_changed
        )
        self.recurrence_menu.pack(fill="x", pady=(0, 10))

        # Custom Days Checkboxes Container
        self.custom_days_frame = ctk.CTkFrame(inner, fg_color=("#F8FAFC", "#0F172A"), corner_radius=10)
        days_inner = ctk.CTkFrame(self.custom_days_frame, fg_color="transparent")
        days_inner.pack(padx=16, pady=10, fill="x")

        days_lbl = ctk.CTkLabel(
            days_inner,
            text="Select repeating days:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#64748B", "#94A3B8")
        )
        days_lbl.pack(anchor="w", pady=(0, 6))

        days_row = ctk.CTkFrame(days_inner, fg_color="transparent")
        days_row.pack(fill="x")

        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for d in day_names:
            cb = ctk.CTkCheckBox(
                days_row,
                text=d,
                font=ctk.CTkFont(size=12),
                width=65,
                checkbox_width=20,
                checkbox_height=20
            )
            cb.pack(side="left", padx=4)
            self._day_checkboxes[d] = cb

        # 6. Countdown & Early Reminder Row
        extra_row = ctk.CTkFrame(inner, fg_color="transparent")
        extra_row.pack(fill="x", pady=(10, 16))
        extra_row.columnconfigure((0, 1), weight=1, uniform="ex")

        # Countdown
        cd_col = ctk.CTkFrame(extra_row, fg_color="transparent")
        cd_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ctk.CTkLabel(
            cd_col,
            text="Countdown Duration:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        ).pack(anchor="w", pady=(0, 4))
        self.countdown_menu = ctk.CTkOptionMenu(
            cd_col,
            values=["0s (Instant Auto-Join)", "5s", "10s", "15s", "20s", "30s", "60s"],
            height=34,
            font=ctk.CTkFont(size=12)
        )
        self.countdown_menu.pack(fill="x")

        # Early Reminder
        early_col = ctk.CTkFrame(extra_row, fg_color="transparent")
        early_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ctk.CTkLabel(
            early_col,
            text="Early Notification:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        ).pack(anchor="w", pady=(0, 4))
        self.early_reminder_menu = ctk.CTkOptionMenu(
            early_col,
            values=["None (at start)", "5 mins before", "10 mins before", "15 mins before"],
            height=34,
            font=ctk.CTkFont(size=12)
        )
        self.early_reminder_menu.pack(fill="x")

        # 7. Pre-Meeting Agenda & Description
        lbl_desc = ctk.CTkLabel(
            inner,
            text="Meeting Agenda & Preparation Notes (Optional)",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1E293B", "#F1F5F9")
        )
        lbl_desc.pack(anchor="w", pady=(0, 4))

        self.desc_entry = ctk.CTkTextbox(
            inner,
            height=75,
            font=ctk.CTkFont(size=12)
        )
        self.desc_entry.pack(fill="x", pady=(0, 20))

        # Action Buttons (Save & Cancel)
        btn_bar = ctk.CTkFrame(inner, fg_color="transparent")
        btn_bar.pack(fill="x")

        save_btn_text = "💾 Update Meeting" if self.meeting_to_edit else "💾 Schedule Meeting"
        self.save_btn = ctk.CTkButton(
            btn_bar,
            text=save_btn_text,
            height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=self._on_save_clicked
        )
        self.save_btn.pack(side="left", fill="x", expand=True, padx=(0, 10))

        cancel_btn = ctk.CTkButton(
            btn_bar,
            text="Cancel",
            height=42,
            width=100,
            font=ctk.CTkFont(size=13),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=self._on_cancel_clicked
        )
        cancel_btn.pack(side="right")

    def _on_url_typed(self):
        url = self.url_entry.get().strip()
        p = BrowserService.detect_platform(url)
        p_info = BrowserService.get_platform_info(p)
        self.platform_badge_label.configure(text=f"{p_info['icon']} {p_info['name']}")

    def _on_platform_override_changed(self, choice: str):
        if choice == "Auto-detect":
            self._on_url_typed()
        else:
            mapping = {
                "Google Meet": "google_meet",
                "Zoom": "zoom",
                "Microsoft Teams": "teams",
                "Web Meeting": "custom"
            }
            p = mapping.get(choice, "google_meet")
            p_info = BrowserService.get_platform_info(p)
            self.platform_badge_label.configure(text=f"{p_info['icon']} {p_info['name']}")

    def _on_recurrence_changed(self, choice: str):
        if choice == "Custom Days":
            self.custom_days_frame.pack(fill="x", pady=(0, 12))
        else:
            self.custom_days_frame.pack_forget()

    def _on_no_fixed_end_toggle(self):
        """Toggle duration dropdown based on 'No fixed end time' checkbox."""
        if self.no_fixed_end_cb.get() == 1:
            self.duration_menu.configure(state="disabled")
        else:
            self.duration_menu.configure(state="normal")

    def _set_date_offset(self, days: int):
        target = date.today() + timedelta(days=days)
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, target.strftime("%Y-%m-%d"))

    def _set_time_offset(self, minutes_offset: int):
        """Quickly jump to now or N minutes in the future for fast scheduling and testing."""
        target = datetime.now() + timedelta(minutes=minutes_offset)
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, target.strftime("%Y-%m-%d"))

        h12 = int(target.strftime("%I"))
        ampm = target.strftime("%p")
        self.hour_menu.set(f"{h12:02d}")
        self.min_menu.set(target.strftime("%M"))
        self.ampm_menu.set(ampm)

    def _paste_clipboard(self):
        try:
            content = self.clipboard_get()
            if content:
                self.url_entry.delete(0, "end")
                self.url_entry.insert(0, content.strip())
                self._on_url_typed()
        except Exception:
            pass

    def _load_defaults(self):
        self._set_date_offset(0)
        now = datetime.now() + timedelta(minutes=15)
        h12 = now.strftime("%I")
        ampm = now.strftime("%p")
        self.hour_menu.set(f"{int(h12):02d}")
        self.min_menu.set(now.strftime("%M"))
        self.ampm_menu.set(ampm)
        self.no_fixed_end_cb.deselect()
        self.duration_menu.configure(state="normal")
        self.duration_menu.set("30 mins")

        default_cd = self.db.get_setting("countdown_duration", "15")
        if default_cd in ("0", "0s"):
            self.countdown_menu.set("0s (Instant Auto-Join)")
        else:
            self.countdown_menu.set(f"{default_cd}s" if not default_cd.endswith("s") else default_cd)

    def _load_meeting_data(self, m: Meeting):
        self.name_entry.insert(0, m.meeting_name)
        self.url_entry.insert(0, m.meet_url)
        self.date_entry.insert(0, m.meeting_date)
        if m.description:
            self.desc_entry.insert("1.0", m.description)

        # Parse time HH:MM
        try:
            dt = datetime.strptime(m.meeting_time, "%H:%M")
            h12 = dt.strftime("%I")
            ampm = dt.strftime("%p")
            self.hour_menu.set(f"{int(h12):02d}")
            self.min_menu.set(dt.strftime("%M"))
            self.ampm_menu.set(ampm)
        except Exception:
            pass

        # Duration & No fixed end time
        if not m.has_fixed_duration():
            self.no_fixed_end_cb.select()
            self.duration_menu.configure(state="disabled")
        else:
            self.no_fixed_end_cb.deselect()
            self.duration_menu.configure(state="normal")
            dur_str = f"{m.duration_minutes} mins"
            if dur_str in self.duration_menu.cget("values"):
                self.duration_menu.set(dur_str)
            else:
                self.duration_menu.set(f"{m.duration_minutes} mins")

        # Prep time
        prep_map = {0: "Disabled (0m)", 2: "2 mins before", 5: "5 mins before", 10: "10 mins before", 15: "15 mins before", 30: "30 mins before"}
        self.prep_menu.set(prep_map.get(m.prep_time_minutes, "Disabled (0m)"))

        # Priority
        self.priority_menu.set(m.priority.capitalize() if m.priority else "Normal")

        # Early reminder
        early_map = {0: "None (at start)", 5: "5 mins before", 10: "10 mins before", 15: "15 mins before"}
        self.early_reminder_menu.set(early_map.get(m.custom_reminder_minutes, "None (at start)"))

        # Recurrence
        r_type = (m.recurrence_type or "none").lower()
        mapping = {
            "none": "One-time",
            "daily": "Daily",
            "weekly": "Weekly",
            "weekdays": "Weekdays (Mon-Fri)",
            "custom": "Custom Days"
        }
        rec_display = mapping.get(r_type, "One-time")
        self.recurrence_menu.set(rec_display)
        if rec_display == "Custom Days":
            self.custom_days_frame.pack(fill="x", pady=(0, 12))
            selected_days = [d.strip() for d in m.recurrence_days.split(",") if d.strip()]
            for d, cb in self._day_checkboxes.items():
                if d in selected_days:
                    cb.select()
                else:
                    cb.deselect()

        if m.countdown_seconds == 0:
            self.countdown_menu.set("0s (Instant Auto-Join)")
        else:
            self.countdown_menu.set(f"{m.countdown_seconds}s")
        self._on_url_typed()

    def _show_error(self, message: str):
        self.error_label.configure(text=f"⚠️ {message}")
        self.error_banner.pack(fill="x", pady=(0, 12), before=self.scroll_frame.winfo_children()[2])

    def _hide_error(self):
        self.error_banner.pack_forget()

    def _on_save_clicked(self):
        self._hide_error()

        # 1. Validate Name
        name = self.name_entry.get().strip()
        if not name:
            self._show_error("Please enter a meeting name.")
            self.name_entry.focus_set()
            return

        # 2. Validate URL and Platform
        raw_url = self.url_entry.get().strip()
        override_choice = self.platform_menu.get()
        forced_platform = None
        if override_choice != "Auto-detect":
            plat_map = {"Google Meet": "google_meet", "Zoom": "zoom", "Microsoft Teams": "teams", "Web Meeting": "custom"}
            forced_platform = plat_map.get(override_choice)

        valid, normalized_url, detected_platform, url_err = BrowserService.validate_meeting_url(raw_url, forced_platform)
        if not valid:
            self._show_error(url_err)
            self.url_entry.focus_set()
            return

        # 3. Validate Date
        date_str = self.date_entry.get().strip()
        try:
            meet_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            self._show_error("Invalid date format. Please use YYYY-MM-DD (e.g. 2026-11-20).")
            self.date_entry.focus_set()
            return

        # 4. Parse Time (Exact minute 00-59, 12h or 24h hour)
        raw_hour_str = self.hour_menu.get().strip()
        raw_min_str = self.min_menu.get().strip()

        # Handle case where user entered full time e.g. "16:25" in hour box
        if ":" in raw_hour_str:
            parts = raw_hour_str.split(":")
            raw_hour_str = parts[0].strip()
            if len(parts) > 1 and not raw_min_str:
                raw_min_str = parts[1].strip()

        try:
            raw_hour = int(raw_hour_str)
            minute = int(raw_min_str)
            if not (0 <= raw_hour <= 23) or not (0 <= minute <= 59):
                raise ValueError()
        except (ValueError, TypeError):
            self._show_error("Invalid time value. Please enter an hour (1-12 or 00-23) and exact minute (00-59).")
            return

        ampm = self.ampm_menu.get()
        if raw_hour >= 13:
            hour24 = raw_hour
            self.ampm_menu.set("PM")
            self.hour_menu.set(f"{raw_hour - 12:02d}")
        elif raw_hour == 0:
            hour24 = 0
            self.ampm_menu.set("AM")
            self.hour_menu.set("12")
        else:
            if ampm == "PM" and raw_hour < 12:
                hour24 = raw_hour + 12
            elif ampm == "AM" and raw_hour == 12:
                hour24 = 0
            else:
                hour24 = raw_hour

        time_str = f"{hour24:02d}:{minute:02d}"
        scheduled_dt = datetime.combine(meet_date, datetime.min.time()).replace(hour=hour24, minute=minute)

        # 5. Parse Duration (Optional - supports "No fixed end time")
        if self.no_fixed_end_cb.get() == 1:
            dur_val = None
        else:
            try:
                dur_val = int(self.duration_menu.get().split()[0])
            except Exception:
                dur_val = None

        prep_str = self.prep_menu.get()
        prep_val = int(prep_str.split()[0]) if not prep_str.startswith("Disabled") else 0

        prio_val = self.priority_menu.get().lower()

        early_str = self.early_reminder_menu.get()
        early_val = int(early_str.split()[0]) if not early_str.startswith("None") else 0

        # 6. Recurrence
        rec_choice = self.recurrence_menu.get()
        rec_map = {
            "One-time": "none",
            "Daily": "daily",
            "Weekly": "weekly",
            "Weekdays (Mon-Fri)": "weekdays",
            "Custom Days": "custom"
        }
        rec_type = rec_map.get(rec_choice, "none")
        rec_days = ""

        if rec_type == "custom":
            selected = [d for d, cb in self._day_checkboxes.items() if cb.get() == 1]
            if not selected:
                self._show_error("Please select at least one day for custom recurrence.")
                return
            rec_days = ",".join(selected)

        # One-time past check (allow current minute without seconds rejection)
        now_dt = datetime.now()
        cutoff_dt = now_dt - timedelta(seconds=now_dt.second, microseconds=now_dt.microsecond)
        if rec_type == "none" and scheduled_dt < cutoff_dt:
            self._show_error(f"Meeting time ({time_str}) has already passed today! Please select the current minute or a future time.")
            return

        # 7. Countdown & Notes
        try:
            cd_raw = self.countdown_menu.get().split()[0].replace("s", "")
            countdown_sec = int(cd_raw)
        except Exception:
            countdown_sec = 15

        desc = self.desc_entry.get("1.0", "end-1c").strip()

        # 8. Check Scheduling Conflicts
        conflicts = ConflictService.check_conflicts(
            db=self.db,
            candidate_date=date_str,
            candidate_time=time_str,
            duration_minutes=dur_val,
            prep_time_minutes=prep_val,
            exclude_meeting_id=self.meeting_to_edit.id if self.meeting_to_edit else None
        )

        meeting_payload = {
            "name": name,
            "url": normalized_url,
            "desc": desc,
            "date": date_str,
            "time": time_str,
            "recurrence_type": rec_type,
            "recurrence_days": rec_days,
            "countdown_sec": countdown_sec,
            "platform": detected_platform,
            "duration": dur_val,
            "prep_time": prep_val,
            "priority": prio_val,
            "early_reminder": early_val
        }

        if conflicts:
            # Show conflict warning dialog
            ConflictDialog(
                parent=self,
                conflicts=conflicts,
                on_proceed=lambda: self._execute_save(meeting_payload),
                on_adjust=lambda: self.date_entry.focus_set()
            )
        else:
            self._execute_save(meeting_payload)

    def _execute_save(self, data: dict):
        """Persist meeting and notes to database."""
        if self.meeting_to_edit:
            m = self.meeting_to_edit
            m.meeting_name = data["name"]
            m.meet_url = data["url"]
            m.description = data["desc"]
            m.meeting_date = data["date"]
            m.meeting_time = data["time"]
            m.recurrence_type = data["recurrence_type"]
            m.recurrence_days = data["recurrence_days"]
            m.countdown_seconds = data["countdown_sec"]
            m.platform = data["platform"]
            m.duration_minutes = data["duration"]
            m.prep_time_minutes = data["prep_time"]
            m.priority = data["priority"]
            m.custom_reminder_minutes = data["early_reminder"]
            m.status = "upcoming"
            m.is_enabled = 1
            self.db.update_meeting(m)
        else:
            m = Meeting(
                meeting_name=data["name"],
                meet_url=data["url"],
                description=data["desc"],
                meeting_date=data["date"],
                meeting_time=data["time"],
                recurrence_type=data["recurrence_type"],
                recurrence_days=data["recurrence_days"],
                countdown_seconds=data["countdown_sec"],
                is_enabled=1,
                status="upcoming",
                platform=data["platform"],
                duration_minutes=data["duration"],
                prep_time_minutes=data["prep_time"],
                priority=data["priority"],
                custom_reminder_minutes=data["early_reminder"]
            )
            mid = self.db.add_meeting(m)
            m.id = mid

        # Save notes if agenda text provided
        if data["desc"]:
            notes = MeetingNotes(
                meeting_id=m.id,
                agenda=data["desc"],
                personal_notes=""
            )
            self.db.save_meeting_notes(notes)

        if self.on_saved:
            self.on_saved(m)

    def _on_cancel_clicked(self):
        if self.on_cancel:
            self.on_cancel()
