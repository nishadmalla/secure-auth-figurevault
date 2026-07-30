import tkinter as tk
from tkinter import ttk

# ── Color Palette ──
BG_DARK = "#1a1a2e"        # Dark navy background
BG_CARD = "#16213e"         # Card background
BG_INPUT = "#0f3460"        # Input field background
ACCENT = "#e94560"          # Red accent (buttons, highlights)
ACCENT_HOVER = "#c73e54"    # Hover state
SUCCESS = "#00b894"         # Green
WARNING = "#fdcb6e"         # Yellow
DANGER = "#e17055"          # Orange-red
INFO = "#74b9ff"            # Light blue
WHITE = "#ffffff"
TEXT_PRIMARY = "#ffffff"     # White text on dark
TEXT_SECONDARY = "#a4b0be"  # Muted text
TEXT_MUTED = "#636e72"      # Very muted
BORDER = "#2d3436"          # Subtle border
CARD_BORDER = "#233554"     # Card border color
INPUT_BORDER = "#1a5276"    # Input border
PRIMARY = ACCENT            # Alias

# ── Fonts ──
FONT_HEADING = ("Segoe UI", 22, "bold")
FONT_SUBHEADING = ("Segoe UI", 15, "bold")
FONT_BODY = ("Segoe UI", 11)
FONT_SMALL = ("Segoe UI", 9)
FONT_TINY = ("Segoe UI", 8)
FONT_BUTTON = ("Segoe UI", 10, "bold")
FONT_MONO = ("Consolas", 9)
DARK = BG_DARK  # Alias for compatibility


def create_card(parent, padx=40, pady=20):
    """Create a card-style frame with rounded appearance."""
    card = tk.Frame(parent, bg=BG_CARD, highlightbackground=CARD_BORDER,
                    highlightthickness=1, padx=padx, pady=pady)
    return card


def create_entry(parent, textvariable, width=28, show=None, placeholder=""):
    """Create a modern styled entry."""
    entry = tk.Entry(
        parent, textvariable=textvariable, font=FONT_BODY,
        width=width, show=show,
        bg=BG_INPUT, fg=WHITE, insertbackground=WHITE,
        relief="flat", highlightthickness=1,
        highlightbackground=INPUT_BORDER, highlightcolor=ACCENT,
    )
    entry.configure(disabledbackground=BG_INPUT, disabledforeground=TEXT_MUTED)
    return entry


def create_label(parent, text, font=None, fg=None, **kwargs):
    """Create a themed label."""
    return tk.Label(parent, text=text, font=font or FONT_BODY,
                    bg=BG_CARD, fg=fg or TEXT_PRIMARY, **kwargs)


def create_button(parent, text, command, color=ACCENT, width=15, fg=WHITE):
    """Create a modern styled button."""
    btn = tk.Button(
        parent, text=text, command=command,
        font=FONT_BUTTON, bg=color, fg=fg,
        activebackground=ACCENT_HOVER, activeforeground=WHITE,
        relief="flat", cursor="hand2", width=width,
        pady=6, bd=0,
    )
    # Hover effects
    hover_color = _darken(color, 0.85)
    btn.bind("<Enter>", lambda e: btn.config(bg=hover_color))
    btn.bind("<Leave>", lambda e: btn.config(bg=color))
    return btn


def create_heading(parent, text, bg=None):
    """Create a heading label."""
    return tk.Label(parent, text=text, font=FONT_HEADING,
                    bg=bg or BG_CARD, fg=WHITE)


def create_error_label(parent):
    """Create an inline error label (hidden by default)."""
    lbl = tk.Label(parent, text="", font=FONT_TINY, bg=BG_CARD, fg=DANGER, anchor="w")
    return lbl


def create_field_group(parent, label_text, row, show=None, width=28, placeholder=""):
    """Create a label + entry + error label group. Returns (StringVar, Entry, error_label)."""
    # Label
    tk.Label(parent, text=label_text, font=FONT_BODY, bg=BG_CARD,
             fg=TEXT_PRIMARY, anchor="w").grid(row=row, column=0, sticky="w", padx=8, pady=(8, 0))

    # Entry
    var = tk.StringVar()
    entry = create_entry(parent, var, width=width, show=show)
    entry.grid(row=row, column=1, padx=8, pady=(8, 0), sticky="ew")

    # Error label below entry
    err = tk.Label(parent, text="", font=FONT_TINY, bg=BG_CARD, fg=DANGER, anchor="w")
    err.grid(row=row + 1, column=1, sticky="w", padx=8, pady=0)

    return var, entry, err


def style_frame(frame):
    """Apply dark theme to a frame."""
    frame.configure(bg=BG_DARK)
    return frame


def configure_treeview_style():
    """Configure ttk Treeview with dark theme."""
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Dark.Treeview",
                    background=BG_CARD,
                    foreground=WHITE,
                    rowheight=28,
                    fieldbackground=BG_CARD,
                    bordercolor=CARD_BORDER,
                    font=FONT_SMALL)
    style.configure("Dark.Treeview.Heading",
                    background=BG_INPUT,
                    foreground=WHITE,
                    font=FONT_BUTTON,
                    bordercolor=CARD_BORDER)
    style.map("Dark.Treeview",
              background=[("selected", ACCENT)],
              foreground=[("selected", WHITE)])
    style.map("Dark.Treeview.Heading",
              background=[("active", BG_INPUT)])

    # Scrollbar
    style.configure("Dark.Vertical.TScrollbar",
                    background=BG_INPUT,
                    troughcolor=BG_CARD,
                    bordercolor=BG_CARD,
                    arrowcolor=WHITE)


def _darken(hex_color, factor=0.85):
    """Darken a hex color by a factor."""
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[:2], 16), int(hex_color[2:4], 16), int(hex_color[4:], 16)
    r, g, b = int(r * factor), int(g * factor), int(b * factor)
    return f"#{r:02x}{g:02x}{b:02x}"
