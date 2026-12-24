"""
Settings view for MeetTime.
Allows configuring countdown duration, sound alerts, auto-launch,
Windows startup, browser preference, theme, and time format.
"""
import customtkinter as ctk
from typing import Optional, Callable

from database.database import DatabaseManager
from services.browser_service import BrowserService
from services.startup_service import StartupService


class SettingsView(ctk.CTkFrame):
    def __init__(
        self,
        parent,
        db: DatabaseManager,
        on_theme_changed: Optional[Callable[[str], None]] = None,
        on_settings_saved: Optional[Callable[[], None]] = None
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.on_theme_changed = on_theme_changed
        self.on_settings_saved = on_settings_saved

        self._build_ui()
        self.load_settings()

    def _build_ui(self):
        # Scrollable canvas for settings
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=24, pady=20)

        # Header Title
        hdr = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 16))

        title = ctk.CTkLabel(
            hdr,
            text="Preferences & Settings",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        )
        title.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            hdr,
            text="Customize reminder timers, launcher behavior, and visual appearance",
            font=ctk.CTkFont(size=13),
            text_color=("#64748B", "#94A3B8")
        )
        subtitle.pack(anchor="w", pady=(2, 0))

        # Feedback Toast Banner (hidden initially)
        self.feedback_banner = ctk.CTkFrame(self.scroll_frame, fg_color=("#DCFCE7", "#064E3B"), corner_radius=8)
        self.feedback_label = ctk.CTkLabel(
            self.feedback_banner,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#16A34A", "#34D399"),
            padx=16,
            pady=8
        )
        self.feedback_label.pack(anchor="w")

        # Section 1: Meeting Launch Behavior
        self._build_section_header("🚀 Launch & Notification Behavior")
        sec1_card = self._create_card()

        # Auto-open toggle
        self.auto_open_var = ctk.BooleanVar(value=True)
        self._create_toggle_row(
            sec1_card,
            title="Auto-Open Google Meet",
            desc="Automatically open the meeting URL in browser when the countdown reaches 0",
            var=self.auto_open_var
        )

        # Auto-Click Join now / Ask to join
        self._create_separator(sec1_card)
        self.auto_join_var = ctk.BooleanVar(value=True)
        self._create_toggle_row(
            sec1_card,
            title="Auto-Click 'Join now' / 'Ask to join'",
            desc="Automatically detect and click 'Join now' or 'Ask to join' after the meeting site loads",
            var=self.auto_join_var
        )

        # Popup Animated Video Background
        self._create_separator(sec1_card)
        self.video_bg_var = ctk.BooleanVar(value=True)
        self._create_toggle_row(
            sec1_card,
            title="Popup Animated Video Background",
            desc="Play an aesthetic motion video background in the meeting reminder popup",
            var=self.video_bg_var
        )

        # Test Popup Button Row
        test_row = ctk.CTkFrame(sec1_card, fg_color="transparent")
        test_row.pack(fill="x", padx=16, pady=(4, 12))
        test_lbl = ctk.CTkLabel(
            test_row,
            text="Preview the popup dialog with live animated video background:",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        )
        test_lbl.pack(side="left")
        test_btn = ctk.CTkButton(
            test_row,
            text="🎬 Test Reminder Popup",
            font=ctk.CTkFont(size=12, weight="bold"),
            height=32,
            fg_color="#6366F1",
            hover_color="#4F46E5",
            command=self._test_popup_preview
        )
        test_btn.pack(side="right")

        # Countdown duration
        self._create_separator(sec1_card)
        cd_row = ctk.CTkFrame(sec1_card, fg_color="transparent")
        cd_row.pack(fill="x", padx=16, pady=12)

        cd_info = ctk.CTkFrame(cd_row, fg_color="transparent")
        cd_info.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(
            cd_info,
            text="Default Countdown Duration",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w")

        ctk.CTkLabel(
            cd_info,
            text="Seconds to count down before automatically launching the meeting",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w")

        self.countdown_menu = ctk.CTkOptionMenu(
            cd_row,
            values=["0s (Instant Auto-Join)", "5 seconds", "10 seconds", "15 seconds", "20 seconds", "30 seconds", "60 seconds"],
            width=170,
            height=34,
            font=ctk.CTkFont(size=12)
        )
        self.countdown_menu.pack(side="right")

        # Sound chime toggle
        self._create_separator(sec1_card)
        self.sound_var = ctk.BooleanVar(value=True)
        self._create_toggle_row(
            sec1_card,
            title="Notification Sound Chime",
            desc="Play an audible chime when a meeting reminder popup appears",
            var=self.sound_var
        )

        # Default browser selection
        self._create_separator(sec1_card)
        browser_row = ctk.CTkFrame(sec1_card, fg_color="transparent")
        browser_row.pack(fill="x", padx=16, pady=12)

        browser_info = ctk.CTkFrame(browser_row, fg_color="transparent")
        browser_info.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(
            browser_info,
            text="Default Browser",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w")

        ctk.CTkLabel(
            browser_info,
            text="Browser to use when launching Google Meet URLs",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w")

        available_browsers = BrowserService.get_available_browsers()
        self.browser_menu = ctk.CTkOptionMenu(
            browser_row,
            values=available_browsers,
            width=150,
            height=34,
            font=ctk.CTkFont(size=12)
        )
        self.browser_menu.pack(side="right")

        # Section 2: Windows System Integration
        self._build_section_header("💻 System & Background Operation")
        sec2_card = self._create_card()

        # Start with Windows
        self.startup_var = ctk.BooleanVar(value=False)
        self._create_toggle_row(
            sec2_card,
            title="Start with Windows",
            desc="Launch MeetTime automatically in the background when logging into Windows",
            var=self.startup_var
        )

        # Close to Tray
        self._create_separator(sec2_card)
        self.close_to_tray_var = ctk.BooleanVar(value=True)
        self._create_toggle_row(
            sec2_card,
            title="Minimize to System Tray on Close",
            desc="Keep MeetTime running in the background tray when window is closed (X)",
            var=self.close_to_tray_var
        )

        # Minimize to Tray
        self._create_separator(sec2_card)
        self.min_to_tray_var = ctk.BooleanVar(value=True)
        self._create_toggle_row(
            sec2_card,
            title="Minimize to System Tray on Minimize",
            desc="Hide window into the system tray when minimized",
            var=self.min_to_tray_var
        )

        # Section 3: Appearance & Display
        self._build_section_header("🎨 Appearance & Formats")
        sec3_card = self._create_card()

        # Theme selector
        theme_row = ctk.CTkFrame(sec3_card, fg_color="transparent")
        theme_row.pack(fill="x", padx=16, pady=12)

        theme_info = ctk.CTkFrame(theme_row, fg_color="transparent")
        theme_info.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(
            theme_info,
            text="Theme / Color Mode",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w")

        ctk.CTkLabel(
            theme_info,
            text="Choose dark, light, or follow system theme",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w")

        self.theme_menu = ctk.CTkOptionMenu(
            theme_row,
            values=["Dark", "Light", "System"],
            width=110,
            height=34,
            font=ctk.CTkFont(size=12),
            command=self._on_theme_select
        )
        self.theme_menu.pack(side="right")

        # Time Format
        self._create_separator(sec3_card)
        time_fmt_row = ctk.CTkFrame(sec3_card, fg_color="transparent")
        time_fmt_row.pack(fill="x", padx=16, pady=12)

        time_fmt_info = ctk.CTkFrame(time_fmt_row, fg_color="transparent")
        time_fmt_info.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(
            time_fmt_info,
            text="Time Format",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w")

        ctk.CTkLabel(
            time_fmt_info,
            text="Format used for meeting display across the application",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w")

        self.time_format_menu = ctk.CTkOptionMenu(
            time_fmt_row,
            values=["12-hour (AM/PM)", "24-hour"],
            width=140,
            height=34,
            font=ctk.CTkFont(size=12)
        )
        self.time_format_menu.pack(side="right")

        # Bottom Action Bar
        action_bar = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        action_bar.pack(fill="x", pady=(16, 20))

        save_btn = ctk.CTkButton(
            action_bar,
            text="💾 Save Settings",
            height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=self._on_save_clicked
        )
        save_btn.pack(side="left", padx=(0, 12))

        reset_btn = ctk.CTkButton(
            action_bar,
            text="↺ Restore Defaults",
            height=42,
            width=140,
            font=ctk.CTkFont(size=13),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=self._on_restore_defaults
        )
        reset_btn.pack(side="left")

    def _build_section_header(self, title: str):
        lbl = ctk.CTkLabel(
            self.scroll_frame,
            text=title,
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=("#1E293B", "#E2E8F0")
        )
        lbl.pack(anchor="w", pady=(16, 8))

    def _create_card(self) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            self.scroll_frame,
            corner_radius=14,
            fg_color=("#FFFFFF", "#1E293B"),
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        card.pack(fill="x", pady=(0, 8))
        return card

    def _create_toggle_row(self, card, title, desc, var):
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=12)

        info = ctk.CTkFrame(row, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(
            info,
            text=title,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w")

        ctk.CTkLabel(
            info,
            text=desc,
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(anchor="w")

        switch = ctk.CTkSwitch(
            row,
            text="",
            variable=var,
            width=50
        )
        switch.pack(side="right")

    def _create_separator(self, card):
        sep = ctk.CTkFrame(card, height=1, fg_color=("#F1F5F9", "#334155"))
        sep.pack(fill="x", padx=16)

    def load_settings(self):
        """Populate UI from database settings."""
        settings = self.db.get_all_settings()

        # Auto-open
        self.auto_open_var.set(settings.get("auto_open", "true").lower() == "true")
        self.auto_join_var.set(settings.get("auto_click_join", "true").lower() == "true")
        self.video_bg_var.set(settings.get("popup_video_bg", "true").lower() == "true")

        # Countdown
        cd_val = settings.get("countdown_duration", "15")
        if cd_val in ("0", "0s"):
            self.countdown_menu.set("0s (Instant Auto-Join)")
        else:
            self.countdown_menu.set(f"{cd_val} seconds" if not cd_val.endswith("seconds") else cd_val)

        # Sound
        self.sound_var.set(settings.get("sound_enabled", "true").lower() == "true")

        # Browser
        browser_val = settings.get("default_browser", "Default System")
        if browser_val in self.browser_menu.cget("values"):
            self.browser_menu.set(browser_val)

        # Windows Startup
        self.startup_var.set(StartupService.is_startup_enabled())

        # Tray options
        self.close_to_tray_var.set(settings.get("close_to_tray", "true").lower() == "true")
        self.min_to_tray_var.set(settings.get("minimize_to_tray", "true").lower() == "true")

        # Theme
        theme_val = settings.get("theme", "Dark")
        self.theme_menu.set(theme_val)

        # Time Format
        fmt_val = settings.get("time_format", "12-hour")
        self.time_format_menu.set("12-hour (AM/PM)" if fmt_val == "12-hour" else "24-hour")

    def _on_theme_select(self, theme_choice: str):
        if self.on_theme_changed:
            self.on_theme_changed(theme_choice)

    def _on_save_clicked(self):
        # Extract values
        auto_open = "true" if self.auto_open_var.get() else "false"
        auto_join = "true" if self.auto_join_var.get() else "false"
        video_bg = "true" if self.video_bg_var.get() else "false"
        cd_str = self.countdown_menu.get().split()[0].replace("s", "")
        sound = "true" if self.sound_var.get() else "false"
        browser = self.browser_menu.get()
        start_win = self.startup_var.get()
        close_tray = "true" if self.close_to_tray_var.get() else "false"
        min_tray = "true" if self.min_to_tray_var.get() else "false"
        theme = self.theme_menu.get()
        fmt_choice = "12-hour" if "12" in self.time_format_menu.get() else "24-hour"

        # Persist to database
        self.db.set_setting("auto_open", auto_open)
        self.db.set_setting("auto_click_join", auto_join)
        self.db.set_setting("popup_video_bg", video_bg)
        self.db.set_setting("countdown_duration", cd_str)
        self.db.set_setting("sound_enabled", sound)
        self.db.set_setting("default_browser", browser)
        self.db.set_setting("close_to_tray", close_tray)
        self.db.set_setting("minimize_to_tray", min_tray)
        self.db.set_setting("theme", theme)
        self.db.set_setting("time_format", fmt_choice)

        # Update Windows startup registry
        if start_win:
            StartupService.enable_startup()
            self.db.set_setting("start_with_windows", "true")
        else:
            StartupService.disable_startup()
            self.db.set_setting("start_with_windows", "false")

        # Apply theme
        if self.on_theme_changed:
            self.on_theme_changed(theme)

        # Show feedback banner
        self.feedback_label.configure(text="✅ Settings saved successfully!")
        self.feedback_banner.pack(fill="x", pady=(0, 12), before=self.scroll_frame.winfo_children()[1])
        self.after(3000, lambda: self.feedback_banner.pack_forget())

        if self.on_settings_saved:
            self.on_settings_saved()

    def _on_restore_defaults(self):
        self.auto_open_var.set(True)
        self.auto_join_var.set(True)
        self.video_bg_var.set(True)
        self.countdown_menu.set("15 seconds")
        self.sound_var.set(True)
        self.browser_menu.set("Default System")
        self.startup_var.set(False)
        self.close_to_tray_var.set(True)
        self.min_to_tray_var.set(True)
        self.theme_menu.set("Dark")
        self.time_format_menu.set("12-hour (AM/PM)")
        self._on_save_clicked()

    def _test_popup_preview(self):
        """Open a live preview of the reminder popup with animated video background."""
        from database.models import Meeting
        from ui.popup import MeetingPopupDialog
        from services.notification_service import NotificationService

        # Close existing preview if already open
        if hasattr(self, "_active_preview") and self._active_preview:
            try:
                if self._active_preview.winfo_exists():
                    self._active_preview._destroy_safe()
            except Exception:
                pass
            self._active_preview = None

        sample_meeting = Meeting(
            id=None,
            meeting_name="Client Strategy Meeting",
            meet_url="https://meet.google.com/eux-astf-hug",
            meeting_date="Today",
            meeting_time="05:50 PM",
            countdown_seconds=15,
            platform="google_meet"
        )
        notif = NotificationService(self.db)
        self._active_preview = MeetingPopupDialog(
            self.winfo_toplevel(),
            sample_meeting,
            self.db,
            notif,
            is_preview=True,
            on_close=lambda: setattr(self, "_active_preview", None)
        )
