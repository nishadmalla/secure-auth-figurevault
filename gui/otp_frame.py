import tkinter as tk
from tkinter import messagebox

from gui.styles import (
    BG_DARK, BG_CARD, BG_INPUT, ACCENT, SUCCESS, DANGER,
    WHITE, TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED, INFO,
    FONT_HEADING, FONT_BODY, FONT_SMALL, FONT_TINY, FONT_SUBHEADING,
    create_button, create_entry, create_card,
)
from data.audit_logger import otp_logger


class OTPFrame(tk.Frame):
    """OTP verification with countdown timer — dark theme."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG_DARK)
        self.app = app
        self._username = ""
        self._email = ""
        self._timer_id = None
        self._build_ui()

    def _build_ui(self):
        center = tk.Frame(self, bg=BG_DARK)
        center.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(center, text="Two-Factor Authentication",
                 font=FONT_HEADING, bg=BG_DARK, fg=WHITE).pack(pady=(0, 5))
        tk.Label(center, text="Verify your identity to continue",
                 font=FONT_SMALL, bg=BG_DARK, fg=TEXT_SECONDARY).pack(pady=(0, 20))

        # Card
        card = create_card(center, padx=40, pady=30)
        card.pack(padx=20)

        # Step 1: Email
        step1 = tk.Frame(card, bg=BG_CARD)
        step1.pack(fill="x", pady=(0, 15))

        tk.Label(step1, text="Step 1", font=("Segoe UI", 9, "bold"),
                 bg=BG_CARD, fg=ACCENT).pack(anchor="w")
        tk.Label(step1, text="OTP will be sent to your email",
                 font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SECONDARY).pack(anchor="w")

        self.email_label = tk.Label(step1, text="", font=FONT_BODY,
                                     bg=BG_CARD, fg=INFO)
        self.email_label.pack(anchor="w", pady=5)

        send_btn = create_button(step1, "Resend OTP", self._resend_otp, BG_INPUT, width=12)
        send_btn.pack(anchor="w", pady=5)

        # Divider
        tk.Frame(card, bg=TEXT_MUTED, height=1).pack(fill="x", pady=10)

        # Step 2: Enter OTP
        step2 = tk.Frame(card, bg=BG_CARD)
        step2.pack(fill="x")

        tk.Label(step2, text="Step 2", font=("Segoe UI", 9, "bold"),
                 bg=BG_CARD, fg=ACCENT).pack(anchor="w")
        tk.Label(step2, text="Enter the 6-digit OTP sent to your email",
                 font=FONT_SMALL, bg=BG_CARD, fg=TEXT_SECONDARY).pack(anchor="w", pady=(0, 8))

        self.otp_var = tk.StringVar()
        otp_entry = create_entry(step2, self.otp_var, width=12)
        otp_entry.configure(font=("Segoe UI", 18), justify="center")
        otp_entry.pack(pady=5)

        # Timer
        self.timer_label = tk.Label(step2, text="", font=FONT_SMALL,
                                     bg=BG_CARD, fg=TEXT_SECONDARY)
        self.timer_label.pack(pady=5)

        # Status
        self.status_label = tk.Label(step2, text="", font=FONT_BODY,
                                      bg=BG_CARD, fg=DANGER)
        self.status_label.pack(pady=5)

        # Verify button
        verify_btn = create_button(step2, "Verify OTP", self._verify_otp, SUCCESS, width=14)
        verify_btn.pack(pady=10)

        # Back
        back_btn = create_button(card, "Back to Login", self._go_back, BG_INPUT, width=14)
        back_btn.pack(pady=(15, 0))

    def on_show(self, username="", email="", **kwargs):
        self._username = username or self.app.current_user or ""
        self._email = email
        self.otp_var.set("")
        self.status_label.config(text="")
        self.email_label.config(text=self._email)
        self._start_timer()

    def _start_timer(self):
        if self._timer_id:
            self.after_cancel(self._timer_id)
        self._tick()

    def _tick(self):
        remaining = self.app.otp_mgr.get_expiry_seconds(self._username)
        if remaining > 0:
            mins = remaining // 60
            secs = remaining % 60
            self.timer_label.config(text=f"OTP expires in {mins:02d}:{secs:02d}",
                                     fg=TEXT_SECONDARY)
            self._timer_id = self.after(1000, self._tick)
        else:
            self.timer_label.config(text="OTP has expired. Please request a new one.",
                                     fg=DANGER)

    def _verify_otp(self):
        code = self.otp_var.get().strip()
        if not code:
            self.status_label.config(text="Please enter the OTP", fg=DANGER)
            return

        success, message = self.app.otp_mgr.verify_otp(self._username, code)
        if success:
            self.app.user_store.update_last_login(self._username)
            messagebox.showinfo("Success", "Login successful!")
            self.app.show_frame("UserDashboardFrame")
        else:
            self.status_label.config(text=message, fg=DANGER)
            messagebox.showerror("Verification Failed", message)

    def _resend_otp(self):
        if self._username and self._email:
            self.app.otp_mgr.send_otp(self._username, self._email)
            self.status_label.config(text="New OTP sent to your email", fg=SUCCESS)
            self._start_timer()

    def _go_back(self):
        if self._timer_id:
            self.after_cancel(self._timer_id)
        self.app.show_frame("LoginFrame")
