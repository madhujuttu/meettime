# MeetTime V2 – Advanced Intelligent Meeting Manager

MeetTime V2 is a professional, high-performance, privacy-first Windows desktop application built with Python and CustomTkinter. It empowers professionals, teams, and students to schedule, manage, prepare for, and automatically launch online meetings across all major platforms.

---

## 🌟 What's New in Version 2.0

### 1. 🌐 Multi-Platform Meeting Support
- **Automatic Platform Detection**: Seamlessly detects meeting platform directly from the URL.
- **Supported Platforms**:
  - **Google Meet** (`meet.google.com/...`)
  - **Zoom** (`zoom.us/j/...` or vanity subdomains)
  - **Microsoft Teams** (`teams.microsoft.com/...` or `teams.live.com/...`)
  - **Web / Custom Meeting URLs** (Webex, Chime, Jitsi, or internal corporate HTTPS links)
- **Safe Domain Whitelist & Validation**: Enforces HTTPS protocols and sanitizes room codes and parameters while preventing malicious URI schemes.
- **Manual Override**: Allows overriding auto-detection when custom platform URLs are used.

### 2. 📝 Meeting Preparation Workspace
- **Agenda & Notes**: Maintain structured meeting agendas, personal notes, and discussion points.
- **Pre-Meeting Checklist**: Interactive actionable checklist with check-off states persisted directly in SQLite.
- **Document Attachments**: Link local documents directly to individual meetings.
- **Live Prep Countdown**: Real-time ticker counting down to the exact scheduled meeting start time.
- **Automated Preparation Trigger**: Optional prep mode triggers a lead-time notification (e.g. 5, 10, or 15 minutes before meeting) and opens the preparation workspace automatically.

### 3. 📎 Local Document Attachments
- **Supported File Types**: PDF, DOCX, DOC, XLSX, XLS, PPTX, PPT, TXT, PNG, JPG, JPEG, ZIP, MD.
- **Native Windows Launching**: Double-click or click "Open" to launch files immediately using the default registered Windows application (Adobe Acrobat, Word, Excel, Photos, etc.).
- **Missing File Protection**: Verifies disk presence and alerts gracefully if files have been moved or removed.
- **100% Local Privacy**: File paths and metadata are stored in SQLite; documents are never uploaded to external servers.

### 4. ⚠️ Intelligent Scheduling Conflict Detection
- **Full Overlap**: Detects meetings occurring at the exact same time.
- **Partial Overlap**: Detects overlapping meetings with staggered start/end times based on meeting duration.
- **Preparation Collision**: Alerts if prep buffer intersects with an ongoing or preceding meeting.
- **Conflict Resolution Modal**: Displays warning with options to "Save Anyway", "Adjust Time", or "Cancel".
- **Non-Destructive**: Never deletes or modifies existing meetings without explicit user instruction.

### 5. 📅 Advanced 3-View Calendar
- **Month View**: Complete monthly calendar grid with dot indicators and platform badges.
- **Week View**: 7-day chronological agenda view showing scheduled time slots and meeting duration.
- **Day View**: Detailed hourly breakdown for the selected day with one-click preparation access.
- **Date Navigation**: Previous/Next controls, "Today" quick jump, and direct date filtering.

### 6. 📈 Comprehensive Meeting Analytics
- **Key Metrics**:
  - Total Scheduled Meetings
  - Meetings Launched
  - Meetings Attended & Attendance Rate %
  - Missed Meetings
  - Cancelled Meetings
  - Total Scheduled Meeting Hours
- **Platform Distribution**: Visual breakdown of Google Meet vs. Zoom vs. Teams vs. Custom meetings.
- **Weekly Activity Chart**: Day-by-day distribution bar chart showing busiest meeting days.
- **Attendance Verification**: One-click actions to mark meetings as Attended or Missed.

### 7. ⌨️ Global Keyboard Shortcuts
- `Ctrl + N`: Schedule New Meeting
- `Ctrl + D`: Open Dashboard
- `Ctrl + M`: Open My Meetings
- `Ctrl + C`: Open Calendar View
- `Ctrl + A`: Open Analytics View
- `Ctrl + S`: Open Settings
- `F5`: Refresh Active View Data

---

## 🚀 Core Features & Architecture

### 📊 SaaS-Style Modern Dashboard
- Hero card with live ticking countdown to next upcoming meeting.
- Real-time digital clock and current date display.
- Active background scheduler status badge.
- Instant statistics: Total, Upcoming, Completed, Today's Meetings, Attended, Missed.
- Quick action buttons to launch, prepare, or reschedule meetings.

### ⏰ Smart Automatic Reminder Popup
- Appears on top of all windows at scheduled meeting time.
- Configurable countdown timer (default 15 seconds) with visual progress bar.
- Platform branding, meeting title, priority indicator, and scheduled time.
- Action buttons:
  - **Open Now**: Immediately launches meeting URL in default browser.
  - **Snooze**: Reschedule reminder for 1 min, 5 min, or 10 min.
  - **Prep Workspace**: Jump straight into agenda and attached files.
  - **Cancel**: Aborts automatic launching.
- Prevents duplicate executions across application restarts.

### 🔁 Advanced Recurrence Scheduling
- One-time meetings.
- Daily meetings.
- Weekly meetings (on selected day).
- Weekdays meetings (Monday through Friday).
- Custom recurrence (custom combination of days: Mon, Wed, Fri, etc.).
- Automatically advances to next scheduled occurrence upon trigger.

### 💻 Windows Integration & Background Execution
- **System Tray**: Minimizes cleanly to Windows system notification area.
- **Background Scheduling**: Scheduler remains 100% active while window is minimized or closed to tray.
- **Windows Startup**: Automatically launch on Windows boot (`--minimized` or `--tray` flag supported).
- **Toast Notifications**: Native Windows 10/11 desktop notifications with alert chimes.

---

## 🛠️ Technology Stack

- **GUI Framework**: Python 3 + [CustomTkinter](https://customtkinter.tomschimansky.com/) (modern dark/light theme desktop interface).
- **Database**: SQLite 3 with parameterized queries, atomic transactions, and automated schema migration.
- **Scheduler**: [APScheduler](https://apscheduler.readthedocs.io/) (robust background scheduling engine).
- **Windows Integration**: `winotify` (native toast notifications), `pystray` (system tray), `winreg` (startup).
- **Executable Packaging**: PyInstaller standalone bundle (`dist/MeetTime/MeetTime.exe`).

---

## 📂 Project Structure

```
meet time/
├── main.py                     # Main application entry point & logging setup
├── requirements.txt            # Python dependencies
├── README.md                   # Complete application guide & documentation
├── meettime.spec               # PyInstaller specification file
├── build_exe.py                # Executable compilation script
├── build_exe.bat               # Windows batch script for one-click build
├── run.bat                     # Windows batch script for running from source
│
├── assets/                     # Application icons and branding
│   ├── app_icon.ico            # Windows multi-size application icon
│   ├── icon.png                # High-resolution PNG logo
│   └── generate_assets.py      # Icon generator script
│
├── database/                   # SQLite database persistence layer
│   ├── __init__.py
│   ├── database.py             # DatabaseManager with safe migrations & CRUD
│   └── models.py               # Meeting, Notes, Task, Attachment, History models
│
├── scheduler/                  # APScheduler background engine
│   ├── __init__.py
│   └── scheduler.py            # MeetingScheduler & trigger dispatchers
│
├── services/                   # Business logic and platform services
│   ├── __init__.py
│   ├── browser_service.py      # Multi-platform URL detection & browser launching
│   ├── conflict_service.py     # Meeting conflict & overlap detection engine
│   ├── attachment_service.py   # Local document validator & launcher
│   ├── notification_service.py # Windows toasts & audio chimes
│   └── startup_service.py      # Windows registry startup manager
│
├── ui/                         # CustomTkinter UI views and dialogs
│   ├── __init__.py
│   ├── main_window.py          # Main application window & sidebar navigation
│   ├── dashboard.py            # Overview dashboard & live countdown
│   ├── meetings.py             # Meeting management & filterable list
│   ├── add_meeting.py          # Scheduling form with conflict detection
│   ├── prep_workspace.py       # Meeting preparation workspace modal
│   ├── conflict_dialog.py      # Conflict warning dialog
│   ├── calendar.py             # Advanced Month / Week / Day calendar
│   ├── analytics.py            # Meeting analytics & attendance dashboard
│   ├── popup.py                # Priority reminder countdown dialog
│   ├── settings.py             # Preferences, theme, and browser settings
│   └── about.py                # Version information & architecture details
│
├── tests/                      # Automated test suite (45/45 passing)
│   ├── run_tests.py            # Test suite runner
│   ├── test_database.py        # Database operations & migrations
│   ├── test_services.py        # Browser, platform, notification tests
│   ├── test_scheduler.py       # APScheduler & recurrence tests
│   ├── test_v2_features.py     # V2 multi-platform, conflicts, prep, analytics
│   └── test_e2e_scenarios.py   # Comprehensive end-to-end user workflows
│
└── logs/                       # Rotating application logs
    └── meettime.log
```

---

## ⚙️ Installation & Running

### Requirements
- Windows 10 or Windows 11
- Python 3.10+ (Tested on Python 3.14)

### Running from Source
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Launch the application:
   ```bash
   python main.py
   ```
   Or double-click `run.bat`.

### Running Tests
Execute the comprehensive automated test suite (45 unit and end-to-end tests):
```bash
python tests/run_tests.py
```

### Compiling to Windows Executable
To build a standalone executable:
```bash
python build_exe.py
```
Or double-click `build_exe.bat`.
The compiled binary will be located at:
`dist/MeetTime/MeetTime.exe`

---

## 🔒 Security & Privacy

- **Local Data Storage**: All meeting records, notes, checklists, and history are stored strictly in `meettime.db` on your local machine.
- **Zero Cloud Leakage**: No telemetry, analytics, third-party trackers, or API keys are required.
- **Local Attachments**: File paths point directly to your local filesystem.
- **Safe Browser Launching**: URLs are strictly sanitized before execution; dangerous schemes (`javascript:`, `file:`, `data:`) are rejected.

---

## 📄 License
Open source under the MIT License. Free for personal and commercial use.
