# Reflection: ORBIT

Ahaan Makhija · Coding Café (FM102) Explorer Track, 2026

My course material was spread everywhere: slides on one site, past papers in WhatsApp groups, deadlines mentioned once in class, and the timetable in a PDF. ORBIT puts all of it in one Flask app. Below is how each part of it went, in the order I built them.

## 1. Planning and setup (weeks 1–2)

I wrote the proposal, set up the repo and sketched the database before writing any features. I used an app factory (`create_app`) with one Blueprint per feature (auth, resources, calendar, forum, admin), so each part could be built and tested on its own. That turned out to be the most useful decision of the project. Because every test can build a fresh app with an in-memory database, testing never got in the way.

## 2. Accounts

I started with Flask-Login and hashed passwords, plus student and staff roles. Later, letting other people use it meant I needed more: email verification, password reset, a lockout after 5 wrong passwords, and an admin role. Adding verification taught me something about the database. `create_all()` can add a new table but can't add a column to an existing one, so the 6-digit codes got their own `EmailCode` table instead of new columns on `User`. I store the codes as a keyed hash, never as the code itself.

## 3. Courses and the resource library (weeks 3–4)

My plan was to connect to the Google Drive API. Setting up Google sign-in could have taken weeks, so I let people save Drive links instead, and moved the full Drive integration to stretch goals. Uploads were the part I worried about most. Files are saved under random names, only six types are allowed, and they're always downloaded instead of opened. A bug here taught me the biggest lesson of the project. A file named just ".pdf" passed the form and then crashed the save, because the form and Python's `os.path.splitext` disagreed about its extension. Since then I keep each rule in one place.

## 4. Calendar (week 5, midpoint)

The calendar uses FullCalendar, fed by JSON routes, and was working by the midpoint checkpoint. Weekly classes are stored once and repeated by FullCalendar, not stored as a row per week. User testing changed this part the most:

- People saved events at 2 AM when they meant 2 PM, because the browser's time box showed 24-hour time on some laptops. I replaced it with an AM/PM dropdown.
- "LH1" and "Lecture Hall 1" could be booked at the same time, because the clash check compared names. Staff now keep a list of venues.
- People wanted it in Google Calendar, so I wrote an `.ics` export by hand.

## 5. Boards (week 6, feature freeze)

Each course got a discussion board, finished by the freeze. Attachments on replies reuse the library's upload code, so they get the same safety rules and also show up in the library.

## 6. Testing and polish (weeks 7–10)

I spent these weeks on tests, error pages, demo data (`flask seed-demo`), security headers and phone layouts. I ended with 482 tests at 99% coverage. That's more test code than app code, and it's why I could rework the time pickers and venues late in the project without being scared of breaking things. My buffer week went on the changes from user testing. I think that was the right call, even though it cost me the Drive integration.

## What I'd do differently

I'd set up database migrations (Flask-Migrate) on day one, so changing a model doesn't mean resetting the database. And I'd get real people using it much earlier, because most of my best changes came from watching them.

## What's next

Hosting it on a real server with PostgreSQL, email reminders before deadlines, and trying it with one real class for a full semester.
