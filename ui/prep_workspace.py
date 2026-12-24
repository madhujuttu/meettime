"""
Meeting Preparation Workspace for MeetTime V2.
Allows users to prepare for meetings with agenda, personal notes,
pre-meeting task checklist, local document attachments, and a live meeting countdown.
"""
import os
import threading
import customtkinter as ctk
from datetime import datetime
from tkinter import filedialog, messagebox
from typing import Optional, Callable

from database.models import Meeting, MeetingNotes, MeetingTask, MeetingAttachment
from database.database import DatabaseManager
from services.browser_service import BrowserService
from services.attachment_service import AttachmentService
from services.ocr_service import extract_text_from_image


def _run_image_ocr_to_notes(parent, db: DatabaseManager, target_textbox: ctk.CTkTextbox, btn: ctk.CTkButton):
    """Pick an image (handwritten note or screenshot), extract text via Gemini Flash, and append to notes."""
    api_key = (db.get_setting("gemini_api_key", "") or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not api_key:
        dialog = ctk.CTkInputDialog(
            text="Enter your free Google AI Studio Gemini API key\n(from https://aistudio.google.com/):",
            title="Gemini API Key"
        )
        entered = dialog.get_input()
        if not entered or not entered.strip():
            return
        api_key = entered.strip()
        db.set_setting("gemini_api_key", api_key)

    file_path = filedialog.askopenfilename(
        parent=parent,
        title="Select Handwritten Note or Image",
        filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.heic *.bmp"), ("All Files", "*.*")]
    )
    if not file_path:
        return

    orig_text = btn.cget("text")
    btn.configure(state="disabled", text="Scanning...")

    def worker():
        ok, result = extract_text_from_image(file_path, api_key=api_key, mode="exact")

        def finish():
            try:
                btn.configure(state="normal", text=orig_text)
            except Exception:
                pass
            if not ok:
                messagebox.showerror("Scan Failed", result, parent=parent)
                return
            if not result:
                messagebox.showinfo("No Text Found", "No readable text was detected in the image.", parent=parent)
                return
            existing = target_textbox.get("1.0", "end-1c").strip()
            insert_text = f"\n\n{result}" if existing else result
            target_textbox.insert("end", insert_text)
            messagebox.showinfo("Text Extracted", "Extracted text was added to your notes. Click Save Notes to keep it.", parent=parent)

        try:
            parent.after(0, finish)
        except Exception:
            pass

    threading.Thread(target=worker, daemon=True, name="GeminiOcrWorker").start()


class MeetingPrepWorkspace(ctk.CTkToplevel):
    def __init__(
        self,
        parent,
        meeting: Meeting,
        db: DatabaseManager,
        on_close: Optional[Callable[[], None]] = None
    ):
        super().__init__(parent)
        self.meeting = meeting
        self.db = db
        self.on_close_cb = on_close

        self.title(f"Meeting Preparation – {self.meeting.meeting_name}")
        self.geometry("740x660")
        self.minsize(680, 580)

        # Center on screen
        self._center_window(740, 660)
        self.attributes("-topmost", True)
        self.lift()
        self.focus_force()

        self._clock_timer = None
        self._build_ui()
        self._load_data()
        self._tick_countdown()

    def _center_window(self, width: int, height: int):
        self.update_idletasks()
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_ui(self):
        # Main background container
        self.main_container = ctk.CTkFrame(self, corner_radius=16, fg_color=("#F1F5F9", "#0F172A"))
        self.main_container.pack(fill="both", expand=True, padx=14, pady=14)

        # ---------------- TOP HERO HEADER ----------------
        hero_card = ctk.CTkFrame(self.main_container, corner_radius=14, fg_color=("#2563EB", "#1E1B4B"))
        hero_card.pack(fill="x", padx=16, pady=(16, 12))

        hero_inner = ctk.CTkFrame(hero_card, fg_color="transparent")
        hero_inner.pack(fill="x", padx=20, pady=16)

        # Left Info
        h_left = ctk.CTkFrame(hero_inner, fg_color="transparent")
        h_left.pack(side="left", fill="both", expand=True)

        # Platform + Prep Badge
        top_badge_row = ctk.CTkFrame(h_left, fg_color="transparent")
        top_badge_row.pack(anchor="w", pady=(0, 4))

        p_info = BrowserService.get_platform_info(self.meeting.platform)
        p_badge = ctk.CTkFrame(top_badge_row, fg_color=("#DBEAFE", "#312E81"), corner_radius=8)
        p_badge.pack(side="left")
        ctk.CTkLabel(
            p_badge,
            text=f"{self.meeting.platform_icon()} {self.meeting.platform_display_name()}",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#FFFFFF",
            padx=8,
            pady=2
        ).pack()

        prep_badge = ctk.CTkFrame(top_badge_row, fg_color=("#10B981", "#064E3B"), corner_radius=8)
        prep_badge.pack(side="left", padx=8)
        ctk.CTkLabel(
            prep_badge,
            text="PREPARATION WORKSPACE",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#FFFFFF",
            padx=8,
            pady=2
        ).pack()

        # Meeting Name
        lbl_title = ctk.CTkLabel(
            h_left,
            text=self.meeting.meeting_name,
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#FFFFFF"
        )
        lbl_title.pack(anchor="w")

        # Time subtext
        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")
        dur_text = f"({self.meeting.duration_minutes}m)" if self.meeting.has_fixed_duration() else "(No fixed end time)"
        time_text = (
            f"Scheduled for {self.meeting.formatted_date()} at {self.meeting.formatted_time(time_fmt)} {dur_text}"
        )
        lbl_sub = ctk.CTkLabel(
            h_left,
            text=time_text,
            font=ctk.CTkFont(size=12),
            text_color=("#BFDBFE", "#C7D2FE")
        )
        lbl_sub.pack(anchor="w", pady=(2, 0))

        # Right Live Countdown Box
        self.countdown_card = ctk.CTkFrame(hero_inner, fg_color=("#1D4ED8", "#312E81"), corner_radius=12)
        self.countdown_card.pack(side="right")

        cd_inner = ctk.CTkFrame(self.countdown_card, fg_color="transparent")
        cd_inner.pack(padx=16, pady=10)

        ctk.CTkLabel(
            cd_inner,
            text="STARTS IN",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=("#93C5FD", "#A5B4FC")
        ).pack()

        self.lbl_countdown = ctk.CTkLabel(
            cd_inner,
            text="--:--",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#FFFFFF"
        )
        self.lbl_countdown.pack()

        # ---------------- TABVIEW / WORKSPACE SECTIONS ----------------
        self.tabview = ctk.CTkTabview(
            self.main_container,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=14
        )
        self.tabview.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        self.tab_notes = self.tabview.add("📝 Agenda & Notes")
        self.tab_tasks = self.tabview.add("✅ Checklist Tasks")
        self.tab_files = self.tabview.add("📎 Document Attachments")

        self._build_tab_notes()
        self._build_tab_tasks()
        self._build_tab_files()

        # ---------------- BOTTOM ACTION BAR ----------------
        bottom_bar = ctk.CTkFrame(self.main_container, fg_color="transparent")
        bottom_bar.pack(fill="x", padx=16, pady=(0, 14))

        self.save_feedback = ctk.CTkLabel(
            bottom_bar,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#16A34A", "#34D399")
        )
        self.save_feedback.pack(side="left")

        btn_join = ctk.CTkButton(
            bottom_bar,
            text="🚀 Open Meeting Now",
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=self._on_join_now
        )
        btn_join.pack(side="right", padx=(8, 0))

        btn_save = ctk.CTkButton(
            bottom_bar,
            text="💾 Save Notes",
            height=38,
            font=ctk.CTkFont(size=13),
            fg_color=("#10B981", "#059669"),
            hover_color=("#059669", "#047857"),
            command=self._save_notes
        )
        btn_save.pack(side="right", padx=8)

        btn_close = ctk.CTkButton(
            bottom_bar,
            text="Close",
            height=38,
            width=80,
            font=ctk.CTkFont(size=13),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=self._on_close_clicked
        )
        btn_close.pack(side="right")

    # --- TAB 1: AGENDA & NOTES ---
    def _build_tab_notes(self):
        col_frame = ctk.CTkFrame(self.tab_notes, fg_color="transparent")
        col_frame.pack(fill="both", expand=True, padx=12, pady=10)
        col_frame.columnconfigure((0, 1), weight=1, uniform="notes")
        col_frame.rowconfigure(0, weight=1)

        # Left Column: Meeting Agenda
        left_col = ctk.CTkFrame(col_frame, fg_color="transparent")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(
            left_col,
            text="🎯 Meeting Agenda",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w", pady=(0, 4))

        self.txt_agenda = ctk.CTkTextbox(left_col, font=ctk.CTkFont(size=12))
        self.txt_agenda.pack(fill="both", expand=True)

        # Right Column: Personal Notes & Discussion Points
        right_col = ctk.CTkFrame(col_frame, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        notes_header = ctk.CTkFrame(right_col, fg_color="transparent")
        notes_header.pack(fill="x", pady=(0, 4))

        ctk.CTkLabel(
            notes_header,
            text="💡 Personal Notes & Discussion Points",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(side="left")

        scan_btn = ctk.CTkButton(
            notes_header,
            text="📷 Scan Image",
            height=26,
            width=102,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color=("#4F46E5", "#4338CA"),
            hover_color=("#4338CA", "#3730A3")
        )
        scan_btn.configure(
            command=lambda b=scan_btn: _run_image_ocr_to_notes(self, self.db, self.txt_notes, b)
        )
        scan_btn.pack(side="right")

        self.txt_notes = ctk.CTkTextbox(right_col, font=ctk.CTkFont(size=12))
        self.txt_notes.pack(fill="both", expand=True)

    # --- TAB 2: CHECKLIST TASKS ---
    def _build_tab_tasks(self):
        # Input bar for new task
        input_bar = ctk.CTkFrame(self.tab_tasks, fg_color="transparent")
        input_bar.pack(fill="x", padx=12, pady=(12, 10))

        self.task_entry = ctk.CTkEntry(
            input_bar,
            placeholder_text="Enter a task to complete before the meeting (e.g. Review slides, Test mic)...",
            height=36,
            font=ctk.CTkFont(size=12)
        )
        self.task_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.task_entry.bind("<Return>", lambda e: self._add_task())

        add_task_btn = ctk.CTkButton(
            input_bar,
            text="+ Add Task",
            height=36,
            width=100,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            command=self._add_task
        )
        add_task_btn.pack(side="right")

        # Scrollable list of tasks
        self.tasks_scroll = ctk.CTkScrollableFrame(self.tab_tasks, fg_color="transparent")
        self.tasks_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 10))

    # --- TAB 3: DOCUMENT ATTACHMENTS ---
    def _build_tab_files(self):
        top_bar = ctk.CTkFrame(self.tab_files, fg_color="transparent")
        top_bar.pack(fill="x", padx=12, pady=(12, 10))

        ctk.CTkLabel(
            top_bar,
            text="Local Documents & Resources (PDF, DOCX, XLSX, PPTX, TXT, PNG, JPG)",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(side="left")

        attach_btn = ctk.CTkButton(
            top_bar,
            text="📎 Attach Document...",
            height=34,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            command=self._browse_and_attach
        )
        attach_btn.pack(side="right")

        self.files_scroll = ctk.CTkScrollableFrame(self.tab_files, fg_color="transparent")
        self.files_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 10))

    # ---------------- DATA LOADING & PERSISTENCE ----------------

    def _load_data(self):
        # 1. Notes
        notes = self.db.get_meeting_notes(self.meeting.id)
        if notes:
            if notes.agenda:
                self.txt_agenda.insert("1.0", notes.agenda)
            if notes.personal_notes:
                self.txt_notes.insert("1.0", notes.personal_notes)

        # 2. Tasks
        self._refresh_tasks_list()

        # 3. Attachments
        self._refresh_files_list()

    def _save_notes(self):
        agenda_text = self.txt_agenda.get("1.0", "end-1c").strip()
        personal_text = self.txt_notes.get("1.0", "end-1c").strip()

        notes = MeetingNotes(
            meeting_id=self.meeting.id,
            agenda=agenda_text,
            personal_notes=personal_text
        )
        self.db.save_meeting_notes(notes)

        self.save_feedback.configure(text="✅ Notes saved successfully!")
        self.after(2500, lambda: self.save_feedback.configure(text=""))

    def _refresh_tasks_list(self):
        for w in self.tasks_scroll.winfo_children():
            w.destroy()

        tasks = self.db.get_meeting_tasks(self.meeting.id)
        if not tasks:
            empty_lbl = ctk.CTkLabel(
                self.tasks_scroll,
                text="No preparation tasks yet. Add one above to stay organized!",
                font=ctk.CTkFont(size=12),
                text_color=("#64748B", "#94A3B8"),
                pady=20
            )
            empty_lbl.pack()
            return

        for t in tasks:
            row = ctk.CTkFrame(self.tasks_scroll, fg_color=("#F8FAFC", "#0F172A"), corner_radius=8)
            row.pack(fill="x", pady=3)

            inner = ctk.CTkFrame(row, fg_color="transparent")
            inner.pack(fill="x", padx=10, pady=6)

            cb_var = ctk.IntVar(value=t.is_completed)
            cb = ctk.CTkCheckBox(
                inner,
                text=t.task_title,
                variable=cb_var,
                font=ctk.CTkFont(size=12),
                command=lambda tid=t.id: self._toggle_task(tid)
            )
            cb.pack(side="left", fill="x", expand=True)

            del_btn = ctk.CTkButton(
                inner,
                text="✕",
                width=28,
                height=26,
                font=ctk.CTkFont(size=11),
                fg_color=("#FEE2E2", "#450A0A"),
                text_color=("#DC2626", "#F87171"),
                hover_color=("#FECACA", "#7F1D1D"),
                command=lambda tid=t.id: self._delete_task(tid)
            )
            del_btn.pack(side="right")

    def _add_task(self):
        title = self.task_entry.get().strip()
        if not title:
            return
        t = MeetingTask(meeting_id=self.meeting.id, task_title=title, is_completed=0)
        self.db.add_meeting_task(t)
        self.task_entry.delete(0, "end")
        self._refresh_tasks_list()

    def _toggle_task(self, task_id: int):
        self.db.toggle_meeting_task(task_id)

    def _delete_task(self, task_id: int):
        self.db.delete_meeting_task(task_id)
        self._refresh_tasks_list()

    def _refresh_files_list(self):
        for w in self.files_scroll.winfo_children():
            w.destroy()

        attachments = self.db.get_meeting_attachments(self.meeting.id)
        if not attachments:
            empty_lbl = ctk.CTkLabel(
                self.files_scroll,
                text="No documents attached to this meeting yet.",
                font=ctk.CTkFont(size=12),
                text_color=("#64748B", "#94A3B8"),
                pady=20
            )
            empty_lbl.pack()
            return

        for a in attachments:
            row = ctk.CTkFrame(self.files_scroll, fg_color=("#F8FAFC", "#0F172A"), corner_radius=8)
            row.pack(fill="x", pady=4)

            inner = ctk.CTkFrame(row, fg_color="transparent")
            inner.pack(fill="x", padx=12, pady=8)

            # Icon + Name
            left = ctk.CTkFrame(inner, fg_color="transparent")
            left.pack(side="left", fill="both", expand=True)

            name_row = ctk.CTkFrame(left, fg_color="transparent")
            name_row.pack(anchor="w")

            ctk.CTkLabel(
                name_row,
                text=f"{a.get_icon()} {a.file_name}",
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=("#0F172A", "#F8FAFC")
            ).pack(side="left")

            # Check if file still exists on disk
            if not a.file_exists():
                warn_badge = ctk.CTkFrame(name_row, fg_color=("#FEE2E2", "#7F1D1D"), corner_radius=6)
                warn_badge.pack(side="left", padx=8)
                ctk.CTkLabel(
                    warn_badge,
                    text="⚠️ File Missing",
                    font=ctk.CTkFont(size=10, weight="bold"),
                    text_color=("#DC2626", "#FCA5A5"),
                    padx=6,
                    pady=1
                ).pack()

            # Path & size subtext
            ctk.CTkLabel(
                left,
                text=f"Size: {a.formatted_size()}   •   Path: {a.file_path}",
                font=ctk.CTkFont(size=11),
                text_color=("#64748B", "#94A3B8"),
                wraplength=480,
                justify="left"
            ).pack(anchor="w", pady=(2, 0))

            # Buttons: Open & Remove
            btn_box = ctk.CTkFrame(inner, fg_color="transparent")
            btn_box.pack(side="right")

            open_btn = ctk.CTkButton(
                btn_box,
                text="📂 Open",
                width=65,
                height=28,
                font=ctk.CTkFont(size=11),
                fg_color=("#2563EB", "#3B82F6"),
                command=lambda p=a.file_path: AttachmentService.open_file(p)
            )
            open_btn.pack(side="left", padx=(0, 6))

            del_btn = ctk.CTkButton(
                btn_box,
                text="✕ Remove",
                width=70,
                height=28,
                font=ctk.CTkFont(size=11),
                fg_color=("#FEE2E2", "#450A0A"),
                text_color=("#DC2626", "#F87171"),
                command=lambda aid=a.id: self._remove_attachment(aid)
            )
            del_btn.pack(side="left")

    def _browse_and_attach(self):
        file_path = filedialog.askopenfilename(
            title="Attach Document to Meeting",
            filetypes=[
                ("All Supported Files", "*.pdf;*.docx;*.xlsx;*.pptx;*.txt;*.png;*.jpg;*.jpeg;*.csv"),
                ("PDF Documents", "*.pdf"),
                ("Office Documents", "*.docx;*.xlsx;*.pptx"),
                ("Images", "*.png;*.jpg;*.jpeg"),
                ("Text Files", "*.txt;*.csv;*.md"),
                ("All Files", "*.*")
            ]
        )
        if file_path:
            success, _, err = AttachmentService.add_attachment(self.db, self.meeting.id, file_path)
            if success:
                self._refresh_files_list()
            else:
                self.save_feedback.configure(text=f"⚠️ {err}", text_color=("#DC2626", "#F87171"))

    def _remove_attachment(self, attachment_id: int):
        self.db.delete_meeting_attachment(attachment_id)
        self._refresh_files_list()

    # ---------------- LIVE COUNTDOWN & ACTIONS ----------------

    def _tick_countdown(self):
        dt = self.meeting.get_datetime()
        if dt:
            now = datetime.now()
            if dt > now:
                delta = dt - now
                mins, secs = divmod(int(delta.total_seconds()), 60)
                hrs, mins = divmod(mins, 60)
                if hrs > 0:
                    self.lbl_countdown.configure(text=f"{hrs:02d}h {mins:02d}m {secs:02d}s")
                else:
                    self.lbl_countdown.configure(text=f"{mins:02d}m {secs:02d}s")
            else:
                self.lbl_countdown.configure(text="Starting Now!", text_color="#34D399")

        self._clock_timer = self.after(1000, self._tick_countdown)

    def _on_join_now(self):
        settings = self.db.get_all_settings()
        browser = settings.get("default_browser", "Default System")
        BrowserService.open_url(self.meeting.meet_url, browser, meeting_name=self.meeting.meeting_name)

    def _on_close_clicked(self):
        self._save_notes()
        if self._clock_timer:
            try:
                self.after_cancel(self._clock_timer)
            except Exception:
                pass
        if self.on_close_cb:
            self.on_close_cb()
        self.destroy()

    def destroy(self):
        if self._clock_timer:
            try:
                self.after_cancel(self._clock_timer)
            except Exception:
                pass
        super().destroy()


class PrepWorkspaceView(ctk.CTkFrame):
    """
    Dedicated Preparation Workspace view embedded in the main navigation.
    Allows browsing meetings, selecting a meeting to prepare for,
    viewing/editing agenda & personal notes, managing checklist tasks,
    attaching local files, and directly launching meetings.
    """
    def __init__(
        self,
        parent,
        db: DatabaseManager,
        on_navigate: Callable[[str, Optional[Meeting]], None],
        on_meeting_action: Optional[Callable[[str, Meeting], None]] = None,
        selected_meeting: Optional[Meeting] = None
    ):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.on_navigate = on_navigate
        self.on_meeting_action = on_meeting_action
        self.meeting: Optional[Meeting] = selected_meeting
        self._meetings_cache: list[Meeting] = []
        self._clock_timer = None

        self._build_ui()
        self._load_meetings_selector()
        if self.meeting:
            self._display_meeting(self.meeting)
        else:
            self._select_first_upcoming()

    def _build_ui(self):
        # Top Selector Bar
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=24, pady=(20, 12))

        left_sel = ctk.CTkFrame(top_bar, fg_color="transparent")
        left_sel.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            left_sel,
            text="Meeting:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(side="left", padx=(0, 10))

        self.combo_meetings = ctk.CTkComboBox(
            left_sel,
            values=["Loading meetings..."],
            width=360,
            height=34,
            command=self._on_meeting_selected_from_combo
        )
        self.combo_meetings.pack(side="left")

        # Refresh / New meeting buttons
        right_actions = ctk.CTkFrame(top_bar, fg_color="transparent")
        right_actions.pack(side="right")

        ctk.CTkButton(
            right_actions,
            text="🔄 Refresh",
            width=90,
            height=34,
            font=ctk.CTkFont(size=12),
            fg_color=("#EEF2F6", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=self._load_meetings_selector
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            right_actions,
            text="+ Schedule Meeting",
            height=34,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            command=lambda: self.on_navigate("Add Meeting", None)
        ).pack(side="left")

        # Main Workspace Container Area
        self.workspace_container = ctk.CTkFrame(self, corner_radius=16, fg_color=("#F1F5F9", "#0F172A"))
        self.workspace_container.pack(fill="both", expand=True, padx=24, pady=(0, 20))

    def _load_meetings_selector(self):
        meetings = self.db.get_all_meetings()
        self._meetings_cache = [m for m in meetings if m.status != "Deleted"]

        if not self._meetings_cache:
            self.combo_meetings.configure(values=["No meetings available"])
            self.combo_meetings.set("No meetings available")
            self._render_empty_state()
            return

        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")

        display_options = []
        for m in self._meetings_cache:
            display_options.append(f"{m.meeting_name} ({m.formatted_date()} {m.formatted_time(time_fmt)})")

        self.combo_meetings.configure(values=display_options)

        if self.meeting:
            match_str = f"{self.meeting.meeting_name} ({self.meeting.formatted_date()} {self.meeting.formatted_time(time_fmt)})"
            if match_str in display_options:
                self.combo_meetings.set(match_str)
            else:
                self.combo_meetings.set(display_options[0])
                self._display_meeting(self._meetings_cache[0])
        else:
            self._select_first_upcoming()

    def _select_first_upcoming(self):
        upcoming = self.db.get_upcoming_meetings(limit=1)
        if upcoming:
            self.meeting = upcoming[0]
            settings = self.db.get_all_settings()
            time_fmt = settings.get("time_format", "12-hour")
            self.combo_meetings.set(f"{self.meeting.meeting_name} ({self.meeting.formatted_date()} {self.meeting.formatted_time(time_fmt)})")
            self._display_meeting(self.meeting)
        elif self._meetings_cache:
            self.meeting = self._meetings_cache[0]
            settings = self.db.get_all_settings()
            time_fmt = settings.get("time_format", "12-hour")
            self.combo_meetings.set(f"{self.meeting.meeting_name} ({self.meeting.formatted_date()} {self.meeting.formatted_time(time_fmt)})")
            self._display_meeting(self.meeting)
        else:
            self._render_empty_state()

    def _on_meeting_selected_from_combo(self, choice: str):
        for m in self._meetings_cache:
            settings = self.db.get_all_settings()
            time_fmt = settings.get("time_format", "12-hour")
            opt_str = f"{m.meeting_name} ({m.formatted_date()} {m.formatted_time(time_fmt)})"
            if opt_str == choice:
                self._display_meeting(m)
                break

    def _render_empty_state(self):
        for w in self.workspace_container.winfo_children():
            w.destroy()

        empty_box = ctk.CTkFrame(self.workspace_container, fg_color="transparent")
        empty_box.pack(expand=True, pady=60)

        ctk.CTkLabel(
            empty_box,
            text="📝",
            font=ctk.CTkFont(size=48)
        ).pack(pady=(0, 12))

        ctk.CTkLabel(
            empty_box,
            text="No Meetings Available for Preparation",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(pady=(0, 6))

        ctk.CTkLabel(
            empty_box,
            text="Schedule a meeting first to prepare agenda, notes, tasks, and document attachments.",
            font=ctk.CTkFont(size=13),
            text_color=("#64748B", "#94A3B8"),
            wraplength=400,
            justify="center"
        ).pack(pady=(0, 16))

        ctk.CTkButton(
            empty_box,
            text="+ Schedule a Meeting",
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            command=lambda: self.on_navigate("Add Meeting", None)
        ).pack()

    def _display_meeting(self, meeting: Meeting):
        self.meeting = meeting
        if self._clock_timer:
            try:
                self.after_cancel(self._clock_timer)
            except Exception:
                pass
            self._clock_timer = None

        for w in self.workspace_container.winfo_children():
            w.destroy()

        # ---------------- HERO HEADER ----------------
        hero_card = ctk.CTkFrame(self.workspace_container, corner_radius=14, fg_color=("#2563EB", "#1E1B4B"))
        hero_card.pack(fill="x", padx=16, pady=(16, 12))

        hero_inner = ctk.CTkFrame(hero_card, fg_color="transparent")
        hero_inner.pack(fill="x", padx=20, pady=16)

        h_left = ctk.CTkFrame(hero_inner, fg_color="transparent")
        h_left.pack(side="left", fill="both", expand=True)

        top_badge_row = ctk.CTkFrame(h_left, fg_color="transparent")
        top_badge_row.pack(anchor="w", pady=(0, 4))

        p_badge = ctk.CTkFrame(top_badge_row, fg_color=("#DBEAFE", "#312E81"), corner_radius=8)
        p_badge.pack(side="left")
        ctk.CTkLabel(
            p_badge,
            text=f"{self.meeting.platform_icon()} {self.meeting.platform_display_name()}",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#FFFFFF",
            padx=8,
            pady=2
        ).pack()

        prep_badge = ctk.CTkFrame(top_badge_row, fg_color=("#10B981", "#064E3B"), corner_radius=8)
        prep_badge.pack(side="left", padx=8)
        ctk.CTkLabel(
            prep_badge,
            text="PREPARATION WORKSPACE",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#FFFFFF",
            padx=8,
            pady=2
        ).pack()

        lbl_title = ctk.CTkLabel(
            h_left,
            text=self.meeting.meeting_name,
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#FFFFFF"
        )
        lbl_title.pack(anchor="w")

        settings = self.db.get_all_settings()
        time_fmt = settings.get("time_format", "12-hour")
        dur_text = f"({self.meeting.duration_minutes}m)" if self.meeting.has_fixed_duration() else "(No fixed end time)"
        time_text = (
            f"Scheduled for {self.meeting.formatted_date()} at {self.meeting.formatted_time(time_fmt)} {dur_text}"
        )
        lbl_sub = ctk.CTkLabel(
            h_left,
            text=time_text,
            font=ctk.CTkFont(size=12),
            text_color=("#BFDBFE", "#C7D2FE")
        )
        lbl_sub.pack(anchor="w", pady=(2, 0))

        # Right Live Countdown Box
        self.countdown_card = ctk.CTkFrame(hero_inner, fg_color=("#1D4ED8", "#312E81"), corner_radius=12)
        self.countdown_card.pack(side="right")

        cd_inner = ctk.CTkFrame(self.countdown_card, fg_color="transparent")
        cd_inner.pack(padx=16, pady=10)

        ctk.CTkLabel(
            cd_inner,
            text="STARTS IN",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=("#93C5FD", "#A5B4FC")
        ).pack()

        self.lbl_countdown = ctk.CTkLabel(
            cd_inner,
            text="--:--",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#FFFFFF"
        )
        self.lbl_countdown.pack()

        # ---------------- TABVIEW ----------------
        self.tabview = ctk.CTkTabview(
            self.workspace_container,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=14
        )
        self.tabview.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        self.tab_notes = self.tabview.add("📝 Agenda & Notes")
        self.tab_tasks = self.tabview.add("✅ Checklist Tasks")
        self.tab_files = self.tabview.add("📎 Document Attachments")

        self._build_tab_notes()
        self._build_tab_tasks()
        self._build_tab_files()

        # ---------------- BOTTOM ACTION BAR ----------------
        bottom_bar = ctk.CTkFrame(self.workspace_container, fg_color="transparent")
        bottom_bar.pack(fill="x", padx=16, pady=(0, 14))

        self.save_feedback = ctk.CTkLabel(
            bottom_bar,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#16A34A", "#34D399")
        )
        self.save_feedback.pack(side="left")

        btn_join = ctk.CTkButton(
            bottom_bar,
            text="🚀 Open Meeting Now",
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=self._on_join_now
        )
        btn_join.pack(side="right", padx=(8, 0))

        btn_save = ctk.CTkButton(
            bottom_bar,
            text="💾 Save Notes",
            height=38,
            font=ctk.CTkFont(size=13),
            fg_color=("#10B981", "#059669"),
            hover_color=("#059669", "#047857"),
            command=self._save_notes
        )
        btn_save.pack(side="right")

        self._load_data()
        self._tick_countdown()

    def _build_tab_notes(self):
        col_frame = ctk.CTkFrame(self.tab_notes, fg_color="transparent")
        col_frame.pack(fill="both", expand=True, padx=12, pady=10)
        col_frame.columnconfigure((0, 1), weight=1, uniform="notes")
        col_frame.rowconfigure(0, weight=1)

        left_col = ctk.CTkFrame(col_frame, fg_color="transparent")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(
            left_col,
            text="🎯 Meeting Agenda",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w", pady=(0, 4))

        self.txt_agenda = ctk.CTkTextbox(left_col, font=ctk.CTkFont(size=12))
        self.txt_agenda.pack(fill="both", expand=True)

        right_col = ctk.CTkFrame(col_frame, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        notes_header = ctk.CTkFrame(right_col, fg_color="transparent")
        notes_header.pack(fill="x", pady=(0, 4))

        ctk.CTkLabel(
            notes_header,
            text="💡 Personal Notes & Discussion Points",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(side="left")

        scan_btn = ctk.CTkButton(
            notes_header,
            text="📷 Scan Image",
            height=26,
            width=102,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color=("#4F46E5", "#4338CA"),
            hover_color=("#4338CA", "#3730A3")
        )
        scan_btn.configure(
            command=lambda b=scan_btn: _run_image_ocr_to_notes(self, self.db, self.txt_notes, b)
        )
        scan_btn.pack(side="right")

        self.txt_notes = ctk.CTkTextbox(right_col, font=ctk.CTkFont(size=12))
        self.txt_notes.pack(fill="both", expand=True)

    def _build_tab_tasks(self):
        input_bar = ctk.CTkFrame(self.tab_tasks, fg_color="transparent")
        input_bar.pack(fill="x", padx=12, pady=(12, 10))

        self.task_entry = ctk.CTkEntry(
            input_bar,
            placeholder_text="Enter a task to complete before the meeting (e.g. Review slides, Test mic)...",
            height=36,
            font=ctk.CTkFont(size=12)
        )
        self.task_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.task_entry.bind("<Return>", lambda e: self._add_task())

        add_task_btn = ctk.CTkButton(
            input_bar,
            text="+ Add Task",
            height=36,
            width=100,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            command=self._add_task
        )
        add_task_btn.pack(side="right")

        self.tasks_scroll = ctk.CTkScrollableFrame(self.tab_tasks, fg_color="transparent")
        self.tasks_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 10))

    def _build_tab_files(self):
        top_bar = ctk.CTkFrame(self.tab_files, fg_color="transparent")
        top_bar.pack(fill="x", padx=12, pady=(12, 10))

        ctk.CTkLabel(
            top_bar,
            text="Local Documents & Resources (PDF, DOCX, XLSX, PPTX, TXT, PNG, JPG)",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(side="left")

        attach_btn = ctk.CTkButton(
            top_bar,
            text="📎 Attach Document...",
            height=34,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("#2563EB", "#3B82F6"),
            command=self._browse_and_attach
        )
        attach_btn.pack(side="right")

        self.files_scroll = ctk.CTkScrollableFrame(self.tab_files, fg_color="transparent")
        self.files_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 10))

    def _load_data(self):
        if not self.meeting or not self.meeting.id:
            return
        notes = self.db.get_meeting_notes(self.meeting.id)
        if notes:
            if notes.agenda:
                self.txt_agenda.insert("1.0", notes.agenda)
            if notes.personal_notes:
                self.txt_notes.insert("1.0", notes.personal_notes)

        self._refresh_tasks_list()
        self._refresh_files_list()

    def _save_notes(self):
        if not self.meeting or not self.meeting.id:
            return
        agenda_text = self.txt_agenda.get("1.0", "end-1c").strip()
        personal_text = self.txt_notes.get("1.0", "end-1c").strip()

        notes = MeetingNotes(
            meeting_id=self.meeting.id,
            agenda=agenda_text,
            personal_notes=personal_text
        )
        self.db.save_meeting_notes(notes)
        self.save_feedback.configure(text="✅ Notes saved successfully!")
        self.after(2500, lambda: self.save_feedback.configure(text=""))

    def _refresh_tasks_list(self):
        for w in self.tasks_scroll.winfo_children():
            w.destroy()

        if not self.meeting or not self.meeting.id:
            return

        tasks = self.db.get_meeting_tasks(self.meeting.id)
        if not tasks:
            empty_lbl = ctk.CTkLabel(
                self.tasks_scroll,
                text="No preparation tasks yet. Add one above to stay organized!",
                font=ctk.CTkFont(size=12),
                text_color=("#64748B", "#94A3B8"),
                pady=20
            )
            empty_lbl.pack()
            return

        for t in tasks:
            row = ctk.CTkFrame(self.tasks_scroll, fg_color=("#F8FAFC", "#0F172A"), corner_radius=8)
            row.pack(fill="x", pady=3)

            inner = ctk.CTkFrame(row, fg_color="transparent")
            inner.pack(fill="x", padx=10, pady=6)

            cb_var = ctk.IntVar(value=t.is_completed)
            cb = ctk.CTkCheckBox(
                inner,
                text=t.task_title,
                variable=cb_var,
                font=ctk.CTkFont(size=12),
                command=lambda tid=t.id: self._toggle_task(tid)
            )
            cb.pack(side="left", fill="x", expand=True)

            del_btn = ctk.CTkButton(
                inner,
                text="✕",
                width=28,
                height=26,
                font=ctk.CTkFont(size=11),
                fg_color=("#FEE2E2", "#450A0A"),
                text_color=("#DC2626", "#F87171"),
                hover_color=("#FECACA", "#7F1D1D"),
                command=lambda tid=t.id: self._delete_task(tid)
            )
            del_btn.pack(side="right")

    def _add_task(self):
        if not self.meeting or not self.meeting.id:
            return
        title = self.task_entry.get().strip()
        if not title:
            return
        t = MeetingTask(meeting_id=self.meeting.id, task_title=title, is_completed=0)
        self.db.add_meeting_task(t)
        self.task_entry.delete(0, "end")
        self._refresh_tasks_list()

    def _toggle_task(self, task_id: int):
        self.db.toggle_meeting_task(task_id)

    def _delete_task(self, task_id: int):
        self.db.delete_meeting_task(task_id)
        self._refresh_tasks_list()

    def _refresh_files_list(self):
        for w in self.files_scroll.winfo_children():
            w.destroy()

        if not self.meeting or not self.meeting.id:
            return

        attachments = self.db.get_meeting_attachments(self.meeting.id)
        if not attachments:
            empty_lbl = ctk.CTkLabel(
                self.files_scroll,
                text="No documents attached to this meeting yet.",
                font=ctk.CTkFont(size=12),
                text_color=("#64748B", "#94A3B8"),
                pady=20
            )
            empty_lbl.pack()
            return

        for a in attachments:
            row = ctk.CTkFrame(self.files_scroll, fg_color=("#F8FAFC", "#0F172A"), corner_radius=8)
            row.pack(fill="x", pady=4)

            inner = ctk.CTkFrame(row, fg_color="transparent")
            inner.pack(fill="x", padx=12, pady=8)

            left = ctk.CTkFrame(inner, fg_color="transparent")
            left.pack(side="left", fill="both", expand=True)

            name_row = ctk.CTkFrame(left, fg_color="transparent")
            name_row.pack(anchor="w")

            ctk.CTkLabel(
                name_row,
                text=f"{a.get_icon()} {a.file_name}",
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=("#0F172A", "#F8FAFC")
            ).pack(side="left")

            if not a.file_exists():
                warn_badge = ctk.CTkFrame(name_row, fg_color=("#FEE2E2", "#7F1D1D"), corner_radius=6)
                warn_badge.pack(side="left", padx=8)
                ctk.CTkLabel(
                    warn_badge,
                    text="⚠️ File Missing",
                    font=ctk.CTkFont(size=10, weight="bold"),
                    text_color=("#DC2626", "#FCA5A5"),
                    padx=6,
                    pady=1
                ).pack()

            ctk.CTkLabel(
                left,
                text=f"Size: {a.formatted_size()}   •   Path: {a.file_path}",
                font=ctk.CTkFont(size=11),
                text_color=("#64748B", "#94A3B8"),
                wraplength=480,
                justify="left"
            ).pack(anchor="w", pady=(2, 0))

            btn_box = ctk.CTkFrame(inner, fg_color="transparent")
            btn_box.pack(side="right")

            open_btn = ctk.CTkButton(
                btn_box,
                text="📂 Open",
                width=65,
                height=28,
                font=ctk.CTkFont(size=11),
                fg_color=("#2563EB", "#3B82F6"),
                command=lambda p=a.file_path: AttachmentService.open_file(p)
            )
            open_btn.pack(side="left", padx=(0, 6))

            del_btn = ctk.CTkButton(
                btn_box,
                text="✕ Remove",
                width=70,
                height=28,
                font=ctk.CTkFont(size=11),
                fg_color=("#FEE2E2", "#450A0A"),
                text_color=("#DC2626", "#F87171"),
                command=lambda aid=a.id: self._remove_attachment(aid)
            )
            del_btn.pack(side="left")

    def _browse_and_attach(self):
        if not self.meeting or not self.meeting.id:
            return
        file_path = filedialog.askopenfilename(
            title="Attach Document to Meeting",
            filetypes=[
                ("All Supported Files", "*.pdf;*.docx;*.xlsx;*.pptx;*.txt;*.png;*.jpg;*.jpeg;*.csv"),
                ("PDF Documents", "*.pdf"),
                ("Office Documents", "*.docx;*.xlsx;*.pptx"),
                ("Images", "*.png;*.jpg;*.jpeg"),
                ("Text Files", "*.txt;*.csv;*.md"),
                ("All Files", "*.*")
            ]
        )
        if file_path:
            success, _, err = AttachmentService.add_attachment(self.db, self.meeting.id, file_path)
            if success:
                self._refresh_files_list()
            else:
                self.save_feedback.configure(text=f"⚠️ {err}", text_color=("#DC2626", "#F87171"))

    def _remove_attachment(self, attachment_id: int):
        self.db.delete_meeting_attachment(attachment_id)
        self._refresh_files_list()

    def _tick_countdown(self):
        if not self.meeting:
            return
        dt = self.meeting.get_datetime()
        if dt:
            now = datetime.now()
            if dt > now:
                delta = dt - now
                mins, secs = divmod(int(delta.total_seconds()), 60)
                hrs, mins = divmod(mins, 60)
                if hrs > 0:
                    self.lbl_countdown.configure(text=f"{hrs:02d}h {mins:02d}m {secs:02d}s")
                else:
                    self.lbl_countdown.configure(text=f"{mins:02d}m {secs:02d}s")
            else:
                self.lbl_countdown.configure(text="Starting Now!", text_color="#34D399")

        self._clock_timer = self.after(1000, self._tick_countdown)

    def _on_join_now(self):
        if not self.meeting:
            return
        if self.on_meeting_action:
            self.on_meeting_action("open", self.meeting)
        else:
            settings = self.db.get_all_settings()
            browser = settings.get("default_browser", "Default System")
            BrowserService.open_url(self.meeting.meet_url, browser, meeting_name=self.meeting.meeting_name)

    def destroy(self):
        if self._clock_timer:
            try:
                self.after_cancel(self._clock_timer)
            except Exception:
                pass
        super().destroy()
