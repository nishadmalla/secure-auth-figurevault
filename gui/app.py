import tkinter as tk
from data.user_store import UserStore
from auth.captcha_manager import CaptchaManager
from auth.otp_manager import OTPManager
from gui.styles import BG_DARK


class App:
    """Main application controller with stacked-frame navigation."""

    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Secure Authentication System")
        root.geometry("960x720")
        root.resizable(False, False)
        root.configure(bg=BG_DARK)

        # Shared state
        self.user_store = UserStore()
        self.captcha_mgr = CaptchaManager()
        self.otp_mgr = OTPManager()
        self.current_user = None

        # Container for stacked frames
        container = tk.Frame(root, bg=BG_DARK)
        container.pack(fill="both", expand=True)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self.frames = {}
        self.container = container

        # Import frames here to avoid circular imports
        from gui.login_frame import LoginFrame
        from gui.admin_login_frame import AdminLoginFrame
        from gui.registration_frame import RegistrationFrame
        from gui.otp_frame import OTPFrame
        from gui.user_dashboard_frame import UserDashboardFrame
        from gui.admin_panel_frame import AdminPanelFrame

        for FrameClass in (LoginFrame, AdminLoginFrame, RegistrationFrame,
                           OTPFrame, UserDashboardFrame, AdminPanelFrame):
            frame = FrameClass(container, self)
            self.frames[FrameClass.__name__] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        self.show_frame("LoginFrame")

    def show_frame(self, name: str, **kwargs):
        """Switch to a named frame, calling on_show if available."""
        frame = self.frames[name]
        if hasattr(frame, "on_show"):
            frame.on_show(**kwargs)
        frame.tkraise()
