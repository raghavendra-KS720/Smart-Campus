from datetime import date, datetime, timedelta
import random
import sqlite3

import app


DEPARTMENTS = ["BCA", "BBA", "B.Com"]
SEMESTERS = [2, 4, 6]
PASSWORD = "student123"
DB_PATH = "database.db"

NAME_POOL = [
    "Raghavendra", "Rachana", "Naveen", "Diganth", "Raghu", "Aishwarya",
    "Karthik", "Meghana", "Sanjana", "Rahul", "Pooja", "Ananya",
    "Vikram", "Sahana", "Chirag", "Deepika", "Bhuvan", "Harshitha",
    "Manjunath", "Likitha", "Pranav", "Sneha", "Vinay", "Varsha",
    "Kiran", "Divya", "Arjun", "Nandini", "Suhas", "Pavithra",
    "Akshay", "Keerthana", "Darshan", "Rithika", "Srinivas", "Shreya",
    "Yashwanth", "Namratha", "Mohan", "Tanvi", "Pratham", "Spoorthi",
    "Abhishek", "Ramya", "Nikhil", "Apoorva", "Vishal", "Kavya",
    "Chethan", "Rakshitha", "Sagar", "Bhavana", "Tejas", "Sushma",
    "Adithya", "Madhuri", "Pradeep", "Vaishnavi", "Gagan", "Sindhu",
]

FACULTY = [
    ("Mallikarjuna B", "BCA", "mallikarjuna", "faculty123", "Programming and Machine Learning"),
    ("Sulakshana NR", "BCA", "sulakshana", "faculty123", "Web and Mobile Development"),
    ("Deepika KR", "BCA", "deepika.kr", "faculty123", "Computer Fundamentals"),
    ("Vasudeva Rao M", "BCA", "vasudeva", "faculty123", "Systems and Security"),
    ("Asha N", "BBA", "asha.bba", "faculty123", "Management and Marketing"),
    ("Ramesh K", "BBA", "ramesh.bba", "faculty123", "Analytics and Operations"),
    ("Kavitha S", "BBA", "kavitha.bba", "faculty123", "Accounting and Finance"),
    ("Priya M", "B.Com", "priya.bcom", "faculty123", "Accounting Practice"),
    ("Suresh P", "B.Com", "suresh.bcom", "faculty123", "Taxation and Finance"),
    ("Anitha R", "B.Com", "anitha.bcom", "faculty123", "Commerce Law"),
]

FACULTY_BY_SUBJECT = {
    "Programming in C": "mallikarjuna",
    "Programming in C Lab": "mallikarjuna",
    "Data Structures": "mallikarjuna",
    "Data Structures Lab": "mallikarjuna",
    "Database Management System": "mallikarjuna",
    "Computer Organization": "deepika.kr",
    "Web Technologies": "sulakshana",
    "BCA Coding Practice": "deepika.kr",
    "Programming Mini Project": "mallikarjuna",
    "Java Programming": "sulakshana",
    "Java Programming Lab": "sulakshana",
    "Operating System": "vasudeva",
    "Computer Networks": "vasudeva",
    "Software Engineering": "vasudeva",
    "Python Programming": "sulakshana",
    "Python Programming Lab": "sulakshana",
    "BCA Technical Seminar": "deepika.kr",
    "Web Application Project": "sulakshana",
    "Machine Learning": "mallikarjuna",
    "Machine Learning Lab": "mallikarjuna",
    "Cloud Computing": "mallikarjuna",
    "Cyber Security": "vasudeva",
    "Mobile Application Development": "sulakshana",
    "Mobile Application Development Lab": "sulakshana",
    "Software Testing": "vasudeva",
    "Major Project": "mallikarjuna",
    "Career Skill Development": "deepika.kr",
    "Principles of Management": "asha.bba",
    "Business Mathematics": "ramesh.bba",
    "Managerial Economics": "kavitha.bba",
    "Business Communication": "kavitha.bba",
    "Financial Accounting Basics": "kavitha.bba",
    "Management Practice Lab": "ramesh.bba",
    "Business Skill Workshop": "asha.bba",
    "Business Case Study Project": "asha.bba",
    "Marketing Management": "asha.bba",
    "Human Resource Management": "asha.bba",
    "Corporate Finance": "kavitha.bba",
    "Operations Management": "ramesh.bba",
    "Business Analytics": "ramesh.bba",
    "Business Analytics Lab": "ramesh.bba",
    "Entrepreneurship Development": "asha.bba",
    "Management Research Project": "ramesh.bba",
    "Strategic Management": "asha.bba",
    "International Business": "asha.bba",
    "Digital Marketing": "asha.bba",
    "Digital Marketing Lab": "asha.bba",
    "Investment Analysis": "kavitha.bba",
    "Retail Management": "ramesh.bba",
    "Business Policy Seminar": "asha.bba",
    "BBA Capstone Project": "ramesh.bba",
    "Financial Accounting I": "priya.bcom",
    "Accounting Practice Lab": "priya.bcom",
    "Commerce Economics": "anitha.bcom",
    "Commercial Arithmetic": "suresh.bcom",
    "Banking Operations": "suresh.bcom",
    "Business Law": "anitha.bcom",
    "Commerce Skill Activity": "anitha.bcom",
    "Commerce Mini Project": "priya.bcom",
    "Corporate Accounting": "priya.bcom",
    "Cost Accounting": "priya.bcom",
    "Income Tax Law and Practice": "suresh.bcom",
    "Auditing Standards": "anitha.bcom",
    "Company Law": "anitha.bcom",
    "Taxation Practice Lab": "suresh.bcom",
    "Accounting Software Lab": "priya.bcom",
    "Commerce Research Project": "priya.bcom",
    "Advanced Corporate Accounting": "priya.bcom",
    "GST and Customs": "suresh.bcom",
    "Commerce Financial Management": "suresh.bcom",
    "Management Accounting": "priya.bcom",
    "E-Commerce": "anitha.bcom",
    "GST Practice Lab": "suresh.bcom",
    "Portfolio Management": "suresh.bcom",
    "Commerce Capstone Project": "priya.bcom",
}

IMAGE_TIMETABLE_PATTERN = {
    "Monday": {
        "p1": "ML-LAB", "p2": "SDA", "p3": "ML-LAB", "p4": "ML-LAB",
        "p5": "MAD", "p6": "PROJECT", "p7": "PROJECT",
    },
    "Tuesday": {
        "p1": "ML", "p2": "SDA", "p3": "ECD", "p4": "ST",
        "p5": "MAD-LAB", "p6": "MAD-LAB", "p7": "MAD-LAB",
    },
    "Wednesday": {
        "p1": "MAD", "p2": "SDA", "p3": "ML", "p4": "ST",
        "p5": "ECD", "p6": "PROJECT", "p7": "PROJECT",
    },
    "Thursday": {
        "p1": "ECD", "p2": "SDA", "p3": "MAD", "p4": "ST",
        "p5": "ML", "p6": "PROJECT", "p7": "PROJECT",
    },
    "Friday": {
        "p1": "ST", "p2": "SDA", "p3": "ECD", "p4": "MAD",
        "p5": "ML", "p6": "PROJECT", "p7": "Library",
    },
    "Saturday": {
        "p1": "PROJECT", "p2": "SDA", "p3": "PROJECT", "p4": "PROJECT",
        "p5": "PROJECT", "p6": "Mentoring", "p7": "Sports",
    },
}

SUBJECTS = {
    "BCA": {
        2: {
            "ML": "Programming in C",
            "ML-LAB": "Programming in C Lab",
            "MAD": "Data Structures",
            "MAD-LAB": "Data Structures Lab",
            "ECD": "Database Management System",
            "ST": "Computer Organization",
            "SDA": "BCA Coding Practice",
            "PROJECT": "Programming Mini Project",
            "Library": "Library",
            "Mentoring": "Mentoring",
            "Sports": "Sports",
        },
        4: {
            "ML": "Java Programming",
            "ML-LAB": "Java Programming Lab",
            "MAD": "Python Programming",
            "MAD-LAB": "Python Programming Lab",
            "ECD": "Operating System",
            "ST": "Computer Networks",
            "SDA": "Software Engineering",
            "PROJECT": "Web Application Project",
            "Library": "Library",
            "Mentoring": "Mentoring",
            "Sports": "Sports",
        },
        6: {
            "ML": "Machine Learning",
            "ML-LAB": "Machine Learning Lab",
            "MAD": "Mobile Application Development",
            "MAD-LAB": "Mobile Application Development Lab",
            "ECD": "Cloud Computing",
            "ST": "Cyber Security",
            "SDA": "Career Skill Development",
            "PROJECT": "Major Project",
            "Library": "Library",
            "Mentoring": "Mentoring",
            "Sports": "Sports",
        },
    },
    "BBA": {
        2: {
            "ML": "Principles of Management",
            "ML-LAB": "Management Practice Lab",
            "MAD": "Business Mathematics",
            "MAD-LAB": "Financial Accounting Basics",
            "ECD": "Managerial Economics",
            "ST": "Business Communication",
            "SDA": "Business Skill Workshop",
            "PROJECT": "Business Case Study Project",
            "Library": "Library",
            "Mentoring": "Mentoring",
            "Sports": "Sports",
        },
        4: {
            "ML": "Marketing Management",
            "ML-LAB": "Business Analytics Lab",
            "MAD": "Business Analytics",
            "MAD-LAB": "Operations Management",
            "ECD": "Entrepreneurship Development",
            "ST": "Corporate Finance",
            "SDA": "Human Resource Management",
            "PROJECT": "Management Research Project",
            "Library": "Library",
            "Mentoring": "Mentoring",
            "Sports": "Sports",
        },
        6: {
            "ML": "Strategic Management",
            "ML-LAB": "Digital Marketing Lab",
            "MAD": "International Business",
            "MAD-LAB": "Retail Management",
            "ECD": "Digital Marketing",
            "ST": "Investment Analysis",
            "SDA": "Business Policy Seminar",
            "PROJECT": "BBA Capstone Project",
            "Library": "Library",
            "Mentoring": "Mentoring",
            "Sports": "Sports",
        },
    },
    "B.Com": {
        2: {
            "ML": "Financial Accounting I",
            "ML-LAB": "Accounting Practice Lab",
            "MAD": "Commercial Arithmetic",
            "MAD-LAB": "Banking Operations",
            "ECD": "Commerce Economics",
            "ST": "Business Law",
            "SDA": "Commerce Skill Activity",
            "PROJECT": "Commerce Mini Project",
            "Library": "Library",
            "Mentoring": "Mentoring",
            "Sports": "Sports",
        },
        4: {
            "ML": "Corporate Accounting",
            "ML-LAB": "Accounting Software Lab",
            "MAD": "Cost Accounting",
            "MAD-LAB": "Taxation Practice Lab",
            "ECD": "Auditing Standards",
            "ST": "Company Law",
            "SDA": "Income Tax Law and Practice",
            "PROJECT": "Commerce Research Project",
            "Library": "Library",
            "Mentoring": "Mentoring",
            "Sports": "Sports",
        },
        6: {
            "ML": "Advanced Corporate Accounting",
            "ML-LAB": "GST Practice Lab",
            "MAD": "GST and Customs",
            "MAD-LAB": "Portfolio Management",
            "ECD": "E-Commerce",
            "ST": "Commerce Financial Management",
            "SDA": "Management Accounting",
            "PROJECT": "Commerce Capstone Project",
            "Library": "Library",
            "Mentoring": "Mentoring",
            "Sports": "Sports",
        },
    },
}

NOTE_FILES = {
    "Machine Learning": "sample_machine_learning_notes.txt",
    "Machine Learning Lab": "sample_machine_learning_notes.txt",
    "Mobile Application Development": "sample_mobile_app_notes.txt",
    "Mobile Application Development Lab": "sample_mobile_app_notes.txt",
    "Electronic Content Design": "sample_e_content_notes.txt",
    "Marketing Management": "sample_business_notes.txt",
    "Business Analytics": "sample_business_notes.txt",
    "Financial Accounting": "sample_business_notes.txt",
    "Entrepreneurship": "sample_business_notes.txt",
    "Corporate Accounting": "sample_accounting_notes.txt",
    "Accounting Lab": "sample_accounting_notes.txt",
    "Taxation": "sample_accounting_notes.txt",
    "Auditing": "sample_accounting_notes.txt",
    "Business Law": "sample_accounting_notes.txt",
    "Project Work": "sample_project_guidelines.txt",
}


def execute_one(cursor, query, params=()):
    cursor.execute(query, params)
    row = cursor.fetchone()
    return row[0] if row else None


def ensure_department(cursor, name):
    cursor.execute("INSERT OR IGNORE INTO departments(name) VALUES (?)", (name,))
    return execute_one(cursor, "SELECT id FROM departments WHERE name=?", (name,))


def ensure_class(cursor, name):
    cursor.execute("INSERT OR IGNORE INTO classes(name) VALUES (?)", (name,))
    return execute_one(cursor, "SELECT id FROM classes WHERE name=?", (name,))


def ensure_faculty(cursor, name, department, username, password, primary_subject):
    cursor.execute("""
        INSERT OR IGNORE INTO faculty_accounts(name, department, username, password, primary_subject, email, phone)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        name, department, username, password, primary_subject,
        f"{username}@smartcampus.edu", f"98{abs(hash(username)) % 100000000:08d}",
    ))
    cursor.execute("""
        UPDATE faculty_accounts
        SET name=?, department=?, primary_subject=?
        WHERE username=?
    """, (name, department, primary_subject, username))
    return execute_one(cursor, "SELECT id FROM faculty_accounts WHERE username=?", (username,))


def ensure_assignment(cursor, faculty_id, class_id, subject_name):
    if subject_name in {"Library", "Mentoring", "Sports"}:
        return
    cursor.execute("""
        SELECT id FROM faculty_class_subjects
        WHERE faculty_id=? AND class_id=? AND lower(trim(subject_name))=lower(trim(?))
    """, (faculty_id, class_id, subject_name))
    if cursor.fetchone():
        return
    cursor.execute("""
        INSERT INTO faculty_class_subjects(faculty_id, class_id, subject_name)
        VALUES (?, ?, ?)
    """, (faculty_id, class_id, subject_name))


def ensure_student(cursor, class_id, department, semester, index, name):
    sem_number = f"{department.replace('.', '').upper()}-{semester}-S{index:03d}"
    cursor.execute("SELECT id FROM students WHERE sem_number=?", (sem_number,))
    existing = cursor.fetchone()
    if existing:
        cursor.execute("""
            UPDATE students
            SET name=?, department=?, fees_paid=?, class_id=?, password=?, email=?, phone=?
            WHERE id=?
        """, (
            name, department, 1 if index % 5 else 0, class_id, PASSWORD,
            f"{sem_number.lower()}@student.smartcampus.edu",
            f"97{(semester * 1000000 + index * 13791) % 100000000:08d}",
            existing[0],
        ))
        return existing[0]
    cursor.execute("""
        INSERT INTO students(name, sem_number, department, attendance, fees_paid, class_id, password, email, phone)
        VALUES (?, ?, ?, 0, ?, ?, ?, ?, ?)
    """, (
        name, sem_number, department, 1 if index % 5 else 0, class_id, PASSWORD,
        f"{sem_number.lower()}@student.smartcampus.edu",
        f"97{(semester * 1000000 + index * 13791) % 100000000:08d}",
    ))
    return cursor.lastrowid


def class_subject(department, semester, code):
    return SUBJECTS[department][semester][code]


def faculty_for_subject(faculty_ids_by_username, subject_name):
    username = FACULTY_BY_SUBJECT.get(subject_name)
    if username:
        return faculty_ids_by_username.get(username)
    return None


def seed_timetable(cursor, class_id, department, semester, faculty_ids_by_username):
    cursor.execute("DELETE FROM timetable WHERE class_id=?", (class_id,))
    cursor.execute("DELETE FROM faculty_class_subjects WHERE class_id=?", (class_id,))
    cursor.execute("""
        INSERT INTO timetable_profiles(class_id, program_name, semester_name, batch_name, effective_from, section_name)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(class_id)
        DO UPDATE SET
            program_name=excluded.program_name,
            semester_name=excluded.semester_name,
            batch_name=excluded.batch_name,
            effective_from=excluded.effective_from,
            section_name=excluded.section_name
    """, (class_id, department, f"{semester} Semester", "Batch 2023 - 26", "2026-02-09", f"{department} Sem {semester}"))

    for day_name, slot_subjects in IMAGE_TIMETABLE_PATTERN.items():
        for slot in app.TIMETABLE_SLOTS:
            if slot["kind"] != "class":
                continue
            code = slot_subjects.get(slot["key"])
            if not code:
                continue
            subject_name = class_subject(department, semester, code)
            faculty_id = faculty_for_subject(faculty_ids_by_username, subject_name)
            cursor.execute("""
                INSERT INTO timetable(class_id, faculty_id, subject_name, day_name, start_time, end_time)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (class_id, faculty_id, subject_name, day_name, slot["start"], slot["end"]))


def ensure_note(cursor, title, content, file_name, subject_name, class_id, resource_type="Notes"):
    cursor.execute("""
        SELECT id FROM notes
        WHERE title=? AND COALESCE(class_id, 0)=COALESCE(?, 0)
    """, (title, class_id))
    if cursor.fetchone():
        return
    cursor.execute("""
        INSERT INTO notes(title, content, file_name, subject_name, class_id, resource_type)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (title, content, file_name, subject_name, class_id, resource_type))


def ensure_test(cursor, class_id, class_name, subject_name, test_type, test_date, start_time, end_time):
    title = f"Sample {subject_name} {test_type} - {class_name}"
    cursor.execute("""
        SELECT id FROM tests
        WHERE title=? AND class_id=?
    """, (title, class_id))
    row = cursor.fetchone()
    start_at, end_at, duration_minutes = app.get_test_window(test_date, start_time, None, end_time)
    duration = f"{duration_minutes} minutes"
    if row:
        test_id = row[0]
        cursor.execute("""
            UPDATE tests
            SET subject_name=?, test_date=?, test_time=?, end_time=?, duration=?, test_type=?, is_published=1
            WHERE id=?
        """, (subject_name, test_date, start_at.strftime("%H:%M"), end_at.strftime("%H:%M"), duration, test_type, test_id))
    else:
        cursor.execute("""
            INSERT INTO tests(title, subject_name, class_id, test_date, test_time, end_time, duration, test_type, is_published)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
        """, (title, subject_name, class_id, test_date, start_at.strftime("%H:%M"), end_at.strftime("%H:%M"), duration, test_type))
        test_id = cursor.lastrowid

    cursor.execute("DELETE FROM test_questions WHERE test_id=?", (test_id,))
    if test_type == "Quiz":
        questions = [
            ("Which activity is most important before starting a model?", "Clean the data", "Clean the data", "Ignore missing values", "Skip testing", "Remove all labels"),
            ("What does a test set measure?", "Unseen performance", "Class timing", "Attendance", "Fees", "Library hours"),
            ("Which chart helps compare categories?", "Bar chart", "Bar chart", "Clock", "Memo", "Password"),
        ]
    else:
        questions = [
            (f"Explain one real use case of {subject_name}.", "", "", "", "", ""),
            (f"Write two key points you learned in {subject_name}.", "", "", "", "", ""),
        ]
    cursor.executemany("""
        INSERT INTO test_questions(test_id, question, answer, option_a, option_b, option_c, option_d)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, [(test_id, *question) for question in questions])
    return test_id


def seed_test_attempts(cursor, test_id, student_ids, test_type):
    cursor.execute("SELECT id, answer FROM test_questions WHERE test_id=? ORDER BY id", (test_id,))
    questions = cursor.fetchall()
    total_questions = len(questions)
    if not questions:
        return
    for index, student_id in enumerate(student_ids):
        if index % 3 == 2:
            continue
        score = max(1, total_questions - (index % max(1, total_questions)))
        submitted_at = f"2026-05-{10 + (index % 4):02d} 10:{20 + index % 30:02d}:00"
        cursor.execute("""
            INSERT INTO student_test_attempts(student_id, test_id, score, total_questions, submitted_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(student_id, test_id)
            DO UPDATE SET score=excluded.score, total_questions=excluded.total_questions, submitted_at=excluded.submitted_at
        """, (student_id, test_id, score, total_questions, submitted_at))
        attempt_id = execute_one(
            cursor,
            "SELECT id FROM student_test_attempts WHERE student_id=? AND test_id=?",
            (student_id, test_id),
        )
        for q_index, (question_id, answer) in enumerate(questions):
            if test_type == "Quiz":
                submitted_answer = answer if q_index < score else "Wrong answer"
                awarded_marks = 1 if q_index < score else 0
            else:
                submitted_answer = "Sample answer written by student."
                awarded_marks = 1 if q_index < score else 0
            cursor.execute("""
                INSERT INTO student_answers(attempt_id, student_id, test_id, question_id, submitted_answer, awarded_marks)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(attempt_id, question_id)
                DO UPDATE SET submitted_answer=excluded.submitted_answer, awarded_marks=excluded.awarded_marks
            """, (attempt_id, student_id, test_id, question_id, submitted_answer, awarded_marks))


def seed_attendance(cursor, class_id, student_ids):
    cursor.execute("DELETE FROM student_attendance WHERE class_id=?", (class_id,))
    start_date = date(2026, 5, 4)
    attendance_dates = [start_date + timedelta(days=offset) for offset in range(10) if (start_date + timedelta(days=offset)).weekday() < 6]
    cursor.execute("""
        SELECT id, day_name, start_time, end_time, subject_name, faculty_id
        FROM timetable
        WHERE class_id=?
        ORDER BY day_name, start_time
    """, (class_id,))
    timetable_rows = cursor.fetchall()
    timetable_by_day = {}
    for row in timetable_rows:
        timetable_by_day.setdefault(row[1], []).append(row)

    for attendance_date in attendance_dates:
        day_name = attendance_date.strftime("%A")
        for timetable_id, _, start_time, end_time, subject_name, faculty_id in timetable_by_day.get(day_name, []):
            period_key = app.get_period_key(start_time, end_time)
            for offset, student_id in enumerate(student_ids):
                present = (student_id + offset + attendance_date.day + int(start_time[:2])) % 9 != 0
                cursor.execute("""
                    INSERT INTO student_attendance(
                        student_id, class_id, timetable_id, attendance_date, day_name, period_key,
                        start_time, end_time, subject_name, status, marked_by_type, marked_by_id, marked_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'faculty', ?, ?)
                    ON CONFLICT(student_id, class_id, attendance_date, start_time, end_time)
                    DO UPDATE SET status=excluded.status, subject_name=excluded.subject_name, marked_at=excluded.marked_at
                """, (
                    student_id, class_id, timetable_id, attendance_date.strftime("%Y-%m-%d"),
                    day_name, period_key, start_time, end_time, subject_name,
                    "Present" if present else "Absent", faculty_id,
                    f"{attendance_date.strftime('%Y-%m-%d')} {start_time}:00",
                ))
    app.refresh_student_attendance_counts(cursor, student_ids)


def seed_events(cursor):
    events = [
        ("BCA Coding Sprint", "2026-05-20"),
        ("BBA Case Study Workshop", "2026-05-22"),
        ("B.Com Accounting Lab Demo", "2026-05-24"),
        ("Campus Sports Day", "2026-05-28"),
        ("Project Review Week", "2026-06-01"),
    ]
    for title, event_date in events:
        cursor.execute("SELECT id FROM events WHERE title=? AND date=?", (title, event_date))
        if cursor.fetchone():
            continue
        cursor.execute("INSERT INTO events(title, date) VALUES (?, ?)", (title, event_date))


def main():
    random.seed(42)
    app.create_tables()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    for department in DEPARTMENTS:
        ensure_department(cursor, department)

    faculty_ids_by_username = {}
    for faculty in FACULTY:
        faculty_ids_by_username[faculty[2]] = ensure_faculty(cursor, *faculty)

    class_records = []
    name_index = 0
    for department in DEPARTMENTS:
        for semester in SEMESTERS:
            class_name = f"{department} {semester} sem"
            class_id = ensure_class(cursor, class_name)
            class_records.append((class_id, class_name, department, semester))
            for student_index in range(1, 21):
                base_name = NAME_POOL[name_index % len(NAME_POOL)]
                name_index += 1
                ensure_student(cursor, class_id, department, semester, student_index, base_name)

    for class_id, class_name, department, semester in class_records:
        seed_timetable(cursor, class_id, department, semester, faculty_ids_by_username)
        unique_subjects = []
        for slot_subjects in IMAGE_TIMETABLE_PATTERN.values():
            for code in slot_subjects.values():
                subject = class_subject(department, semester, code)
                if subject not in unique_subjects:
                    unique_subjects.append(subject)
        for subject in unique_subjects:
            faculty_id = faculty_for_subject(faculty_ids_by_username, subject)
            if faculty_id:
                ensure_assignment(cursor, faculty_id, class_id, subject)

        cursor.execute("SELECT id FROM students WHERE class_id=? ORDER BY sem_number", (class_id,))
        student_ids = [row[0] for row in cursor.fetchall()]

        for subject in unique_subjects[:3]:
            ensure_note(
                cursor,
                f"{subject} Notes - {class_name}",
                f"Sample resource for {subject}. Review the attached notes before the next class.",
                NOTE_FILES.get(subject),
                subject,
                class_id,
                "Notes",
            )
        ensure_note(
            cursor,
            f"Project Guidelines - {class_name}",
            "Project topic selection, weekly log, and final report format.",
            "sample_project_guidelines.txt",
            class_subject(department, semester, "PROJECT"),
            class_id,
            "Assignment Question",
        )

        quiz_subject = unique_subjects[0]
        short_subject = unique_subjects[2]
        quiz_id = ensure_test(cursor, class_id, class_name, quiz_subject, "Quiz", "2026-05-18", "09:30", "10:25")
        short_id = ensure_test(cursor, class_id, class_name, short_subject, "Short Answer", "2026-05-19", "10:50", "11:45")
        seed_test_attempts(cursor, quiz_id, student_ids, "Quiz")
        seed_test_attempts(cursor, short_id, student_ids, "Short Answer")
        seed_attendance(cursor, class_id, student_ids)

    ensure_note(
        cursor,
        "Campus LMS Welcome Pack",
        "General orientation material for all students.",
        "sample_project_guidelines.txt",
        "General",
        None,
        "E-Textbook",
    )
    seed_events(cursor)

    conn.commit()
    cursor.execute("SELECT COUNT(*) FROM departments")
    departments = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM classes")
    classes = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM students")
    students = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM timetable")
    timetable = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM student_attendance")
    attendance = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM notes")
    notes = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM tests")
    tests = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM events")
    events = cursor.fetchone()[0]
    conn.close()

    print(
        f"Seed complete: {departments} departments, {classes} classes, {students} students, "
        f"{timetable} timetable rows, {attendance} attendance rows, {notes} LMS notes, "
        f"{tests} tests, {events} events."
    )


if __name__ == "__main__":
    main()
