"""
Smart Automatic Meeting Popup for MeetTime V2.
Displays a topmost reminder window with platform branding, meeting priority,
live countdown, auto-open, preparation workspace access, snooze, and manual open/cancel controls.
"""
import customtkinter as ctk
import tkinter as tk
import logging
from datetime import datetime
from typing import Optional, Callable
from PIL import Image, ImageDraw

from database.models import Meeting, MeetingHistory
from database.database import DatabaseManager
from services.browser_service import BrowserService
from services.notification_service import NotificationService
from services.video_bg_service import VideoBackgroundPlayer, get_popup_video_path, is_video_bg_available

logger = logging.getLogger("MeetTime.Popup")


class MeetingPopupDialog(ctk.CTkToplevel):
    def __init__(
        self,
        parent,
        meeting: Meeting,
        db: DatabaseManager,
        notification_service: NotificationService,
        on_snooze: Optional[Callable[[Meeting, int], None]] = None,
        on_open_prep: Optional[Callable[[Meeting], None]] = None,
        on_close: Optional[Callable[[], None]] = None,
        is_preview: bool = False
    ):
        super().__init__(parent)
        self.meeting = meeting
        self.db = db
        self.notification_service = notification_service
        self.on_snooze = on_snooze
        self.on_open_prep = on_open_prep
        self.on_close_cb = on_close
        self.is_preview = is_preview

        # Read settings
        settings = self.db.get_all_settings()
        self.auto_open = settings.get("auto_open", "true").lower() == "true"
        self.sound_enabled = settings.get("sound_enabled", "true").lower() == "true"
        self.browser_choice = settings.get("default_browser", "Default System")
        self.time_format = settings.get("time_format", "12-hour")
        self.auto_click_join_setting = settings.get("auto_click_join", "true").lower() == "true"
        self.auto_join_attempt_var = ctk.BooleanVar(value=self.auto_click_join_setting)

        # Video Background resolution
        self.video_bg_enabled = settings.get("popup_video_bg", "true").lower() == "true"
        self.video_path = get_popup_video_path(self.db)
        self.has_video = self.video_bg_enabled and bool(self.video_path) and is_video_bg_available(self.db)
        self.video_player: Optional[VideoBackgroundPlayer] = None
        self.countdown_canvas_id = None
        self.countdown_canvas_shadow_id = None
        self.bg_canvas = None

        global_duration = int(settings.get("countdown_duration", "15"))
        cd_val = self.meeting.countdown_seconds if self.meeting.countdown_seconds is not None else global_duration
        self.total_seconds = max(0, cd_val)
        self.remaining_seconds = self.total_seconds

        self._timer_id = None
        self._is_resolved = False

        # Setup window properties
        platform_name = self.meeting.platform_display_name()
        self.title(f"{platform_name} Reminder – MeetTime")
        self.geometry("560x570")
        self.resizable(False, False)

        # Force window on top of all applications
        self.attributes("-topmost", True)
        self.lift()
        self.focus_force()

        self._center_window(560, 570)
        self._build_ui()

        # Play sound if enabled
        if self.sound_enabled:
            self.notification_service.play_chime()

        # Desktop toast
        self.notification_service.show_toast(
            title=f"{platform_name} Starting: {self.meeting.meeting_name}",
            message=f"Scheduled for {self.meeting.formatted_time(self.time_format)}. Launching in {self.total_seconds}s.",
            launch_url=self.meeting.meet_url
        )

        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        if self.auto_open and self.total_seconds <= 0:
            self._execute_open(status="opened_auto", note="Instant auto-join.")
        else:
            self._tick()

    def _center_window(self, width: int, height: int):
        self.update_idletasks()
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = (screen_w - width) // 2
        y = (screen_h - height) // 2
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_ui(self):
        video_path = get_popup_video_path(self.db)
        is_avail = is_video_bg_available(self.db)
        logger.info(f"Checking popup video: enabled={self.video_bg_enabled}, path={video_path}, avail={is_avail}")

        if self.video_bg_enabled and video_path and is_avail:
            try:
                self.video_path = video_path
                self.has_video = True
                self._build_video_ui()
                return
            except Exception as e:
                logger.error(f"Failed to build video background UI: {e}", exc_info=True)
                self.has_video = False
                if hasattr(self, "bg_canvas") and self.bg_canvas:
                    self.bg_canvas.destroy()

        logger.warning("Using standard popup UI.")
        self.has_video = False
        self._build_standard_ui()

    def _build_video_ui(self):
        self.bg_canvas = tk.Canvas(self, width=560, height=570, highlightthickness=0, bd=0, bg="#050505")
        self.bg_canvas.pack(fill="both", expand=True)

        # Build sleek glass overlay (transparent dark tint, NO blue cards, 100% video visible)
        glass_overlay = Image.new("RGBA", (560, 570), (0, 0, 0, 0))
        g_draw = ImageDraw.Draw(glass_overlay)

        # Top Badge pill (subtle translucent glass)
        g_draw.rounded_rectangle([150, 16, 410, 48], radius=16, fill=(0, 0, 0, 95), outline=(255, 255, 255, 45), width=1)
        # Countdown subtle glass (alpha=60 so video shines through completely)
        g_draw.rounded_rectangle([20, 146, 540, 236], radius=14, fill=(0, 0, 0, 60), outline=(255, 255, 255, 25), width=1)
        # Options subtle glass
        g_draw.rounded_rectangle([20, 246, 540, 386], radius=12, fill=(0, 0, 0, 60), outline=(255, 255, 255, 25), width=1)
        # URL subtle glass
        g_draw.rounded_rectangle([20, 396, 540, 444], radius=8, fill=(0, 0, 0, 60), outline=(255, 255, 255, 20), width=1)
        # Bottom action bar subtle gradient for button contrast
        for y in range(460, 570):
            alpha = int(35 + (y - 460) * 0.7)
            g_draw.line([(0, y), (560, y)], fill=(0, 0, 0, alpha))

        self.video_player = VideoBackgroundPlayer(
            self.bg_canvas,
            video_path=self.video_path,
            width=560,
            height=570,
            target_fps=30,
            glass_overlay=glass_overlay
        )
        self.video_player.start()

        # Top Badge text (with drop shadow)
        p_info = BrowserService.get_platform_info(self.meeting.platform)
        b_text = f"{p_info['icon']}  {p_info['name'].upper()} REMINDER"
        if self.meeting.priority and self.meeting.priority.lower() in ("high", "urgent"):
            b_text += f"  •  ⚡ {self.meeting.priority.upper()}"
        self.bg_canvas.create_text(281, 33, text=b_text, fill="#000000", font=("Segoe UI", 10, "bold"))
        self.bg_canvas.create_text(280, 32, text=b_text, fill="#C7D2FE", font=("Segoe UI", 10, "bold"))

        # Meeting Name (Title with crisp shadow)
        self.bg_canvas.create_text(281, 79, text=self.meeting.meeting_name, fill="#000000", font=("Segoe UI", 22, "bold"))
        self.bg_canvas.create_text(280, 78, text=self.meeting.meeting_name, fill="#FFFFFF", font=("Segoe UI", 22, "bold"))

        # Time & duration info (with shadow)
        time_text = f"Scheduled for {self.meeting.formatted_date()} at {self.meeting.formatted_time(self.time_format)}"
        if self.meeting.has_fixed_duration():
            time_text += f" ({self.meeting.duration_minutes}m)"
        else:
            time_text += " • No fixed end time"
        if self.meeting.recurrence_type != "none":
            time_text += f" • {self.meeting.recurrence_display_text()}"
        self.bg_canvas.create_text(281, 114, text=time_text, fill="#000000", font=("Segoe UI", 11))
        self.bg_canvas.create_text(280, 113, text=time_text, fill="#F1F5F9", font=("Segoe UI", 11))

        # Countdown Progress Area
        self.countdown_canvas_shadow_id = self.bg_canvas.create_text(
            281, 176,
            text=f"Opening in {self.remaining_seconds} seconds",
            fill="#000000",
            font=("Segoe UI", 17, "bold")
        )
        self.countdown_canvas_id = self.bg_canvas.create_text(
            280, 175,
            text=f"Opening in {self.remaining_seconds} seconds",
            fill="#38BDF8",
            font=("Segoe UI", 17, "bold")
        )

        self.progress_bar = ctk.CTkProgressBar(
            self.bg_canvas,
            height=9,
            corner_radius=4,
            progress_color=("#3B82F6", "#6366F1"),
            fg_color="#1E293B"
        )
        self.progress_bar.set(1.0)
        self.bg_canvas.create_window(280, 212, window=self.progress_bar, width=480, height=9)

        # Google Meet Camera/Mic Mute Option
        self.mute_attempt_var = ctk.BooleanVar(value=True if self.meeting.platform == "google_meet" else False)
        mute_cb = ctk.CTkCheckBox(
            self.bg_canvas,
            text="Attempt to launch with mic & camera off",
            variable=self.mute_attempt_var,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#FFFFFF",
            checkbox_width=18,
            checkbox_height=18,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            bg_color="transparent"
        )
        self.bg_canvas.create_window(175, 272, window=mute_cb, width=290, height=24)
        self.bg_canvas.create_text(
            281, 299,
            text="*Best-effort via URL parameters. Actual mic/cam state is controlled by browser permissions & meeting settings.",
            fill="#000000",
            font=("Segoe UI", 8)
        )
        self.bg_canvas.create_text(
            280, 298,
            text="*Best-effort via URL parameters. Actual mic/cam state is controlled by browser permissions & meeting settings.",
            fill="#CBD5E1",
            font=("Segoe UI", 8)
        )

        # Auto-Click Join Option
        autojoin_cb = ctk.CTkCheckBox(
            self.bg_canvas,
            text="⚡ Auto-click 'Join now' or 'Ask to join' after page opens",
            variable=self.auto_join_attempt_var,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#FFFFFF",
            checkbox_width=18,
            checkbox_height=18,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            bg_color="transparent"
        )
        self.bg_canvas.create_window(225, 335, window=autojoin_cb, width=390, height=24)
        self.bg_canvas.create_text(
            281, 363,
            text="Automatically detects and clicks 'Join now' or 'Ask to join' once the meeting lobby loads.",
            fill="#000000",
            font=("Segoe UI", 8)
        )
        self.bg_canvas.create_text(
            280, 362,
            text="Automatically detects and clicks 'Join now' or 'Ask to join' once the meeting lobby loads.",
            fill="#CBD5E1",
            font=("Segoe UI", 8)
        )

        # URL Preview & Copy / Prep
        url_text = self.meeting.meet_url if len(self.meeting.meet_url) <= 45 else self.meeting.meet_url[:42] + "..."
        self.bg_canvas.create_text(161, 421, text=url_text, fill="#000000", font=("Segoe UI", 10), anchor="w")
        self.bg_canvas.create_text(160, 420, text=url_text, fill="#CBD5E1", font=("Segoe UI", 10), anchor="w")

        copy_btn = ctk.CTkButton(
            self.bg_canvas,
            text="Copy Link",
            width=75,
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color="#334155",
            text_color="#F1F5F9",
            hover_color="#475569",
            command=self._copy_link
        )
        self.bg_canvas.create_window(495, 420, window=copy_btn, width=75, height=26)

        if self.on_open_prep:
            prep_btn = ctk.CTkButton(
                self.bg_canvas,
                text="📝 Prep",
                width=65,
                height=26,
                font=ctk.CTkFont(size=11),
                fg_color="#312E81",
                text_color="#C4B5FD",
                hover_color="#3730A3",
                command=self._on_prep_clicked
            )
            self.bg_canvas.create_window(420, 420, window=prep_btn, width=65, height=26)

        # Action Buttons Row
        self.open_btn = ctk.CTkButton(
            self.bg_canvas,
            text="🚀 Join Meeting",
            height=44,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            command=self._on_open_now
        )
        self.bg_canvas.create_window(150, 502, window=self.open_btn, width=240, height=44)

        self.snooze_menu = ctk.CTkOptionMenu(
            self.bg_canvas,
            values=["Snooze 5m", "Snooze 1m", "Snooze 10m"],
            height=44,
            width=120,
            font=ctk.CTkFont(size=12),
            fg_color="#D97706",
            button_color="#B45309",
            button_hover_color="#92400E",
            command=self._on_snooze_selected
        )
        self.snooze_menu.set("⏱️ Snooze 5m")
        self.bg_canvas.create_window(345, 502, window=self.snooze_menu, width=120, height=44)

        self.cancel_btn = ctk.CTkButton(
            self.bg_canvas,
            text="Dismiss",
            height=44,
            width=80,
            font=ctk.CTkFont(size=13),
            fg_color="#DC2626",
            hover_color="#B91C1C",
            command=self._on_cancel
        )
        self.bg_canvas.create_window(485, 502, window=self.cancel_btn, width=80, height=44)

        # Backward compatibility dummy label
        self.countdown_label = ctk.CTkLabel(self, text="", width=0, height=0)

    def _build_standard_ui(self):
        main_frame = ctk.CTkFrame(self, corner_radius=16, fg_color=("#F1F5F9", "#0F172A"))
        main_frame.pack(fill="both", expand=True, padx=12, pady=12)

        # Top Badge Row (Platform + Priority)
        badge_row = ctk.CTkFrame(main_frame, fg_color="transparent")
        badge_row.pack(pady=(16, 10))

        p_info = BrowserService.get_platform_info(self.meeting.platform)
        p_badge = ctk.CTkFrame(badge_row, fg_color=p_info["badge_color"], corner_radius=16)
        p_badge.pack(side="left", padx=4)
        ctk.CTkLabel(
            p_badge,
            text=f"{p_info['icon']} {p_info['name'].upper()} REMINDER",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=p_info["text_color"],
            padx=12,
            pady=3
        ).pack()

        # Priority badge
        if self.meeting.priority and self.meeting.priority.lower() in ("high", "urgent"):
            prio_bg, prio_tc = self.meeting.priority_colors()
            prio_badge = ctk.CTkFrame(badge_row, fg_color=prio_bg, corner_radius=16)
            prio_badge.pack(side="left", padx=4)
            ctk.CTkLabel(
                prio_badge,
                text=f"⚡ {self.meeting.priority.upper()}",
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=prio_tc,
                padx=10,
                pady=3
            ).pack()

        # Meeting Name (Title)
        title_label = ctk.CTkLabel(
            main_frame,
            text=self.meeting.meeting_name,
            font=ctk.CTkFont(size=22, weight="bold"),
            wraplength=500,
            text_color=("#0F172A", "#F8FAFC")
        )
        title_label.pack(pady=(0, 6), padx=20)

        # Time & Duration Info (no misleading end-time if no fixed end time)
        time_text = f"Scheduled for {self.meeting.formatted_date()} at {self.meeting.formatted_time(self.time_format)}"
        if self.meeting.has_fixed_duration():
            time_text += f" ({self.meeting.duration_minutes}m)"
        else:
            time_text += " • No fixed end time"

        if self.meeting.recurrence_type != "none":
            time_text += f" • {self.meeting.recurrence_display_text()}"

        sub_label = ctk.CTkLabel(
            main_frame,
            text=time_text,
            font=ctk.CTkFont(size=13),
            text_color=("#64748B", "#94A3B8")
        )
        sub_label.pack(pady=(0, 10))

        # Description / Agenda Card if present
        if self.meeting.description:
            desc_card = ctk.CTkFrame(main_frame, fg_color=("#F8FAFC", "#1E293B"), corner_radius=10)
            desc_card.pack(fill="x", padx=24, pady=(0, 8))

            desc_text = ctk.CTkLabel(
                desc_card,
                text=self.meeting.description,
                font=ctk.CTkFont(size=12),
                wraplength=460,
                justify="left",
                text_color=("#475569", "#CBD5E1"),
                padx=12,
                pady=8
            )
            desc_text.pack(anchor="w")

        # Countdown Progress Area
        countdown_container = ctk.CTkFrame(main_frame, fg_color=("#EEF2F6", "#1E293B"), corner_radius=12)
        countdown_container.pack(fill="x", padx=24, pady=6)

        self.countdown_label = ctk.CTkLabel(
            countdown_container,
            text=f"Opening in {self.remaining_seconds} seconds",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=("#2563EB", "#60A5FA")
        )
        self.countdown_label.pack(pady=(12, 6))

        # Visual Progress Bar
        self.progress_bar = ctk.CTkProgressBar(
            countdown_container,
            height=10,
            corner_radius=5,
            progress_color=("#3B82F6", "#6366F1"),
            fg_color=("#CBD5E1", "#334155")
        )
        self.progress_bar.pack(fill="x", padx=24, pady=(0, 14))
        self.progress_bar.set(1.0)

        # Google Meet Camera/Mic Mute Attempt Option (with honest non-guarantee disclaimer)
        self.mute_attempt_var = ctk.BooleanVar(value=True if self.meeting.platform == "google_meet" else False)
        if self.meeting.platform == "google_meet":
            mute_box = ctk.CTkFrame(main_frame, fg_color=("#F8FAFC", "#1E293B"), corner_radius=8)
            mute_box.pack(fill="x", padx=24, pady=(4, 6))

            mute_inner = ctk.CTkFrame(mute_box, fg_color="transparent")
            mute_inner.pack(fill="x", padx=12, pady=6)

            mute_cb = ctk.CTkCheckBox(
                mute_inner,
                text="Attempt to launch with mic & camera off",
                variable=self.mute_attempt_var,
                font=ctk.CTkFont(size=12),
                checkbox_width=18,
                checkbox_height=18
            )
            mute_cb.pack(anchor="w")

            disclaimer = ctk.CTkLabel(
                mute_inner,
                text="*Best-effort via URL parameters. Actual mic/cam state is controlled by browser permissions & meeting settings.",
                font=ctk.CTkFont(size=10),
                text_color=("#64748B", "#94A3B8"),
                justify="left"
            )
            disclaimer.pack(anchor="w", pady=(2, 0))

        # Auto-Click Join Option
        autojoin_box = ctk.CTkFrame(main_frame, fg_color=("#F8FAFC", "#1E293B"), corner_radius=8)
        autojoin_box.pack(fill="x", padx=24, pady=(2, 6))

        autojoin_inner = ctk.CTkFrame(autojoin_box, fg_color="transparent")
        autojoin_inner.pack(fill="x", padx=12, pady=6)

        autojoin_cb = ctk.CTkCheckBox(
            autojoin_inner,
            text="⚡ Auto-click 'Join now' or 'Ask to join' after page opens",
            variable=self.auto_join_attempt_var,
            font=ctk.CTkFont(size=12, weight="bold"),
            checkbox_width=18,
            checkbox_height=18
        )
        autojoin_cb.pack(anchor="w")

        autojoin_hint = ctk.CTkLabel(
            autojoin_inner,
            text="Automatically detects and clicks 'Join now' or 'Ask to join' once the meeting lobby loads.",
            font=ctk.CTkFont(size=10),
            text_color=("#64748B", "#94A3B8"),
            justify="left"
        )
        autojoin_hint.pack(anchor="w", pady=(2, 0))

        # URL Preview & Manual Join
        url_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        url_frame.pack(fill="x", padx=24, pady=4)

        url_label = ctk.CTkLabel(
            url_frame,
            text=self.meeting.meet_url,
            font=ctk.CTkFont(size=11),
            text_color=("#64748B", "#94A3B8"),
            anchor="w"
        )
        url_label.pack(side="left", fill="x", expand=True)

        copy_btn = ctk.CTkButton(
            url_frame,
            text="Copy Link",
            width=80,
            height=26,
            font=ctk.CTkFont(size=11),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#334155", "#E2E8F0"),
            hover_color=("#CBD5E1", "#475569"),
            command=self._copy_link
        )
        copy_btn.pack(side="right", padx=(8, 0))

        if self.on_open_prep:
            prep_btn = ctk.CTkButton(
                url_frame,
                text="📝 Prep",
                width=75,
                height=26,
                font=ctk.CTkFont(size=11),
                fg_color=("#EDE9FE", "#312E81"),
                text_color=("#6D28D9", "#C4B5FD"),
                command=self._on_prep_clicked
            )
            prep_btn.pack(side="right")

        # Action Buttons Container: Prominent Join Meeting, Snooze, and Cancel
        btn_container = ctk.CTkFrame(main_frame, fg_color="transparent")
        btn_container.pack(fill="x", padx=24, pady=(12, 12))

        # Prominent Join Meeting Button (Primary)
        self.open_btn = ctk.CTkButton(
            btn_container,
            text="🚀 Join Meeting",
            height=44,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=self._on_open_now
        )
        self.open_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))

        # Snooze Menu Button
        self.snooze_menu = ctk.CTkOptionMenu(
            btn_container,
            values=["Snooze 5m", "Snooze 1m", "Snooze 10m"],
            height=44,
            width=115,
            font=ctk.CTkFont(size=12),
            fg_color=("#F59E0B", "#D97706"),
            button_color=("#D97706", "#B45309"),
            button_hover_color=("#B45309", "#92400E"),
            command=self._on_snooze_selected
        )
        self.snooze_menu.set("⏱️ Snooze 5m")
        self.snooze_menu.pack(side="left", padx=6)

        # Cancel / Dismiss Button
        self.cancel_btn = ctk.CTkButton(
            btn_container,
            text="Dismiss",
            height=44,
            width=85,
            font=ctk.CTkFont(size=13),
            fg_color=("#EF4444", "#DC2626"),
            hover_color=("#DC2626", "#B91C1C"),
            command=self._on_cancel
        )
        self.cancel_btn.pack(side="right", padx=(6, 0))

    def _tick(self):
        """Timer countdown loop running every 1 second."""
        if self._is_resolved:
            return

        if self.remaining_seconds > 0:
            msg = f"Opening in {self.remaining_seconds} seconds"
            if self.has_video and self.countdown_canvas_id and self.bg_canvas:
                try:
                    if self.countdown_canvas_shadow_id:
                        self.bg_canvas.itemconfig(self.countdown_canvas_shadow_id, text=msg)
                    self.bg_canvas.itemconfig(self.countdown_canvas_id, text=msg)
                except Exception:
                    pass
            if hasattr(self, "countdown_label") and self.countdown_label:
                try:
                    self.countdown_label.configure(text=msg)
                except Exception:
                    pass

            fraction = max(0.0, self.remaining_seconds / self.total_seconds) if self.total_seconds > 0 else 0.0
            self.progress_bar.set(fraction)
            self.remaining_seconds -= 1
            self._timer_id = self.after(1000, self._tick)
        else:
            self.progress_bar.set(0.0)
            platform_name = self.meeting.platform_display_name()
            if self.auto_open:
                launch_msg = f"🚀 Launching {platform_name} in browser..."
                if self.has_video and self.countdown_canvas_id and self.bg_canvas:
                    try:
                        if self.countdown_canvas_shadow_id:
                            self.bg_canvas.itemconfig(self.countdown_canvas_shadow_id, text=launch_msg)
                        self.bg_canvas.itemconfig(self.countdown_canvas_id, text=launch_msg, fill="#34D399")
                    except Exception:
                        pass
                if hasattr(self, "countdown_label") and self.countdown_label:
                    try:
                        self.countdown_label.configure(
                            text=launch_msg,
                            text_color=("#10B981", "#34D399")
                        )
                    except Exception:
                        pass
                self._execute_open(status="opened_auto", note="Automatically opened after countdown.")
            else:
                join_msg = "⏰ Time to Join! Click 'Open Now' below."
                if self.has_video and self.countdown_canvas_id and self.bg_canvas:
                    try:
                        if self.countdown_canvas_shadow_id:
                            self.bg_canvas.itemconfig(self.countdown_canvas_shadow_id, text=join_msg)
                        self.bg_canvas.itemconfig(self.countdown_canvas_id, text=join_msg, fill="#FBBF24")
                    except Exception:
                        pass
                if hasattr(self, "countdown_label") and self.countdown_label:
                    try:
                        self.countdown_label.configure(
                            text=join_msg,
                            text_color=("#F59E0B", "#FBBF24")
                        )
                    except Exception:
                        pass

    def _copy_link(self):
        self.clipboard_clear()
        self.clipboard_append(self.meeting.meet_url)
        self.update()

    def _on_prep_clicked(self):
        if self.on_open_prep:
            self.on_open_prep(self.meeting)

    def _on_open_now(self):
        self._cancel_timer()
        self._execute_open(status="opened_manual", note="Manually launched by user.")

    def _execute_open(self, status: str, note: str):
        if self._is_resolved:
            return
        self._is_resolved = True
        self._cancel_timer()

        try:
            mute_opt = self.mute_attempt_var.get() if hasattr(self, "mute_attempt_var") else False
            autojoin_opt = self.auto_join_attempt_var.get() if hasattr(self, "auto_join_attempt_var") else True
            BrowserService.open_url(
                self.meeting.meet_url,
                self.browser_choice,
                mute_media_attempt=mute_opt,
                auto_click_join=autojoin_opt,
                meeting_name=self.meeting.meeting_name
            )
        except Exception as e_open:
            logger.error(f"Error opening browser URL: {e_open}")

        try:
            if not getattr(self, "is_preview", False):
                self.db.add_history(MeetingHistory(
                    meeting_id=self.meeting.id,
                    meeting_name=self.meeting.meeting_name,
                    meet_url=self.meeting.meet_url,
                    scheduled_time=f"{self.meeting.meeting_date} {self.meeting.meeting_time}",
                    launch_time=datetime.now().isoformat(),
                    status=status,
                    notes=note
                ))
        except Exception as e_hist:
            logger.warning(f"Could not record meeting history: {e_hist}")

        self.after(500, self._destroy_safe)

    def _on_snooze_selected(self, choice: str):
        if self._is_resolved:
            return
        self._is_resolved = True
        self._cancel_timer()

        try:
            mins = 5
            if "1m" in choice:
                mins = 1
            elif "10m" in choice:
                mins = 10

            if not getattr(self, "is_preview", False):
                self.db.add_history(MeetingHistory(
                    meeting_id=self.meeting.id,
                    meeting_name=self.meeting.meeting_name,
                    meet_url=self.meeting.meet_url,
                    scheduled_time=f"{self.meeting.meeting_date} {self.meeting.meeting_time}",
                    launch_time=datetime.now().isoformat(),
                    status="snoozed",
                    notes=f"Snoozed by user for {mins} minutes."
                ))

            if self.on_snooze:
                self.on_snooze(self.meeting, mins)
        except Exception as e_snz:
            logger.error(f"Error handling snooze: {e_snz}")
        finally:
            self._destroy_safe()

    def _on_cancel(self):
        if self._is_resolved:
            return
        self._is_resolved = True
        self._cancel_timer()

        try:
            if not getattr(self, "is_preview", False):
                self.db.add_history(MeetingHistory(
                    meeting_id=self.meeting.id,
                    meeting_name=self.meeting.meeting_name,
                    meet_url=self.meeting.meet_url,
                    scheduled_time=f"{self.meeting.meeting_date} {self.meeting.meeting_time}",
                    launch_time=datetime.now().isoformat(),
                    status="cancelled",
                    notes="Cancelled by user from popup."
                ))
        except Exception as e_hist:
            logger.warning(f"Could not record cancellation history: {e_hist}")
        finally:
            self._destroy_safe()

    def _cancel_timer(self):
        if self._timer_id:
            try:
                self.after_cancel(self._timer_id)
            except Exception:
                pass
            self._timer_id = None

    def _destroy_safe(self):
        self._cancel_timer()
        if hasattr(self, "video_player") and self.video_player:
            try:
                self.video_player.stop()
                self.video_player = None
            except Exception:
                pass
        if self.on_close_cb:
            try:
                self.on_close_cb()
            except Exception:
                pass
        try:
            self.withdraw()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
