# Reflection: ORBIT

Ahaan Makhija · Coding Café (FM102) Explorer Track, 2026

## What I set out to build

My course stuff was all over the place. Slides were on one site, past papers sat in WhatsApp groups, deadlines got mentioned once in class, and my timetable was a PDF. I wanted one place for all of it, so I built ORBIT: a Flask app with a resource library, a calendar that merges campus events, course events and your own classes, a discussion board for each course, and accounts with student, staff and admin roles.

## How it went against my plan

The first few weeks went roughly to plan. I had the models, accounts and uploads working by the first prototype, and the calendar was done by the midpoint checkpoint. Boards were finished by the feature freeze, and weeks 7 and 8 went on testing, error pages and demo data.

The biggest change came from letting people actually use it. Most of my last weeks went into things I hadn't planned at all:

- People saved events at 2 AM when they meant 2 PM, because the browser's time box showed 24-hour time on some laptops. I replaced it with an AM/PM dropdown.
- "LH1" and "Lecture Hall 1" could be booked at the same time, because my clash check compared names. Staff now keep a list of venues and the form uses a dropdown.
- People asked to put ORBIT's calendar into Google Calendar, so I wrote the .ics export.
- Running it for other people meant I needed real email verification, password reset and an admin role.

I used up my buffer week on these. I think that was the right call, even though it meant the Google Drive integration from my stretch goals never happened. Saving Drive links covers most of what I wanted from it.

## What I learned

**Keep each rule in one place.** A file named just ".pdf" got past my upload form and then crashed the save. The form's check and Python's `os.path.splitext` disagreed about whether it had an extension. Once I'd fixed it, I kept seeing the same pattern elsewhere. That's why permissions, file saving and the venue clash rule each live in one file now.

**The database should protect itself too.** I added CHECK constraints so an event can't end before it starts, and a resource can't be a file and a link at the same time. The forms already check these things, but the constraints catch it if I ever get a form wrong.

**Tests make changes less scary.** I ended with 482 tests at 99% coverage, which is more test code than app code. When user testing meant rewriting the time pickers and venues late in the project, I could change things and know straight away whether I'd broken something. The app factory (`create_app`) is what made this practical, because every test gets its own app with an in-memory database.

**Security is lots of small decisions.** Hashing passwords was the obvious part. The less obvious parts were storing email codes as a keyed hash, locking accounts after 5 wrong passwords, saving uploads under random names, and making the login cookie stop working when you change your password. None of these is hard alone, but each one is easy to forget.

## What I'd do differently

I'd plan the database more carefully at the start. Because `create_all()` can't add columns to an existing table, some later features needed a new table or a database reset. Next time I'd set up migrations (Flask-Migrate) from day one. I'd also get real users trying it earlier, since that's where most of my best changes came from.

## What's next

I'd host it on a real server with PostgreSQL, add email reminders before deadlines, and see whether one actual class would use it for a full semester.
