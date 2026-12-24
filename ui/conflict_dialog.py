"""
Meeting Conflict Warning Dialog for MeetTime V2.
Displays overlapping or insufficient preparation time warnings
and provides options to Save Anyway, Adjust Time, or Cancel.
"""
import customtkinter as ctk
from typing import List, Callable, Optional
from services.conflict_service import ConflictDetail


class ConflictDialog(ctk.CTkToplevel):
    def __init__(
        self,
        parent,
        conflicts: List[ConflictDetail],
        on_proceed: Callable[[], None],
        on_adjust: Optional[Callable[[], None]] = None
    ):
        super().__init__(parent)
        self.conflicts = conflicts
        self.on_proceed = on_proceed
        self.on_adjust = on_adjust

        self.title("Scheduling Conflict Detected – MeetTime")
        self.geometry("540x440")
        self.resizable(False, False)

        self.attributes("-topmost", True)
        self.lift()
        self.focus_force()

        self._center_window(540, 440)
        self._build_ui()

    def _center_window(self, width: int, height: int):
        self.update_idletasks()
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = (screen_w - width) // 2
        y = (screen_h - height) // 2
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_ui(self):
        container = ctk.CTkFrame(self, corner_radius=16, fg_color=("#F1F5F9", "#0F172A"))
        container.pack(fill="both", expand=True, padx=14, pady=14)

        # Header with warning badge
        badge = ctk.CTkFrame(container, fg_color=("#FEF3C7", "#78350F"), corner_radius=14)
        badge.pack(pady=(16, 8))

        ctk.CTkLabel(
            badge,
            text="⚠️ SCHEDULE CONFLICT DETECTED",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#D97706", "#FDE68A"),
            padx=14,
            pady=4
        ).pack()

        # Title
        ctk.CTkLabel(
            container,
            text="Overlapping Meetings Found",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(pady=(0, 4))

        ctk.CTkLabel(
            container,
            text="The scheduled time conflicts with existing meetings on your calendar:",
            font=ctk.CTkFont(size=12),
            text_color=("#64748B", "#94A3B8")
        ).pack(pady=(0, 12))

        # Conflict list scroll frame
        scroll_frame = ctk.CTkScrollableFrame(
            container,
            height=180,
            fg_color=("#FFFFFF", "#1E293B"),
            corner_radius=12,
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        scroll_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        for c in self.conflicts:
            item_frame = ctk.CTkFrame(scroll_frame, fg_color=("#F8FAFC", "#0F172A"), corner_radius=8)
            item_frame.pack(fill="x", pady=4, padx=4)

            inner = ctk.CTkFrame(item_frame, fg_color="transparent")
            inner.pack(fill="x", padx=12, pady=10)

            tag_text = "OVERLAP" if c.conflict_type == "overlap" else "PREP CONFLICT"
            tag_bg = ("#FEE2E2", "#7F1D1D") if c.conflict_type == "overlap" else ("#FEF3C7", "#78350F")
            tag_fg = ("#DC2626", "#FCA5A5") if c.conflict_type == "overlap" else ("#D97706", "#FDE68A")

            header_row = ctk.CTkFrame(inner, fg_color="transparent")
            header_row.pack(fill="x")

            t_badge = ctk.CTkFrame(header_row, fg_color=tag_bg, corner_radius=6)
            t_badge.pack(side="left")
            ctk.CTkLabel(t_badge, text=tag_text, font=ctk.CTkFont(size=10, weight="bold"), text_color=tag_fg, padx=6, pady=1).pack()

            ctk.CTkLabel(
                header_row,
                text=f" {c.conflicting_meeting.meeting_name}",
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=("#0F172A", "#F8FAFC")
            ).pack(side="left", padx=6)

            ctk.CTkLabel(
                inner,
                text=c.message,
                font=ctk.CTkFont(size=12),
                text_color=("#475569", "#CBD5E1"),
                wraplength=440,
                justify="left"
            ).pack(anchor="w", pady=(4, 0))

        # Action Buttons
        btn_bar = ctk.CTkFrame(container, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 12))

        btn_proceed = ctk.CTkButton(
            btn_bar,
            text="⚠️ Save Anyway",
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=("#D97706", "#B45309"),
            hover_color=("#B45309", "#92400E"),
            command=self._on_save_anyway
        )
        btn_proceed.pack(side="left", fill="x", expand=True, padx=(0, 6))

        btn_adjust = ctk.CTkButton(
            btn_bar,
            text="✏️ Adjust Time",
            height=38,
            font=ctk.CTkFont(size=13),
            fg_color=("#2563EB", "#3B82F6"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=self._on_adjust_clicked
        )
        btn_adjust.pack(side="left", padx=6)

        btn_cancel = ctk.CTkButton(
            btn_bar,
            text="Cancel",
            height=38,
            width=80,
            font=ctk.CTkFont(size=13),
            fg_color=("#E2E8F0", "#334155"),
            text_color=("#1E293B", "#F1F5F9"),
            hover_color=("#CBD5E1", "#475569"),
            command=self.destroy
        )
        btn_cancel.pack(side="right", padx=(6, 0))

    def _on_save_anyway(self):
        self.destroy()
        if self.on_proceed:
            self.on_proceed()

    def _on_adjust_clicked(self):
        self.destroy()
        if self.on_adjust:
            self.on_adjust()
