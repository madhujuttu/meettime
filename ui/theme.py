"""
Unified Design Tokens and Styling System for MeetTime V3.
Maintains consistent spacing, colors, typography, borders, and visual hierarchy
across Dark and Light themes.
"""
import customtkinter as ctk

# Color Palette Tokens (Light, Dark)
COLOR_BG_WINDOW = ("#F8FAFC", "#0B1120")
COLOR_BG_SIDEBAR = ("#FFFFFF", "#0F172A")
COLOR_BG_CARD = ("#FFFFFF", "#1E293B")
COLOR_BG_CARD_ALT = ("#F1F5F9", "#162032")
COLOR_BG_HERO = ("#EFF6FF", "#172554")
COLOR_BG_HOVER = ("#F1F5F9", "#1E293B")

COLOR_BORDER = ("#E2E8F0", "#334155")
COLOR_BORDER_SUBTLE = ("#F1F5F9", "#1E293B")
COLOR_BORDER_FOCUS = ("#3B82F6", "#60A5FA")

COLOR_TEXT_PRIMARY = ("#0F172A", "#F8FAFC")
COLOR_TEXT_SECONDARY = ("#475569", "#94A3B8")
COLOR_TEXT_MUTED = ("#94A3B8", "#64748B")

# Brand / Accent Tokens
COLOR_PRIMARY = ("#2563EB", "#3B82F6")
COLOR_PRIMARY_HOVER = ("#1D4ED8", "#2563EB")
COLOR_PRIMARY_SUBTLE = ("#DBEAFE", "#1E3A8A")

COLOR_SUCCESS = ("#16A34A", "#22C55E")
COLOR_SUCCESS_SUBTLE = ("#DCFCE7", "#064E3B")

COLOR_WARNING = ("#D97706", "#F59E0B")
COLOR_WARNING_SUBTLE = ("#FEF3C7", "#78350F")

COLOR_DANGER = ("#DC2626", "#EF4444")
COLOR_DANGER_SUBTLE = ("#FEE2E2", "#7F1D1D")

COLOR_PURPLE = ("#7C3AED", "#8B5CF6")
COLOR_PURPLE_SUBTLE = ("#EDE9FE", "#2E1065")

# Radii Tokens
RADIUS_CARD = 12
RADIUS_BUTTON = 8
RADIUS_INPUT = 8
RADIUS_BADGE = 6
RADIUS_PILL = 20

# Typography Helpers
def font_heading_large() -> ctk.CTkFont:
    return ctk.CTkFont(size=24, weight="bold")

def font_heading_medium() -> ctk.CTkFont:
    return ctk.CTkFont(size=18, weight="bold")

def font_heading_small() -> ctk.CTkFont:
    return ctk.CTkFont(size=14, weight="bold")

def font_body() -> ctk.CTkFont:
    return ctk.CTkFont(size=13, weight="normal")

def font_body_bold() -> ctk.CTkFont:
    return ctk.CTkFont(size=13, weight="bold")

def font_caption() -> ctk.CTkFont:
    return ctk.CTkFont(size=11, weight="normal")

def font_caption_bold() -> ctk.CTkFont:
    return ctk.CTkFont(size=11, weight="bold")

def font_button() -> ctk.CTkFont:
    return ctk.CTkFont(size=13, weight="bold")
