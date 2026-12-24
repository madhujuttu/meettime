"""
Main Application Window for MeetTime.
Orchestrates sidebar navigation, view swapping, meeting actions,
system tray icon integration, and popup trigger dispatch.
"""
import os
import sys
import threading
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict
import ctypes
import tkinter as tk

import customtkinter as ctk
from PIL import Image

try:
    import pystray
    from pystray import MenuItem as item, Menu
    PYSTRAY_AVAILABLE = True
except ImportError:
    PYSTRAY_AVAILABLE = False

from database.database import DatabaseManager
from database.models import Meeting
from scheduler.scheduler import MeetingScheduler
from services.browser_service import BrowserService
from services.notification_service import NotificationService
from services.video_bg_service import (
    VideoBackgroundPlayer,
    get_main_window_video_path,
    is_main_video_bg_available
)

COLORKEY_HEX = "#010203"
COLORKEY_INT = 0x00030201

from .dashboard import DashboardView
from .meetings import MeetingsView
from .add_meeting import AddMeetingView
from .calendar import CalendarView
from .analytics import AnalyticsView
from .prep_workspace import MeetingPrepWorkspace, PrepWorkspaceView
from .settings import SettingsView
from .about import AboutView
from .popup import MeetingPopupDialog

logger = logging.getLogger("MeetTime.MainWindow")


class MainWindow(ctk.CTk):
    def __init__(self, db: DatabaseManager):
        super().__init__()
        self.db = db

        # Initialize Notification Service
        self.notification_service = NotificationService()

        # Initialize Scheduler with V2 trigger callbacks
        self.scheduler = MeetingScheduler(
            db=self.db,
            on_meeting_trigger=self._on_scheduler_trigger,
            on_prep_trigger=self._on_prep_trigger,
            on_early_reminder_trigger=self._on_early_reminder_trigger
        )
        self.scheduler.on_scheduler_updated = self._on_scheduler_updated

        # Load initial settings
        settings = self.db.get_all_settings()
        theme = settings.get("theme", "Dark")
        ctk.set_appearance_mode(theme)
        ctk.set_default_color_theme("blue")

        # Configure Main Window
        self.title("MeetTime V3 – Smart Meeting Scheduler")
        self.geometry("1100x720")
        self.minsize(980, 620)

        # Center on screen and bring to front
        self._center_window(1100, 720)
        self.lift()
        self.attributes("-topmost", True)
        self.after(150, lambda: self.attributes("-topmost", False))
        self.focus_force()

        # Resolve assets
        self.assets_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
        self.icon_ico = os.path.join(self.assets_dir, "app_icon.ico")
        self.icon_png = os.path.join(self.assets_dir, "icon.png")

        if os.path.exists(self.icon_ico):
            try:
                self.iconbitmap(self.icon_ico)
            except Exception:
                pass

        # Navigation state
        self._nav_buttons: Dict[str, ctk.CTkButton] = {}
        self._current_page = "Dashboard"
        self._active_popup = None

        # Video background state
        self.main_video_player: Optional[VideoBackgroundPlayer] = None
        self.main_bg_canvas: Optional[tk.Canvas] = None

        # Build Sidebar and Main View Container
        self._build_layout()

        # Bind Global Keyboard Shortcuts
        self._bind_shortcuts()

        # Setup System Tray
        self._tray_icon = None
        self._tray_thread = None
        if PYSTRAY_AVAILABLE:
            self._setup_system_tray()

        # Single-instance restore event listener (allows launching .exe to restore window when in background/tray)
        self._restore_event = None
        self._setup_restore_event_listener()

        # Intercept window close
        self.protocol("WM_DELETE_WINDOW", self._on_window_close_request)

        # Start Scheduler
        self.scheduler.start()

        # Initial view
        self.navigate_to("Dashboard")

    def _bind_shortcuts(self):
        """Register application-wide keyboard shortcuts."""
        self.bind("<Control-n>", lambda e: self.navigate_to("Add Meeting"))
        self.bind("<Control-N>", lambda e: self.navigate_to("Add Meeting"))
        self.bind("<Control-d>", lambda e: self.navigate_to("Dashboard"))
        self.bind("<Control-D>", lambda e: self.navigate_to("Dashboard"))
        self.bind("<Control-m>", lambda e: self.navigate_to("My Meetings"))
        self.bind("<Control-M>", lambda e: self.navigate_to("My Meetings"))
        self.bind("<Control-c>", lambda e: self.navigate_to("Calendar"))
        self.bind("<Control-C>", lambda e: self.navigate_to("Calendar"))
        self.bind("<Control-p>", lambda e: self.navigate_to("Preparation Workspace"))
        self.bind("<Control-P>", lambda e: self.navigate_to("Preparation Workspace"))
        self.bind("<Control-a>", lambda e: self.navigate_to("Analytics"))
        self.bind("<Control-A>", lambda e: self.navigate_to("Analytics"))
        self.bind("<Control-s>", lambda e: self.navigate_to("Settings"))
        self.bind("<Control-S>", lambda e: self.navigate_to("Settings"))
        self.bind("<F5>", lambda e: self._refresh_active_view())

    def _center_window(self, width: int, height: int):
        self.update_idletasks()
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_layout(self):
        # Two main panels: Sidebar (Left) and Content (Right)
        self.grid_columnconfigure(0, weight=0)  # Fixed sidebar width
        self.grid_columnconfigure(1, weight=1)  # Expandable content
        self.grid_rowconfigure(0, weight=1)

        # Video Background (Hardware-accelerated ambient video across all modules)
        main_vpath = get_main_window_video_path(self.db)
        if is_main_video_bg_available(self.db) and main_vpath:
            try:
                self.main_bg_canvas = tk.Canvas(self, highlightthickness=0, bd=0, bg="#0B0F19")
                self.main_bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)
                self.main_video_player = VideoBackgroundPlayer(
                    self.main_bg_canvas,
                    video_path=main_vpath,
                    width=1100,
                    height=720,
                    target_fps=30
                )
                self.main_video_player.start()
                self.bind("<Configure>", self._on_window_resized, add=True)
            except Exception as e:
                logger.error(f"Could not initialize main window video background: {e}")

        # Sidebar Frame
        self.sidebar_frame = ctk.CTkFrame(
            self,
            width=240,
            corner_radius=0,
            fg_color=("#F8FAFC", "#0F172A"),
            border_width=1,
            border_color=("#E2E8F0", "#1E293B")
        )
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_propagate(False)

        # Content Area Frame
        if self.main_video_player:
            self.content_frame = tk.Frame(self, bg=COLORKEY_HEX)
            if sys.platform == "win32":
                try:
                    self.content_frame.update_idletasks()
                    h = self.content_frame.winfo_id()
                    user32 = ctypes.windll.user32
                    old_style = user32.GetWindowLongW(h, -20)
                    user32.SetWindowLongW(h, -20, old_style | 0x00080000)
                    user32.SetLayeredWindowAttributes(h, COLORKEY_INT, 0, 1)
                except Exception:
                    pass
        else:
            self.content_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.content_frame.grid(row=0, column=1, sticky="nsew")

        # --- Sidebar Header: Logo & Name ---
        brand_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        brand_frame.pack(fill="x", padx=18, pady=(24, 28))

        brand_title = ctk.CTkLabel(
            brand_frame,
            text="⚡ MeetTime",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=("#1D4ED8", "#60A5FA")
        )
        brand_title.pack(anchor="w")

        brand_sub = ctk.CTkLabel(
            brand_frame,
            text="Smart Meet Scheduler",
            font=ctk.CTkFont(size=11),
            text_color=("#64748B", "#94A3B8")
        )
        brand_sub.pack(anchor="w", pady=(1, 0))

        # --- Sidebar Navigation Menu ---
        nav_items = [
            ("Dashboard", "📊  Dashboard"),
            ("My Meetings", "📋  My Meetings"),
            ("Calendar", "📅  Calendar"),
            ("Preparation Workspace", "📝  Prep Workspace"),
            ("Analytics", "📈  Analytics"),
            ("Settings", "⚙️  Settings"),
            ("About", "ℹ️  About")
        ]

        for page_key, label in nav_items:
            btn = ctk.CTkButton(
                self.sidebar_frame,
                text=label,
                font=ctk.CTkFont(size=13, weight="bold"),
                height=42,
                anchor="w",
                corner_radius=10,
                fg_color="transparent",
                text_color=("#475569", "#94A3B8"),
                hover_color=("#E2E8F0", "#1E293B"),
                command=lambda k=page_key: self.navigate_to(k)
            )
            btn.pack(fill="x", padx=14, pady=4)
            self._nav_buttons[page_key] = btn

        # --- Sidebar Footer: Status & Active Job Pulse ---
        footer_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        footer_frame.pack(side="bottom", fill="x", padx=16, pady=20)

        self.sidebar_status_box = ctk.CTkFrame(
            footer_frame,
            fg_color=("#DCFCE7", "#064E3B"),
            corner_radius=10
        )
        self.sidebar_status_box.pack(fill="x")

        self.sidebar_status_lbl = ctk.CTkLabel(
            self.sidebar_status_box,
            text="● Engine Active",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("#16A34A", "#34D399"),
            padx=12,
            pady=6
        )
        self.sidebar_status_lbl.pack()

        # Exit application button (cleanly terminates background processes)
        exit_btn = ctk.CTkButton(
            footer_frame,
            text="🚪  Exit App",
            font=ctk.CTkFont(size=12, weight="bold"),
            height=32,
            corner_radius=8,
            fg_color="#DC2626",
            hover_color="#B91C1C",
            command=self.exit_app
        )
        exit_btn.pack(fill="x", pady=(10, 0))

    def navigate_to(self, page_name: str, meeting_context: Optional[Meeting] = None):
        """Switch current view in the content area."""
        self._current_page = page_name

        # Update sidebar button highlighting
        for key, btn in self._nav_buttons.items():
            if key == page_name:
                btn.configure(
                    fg_color=("#E0E7FF", "#1E1B4B"),
                    text_color=("#2563EB", "#818CF8")
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    text_color=("#475569", "#94A3B8")
                )

        # Clear existing content view
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        # Instantiate requested view
        if page_name == "Dashboard":
            self.current_view = DashboardView(
                self.content_frame,
                db=self.db,
                on_navigate=self.navigate_to,
                on_meeting_action=self.handle_meeting_action,
                on_open_prep=self.open_prep_workspace
            )
            self.current_view.pack(fill="both", expand=True)

        elif page_name == "My Meetings":
            self.current_view = MeetingsView(
                self.content_frame,
                db=self.db,
                on_navigate=self.navigate_to,
                on_meeting_action=self.handle_meeting_action,
                on_open_prep=self.open_prep_workspace
            )
            self.current_view.pack(fill="both", expand=True)

        elif page_name == "Add Meeting":
            self.current_view = AddMeetingView(
                self.content_frame,
                db=self.db,
                meeting_to_edit=meeting_context,
                on_saved=self._on_meeting_saved,
                on_cancel=lambda: self.navigate_to("My Meetings")
            )
            self.current_view.pack(fill="both", expand=True)

        elif page_name == "Calendar":
            self.current_view = CalendarView(
                self.content_frame,
                db=self.db,
                on_navigate=self.navigate_to,
                on_meeting_action=self.handle_meeting_action,
                on_open_prep=self.open_prep_workspace
            )
            self.current_view.pack(fill="both", expand=True)

        elif page_name == "Preparation Workspace":
            self.current_view = PrepWorkspaceView(
                self.content_frame,
                db=self.db,
                on_navigate=self.navigate_to,
                on_meeting_action=self.handle_meeting_action,
                selected_meeting=meeting_context
            )
            self.current_view.pack(fill="both", expand=True)

        elif page_name == "Analytics":
            self.current_view = AnalyticsView(
                self.content_frame,
                db=self.db,
                on_navigate=self.navigate_to
            )
            self.current_view.pack(fill="both", expand=True)

        elif page_name == "Settings":
            self.current_view = SettingsView(
                self.content_frame,
                db=self.db,
                on_theme_changed=self._on_theme_changed,
                on_settings_saved=self._on_settings_saved
            )
            self.current_view.pack(fill="both", expand=True)

        elif page_name == "About":
            self.current_view = AboutView(self.content_frame, db=self.db)
            self.current_view.pack(fill="both", expand=True)

        # Apply module transparency so video background shines through behind cards
        if getattr(self, "main_video_player", None):
            self.after(40, lambda v=self.current_view: self._apply_module_transparency(v))
            self.after(180, lambda v=self.current_view: self._apply_module_transparency(v))

    def _apply_module_transparency(self, view):
        """Make all container frames and scrollable frames of the loaded module transparent so the video shines through."""
        if not getattr(self, "main_video_player", None):
            return
        if sys.platform != "win32":
            return
        try:
            user32 = ctypes.windll.user32
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x00080000
            LWA_COLORKEY = 0x00000001

            def find_widgets(root):
                res = [root]
                try:
                    for child in root.winfo_children():
                        res.extend(find_widgets(child))
                except Exception:
                    pass
                return res

            all_w = find_widgets(view)
            targets = [self.content_frame, view]

            for w in all_w:
                if isinstance(w, ctk.CTkScrollableFrame):
                    targets.extend([w, getattr(w, '_parent_canvas', None), getattr(w, '_parent_frame', None)])
                elif isinstance(w, (ctk.CTkFrame, tk.Frame)):
                    if hasattr(w, "cget"):
                        try:
                            if w.cget("fg_color") == "transparent":
                                targets.append(w)
                        except Exception:
                            targets.append(w)

            seen = set()
            for w in targets:
                if w is None or id(w) in seen:
                    continue
                seen.add(id(w))
                try:
                    if hasattr(w, 'configure'):
                        try:
                            w.configure(fg_color=COLORKEY_HEX, bg_color=COLORKEY_HEX)
                        except Exception:
                            try:
                                w.configure(bg=COLORKEY_HEX)
                            except Exception:
                                pass
                    h = w.winfo_id()
                    old_style = user32.GetWindowLongW(h, GWL_EXSTYLE)
                    user32.SetWindowLongW(h, GWL_EXSTYLE, old_style | WS_EX_LAYERED)
                    user32.SetLayeredWindowAttributes(h, COLORKEY_INT, 0, LWA_COLORKEY)
                except Exception:
                    pass
        except Exception as e:
            logger.debug(f"Transparency notice: {e}")

    def _on_window_resized(self, event):
        """Update video background dimensions when main window is resized."""
        if event.widget == self and getattr(self, "main_video_player", None):
            w = self.winfo_width()
            h = self.winfo_height()
            if w > 200 and h > 200:
                self.main_video_player.set_dimensions(w, h)

    def handle_meeting_action(self, action: str, meeting: Meeting):
        """Handle actions like opening URL, toggling enabled, deleting, prep workspace."""
        if action == "open":
            browser_choice = self.db.get_setting("default_browser", "Default System")
            BrowserService.open_url(meeting.meet_url, browser_choice, meeting_name=meeting.meeting_name)

        elif action == "toggle_enabled":
            if meeting.is_enabled:
                self.scheduler.schedule_meeting(meeting)
            else:
                self.scheduler.cancel_meeting(meeting.id)
            self._refresh_active_view()

        elif action == "delete":
            self.scheduler.cancel_meeting(meeting.id)
            self._refresh_active_view()

        elif action == "prep":
            self.navigate_to("Preparation Workspace", meeting)

        elif action == "mark_attended":
            self.db.mark_attendance(meeting.id, "Attended")
            self._refresh_active_view()

        elif action == "mark_missed":
            self.db.mark_attendance(meeting.id, "Missed")
            self._refresh_active_view()

    def open_prep_workspace(self, meeting: Meeting):
        """Open the meeting preparation workspace modal."""
        try:
            fresh = self.db.get_meeting_by_id(meeting.id) if meeting.id else meeting
            ws = MeetingPrepWorkspace(
                self,
                meeting=fresh or meeting,
                db=self.db,
                on_saved=self._refresh_active_view
            )
            return ws
        except Exception as e:
            logger.error(f"Error opening prep workspace: {e}", exc_info=True)
            return None
            self._refresh_active_view()

    def _on_meeting_saved(self, meeting: Meeting):
        """Called when a meeting is created or updated in AddMeetingView."""
        self.scheduler.schedule_meeting(meeting)
        self.navigate_to("My Meetings")

    def _on_theme_changed(self, theme_choice: str):
        ctk.set_appearance_mode(theme_choice)

    def _on_settings_saved(self):
        self._refresh_active_view()

    def _refresh_active_view(self):
        if hasattr(self, "current_view") and hasattr(self.current_view, "refresh_data"):
            try:
                self.current_view.refresh_data()
            except Exception:
                pass

    # ---------------- Scheduler Callbacks ----------------

    def _on_scheduler_trigger(self, meeting: Meeting):
        """Dispatched from background scheduler thread when meeting time arrives."""
        # Must execute on main GUI thread
        self.after(0, lambda: self._show_meeting_popup(meeting))

    def _on_scheduler_updated(self):
        """Dispatched when scheduler jobs or data are updated."""
        self.after(0, self._refresh_active_view)

    def _show_meeting_popup(self, meeting: Meeting):
        """Display the smart automatic reminder popup."""
        logger.info(f"Showing meeting reminder popup for: {meeting.meeting_name}")
        # Bring main app or popup to front
        self.deiconify()
        self.lift()

        # If another popup is active, don't crash - open stacked or reuse
        try:
            popup = MeetingPopupDialog(
                self,
                meeting=meeting,
                db=self.db,
                notification_service=self.notification_service,
                on_snooze=self._on_meeting_snoozed,
                on_close=self._on_popup_closed,
                on_open_prep=self.open_prep_workspace
            )
            self._active_popup = popup
        except Exception as e:
            logger.error(f"Error opening popup: {e}", exc_info=True)

    def _on_prep_trigger(self, meeting: Meeting):
        """Dispatched from background scheduler thread when preparation lead time arrives."""
        self.after(0, lambda: self._handle_prep_trigger(meeting))

    def _handle_prep_trigger(self, meeting: Meeting):
        logger.info(f"Preparation lead time triggered for: {meeting.meeting_name}")
        sound_enabled = self.db.get_setting("notification_sound", "true").lower() == "true"
        if sound_enabled:
            self.notification_service.play_chime()
        self.notification_service.show_toast(
            title=f"⚡ Prep Time: {meeting.meeting_name}",
            message=f"Meeting starts in {meeting.prep_time_minutes} min. Opening preparation workspace..."
        )
        self.deiconify()
        self.lift()
        self.open_prep_workspace(meeting)

    def _on_early_reminder_trigger(self, meeting: Meeting):
        """Dispatched from background scheduler thread when early reminder arrives."""
        self.after(0, lambda: self._handle_early_reminder(meeting))

    def _handle_early_reminder(self, meeting: Meeting):
        logger.info(f"Early reminder triggered for: {meeting.meeting_name}")
        sound_enabled = self.db.get_setting("notification_sound", "true").lower() == "true"
        if sound_enabled:
            self.notification_service.play_chime()
        mins = meeting.custom_reminder_minutes or 10
        self.notification_service.show_toast(
            title=f"⏰ Upcoming Meeting: {meeting.meeting_name}",
            message=f"Your {meeting.platform} meeting is scheduled in {mins} minutes ({meeting.meeting_time})."
        )

    def _on_meeting_snoozed(self, meeting: Meeting, minutes: int):
        """Handle user clicking snooze on popup."""
        snooze_dt = datetime.now() + timedelta(minutes=minutes)
        # Schedule temporary trigger in scheduler
        self.scheduler._scheduler.add_job(
            func=self.scheduler._execute_meeting_trigger,
            trigger="date",
            run_date=snooze_dt,
            args=[meeting.id],
            id=f"snooze_{meeting.id}_{int(datetime.now().timestamp())}",
            replace_existing=True
        )
        self.notification_service.show_toast(
            title=f"Snoozed: {meeting.meeting_name}",
            message=f"Will remind you again in {minutes} minutes."
        )

    def _on_popup_closed(self):
        self._active_popup = None
        self._refresh_active_view()

    # ---------------- System Tray Integration ----------------

    def _setup_system_tray(self):
        """Initialize system tray icon with pystray."""
        try:
            # Load icon image
            if os.path.exists(self.icon_png):
                tray_image = Image.open(self.icon_png)
            else:
                tray_image = Image.new("RGBA", (64, 64), (37, 99, 235, 255))

            menu = Menu(
                item("Open MeetTime", self._tray_on_open_clicked, default=True),
                item("+ Schedule Meeting", self._tray_on_add_clicked),
                Menu.SEPARATOR,
                item("Exit", self._tray_on_exit_clicked)
            )

            self._tray_icon = pystray.Icon(
                "MeetTime",
                tray_image,
                "MeetTime – Smart Google Meet Scheduler",
                menu
            )

            # Run tray in separate background thread with exception safety
            def _run_tray_safe():
                try:
                    self._tray_icon.run()
                except Exception as ex:
                    logger.warning(f"System tray icon could not run: {ex}")

            self._tray_thread = threading.Thread(target=_run_tray_safe, daemon=True)
            self._tray_thread.start()
        except Exception as e:
            logger.warning(f"Could not initialize system tray: {e}")

    def _tray_on_open_clicked(self, icon=None, item=None):
        self.after(0, self.restore_from_tray)

    def _tray_on_add_clicked(self, icon=None, item=None):
        self.after(0, lambda: (self.restore_from_tray(), self.navigate_to("Add Meeting")))

    def _tray_on_exit_clicked(self, icon=None, item=None):
        self.after(0, self.exit_app)

    def restore_from_tray(self):
        """Restore window from tray to foreground."""
        self.deiconify()
        try:
            self.state("normal")
        except Exception:
            pass
        self.lift()
        self.attributes("-topmost", True)
        self.after(150, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def _setup_restore_event_listener(self):
        """Listen for external activation requests to restore window when running in background."""
        if sys.platform == "win32":
            try:
                import ctypes
                restore_event_name = "Local\\MeetTime_Restore_Event_v1"
                self._restore_event = ctypes.windll.kernel32.CreateEventW(None, False, False, restore_event_name)
                self._check_restore_event()
            except Exception as e:
                logger.debug(f"Restore event setup notice: {e}")

    def _check_restore_event(self):
        """Poll the restore event; if signaled, bring window back to foreground."""
        if getattr(self, "_restore_event", None) and sys.platform == "win32":
            try:
                import ctypes
                res = ctypes.windll.kernel32.WaitForSingleObject(self._restore_event, 0)
                if res == 0:  # WAIT_OBJECT_0
                    self.restore_from_tray()
            except Exception:
                pass
        self.after(500, self._check_restore_event)

    def _on_window_close_request(self):
        """Handle window close button (X)."""
        close_to_tray = self.db.get_setting("close_to_tray", "true").lower() == "true"
        if close_to_tray and self._tray_icon:
            self.withdraw()
            self.notification_service.show_toast(
                title="MeetTime is Running",
                message="MeetTime is still active in the background. Click the system tray icon to open."
            )
        else:
            self.exit_app()

    def exit_app(self):
        """Cleanly stop background scheduler, tray icon, and exit."""
        logger.info("Exiting MeetTime application...")
        # Stop auto-join watchers
        try:
            from services.auto_join_service import AutoJoinService
            AutoJoinService.stop_all()
        except Exception:
            pass

        # Shutdown scheduler
        if self.scheduler:
            self.scheduler.shutdown()

        # Stop system tray icon
        if self._tray_icon:
            try:
                self._tray_icon.stop()
            except Exception:
                pass

        # Close restore event handle
        if hasattr(self, "_restore_event") and self._restore_event and sys.platform == "win32":
            try:
                import ctypes
                ctypes.windll.kernel32.CloseHandle(self._restore_event)
                self._restore_event = None
            except Exception:
                pass

        # Stop main window video background player
        if hasattr(self, "main_video_player") and self.main_video_player:
            try:
                self.main_video_player.stop()
            except Exception:
                pass

        # Destroy GUI
        try:
            self.destroy()
        except Exception:
            pass
        sys.exit(0)
