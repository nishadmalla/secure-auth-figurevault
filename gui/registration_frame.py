import os
import re
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox

from gui.styles import (
    BG_DARK, BG_CARD, BG_INPUT, ACCENT, SUCCESS, DANGER, WARNING,
    WHITE, TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED, CARD_BORDER, INPUT_BORDER,
    FONT_HEADING, FONT_BODY, FONT_SMALL, FONT_TINY, FONT_BUTTON,
    create_button, create_entry, create_card, create_error_label,
)
from auth.password_policy import validate_password, compute_strength
from auth.hashing import hash_password
from data.audit_logger import captcha_logger
from config import PROFILE_IMAGES_DIR


class RegistrationFrame(tk.Frame):
    """User registration form with real-time validation and modern dark UI."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG_DARK)
        self.app = app
        self._captcha_image_ref = None
        self._profile_image_path = None
        self._build_ui()

    def _build_ui(self):
        # Scrollable canvas
        canvas = tk.Canvas(self, bg=BG_DARK, highlightthickness=0, bd=0)
        scrollbar = tk.Scrollbar(self, orient="vertical", command=canvas.yview,
                                  bg=BG_DARK, troughcolor=BG_DARK)
        self.scroll_frame = tk.Frame(canvas, bg=BG_DARK)

        self.scroll_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)

        container = self.scroll_frame

        # Title
        tk.Label(container, text="User Registration", font=FONT_HEADING,
                 bg=BG_DARK, fg=WHITE).pack(pady=(25, 5))
        tk.Label(container, text="Create your account to get started",
                 font=FONT_SMALL, bg=BG_DARK, fg=TEXT_SECONDARY).pack(pady=(0, 15))

        # ── Card ──
        card = create_card(container, padx=35, pady=25)
        card.pack(padx=60, fill="x")

        # Use grid inside card
        card.columnconfigure(1, weight=1)

        row = 0
        # ── First Name ──
        self.first_name_var, self.first_name_entry, self.first_name_err = \
            self._field(card, "First Name", row)
        self.first_name_entry.bind("<KeyRelease>", lambda e: self._validate_name(
            self.first_name_var, self.first_name_err, "First name"))
        row += 2

        # ── Last Name ──
        self.last_name_var, self.last_name_entry, self.last_name_err = \
            self._field(card, "Last Name", row)
        self.last_name_entry.bind("<KeyRelease>", lambda e: self._validate_name(
            self.last_name_var, self.last_name_err, "Last name"))
        row += 2

        # ── Username ──
        self.username_var, self.username_entry, self.username_err = \
            self._field(card, "Username", row)
        self.username_entry.bind("<KeyRelease>", lambda e: self._validate_username())
        row += 2

        # ── Contact ──
        self.contact_var, self.contact_entry, self.contact_err = \
            self._field(card, "Contact", row)
        self.contact_entry.bind("<KeyRelease>", lambda e: self._validate_contact())
        row += 2

        # ── Email ──
        self.email_var, self.email_entry, self.email_err = \
            self._field(card, "Email", row)
        self.email_entry.bind("<KeyRelease>", lambda e: self._validate_email())
        row += 2

        # ── Password ──
        self.password_var, self.password_entry, self.password_err = \
            self._field(card, "Password", row, show="*")
        self.password_entry.bind("<KeyRelease>", self._on_password_change)

        # Show/hide toggle
        self.show_pass_var = tk.BooleanVar()
        tk.Checkbutton(card, text="Show", variable=self.show_pass_var,
                       bg=BG_CARD, fg=TEXT_SECONDARY, selectcolor=BG_INPUT,
                       activebackground=BG_CARD, activeforeground=WHITE,
                       command=self._toggle_password).grid(
            row=row, column=2, sticky="w", padx=2)
        row += 2

        # ── Password Requirements ──
        req_frame = tk.Frame(card, bg=BG_CARD)
        req_frame.grid(row=row, column=0, columnspan=3, sticky="w", padx=8, pady=(5, 0))

        tk.Label(req_frame, text="Password Requirements", font=FONT_SMALL,
                 bg=BG_CARD, fg=TEXT_SECONDARY).pack(anchor="w")

        self.req_labels = {}
        requirements = [
            ("min_length", "Minimum 8 characters"),
            ("uppercase", "At least one uppercase letter (A-Z)"),
            ("lowercase", "At least one lowercase letter (a-z)"),
            ("digit", "At least one number (0-9)"),
            ("special", "At least one special character (!@#$%^&*)"),
        ]
        for key, text in requirements:
            row_frame = tk.Frame(req_frame, bg=BG_CARD)
            row_frame.pack(anchor="w", pady=1)
            icon_lbl = tk.Label(row_frame, text="X", font=("Segoe UI", 9, "bold"),
                                bg=BG_CARD, fg=DANGER, width=3, anchor="center")
            icon_lbl.pack(side="left")
            text_lbl = tk.Label(row_frame, text=text, font=("Segoe UI", 9),
                                bg=BG_CARD, fg=DANGER)
            text_lbl.pack(side="left")
            self.req_labels[key] = (icon_lbl, text_lbl, text)
        row += 1

        # ── Strength Meter ──
        strength_frame = tk.Frame(card, bg=BG_CARD)
        strength_frame.grid(row=row, column=0, columnspan=3, sticky="ew", padx=8, pady=(8, 5))

        top_row = tk.Frame(strength_frame, bg=BG_CARD)
        top_row.pack(fill="x")
        tk.Label(top_row, text="Strength:", font=FONT_SMALL,
                 bg=BG_CARD, fg=TEXT_SECONDARY).pack(side="left")
        self.strength_label = tk.Label(top_row, text="", font=("Segoe UI", 9, "bold"),
                                       bg=BG_CARD, fg=TEXT_MUTED)
        self.strength_label.pack(side="left", padx=5)

        # Progress bar canvas
        self.strength_canvas = tk.Canvas(strength_frame, width=300, height=6,
                                          bg="#2d3436", highlightthickness=0)
        self.strength_canvas.pack(fill="x", pady=(3, 0))
        self.strength_bar = self.strength_canvas.create_rectangle(0, 0, 0, 6, fill=DANGER, outline="")
        row += 1

        # ── Confirm Password ──
        self.confirm_var, self.confirm_entry, self.confirm_err = \
            self._field(card, "Confirm Password", row, show="*")
        self.confirm_entry.bind("<KeyRelease>", lambda e: self._validate_confirm())
        row += 2

        # ── Profile Image ──
        tk.Label(card, text="Profile Image", font=FONT_BODY, bg=BG_CARD,
                 fg=TEXT_PRIMARY).grid(row=row, column=0, sticky="w", padx=8, pady=(8, 0))

        img_frame = tk.Frame(card, bg=BG_CARD)
        img_frame.grid(row=row, column=1, columnspan=2, sticky="w", padx=8, pady=(8, 0))

        self.profile_label = tk.Label(img_frame, text="No file selected",
                                       font=FONT_SMALL, bg=BG_CARD, fg=TEXT_MUTED)
        self.profile_label.pack(side="left")

        browse_btn = tk.Button(img_frame, text="Browse", font=FONT_TINY,
                               bg=BG_INPUT, fg=WHITE, relief="flat", cursor="hand2",
                               command=self._browse_image, padx=8)
        browse_btn.pack(side="left", padx=10)
        row += 1

        # ── CAPTCHA ──
        row += 1
        tk.Label(card, text="CAPTCHA Verification", font=FONT_BODY, bg=BG_CARD,
                 fg=TEXT_PRIMARY).grid(row=row, column=0, columnspan=3, sticky="w", padx=8, pady=(15, 5))

        row += 1
        captcha_frame = tk.Frame(card, bg=BG_CARD)
        captcha_frame.grid(row=row, column=0, columnspan=3, sticky="w", padx=8)

        self.captcha_label = tk.Label(captcha_frame, bg=BG_CARD)
        self.captcha_label.pack(anchor="w", pady=5)

        refresh_btn = tk.Button(captcha_frame, text="Refresh CAPTCHA",
                                font=FONT_TINY, bg=BG_INPUT, fg=TEXT_SECONDARY,
                                relief="flat", cursor="hand2",
                                command=self._refresh_captcha)
        refresh_btn.pack(anchor="w", pady=2)

        captcha_entry_frame = tk.Frame(captcha_frame, bg=BG_CARD)
        captcha_entry_frame.pack(anchor="w", pady=5)
        tk.Label(captcha_entry_frame, text="Enter CAPTCHA:", font=FONT_BODY,
                 bg=BG_CARD, fg=TEXT_PRIMARY).pack(side="left")
        self.captcha_var = tk.StringVar()
        captcha_entry = create_entry(captcha_entry_frame, self.captcha_var, width=15)
        captcha_entry.pack(side="left", padx=10)
        self.captcha_err = tk.Label(captcha_entry_frame, text="", font=FONT_TINY,
                                     bg=BG_CARD, fg=DANGER)
        self.captcha_err.pack(side="left")

        # ── Status ──
        row += 1
        self.status_label = tk.Label(card, text="", font=FONT_BODY, bg=BG_CARD, fg=DANGER)
        self.status_label.grid(row=row, column=0, columnspan=3, pady=8)

        # ── Buttons ──
        row += 1
        btn_frame = tk.Frame(card, bg=BG_CARD)
        btn_frame.grid(row=row, column=0, columnspan=3, pady=(10, 5))

        register_btn = create_button(btn_frame, "Create Account", self._on_register,
                                      SUCCESS, width=16)
        register_btn.pack(side="left", padx=8)

        back_btn = create_button(btn_frame, "Back to Login", self._go_to_login,
                                  BG_INPUT, width=14)
        back_btn.pack(side="left", padx=8)

        # Bottom padding
        tk.Frame(container, bg=BG_DARK, height=30).pack()

    # ── Field helper ──
    def _field(self, parent, label, row, show=None):
        """Create a styled field group: label, entry, error label."""
        tk.Label(parent, text=label, font=FONT_BODY, bg=BG_CARD,
                 fg=TEXT_PRIMARY, anchor="w").grid(
            row=row, column=0, sticky="w", padx=8, pady=(10, 0))

        var = tk.StringVar()
        entry = create_entry(parent, var, width=28, show=show)
        entry.grid(row=row, column=1, padx=8, pady=(10, 0), sticky="ew")

        err = tk.Label(parent, text="", font=FONT_TINY, bg=BG_CARD, fg=DANGER, anchor="w")
        err.grid(row=row + 1, column=1, sticky="w", padx=8, pady=0)

        return var, entry, err

    # ── Real-time validators ──
    def _validate_name(self, var, err_label, field_name):
        val = var.get().strip()
        if not val:
            err_label.config(text=f"{field_name} is required")
            return False
        if not re.match(r"^[a-zA-Z\s\-']+$", val):
            err_label.config(text="Only letters, spaces, hyphens allowed")
            return False
        err_label.config(text="")
        return True

    def _validate_username(self):
        val = self.username_var.get().strip()
        if not val:
            self.username_err.config(text="Username is required")
            return False
        if len(val) < 3:
            self.username_err.config(text="At least 3 characters")
            return False
        if len(val) > 20:
            self.username_err.config(text="Maximum 20 characters")
            return False
        if not re.match(r"^[a-zA-Z0-9_]+$", val):
            self.username_err.config(text="Only letters, numbers, underscores")
            return False
        if self.app.user_store.user_exists(val):
            self.username_err.config(text="Username already taken", fg=WARNING)
            return False
        self.username_err.config(text="Available", fg=SUCCESS)
        return True

    def _validate_contact(self):
        val = self.contact_var.get().strip()
        if not val:
            self.contact_err.config(text="")
            return True  # optional field
        if not re.match(r"^\+?[0-9\s\-]{7,15}$", val):
            self.contact_err.config(text="Invalid phone format (e.g. +1234567890)", fg=DANGER)
            return False
        self.contact_err.config(text="")
        return True

    def _validate_email(self):
        val = self.email_var.get().strip()
        if not val:
            self.email_err.config(text="Email is required")
            return False
        if not re.match(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$", val):
            self.email_err.config(text="Enter a valid email address", fg=DANGER)
            return False
        self.email_err.config(text="Valid", fg=SUCCESS)
        return True

    def _validate_confirm(self):
        password = self.password_var.get()
        confirm = self.confirm_var.get()
        if not confirm:
            self.confirm_err.config(text="Please confirm your password", fg=DANGER)
            return False
        if password != confirm:
            self.confirm_err.config(text="Passwords do not match", fg=DANGER)
            return False
        self.confirm_err.config(text="Passwords match", fg=SUCCESS)
        return True

    def _on_password_change(self, event=None):
        password = self.password_var.get()
        self._update_password_feedback(password)
        # Also re-check confirm if it has content
        if self.confirm_var.get():
            self._validate_confirm()

    def _update_password_feedback(self, password):
        if not password:
            for key, (icon_lbl, text_lbl, _) in self.req_labels.items():
                icon_lbl.config(text="X", fg=DANGER)
                text_lbl.config(fg=DANGER)
            self.strength_label.config(text="")
            self.strength_canvas.coords(self.strength_bar, 0, 0, 0, 6)
            self.password_err.config(text="")
            return

        _, violations, checks = validate_password(password)

        for key, (icon_lbl, text_lbl, _) in self.req_labels.items():
            if checks.get(key, False):
                icon_lbl.config(text="O", fg=SUCCESS)
                text_lbl.config(fg=SUCCESS)
            else:
                icon_lbl.config(text="X", fg=DANGER)
                text_lbl.config(fg=DANGER)

        # Common password / sequential warnings
        if not checks.get("not_common", True):
            self.password_err.config(text="This password is too common")
        elif not checks.get("not_sequential", True):
            self.password_err.config(text="Contains sequential patterns")
        else:
            self.password_err.config(text="")

        # Strength bar
        label_text, color, score = compute_strength(password)
        self.strength_label.config(text=label_text, fg=color)
        max_score = 6
        bar_width = int((score / max_score) * 300)
        self.strength_canvas.coords(self.strength_bar, 0, 0, bar_width, 6)
        self.strength_canvas.itemconfig(self.strength_bar, fill=color)

    def _toggle_password(self):
        show = "" if self.show_pass_var.get() else "*"
        self.password_entry.config(show=show)

    def _browse_image(self):
        path = filedialog.askopenfilename(
            title="Select Profile Image",
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp")]
        )
        if path:
            self._profile_image_path = path
            self.profile_label.config(text=os.path.basename(path), fg=SUCCESS)

    def _refresh_captcha(self):
        _, tk_image = self.app.captcha_mgr.generate_tk_image(master=self)
        self._captcha_image_ref = tk_image
        self.captcha_label.config(image=tk_image)
        self.captcha_var.set("")
        self.captcha_err.config(text="")

    # ── Lifecycle ──
    def on_show(self, **kwargs):
        self._clear_form()
        self._refresh_captcha()

    def _clear_form(self):
        for var in (self.first_name_var, self.last_name_var, self.username_var,
                    self.contact_var, self.email_var, self.password_var,
                    self.confirm_var, self.captcha_var):
            var.set("")
        for err in (self.first_name_err, self.last_name_err, self.username_err,
                    self.contact_err, self.email_err, self.password_err,
                    self.confirm_err, self.captcha_err):
            err.config(text="")
        self.status_label.config(text="")
        self._profile_image_path = None
        self.profile_label.config(text="No file selected", fg=TEXT_MUTED)
        self._update_password_feedback("")

    # ── Submit ──
    def _on_register(self):
        # Run all validations
        valid = True
        valid = self._validate_name(self.first_name_var, self.first_name_err, "First name") and valid
        valid = self._validate_name(self.last_name_var, self.last_name_err, "Last name") and valid
        valid = self._validate_username() and valid
        valid = self._validate_contact() and valid
        valid = self._validate_email() and valid
        valid = self._validate_confirm() and valid

        password = self.password_var.get()
        is_pw_valid, violations, _ = validate_password(password)
        if not is_pw_valid:
            self.password_err.config(text=violations[0])
            valid = False

        # CAPTCHA
        if not self.captcha_var.get().strip():
            self.captcha_err.config(text="Enter the CAPTCHA")
            valid = False
        elif not self.app.captcha_mgr.verify(self.captcha_var.get()):
            username = self.username_var.get().strip()
            captcha_logger.warning(f"Incorrect CAPTCHA on Registration by {username}")
            self.captcha_err.config(text="Invalid CAPTCHA")
            self._refresh_captcha()
            valid = False

        if not valid:
            self.status_label.config(text="Please fix the errors above", fg=DANGER)
            return

        # All valid — create user
        username = self.username_var.get().strip()
        pw_hash = hash_password(password)

        # Profile image
        profile_image_rel = ""
        if self._profile_image_path:
            ext = os.path.splitext(self._profile_image_path)[1]
            dest_filename = f"{username}{ext}"
            dest_path = os.path.join(PROFILE_IMAGES_DIR, dest_filename)
            os.makedirs(PROFILE_IMAGES_DIR, exist_ok=True)
            shutil.copy2(self._profile_image_path, dest_path)
            profile_image_rel = f"profile_images/{dest_filename}"

        user_data = {
            "password_hash": pw_hash,
            "first_name": self.first_name_var.get().strip(),
            "last_name": self.last_name_var.get().strip(),
            "email": self.email_var.get().strip(),
            "contact": self.contact_var.get().strip(),
            "profile_image": profile_image_rel,
            "is_admin": False,
        }

        if self.app.user_store.create_user(username, user_data):
            messagebox.showinfo("Success", "Registration successful! You can now log in.")
            self.app.show_frame("LoginFrame")
        else:
            self.status_label.config(text="Registration failed. Please try again.", fg=DANGER)

    def _go_to_login(self):
        self.app.show_frame("LoginFrame")
