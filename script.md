# Screencast Script: Secure Authentication System

**Total Duration: ~10 minutes**

---

## SCENE 1: Introduction (0:00 - 1:00)

**[Screen: Project folder open in VS Code / IDE]**

> Hello everyone! Today I'm going to walk you through a **Secure Authentication System** that I've built using **Python** and **Flask**.
>
> This project implements a full-featured authentication platform with enterprise-grade security features including **bcrypt password hashing**, **two-factor authentication via email OTP**, **image-based CAPTCHA**, **role-based access control**, and a complete **admin panel** for user management.
>
> The system follows **NIST SP 800-63B** and **OWASP** security best practices, making it a solid foundation for any web application that needs secure user authentication.
>
> Let me start by showing you the project structure.

---

## SCENE 2: Project Structure & Tech Stack (1:00 - 2:30)

**[Screen: File explorer showing project tree]**

> Here's how the project is organized:
>
> - **`web_app.py`** — This is the main entry point for our Flask web application.
> - **`config.py`** — Centralized configuration for paths, SMTP settings, and security policies.
> - **`auth/`** folder — Contains all the security modules:
>   - `hashing.py` for bcrypt password hashing
>   - `password_policy.py` for NIST-compliant password validation
>   - `captcha_manager.py` for CAPTCHA generation
>   - `otp_manager.py` for email-based OTP
>   - `rbac.py` for role-based access control
> - **`data/`** folder — Handles data persistence with `user_store.py` using atomic JSON writes, and `audit_logger.py` for structured logging.
> - **`templates/`** — Jinja2 HTML templates with a modern dark theme.
> - **`storage/`** — Runtime data including `users.json` as our database and uploaded profile images.
> - **`logs/`** — Audit logs for login events, CAPTCHA events, and OTP events.

**[Screen: Open `config.py`]**

> In `config.py`, you can see all configurable parameters — minimum password length is set to **8 characters**, OTP expires after **5 minutes**, CAPTCHA is **5 characters** long, and we track the last **3 password hashes** to prevent reuse.

---

## SCENE 3: Running the Application (2:30 - 3:00)

**[Screen: Terminal]**

> Let's start the application. I'll run:
>
> ```
> python web_app.py
> ```
>
> The server starts on **localhost port 5000**. On first launch, it automatically creates the storage directories and a default admin account with the username `admin` and password `Admin@1234`.
>
> Let me open the browser and navigate to `http://localhost:5000`.

---

## SCENE 4: User Registration (3:00 - 5:00)

**[Screen: Browser - Registration Page]**

> Let's register a new user. I'll click on **Register** to go to the registration page.
>
> You'll notice this clean, dark-themed interface. Let me fill in the form:
>
> - **First Name:** John
> - **Last Name:** Doe
> - **Username:** johndoe

**[Screen: Show username validation happening in real-time]**

> Watch this — as I type the username, the system checks **in real-time** whether it's available by calling the `/api/check-username` endpoint. You can see the green checkmark confirming it's available.

> - **Email:** john@example.com
> - **Contact:** 1234567890

**[Screen: Focus on password field and strength meter]**

> Now the password field — this is where the security features really shine. As I start typing a password, look at the **live password checklist** on the right:
>
> - Minimum 8 characters
> - At least one uppercase letter
> - At least one lowercase letter
> - At least one digit
> - At least one special character
>
> Each requirement gets a green checkmark as it's satisfied. And notice the **password strength meter** below — it shows **Weak**, **Medium**, or **Strong** with color coding.
>
> If I try a common password like `Password1!`, the system **blocks it** because it's in our blocklist of over **200 common passwords**. It also detects **sequential patterns** like `123456` or `qwerty`.
>
> Let me enter a strong password: `Secure@2026`

**[Screen: CAPTCHA section]**

> Before submitting, I need to solve this **image-based CAPTCHA**. It generates a 5-character alphanumeric code. If it's hard to read, I can click the **refresh button** to get a new one.

**[Screen: Submit and show success message]**

> I'll enter the CAPTCHA and submit. The system validates everything on the server side as well — username uniqueness, email format, password policy — and creates the account. The password is **hashed with bcrypt** before being stored. Success! The user is now registered.

---

## SCENE 5: Login & Two-Factor Authentication (5:00 - 6:30)

**[Screen: Browser - Login Page]**

> Now let's log in with our new account. I'll enter the username and password, solve the CAPTCHA, and click **Login**.

**[Screen: OTP Verification Page]**

> After the credentials are verified, the system doesn't log us in directly. Instead, it sends a **6-digit OTP** to the registered email address. This is our **two-factor authentication** layer.
>
> Notice the **countdown timer** on the screen — the OTP expires in **5 minutes**. This timer updates in real-time using JavaScript calling the `/api/otp-remaining` endpoint.
>
> If SMTP is configured in the `.env` file, the OTP is sent via **Gmail's SMTP server** over SSL. If SMTP is not configured, the OTP is logged to `logs/otp_events.log` for development purposes.

**[Screen: Enter OTP and verify]**

> I'll enter the OTP code. If the code matches and hasn't expired, we're authenticated!

**[Screen: User Dashboard]**

> Here's the **user dashboard** — it shows the profile image, user details like name, email, contact info, and the last login timestamp.

---

## SCENE 6: Admin Panel (6:30 - 8:00)

**[Screen: Browser - Admin Login]**

> Now let's look at the **admin side**. I'll navigate to `/admin-login` and log in with the default admin credentials.
>
> The admin login also requires **CAPTCHA verification**. The system checks that the account has the `is_admin` flag set to `true` — regular users cannot access the admin login.

**[Screen: Admin Panel]**

> Here's the **admin panel**. It displays a table of all registered users with:
>
> - Username, full name, email, contact
> - Password hash (read-only, for verification purposes)
> - Account creation date and last login time

**[Screen: Demonstrate password reset]**

> Let me demonstrate **password reset**. I'll click **Reset Password** on a user. The admin enters a new password, and the system enforces the **same password policy** — minimum length, complexity requirements, common password check.
>
> Additionally, it checks the user's **password history**. The system stores the last **3 password hashes**, so the user cannot reuse a recent password. This is a critical security feature that prevents password cycling.

**[Screen: Demonstrate user deletion]**

> The admin can also **delete users**. There's a safety check — the admin **cannot delete their own account**, preventing accidental lockout. When a user is deleted, their record is removed from `users.json`.

---

## SCENE 7: Security Deep Dive (8:00 - 9:15)

**[Screen: Open `auth/hashing.py`]**

> Let me show you the security implementations under the hood.
>
> **Password Hashing** — We use **bcrypt** with automatic salt generation. Every password gets a unique salt, so even identical passwords produce different hashes.

**[Screen: Open `auth/password_policy.py`]**

> **Password Policy** — This module implements NIST SP 800-63B guidelines. It validates length, character complexity, checks against the common passwords blocklist, and detects sequential patterns like repeated characters or keyboard walks.

**[Screen: Open `data/user_store.py`]**

> **Data Integrity** — The user store uses **atomic writes**. When saving data, it first writes to a temporary file, then uses `os.replace()` to atomically swap it in. This prevents data corruption if the application crashes mid-write. It also uses **thread locks** for safe concurrent access.

**[Screen: Open `logs/` folder and show log files]**

> **Audit Logging** — Every security-relevant event is logged with timestamps:
>
> - Login attempts — both successful and failed
> - Invalid CAPTCHA entries
> - OTP generation, verification, and expiry events
>
> This audit trail is essential for detecting suspicious activity and meeting compliance requirements.

---

## SCENE 8: Desktop GUI (9:15 - 9:40)

**[Screen: Terminal - run `python main.py`]**

> The project also includes a **Tkinter desktop GUI** with the same functionality. Running `python main.py` launches the desktop version.

**[Screen: Show Tkinter app briefly]**

> It has the same login, registration, OTP verification, dashboard, and admin panel — all in a native desktop window. This makes the system usable even without a browser.

---

## SCENE 9: Conclusion (9:40 - 10:00)

**[Screen: Project overview / IDE with project open]**

> To summarize, this Secure Authentication System provides:
>
> - **bcrypt password hashing** with salt
> - **NIST-compliant password policy** with a common password blocklist
> - **Two-factor authentication** via email OTP
> - **Image-based CAPTCHA** on all forms
> - **Role-based access control** with a full admin panel
> - **Atomic data persistence** for crash safety
> - **Comprehensive audit logging**
> - Both **web** and **desktop** interfaces
>
> The entire system is modular and well-structured, making it easy to extend or integrate into larger projects.
>
> Thank you for watching! Feel free to check out the source code and try it out yourself.

---

## Production Notes

| Detail             | Value                                                                                    |
| ------------------ | ---------------------------------------------------------------------------------------- |
| **Total Duration** | ~10 minutes                                                                              |
| **Resolution**     | 1920x1080 recommended                                                                    |
| **Browser**        | Any modern browser (Chrome/Firefox)                                                      |
| **Font Size**      | Increase IDE and terminal font to 16-18px for readability                                |
| **Tip**            | Pre-configure SMTP in `.env` or keep `otp_events.log` open to show OTP codes during demo |
