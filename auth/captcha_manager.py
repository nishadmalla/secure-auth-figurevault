import random
import string
from io import BytesIO

from captcha.image import ImageCaptcha
from PIL import Image, ImageTk

from config import CAPTCHA_WIDTH, CAPTCHA_HEIGHT, CAPTCHA_LENGTH


class CaptchaManager:
    """Generate and verify image-based CAPTCHAs."""

    def __init__(self):
        self._generator = ImageCaptcha(width=CAPTCHA_WIDTH, height=CAPTCHA_HEIGHT)
        self._current_text = ""

    def generate(self) -> tuple:
        """
        Generate a new CAPTCHA.
        Returns (captcha_text, PIL.Image)
        """
        self._current_text = "".join(
            random.choices(string.ascii_uppercase + string.digits, k=CAPTCHA_LENGTH)
        )
        image = self._generator.generate_image(self._current_text)
        return self._current_text, image

    def generate_tk_image(self, master=None) -> tuple:
        """
        Generate a CAPTCHA and return a Tkinter-compatible PhotoImage.
        Returns (captcha_text, ImageTk.PhotoImage)
        The caller must keep a reference to the PhotoImage to prevent GC.
        """
        text, pil_image = self.generate()
        tk_image = ImageTk.PhotoImage(pil_image, master=master)
        return text, tk_image

    def verify(self, user_input: str) -> bool:
        """Verify user input against the current CAPTCHA (case-insensitive)."""
        return user_input.strip().upper() == self._current_text.upper()

    @property
    def current_text(self) -> str:
        return self._current_text
