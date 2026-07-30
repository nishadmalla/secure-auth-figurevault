import tkinter as tk
from tkinter import messagebox

from gui.styles import (
    BG_DARK, BG_CARD, BG_INPUT, ACCENT, SUCCESS, DANGER, WARNING,
    WHITE, TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED, CARD_BORDER,
    FONT_HEADING, FONT_BODY, FONT_SMALL, FONT_TINY, FONT_BUTTON,
    create_button, create_entry, create_card,
)
from auth.hashing import verify_password
from data.audit_logger import login_logger, captcha_logger


class LoginFrame(tk.Frame):
    """User login form with CAPTCHA and real-time validation."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG_DARK)
        self.app = app
        self._captcha_image_ref = None
        self._build_ui()

    def _build_ui(self):
        center = tk.Frame(self, bg=BG_DARK)
        center.place(relx=0.5, rely=0.5, anchor="center")

        # Title
        tk.Label(center, text="User Login", font=FONT_HEADING,
                 bg=BG_DARK, fg=WHITE).pack(pady=(0, 5))
        tk.Label(center, text="Sign in to your account",
                 font=FONT_SMALL, bg=BG_DARK, fg=TEXT_SECONDARY).pack(pady=(0, 20))

        # Card
        card = create_card(center, padx=35, pady=25)
        card.pack(padx=20)

        # Username
        tk.Label(card, text="Username", font=FONT_BODY, bg=BG_CARD,
                 fg=TEXT_PRIMARY).grid(row=0, column=0, sticky="w", padx=8, pady=(10, 0))
        self.username_var = tk.StringVar()
        self.username_entry = create_entry(card, self.username_var, width=28)
        self.username_entry.grid(row=0, column=1, padx=8, pady=(10, 0))
        self.username_err = tk.Label(card, text="", font=FONT_TINY, bg=BG_CARD, fg=DANGER)
        self.username_err.grid(row=1, column=1, sticky="w", padx=8)
        self.username_entry.bind("<KeyRelease>", lambda e: self._validate_username())

        # Password
        tk.Label(card, text="Password", font=FONT_BODY, bg=BG_CARD,
                 fg=TEXT_PRIMARY).grid(row=2, column=0, sticky="w", padx=8, pady=(8, 0))
        self.password_var = tk.StringVar()
        self.password_entry = create_entry(card, self.password_var, width=28, show="*")
        self.password_entry.grid(row=2, column=1, padx=8, pady=(8, 0))
        self.password_err = tk.Label(card, text="", font=FONT_TINY, bg=BG_CARD, fg=DANGER)
        self.password_err.grid(row=3, column=1, sticky="w", padx=8)
        self.password_entry.bind("<KeyRelease>", lambda e: self._validate_password())

        # CAPTCHA image
        self.captcha_label = tk.Label(card, bg=BG_CARD)
        self.captcha_label.grid(row=4, column=0, columnspan=2, pady=(15, 3))

        refresh_btn = tk.Button(card, text="Refresh CAPTCHA", font=FONT_TINY,
                                bg=BG_INPUT, fg=TEXT_SECONDARY, relief="flat",
                                cursor="hand2", command=self._refresh_captcha)
        refresh_btn.grid(row=5, column=0, columnspan=2, pady=2)

        # CAPTCHA entry
        tk.Label(card, text="Enter CAPTCHA", font=FONT_BODY, bg=BG_CARD,
                 fg=TEXT_PRIMARY).grid(row=6, column=0, sticky="w", padx=8, pady=(8, 0))
        self.captcha_var = tk.StringVar()
        captcha_entry = create_entry(card, self.captcha_var, width=28)
        captcha_entry.grid(row=6, column=1, padx=8, pady=(8, 0))
        self.captcha_err = tk.Label(card, text="", font=FONT_TINY, bg=BG_CARD, fg=DANGER)
        self.captcha_err.grid(row=7, column=1, sticky="w", padx=8)

        # Status
        self.status_label = tk.Label(card, text="", font=FONT_SMALL, bg=BG_CARD, fg=DANGER)
        self.status_label.grid(row=8, column=0, columnspan=2, pady=8)

        # Fill hint
        self.fill_label = tk.Label(card, text="Please fill all fields to sign in",
                                    font=FONT_TINY, bg=BG_CARD, fg=TEXT_MUTED)
        self.fill_label.grid(row=9, column=0, columnspan=2, pady=2)

        # Buttons
        btn_frame = tk.Frame(card, bg=BG_CARD)
        btn_frame.grid(row=10, column=0, columnspan=2, pady=(15, 5))

        login_btn = create_button(btn_frame, "Sign In", self._on_login, SUCCESS, width=12)
        login_btn.pack(side="left", padx=6)

        register_btn = create_button(btn_frame, "Register", self._go_to_register, ACCENT, width=12)
        register_btn.pack(side="left", padx=6)

        admin_btn = create_button(btn_frame, "Admin Login", self._go_to_admin_login, BG_INPUT, width=12)
        admin_btn.pack(side="left", padx=6)

    # ── Real-time validators ──
    def _validate_username(self):
        val = self.username_var.get().strip()
        if not val:
            self.username_err.config(text="Username is required")
            return False
        self.username_err.config(text="")
        return True

    def _validate_password(self):
        val = self.password_var.get()
        if not val:
            self.password_err.config(text="Password is required")
            return False
        self.password_err.config(text="")
        return True

    # ── Lifecycle ──
    def on_show(self, **kwargs):
        self._clear_form()
        self._refresh_captcha()

    def _clear_form(self):
        self.username_var.set("")
        self.password_var.set("")
        self.captcha_var.set("")
        self.username_err.config(text="")
        self.password_err.config(text="")
        self.captcha_err.config(text="")
        self.status_label.config(text="")

    def _refresh_captcha(self):
        _, tk_image = self.app.captcha_mgr.generate_tk_image(master=self)
        self._captcha_image_ref = tk_image
        self.captcha_label.config(image=tk_image)
        self.captcha_var.set("")
        self.captcha_err.config(text="")

    # ── Login ──
    def _on_login(self):
        username = self.username_var.get().strip()
        password = self.password_var.get()
        captcha_input = self.captcha_var.get()

        # Validate fields
        valid = True
        if not username:
            self.username_err.config(text="Username is required")
            valid = False
        if not password:
            self.password_err.config(text="Password is required")
            valid = False
        if not captcha_input:
            self.captcha_err.config(text="Enter the CAPTCHA")
            valid = False

        if not valid:
            return

        # Verify CAPTCHA
        if not self.app.captcha_mgr.verify(captcha_input):
            captcha_logger.warning(f"Incorrect CAPTCHA on User Login by {username}")
            self.captcha_err.config(text="Invalid CAPTCHA")
            self._refresh_captcha()
            return

        # Lookup user
        user_data = self.app.user_store.get_user(username)
        if not user_data:
            login_logger.warning(f"Failed login: user '{username}' not found")
            self.username_err.config(text="User not found")
            messagebox.showerror("Login Failed", "User not found")
            self._refresh_captcha()
            return

        # Admin check
        if user_data.get("is_admin", False):
            self.status_label.config(text="Admin users must use Admin Login", fg=WARNING)
            return

        # Verify password
        if not verify_password(password, user_data["password_hash"]):
            login_logger.warning(f"Failed login for {username}: incorrect password")
            self.password_err.config(text="Incorrect password")
            messagebox.showerror("Login Failed", "Incorrect password")
            self._refresh_captcha()
            return

        # Success → OTP
        login_logger.info(f"Password verified for {username}, sending OTP")
        self.app.current_user = username
        email = user_data.get("email", "")
        self.app.otp_mgr.send_otp(username, email)
        self.app.show_frame("OTPFrame", username=username, email=email)

    def _go_to_register(self):
        self.app.show_frame("RegistrationFrame")

    def _go_to_admin_login(self):
        self.app.show_frame("AdminLoginFrame")
