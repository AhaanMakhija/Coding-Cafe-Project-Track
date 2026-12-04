# ORBIT

**Organized Resources, Boards, Info & Timetable**: one place for Plaksha students to find course material, discuss it, and see campus events alongside their own classes.

> Explorer Track project for Coding Café (FM102), 2026, built by Ahaan Makhija.
> Status: **Complete and polished.** All modules built, 482 tests at 99% coverage, demo data ready. After the Week 6 freeze, user testing led to course calendars, AM/PM time pickers, venue clash checks, `.ics` export, an admin role, and email verification with password reset.
> What I learned along the way is in [REFLECTION.md](REFLECTION.md).

---

## The problem

Course notes, slides and past papers are scattered across Drive folders, WhatsApp groups and emails. Campus events and class timetables live in separate places too. Finding the right file or remembering what's on this week takes longer than it should.

## What ORBIT does

| Module | What you can do | Status |
| --- | --- | --- |
| **Accounts** | Sign up and verify your email with a 6-digit emailed code (or the link in the same email), log in, reset a forgotten password by email, and change your name, email or password in settings. Five wrong passwords lock an account for 15 minutes. Three roles: student, staff and admin; staff and admins sign up with their own access code. | ✅ Built |
| **Courses** | Browse the catalogue, join and leave the courses you take. Each course page has a week calendar of its classes and events. Staff create courses and set when they meet; joining a course adds its classes to your calendar. | ✅ Built |
| **Resource library** | Upload files (PDF, DOCX, PPTX, PNG, JPG; 10 MB max) or save links (Google Drive, OneDrive, YouTube, any web page). Staff uploads are stamped **official**. Search titles and tags, filter by type and source, edit or delete your own. | ✅ Built |
| **Calendar** | One calendar that merges campus events (posted by staff), your courses' events (exams, deadlines, study groups, added by anyone in the course) and your own weekly classes. Week, month and list views, with layers you can switch on and off. Times are picked and shown with AM/PM. Venues are picked from a list staff keep (so one room can't appear under two spellings), and two events can't book the same venue at the same time. Download your calendar (upcoming only, or the whole thing including past events), or one course's, as an `.ics` file for Google Calendar, Outlook or Apple Calendar. | ✅ Built |
| **Boards** | A discussion board per course. Start threads, reply, and attach files to replies (attachments also appear in the library, tagged `#board`). Staff replies are stamped so answers stand out. Authors and staff can delete. | ✅ Built |
| **Admin** | Admins see every account with its courses and activity, search and filter them, and change any account's name, email, role or password. They can also mark an email verified or unlock a locked account. | ✅ Built |

### Stretch goals

- ~~Export your calendar as an `.ics` file for Google/Outlook~~ ✅ done: your calendar (upcoming or everything) or one course
- Pick files straight from Google Drive using Google sign-in
- Email reminders before events (the mail module is ready)
- Upvotes and reporting on posts

## Getting started

Requires Python 3.11 or newer.

```bash
git clone https://github.com/AhaanMakhija/Coding-Cafe-Project-Track.git orbit
cd orbit
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

Install the dependencies and start the app:

```bash
pip install -r requirements.txt
flask --app app run --debug
```

Open <http://127.0.0.1:5000>. The database (`instance/orbit.db`) and its tables are created automatically on first run.

### Email

New accounts verify their email by typing the 6-digit code it contains (or clicking its link), and forgotten passwords are reset with an emailed link. Out of the box no mail server is set up, so ORBIT **saves** each email instead of sending it: open <http://127.0.0.1:5000/dev/outbox> to read them, copy the code or click the links. That page only exists while running with `--debug`.

**Sending real email through Gmail** takes two steps:

1. Turn on 2-Step Verification for the Gmail account, then create an *app password* at <https://myaccount.google.com/apppasswords> (16 letters; your normal password won't work).
2. Run this and type the address and app password when asked (the password is hidden as you type):

   ```bash
   flask --app app setup-email
   ```

It sends a test email first and only saves the settings if that works, so a wrong password is caught straight away. They're saved to `.env`, which Flask loads on start (python-dotenv) and git ignores, so the password stays on your computer. Restart ORBIT afterwards. You can also write `.env` by hand (see `.env.example`) or set the `MAIL_*` variables in the terminal (see [Configuration](#configuration)).

### Opening ORBIT on phones and other computers (same Wi-Fi)

Run ORBIT so other devices on your network can reach it. Without real email, turn on the **demo inbox**: after signing up, the "check your email" page shows each person the email ORBIT saved for them, code included, so the code step works on any phone with no setup:

```powershell
# Windows (PowerShell)
$env:DEMO_INBOX="1"; flask --app app run --host 0.0.0.0 --port 5000
```
```bash
# macOS / Linux
DEMO_INBOX=1 flask --app app run --host 0.0.0.0 --port 5000
```

The demo inbox only shows people their own emails, but anyone can see the code for whatever address they typed, so it doesn't prove they own it: it's for demos only. With real Gmail settings in `.env` (see [Email](#email)) it switches off by itself. To skip the code step entirely instead, use `REQUIRE_EMAIL_VERIFICATION=0`.

Find the laptop's address (`ipconfig` on Windows, look for *IPv4 Address*, e.g. `192.168.1.23`) and open `http://192.168.1.23:5000` on the other device. If Windows asks whether to allow Python on **private** networks, say yes.

Leave out `--debug` here: Flask's debugger can run code, so it must never be reachable from other devices. Without it, "Forgot password" is hidden unless a real mail server is set up. Everyone joining sees the same data and their changes appear for each other on refresh.

### Roles: student, staff and admin

| Role | Can do |
| --- | --- |
| Student | Join courses, add resources and course events, post on boards, keep a timetable |
| Staff | Everything a student can, plus create courses, keep the venue list, post campus-wide events, and have uploads stamped official |
| Admin | Everything staff can, plus see and change every account on the **Admin** page |

**Becoming an admin:** on the sign-up page choose **Admin** and type the admin code. The code is the `ADMIN_SIGNUP_CODE` setting, which is `admin` for local demos. Set it to a long secret anywhere real, or anyone could make themselves admin.

**Becoming staff:** on the sign-up page choose **Staff** and type the staff code (`STAFF_SIGNUP_CODE`, `staff` for local demos). Staff get the **Official** stamp and can create courses, set class times and post campus events, but can't open the Admin page. An admin can also change an account's role, or from a terminal on the server:

```bash
flask --app app make-staff you@example.com
```

### Loading demo data

To try ORBIT without typing everything in, fill an empty database with sample courses, files, links, campus events, a weekly timetable and board threads:

```bash
flask --app app seed-demo
```

It prints six demo accounts (three students, two staff, one admin) and one shared password:

| Log in as | To see |
| --- | --- |
| `riya@orbit-demo.edu` | A student with seven courses, 21 classes a week (two lectures and a tutorial or lab per course) and board posts |
| `meera@orbit-demo.edu` | Staff: create courses, post campus-wide events |
| `admin@orbit-demo.edu` | Admin: the Admin page with every account |

Demo accounts are already verified, so they skip the email step. There are ten courses, and each student's timetable comes from their courses' class times, so classmates share them and nobody's classes overlap. Every course meets three times a week, in blocks that never clash, and has its own sample events (exams, deadlines, office hours, a study group). Dates are worked out from today: most events are coming up, a few happened last week (so past weeks and the "Whole calendar" download aren't empty), and posts are always recent. Log in as two accounts in two different browsers to see one account's changes appear for the other on refresh.

> **Upgrading from an earlier version?** The database layout changed (accounts now record email verification and failed logins). Everyone is logged out once, because login cookies changed format. Run `flask --app app seed-demo --reset`, or delete `instance/orbit.db`, so the tables are recreated.

The command refuses to run on a database that already has accounts. `--reset` replaces everything after asking for confirmation, and `--password` sets the password instead of generating a random one.

### Configuration

Settings live in [`config.py`](config.py). For anything other than local development, set these environment variables:

| Variable | Purpose | Default |
| --- | --- | --- |
| `SECRET_KEY` | Signs login cookies and CSRF tokens | A development-only value |
| `DATABASE_URL` | Database location (any SQLAlchemy URL) | SQLite file at `instance/orbit.db` |
| `STAFF_SIGNUP_CODE` | Code needed to sign up as staff | `staff` (demo only) |
| `ADMIN_SIGNUP_CODE` | Code needed to sign up as an admin | `admin` (demo only) |
| `MAIL_SERVER` | SMTP server for sending email, e.g. `smtp.gmail.com` | Empty: emails are saved to `instance/outbox/` |
| `MAIL_PORT` | SMTP port | `587` |
| `MAIL_USERNAME`, `MAIL_PASSWORD` | Login for the mail server (for Gmail, an app password) | Empty |
| `MAIL_USE_TLS` | Encrypt the connection (`0` to turn off) | On |
| `MAIL_SENDER` | The "From" address | `ORBIT <no-reply@orbit.local>` |
| `REQUIRE_EMAIL_VERIFICATION` | `0` lets new accounts in without the emailed code (for demos where no email can arrive) | On |
| `DEMO_INBOX` | `1` shows people their own saved email (with the code) on the check-email page when no mail server is set up. Demos only | Off |

### Running the tests

```bash
pytest -q
```

482 tests cover the models, every route, permissions (logged out, student, staff, admin), bad input, the upload safety rules, venue clashes, the `.ics` format, email links and codes (expired, tampered, reused, guessed), course timetables, lockouts, error pages and the demo command. Tests use an in-memory database, a temporary upload folder and a temporary outbox, and a fake mail server stands in for SMTP, so they never touch your real data or send real email.

To see which lines the tests run:

```bash
pytest -q --cov=app --cov-report=term-missing
```

Coverage is 99%. The lines not run are the `__repr__` methods used when debugging and two back-up permission checks in the calendar that the form's dropdown already makes unreachable. Failure paths are tested on purpose, for example a database save that fails after a file was written, to check the file is cleaned up.

## Tech stack

| Layer | Choice |
| --- | --- |
| Web framework | Flask, one Blueprint per feature |
| Templates and styling | Jinja2 + a hand-written stylesheet (`app/static/css/orbit.css`) |
| Database | SQLite via Flask-SQLAlchemy |
| Auth | Flask-Login + Werkzeug password hashing; itsdangerous (comes with Flask) for signed email links |
| Email | Python's `smtplib`, or a local outbox when no server is set |
| Forms | Flask-WTF (validation + CSRF protection) |
| Calendar UI | FullCalendar 6, fed by three JSON routes (campus events, course events, your classes) |
| Tests | pytest + Flask's test client |

## Architecture

```
Browser (Jinja pages + FullCalendar)
        │  HTTP requests
        ▼
┌───────────────── Flask app: create_app() ─────────────────┐
│  auth/        resources/     calendar/     forum/    admin/   │  one Blueprint
│  /auth/...    /courses/...   /calendar/... /board/   /admin/  │  per feature
└──────────────────────────────┬────────────────────────────────┘
             SQLAlchemy    │   saved files
             ┌─────────────┴─────────────┐
             ▼                           ▼
     SQLite database               uploads/ folder
     (instance/orbit.db)           (random file names)
```

`create_app()` in [`app/__init__.py`](app/__init__.py) is an **application factory**: it builds the app from a config class, so tests can create a separate app with `TestConfig`. Shared extension objects (`db`, `login_manager`, `csrf`) live in [`app/extensions.py`](app/extensions.py) to avoid circular imports.

### Data model

`Course` is the hub most other tables point to.

| Table | Key fields | Rules enforced by the database |
| --- | --- | --- |
| `User` | name, email, password_hash, role, created_at, email_verified_at, failed_logins, locked_until | Email unique (stored lower-case); role is student, staff or admin |
| `Course` | code, name, term | Code unique per term |
| `enrollment` | user_id, course_id | Many-to-many link between users and courses |
| `Resource` | title, kind, file_path *or* url, type, tags, is_official | Exactly one of file_path / url, matching kind |
| `Event` | title, start_at, end_at, location, description, course_id (empty = campus-wide) | Ends after it starts |
| `Venue` | name | Unique; the event form's venue list |
| `CourseTime` | course_id, weekday (0 = Monday), start_time, end_time, room | When a course meets; weekday 0–6; ends after it starts |
| `ClassSlot` | user_id, course_id, weekday, start_time, end_time, room | One class in your own timetable (copied from `CourseTime` when you join); same rules |
| `EmailCode` | user_id, email, code_hash, expires_at, tries_left | One per user; a new code replaces the old one |
| `Thread` | course_id, author_id, title, body | |
| `Post` | thread_id, author_id, body, attachment_resource_id | Attachment is a `Resource`, reusing the upload code |

### Project structure

```
app/
  __init__.py        create_app(): config, extensions, Blueprints, security headers
  extensions.py      db, login_manager, csrf
  errors.py          friendly 400/403/404/405/413/500 pages
  demo.py            `flask seed-demo` sample data
  mail.py            send_email(): SMTP, or the local outbox and /dev/outbox
  email_setup.py     `flask setup-email`: test Gmail details, then save them to .env
  models.py          the eight tables
  auth/              sign up, verify email, log in/out, password reset, settings, `flask make-staff`
    tokens.py          signed, expiring links for the emails
    codes.py           6-digit email codes: made, hashed, checked
  resources/         courses, enrollment, uploads and links, search, edit/delete
    storage.py         safe file saving (allow-list, random names)
    queries.py         search and filter logic
    links.py           "Google Drive", "YouTube"... labels for saved links
  calendar/          campus and course events, weekly classes, JSON feeds
    feeds.py           converts events/classes to FullCalendar's format
    venues.py          the "one event per venue at a time" rule, and the venue dropdown
    venue_pages.py     the Venues page where staff keep the list
    ics.py             builds .ics calendar files
    course_times.py    a course's own timetable: feeds, and staff adding/removing times
  forum/             course boards: threads, replies, attachments
  admin/             all accounts, details and editing (admins only)
  permissions.py     who may post, edit and delete (shared by library and boards)
  template_filters.py  "3 files", "3 hours ago" helpers for templates
  templates/         Jinja pages, one folder per Blueprint; email/ holds the email texts
  static/            orbit.css, calendar.js
tests/               pytest, one file per area
uploads/             saved files (git-ignored)
instance/            SQLite database (git-ignored)
config.py
requirements.txt
```

## Security

| Risk | How ORBIT handles it |
| --- | --- |
| Stolen passwords | Only salted hashes are stored (Werkzeug) |
| Forged form submissions | CSRF token on every form; logout, join, leave and delete are POST-only |
| Students acting as staff or admin | Sign-up only creates students, or staff and admins who know their code (compared in constant time); roles change only on the Admin page or with `flask make-staff`; staff and admin pages return 403 to everyone else |
| Locking everyone out | The last admin can't be demoted |
| Admins reading passwords | Impossible: only hashes are stored. Admins can set a new password, never see one |
| Dangerous uploads | Allow-list of file types, 10 MB limit, random stored names (no `../` tricks or overwrites), always served as downloads |
| Malicious links | Only `http://` and `https://` links are accepted, so `javascript:` links are rejected |
| Redirect to a fake site after login | `?next=` only accepts paths on ORBIT itself |
| Account discovery | Wrong email and wrong password give the same login error; "Forgot password" gives the same answer whether or not the account exists |
| Password guessing | Five wrong passwords in a row lock the account for 15 minutes (even the right password is refused until then) |
| Fake sign-ups with someone else's email | The account stays held on "check your email" until the code (or link) sent to that address is used |
| Guessing the email code | Only a keyed hash is stored; a code works for 10 minutes and 5 tries, then a new one is needed (one a minute) |
| Forged or reused email links | Links are signed with `SECRET_KEY` and expire (3 days to verify, 1 hour to reset). A reset link is tied to the current password, so it works once; a verify link is tied to the email it was sent to |
| A stolen login cookie, or a forgotten logged-in computer | Login cookies include a fingerprint of the password, so changing or resetting it logs out every other device. Changing your password asks for the current one |
| Inbox flooding | One verification or reset email per minute from each browser |
| Script injection | Jinja escapes all user text; user text is never placed inside JavaScript |
| Cookie theft and cross-site requests | Login cookies are `HttpOnly` (hidden from JavaScript) and `SameSite=Lax` (not sent with forms from other sites) |
| Browser guessing file types, clickjacking | `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY` on every response |
| Leaking internals | Error pages never show error details; a failed request rolls back its database changes |

## Roadmap

| Explorer week | Course week | Goal | Status |
| --- | --- | --- | --- |
| 1 | 5 | Proposal, repo, Flask skeleton, models | ✅ Done |
| 2 | 6 | Design doc, accounts and roles | ✅ Accounts done; design doc in progress |
| 3 | 7 | Courses, upload and save links (first prototype) | ✅ Done |
| 4 | 8 | Browse, filter, search, official badge, edit/delete | ✅ Done |
| 5 | 9 | **Midpoint checkpoint.** Calendar: events + classes | ✅ Done |
| 6 | 10 | Boards. **Feature freeze** | ✅ Done |
| 7 | 11 | Testing, error handling, upload limits | ✅ Done: 99% coverage, friendly error pages |
| 8 | 12 | Bug fixes, cleanup, polish, demo seed data | ✅ Done: `flask seed-demo`, security headers, mobile polish |
| 9 | 13 | Documentation | ✅ README done; design doc in progress |
| 10 | 14 | Demo prep and buffer. Buffer used for changes from user testing: course calendars, AM/PM times, venue clashes, `.ics` export, admin role, email verification and password reset, bug fixes | ✅ Done (482 tests) |
| — | 15 | Final presentation: 6-minute talk with a live demo on the room's Wi-Fi | Ready: deck, script and demo data prepared |

## Known limitations

Honest notes on what ORBIT does not do yet, and what would come next:

- **No database migrations.** Tables are created on first run; changing a model means recreating the database. Flask-Migrate would fix this.
- **File types are checked by extension, not content.** A renamed file passes the check, but it is always served as a download with `nosniff`, so it never runs in the browser.
- **One time zone.** Events are stored as campus wall-clock times, which suits a single campus. `.ics` files use the same "floating" local times.
- **Events fit within one day.** The form has one date with a start and end time; multi-day events aren't supported.
- **Weekly classes don't block venues.** Many students list the same lecture in the same room, so only one-off events take part in the clash check.
- **No pagination.** Long libraries and boards show every item on one page.
- **Lockout is per account.** Someone who knows your email could lock you out for 15 minutes on purpose; a reset link unlocks it at once. Limiting by IP address as well would need a shared store such as Redis.
- **No email reminders yet.** The mail module could send them, but that needs a scheduled job.

## Design decisions

- **Drive links instead of the Drive API.** Saving a share link covers "keep your documents in one place" without Google sign-in setup, which could take weeks. Links also have no size limit, so they're the fallback for files over 10 MB. Full Drive integration is a stretch goal.
- **SQLite first.** A single file with zero setup; the models are written with SQLAlchemy so moving to Postgres later is a config change.
- **Blueprint per feature.** Keeps code modular and lets each part be tested and demoed on its own.
- **Rules in the database as well as the forms.** Forms give friendly error messages; database constraints (unique emails, file *or* link, end after start) are the safety net if a bug ever skips a form check.
- **Weekly classes are stored once.** A class slot is a weekday plus times, and FullCalendar repeats it every week, instead of storing a row for every date.
- **Staff promotion is a terminal command.** An admin web page would need its own permission checks; a command only someone with server access can run is simpler and safer.
- **Board attachments are library resources.** A file attached to a reply is saved as a `Resource` by the library's upload code, so it gets the same type allow-list, size limit and safe file names, and stays findable in the library. Deleting the reply removes the file; deleting the file from the library keeps the reply.
- **Relative times on the boards.** "3 hours ago" is worked out from UTC timestamps, so it's right for every viewer without converting time zones.
- **Times picked from a dropdown, not the browser's time box.** `<input type="time">` looks different on every computer, and some show 24-hour time with no AM/PM, which made people save 2 AM when they meant 2 PM. A list of 15-minute slots labelled "2:30 PM" reads the same everywhere.
- **Venues from a list, not typed.** A typed box let "LH1" and "Lecture Hall 1" be booked at the same time, because the clash check compares names. Now staff keep a `Venue` list (no two names that differ only in capitals or spaces) and the event form is a dropdown. Events still store the venue's name rather than an id: no new column on existing databases, and an event from before the list keeps its venue when edited. A venue that events use can't be removed.
- **Venue clashes are checked against the whole database.** The rule lives in `calendar/venues.py` and runs in the form, so it applies to every account and to edits as well as new events. Two events overlap when each starts before the other ends, so back-to-back bookings are allowed.
- **`.ics` written by hand.** The iCalendar format is plain text; ORBIT needs only a handful of its rules (escaping, line folding, weekly repeats), so a small module is easier to explain than a library.
- **Staff and admin codes from config.** They default to `staff` and `admin` for demos, but a real deployment sets `STAFF_SIGNUP_CODE` and `ADMIN_SIGNUP_CODE` to secrets, so the codes in a public repository unlock nothing. Staff need a code too, because staff files are stamped Official.
- **Demo data is generated, not copied in.** `flask seed-demo` builds data relative to today, so the demo always looks current, and it refuses to overwrite real data unless told to.
- **A typed code to verify, with the link as a backup.** A 6-digit code works on any device (read the email on your phone, type it on the laptop). Unlike the links, a code is short enough to guess, so it is stored (as a keyed hash in its own `EmailCode` table, never as plain text) with an expiry and a try counter. Its own table, not new `User` columns, because `create_all()` can add a table to an existing database but not a column.
- **Course times are separate from your own classes.** `CourseTime` is when a course meets, set by staff; `ClassSlot` is your timetable. Joining copies the course's times into yours, so you can still remove or move your copy (e.g. a lab section you're not in). When staff add a course time it is copied to everyone in the course; when they remove one, the copies that still match it go too, and ones you changed are left alone.
- **Signed links for reset.** Verify and reset links carry the user's id and a check value, signed with `SECRET_KEY` (itsdangerous). Nothing extra is stored, and a link can't be changed without breaking the signature. Each link is tied to something that changes once it has done its job (the email, the password), which makes it single-use without a "used" column.
- **A local outbox instead of requiring a mail account.** Real SMTP needs credentials that shouldn't be in the repository. Saving emails to files means anyone can clone ORBIT and try sign-up and reset straight away, and the same `send_email()` call sends real email once `MAIL_SERVER` is set.
- **Verify after sign-up, not before.** The account is created and logged in at once, then held on "check your email". That lets you resend the link or fix a mistyped address without starting over.
- **Phones and tablets.** Three layouts from one stylesheet: desktop; tablets up to 1024px, where the calendar takes the full width and its side lists move below; and phones up to 760px, where everything is one column, the admin table turns into cards and a long name in the menu is shortened. On touch screens (`pointer: coarse`) buttons and links are at least 44px tall, and text boxes use 16px text so iPhones don't zoom in when you tap them. On phones the calendar opens as a list, offers a 3-day grid instead of the 7-day week, and shows Month as coloured dots (tap a day to see its events); it swaps layouts when the screen is turned.
- **Own stylesheet instead of a CSS framework.** A "campus catalogue" look (paper, ink, index cards, rubber stamps) that is specific to ORBIT; colours and fonts are variables at the top of `orbit.css`.

## Author

Ahaan Makhija, Plaksha University. Coding Café (FM102) Explorer Track, 2026.
