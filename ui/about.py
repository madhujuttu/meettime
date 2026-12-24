"""
About view for MeetTime.
Presents application details, privacy statement, version, and system diagnostics.
"""
import os
import sys
import platform
import customtkinter as ctk

from database.database import DatabaseManager


class AboutView(ctk.CTkFrame):
    def __init__(self, parent, db: DatabaseManager):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self._build_ui()

    def _build_ui(self):
        scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll_frame.pack(fill="both", expand=True, padx=24, pady=20)

        # Hero Brand Card
        hero_card = ctk.CTkFrame(
            scroll_frame,
            corner_radius=16,
            fg_color=("#2563EB", "#1E1B4B"),
            border_width=1,
            border_color=("#3B82F6", "#4338CA")
        )
        hero_card.pack(fill="x", pady=(0, 20))

        inner_hero = ctk.CTkFrame(hero_card, fg_color="transparent")
        inner_hero.pack(fill="x", padx=24, pady=24)

        title_lbl = ctk.CTkLabel(
            inner_hero,
            text="MeetTime",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color="#FFFFFF"
        )
        title_lbl.pack(anchor="w")

        sub_lbl = ctk.CTkLabel(
            inner_hero,
            text="Smart Google Meet Scheduler • Version 1.0.0",
            font=ctk.CTkFont(size=14),
            text_color=("#DBEAFE", "#C7D2FE")
        )
        sub_lbl.pack(anchor="w", pady=(4, 0))

        # Highlights Grid (Privacy, Smart Auto-Launch, Recurrence)
        features_card = ctk.CTkFrame(
            scroll_frame,
            corner_radius=14,
            fg_color=("#FFFFFF", "#1E293B"),
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        features_card.pack(fill="x", pady=(0, 16))

        feat_inner = ctk.CTkFrame(features_card, fg_color="transparent")
        feat_inner.pack(fill="x", padx=20, pady=18)

        ctk.CTkLabel(
            feat_inner,
            text="Core Features & Architecture",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w", pady=(0, 12))

        features = [
            ("🔒 100% Local & Private", "Your meeting URLs, schedules, and history never leave your computer. No telemetry, third-party analytics, or cloud logins."),
            ("⏰ Smart Automatic Popup", "High-priority reminder window appears above all apps with a live 15-second countdown, instant join, snooze, and cancel."),
            ("🔁 Flexible Recurrence", "Supports one-time meetings, daily standups, weekly syncs, weekday office schedules, and custom day selections."),
            ("💻 Background Tray Operation", "Minimizes silently to the Windows system tray and reliably maintains background scheduling without consuming excessive resources.")
        ]

        for title, desc in features:
            f_frame = ctk.CTkFrame(feat_inner, fg_color="transparent")
            f_frame.pack(fill="x", pady=6)

            ctk.CTkLabel(
                f_frame,
                text=title,
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=("#1E293B", "#F1F5F9")
            ).pack(anchor="w")

            ctk.CTkLabel(
                f_frame,
                text=desc,
                font=ctk.CTkFont(size=12),
                text_color=("#64748B", "#94A3B8"),
                wraplength=650,
                justify="left"
            ).pack(anchor="w", pady=(2, 0))

        # Diagnostics Card
        diag_card = ctk.CTkFrame(
            scroll_frame,
            corner_radius=14,
            fg_color=("#FFFFFF", "#1E293B"),
            border_width=1,
            border_color=("#E2E8F0", "#334155")
        )
        diag_card.pack(fill="x", pady=(0, 16))

        diag_inner = ctk.CTkFrame(diag_card, fg_color="transparent")
        diag_inner.pack(fill="x", padx=20, pady=18)

        ctk.CTkLabel(
            diag_inner,
            text="System Diagnostics",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("#0F172A", "#F8FAFC")
        ).pack(anchor="w", pady=(0, 12))

        # Get DB size
        db_size_str = "Unknown"
        if os.path.exists(self.db.db_path):
            size_kb = os.path.getsize(self.db.db_path) / 1024.0
            db_size_str = f"{size_kb:.1f} KB"

        stats = self.db.get_dashboard_stats()

        diags = [
            ("Operating System", f"{platform.system()} {platform.release()} ({platform.machine()})"),
            ("Python Runtime", f"{platform.python_version()} ({sys.executable})"),
            ("Database Storage", f"{self.db.db_path} ({db_size_str})"),
            ("Database Metrics", f"{stats['total']} total meetings, {stats['upcoming']} upcoming"),
            ("License", "Open-Source / Free for Personal & Commercial Use")
        ]

        for k, v in diags:
            d_row = ctk.CTkFrame(diag_inner, fg_color="transparent")
            d_row.pack(fill="x", pady=4)

            ctk.CTkLabel(
                d_row,
                text=k,
                font=ctk.CTkFont(size=12, weight="bold"),
                width=160,
                anchor="w",
                text_color=("#475569", "#CBD5E1")
            ).pack(side="left")

            ctk.CTkLabel(
                d_row,
                text=v,
                font=ctk.CTkFont(size=12),
                text_color=("#64748B", "#94A3B8"),
                wraplength=520,
                justify="left"
            ).pack(side="left")
