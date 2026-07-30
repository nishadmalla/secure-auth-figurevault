# Secure Authentication System

A secure user management system built with Python featuring user registration, login, two-factor authentication (2FA) via email OTP, image-based CAPTCHA, bcrypt password hashing, role-based access control, and an admin panel. Designed following NIST password guidelines and OWASP security best practices.

Available as both a **Flask web application** and a **Tkinter desktop application**.

---

## Features

- **User Registration** with profile image upload and real-time field validation
- **Password Policy** (NIST SP 800-63B aligned):
  - Minimum 8 characters
  - Uppercase, lowercase, digit, and special character required
  - Common/sequential password rejection (blocklist of 200+ passwords)
  - Password history tracking (last 3 passwords cannot be reused)
  - Live password strength meter (Weak / Medium / Strong)
- **bcrypt Password Hashing** with automatic salting
- **Image-based CAPTCHA** on all login and registration forms
- **Two-Factor Authentication (2FA)** via email OTP (6-digit code, 5-minute expiry)
- **Role-Based Access Control (RBAC)** — User and Admin roles
- **Admin Panel** — View users, reset passwords, delete accounts, view password hashes
- **Audit Logging** — Failed logins, incorrect CAPTCHAs, invalid/expired OTPs logged to files
- **JSON file-based storage** with atomic writes (crash-safe)

---

## Tech Stack

| Component         | Technology                          |
|-------------------|-------------------------------------|
| Language          | Python 3.10+                        |
| Web Framework     | Flask                               |
| Desktop GUI       | Tkinter                             |
| Password Hashing  | bcrypt                              |
| CAPTCHA           | captcha (Python library)            |
| Image Processing  | Pillow (PIL)                        |
| Email (OTP)       | smtplib + SSL (Python stdlib)       |
| Data Storage      | JSON (users.json)                   |
| Frontend          | HTML, CSS, JavaScript (no frameworks)|

---

## Project Structure

```
authSystem/
├── web_app.py                     # Flask web application entry point
├── main.py                        # Tkinter desktop application entry point
├── config.py                      # Central configuration (paths, SMTP, policy)
├── requirements.txt               # Python dependencies
│
├── auth/                          # Authentication & security modules
│   ├── hashing.py                 # bcrypt hash/verify wrappers
│   ├── password_policy.py         # NIST password validation & strength meter
│   ├── captcha_manager.py         # Image CAPTCHA generation & verification
│   ├── otp_manager.py             # OTP generation, email sending, verification
│   └── rbac.py                    # Role-based access control functions
│
├── data/                          # Data persistence layer
│   ├── user_store.py              # JSON-based user CRUD with atomic saves
│   └── audit_logger.py            # Structured logging for security events
│
├── templates/                     # Flask HTML templates (Jinja2)
│   ├── base.html                  # Base template with dark theme
│   ├── login.html                 # User login page
│   ├── register.html              # Registration with real-time validation
│   ├── admin_login.html           # Admin login page
│   ├── otp.html                   # OTP verification with countdown timer
│   ├── dashboard.html             # User dashboard
│   └── admin_panel.html           # Admin user management panel
│
├── static/                        # Static assets
│   └── style.css                  # Dark theme CSS
│
├── gui/                           # Tkinter desktop GUI frames
│   ├── app.py                     # Main window & frame navigation
│   ├── styles.py                  # Desktop UI theme & widget helpers
│   ├── login_frame.py             # User login frame
│   ├── admin_login_frame.py       # Admin login frame
│   ├── registration_frame.py      # Registration frame
│   ├── otp_frame.py               # OTP verification frame
│   ├── user_dashboard_frame.py    # User dashboard frame
│   └── admin_panel_frame.py       # Admin panel frame
│
├── storage/                       # Runtime data (auto-created)
│   ├── users.json                 # User accounts database
│   └── profile_images/            # Uploaded profile images
│
├── logs/                          # Audit logs (auto-created)
│   ├── login_events.log
│   ├── captcha_events.log
│   └── otp_events.log
│
└── assets/
    └── common_passwords.txt       # Blocked common passwords list
```

---

## Installation

### Prerequisites

- Python 3.10 or higher
- pip (Python package manager)

### Steps

1. **Clone or download the project:**
   ```bash
   cd authSystem
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure email for OTP (optional):**

   Create a `.env` file or set environment variables:
   ```bash
   export SMTP_HOST=smtp.gmail.com
   export SMTP_PORT=587
   export SMTP_USER=your-email@gmail.com
   export SMTP_PASSWORD=your-app-password
   ```

   > **Gmail users:** You need an [App Password](https://support.google.com/accounts/answer/185833), not your regular password. Enable 2-Step Verification in your Google account first.

   If SMTP is not configured, OTPs will be logged to `logs/otp_events.log` instead of being emailed.

---

## Running the Application

### Web Version (Flask)

```bash
python web_app.py
```

Open your browser at: **http://localhost:5000**

### Desktop Version (Tkinter)

```bash
python main.py
```

---

## Default Admin Account

On first run, a default admin account is created:

| Field    | Value          |
|----------|----------------|
| Username | `admin`        |
| Password | `Admin@1234`   |

> Change this password after first login.

---

## Usage Guide

### User Registration

1. Navigate to `/register` (web) or click "Register" (desktop)
2. Fill in all required fields — validation happens in real-time as you type:
   - **Username**: 3-20 characters, letters/numbers/underscores, checked for availability
   - **Email**: Format validated in real-time
   - **Password**: Live strength meter and requirement checklist
   - **Confirm Password**: Match verification as you type
3. Solve the CAPTCHA
4. Click "Create Account"

### User Login

1. Enter username and password
2. Solve the CAPTCHA
3. A 6-digit OTP is sent to your registered email
4. Enter the OTP within 5 minutes
5. Access your dashboard

### Admin Panel

1. Go to `/admin-login` (web) or click "Admin Login" (desktop)
2. Login with admin credentials + CAPTCHA
3. Available actions:
   - **View Details**: See full user information including password hash
   - **Reset Password**: Set a new password (must meet policy, cannot reuse last 3)
   - **Delete User**: Remove a user account (cannot delete yourself)

---

## Security Features

| Feature                  | Implementation                                           |
|--------------------------|----------------------------------------------------------|
| Password Hashing         | bcrypt with automatic salting                            |
| Password Policy          | NIST SP 800-63B compliant rules                          |
| Password History         | Last 3 hashes stored, reuse blocked via bcrypt comparison|
| Common Password Check    | Blocklist of 200+ common passwords                       |
| CAPTCHA                  | Image-based, on all forms                                |
| Two-Factor Auth (2FA)    | Time-bound 6-digit OTP via email                         |
| Role-Based Access        | User / Admin separation with route protection            |
| Input Validation         | Server-side + real-time client-side validation           |
| Audit Logging            | Failed logins, bad CAPTCHAs, invalid OTPs logged         |
| Atomic File Writes       | Write-to-temp-then-rename prevents data corruption       |
| Session Management       | Server-side sessions with random secret key              |

---

## API Endpoints (Web Version)

These endpoints power the real-time validation on the frontend:

| Endpoint                  | Method | Description                          |
|---------------------------|--------|--------------------------------------|
| `/api/check-username`     | GET    | Check username availability          |
| `/api/check-password`     | GET    | Validate password & return strength  |
| `/api/captcha-refresh`    | GET    | Generate a new CAPTCHA image         |
| `/api/otp-remaining`      | GET    | Get OTP countdown seconds remaining  |

---

## Data Schema

User records are stored in `storage/users.json`:

```json
{
  "username": {
    "password_hash": "$2b$12$...",
    "password_history": ["$2b$12$..."],
    "created_at": "2025-06-02T21:42:01",
    "last_login": "2025-06-05T08:20:22",
    "is_admin": false,
    "first_name": "John",
    "last_name": "Doe",
    "email": "john@example.com",
    "contact": "+1234567890",
    "profile_image": "profile_images/username.jpg"
  }
}
```

---

## Configuration

All settings are centralized in `config.py`:

| Setting                 | Default           | Description                     |
|-------------------------|-------------------|---------------------------------|
| `MIN_PASSWORD_LENGTH`   | `8`               | Minimum password length         |
| `PASSWORD_HISTORY_LIMIT`| `3`               | Number of old passwords tracked |
| `OTP_EXPIRY_SECONDS`    | `300`             | OTP validity period (5 minutes) |
| `OTP_LENGTH`            | `6`               | Number of digits in OTP         |
| `CAPTCHA_LENGTH`        | `5`               | Characters in CAPTCHA           |
| `SMTP_HOST`             | `smtp.gmail.com`  | Mail server (env var)           |
| `SMTP_PORT`             | `587`             | Mail server port (env var)      |
| `SMTP_USER`             | (empty)           | Email address (env var)         |
| `SMTP_PASSWORD`         | (empty)           | Email app password (env var)    |

---

## Audit Logs

Security events are logged to the `logs/` directory:

- **`login_events.log`** — Successful/failed login attempts
- **`captcha_events.log`** — Incorrect CAPTCHA entries
- **`otp_events.log`** — OTP sent, verified, expired, or invalid attempts

Log format:
```
2025-06-05 08:20:22 | WARNING | Failed login for admin: incorrect password
2025-06-05 08:20:35 | WARNING | Incorrect CAPTCHA on User Login by admin
2025-06-05 08:21:01 | INFO    | OTP sent to user@example.com for user john
```

---

## References

- [NIST SP 800-63B — Digital Identity Guidelines](https://pages.nist.gov/800-63-3/sp800-63b.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [bcrypt — Wikipedia](https://en.wikipedia.org/wiki/Bcrypt)
- Stallings, W. (2022). *Network Security Essentials: Applications and Standards*. 7th ed. Pearson.
