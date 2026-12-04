"""`flask seed-demo`: fill the database with realistic sample data for a demo.

Dates are worked out from today, so events are always "this week" and posts are
"2 hours ago" whenever the demo runs. Everyone shares one demo password, which
is printed in the terminal and never stored in the code.
"""

import os
import secrets
import uuid
from datetime import date, datetime, time, timedelta, timezone

import click
from flask import current_app

from app.extensions import db
from app.models import Course, CourseTime, Event, Post, Resource, Thread, User, Venue

DEMO_DOMAIN = "orbit-demo.edu"

USERS = [
    # (key, name, role)
    ("riya", "Riya Kapoor", "student"),  # the account to demo with
    ("kabir", "Kabir Singh", "student"),
    ("ananya", "Ananya Iyer", "student"),
    ("meera", "Prof. Meera Rao", "staff"),
    ("arjun", "Dr. Arjun Sethi", "staff"),
    ("admin", "Ada Admin", "admin"),  # sees and manages every account
]

COURSES = [
    # (code, name, students who join)
    ("CS101", "Introduction to Programming", ["riya", "kabir", "ananya"]),
    ("MA102", "Calculus II", ["riya", "ananya"]),
    ("PH103", "Physics: Mechanics", ["riya", "kabir"]),
    ("DT104", "Design Thinking", ["kabir", "ananya"]),
    ("CS201", "Data Structures and Algorithms", ["riya", "kabir"]),
    ("MA201", "Linear Algebra", ["kabir", "ananya"]),
    ("AI210", "Introduction to Machine Learning", ["riya", "ananya"]),
    ("EC105", "Principles of Economics", ["riya", "ananya"]),
    ("BI106", "Biology for Engineers", ["kabir", "ananya"]),
    ("EN107", "Academic Writing", ["riya", "kabir", "ananya"]),
]

# (course, title, type, tags, uploader, file name or URL, days ago)
RESOURCES = [
    ("CS101", "Week 1 lecture: variables and types", "slides", "week 1, basics", "meera", "lecture1.pdf", 40),
    ("CS101", "Loops cheat sheet", "notes", "week 3, loops", "kabir", "loops.pdf", 20),
    ("CS101", "Lab 2 handout", "assignment", "lab, week 2", "meera", "lab2.pdf", 30),
    ("CS101", "2025 midterm with solutions", "past paper", "midterm", "meera",
     "https://drive.google.com/drive/folders/orbit-demo-cs101-midterm", 12),
    ("CS101", "Python Tutor: see your code run", "other", "tools, debugging", "ananya",
     "https://pythontutor.com/", 8),
    ("CS101", "Recursion explained (video)", "other", "week 6, recursion", "riya",
     "https://www.youtube.com/watch?v=orbit-demo", 3),
    ("MA102", "Integration by parts: worked examples", "notes", "week 4, integration", "arjun", "integration.pdf", 18),
    ("MA102", "Problem set 3", "assignment", "week 5", "arjun",
     "https://docs.google.com/document/d/orbit-demo-ps3", 6),
    ("MA102", "Series convergence summary", "notes", "series, midterm", "ananya", "series.pdf", 2),
    ("PH103", "Newton's laws slides", "slides", "week 2, forces", "arjun",
     "https://onedrive.live.com/orbit-demo-newton", 25),
    ("PH103", "Lab report template", "other", "lab", "kabir", "lab_template.pdf", 9),
    ("CS201", "Big-O cheat sheet", "notes", "complexity, midterm", "meera", "big_o.pdf", 15),
    ("CS201", "VisuAlgo: watch algorithms run", "other", "sorting, graphs, tools", "kabir",
     "https://visualgo.net/en", 7),
    ("MA201", "Essence of linear algebra (video series)", "other", "vectors, matrices", "ananya",
     "https://www.youtube.com/playlist?list=PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab", 11),
    ("AI210", "Week 1 slides: what is machine learning?", "slides", "week 1, intro", "arjun", "ml_week1.pdf", 21),
    ("EC105", "Supply and demand: summary notes", "notes", "week 2, markets", "riya", "supply_demand.pdf", 4),
    ("BI106", "Cell biology lecture slides", "slides", "week 3, cells", "arjun", "cell_biology.pdf", 13),
    ("EN107", "Essay marking rubric", "assignment", "essay, rubric", "meera", "essay_rubric.pdf", 16),
]

# (course code or None for campus-wide, title, day offset from today (negative = past), start hour,
#  hours long, venue, description, added by)
EVENTS = [
    (None, "Hackathon kickoff", 1, 17, 2, "Main auditorium",
     "Form teams of up to four.\nPizza from 6:30 PM.", "meera"),
    (None, "Guest talk: building for India's next billion users", 3, 15, 1, "Lecture hall 2",
     "Open to all years. Questions at the end.", "arjun"),
    (None, "Career fair", 9, 10, 6, "Sports complex", "Bring printed CVs.", "meera"),
    (None, "Founders' Day", 14, 9, 8, "Campus lawn", "", "arjun"),
    ("CS101", "Lab 3 due", 2, 23, 1, "", "Submit on the course portal before midnight.", "meera"),
    ("CS101", "Midterm review session", 5, 11, 2, "Room 204", "Bring your questions on loops and functions.", "meera"),
    ("CS101", "Midterm exam", 8, 10, 2, "Lecture hall 1", "Closed book. One A4 sheet of notes allowed.", "meera"),
    ("CS101", "Study group: recursion", 4, 18, 2, "Library room 3", "Bring your laptop.", "riya"),
    ("MA102", "Quiz 2", 3, 9, 1, "Room 112", "Covers integration by parts.", "arjun"),
    ("MA102", "Problem set 4 due", 6, 23, 1, "", "", "arjun"),
    ("MA102", "Office hours", 1, 14, 1, "Faculty block 210", "Drop in with questions.", "arjun"),
    ("PH103", "Lab 3 report due", 4, 17, 1, "", "Use the lab report template in the library.", "arjun"),
    ("PH103", "Midterm exam", 10, 14, 2, "Lecture hall 1", "", "arjun"),
    ("DT104", "Prototype showcase", 7, 15, 2, "Design studio", "Each team gets five minutes.", "meera"),
    ("DT104", "Field visit: local makerspace", 12, 9, 4, "Main gate", "Meet at the main gate.", "meera"),
    ("CS201", "Assignment 2 due: linked lists", 5, 23, 1, "", "Submit on the course portal.", "meera"),
    ("CS201", "Midterm exam", 11, 10, 2, "Lecture hall 2", "Covers sorting, stacks, queues and trees.", "meera"),
    ("MA201", "Problem set 2 due", 3, 23, 1, "", "", "arjun"),
    ("MA201", "Office hours", 2, 16, 1, "Faculty block 220", "Eigenvalues questions welcome.", "arjun"),
    ("AI210", "Mini-competition opens", 1, 9, 1, "Lab 5", "Teams of two. Leaderboard on the course page.", "arjun"),
    ("AI210", "Project proposal due", 8, 23, 1, "", "One page: problem, data, how you'll measure success.", "arjun"),
    ("EC105", "Quiz 1", 2, 16, 1, "Room 108", "Supply, demand and elasticity.", "arjun"),
    ("EC105", "Essay draft due", 9, 23, 1, "", "", "arjun"),
    ("BI106", "Lab practical", 4, 9, 2, "Biology lab", "Wear closed shoes and a lab coat.", "arjun"),
    ("EN107", "Peer review workshop", 6, 12, 1, "Room 15", "Bring two printed copies of your draft.", "meera"),
    # Already happened (negative days), so past weeks aren't empty and the
    # "Whole calendar" download has more in it than "Upcoming only".
    (None, "Campus clean-up drive", -2, 8, 2, "Main gate", "Gloves and bags provided.", "arjun"),
    (None, "Open mic night", -6, 19, 2, "Amphitheatre", "Music, poetry and stand-up.", "meera"),
    ("CS101", "Quiz 1", -9, 10, 1, "Lecture hall 1", "Variables, types and if statements.", "meera"),
    ("CS101", "Lab 2 due", -5, 23, 1, "", "Submit on the course portal before midnight.", "meera"),
    ("CS201", "Quiz 1: complexity", -8, 11, 1, "Lecture hall 2", "Big-O of loops and simple recursion.", "meera"),
    ("MA102", "Problem set 3 due", -1, 23, 1, "", "", "arjun"),
    ("PH103", "Lab 2 report due", -3, 17, 1, "", "", "arjun"),
    ("AI210", "Python and NumPy refresher", -4, 19, 2, "Lab 5", "Optional. Bring a laptop.", "arjun"),
    ("EN107", "Essay 1 due", -7, 23, 1, "", "500 words on a topic of your choice.", "meera"),
]

# The daily blocks every course is fitted into: four 90-minute lecture blocks,
# plus two 1-hour blocks for tutorials and labs (lunch is 1:30-2:30 PM).
L1, L2, L3, L4 = [(time(9), time(10, 30)), (time(10, 45), time(12, 15)),
                  (time(14, 30), time(16)), (time(16, 15), time(17, 45))]
T1, T2 = [(time(12, 30), time(13, 30)), (time(18), time(19))]
MON, TUE, WED, THU, FRI = range(5)

# When each course meets: code -> [(weekday, start, end, room)].
# Every course has two lectures and one tutorial or lab a week. Every pair of
# courses shares at least one student, so no two courses ever use the same block,
# which means no student's classes overlap. Every student who joined a course
# gets all of its times on their own timetable, so classmates share them.
COURSE_TIMES = {
    "CS101": [(MON, *L1, "204"), (WED, *L3, "204"), (TUE, *T2, "Lab 2")],
    "MA102": [(MON, *L2, "112"), (THU, *L1, "112"), (WED, *T1, "112")],
    "PH103": [(TUE, *L3, "118"), (FRI, *L1, "118"), (FRI, *T2, "Lab 3")],
    "DT104": [(MON, *L4, "Design studio"), (THU, *L3, "Design studio"), (THU, *T2, "Design studio")],
    "CS201": [(TUE, *L2, "301"), (THU, *L2, "301"), (MON, *T2, "301")],
    "MA201": [(TUE, *L1, "220"), (FRI, *L2, "220"), (WED, *T2, "220")],
    "AI210": [(MON, *L3, "Lab 5"), (WED, *L2, "Lab 5"), (THU, *T1, "Lab 5")],
    "EC105": [(WED, *L1, "108"), (FRI, *L3, "108"), (TUE, *T1, "108")],
    "BI106": [(TUE, *L4, "125"), (THU, *L4, "125"), (FRI, *T1, "Biology lab")],
    "EN107": [(WED, *L4, "15"), (FRI, *L4, "15"), (MON, *T1, "15")],
}

# The venue list on the event form: every place the demo events use, plus a few
# free ones so there's something to pick when adding a new event.
VENUES = sorted({e[5] for e in EVENTS if e[5]} | {"Seminar room A", "Seminar room B", "Library room 1"})

# (course, title, body, author, hours ago, replies: [(body, author, hours ago, attached file or None)])
THREADS = [
    ("CS101", "Lab 2, question 3: why does my loop never end?",
     "My while loop keeps running forever.\nI think the counter never changes, but I'm not sure where.", "kabir", 30,
     [("You never update i inside the loop. Add i += 1 as the last line of the loop body.", "ananya", 28, None),
      ("Ananya is right. Here's a worked version with comments.", "meera", 20, "lab2_solution.pdf"),
      ("That fixed it, thank you!", "kabir", 19, None)]),
    ("CS101", "Is the midterm open book?", "Can we bring printed notes?", "riya", 5,
     [("One A4 sheet of handwritten notes, both sides.", "meera", 2, None)]),
    ("MA102", "Study group for integration?",
     "Anyone free on Thursday evening in the library to go through problem set 3?", "ananya", 50, []),
    ("PH103", "Lab 3 rescheduled?", "Is lab 3 still on Wednesday?", "riya", 1, []),
    ("CS201", "Are trees on the midterm?", "Do we need to know balanced trees, or only binary search trees?",
     "riya", 8, [("Binary search trees only. Balanced trees come after the midterm.", "meera", 6, None)]),
]


def demo_pdf(title):
    """A tiny one-page PDF showing title, so demo downloads open a real file.

    A PDF is a list of numbered objects plus a table (xref) giving each object's
    byte offset, which is why the offsets are counted while building it.
    """
    safe = title.replace("\\", "").replace("(", "").replace(")", "")
    stream = f"BT /F1 20 Tf 72 720 Td ({safe}) Tj 0 -30 Td /F1 12 Tf (ORBIT demo file) Tj ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    return out


def save_demo_file(title):
    """Write a demo PDF into the uploads folder under a random name, like a real upload."""
    folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.pdf"
    with open(os.path.join(folder, stored_name), "wb") as f:
        f.write(demo_pdf(title))
    return stored_name


def make_resource(course, title, rtype, tags, uploader, source, created_at):
    resource = Resource(title=title, type=rtype, tags=tags, course=course, uploader=uploader,
                        is_official=uploader.is_staff, created_at=created_at)
    if source.startswith("http"):
        resource.kind, resource.url = "link", source
    else:
        resource.kind, resource.file_path = "file", save_demo_file(title)
    return resource


def seed(password):
    """Add all the demo data. Returns the users by key."""
    now = datetime.now(timezone.utc)
    users = {}
    for key, name, role in USERS:
        users[key] = User(name=name, email=f"{key}@{DEMO_DOMAIN}", role=role)
        users[key].set_password(password)
        users[key].mark_verified()  # demo accounts skip the email step
    db.session.add_all(users.values())

    courses = {}
    for code, name, members in COURSES:
        courses[code] = Course(code=code, name=name, term="Fall 2026",
                               students=[users[m] for m in members])
    db.session.add_all(courses.values())

    for code, title, rtype, tags, who, source, days in RESOURCES:
        db.session.add(make_resource(courses[code], title, rtype, tags, users[who], source,
                                     now - timedelta(days=days)))

    db.session.add_all(Venue(name=name) for name in VENUES)

    # Events are local wall-clock times, like the ones staff type into the form.
    today = date.today()
    for code, title, day, hour, length, location, description, who in EVENTS:
        start = datetime.combine(today + timedelta(days=day), time(hour))
        db.session.add(Event(title=title, start_at=start, end_at=start + timedelta(hours=length),
                             location=location, description=description, creator=users[who],
                             course=courses[code] if code else None))

    # Each course's timetable, copied into its members' own timetables,
    # the same as joining the course does.
    for code, _name, members in COURSES:
        for weekday, start, end, room in COURSE_TIMES[code]:
            course_time = CourseTime(course=courses[code], weekday=weekday,
                                     start_time=start, end_time=end, room=room)
            db.session.add(course_time)
            db.session.add_all(course_time.as_class_slot(users[who]) for who in members)

    for code, title, body, who, hours, replies in THREADS:
        thread = Thread(title=title, body=body, course=courses[code], author=users[who],
                        created_at=now - timedelta(hours=hours))
        for reply_body, reply_who, reply_hours, attached in replies:
            post = Post(body=reply_body, thread=thread, author=users[reply_who],
                        created_at=now - timedelta(hours=reply_hours))
            if attached:
                # Same shape as a real board attachment: a library resource tagged "board".
                post.attachment = make_resource(courses[code], attached.removesuffix(".pdf"), "other",
                                                "board", users[reply_who], attached, post.created_at)
            thread.posts.append(post)
        db.session.add(thread)

    db.session.commit()
    return users


@click.command("seed-demo")
@click.option("--reset", is_flag=True, help="Delete ALL existing data first.")
@click.option("--password", help="Password for every demo account (default: a random one).")
def seed_demo_command(reset, password):
    """Fill the database with demo courses, files, events, classes and threads."""
    if reset:
        click.confirm("This deletes every account, course and post in the database. Continue?", abort=True)
        db.drop_all()
        db.create_all()
    elif db.session.scalar(db.select(User).limit(1)):
        raise click.ClickException("The database already has data. Run with --reset to replace it.")

    password = password or secrets.token_urlsafe(9)
    if len(password) < 8:
        raise click.ClickException("The password must be at least 8 characters.")

    users = seed(password)
    click.echo("Demo data added. Log in with any of these accounts:")
    for key, user in users.items():
        click.echo(f"  {user.email:<28} {user.role}")
    click.echo(f"Password for all of them: {password}")


def register(app):
    app.cli.add_command(seed_demo_command)
