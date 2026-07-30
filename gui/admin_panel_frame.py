import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from gui.styles import (
    BG_DARK, BG_CARD, BG_INPUT, ACCENT, SUCCESS, DANGER, WARNING,
    WHITE, TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED, CARD_BORDER,
    FONT_HEADING, FONT_BODY, FONT_SMALL, FONT_TINY, FONT_SUBHEADING, FONT_BUTTON,
    create_button, create_card, create_entry, configure_treeview_style,
)
from auth.password_policy import validate_password, is_in_history
from auth.hashing import hash_password
from data.audit_logger import login_logger


class AdminPanelFrame(tk.Frame):
    """Admin panel for user management — dark theme."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG_DARK)
        self.app = app
        self._build_ui()

    def _build_ui(self):
        # Header bar
        header = tk.Frame(self, bg=ACCENT, height=55)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(header, text="Admin Panel", font=FONT_HEADING,
                 bg=ACCENT, fg=WHITE).pack(side="left", padx=20)
        self.welcome_label = tk.Label(header, text="Welcome, Admin",
                                       font=FONT_BODY, bg=ACCENT, fg=WHITE)
        self.welcome_label.pack(side="right", padx=20)

        # Content
        content = tk.Frame(self, bg=BG_DARK)
        content.pack(fill="both", expand=True, padx=20, pady=10)

        tk.Label(content, text="User Management", font=FONT_SUBHEADING,
                 bg=BG_DARK, fg=WHITE).pack(anchor="w", pady=(5, 10))

        # Configure treeview style
        configure_treeview_style()

        # Treeview
        columns = ("Username", "Name", "Email", "Created", "Last Login", "Status", "Password Hash")
        tree_frame = tk.Frame(content, bg=BG_CARD)
        tree_frame.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings",
                                  height=14, style="Dark.Treeview")

        col_widths = {
            "Username": 100, "Name": 120, "Email": 180,
            "Created": 130, "Last Login": 130, "Status": 70, "Password Hash": 160
        }
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=col_widths.get(col, 100), minwidth=60)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview,
                                   style="Dark.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Action buttons
        btn_frame = tk.Frame(content, bg=BG_DARK)
        btn_frame.pack(pady=12)

        buttons = [
            ("Refresh", self._refresh_table, BG_INPUT),
            ("View Details", self._view_details, BG_INPUT),
            ("Reset Password", self._reset_password, WARNING),
            ("Delete User", self._delete_user, DANGER),
        ]
        for text, cmd, color in buttons:
            btn = create_button(btn_frame, text, cmd, color, width=13)
            btn.pack(side="left", padx=4)

        logout_btn = create_button(btn_frame, "Logout", self._logout, ACCENT, width=10)
        logout_btn.pack(side="right", padx=(20, 4))

    def on_show(self, **kwargs):
        username = self.app.current_user or "Admin"
        self.welcome_label.config(text=f"Welcome, {username}")
        self._refresh_table()

    def _refresh_table(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        users = self.app.user_store.list_users()
        for uname, data in users.items():
            name = f"{data.get('first_name', '')} {data.get('last_name', '')}"
            email = data.get("email", "")
            created = data.get("created_at", "N/A")
            if created and len(str(created)) > 16:
                created = str(created)[:16].replace("T", " ")
            last_login = data.get("last_login", "Never")
            if last_login and len(str(last_login)) > 16:
                last_login = str(last_login)[:16].replace("T", " ")
            elif not last_login:
                last_login = "Never"
            status = "Active" if last_login != "Never" else "New"
            pw_hash = data.get("password_hash", "")
            hash_display = pw_hash[:35] + "..." if len(pw_hash) > 35 else pw_hash

            self.tree.insert("", "end", iid=uname, values=(
                uname, name, email, created, last_login, status, hash_display
            ))

    def _get_selected_user(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a user first.")
            return None
        return selection[0]

    def _view_details(self):
        username = self._get_selected_user()
        if not username:
            return

        user_data = self.app.user_store.get_user(username)
        if not user_data:
            return

        popup = tk.Toplevel(self)
        popup.title(f"User Details - {username}")
        popup.geometry("520x460")
        popup.configure(bg=BG_DARK)
        popup.resizable(False, False)
        popup.transient(self)
        popup.grab_set()

        tk.Label(popup, text=f"User: {username}", font=FONT_SUBHEADING,
                 bg=BG_DARK, fg=WHITE).pack(pady=15)

        card = create_card(popup, padx=20, pady=15)
        card.pack(fill="both", expand=True, padx=20, pady=(0, 15))

        fields = [
            ("First Name", user_data.get("first_name", "")),
            ("Last Name", user_data.get("last_name", "")),
            ("Email", user_data.get("email", "")),
            ("Contact", user_data.get("contact", "")),
            ("Created At", user_data.get("created_at", "")),
            ("Last Login", user_data.get("last_login", "Never") or "Never"),
            ("Is Admin", str(user_data.get("is_admin", False))),
            ("Profile Image", user_data.get("profile_image", "None") or "None"),
            ("Password Hash", user_data.get("password_hash", "")),
            ("History Count", str(len(user_data.get("password_history", [])))),
        ]

        for i, (label, value) in enumerate(fields):
            tk.Label(card, text=f"{label}:", font=("Segoe UI", 10, "bold"),
                     bg=BG_CARD, fg=TEXT_SECONDARY, anchor="e",
                     width=16).grid(row=i, column=0, padx=5, pady=3, sticky="e")
            tk.Label(card, text=str(value), font=FONT_SMALL,
                     bg=BG_CARD, fg=WHITE, anchor="w",
                     wraplength=280).grid(row=i, column=1, padx=5, pady=3, sticky="w")

        create_button(popup, "Close", popup.destroy, BG_INPUT, width=10).pack(pady=10)

    def _reset_password(self):
        username = self._get_selected_user()
        if not username:
            return

        user_data = self.app.user_store.get_user(username)
        if not user_data:
            return

        # Reset password dialog
        popup = tk.Toplevel(self)
        popup.title(f"Reset Password - {username}")
        popup.geometry("420x320")
        popup.configure(bg=BG_DARK)
        popup.resizable(False, False)
        popup.transient(self)
        popup.grab_set()

        tk.Label(popup, text=f"Reset Password", font=FONT_SUBHEADING,
                 bg=BG_DARK, fg=WHITE).pack(pady=10)
        tk.Label(popup, text=f"User: {username}", font=FONT_SMALL,
                 bg=BG_DARK, fg=TEXT_SECONDARY).pack()

        card = create_card(popup, padx=25, pady=20)
        card.pack(padx=20, pady=10, fill="x")

        # New password
        tk.Label(card, text="New Password:", font=FONT_BODY,
                 bg=BG_CARD, fg=TEXT_PRIMARY).grid(row=0, column=0, sticky="w", padx=8, pady=(8, 0))
        new_pw_var = tk.StringVar()
        new_entry = create_entry(card, new_pw_var, width=22, show="*")
        new_entry.grid(row=0, column=1, padx=8, pady=(8, 0))
        new_err = tk.Label(card, text="", font=FONT_TINY, bg=BG_CARD, fg=DANGER)
        new_err.grid(row=1, column=1, sticky="w", padx=8)

        # Confirm
        tk.Label(card, text="Confirm:", font=FONT_BODY,
                 bg=BG_CARD, fg=TEXT_PRIMARY).grid(row=2, column=0, sticky="w", padx=8, pady=(8, 0))
        confirm_var = tk.StringVar()
        confirm_entry = create_entry(card, confirm_var, width=22, show="*")
        confirm_entry.grid(row=2, column=1, padx=8, pady=(8, 0))
        confirm_err = tk.Label(card, text="", font=FONT_TINY, bg=BG_CARD, fg=DANGER)
        confirm_err.grid(row=3, column=1, sticky="w", padx=8)

        # Real-time validation
        def validate_new(e=None):
            pw = new_pw_var.get()
            if not pw:
                new_err.config(text="Password is required")
                return
            valid, violations, _ = validate_password(pw)
            if not valid:
                new_err.config(text=violations[0], fg=DANGER)
            else:
                new_err.config(text="Valid", fg=SUCCESS)

        def validate_confirm(e=None):
            if not confirm_var.get():
                confirm_err.config(text="")
                return
            if new_pw_var.get() != confirm_var.get():
                confirm_err.config(text="Passwords do not match", fg=DANGER)
            else:
                confirm_err.config(text="Match", fg=SUCCESS)

        new_entry.bind("<KeyRelease>", validate_new)
        confirm_entry.bind("<KeyRelease>", validate_confirm)

        status = tk.Label(card, text="", font=FONT_SMALL, bg=BG_CARD, fg=DANGER)
        status.grid(row=4, column=0, columnspan=2, pady=5)

        def do_reset():
            new_pw = new_pw_var.get()
            confirm = confirm_var.get()

            if not new_pw or not confirm:
                status.config(text="Fill in both fields")
                return
            if new_pw != confirm:
                status.config(text="Passwords do not match")
                return

            is_valid, violations, _ = validate_password(new_pw)
            if not is_valid:
                status.config(text=violations[0])
                return

            history = user_data.get("password_history", [])
            current_hash = user_data.get("password_hash", "")
            all_hashes = history + ([current_hash] if current_hash else [])
            if is_in_history(new_pw, all_hashes):
                status.config(text="Password was used recently")
                return

            new_hash = hash_password(new_pw)
            self.app.user_store.update_password(username, new_hash)
            login_logger.info(f"Password reset for {username} by admin")
            messagebox.showinfo("Success", f"Password reset for '{username}'.")
            popup.destroy()
            self._refresh_table()

        create_button(card, "Reset Password", do_reset, SUCCESS, width=14).grid(
            row=5, column=0, columnspan=2, pady=(10, 5))

    def _delete_user(self):
        username = self._get_selected_user()
        if not username:
            return

        if username == self.app.current_user:
            messagebox.showwarning("Warning", "You cannot delete your own account.")
            return

        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to delete user '{username}'?\nThis cannot be undone."
        )
        if confirm:
            self.app.user_store.delete_user(username)
            login_logger.info(f"User '{username}' deleted by admin")
            messagebox.showinfo("Deleted", f"User '{username}' has been deleted.")
            self._refresh_table()

    def _logout(self):
        self.app.current_user = None
        self.app.show_frame("LoginFrame")
