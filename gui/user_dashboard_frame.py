import os
import tkinter as tk

from PIL import Image, ImageTk

from gui.styles import (
    BG_DARK, BG_CARD, BG_INPUT, ACCENT, SUCCESS, DANGER,
    WHITE, TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED, INFO,
    FONT_HEADING, FONT_BODY, FONT_SMALL, FONT_SUBHEADING,
    create_button, create_card,
)
from config import STORAGE_DIR


class UserDashboardFrame(tk.Frame):
    """User dashboard with profile info — dark theme."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG_DARK)
        self.app = app
        self._profile_image_ref = None
        self._build_ui()

    def _build_ui(self):
        center = tk.Frame(self, bg=BG_DARK)
        center.place(relx=0.5, rely=0.5, anchor="center")

        # Welcome
        self.welcome_label = tk.Label(center, text="Welcome!",
                                       font=FONT_HEADING, bg=BG_DARK, fg=WHITE)
        self.welcome_label.pack(pady=(0, 20))

        # Card
        card = create_card(center, padx=50, pady=30)
        card.pack(padx=20)

        # Profile image
        self.image_label = tk.Label(card, bg=BG_CARD, width=14, height=7,
                                     relief="flat")
        self.image_label.pack(pady=(0, 15))

        # Info grid
        info_frame = tk.Frame(card, bg=BG_CARD)
        info_frame.pack(pady=5)

        labels = ["Name:", "Username:", "Email:", "Contact:", "Last Login:"]
        self.info_values = {}
        for i, text in enumerate(labels):
            tk.Label(info_frame, text=text, font=("Segoe UI", 11, "bold"),
                     bg=BG_CARD, fg=TEXT_SECONDARY, anchor="e",
                     width=12).grid(row=i, column=0, padx=8, pady=4, sticky="e")
            val = tk.Label(info_frame, text="", font=FONT_BODY,
                           bg=BG_CARD, fg=WHITE, anchor="w")
            val.grid(row=i, column=1, padx=8, pady=4, sticky="w")
            self.info_values[text] = val

        # Logout
        logout_btn = create_button(card, "Logout", self._logout, ACCENT, width=15)
        logout_btn.pack(pady=(20, 5))

    def on_show(self, **kwargs):
        username = self.app.current_user
        if not username:
            return

        user_data = self.app.user_store.get_user(username)
        if not user_data:
            return

        first = user_data.get("first_name", "")
        last = user_data.get("last_name", "")
        self.welcome_label.config(text=f"Welcome, {first}!")

        self.info_values["Name:"].config(text=f"{first} {last}")
        self.info_values["Username:"].config(text=username)
        self.info_values["Email:"].config(text=user_data.get("email", ""))
        self.info_values["Contact:"].config(text=user_data.get("contact", "N/A"))

        last_login = user_data.get("last_login", "First login")
        if last_login and len(str(last_login)) > 16:
            last_login = str(last_login)[:16].replace("T", " ")
        self.info_values["Last Login:"].config(text=last_login or "First login")

        # Profile image
        profile_path = user_data.get("profile_image", "")
        if profile_path:
            full_path = os.path.join(STORAGE_DIR, profile_path)
            if os.path.exists(full_path):
                try:
                    img = Image.open(full_path)
                    img = img.resize((120, 120), Image.LANCZOS)
                    tk_img = ImageTk.PhotoImage(img, master=self)
                    self._profile_image_ref = tk_img
                    self.image_label.config(image=tk_img, width=120, height=120)
                    return
                except Exception:
                    pass
        self.image_label.config(image="", text="No Image", fg=TEXT_MUTED,
                                 width=14, height=7)

    def _logout(self):
        self.app.current_user = None
        self.app.show_frame("LoginFrame")
