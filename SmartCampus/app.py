import os
from datetime import datetime, timedelta
from collections import Counter, defaultdict
from urllib.parse import quote_plus
import json
import math
import zipfile
from io import BytesIO

from flask import Flask, render_template, request, redirect, session, jsonify, Response
from werkzeug.utils import secure_filename
import sqlite3

app = Flask(__name__)
app.secret_key = "secret123"
UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

TIMETABLE_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
TIMETABLE_SLOTS = [
    {"key": "p1", "label": "9:30 AM - 10:25 AM", "start": "09:30", "end": "10:25", "kind": "class"},
    {"key": "p2", "label": "10:25 AM - 10:40 AM", "start": "10:25", "end": "10:40", "kind": "class"},
    {"key": "break1", "label": "Small Break", "start": "10:40", "end": "10:50", "kind": "break"},
    {"key": "p3", "label": "10:50 AM - 11:45 AM", "start": "10:50", "end": "11:45", "kind": "class"},
    {"key": "p4", "label": "11:50 AM - 12:45 PM", "start": "11:50", "end": "12:45", "kind": "class"},
    {"key": "lunch", "label": "Lunch Break", "start": "12:45", "end": "13:30", "kind": "break"},
    {"key": "p5", "label": "1:30 PM - 2:25 PM", "start": "13:30", "end": "14:25", "kind": "class"},
    {"key": "p6", "label": "2:30 PM - 3:25 PM", "start": "14:30", "end": "15:25", "kind": "class"},
    {"key": "p7", "label": "3:30 PM - 4:25 PM", "start": "15:30", "end": "16:25", "kind": "class"},
]

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}


def connect_db():
    conn = sqlite3.connect("database.db", timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def parse_duration_minutes(duration_value):
    duration_text = str(duration_value or "").strip().lower()
    digits = "".join(character for character in duration_text if character.isdigit())
    if not digits:
        return 60

    duration_number = int(digits)
    if "hour" in duration_text or duration_text.endswith("hr") or duration_text.endswith("hrs"):
        return duration_number * 60

    return duration_number


def get_test_window(test_date, test_time, duration_value=None, end_time_value=None):
    start_time = datetime.strptime(f"{test_date} {test_time}", "%Y-%m-%d %H:%M")
    if end_time_value:
        end_time = datetime.strptime(f"{test_date} {end_time_value}", "%Y-%m-%d %H:%M")
        if end_time <= start_time:
            end_time += timedelta(days=1)
        duration_minutes = max(1, round((end_time - start_time).total_seconds() / 60))
    else:
        duration_minutes = parse_duration_minutes(duration_value)
        end_time = start_time + timedelta(minutes=duration_minutes)
    return start_time, end_time, duration_minutes


def build_test_status(test_row, now=None):
    current_time = now or datetime.now()
    end_time_value = test_row[7] if len(test_row) > 7 else None
    start_time, end_time, duration_minutes = get_test_window(test_row[2], test_row[3], test_row[4], end_time_value)
    entry_deadline = start_time + timedelta(minutes=5)

    if current_time < start_time:
        status = "Upcoming"
    elif current_time <= end_time:
        status = "Live"
    else:
        status = "Closed"

    return {
        "id": test_row[0],
        "title": test_row[1],
        "test_date": test_row[2],
        "test_time": test_row[3],
        "duration": f"{duration_minutes} minutes",
        "class_name": test_row[5],
        "subject_name": test_row[6] if len(test_row) > 6 else "",
        "start_time": start_time,
        "end_time": end_time,
        "start_clock": start_time.strftime("%H:%M"),
        "end_clock": end_time.strftime("%H:%M"),
        "end_time_iso": end_time.strftime("%Y-%m-%dT%H:%M:%S"),
        "entry_deadline": entry_deadline,
        "duration_minutes": duration_minutes,
        "status": status,
        "can_take_now": status == "Live" and current_time <= entry_deadline,
        "can_submit_now": status == "Live",
    }


def calculate_student_metrics(student_row, attempts, max_attendance, attendance_summary=None):
    attendance_value = student_row[3] or 0
    attendance_percent = 0
    if attendance_summary and attendance_summary.get("total", 0) > 0:
        attendance_percent = attendance_summary["percent"]
    elif max_attendance > 0:
        attendance_percent = round((attendance_value / max_attendance) * 100, 1)

    average_test_percent = 0
    if attempts:
        total_percent = 0
        for attempt in attempts:
            if len(attempt) >= 4 and isinstance(attempt[1], str):
                score_value = attempt[2]
                total_questions = attempt[3]
            else:
                score_value = attempt[1]
                total_questions = attempt[2]
            if total_questions:
                total_percent += (score_value / total_questions) * 100
        average_test_percent = round(total_percent / len(attempts), 1)

    overall_score = round((attendance_percent * 0.4) + (average_test_percent * 0.6), 1)
    return {
        "attendance_percent": attendance_percent,
        "attendance_present": attendance_summary.get("present", attendance_value) if attendance_summary else attendance_value,
        "attendance_total": attendance_summary.get("total", max_attendance) if attendance_summary else max_attendance,
        "average_test_percent": average_test_percent,
        "overall_score": overall_score,
        "attempt_count": len(attempts),
    }


def normalize_subject_name(subject_name):
    return " ".join(str(subject_name or "").strip().lower().split())


def build_study_recommendations(cursor, student_id, class_id, weak_score_threshold=60):
    cursor.execute("""
        SELECT tests.subject_name, student_test_attempts.score, student_test_attempts.total_questions
        FROM student_test_attempts
        INNER JOIN tests ON student_test_attempts.test_id = tests.id
        WHERE student_test_attempts.student_id=?
          AND COALESCE(TRIM(tests.subject_name), '') != ''
    """, (student_id,))
    attempts = cursor.fetchall()

    subject_scores = {}
    for subject_name, score, total_questions in attempts:
        if not total_questions:
            continue
        subject_key = normalize_subject_name(subject_name)
        if not subject_key:
            continue
        subject_entry = subject_scores.setdefault(subject_key, {
            "subject_name": subject_name.strip(),
            "total_percent": 0,
            "attempt_count": 0,
        })
        subject_entry["total_percent"] += (score / total_questions) * 100
        subject_entry["attempt_count"] += 1

    weak_subjects = []
    for subject_data in subject_scores.values():
        average_percent = round(subject_data["total_percent"] / subject_data["attempt_count"], 1)
        if average_percent < weak_score_threshold:
            weak_subjects.append({
                "subject_name": subject_data["subject_name"],
                "average_percent": average_percent,
                "attempt_count": subject_data["attempt_count"],
            })

    weak_subjects.sort(key=lambda item: (item["average_percent"], item["subject_name"].lower()))
    recommendations = []

    for subject in weak_subjects:
        cursor.execute("""
            SELECT notes.id, notes.title, notes.content, notes.file_name, notes.created_at,
                   classes.name, notes.resource_type, notes.subject_name
            FROM notes
            LEFT JOIN classes ON notes.class_id = classes.id
            WHERE (notes.class_id IS NULL OR notes.class_id=?)
              AND lower(trim(notes.subject_name))=lower(trim(?))
            ORDER BY notes.id DESC
            LIMIT 3
        """, (class_id, subject["subject_name"]))
        matched_notes = cursor.fetchall()
        if matched_notes:
            recommendations.append({
                "subject_name": subject["subject_name"],
                "average_percent": subject["average_percent"],
                "attempt_count": subject["attempt_count"],
                "notes": matched_notes,
            })

    return recommendations


def tokenize_text(text):
    stop_words = {
        "the", "is", "are", "a", "an", "to", "of", "and", "in", "for", "with", "how", "what", "why",
        "open", "show", "go", "take", "check", "start", "see", "my", "me", "please", "want",
    }
    cleaned = "".join(character.lower() if character.isalnum() else " " for character in str(text or ""))
    return {word for word in cleaned.split() if len(word) > 2 and word not in stop_words}


def text_similarity(left, right):
    left_tokens = tokenize_text(left)
    right_tokens = tokenize_text(right)
    if not left_tokens or not right_tokens:
        return 0
    return round((len(left_tokens & right_tokens) / len(left_tokens | right_tokens)) * 100, 1)


VOICE_SYNONYMS = {
    "assignments": ["assignment", "assignments", "task", "tasks", "homework", "work", "pending work"],
    "attendance": ["attendance", "present", "absent", "classes", "percentage"],
    "notes": ["notes", "material", "materials", "resource", "resources", "study material", "lms"],
    "exams": ["exam", "exams", "test", "tests", "quiz", "quizzes"],
    "jobs": ["job", "jobs", "vacancy", "vacancies", "placement", "placements", "company", "companies", "career", "opportunity", "opportunities"],
    "profile": ["profile", "account", "details", "personal"],
    "results": ["marks", "grades", "score", "scores", "result", "results", "history"],
    "dashboard": ["dashboard", "home", "main", "start"],
    "logout": ["logout", "signout", "exit"],
}


VOICE_TRAINING_UTTERANCES = [
    # The model follows the public intent-classification pattern used by datasets such as CLINC150 and SNIPS:
    # many natural utterances per intent, then a small local classifier maps speech text to LMS routes.
    ("dashboard", "open my dashboard"),
    ("dashboard", "take me to home page"),
    ("dashboard", "go to main screen"),
    ("dashboard", "show dashboard"),
    ("assignments", "i want to see my assignments"),
    ("assignments", "show pending tasks"),
    ("assignments", "any homework left"),
    ("assignments", "open my pending work"),
    ("assignments", "assignment open madi"),
    ("attendance", "show my attendance"),
    ("attendance", "how many classes did i attend"),
    ("attendance", "attendance percentage"),
    ("attendance", "attendance torisu"),
    ("notes", "open dbms notes"),
    ("notes", "find python study material"),
    ("notes", "read today notes"),
    ("notes", "notes open karo"),
    ("exams", "start python quiz"),
    ("exams", "open dbms test"),
    ("exams", "show exams"),
    ("exams", "quiz open madi"),
    ("jobs", "show jobs related to python"),
    ("jobs", "open vacancies"),
    ("jobs", "placement opportunities"),
    ("jobs", "any companies available"),
    ("jobs", "job vacancy show madi"),
    ("profile", "open profile"),
    ("profile", "show my account details"),
    ("profile", "personal details"),
    ("results", "check my marks"),
    ("results", "show grades"),
    ("results", "open result history"),
    ("logout", "logout"),
    ("logout", "sign out"),
    ("logout", "exit from lms"),
    ("timetable", "show timetable"),
    ("timetable", "today schedule"),
    ("doubts", "open doubts"),
    ("doubts", "ask doubt"),
    ("students", "student details"),
    ("fees", "open fees"),
    ("events", "show events"),
]


VOICE_MODEL = None


def normalize_voice_text(text):
    replacements = {
        "madi": "open",
        "torisu": "show",
        "karo": "open",
        "dikhao": "show",
        "kholo": "open",
        "attendance": "attendance",
        "notes": "notes",
        "vacnies": "vacancies",
        "vacncy": "vacancy",
        "nagivate": "navigate",
        "aplly": "apply",
    }
    cleaned = " ".join(str(text or "").lower().replace("-", " ").split())
    for source, target in replacements.items():
        cleaned = cleaned.replace(source, target)
    return cleaned


def train_voice_command_model(extra_patterns=None):
    training_rows = list(VOICE_TRAINING_UTTERANCES)
    for phrase, intent in extra_patterns or []:
        if phrase and intent:
            training_rows.append((intent, phrase))

    intent_counts = Counter()
    token_counts = defaultdict(Counter)
    vocabulary = set()
    for intent, phrase in training_rows:
        tokens = tokenize_text(normalize_voice_text(phrase))
        intent_counts[intent] += 1
        for token in tokens:
            token_counts[intent][token] += 1
            vocabulary.add(token)

    return {
        "intent_counts": intent_counts,
        "token_counts": token_counts,
        "vocabulary": vocabulary,
        "total_rows": len(training_rows),
    }


def get_voice_model(cursor=None):
    global VOICE_MODEL
    # Keep command history for analytics, but do not train from unverified
    # predictions. Otherwise one wrong prediction can teach the assistant the
    # same mistake repeatedly.
    VOICE_MODEL = train_voice_command_model([])
    return VOICE_MODEL


def predict_voice_intent_ml(command, cursor=None):
    model = get_voice_model(cursor)
    tokens = tokenize_text(normalize_voice_text(command))
    if not tokens:
        return None

    vocabulary_size = max(1, len(model["vocabulary"]))
    total_docs = max(1, sum(model["intent_counts"].values()))
    scores = []
    for intent, doc_count in model["intent_counts"].items():
        token_total = sum(model["token_counts"][intent].values())
        log_score = math.log(doc_count / total_docs)
        for token in tokens:
            log_score += math.log((model["token_counts"][intent][token] + 1) / (token_total + vocabulary_size))
        scores.append((intent, log_score))

    scores.sort(key=lambda item: item[1], reverse=True)
    if not scores:
        return None
    best_intent, best_score = scores[0]
    runner_up = scores[1][1] if len(scores) > 1 else best_score - 8
    confidence = round(min(99, max(30, 55 + ((best_score - runner_up) * 16))), 1)
    return {
        "intent": best_intent,
        "confidence": confidence,
        "training_size": model["total_rows"],
    }


def fuzzy_score(command, keywords):
    command_tokens = tokenize_text(normalize_voice_text(command))
    keyword_tokens = set()
    for keyword in keywords:
        keyword_tokens |= tokenize_text(keyword)
    if not keyword_tokens:
        return 0
    overlap = len(command_tokens & keyword_tokens) * 18
    phrase_bonus = sum(22 for keyword in keywords if keyword in normalize_voice_text(command))
    return min(100, overlap + phrase_bonus)


VOICE_INTENTS = {
    "dashboard": {
        "keywords": ["dashboard", "home", "main page", "go home", "start page"],
        "response": "Opening dashboard",
    },
    "assignments": {
        "keywords": ["assignment", "assignments", "task", "tasks", "homework", "pending work", "pending assignments"],
        "response": "Opening tests and pending work",
    },
    "students": {
        "keywords": ["student", "students", "student details", "class students", "open details", "student list"],
        "response": "Opening student details",
    },
    "timetable": {
        "keywords": ["timetable", "time table", "schedule", "class schedule", "today schedule", "subject timetable"],
        "response": "Opening timetable",
    },
    "doubts": {
        "keywords": ["doubt", "doubts", "question room", "discussion", "chat", "ask doubt"],
        "response": "Opening doubt matching",
    },
    "fees": {
        "keywords": ["fee", "fees", "payment", "paid", "pending fees"],
        "response": "Opening fees",
    },
    "events": {
        "keywords": ["event", "events", "calendar", "programs", "activities"],
        "response": "Opening events",
    },
    "attendance": {
        "keywords": ["attendance", "classes attended", "attendance percentage", "attendance details"],
        "response": "Opening attendance",
    },
    "notes": {
        "keywords": ["notes", "lms", "materials", "resources", "study material", "read notes"],
        "response": "Opening notes",
    },
    "exams": {
        "keywords": ["exam", "test", "quiz", "quizzes", "start quiz", "open quiz"],
        "response": "Opening exams and quizzes",
    },
    "jobs": {
        "keywords": ["job", "jobs", "vacancy", "vacancies", "placement", "placements", "companies", "opportunities"],
        "response": "Opening placement opportunities",
    },
    "skills": {
        "keywords": ["skill", "skills", "weak subjects", "missing skills", "placement score", "readiness", "skill dashboard"],
        "response": "Opening placement profile",
    },
    "notifications": {
        "keywords": ["notification", "notifications", "alerts", "messages", "reminders"],
        "response": "Opening notifications",
    },
    "profile": {
        "keywords": ["profile", "account", "my details", "personal details"],
        "response": "Opening profile",
    },
    "results": {
        "keywords": ["marks", "grades", "scores", "results", "test history", "my marks"],
        "response": "Opening results",
    },
    "logout": {
        "keywords": ["logout", "log out", "sign out", "exit"],
        "response": "Logging out",
    },
}


def dashboard_url_for_role():
    if admin_required():
        return "/admin_dashboard"
    if faculty_required():
        return "/dashboard"
    if student_required():
        return "/student_dashboard"
    return "/"


def route_for_intent(intent):
    if intent == "dashboard":
        return dashboard_url_for_role()
    if intent == "assignments":
        return "/student_tests" if student_required() else "/tests"
    if intent == "students":
        if faculty_required() or admin_required():
            return "/students"
        return "/profile"
    if intent == "timetable":
        if admin_required():
            return "/admin_timetable"
        if faculty_required():
            return "/faculty_timetable"
        return "/student_dashboard"
    if intent == "doubts":
        return "/doubts"
    if intent == "fees":
        return "/admin_fees" if admin_required() else "/profile"
    if intent == "events":
        return "/events"
    if intent == "attendance":
        if student_required():
            return "/student_attendance"
        if faculty_required():
            return "/faculty_attendance"
        return "/admin_faculty_attendance"
    if intent == "notes":
        return "/student_lms" if student_required() else "/lms"
    if intent == "exams":
        return "/student_tests" if student_required() else "/tests"
    if intent == "jobs":
        return "/placement"
    if intent == "skills":
        return "/placement"
    if intent == "notifications":
        return dashboard_url_for_role()
    if intent == "profile":
        return "/profile"
    if intent == "results":
        return "/student_test_history" if student_required() else "/reports"
    if intent == "logout":
        return "/logout"
    return dashboard_url_for_role()


def log_activity(cursor, student_id, activity_type, details=""):
    if student_id:
        cursor.execute(
            "INSERT INTO activity_logs(student_id, activity_type, details) VALUES (?, ?, ?)",
            (student_id, activity_type, details),
        )


def get_student_subject_progress(cursor, student_id):
    cursor.execute("""
        SELECT tests.subject_name, student_test_attempts.score, student_test_attempts.total_questions,
               student_test_attempts.submitted_at
        FROM student_test_attempts
        INNER JOIN tests ON student_test_attempts.test_id = tests.id
        WHERE student_test_attempts.student_id=?
          AND COALESCE(TRIM(tests.subject_name), '') != ''
        ORDER BY tests.subject_name, student_test_attempts.submitted_at DESC
    """, (student_id,))
    subject_map = {}
    for subject_name, score, total_marks, submitted_at in cursor.fetchall():
        subject = subject_name or "General"
        entry = subject_map.setdefault(subject, {"subject": subject, "attempts": 0, "score": 0, "total": 0, "latest": submitted_at})
        entry["attempts"] += 1
        entry["score"] += score or 0
        entry["total"] += total_marks or 0
        if submitted_at and (not entry["latest"] or submitted_at > entry["latest"]):
            entry["latest"] = submitted_at
    progress = []
    for entry in subject_map.values():
        percent = round((entry["score"] / entry["total"]) * 100, 1) if entry["total"] else 0
        entry["percent"] = percent
        entry["status"] = "Strong" if percent >= 75 else "Needs Revision" if percent >= 50 else "At Risk"
        progress.append(entry)
    progress.sort(key=lambda item: item["subject"].lower())
    return progress


def get_student_assigned_subjects(cursor, student_id):
    cursor.execute("SELECT class_id FROM students WHERE id=?", (student_id,))
    row = cursor.fetchone()
    if not row or not row[0]:
        return []
    class_id = row[0]
    subjects = set()
    for query in [
        "SELECT subject_name FROM faculty_class_subjects WHERE class_id=?",
        "SELECT subject_name FROM timetable WHERE class_id=?",
        "SELECT subject_name FROM tests WHERE class_id=?",
        "SELECT subject_name FROM notes WHERE class_id=?",
    ]:
        cursor.execute(query, (class_id,))
        subjects.update((item[0] or "").strip() for item in cursor.fetchall() if (item[0] or "").strip())
    return sorted(subjects, key=str.lower)


def calculate_wellness_for_student(cursor, student_id, class_id=None):
    attendance_summary = get_attendance_summaries(cursor, student_ids=[student_id]).get(
        student_id, {"present": 0, "total": 0, "percent": 0}
    )
    attendance_percent = attendance_summary.get("percent", 0)
    cursor.execute("""
        SELECT tests.subject_name, student_test_attempts.score, student_test_attempts.total_questions
        FROM student_test_attempts
        INNER JOIN tests ON student_test_attempts.test_id = tests.id
        WHERE student_test_attempts.student_id=?
    """, (student_id,))
    attempts = cursor.fetchall()
    low_quiz_count = 0
    repeated_failed_attempts = 0
    average_percent = 0
    if attempts:
        percentages = []
        for _subject, score, total in attempts:
            percent = (score / total) * 100 if total else 0
            percentages.append(percent)
            if percent < 50:
                low_quiz_count += 1
        average_percent = round(sum(percentages) / len(percentages), 1)
        repeated_failed_attempts = max(0, low_quiz_count - 1)
    cursor.execute("""
        SELECT MAX(created_at)
        FROM activity_logs
        WHERE student_id=?
    """, (student_id,))
    last_activity = cursor.fetchone()[0]
    inactive_days = 0
    if last_activity:
        try:
            inactive_days = max(0, (datetime.now() - datetime.strptime(last_activity[:19], "%Y-%m-%d %H:%M:%S")).days)
        except ValueError:
            inactive_days = 0
    else:
        inactive_days = 7
    cursor.execute("""
        SELECT COUNT(*)
        FROM tests
        WHERE is_published=1
          AND (class_id IS NULL OR class_id=?)
          AND datetime(test_date || ' ' || COALESCE(end_time, test_time)) < datetime('now')
          AND id NOT IN (SELECT test_id FROM student_test_attempts WHERE student_id=?)
    """, (class_id, student_id))
    assignment_delays = cursor.fetchone()[0]
    model = train_wellness_model(cursor)
    risk = model["bias"]
    risk += max(0, model["attendance_target"] - attendance_percent) * model["attendance_weight"]
    risk += max(0, model["score_target"] - average_percent) * model["quiz_weight"] if attempts else model["missing_attempt_penalty"]
    risk += min(20, inactive_days * model["inactivity_weight"])
    risk += min(18, assignment_delays * model["delay_weight"])
    risk += min(16, repeated_failed_attempts * model["failed_attempt_weight"])
    score = max(0, min(100, round(100 - risk, 1)))
    if score >= 75:
        level = "Healthy"
        color = "success"
        suggestions = ["Maintain your current study rhythm", "Revise upcoming topics weekly", "Help peers in common doubt rooms"]
    elif score >= 50:
        level = "Needs Attention"
        color = "warning"
        suggestions = ["Revise Module 3", "Attempt pending tests before deadline", "Contact mentor for a short review"]
    else:
        level = "High Risk"
        color = "danger"
        suggestions = ["Take a short break", "Contact mentor", "Focus on low-scoring subjects first"]
    return {
        "score": score,
        "level": level,
        "color": color,
        "attendance_percent": attendance_percent,
        "average_percent": average_percent,
        "assignment_delays": assignment_delays,
        "inactive_days": inactive_days,
        "low_quiz_count": low_quiz_count,
        "repeated_failed_attempts": repeated_failed_attempts,
        "suggestions": suggestions,
        "model": model,
    }


def train_wellness_model(cursor):
    """Train a tiny interpretable wellness model from current campus records.

    The app has no external ML dependency, so this builds a lightweight adaptive
    model from historical attendance, attempts, activity, and missed-test data.
    """
    cursor.execute("SELECT id, class_id FROM students")
    students = cursor.fetchall()
    if not students:
        return {
            "bias": 0,
            "attendance_target": 75,
            "score_target": 60,
            "attendance_weight": 0.9,
            "quiz_weight": 0.7,
            "inactivity_weight": 3,
            "delay_weight": 4,
            "failed_attempt_weight": 5,
            "missing_attempt_penalty": 18,
            "training_size": 0,
        }
    attendance_values = []
    score_values = []
    failure_values = []
    for student_id, _class_id in students:
        attendance = get_attendance_summaries(cursor, student_ids=[student_id]).get(student_id, {"percent": 0})["percent"]
        attendance_values.append(attendance)
        cursor.execute("""
            SELECT score, total_questions
            FROM student_test_attempts
            WHERE student_id=? AND total_questions > 0
        """, (student_id,))
        percentages = [(score / total) * 100 for score, total in cursor.fetchall() if total]
        score_values.append(sum(percentages) / len(percentages) if percentages else 0)
        failure_values.append(sum(1 for percent in percentages if percent < 50))
    avg_attendance = sum(attendance_values) / len(attendance_values)
    avg_score = sum(score_values) / len(score_values)
    avg_failures = sum(failure_values) / len(failure_values)
    attendance_target = max(70, min(85, round(avg_attendance + 8, 1)))
    score_target = max(55, min(75, round(avg_score + 8, 1)))
    return {
        "bias": 0,
        "attendance_target": attendance_target,
        "score_target": score_target,
        "attendance_weight": 1.05 if avg_attendance < 70 else 0.85,
        "quiz_weight": 0.9 if avg_score < 60 else 0.65,
        "inactivity_weight": 3.2,
        "delay_weight": 4.5,
        "failed_attempt_weight": 6 if avg_failures >= 1 else 4.5,
        "missing_attempt_penalty": 20 if avg_score < 55 else 16,
        "training_size": len(students),
    }


def refresh_wellness_snapshot(cursor, student_id, class_id=None):
    wellness = calculate_wellness_for_student(cursor, student_id, class_id)
    cursor.execute(
        """
        INSERT INTO wellness_score_history(student_id, score, risk_level, suggestions)
        VALUES (?, ?, ?, ?)
        """,
        (student_id, wellness["score"], wellness["level"], " | ".join(wellness["suggestions"])),
    )
    return wellness


def current_user_identity():
    if student_required():
        return "student", session.get("student_id")
    if faculty_required():
        return "faculty", session.get("faculty_id")
    if admin_required():
        return "admin", 1
    return "guest", 0


def split_skills(skills_text):
    return {skill.strip().lower() for skill in str(skills_text or "").replace("\n", ",").split(",") if skill.strip()}


def analyze_skill_profile(skills_text, cgpa=0):
    skills = split_skills(skills_text)
    readiness = min(100, round((len(skills) * 9) + (float(cgpa or 0) * 5), 1))
    strengths = []
    if {"python", "sql"} <= skills:
        strengths.append("strong in Python and SQL")
    if {"html", "css", "javascript"} <= skills:
        strengths.append("ready for frontend foundations")
    if {"machine learning", "statistics"} & skills:
        strengths.append("suitable for AI/ML learning paths")
    if not strengths:
        strengths.append("building a foundation profile")
    missing = []
    for expected in ["communication skills", "sql", "python"]:
        if expected not in skills:
            missing.append(expected.title())
    analysis = f"Student is {', '.join(strengths)}."
    if missing:
        analysis += f" Needs improvement in {', '.join(missing[:2])}."
    return readiness, analysis


def calculate_job_match(student_skills_text, required_skills_text):
    student_skills = split_skills(student_skills_text)
    required_skills = split_skills(required_skills_text)
    if not required_skills:
        return 0, [], []
    matched = sorted(skill.title() for skill in student_skills & required_skills)
    missing = sorted(skill.title() for skill in required_skills - student_skills)
    percent = round((len(matched) / len(required_skills)) * 100, 1)
    return percent, matched, missing


def xlsx_cell(cell_ref, value):
    value = "" if value is None else str(value)
    escaped = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f'<c r="{cell_ref}" t="inlineStr"><is><t>{escaped}</t></is></c>'


def build_xlsx_response(rows, filename):
    columns = ["A", "B", "C", "D", "E", "F", "G"]
    sheet_rows = []
    for row_index, row_values in enumerate(rows, start=1):
        cells = "".join(xlsx_cell(f"{columns[col_index]}{row_index}", value) for col_index, value in enumerate(row_values))
        sheet_rows.append(f'<row r="{row_index}">{cells}</row>')
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(sheet_rows)}</sheetData></worksheet>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Applied Students" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types_xml)
        archive.writestr("_rels/.rels", rels_xml)
        archive.writestr("xl/workbook.xml", workbook_xml)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def search_lms_content(cursor, query):
    q = f"%{query}%"
    results = []
    cursor.execute("""
        SELECT title, subject_name, resource_type
        FROM notes
        WHERE lower(title) LIKE lower(?) OR lower(subject_name) LIKE lower(?) OR lower(content) LIKE lower(?)
        LIMIT 5
    """, (q, q, q))
    for title, subject, resource_type in cursor.fetchall():
        results.append({"label": f"{title} ({subject or resource_type or 'Notes'})", "url": "/student_lms" if student_required() else "/lms"})
    cursor.execute("""
        SELECT title, subject_name, test_type
        FROM tests
        WHERE lower(title) LIKE lower(?) OR lower(subject_name) LIKE lower(?)
        LIMIT 5
    """, (q, q))
    for title, subject, test_type in cursor.fetchall():
        results.append({"label": f"{title} ({subject or test_type or 'Test'})", "url": "/student_tests" if student_required() else "/tests"})
    cursor.execute("""
        SELECT title, company
        FROM job_vacancies
        WHERE lower(title) LIKE lower(?) OR lower(company) LIKE lower(?) OR lower(required_skills) LIKE lower(?)
        LIMIT 5
    """, (q, q, q))
    for title, company in cursor.fetchall():
        results.append({"label": f"{title} - {company}", "url": "/placement"})
    return results


def predict_voice_intent(command, cursor=None):
    normalized = normalize_voice_text(command)
    if normalized.startswith("search ") or normalized.startswith("find ") or " search " in f" {normalized} ":
        query = normalized.replace("search", "", 1).replace("find", "", 1).strip()
        return {
            "intent": "search",
            "url": f"/voice_search?q={quote_plus(query)}",
            "confidence": 92,
            "response": f"Searching for {query}",
            "query": query,
            "suggestions": [],
        }
    ml_prediction = predict_voice_intent_ml(normalized, cursor)
    scores = []
    for intent, config in VOICE_INTENTS.items():
        scores.append((fuzzy_score(normalized, config["keywords"]), intent, config))
    scores.sort(reverse=True, key=lambda item: item[0])
    best_score, best_intent, best_config = scores[0]
    # Exact/fuzzy LMS keywords are stronger than the statistical model. The ML
    # layer is used for flexible sentences, not to override direct commands
    # such as "logout", "open profile", or "open placement".
    if best_score < 40 and ml_prediction and ml_prediction["confidence"] > best_score:
        best_intent = ml_prediction["intent"]
        best_config = VOICE_INTENTS.get(best_intent, best_config)
        best_score = ml_prediction["confidence"]
    elif best_score >= 40 and ml_prediction:
        best_score = max(best_score, min(99, best_score + 8))
    suggestions = [
        {"intent": intent, "label": config["response"], "url": route_for_intent(intent), "score": score}
        for score, intent, config in scores[1:4]
        if score > 18
    ]
    if best_score < 24:
        return {
            "intent": "unknown",
            "url": None,
            "confidence": best_score,
            "response": "I could not understand clearly. Please try dashboard, attendance, notes, exams, jobs, profile, or logout.",
            "suggestions": suggestions,
        }
    return {
        "intent": best_intent,
        "url": route_for_intent(best_intent),
        "confidence": best_score,
        "response": best_config["response"],
        "suggestions": suggestions,
        "model": "naive_bayes_voice_intent",
        "training_size": ml_prediction["training_size"] if ml_prediction else len(VOICE_TRAINING_UTTERANCES),
    }


def answer_assistant_question(cursor, prompt):
    normalized = normalize_voice_text(prompt)
    if student_required():
        student_id = session["student_id"]
        cursor.execute("SELECT class_id FROM students WHERE id=?", (student_id,))
        row = cursor.fetchone()
        class_id = row[0] if row else None
        if any(word in normalized for word in ["pending", "assignment", "homework", "task"]):
            cursor.execute("""
                SELECT COUNT(*)
                FROM tests
                WHERE is_published=1
                  AND (class_id IS NULL OR class_id=?)
                  AND id NOT IN (SELECT test_id FROM student_test_attempts WHERE student_id=?)
            """, (class_id, student_id))
            count = cursor.fetchone()[0]
            return f"You have {count} pending assignment or test item{'s' if count != 1 else ''}."
        if any(word in normalized for word in ["weak", "subjects", "study today"]):
            progress = get_student_subject_progress(cursor, student_id)
            weak = [item["subject"] for item in progress if item["percent"] < 60]
            return "Focus on " + ", ".join(weak[:3]) if weak else "Your subject progress looks healthy. Revise upcoming topics today."
        if any(word in normalized for word in ["placement", "infosys", "eligible", "job"]):
            cursor.execute("SELECT readiness_score, ai_analysis FROM student_skill_profiles WHERE student_id=?", (student_id,))
            profile = cursor.fetchone()
            if profile:
                return f"Your placement readiness score is {profile[0]} percent. {profile[1]}"
            return "Your placement profile is not ready yet."
        if any(word in normalized for word in ["attendance", "classes"]):
            attendance = get_attendance_summaries(cursor, student_ids=[student_id]).get(student_id, {"percent": 0})
            return f"Your attendance is {attendance['percent']} percent."
    return "I can help open dashboard, attendance, notes, quizzes, placement, profile, and results."


def faculty_required():
    return session.get("user_type") == "faculty" and "faculty_id" in session


def admin_required():
    return session.get("user_type") == "admin"


def student_required():
    return session.get("user_type") == "student" and "student_id" in session


def get_day_name(attendance_date):
    try:
        return datetime.strptime(attendance_date, "%Y-%m-%d").strftime("%A")
    except ValueError:
        return datetime.now().strftime("%A")


def get_period_key(start_time, end_time):
    slot = get_slot_by_times(start_time, end_time)
    if slot:
        return slot["key"]
    return f"{start_time}-{end_time}"


def build_period_label(start_time, end_time):
    try:
        start_label = datetime.strptime(start_time, "%H:%M").strftime("%I:%M %p").lstrip("0")
        end_label = datetime.strptime(end_time, "%H:%M").strftime("%I:%M %p").lstrip("0")
        return f"{start_label} - {end_label}"
    except ValueError:
        return f"{start_time} - {end_time}"


def month_key_from_date(date_value):
    return str(date_value or "")[:7]


def shift_month(month_key, offset):
    try:
        month_date = datetime.strptime(f"{month_key}-01", "%Y-%m-%d")
    except ValueError:
        month_date = datetime.now().replace(day=1)
    month_number = month_date.month - 1 + offset
    year = month_date.year + month_number // 12
    month = month_number % 12 + 1
    return f"{year}-{month:02d}"


def filter_rows_by_month(rows, month_key):
    if not month_key:
        return rows
    return [row for row in rows if month_key_from_date(row[0]) == month_key]


def filter_rows_before_month(rows, month_key):
    if not month_key:
        return []
    return [row for row in rows if month_key_from_date(row[0]) < month_key]


def attendance_percent_from_rows(rows, status_index):
    total = len(rows)
    present = sum(1 for row in rows if row[status_index] in {"Present", "Late"})
    return round((present / total) * 100, 1) if total else 0


def build_attendance_month(days, selected_month=None, selected_date=None, base_url="", extra_query=None):
    month_key = selected_month
    if not month_key and days:
        month_key = month_key_from_date(sorted(days.keys())[-1])
    if not month_key:
        month_key = datetime.now().strftime("%Y-%m")
    try:
        year, month = [int(part) for part in month_key.split("-")]
    except ValueError:
        today = datetime.now()
        year, month = today.year, today.month
        month_key = f"{year}-{month:02d}"
    first_day = datetime(year, month, 1)
    next_month = datetime(year + (month // 12), (month % 12) + 1, 1)
    day_count = (next_month - first_day).days
    cells = [{"blank": True} for _ in range(first_day.weekday())]
    query = extra_query or {}
    for day in range(1, day_count + 1):
        date_key = f"{year}-{month:02d}-{day:02d}"
        statuses = days.get(date_key, [])
        present_count = sum(1 for status in statuses if status == "Present")
        absent_count = sum(1 for status in statuses if status != "Present")
        if statuses and absent_count == 0:
            state = "present"
        elif statuses and present_count == 0:
            state = "absent"
        elif statuses:
            state = "mixed"
        else:
            state = "empty"
        cell_query = {**query, "tab": "month", "month": month_key, "date": date_key}
        href = base_url + "?" + "&".join(f"{key}={value}" for key, value in cell_query.items())
        cells.append({
            "blank": False,
            "day": day,
            "date": date_key,
            "state": state,
            "href": href,
            "selected": date_key == selected_date,
        })
    while len(cells) % 7:
        cells.append({"blank": True})
    prev_month = shift_month(month_key, -1)
    next_month_key = shift_month(month_key, 1)
    prev_query = {**query, "month": prev_month}
    next_query = {**query, "month": next_month_key}
    return {
        "month_label": first_day.strftime("%B %Y"),
        "month_key": month_key,
        "prev_href": base_url + "?" + "&".join(f"{key}={value}" for key, value in prev_query.items()),
        "next_href": base_url + "?" + "&".join(f"{key}={value}" for key, value in next_query.items()),
        "weeks": [cells[index:index + 7] for index in range(0, len(cells), 7)],
    }


def build_student_attendance_view(attendance_rows, selected_month=None, selected_date=None, semester="current"):
    subject_map = {}
    days = defaultdict(list)
    details = []
    absent_days = {}
    for date_value, _period_key, start_time, end_time, subject_name, status, _class_id in attendance_rows:
        subject = subject_name or "General"
        entry = subject_map.setdefault(subject, {"course": subject, "conducted": 0, "present": 0, "absent": 0})
        entry["conducted"] += 1
        if status == "Present":
            entry["present"] += 1
        else:
            entry["absent"] += 1
            absent_days.setdefault(date_value, []).append(subject)
        days[date_value].append(status)
        details.append({
            "date": date_value,
            "time": build_period_label(start_time, end_time),
            "subject": subject,
            "staff": "Faculty",
            "lesson": f"{subject} class session",
            "status": status,
        })
    subjects = []
    for item in subject_map.values():
        item["percent"] = round((item["present"] / item["conducted"]) * 100, 2) if item["conducted"] else 0
        subjects.append(item)
    subjects.sort(key=lambda item: item["course"].lower())
    absent_rows = [{"date": date_value, "subjects": subjects, "count": len(subjects)} for date_value, subjects in sorted(absent_days.items(), reverse=True)]
    return {
        "subjects": subjects,
        "details": [item for item in details if not selected_date or item["date"] == selected_date],
        "absent_days": absent_rows,
        "calendar": build_attendance_month(days, selected_month, selected_date, "/student_attendance", {"semester": semester}),
    }


def build_faculty_attendance_view(attendance_rows, selected_month=None, selected_date=None, semester="current"):
    days = defaultdict(list)
    absent_days = {}
    details = []
    present = absent = late = 0
    for attendance_date, status in attendance_rows:
        normalized = "Present" if status == "Present" else "Late" if status == "Late" else "Absent"
        counted_status = "Present" if normalized in {"Present", "Late"} else "Absent"
        days[attendance_date].append(counted_status)
        if counted_status == "Present":
            present += 1
        else:
            absent += 1
            absent_days.setdefault(attendance_date, []).append("Faculty Attendance")
        if normalized == "Late":
            late += 1
        details.append({
            "date": attendance_date,
            "time": "Full Day",
            "subject": "Faculty Attendance",
            "staff": "Admin",
            "lesson": "Daily faculty attendance marked by administration",
            "status": normalized,
        })
    conducted = present + absent
    percent = round((present / conducted) * 100, 2) if conducted else 0
    return {
        "subjects": [{
            "course": "Faculty Attendance",
            "conducted": conducted,
            "present": present,
            "absent": absent,
            "percent": percent,
        }],
        "details": [item for item in details if not selected_date or item["date"] == selected_date],
        "absent_days": [{"date": date_value, "subjects": subjects, "count": len(subjects)} for date_value, subjects in sorted(absent_days.items(), reverse=True)],
        "calendar": build_attendance_month(days, selected_month, selected_date, "/faculty_attendance", {"semester": semester}),
        "late": late,
    }


def seed_sample_attendance_data(cursor):
    start_date = datetime(2026, 1, 6)
    end_date = datetime(2026, 5, 22)

    cursor.execute("SELECT id, class_id FROM students WHERE class_id IS NOT NULL")
    students = cursor.fetchall()
    cursor.execute("SELECT id FROM faculty_accounts")
    faculty_ids = [row[0] for row in cursor.fetchall()]

    class_timetable = {}
    cursor.execute("""
        SELECT class_id, day_name, start_time, end_time, subject_name
        FROM timetable
        WHERE class_id IS NOT NULL
        ORDER BY start_time
    """)
    for class_id, day_name, start_time, end_time, subject_name in cursor.fetchall():
        class_timetable.setdefault((class_id, day_name), []).append((start_time, end_time, subject_name or "Subject"))

    fallback_subjects = ["Programming in C", "Database Management System", "Data Structures", "Computer Organization"]
    fallback_slots = [(slot["start"], slot["end"], fallback_subjects[index % len(fallback_subjects)]) for index, slot in enumerate(TIMETABLE_SLOTS) if slot["kind"] == "class"][:4]

    current = start_date
    while current <= end_date:
        day_name = current.strftime("%A")
        date_text = current.strftime("%Y-%m-%d")
        if day_name != "Sunday":
            for student_id, class_id in students:
                slots = class_timetable.get((class_id, day_name)) or fallback_slots
                for index, (start_time, end_time, subject_name) in enumerate(slots):
                    status = "Absent" if (student_id + current.day + index + current.month) % 8 == 0 else "Present"
                    cursor.execute("""
                        INSERT OR IGNORE INTO student_attendance(
                            student_id, class_id, timetable_id, attendance_date, day_name, period_key,
                            start_time, end_time, subject_name, status, marked_by_type, marked_by_id
                        )
                        VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, 'admin', NULL)
                    """, (
                        student_id, class_id, date_text, day_name, get_period_key(start_time, end_time),
                        start_time, end_time, subject_name, status,
                    ))
            for faculty_id in faculty_ids:
                faculty_status = "Absent" if (faculty_id + current.day + current.month) % 17 == 0 else "Present"
                cursor.execute("""
                    INSERT OR IGNORE INTO faculty_attendance(faculty_id, attendance_date, status)
                    VALUES (?, ?, ?)
                """, (faculty_id, date_text, faculty_status))
        current += timedelta(days=1)


def seed_professional_application_data(cursor):
    cursor.execute("SELECT id, name FROM classes ORDER BY id")
    classes = cursor.fetchall()
    if not classes:
        return

    notices = [
        ("Academic Review", "Internal assessment review is scheduled this week."),
        ("Placement Preparation", "Resume review and aptitude practice sessions are available in the placement section."),
        ("Library Advisory", "Students are encouraged to refer to digital learning resources before practical sessions."),
    ]
    for title, message in notices:
        cursor.execute("""
            INSERT INTO notifications(title, message, class_id)
            SELECT ?, ?, NULL
            WHERE NOT EXISTS (SELECT 1 FROM notifications WHERE title=? AND message=?)
        """, (title, message, title, message))

    events = [
        ("Industry Interaction Session", "2026-05-28"),
        ("Skill Development Workshop", "2026-06-03"),
        ("Career Readiness Drive", "2026-06-10"),
    ]
    for title, event_date in events:
        cursor.execute("""
            INSERT INTO events(title, date)
            SELECT ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM events WHERE title=? AND date=?)
        """, (title, event_date, title, event_date))

    uploads = {
        "academic_guidelines.txt": "Academic guidelines, assessment practices, attendance expectations, and learning conduct.",
        "career_readiness.txt": "Resume preparation, communication practice, aptitude preparation, and interview etiquette.",
        "dbms_reference.txt": "Database design, SQL practice, normalization, transactions, and indexing reference notes.",
    }
    for filename, content in uploads.items():
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        if not os.path.exists(file_path):
            with open(file_path, "w", encoding="utf-8") as file_handle:
                file_handle.write(content)

    cursor.execute("SELECT id, name FROM classes ORDER BY id LIMIT 4")
    resource_classes = cursor.fetchall()
    resources = [
        ("Academic Guidelines", "General", "General orientation material for responsible learning and assessment readiness.", "academic_guidelines.txt", None, "E-Textbook"),
        ("Career Readiness Handbook", "Placement Skills", "A structured guide for resume preparation, interview readiness, and professional communication.", "career_readiness.txt", None, "Reference Material"),
        ("Database Systems Reference", "Database Management System", "Reference notes covering ER design, SQL queries, normalization, and transactions.", "dbms_reference.txt", resource_classes[0][0] if resource_classes else None, "Notes"),
    ]
    for title, subject, content, file_name, class_id, resource_type in resources:
        cursor.execute("""
            INSERT INTO notes(title, content, file_name, subject_name, class_id, resource_type)
            SELECT ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM notes WHERE title=? AND COALESCE(class_id, 0)=COALESCE(?, 0))
        """, (title, content, file_name, subject, class_id, resource_type, title, class_id))

    cursor.execute("""
        UPDATE notes
        SET title=REPLACE(REPLACE(title, 'Project Guidelines', 'Academic Guidelines'), 'Project Work', 'Academic Skills'),
            content=REPLACE(REPLACE(content, 'Project topic selection, weekly log, and final report format.', 'Academic activity guidelines, weekly progress tracking, and submission standards.'), 'project', 'academic activity'),
            subject_name=REPLACE(REPLACE(subject_name, 'Project Work', 'Academic Skills'), 'Programming Mini Project', 'Programming Practice')
        WHERE lower(title) LIKE '%project%' OR lower(content) LIKE '%project%' OR lower(subject_name) LIKE '%project%'
    """)
    cursor.execute("UPDATE notes SET file_name='academic_guidelines.txt' WHERE file_name='sample_project_guidelines.txt'")
    cursor.execute("UPDATE timetable SET subject_name='Programming Practice' WHERE subject_name='Programming Mini Project'")
    cursor.execute("UPDATE student_attendance SET subject_name='Programming Practice' WHERE subject_name='Programming Mini Project'")

    cursor.execute("SELECT id, name FROM students WHERE class_id IS NOT NULL ORDER BY id LIMIT 8")
    students = cursor.fetchall()
    doubt_samples = [
        ("Database Management System", "Normalization", "How do I decide whether a table is in third normal form?", "Medium"),
        ("Programming in C", "Pointers", "Please explain pointer arithmetic with a simple example.", "High"),
        ("Data Structures", "Trees", "What is the difference between binary tree and binary search tree?", "Medium"),
    ]
    for index, (student_id, _name) in enumerate(students[:3]):
        subject, topic, question, priority = doubt_samples[index % len(doubt_samples)]
        room_code = f"ROOM-SEED-{student_id}-{index}"
        cursor.execute("""
            INSERT INTO doubts(student_id, subject, topic, question, priority, room_code)
            SELECT ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM doubts WHERE room_code=?)
        """, (student_id, subject, topic, question, priority, room_code, room_code))
        cursor.execute("""
            INSERT INTO doubt_messages(room_code, sender_type, sender_id, sender_name, message)
            SELECT ?, 'student', ?, ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM doubt_messages WHERE room_code=?)
        """, (room_code, student_id, _name, "I need clarification on this topic before the next class.", room_code))

    cursor.execute("SELECT id, required_skills FROM job_vacancies ORDER BY id LIMIT 8")
    jobs = cursor.fetchall()
    for student_id, _name in students:
        cursor.execute("SELECT skills FROM student_skill_profiles WHERE student_id=?", (student_id,))
        skill_row = cursor.fetchone()
        skills = skill_row[0] if skill_row else "Python, SQL, Communication Skills"
        for job_id, required_skills in jobs[:2]:
            match_percent, matched, missing = calculate_job_match(skills, required_skills)
            if match_percent >= 50:
                reason = f"Matched skills: {', '.join(matched) if matched else 'None'}."
                if missing:
                    reason += f" Development areas: {', '.join(missing)}."
                cursor.execute("""
                    INSERT INTO job_applications(student_id, job_id, match_percent, status, ai_reason)
                    SELECT ?, ?, ?, 'Applied', ?
                    WHERE NOT EXISTS (SELECT 1 FROM job_applications WHERE student_id=? AND job_id=?)
                """, (student_id, job_id, match_percent, reason, student_id, job_id))

    cursor.execute("UPDATE students SET fees_paid=CASE WHEN id % 5 = 0 THEN 0 ELSE 1 END WHERE class_id IS NOT NULL")
    cursor.execute("""
        UPDATE students
        SET email=CASE WHEN COALESCE(TRIM(email), '')='' THEN lower(replace(name, ' ', '.')) || '@dsba.edu.in' ELSE email END,
            phone=CASE WHEN COALESCE(TRIM(phone), '')='' THEN '98' || printf('%08d', id + 1200) ELSE phone END
        WHERE class_id IS NOT NULL
    """)
    cursor.execute("""
        UPDATE faculty_accounts
        SET email=CASE WHEN COALESCE(TRIM(email), '')='' THEN lower(replace(username, ' ', '.')) || '@dsba.edu.in' ELSE email END,
            phone=CASE WHEN COALESCE(TRIM(phone), '')='' THEN '97' || printf('%08d', id + 2200) ELSE phone END
    """)


def seed_academic_demo_activity(cursor):
    cursor.execute("SELECT id, name FROM classes ORDER BY id LIMIT 6")
    classes = cursor.fetchall()
    if not classes:
        return

    test_templates = [
        ("Database Systems Unit Test", "Database Management System", "MCQ", "2026-05-14", "10:50", "11:45"),
        ("Programming Practice Assessment", "Programming in C", "Short Answer", "2026-05-16", "09:30", "10:25"),
        ("Data Structures Quiz", "Data Structures", "MCQ", "2026-05-18", "13:30", "14:25"),
        ("Computer Organization Review", "Computer Organization", "Short Answer", "2026-05-20", "11:50", "12:45"),
    ]
    question_bank = {
        "Database Management System": [
            ("What is normalization?", "Process of organizing data to reduce redundancy."),
            ("What is a primary key?", "A unique identifier for a table record."),
            ("What does SQL stand for?", "Structured Query Language."),
        ],
        "Programming in C": [
            ("Define a pointer.", "A variable that stores the address of another variable."),
            ("What is a function?", "A reusable block of code."),
            ("What is an array?", "A collection of elements of the same type."),
        ],
        "Data Structures": [
            ("What is a stack?", "A linear structure following LIFO."),
            ("What is a queue?", "A linear structure following FIFO."),
            ("What is a linked list?", "A collection of nodes connected by links."),
        ],
        "Computer Organization": [
            ("What is CPU?", "Central Processing Unit."),
            ("What is memory hierarchy?", "Arrangement of memory by speed and cost."),
            ("What is an instruction cycle?", "Fetch, decode, and execute process."),
        ],
    }

    for class_index, (class_id, class_name) in enumerate(classes):
        for title, subject, test_type, test_date, start_time, end_time in test_templates:
            test_title = f"{title} - {class_name}"
            cursor.execute("""
                INSERT INTO tests(title, subject_name, class_id, test_date, test_time, duration, end_time, is_published, test_type)
                SELECT ?, ?, ?, ?, ?, '55 minutes', ?, 1, ?
                WHERE NOT EXISTS (SELECT 1 FROM tests WHERE title=? AND class_id=?)
            """, (test_title, subject, class_id, test_date, start_time, end_time, test_type, test_title, class_id))
            cursor.execute("SELECT id FROM tests WHERE title=? AND class_id=?", (test_title, class_id))
            test_id = cursor.fetchone()[0]
            for question, answer in question_bank.get(subject, [])[:3]:
                cursor.execute("""
                    INSERT INTO test_questions(test_id, question, answer, option_a, option_b, option_c, option_d, marks)
                    SELECT ?, ?, ?, 'Option A', 'Option B', 'Option C', 'Option D', 1
                    WHERE NOT EXISTS (SELECT 1 FROM test_questions WHERE test_id=? AND question=?)
                """, (test_id, question, answer, test_id, question))

    cursor.execute("SELECT id, class_id FROM students WHERE class_id IS NOT NULL ORDER BY id LIMIT 80")
    students = cursor.fetchall()
    for student_id, class_id in students:
        cursor.execute("SELECT id, subject_name FROM tests WHERE class_id=? ORDER BY id LIMIT 6", (class_id,))
        for test_id, subject_name in cursor.fetchall():
            cursor.execute("SELECT id, answer, marks FROM test_questions WHERE test_id=? ORDER BY id", (test_id,))
            questions = cursor.fetchall()
            if not questions:
                continue
            total_marks = sum((question[2] or 1) for question in questions)
            score = max(1, min(total_marks, total_marks - ((student_id + test_id) % 3)))
            cursor.execute("""
                INSERT INTO student_test_attempts(student_id, test_id, score, total_questions, submitted_at)
                SELECT ?, ?, ?, ?, '2026-05-21 10:20:00'
                WHERE NOT EXISTS (SELECT 1 FROM student_test_attempts WHERE student_id=? AND test_id=?)
            """, (student_id, test_id, score, total_marks, student_id, test_id))
            cursor.execute("SELECT id FROM student_test_attempts WHERE student_id=? AND test_id=?", (student_id, test_id))
            attempt_id = cursor.fetchone()[0]
            remaining = score
            for question_id, answer, marks in questions:
                award = min(remaining, marks or 1)
                remaining = max(0, remaining - award)
                cursor.execute("""
                    INSERT INTO student_answers(attempt_id, student_id, test_id, question_id, submitted_answer, awarded_marks)
                    SELECT ?, ?, ?, ?, ?, ?
                    WHERE NOT EXISTS (SELECT 1 FROM student_answers WHERE attempt_id=? AND question_id=?)
                """, (attempt_id, student_id, test_id, question_id, answer, award, attempt_id, question_id))

    extra_jobs = [
        ("Quality Analyst", "Mindtree", "Testing", "Manual Testing, SQL, Communication Skills", "Validate application workflows and prepare quality reports."),
        ("Technical Support Associate", "HCL", "Support", "Networking, Communication Skills, Windows", "Support enterprise users with troubleshooting and documentation."),
        ("Junior Python Developer", "Zoho", "Software", "Python, SQL, APIs", "Build internal tools and data-driven application features."),
    ]
    for job in extra_jobs:
        cursor.execute("""
            INSERT INTO job_vacancies(title, company, domain, required_skills, description)
            SELECT ?, ?, ?, ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM job_vacancies WHERE title=? AND company=?)
        """, (*job, job[0], job[1]))

    cursor.execute("SELECT id, required_skills FROM job_vacancies ORDER BY id")
    jobs = cursor.fetchall()
    for student_id, _class_id in students[:50]:
        cursor.execute("SELECT skills FROM student_skill_profiles WHERE student_id=?", (student_id,))
        skill_row = cursor.fetchone()
        skills = skill_row[0] if skill_row else "Python, SQL, Communication Skills"
        for job_id, required_skills in jobs:
            match_percent, matched, missing = calculate_job_match(skills, required_skills)
            if match_percent >= 50:
                cursor.execute("""
                    INSERT INTO job_applications(student_id, job_id, match_percent, status, ai_reason)
                    SELECT ?, ?, ?, 'Applied', ?
                    WHERE NOT EXISTS (SELECT 1 FROM job_applications WHERE student_id=? AND job_id=?)
                """, (
                    student_id, job_id, match_percent,
                    f"Matched skills: {', '.join(matched) if matched else 'Core skills'}.",
                    student_id, job_id,
                ))

    cursor.execute("SELECT id, name FROM students WHERE class_id IS NOT NULL ORDER BY id LIMIT 18")
    doubt_students = cursor.fetchall()
    doubt_topics = [
        ("Machine Learning", "Model Evaluation", "How do precision and recall differ in classification?", "Medium"),
        ("Mobile Application Development", "Activity Lifecycle", "Why does onPause run before onStop in Android?", "High"),
        ("Database Management System", "Joins", "When should I use left join instead of inner join?", "Medium"),
        ("Computer Organization", "Instruction Cycle", "Can you explain fetch decode execute with an example?", "Low"),
        ("Data Structures", "Graph Traversal", "How do BFS and DFS differ in implementation?", "High"),
    ]
    for index, (student_id, student_name) in enumerate(doubt_students):
        subject, topic, question, priority = doubt_topics[index % len(doubt_topics)]
        room_code = f"ROOM-PRO-{student_id}-{index % len(doubt_topics)}"
        cursor.execute("""
            INSERT INTO doubts(student_id, subject, topic, question, priority, room_code)
            SELECT ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM doubts WHERE room_code=?)
        """, (student_id, subject, topic, question, priority, room_code, room_code))
        cursor.execute("""
            INSERT INTO doubt_messages(room_code, sender_type, sender_id, sender_name, message)
            SELECT ?, 'student', ?, ?, ?
            WHERE NOT EXISTS (SELECT 1 FROM doubt_messages WHERE room_code=? AND sender_id=?)
        """, (room_code, student_id, student_name, "I am reviewing this topic and need a clear explanation.", room_code, student_id))


def get_attendance_slots(cursor, class_id, attendance_date, faculty_id=None):
    day_name = get_day_name(attendance_date)
    params = [class_id, day_name]
    faculty_filter = ""
    if faculty_id:
        faculty_filter = " AND timetable.faculty_id=?"
        params.append(faculty_id)
    cursor.execute(f"""
        SELECT timetable.id, timetable.subject_name, timetable.start_time,
               timetable.end_time, timetable.faculty_id, faculty_accounts.name
        FROM timetable
        LEFT JOIN faculty_accounts ON timetable.faculty_id = faculty_accounts.id
        WHERE timetable.class_id=? AND timetable.day_name=?{faculty_filter}
        ORDER BY timetable.start_time
    """, params)
    slots = []
    for row in cursor.fetchall():
        period_key = get_period_key(row[2], row[3])
        slots.append({
            "id": row[0],
            "subject_name": row[1],
            "start_time": row[2],
            "end_time": row[3],
            "faculty_id": row[4],
            "faculty_name": row[5],
            "period_key": period_key,
            "label": build_period_label(row[2], row[3]),
        })
    return slots


def get_attendance_summaries(cursor, student_ids=None, class_ids=None):
    conditions = []
    params = []
    if student_ids is not None:
        if not student_ids:
            return {}
        placeholders = ",".join("?" for _ in student_ids)
        conditions.append(f"student_id IN ({placeholders})")
        params.extend(student_ids)
    if class_ids is not None:
        if not class_ids:
            return {}
        placeholders = ",".join("?" for _ in class_ids)
        conditions.append(f"class_id IN ({placeholders})")
        params.extend(class_ids)
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    cursor.execute(f"""
        SELECT student_id,
               SUM(CASE WHEN status='Present' THEN 1 ELSE 0 END) AS present_count,
               COUNT(*) AS total_count
        FROM student_attendance
        {where_clause}
        GROUP BY student_id
    """, params)
    summaries = {}
    for student_id, present_count, total_count in cursor.fetchall():
        present_count = present_count or 0
        total_count = total_count or 0
        summaries[student_id] = {
            "present": present_count,
            "total": total_count,
            "percent": round((present_count / total_count) * 100, 1) if total_count else 0,
        }
    return summaries


def refresh_student_attendance_counts(cursor, student_ids):
    student_ids = [student_id for student_id in student_ids if student_id]
    if not student_ids:
        return
    summaries = get_attendance_summaries(cursor, student_ids=student_ids)
    for student_id in student_ids:
        present_count = summaries.get(student_id, {}).get("present", 0)
        cursor.execute("UPDATE students SET attendance=? WHERE id=?", (present_count, student_id))


def save_profile_photo(uploaded_file):
    if not uploaded_file or not uploaded_file.filename:
        return None
    filename = secure_filename(uploaded_file.filename)
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        return None
    stamped_name = f"profile_{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{filename}"
    uploaded_file.save(os.path.join(UPLOAD_FOLDER, stamped_name))
    return stamped_name


def build_class_performance(cursor, classes, students_data, subject_names=None):
    if subject_names:
        normalized_subjects = [normalize_subject_name(subject) for subject in subject_names if normalize_subject_name(subject)]
        if normalized_subjects:
            placeholders = ",".join("?" for _ in normalized_subjects)
            cursor.execute(f"""
                SELECT student_test_attempts.student_id, tests.title, student_test_attempts.score,
                       student_test_attempts.total_questions, student_test_attempts.submitted_at
                FROM student_test_attempts
                INNER JOIN tests ON student_test_attempts.test_id = tests.id
                WHERE lower(trim(tests.subject_name)) IN ({placeholders})
                ORDER BY student_test_attempts.submitted_at DESC
            """, normalized_subjects)
        else:
            return []
    else:
        cursor.execute("""
            SELECT student_test_attempts.student_id, tests.title, student_test_attempts.score,
                   student_test_attempts.total_questions, student_test_attempts.submitted_at
            FROM student_test_attempts
            INNER JOIN tests ON student_test_attempts.test_id = tests.id
            ORDER BY student_test_attempts.submitted_at DESC
        """)
    attempt_rows = cursor.fetchall()
    attempts_by_student = {}
    for row in attempt_rows:
        attempts_by_student.setdefault(row[0], []).append(row)

    attendance_summaries = get_attendance_summaries(cursor, class_ids=[class_item[0] for class_item in classes])

    class_reports = []
    for class_id, class_name in classes:
        class_students = [student for student in students_data if student[5] == class_id]
        max_attendance = max((student[3] or 0 for student in class_students), default=0)
        student_reports = []
        for student in class_students:
            attempts = attempts_by_student.get(student[0], [])
            metrics = calculate_student_metrics(student, attempts, max_attendance, attendance_summaries.get(student[0]))
            student_reports.append({
                "id": student[0],
                "name": student[1],
                "department": student[2],
                "attendance": student[3],
                "class_name": student[6],
                "sem_number": student[7],
                "metrics": metrics,
                "attempts": attempts,
            })

        class_average_score = 0
        class_average_attendance = 0
        if student_reports:
            class_average_score = round(sum(report["metrics"]["overall_score"] for report in student_reports) / len(student_reports), 1)
            class_average_attendance = round(sum(report["metrics"]["attendance_percent"] for report in student_reports) / len(student_reports), 1)

        class_reports.append({
            "id": class_id,
            "name": class_name,
            "students": student_reports,
            "average_score": class_average_score,
            "average_attendance": class_average_attendance,
            "student_count": len(student_reports),
        })
    return class_reports


def get_faculty_assignments(faculty_id):
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT faculty_class_subjects.id, faculty_class_subjects.class_id,
               faculty_class_subjects.subject_name, classes.name
        FROM faculty_class_subjects
        LEFT JOIN classes ON faculty_class_subjects.class_id = classes.id
        WHERE faculty_class_subjects.faculty_id=?
        ORDER BY classes.name, faculty_class_subjects.subject_name
    """, (faculty_id,))
    assignments = cursor.fetchall()
    conn.close()
    return assignments


def get_faculty_class_ids(faculty_id):
    assignments = get_faculty_assignments(faculty_id)
    return [assignment[1] for assignment in assignments if assignment[1] is not None]


def redirect_back(default_path):
    return redirect(request.referrer or default_path)


def faculty_can_manage_test(cursor, test_id):
    cursor.execute("SELECT class_id FROM tests WHERE id=?", (test_id,))
    test = cursor.fetchone()
    if not test:
        return False
    return test[0] is None or test[0] in get_faculty_class_ids(session["faculty_id"])


def get_slot_by_key(slot_key):
    for slot in TIMETABLE_SLOTS:
        if slot["key"] == slot_key:
            return slot
    return None


def get_slot_by_times(start_time, end_time):
    for slot in TIMETABLE_SLOTS:
        if slot["kind"] == "class" and slot["start"] == start_time and slot["end"] == end_time:
            return slot
    return None


def get_admin_credentials(cursor):
    cursor.execute("SELECT username, password FROM admin_credentials WHERE id=1")
    credentials = cursor.fetchone()
    if credentials:
        return credentials
    return ("admin", "123")


def get_admin_user_accounts(cursor, account_type):
    if account_type == "faculty":
        cursor.execute("""
            SELECT id, name, department, username, password, primary_subject,
                   email, phone, address
            FROM faculty_accounts
            ORDER BY name
        """)
        return [
            {
                "id": row[0],
                "name": row[1] or "Faculty",
                "department": row[2] or "Not set",
                "username": row[3] or "Not set",
                "password": row[4] or "",
                "primary_subject": row[5] or "Not set",
                "email": row[6] or "",
                "phone": row[7] or "",
                "address": row[8] or "",
            }
            for row in cursor.fetchall()
        ]

    cursor.execute("""
        SELECT students.id, students.name, students.sem_number, students.password,
               students.department, classes.name, students.email, students.phone,
               students.address, students.attendance, students.fees_paid
        FROM students
        LEFT JOIN classes ON students.class_id = classes.id
        ORDER BY classes.name, students.name
    """)
    return [
        {
            "id": row[0],
            "name": row[1] or "Student",
            "username": row[2] or "Not set",
            "password": row[3] or "",
            "department": row[4] or "Not set",
            "class_name": row[5] or "Unassigned",
            "email": row[6] or "",
            "phone": row[7] or "",
            "address": row[8] or "",
            "attendance": row[9] or 0,
            "fees_paid": row[10] or 0,
        }
        for row in cursor.fetchall()
    ]


def create_tables():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS departments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS students(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        sem_number TEXT,
        department TEXT,
        attendance INTEGER,
        fees_paid INTEGER,
        password TEXT DEFAULT '',
        email TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        address TEXT DEFAULT '',
        photo_filename TEXT DEFAULT ''
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS events(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        date TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS classes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS faculty_profile(
        id INTEGER PRIMARY KEY CHECK (id = 1),
        name TEXT,
        department TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS faculty_accounts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        department TEXT,
        username TEXT UNIQUE,
        password TEXT,
        primary_subject TEXT,
        email TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        address TEXT DEFAULT '',
        photo_filename TEXT DEFAULT ''
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS faculty_class_subjects(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        faculty_id INTEGER,
        class_id INTEGER,
        subject_name TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS faculty_attendance(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        faculty_id INTEGER,
        attendance_date TEXT,
        status TEXT,
        UNIQUE(faculty_id, attendance_date)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS timetable(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        class_id INTEGER,
        faculty_id INTEGER,
        subject_name TEXT,
        day_name TEXT,
        start_time TEXT,
        end_time TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS timetable_profiles(
        class_id INTEGER PRIMARY KEY,
        program_name TEXT,
        semester_name TEXT,
        batch_name TEXT,
        effective_from TEXT,
        section_name TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notifications(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        message TEXT,
        class_id INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        content TEXT,
        file_name TEXT,
        subject_name TEXT,
        class_id INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tests(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        subject_name TEXT,
        class_id INTEGER,
        test_date TEXT,
        test_time TEXT,
        duration TEXT,
        end_time TEXT,
        is_published INTEGER DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS student_attendance(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        class_id INTEGER,
        timetable_id INTEGER,
        attendance_date TEXT,
        day_name TEXT,
        period_key TEXT,
        start_time TEXT,
        end_time TEXT,
        subject_name TEXT,
        status TEXT,
        marked_by_type TEXT,
        marked_by_id INTEGER,
        marked_at TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(student_id, class_id, attendance_date, start_time, end_time)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS test_questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        test_id INTEGER,
        question TEXT,
        answer TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS student_test_attempts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        test_id INTEGER,
        score INTEGER,
        total_questions INTEGER,
        submitted_at TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(student_id, test_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS student_answers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        attempt_id INTEGER,
        student_id INTEGER,
        test_id INTEGER,
        question_id INTEGER,
        submitted_answer TEXT,
        awarded_marks INTEGER,
        UNIQUE(attempt_id, question_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS admin_credentials(
        id INTEGER PRIMARY KEY CHECK (id = 1),
        username TEXT NOT NULL,
        password TEXT NOT NULL,
        email TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        photo_filename TEXT DEFAULT ''
    )
    """)

    cursor.execute("PRAGMA table_info(students)")
    student_columns = [column[1] for column in cursor.fetchall()]
    if "class_id" not in student_columns:
        cursor.execute("ALTER TABLE students ADD COLUMN class_id INTEGER")
    if "sem_number" not in student_columns:
        cursor.execute("ALTER TABLE students ADD COLUMN sem_number TEXT")
    if "password" not in student_columns:
        cursor.execute("ALTER TABLE students ADD COLUMN password TEXT DEFAULT ''")
    for column_name in ["email", "phone", "address", "photo_filename"]:
        if column_name not in student_columns:
            cursor.execute(f"ALTER TABLE students ADD COLUMN {column_name} TEXT DEFAULT ''")
    for column_name in ["guardian_name", "guardian_phone", "father_name", "father_phone"]:
        if column_name not in student_columns:
            cursor.execute(f"ALTER TABLE students ADD COLUMN {column_name} TEXT DEFAULT ''")
    sample_fathers = [
        ("Ramesh M", "9876543210"),
        ("Suresh K", "9876543211"),
        ("Mahesh G", "9876543212"),
        ("Prakash R", "9876543213"),
        ("Nagaraj S", "9876543214"),
    ]
    cursor.execute("""
        SELECT id
        FROM students
        WHERE COALESCE(TRIM(father_name), '') = ''
           OR COALESCE(TRIM(father_phone), '') = ''
        ORDER BY id
        LIMIT 80
    """)
    for index, (student_id,) in enumerate(cursor.fetchall()):
        father_name, father_phone = sample_fathers[index % len(sample_fathers)]
        cursor.execute("""
            UPDATE students
            SET father_name=?, father_phone=?
            WHERE id=?
        """, (father_name, father_phone, student_id))

    cursor.execute("PRAGMA table_info(faculty_accounts)")
    faculty_columns = [column[1] for column in cursor.fetchall()]
    for column_name in ["email", "phone", "address", "photo_filename"]:
        if column_name not in faculty_columns:
            cursor.execute(f"ALTER TABLE faculty_accounts ADD COLUMN {column_name} TEXT DEFAULT ''")

    cursor.execute("PRAGMA table_info(tests)")
    test_columns = [column[1] for column in cursor.fetchall()]
    if "is_published" not in test_columns:
        cursor.execute("ALTER TABLE tests ADD COLUMN is_published INTEGER DEFAULT 0")
    if "subject_name" not in test_columns:
        cursor.execute("ALTER TABLE tests ADD COLUMN subject_name TEXT")
    if "test_type" not in test_columns:
        cursor.execute("ALTER TABLE tests ADD COLUMN test_type TEXT DEFAULT 'Short Answer'")
    if "end_time" not in test_columns:
        cursor.execute("ALTER TABLE tests ADD COLUMN end_time TEXT")
    cursor.execute("SELECT id, test_date, test_time, duration FROM tests WHERE COALESCE(TRIM(end_time), '') = ''")
    for test_id, test_date, test_time, duration_value in cursor.fetchall():
        try:
            _, end_time, duration_minutes = get_test_window(test_date, test_time, duration_value)
        except (TypeError, ValueError):
            continue
        cursor.execute(
            "UPDATE tests SET end_time=?, duration=? WHERE id=?",
            (end_time.strftime("%H:%M"), f"{duration_minutes} minutes", test_id),
        )

    cursor.execute("PRAGMA table_info(admin_credentials)")
    admin_columns = [column[1] for column in cursor.fetchall()]
    for column_name in ["email", "phone", "photo_filename"]:
        if column_name not in admin_columns:
            cursor.execute(f"ALTER TABLE admin_credentials ADD COLUMN {column_name} TEXT DEFAULT ''")

    cursor.execute("PRAGMA table_info(test_questions)")
    question_columns = [column[1] for column in cursor.fetchall()]
    for column_name in ["option_a", "option_b", "option_c", "option_d"]:
        if column_name not in question_columns:
            cursor.execute(f"ALTER TABLE test_questions ADD COLUMN {column_name} TEXT")
    if "marks" not in question_columns:
        cursor.execute("ALTER TABLE test_questions ADD COLUMN marks INTEGER DEFAULT 1")

    cursor.execute("PRAGMA table_info(student_answers)")
    answer_columns = [column[1] for column in cursor.fetchall()]
    if "awarded_marks" not in answer_columns:
        cursor.execute("ALTER TABLE student_answers ADD COLUMN awarded_marks INTEGER")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS complaints(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        faculty_id INTEGER,
        complaint_type TEXT,
        message TEXT,
        status TEXT DEFAULT 'Open',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS wellness_score_history(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        score REAL,
        risk_level TEXT,
        suggestions TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS activity_logs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        activity_type TEXT,
        details TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doubts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        subject TEXT,
        topic TEXT,
        question TEXT,
        priority TEXT,
        room_code TEXT,
        status TEXT DEFAULT 'Open',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doubt_matches(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doubt_id INTEGER,
        matched_doubt_id INTEGER,
        similarity_score REAL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doubt_messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_code TEXT,
        sender_type TEXT,
        sender_id INTEGER,
        sender_name TEXT,
        message TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS voice_history(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_type TEXT,
        user_id INTEGER,
        command_text TEXT,
        predicted_intent TEXT,
        target_url TEXT,
        confidence REAL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS command_patterns(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phrase TEXT UNIQUE,
        intent TEXT,
        usage_count INTEGER DEFAULT 1,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS assistant_predictions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_type TEXT,
        user_id INTEGER,
        prompt TEXT,
        response TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS navigation_logs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_type TEXT,
        user_id INTEGER,
        module_name TEXT,
        target_url TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS assistant_analytics(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        metric_name TEXT,
        metric_value REAL,
        metric_label TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS job_vacancies(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        company TEXT,
        domain TEXT,
        required_skills TEXT,
        description TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS student_skill_profiles(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER UNIQUE,
        usn TEXT,
        cgpa REAL,
        skills TEXT,
        subject_marks TEXT,
        certifications TEXT,
        readiness_score REAL,
        ai_analysis TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS job_applications(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        job_id INTEGER,
        match_percent REAL,
        status TEXT,
        ai_reason TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    sample_jobs = [
        ("Software Developer", "Infosys", "Software", "Python, SQL, Data Structures, Communication Skills", "Build backend and automation tools for enterprise applications."),
        ("Frontend Developer", "TCS", "Web", "HTML, CSS, JavaScript, ReactJS", "Create responsive user interfaces for client platforms."),
        ("Data Analyst", "Deloitte", "Analytics", "Python, Excel, Power BI, SQL", "Analyze business data and create dashboards."),
        ("Cybersecurity Intern", "Wipro", "Security", "Networking, Linux, Cybersecurity Basics", "Assist security teams with monitoring and basic audits."),
        ("AI/ML Intern", "Accenture", "AI", "Python, Machine Learning, Statistics, Pandas", "Support machine learning experiments and model evaluation."),
        ("UI/UX Designer", "Cognizant", "Design", "Figma, UI Design, Creativity, Wireframing", "Design user flows and polished interface mockups."),
        ("Cloud Engineer", "IBM", "Cloud", "AWS, Linux, Cloud Computing, DevOps Basics", "Support cloud infrastructure and deployment workflows."),
        ("Backend Developer", "Capgemini", "Backend", "Java, Spring Boot, MySQL, APIs", "Develop APIs and server-side features."),
    ]
    for job in sample_jobs:
        cursor.execute("""
            INSERT INTO job_vacancies(title, company, domain, required_skills, description)
            SELECT ?, ?, ?, ?, ?
            WHERE NOT EXISTS (
                SELECT 1 FROM job_vacancies WHERE title=? AND company=?
            )
        """, (*job, job[0], job[1]))

    cursor.execute("SELECT id, name, department, sem_number, attendance FROM students ORDER BY id LIMIT 24")
    demo_students = cursor.fetchall()
    skill_sets = [
        ("Python, SQL, Data Structures, Communication Skills, Power BI", 8.7, 88, "Python Advanced, SQL Basics", "Student is strong in Python and SQL. Eligible for Data Analyst roles."),
        ("HTML, CSS, JavaScript, Figma, UI Design", 8.1, 76, "Frontend Basics, UI Workshop", "Good frontend profile. Missing ReactJS skill for Frontend jobs."),
        ("Python, Machine Learning, Statistics, Pandas", 8.9, 91, "ML Bootcamp, Pandas", "Strong AI/ML readiness. Eligible for AI/ML Intern roles."),
        ("Java, MySQL, APIs", 7.4, 64, "Java Foundation", "Average backend readiness. Needs Spring Boot and communication improvement."),
        ("Networking, Linux, Cybersecurity Basics", 7.8, 72, "Linux Essentials", "Eligible for Cybersecurity Intern roles with good networking basics."),
        ("Excel, SQL, Communication Skills", 6.9, 58, "Excel Analytics", "Needs improvement in Python and Power BI for analyst roles."),
    ]
    for index, student in enumerate(demo_students):
        skills, cgpa, readiness, certs, analysis = skill_sets[index % len(skill_sets)]
        marks = {
            "Python": 82 + (index % 12),
            "DBMS": 68 + (index % 20),
            "Web": 74 + (index % 18),
            "AI": 55 + (index % 35),
        }
        cursor.execute("""
            INSERT INTO student_skill_profiles(student_id, usn, cgpa, skills, subject_marks, certifications, readiness_score, ai_analysis)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id) DO NOTHING
        """, (student[0], f"USN{student[0]:04d}", cgpa, skills, json.dumps(marks), certs, readiness, analysis))

    cursor.execute("DELETE FROM job_applications WHERE status IN ('Eligible', 'Partial Match', 'Rejected')")

    cursor.execute("PRAGMA table_info(notes)")
    note_columns = [column[1] for column in cursor.fetchall()]
    if "resource_type" not in note_columns:
        cursor.execute("ALTER TABLE notes ADD COLUMN resource_type TEXT DEFAULT 'Notes'")
    if "subject_name" not in note_columns:
        cursor.execute("ALTER TABLE notes ADD COLUMN subject_name TEXT")

    cursor.execute("""
        INSERT OR IGNORE INTO departments(name)
        SELECT DISTINCT trim(department)
        FROM students
        WHERE trim(COALESCE(department, '')) != ''
    """)
    cursor.execute("""
        INSERT OR IGNORE INTO departments(name)
        SELECT DISTINCT trim(department)
        FROM faculty_accounts
        WHERE trim(COALESCE(department, '')) != ''
    """)

    cursor.execute("SELECT COUNT(*) FROM admin_credentials")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO admin_credentials(id, username, password) VALUES (1, ?, ?)",
            ("admin", "123"),
        )

    cursor.execute("SELECT COUNT(*) FROM faculty_profile")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO faculty_profile(id, name, department) VALUES (1, ?, ?)",
            ("Faculty", "Department"),
        )

    seed_sample_attendance_data(cursor)
    seed_professional_application_data(cursor)
    seed_academic_demo_activity(cursor)

    conn.commit()
    conn.close()


create_tables()


@app.route("/")
def login():
    if admin_required():
        return redirect("/admin_dashboard")
    if faculty_required():
        return redirect("/dashboard")
    if student_required():
        return redirect("/student_dashboard")

    return render_template("login.html")


@app.route("/faculty_login", methods=["GET", "POST"])
def faculty_login():
    if admin_required():
        return redirect("/admin_dashboard")
    if faculty_required():
        return redirect("/dashboard")
    if student_required():
        return redirect("/student_dashboard")

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, department, username, primary_subject
            FROM faculty_accounts
            WHERE lower(username)=lower(?) AND password=?
        """, (username, password))
        faculty = cursor.fetchone()
        conn.close()

        if faculty:
            session["user"] = faculty[1]
            session["user_type"] = "faculty"
            session["faculty_id"] = faculty[0]
            return redirect("/dashboard")

        return render_template("faculty_login.html", error="Invalid Username or Password")

    return render_template("faculty_login.html")


@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():
    if admin_required():
        return redirect("/admin_dashboard")
    if faculty_required():
        return redirect("/dashboard")
    if student_required():
        return redirect("/student_dashboard")

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        conn = connect_db()
        cursor = conn.cursor()
        admin_username, admin_password = get_admin_credentials(cursor)
        conn.close()

        if username == admin_username and password == admin_password:
            session["user"] = "Admin"
            session["user_type"] = "admin"
            return redirect("/admin_dashboard")

        return render_template("admin_login.html", error="Invalid Username or Password")

    return render_template("admin_login.html")


@app.route("/student_login", methods=["GET", "POST"])
def student_login():
    if admin_required():
        return redirect("/admin_dashboard")
    if faculty_required():
        return redirect("/dashboard")
    if student_required():
        return redirect("/student_dashboard")

    if request.method == "POST":
        sem_number = request.form.get("sem_number")
        name = request.form.get("name")
        password = request.form.get("password", "")

        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, password
            FROM students
            WHERE lower(sem_number)=lower(?) AND lower(name)=lower(?)
        """, (sem_number, name))
        student = cursor.fetchone()
        conn.close()

        if student and ((student[2] or "") == password or not (student[2] or "").strip()):
            session["user"] = student[1]
            session["user_type"] = "student"
            session["student_id"] = student[0]
            return redirect("/student_dashboard")

        return render_template("student_login.html", error="Invalid Semester, Name, or Password")

    return render_template("student_login.html")


@app.route("/forgot_password/<user_type>", methods=["GET", "POST"])
def forgot_password(user_type):
    if user_type not in {"admin", "faculty", "student"}:
        return redirect("/")

    error = None
    success = None

    if request.method == "POST":
        new_password = request.form.get("new_password", "").strip()
        if not new_password:
            error = "Please enter a new password."
        else:
            conn = connect_db()
            cursor = conn.cursor()

            if user_type == "admin":
                cursor.execute("""
                    UPDATE admin_credentials
                    SET password=?
                    WHERE id=1
                """, (new_password,))
                success = "Admin password updated successfully."
            elif user_type == "faculty":
                username = request.form.get("username", "").strip()
                cursor.execute("""
                    UPDATE faculty_accounts
                    SET password=?
                    WHERE lower(username)=lower(?)
                """, (new_password, username))
                if cursor.rowcount == 0:
                    error = "Faculty username not found."
                else:
                    success = "Faculty password updated successfully."
            else:
                sem_number = request.form.get("sem_number", "").strip()
                name = request.form.get("name", "").strip()
                cursor.execute("""
                    UPDATE students
                    SET password=?
                    WHERE lower(sem_number)=lower(?) AND lower(name)=lower(?)
                """, (new_password, sem_number, name))
                if cursor.rowcount == 0:
                    error = "Student record not found."
                else:
                    success = "Student password updated successfully."

            if success:
                conn.commit()
            conn.close()

    return render_template(
        "forgot_password.html",
        user_type=user_type,
        error=error,
        success=success,
    )


@app.route("/dashboard")
def dashboard():
    if not faculty_required():
        return redirect("/")

    faculty_id = session["faculty_id"]
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM students")
    total_students = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM classes")
    total_classes = cursor.fetchone()[0]
    cursor.execute("""
        SELECT name, department, username, primary_subject, photo_filename
        FROM faculty_accounts
        WHERE id=?
    """, (faculty_id,))
    faculty = cursor.fetchone()
    class_ids = get_faculty_class_ids(faculty_id)
    if class_ids:
        placeholders = ",".join("?" for _ in class_ids)
        cursor.execute(f"""
            SELECT notifications.id, notifications.title, notifications.message,
                   notifications.created_at, classes.name
            FROM notifications
            LEFT JOIN classes ON notifications.class_id = classes.id
            WHERE notifications.class_id IS NULL OR notifications.class_id IN ({placeholders})
            ORDER BY notifications.id DESC
            LIMIT 5
        """, class_ids)
        notifications = cursor.fetchall()
        cursor.execute(f"""
            SELECT id, name FROM classes
            WHERE id IN ({placeholders})
            ORDER BY name
        """, class_ids)
        classes = cursor.fetchall()
    else:
        notifications = []
        classes = []

    cursor.execute("""
        SELECT faculty_class_subjects.subject_name, classes.name
        FROM faculty_class_subjects
        LEFT JOIN classes ON faculty_class_subjects.class_id = classes.id
        WHERE faculty_class_subjects.faculty_id=?
        ORDER BY classes.name, faculty_class_subjects.subject_name
    """, (faculty_id,))
    assignments = cursor.fetchall()
    assigned_subject_names = [assignment[0] for assignment in assignments]
    cursor.execute("""
        SELECT timetable.day_name, timetable.start_time, timetable.end_time,
               timetable.subject_name, classes.name
        FROM timetable
        LEFT JOIN classes ON timetable.class_id = classes.id
        WHERE timetable.faculty_id=?
        ORDER BY CASE timetable.day_name
            WHEN 'Monday' THEN 1
            WHEN 'Tuesday' THEN 2
            WHEN 'Wednesday' THEN 3
            WHEN 'Thursday' THEN 4
            WHEN 'Friday' THEN 5
            WHEN 'Saturday' THEN 6
            WHEN 'Sunday' THEN 7
            ELSE 8
        END, timetable.start_time
    """, (faculty_id,))
    timetable_rows = cursor.fetchall()
    cursor.execute("""
        SELECT attendance_date, status
        FROM faculty_attendance
        WHERE faculty_id=?
        ORDER BY attendance_date DESC
        LIMIT 5
    """, (faculty_id,))
    attendance_rows = cursor.fetchall()
    if class_ids:
        subject_reports = build_class_performance(cursor, classes, students_data=[], subject_names=assigned_subject_names)
        placeholders = ",".join("?" for _ in class_ids)
        cursor.execute(f"""
            SELECT students.id, students.name, students.department, students.attendance,
                   students.fees_paid, students.class_id, classes.name, students.sem_number
            FROM students
            LEFT JOIN classes ON students.class_id = classes.id
            WHERE students.class_id IN ({placeholders})
            ORDER BY classes.name, students.name
        """, class_ids)
        subject_reports = build_class_performance(cursor, classes, cursor.fetchall(), assigned_subject_names)
    else:
        subject_reports = []
    conn.close()

    return render_template(
        "dashboard.html",
        total=total_students,
        total_classes=total_classes,
        faculty=faculty,
        classes=classes,
        notifications=notifications,
        assignments=assignments,
        timetable_rows=timetable_rows,
        attendance_rows=attendance_rows,
        subject_reports=subject_reports,
    )


@app.route("/admin_dashboard")
def admin_dashboard():
    if not admin_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT username, photo_filename FROM admin_credentials WHERE id=1")
    admin_profile = cursor.fetchone()
    cursor.execute("SELECT id, name FROM departments ORDER BY name")
    departments = cursor.fetchall()
    cursor.execute("SELECT id, name FROM classes ORDER BY name")
    classes = cursor.fetchall()
    cursor.execute("""
        SELECT id, name, department, username, primary_subject
        FROM faculty_accounts
        ORDER BY name
    """)
    faculty_list = cursor.fetchall()
    cursor.execute("""
        SELECT faculty_class_subjects.id, faculty_accounts.name, classes.name, faculty_class_subjects.subject_name
        FROM faculty_class_subjects
        LEFT JOIN faculty_accounts ON faculty_class_subjects.faculty_id = faculty_accounts.id
        LEFT JOIN classes ON faculty_class_subjects.class_id = classes.id
        ORDER BY faculty_accounts.name, classes.name, faculty_class_subjects.subject_name
    """)
    assignments = cursor.fetchall()
    cursor.execute("""
        SELECT faculty_attendance.id, faculty_accounts.name, faculty_attendance.attendance_date,
               faculty_attendance.status, faculty_accounts.department
        FROM faculty_attendance
        LEFT JOIN faculty_accounts ON faculty_attendance.faculty_id = faculty_accounts.id
        ORDER BY faculty_attendance.attendance_date DESC, faculty_accounts.name
    """)
    faculty_attendance_rows = cursor.fetchall()
    cursor.execute("""
        SELECT timetable.id, classes.name, faculty_accounts.name, timetable.subject_name,
               timetable.day_name, timetable.start_time, timetable.end_time
        FROM timetable
        LEFT JOIN classes ON timetable.class_id = classes.id
        LEFT JOIN faculty_accounts ON timetable.faculty_id = faculty_accounts.id
        ORDER BY CASE timetable.day_name
            WHEN 'Monday' THEN 1
            WHEN 'Tuesday' THEN 2
            WHEN 'Wednesday' THEN 3
            WHEN 'Thursday' THEN 4
            WHEN 'Friday' THEN 5
            WHEN 'Saturday' THEN 6
            WHEN 'Sunday' THEN 7
            ELSE 8
        END, timetable.start_time
    """)
    timetable_rows = cursor.fetchall()
    cursor.execute("""
        SELECT students.id, students.name, students.department, students.attendance,
               students.fees_paid, students.class_id, classes.name, students.sem_number
        FROM students
        LEFT JOIN classes ON students.class_id = classes.id
        WHERE students.class_id IS NOT NULL
        ORDER BY classes.name, students.name
    """)
    students_data = cursor.fetchall()
    cursor.execute("""
        SELECT student_test_attempts.student_id, student_test_attempts.score,
               student_test_attempts.total_questions
        FROM student_test_attempts
    """)
    attempt_rows = cursor.fetchall()
    attendance_summaries = get_attendance_summaries(cursor, student_ids=[student[0] for student in students_data])
    at_risk_students = []
    for student in students_data:
        wellness = calculate_wellness_for_student(cursor, student[0], student[5])
        if wellness["level"] != "Healthy":
            at_risk_students.append({
                "id": student[0],
                "name": student[1],
                "class_name": student[6] or "Unassigned",
                "score": wellness["score"],
                "level": wellness["level"],
                "color": wellness["color"],
                "attendance": wellness["attendance_percent"],
                "tests": wellness["average_percent"],
            })
    at_risk_students.sort(key=lambda item: item["score"])
    cursor.execute("""
        SELECT complaints.id, students.name, complaints.complaint_type, complaints.message,
               complaints.status, complaints.created_at, faculty_accounts.name
        FROM complaints
        LEFT JOIN students ON complaints.student_id = students.id
        LEFT JOIN faculty_accounts ON complaints.faculty_id = faculty_accounts.id
        ORDER BY complaints.id DESC
        LIMIT 8
    """)
    complaints = cursor.fetchall()
    cursor.execute("""
        SELECT subject, topic, COUNT(*) as total
        FROM doubts
        GROUP BY lower(subject), lower(topic)
        ORDER BY total DESC
        LIMIT 6
    """)
    doubt_analytics = cursor.fetchall()
    conn.close()

    attempts_by_student = {}
    for attempt in attempt_rows:
        attempts_by_student.setdefault(attempt[0], []).append((None, attempt[1], attempt[2]))

    class_progress = []
    for class_id, class_name in classes:
        class_students = [student for student in students_data if student[5] == class_id]
        max_attendance = max((student[3] or 0 for student in class_students), default=0)
        student_metrics = [
            calculate_student_metrics(
                student,
                attempts_by_student.get(student[0], []),
                max_attendance,
                attendance_summaries.get(student[0]),
            )
            for student in class_students
        ]
        average_attendance = round(
            sum(metric["attendance_percent"] for metric in student_metrics) / len(student_metrics),
            1
        ) if student_metrics else 0
        average_tests = round(
            sum(metric["average_test_percent"] for metric in student_metrics) / len(student_metrics),
            1
        ) if student_metrics else 0
        fees_percent = round(
            (sum(1 for student in class_students if student[4] == 1) / len(class_students)) * 100,
            1
        ) if class_students else 0
        progress = round((average_attendance * 0.35) + (average_tests * 0.45) + (fees_percent * 0.2), 1)
        class_progress.append({
            "id": class_id,
            "name": class_name,
            "student_count": len(class_students),
            "attendance": average_attendance,
            "tests": average_tests,
            "fees": fees_percent,
            "progress": progress,
        })

    return render_template(
        "admin_dashboard.html",
        classes=classes,
        faculty_list=faculty_list,
        assignments=assignments,
        faculty_attendance_rows=faculty_attendance_rows,
        timetable_rows=timetable_rows,
        class_progress=class_progress,
        admin_profile=admin_profile,
        at_risk_students=at_risk_students[:8],
        complaints=complaints,
        doubt_analytics=doubt_analytics,
    )


@app.route("/admin_users")
def admin_users():
    if not admin_required():
        return redirect("/")

    account_type = request.args.get("type", "student").strip().lower()
    if account_type not in {"student", "faculty"}:
        account_type = "student"
    selected_user_id = request.args.get("id", type=int)

    conn = connect_db()
    cursor = conn.cursor()
    accounts = get_admin_user_accounts(cursor, account_type)
    conn.close()

    selected_account = None
    if selected_user_id:
        selected_account = next(
            (account for account in accounts if account["id"] == selected_user_id),
            None,
        )

    success_messages = {
        "password_reset": "Password reset successfully.",
    }
    error_messages = {
        "empty_password": "Please enter a new password.",
        "missing_account": "Please select a valid account.",
        "not_found": "Account not found.",
    }

    return render_template(
        "admin_users.html",
        account_type=account_type,
        accounts=accounts,
        selected_account=selected_account,
        success=success_messages.get(request.args.get("success")),
        error=error_messages.get(request.args.get("error")),
    )


@app.route("/admin_users/reset_password", methods=["POST"])
def admin_reset_user_password():
    if not admin_required():
        return redirect("/")

    account_type = request.form.get("account_type", "").strip().lower()
    user_id = request.form.get("user_id", type=int)
    new_password = request.form.get("new_password", "").strip()

    if account_type not in {"student", "faculty"} or not user_id:
        return redirect("/admin_users?error=missing_account")
    if not new_password:
        return redirect(f"/admin_users?type={account_type}&id={user_id}&error=empty_password")

    conn = connect_db()
    cursor = conn.cursor()
    if account_type == "faculty":
        cursor.execute("UPDATE faculty_accounts SET password=? WHERE id=?", (new_password, user_id))
    else:
        cursor.execute("UPDATE students SET password=? WHERE id=?", (new_password, user_id))
    updated_count = cursor.rowcount
    conn.commit()
    conn.close()

    if updated_count == 0:
        return redirect(f"/admin_users?type={account_type}&error=not_found")
    return redirect(f"/admin_users?type={account_type}&id={user_id}&success=password_reset")


@app.route("/faculty_subjects")
def faculty_subjects():
    if not faculty_required():
        return redirect("/")
    assignments = get_faculty_assignments(session["faculty_id"])
    selected_assignment_id = request.args.get("assignment_id", type=int)
    selected_assignment = None
    subject_report = None

    if selected_assignment_id:
        selected_assignment = next(
            (assignment for assignment in assignments if assignment[0] == selected_assignment_id),
            None,
        )

    if selected_assignment:
        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, department, sem_number, phone, guardian_name, guardian_phone, father_name, father_phone
            FROM students
            WHERE class_id=?
            ORDER BY name
        """, (selected_assignment[1],))
        subject_students = cursor.fetchall()
        student_ids = [student[0] for student in subject_students]
        attempts_by_student = {}
        if student_ids:
            placeholders = ",".join("?" for _ in student_ids)
            params = [selected_assignment[1], selected_assignment[2], *student_ids]
            cursor.execute(f"""
                SELECT student_test_attempts.student_id, tests.title,
                       student_test_attempts.score, student_test_attempts.total_questions,
                       student_test_attempts.submitted_at
                FROM student_test_attempts
                INNER JOIN tests ON student_test_attempts.test_id = tests.id
                WHERE (tests.class_id=? OR tests.class_id IS NULL)
                  AND lower(trim(tests.subject_name))=lower(trim(?))
                  AND student_test_attempts.student_id IN ({placeholders})
                ORDER BY student_test_attempts.submitted_at DESC
            """, params)
            for row in cursor.fetchall():
                attempts_by_student.setdefault(row[0], []).append(row)
        conn.close()

        report_students = []
        percent_values = []
        for student in subject_students:
            attempts = attempts_by_student.get(student[0], [])
            total_percent = 0
            for attempt in attempts:
                if attempt[3]:
                    total_percent += (attempt[2] / attempt[3]) * 100
            average_percent = round(total_percent / len(attempts), 1) if attempts else 0
            if attempts:
                percent_values.append(average_percent)
            report_students.append({
                "id": student[0],
                "name": student[1],
                "department": student[2],
                "sem_number": student[3],
                "phone": student[4],
                "guardian_name": student[5] or student[7] or "",
                "guardian_phone": student[6] or student[8] or "",
                "attempt_count": len(attempts),
                "average_percent": average_percent,
                "attempts": attempts,
            })
        subject_report = {
            "subject_name": selected_assignment[2],
            "class_name": selected_assignment[3],
            "student_count": len(report_students),
            "class_average": round(sum(percent_values) / len(percent_values), 1) if percent_values else 0,
            "students": report_students,
        }

    return render_template(
        "faculty_subjects.html",
        assignments=assignments,
        selected_assignment_id=selected_assignment_id,
        subject_report=subject_report,
    )


@app.route("/faculty_timetable")
def faculty_timetable():
    if not faculty_required():
        return redirect("/")
    selected_day = request.args.get("day") or datetime.now().strftime("%A")
    if selected_day not in TIMETABLE_DAYS:
        selected_day = datetime.now().strftime("%A")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT timetable.day_name, timetable.start_time, timetable.end_time,
               timetable.subject_name, classes.name
        FROM timetable
        LEFT JOIN classes ON timetable.class_id = classes.id
        WHERE timetable.faculty_id=?
        ORDER BY CASE timetable.day_name
            WHEN 'Monday' THEN 1 WHEN 'Tuesday' THEN 2 WHEN 'Wednesday' THEN 3
            WHEN 'Thursday' THEN 4 WHEN 'Friday' THEN 5 WHEN 'Saturday' THEN 6
            ELSE 8 END, timetable.start_time
    """, (session["faculty_id"],))
    timetable_rows = cursor.fetchall()
    today_rows = [row for row in timetable_rows if row[0] == selected_day]
    conn.close()
    return render_template(
        "faculty_timetable.html",
        timetable_rows=timetable_rows,
        today_rows=today_rows,
        selected_day=selected_day,
        days=TIMETABLE_DAYS,
    )


@app.route("/faculty_attendance")
def faculty_attendance():
    if not faculty_required():
        return redirect("/")
    selected_month = request.args.get("month") or datetime.now().strftime("%Y-%m")
    selected_date = request.args.get("date", "").strip()
    semester = request.args.get("semester", "current")
    if semester not in {"current", "previous", "overall"}:
        semester = "current"
    previous_month = shift_month(selected_month, -1)
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT name, department FROM faculty_accounts WHERE id=?", (session["faculty_id"],))
    faculty = cursor.fetchone()
    cursor.execute("""
        SELECT attendance_date, status
        FROM faculty_attendance
        WHERE faculty_id=?
        ORDER BY attendance_date DESC
    """, (session["faculty_id"],))
    all_rows = cursor.fetchall()
    current_rows = filter_rows_by_month(all_rows, selected_month)
    previous_rows = filter_rows_by_month(all_rows, selected_month if semester == "previous" else previous_month)
    if semester == "previous":
        attendance_rows = current_rows
    elif semester == "overall":
        attendance_rows = all_rows
    else:
        attendance_rows = current_rows
    attendance_view = build_faculty_attendance_view(attendance_rows, selected_month, selected_date, semester)
    summary = attendance_view["subjects"][0]
    semester_stats = {
        "current": attendance_percent_from_rows(current_rows, 1),
        "previous": attendance_percent_from_rows(previous_rows, 1),
        "overall": attendance_percent_from_rows(all_rows, 1),
    }
    conn.close()
    return render_template(
        "faculty_attendance.html",
        attendance_rows=attendance_rows,
        attendance_view=attendance_view,
        summary=summary,
        faculty=faculty,
        active_tab=request.args.get("tab", "summary"),
        selected_month=selected_month,
        previous_month=previous_month,
        selected_date=selected_date,
        semester=semester,
        semester_stats=semester_stats,
    )


@app.route("/faculty_attendance_report")
def faculty_attendance_report():
    if not faculty_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT attendance_date, status
        FROM faculty_attendance
        WHERE faculty_id=?
        ORDER BY attendance_date DESC
    """, (session["faculty_id"],))
    rows = [["Date", "Attendance Status"]]
    rows.extend(cursor.fetchall())
    conn.close()
    return build_xlsx_response(rows, "faculty_attendance_report.xlsx")


@app.route("/faculty_student/<int:student_id>")
def faculty_student_detail(student_id):
    if not faculty_required():
        return redirect("/")
    class_ids = get_faculty_class_ids(session["faculty_id"])
    if not class_ids:
        return redirect("/faculty_subjects")
    placeholders = ",".join("?" for _ in class_ids)
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute(f"""
        SELECT students.id, students.name, students.department, students.sem_number, classes.name,
               students.email, students.phone, students.address, students.guardian_name, students.guardian_phone,
               students.father_name, students.father_phone, students.photo_filename, students.class_id
        FROM students
        LEFT JOIN classes ON students.class_id = classes.id
        WHERE students.id=? AND students.class_id IN ({placeholders})
    """, [student_id, *class_ids])
    student = cursor.fetchone()
    if not student:
        conn.close()
        return redirect("/faculty_subjects")
    subject_progress = get_student_subject_progress(cursor, student_id)
    wellness = calculate_wellness_for_student(cursor, student_id, student[13])
    conn.close()
    return render_template("faculty_student_detail.html", student=student, subject_progress=subject_progress, wellness=wellness)


@app.route("/complaint_hod/<int:student_id>", methods=["POST"])
def complaint_hod(student_id):
    if not faculty_required():
        return redirect("/")
    message = request.form.get("message", "").strip() or "Please review this student concern."
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT name, class_id FROM students WHERE id=?", (student_id,))
    student = cursor.fetchone()
    if not student or student[1] not in get_faculty_class_ids(session["faculty_id"]):
        conn.close()
        return redirect("/faculty_subjects")
    cursor.execute("""
        INSERT INTO complaints(student_id, faculty_id, complaint_type, message)
        VALUES (?, ?, 'HOD', ?)
    """, (student_id, session["faculty_id"], message))
    cursor.execute("""
        INSERT INTO notifications(title, message, class_id)
        VALUES (?, ?, NULL)
    """, ("HOD Complaint", f"{student[0]}: {message}"))
    conn.commit()
    conn.close()
    return redirect(f"/faculty_student/{student_id}?complaint=hod_sent")


@app.route("/complaint_parent/<int:student_id>", methods=["POST"])
def complaint_parent(student_id):
    if not faculty_required():
        return redirect("/")
    message = request.form.get("message", "").strip() or "Please contact the college mentor regarding your ward's academic progress."
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name, class_id, guardian_phone, father_phone, phone
        FROM students
        WHERE id=?
    """, (student_id,))
    student = cursor.fetchone()
    if not student or student[1] not in get_faculty_class_ids(session["faculty_id"]):
        conn.close()
        return redirect("/faculty_subjects")
    phone = "".join(ch for ch in (student[3] or "") if ch.isdigit())
    cursor.execute("""
        INSERT INTO complaints(student_id, faculty_id, complaint_type, message)
        VALUES (?, ?, 'Parent', ?)
    """, (student_id, session["faculty_id"], message))
    conn.commit()
    conn.close()
    if not phone:
        return redirect(f"/faculty_student/{student_id}?complaint=no_father_phone")
    return redirect(f"https://wa.me/{phone}?text={quote_plus(message)}")


@app.route("/faculty_profile")
def faculty_profile():
    if not faculty_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name, department, username, primary_subject, email, phone, address, photo_filename
        FROM faculty_accounts
        WHERE id=?
    """, (session["faculty_id"],))
    faculty = cursor.fetchone()
    cursor.execute("SELECT id, name FROM departments ORDER BY name")
    departments = cursor.fetchall()
    conn.close()
    return render_template("faculty_profile.html", faculty=faculty, departments=departments)


@app.route("/profile")
def profile():
    if faculty_required():
        return faculty_profile()
    if admin_required():
        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("SELECT username, email, phone, photo_filename FROM admin_credentials WHERE id=1")
        admin = cursor.fetchone()
        conn.close()
        return render_template("profile.html", profile_type="Admin", profile=admin)
    if student_required():
        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT students.name, students.department, students.sem_number, classes.name,
                   students.email, students.phone, students.address, students.photo_filename,
                   students.guardian_name, students.guardian_phone, students.father_name, students.father_phone
            FROM students
            LEFT JOIN classes ON students.class_id = classes.id
            WHERE students.id=?
        """, (session["student_id"],))
        student = cursor.fetchone()
        conn.close()
        return render_template("profile.html", profile_type="Student", profile=student)
    return redirect("/")


@app.route("/create_class")
def create_class():
    if not admin_required() and not faculty_required():
        return redirect("/")

    selected_class_id = request.args.get("class_id", type=int)
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM departments ORDER BY name")
    departments = cursor.fetchall()
    if admin_required():
        cursor.execute("SELECT id, name FROM classes ORDER BY name")
        classes = cursor.fetchall()
        if selected_class_id and selected_class_id not in [class_item[0] for class_item in classes]:
            selected_class_id = None
        if selected_class_id:
            cursor.execute("""
                SELECT students.id, students.name, students.department, students.attendance,
                       students.fees_paid, students.class_id, classes.name, students.sem_number,
                       students.phone, students.guardian_name, students.guardian_phone,
                       students.father_name, students.father_phone
                FROM students
                LEFT JOIN classes ON students.class_id = classes.id
                WHERE students.class_id=?
                ORDER BY classes.name, students.name
            """, (selected_class_id,))
            data = cursor.fetchall()
        else:
            data = []
    else:
        class_ids = get_faculty_class_ids(session["faculty_id"])
        if class_ids:
            placeholders = ",".join("?" for _ in class_ids)
            cursor.execute(f"SELECT id, name FROM classes WHERE id IN ({placeholders}) ORDER BY name", class_ids)
            classes = cursor.fetchall()
            if selected_class_id and selected_class_id in class_ids:
                cursor.execute("""
                    SELECT students.id, students.name, students.department, students.attendance,
                           students.fees_paid, students.class_id, classes.name, students.sem_number,
                           students.phone, students.guardian_name, students.guardian_phone,
                           students.father_name, students.father_phone
                    FROM students
                    LEFT JOIN classes ON students.class_id = classes.id
                    WHERE students.class_id=?
                    ORDER BY classes.name, students.name
                """, (selected_class_id,))
                data = cursor.fetchall()
            else:
                selected_class_id = None
                data = []
        else:
            classes = []
            data = []
    conn.close()

    grouped_students = []
    for class_id, class_name in classes:
        if selected_class_id and class_id != selected_class_id:
            continue
        if not selected_class_id:
            continue
        grouped_students.append({
            "id": class_id,
            "name": class_name,
            "students": [student for student in data if student[5] == class_id],
        })

    return render_template(
        "create_class.html",
        classes=classes,
        departments=departments,
        grouped_students=grouped_students,
        selected_class_id=selected_class_id,
    )


@app.route("/faculty_management")
def faculty_management():
    if not admin_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM departments ORDER BY name")
    departments = cursor.fetchall()
    cursor.execute("SELECT id, name FROM classes ORDER BY name")
    classes = cursor.fetchall()
    cursor.execute("""
        SELECT id, name, department, username, primary_subject
        FROM faculty_accounts
        ORDER BY name
    """)
    faculty_list = cursor.fetchall()
    cursor.execute("""
        SELECT faculty_class_subjects.id, faculty_accounts.name, classes.name, faculty_class_subjects.subject_name
        FROM faculty_class_subjects
        LEFT JOIN faculty_accounts ON faculty_class_subjects.faculty_id = faculty_accounts.id
        LEFT JOIN classes ON faculty_class_subjects.class_id = classes.id
        ORDER BY faculty_accounts.name, classes.name, faculty_class_subjects.subject_name
    """)
    assignments = cursor.fetchall()
    conn.close()

    return render_template(
        "faculty_management.html",
        classes=classes,
        departments=departments,

        faculty_list=faculty_list,
        assignments=assignments,
    )


@app.route("/admin_faculty_attendance")
def admin_faculty_attendance():
    if not admin_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, department, username, primary_subject
        FROM faculty_accounts
        ORDER BY name
    """)
    faculty_list = cursor.fetchall()
    cursor.execute("""
        SELECT faculty_attendance.id, faculty_accounts.name, faculty_attendance.attendance_date,
               faculty_attendance.status, faculty_accounts.department
        FROM faculty_attendance
        LEFT JOIN faculty_accounts ON faculty_attendance.faculty_id = faculty_accounts.id
        ORDER BY faculty_attendance.attendance_date DESC, faculty_accounts.name
    """)
    faculty_attendance_rows = cursor.fetchall()
    conn.close()

    return render_template(
        "admin_faculty_attendance.html",
        faculty_list=faculty_list,
        faculty_attendance_rows=faculty_attendance_rows,
        default_attendance_date=datetime.now().strftime("%Y-%m-%d"),
    )


@app.route("/admin_fees")
def admin_fees():
    if not admin_required():
        return redirect("/")
    selected_class_id = request.args.get("class_id", type=int)
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM classes ORDER BY name")
    classes = cursor.fetchall()
    students = []
    if selected_class_id:
        cursor.execute("""
            SELECT students.id, students.name, students.department, students.sem_number,
                   students.fees_paid, students.phone, students.father_name, students.father_phone
            FROM students
            WHERE students.class_id=?
            ORDER BY students.name
        """, (selected_class_id,))
        students = cursor.fetchall()
    conn.close()
    return render_template("admin_fees.html", classes=classes, students=students, selected_class_id=selected_class_id)


@app.route("/update_student_fee/<int:student_id>", methods=["POST"])
def update_student_fee(student_id):
    if not admin_required():
        return redirect("/")
    fees_paid = 1 if request.form.get("fees_paid") == "1" else 0
    class_id = request.form.get("class_id", "")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE students SET fees_paid=? WHERE id=?", (fees_paid, student_id))
    conn.commit()
    conn.close()
    return redirect(f"/admin_fees?class_id={class_id}")


@app.route("/admin_timetable")
def admin_timetable():
    if not admin_required():
        return redirect("/")

    selected_class_id = request.args.get("class_id", type=int)

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM classes ORDER BY name")
    classes = cursor.fetchall()
    cursor.execute("""
        SELECT id, name, department, username, primary_subject
        FROM faculty_accounts
        ORDER BY name
    """)
    all_faculty = cursor.fetchall()

    selected_class = None
    assigned_faculty = []
    timetable_rows = []
    timetable_profile = None
    timetable_grid = {}
    faculty_options = []
    if selected_class_id:
        cursor.execute("SELECT id, name FROM classes WHERE id=?", (selected_class_id,))
        selected_class = cursor.fetchone()
        cursor.execute("""
            SELECT class_id, program_name, semester_name, batch_name, effective_from, section_name
            FROM timetable_profiles
            WHERE class_id=?
        """, (selected_class_id,))
        timetable_profile = cursor.fetchone()
        cursor.execute("""
            SELECT DISTINCT faculty_accounts.id, faculty_accounts.name, faculty_accounts.department,
                   faculty_accounts.username, faculty_accounts.primary_subject
            FROM faculty_class_subjects
            INNER JOIN faculty_accounts ON faculty_class_subjects.faculty_id = faculty_accounts.id
            WHERE faculty_class_subjects.class_id=?
            ORDER BY faculty_accounts.name
        """, (selected_class_id,))
        assigned_faculty = cursor.fetchall()
        cursor.execute("""
            SELECT timetable.id, timetable.day_name, timetable.start_time, timetable.end_time,
                   timetable.subject_name, timetable.faculty_id, faculty_accounts.name
            FROM timetable
            LEFT JOIN faculty_accounts ON timetable.faculty_id = faculty_accounts.id
            WHERE timetable.class_id=?
            ORDER BY CASE timetable.day_name
                WHEN 'Monday' THEN 1
                WHEN 'Tuesday' THEN 2
                WHEN 'Wednesday' THEN 3
                WHEN 'Thursday' THEN 4
                WHEN 'Friday' THEN 5
                WHEN 'Saturday' THEN 6
                WHEN 'Sunday' THEN 7
                ELSE 8
            END, timetable.start_time
        """, (selected_class_id,))
        timetable_rows = cursor.fetchall()
        for row in timetable_rows:
            slot = get_slot_by_times(row[2], row[3])
            if slot:
                timetable_grid[(row[1], slot["key"])] = {
                    "id": row[0],
                    "day_name": row[1],
                    "start_time": row[2],
                    "end_time": row[3],
                    "subject_name": row[4],
                    "faculty_id": row[5],
                    "faculty_name": row[6],
                }
        faculty_options = assigned_faculty or all_faculty

    conn.close()

    return render_template(
        "admin_timetable.html",
        classes=classes,
        all_faculty=all_faculty,
        assigned_faculty=assigned_faculty,
        selected_class=selected_class,
        selected_class_id=selected_class_id,
        timetable_profile=timetable_profile,
        timetable_grid=timetable_grid,
        timetable_rows=timetable_rows,
        faculty_options=faculty_options,
        timetable_days=TIMETABLE_DAYS,
        timetable_slots=TIMETABLE_SLOTS,
    )


@app.route("/update_faculty_profile", methods=["POST"])
def update_faculty_profile():
    if not faculty_required():
        return redirect("/")

    name = request.form["name"].strip()
    department = request.form["department"]
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    new_password = request.form.get("new_password", "").strip()
    photo_filename = save_profile_photo(request.files.get("profile_photo"))

    conn = connect_db()
    cursor = conn.cursor()
    if photo_filename:
        cursor.execute("""
            UPDATE faculty_accounts
            SET name=?, department=?, email=?, phone=?, address=?, photo_filename=?
            WHERE id=?
        """, (name, department, email, phone, address, photo_filename, session["faculty_id"]))
    else:
        cursor.execute("""
            UPDATE faculty_accounts
            SET name=?, department=?, email=?, phone=?, address=?
            WHERE id=?
        """, (name, department, email, phone, address, session["faculty_id"]))
    if new_password:
        cursor.execute("""
            UPDATE faculty_accounts
            SET password=?
            WHERE id=?
        """, (new_password, session["faculty_id"]))
    conn.commit()
    conn.close()

    return redirect("/profile")


@app.route("/update_admin_profile", methods=["POST"])
def update_admin_profile():
    if not admin_required():
        return redirect("/")

    username = request.form.get("username", "").strip() or "admin"
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    new_password = request.form.get("new_password", "").strip()
    photo_filename = save_profile_photo(request.files.get("profile_photo"))

    conn = connect_db()
    cursor = conn.cursor()
    if photo_filename:
        cursor.execute("""
            UPDATE admin_credentials
            SET username=?, email=?, phone=?, photo_filename=?
            WHERE id=1
        """, (username, email, phone, photo_filename))
    else:
        cursor.execute("""
            UPDATE admin_credentials
            SET username=?, email=?, phone=?
            WHERE id=1
        """, (username, email, phone))
    if new_password:
        cursor.execute("UPDATE admin_credentials SET password=? WHERE id=1", (new_password,))
    conn.commit()
    conn.close()

    return redirect("/profile")


@app.route("/update_student_profile", methods=["POST"])
def update_student_profile():
    if not student_required():
        return redirect("/")

    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    guardian_name = request.form.get("guardian_name", "").strip()
    guardian_phone = request.form.get("guardian_phone", "").strip()
    father_name = request.form.get("father_name", "").strip()
    father_phone = request.form.get("father_phone", "").strip()
    if not father_name or not father_phone:
        return redirect("/profile?error=father_required")
    new_password = request.form.get("new_password", "").strip()
    photo_filename = save_profile_photo(request.files.get("profile_photo"))

    conn = connect_db()
    cursor = conn.cursor()
    if photo_filename:
        cursor.execute("""
            UPDATE students
            SET email=?, phone=?, address=?, guardian_name=?, guardian_phone=?,
                father_name=?, father_phone=?, photo_filename=?
            WHERE id=?
        """, (email, phone, address, guardian_name, guardian_phone, father_name, father_phone, photo_filename, session["student_id"]))
    else:
        cursor.execute("""
            UPDATE students
            SET email=?, phone=?, address=?, guardian_name=?, guardian_phone=?,
                father_name=?, father_phone=?
            WHERE id=?
        """, (email, phone, address, guardian_name, guardian_phone, father_name, father_phone, session["student_id"]))
    if new_password:
        cursor.execute("UPDATE students SET password=? WHERE id=?", (new_password, session["student_id"]))
    conn.commit()
    conn.close()

    return redirect("/profile")


@app.route("/student_attendance")
def student_attendance():
    if not student_required():
        return redirect("/")
    selected_month = request.args.get("month") or datetime.now().strftime("%Y-%m")
    selected_date = request.args.get("date", "").strip()
    semester = request.args.get("semester", "current")
    if semester not in {"current", "previous", "overall"}:
        semester = "current"
    previous_month = shift_month(selected_month, -1)

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT students.id, students.name, classes.name
        FROM students
        LEFT JOIN classes ON students.class_id = classes.id
        WHERE students.id=?
    """, (session["student_id"],))
    student = cursor.fetchone()
    cursor.execute("""
        SELECT attendance_date, period_key, start_time, end_time,
               subject_name, status, class_id
        FROM student_attendance
        WHERE student_id=?
        ORDER BY attendance_date DESC, start_time DESC
    """, (session["student_id"],))
    all_rows = cursor.fetchall()
    current_rows = filter_rows_by_month(all_rows, selected_month)
    previous_rows = filter_rows_by_month(all_rows, selected_month if semester == "previous" else previous_month)
    if semester == "previous":
        attendance_rows = current_rows
    elif semester == "overall":
        attendance_rows = all_rows
    else:
        attendance_rows = current_rows
    present_count = sum(1 for row in attendance_rows if row[5] == "Present")
    total_count = len(attendance_rows)
    summary = {
        "present": present_count,
        "total": total_count,
        "percent": round((present_count / total_count) * 100, 1) if total_count else 0,
    }
    attendance_view = build_student_attendance_view(attendance_rows, selected_month, selected_date, semester)
    semester_stats = {
        "current": attendance_percent_from_rows(current_rows, 5),
        "previous": attendance_percent_from_rows(previous_rows, 5),
        "overall": attendance_percent_from_rows(all_rows, 5),
    }
    conn.close()

    return render_template(
        "student_attendance.html",
        student=student,
        attendance_rows=attendance_rows,
        summary=summary,
        attendance_view=attendance_view,
        active_tab=request.args.get("tab", "summary"),
        selected_month=selected_month,
        previous_month=previous_month,
        selected_date=selected_date,
        semester=semester,
        semester_stats=semester_stats,
    )


@app.route("/student_attendance_report")
def student_attendance_report():
    if not student_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT attendance_date, subject_name, start_time, end_time, status
        FROM student_attendance
        WHERE student_id=?
        ORDER BY attendance_date DESC, start_time DESC
    """, (session["student_id"],))
    rows = [["Date", "Subject", "Time Period", "Attendance Status"]]
    for date_value, subject_name, start_time, end_time, status in cursor.fetchall():
        rows.append([date_value, subject_name or "Subject", build_period_label(start_time, end_time), status])
    conn.close()
    return build_xlsx_response(rows, "student_attendance_report.xlsx")


@app.route("/student_lms")
def student_lms():
    if not student_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT students.id, students.name, students.class_id, classes.name
        FROM students
        LEFT JOIN classes ON students.class_id = classes.id
        WHERE students.id=?
    """, (session["student_id"],))
    student = cursor.fetchone()

    if not student:
        conn.close()
        session.clear()
        return redirect("/student_login")

    cursor.execute("""
        SELECT notes.id, notes.title, notes.content, notes.file_name,
               notes.created_at, classes.name, notes.resource_type, notes.subject_name
        FROM notes
        LEFT JOIN classes ON notes.class_id = classes.id
        WHERE notes.class_id IS NULL OR notes.class_id=?
        ORDER BY notes.id DESC
    """, (student[2],))
    notes = cursor.fetchall()
    conn.close()

    return render_template("student_lms.html", student=student, notes=notes)


@app.route("/doubts", methods=["GET", "POST"])
def doubts():
    if not student_required() and not faculty_required() and not admin_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    matched_doubts = []
    subject_options = get_student_assigned_subjects(cursor, session["student_id"]) if student_required() else []
    if request.method == "POST" and student_required():
        subject = request.form.get("subject", "").strip()
        topic = request.form.get("topic", "").strip()
        question = request.form.get("question", "").strip()
        priority = request.form.get("priority", "Medium")
        if subject_options and subject not in subject_options:
            subject = ""
        if subject and topic and question:
            cursor.execute("""
                SELECT doubts.id, doubts.subject, doubts.topic, doubts.question, students.name, doubts.room_code
                FROM doubts
                LEFT JOIN students ON doubts.student_id = students.id
                WHERE doubts.status='Open'
                ORDER BY doubts.id DESC
                LIMIT 60
            """)
            candidates = cursor.fetchall()
            best_room = None
            for row in candidates:
                similarity = max(text_similarity(topic, row[2]), text_similarity(question, row[3]))
                if similarity >= 28:
                    matched_doubts.append((row, similarity))
                    if not best_room:
                        best_room = row[5]
            room_code = best_room or f"ROOM-{datetime.now().strftime('%Y%m%d%H%M%S')}-{session['student_id']}"
            cursor.execute("""
                INSERT INTO doubts(student_id, subject, topic, question, priority, room_code)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (session["student_id"], subject, topic, question, priority, room_code))
            doubt_id = cursor.lastrowid
            for row, similarity in matched_doubts[:5]:
                cursor.execute("""
                    INSERT INTO doubt_matches(doubt_id, matched_doubt_id, similarity_score)
                    VALUES (?, ?, ?)
                """, (doubt_id, row[0], similarity))
            log_activity(cursor, session["student_id"], "doubt_submit", f"{subject}: {topic}")
            conn.commit()
            conn.close()
            return redirect(f"/doubt_room/{room_code}")
    cursor.execute("""
        SELECT doubts.id, doubts.subject, doubts.topic, doubts.question, doubts.priority,
               doubts.room_code, doubts.created_at, students.name
        FROM doubts
        LEFT JOIN students ON doubts.student_id = students.id
        ORDER BY doubts.id DESC
        LIMIT 30
    """)
    doubt_rows = cursor.fetchall()
    cursor.execute("""
        SELECT subject, topic, COUNT(*)
        FROM doubts
        GROUP BY lower(subject), lower(topic)
        ORDER BY COUNT(*) DESC
        LIMIT 8
    """)
    topic_analytics = cursor.fetchall()
    conn.close()
    return render_template("doubts.html", doubts=doubt_rows, topic_analytics=topic_analytics, subject_options=subject_options)


@app.route("/doubt_room/<room_code>")
def doubt_room(room_code):
    if not student_required() and not faculty_required() and not admin_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT doubts.id, doubts.subject, doubts.topic, doubts.question, doubts.priority,
               students.name, doubts.created_at
        FROM doubts
        LEFT JOIN students ON doubts.student_id = students.id
        WHERE doubts.room_code=?
        ORDER BY doubts.id
    """, (room_code,))
    room_doubts = cursor.fetchall()
    if not room_doubts:
        conn.close()
        return redirect("/doubts")
    cursor.execute("""
        SELECT sender_type, sender_name, message, created_at
        FROM doubt_messages
        WHERE room_code=?
        ORDER BY id
    """, (room_code,))
    messages = cursor.fetchall()
    conn.close()
    return render_template("doubt_room.html", room_code=room_code, room_doubts=room_doubts, messages=messages)


@app.route("/api/doubt_room/<room_code>/messages", methods=["GET", "POST"])
def doubt_room_messages(room_code):
    if not student_required() and not faculty_required() and not admin_required():
        return jsonify({"error": "unauthorized"}), 401
    conn = connect_db()
    cursor = conn.cursor()
    if request.method == "POST":
        message = request.form.get("message", "").strip()
        if message:
            sender_type = session.get("user_type", "user")
            sender_id = session.get("student_id") or session.get("faculty_id") or 0
            sender_name = session.get("user", sender_type.title())
            cursor.execute("""
                INSERT INTO doubt_messages(room_code, sender_type, sender_id, sender_name, message)
                VALUES (?, ?, ?, ?, ?)
            """, (room_code, sender_type, sender_id, sender_name, message))
            if student_required():
                log_activity(cursor, session["student_id"], "doubt_message", room_code)
            conn.commit()
    cursor.execute("""
        SELECT id, sender_type, sender_name, message, created_at
        FROM doubt_messages
        WHERE room_code=?
        ORDER BY id
    """, (room_code,))
    messages = [
        {"id": row[0], "sender_type": row[1], "sender_name": row[2], "message": row[3], "created_at": row[4]}
        for row in cursor.fetchall()
    ]
    conn.close()
    return jsonify({"messages": messages})


@app.route("/api/voice/interpret", methods=["POST"])
def voice_interpret():
    if not session.get("user_type"):
        return jsonify({"response": "Please login first.", "url": "/", "confidence": 0})
    command = request.form.get("command", "").strip()
    conn = connect_db()
    cursor = conn.cursor()
    prediction = predict_voice_intent(command, cursor)
    user_type, user_id = current_user_identity()
    cursor.execute("""
        INSERT INTO voice_history(user_type, user_id, command_text, predicted_intent, target_url, confidence)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_type, user_id, command, prediction.get("intent"), prediction.get("url"), prediction.get("confidence", 0)))
    if prediction.get("intent") and prediction.get("intent") != "unknown":
        cursor.execute("""
            INSERT INTO command_patterns(phrase, intent, usage_count)
            VALUES (?, ?, 1)
            ON CONFLICT(phrase) DO UPDATE SET
                usage_count=usage_count + 1,
                intent=excluded.intent,
                updated_at=CURRENT_TIMESTAMP
        """, (normalize_voice_text(command), prediction["intent"]))
        cursor.execute("""
            INSERT INTO navigation_logs(user_type, user_id, module_name, target_url)
            VALUES (?, ?, ?, ?)
        """, (user_type, user_id, prediction["intent"], prediction.get("url")))
    conn.commit()
    conn.close()
    return jsonify(prediction)


@app.route("/api/voice/ask", methods=["POST"])
def voice_ask():
    if not session.get("user_type"):
        return jsonify({"response": "Please login first."})
    prompt = request.form.get("prompt", "").strip()
    conn = connect_db()
    cursor = conn.cursor()
    response = answer_assistant_question(cursor, prompt)
    user_type, user_id = current_user_identity()
    cursor.execute("""
        INSERT INTO assistant_predictions(user_type, user_id, prompt, response)
        VALUES (?, ?, ?, ?)
    """, (user_type, user_id, prompt, response))
    conn.commit()
    conn.close()
    return jsonify({"response": response})


@app.route("/voice_search")
def voice_search():
    if not session.get("user_type"):
        return redirect("/")
    query = request.args.get("q", "").strip()
    conn = connect_db()
    cursor = conn.cursor()
    results = search_lms_content(cursor, query) if query else []
    conn.close()
    if len(results) == 1:
        return redirect(results[0]["url"])
    return render_template("voice_search.html", query=query, results=results)


@app.route("/assignments")
def assignments():
    if not session.get("user_type"):
        return redirect("/")
    if student_required():
        return redirect("/student_tests")
    if faculty_required():
        return redirect("/tests")
    conn = connect_db()
    cursor = conn.cursor()
    items = []
    if student_required():
        cursor.execute("SELECT class_id FROM students WHERE id=?", (session["student_id"],))
        row = cursor.fetchone()
        class_id = row[0] if row else None
        cursor.execute("""
            SELECT tests.id, tests.title, tests.subject_name, tests.test_date, tests.test_time,
                   tests.end_time, tests.test_type
            FROM tests
            WHERE tests.is_published=1
              AND (tests.class_id IS NULL OR tests.class_id=?)
              AND tests.id NOT IN (SELECT test_id FROM student_test_attempts WHERE student_id=?)
            ORDER BY tests.test_date, tests.test_time
        """, (class_id, session["student_id"]))
        items = cursor.fetchall()
    elif faculty_required():
        class_ids = get_faculty_class_ids(session["faculty_id"])
        if class_ids:
            placeholders = ",".join("?" for _ in class_ids)
            cursor.execute(f"""
                SELECT tests.id, tests.title, tests.subject_name, tests.test_date, tests.test_time,
                       tests.end_time, tests.test_type
                FROM tests
                WHERE tests.class_id IN ({placeholders}) OR tests.class_id IS NULL
                ORDER BY tests.id DESC
            """, class_ids)
            items = cursor.fetchall()
    else:
        cursor.execute("""
            SELECT id, title, subject_name, test_date, test_time, end_time, test_type
            FROM tests
            ORDER BY id DESC
        """)
        items = cursor.fetchall()
    conn.close()
    return render_template("assignments.html", items=items)


@app.route("/placement")
def placement():
    if not session.get("user_type"):
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, company, domain, required_skills, description, created_at FROM job_vacancies ORDER BY id DESC")
    jobs = cursor.fetchall()
    applications = []
    profile = None
    student = None
    job_cards = []
    applicants_by_job = defaultdict(list)
    if student_required():
        cursor.execute("SELECT name, department, sem_number, email, phone FROM students WHERE id=?", (session["student_id"],))
        student = cursor.fetchone()
        cursor.execute("SELECT cgpa, skills, certifications, readiness_score, ai_analysis FROM student_skill_profiles WHERE student_id=?", (session["student_id"],))
        profile = cursor.fetchone()
        profile_skills = profile[1] if profile else ""
        cursor.execute("""
            SELECT job_id, match_percent, status, ai_reason
            FROM job_applications
            WHERE student_id=?
        """, (session["student_id"],))
        application_map = {row[0]: row for row in cursor.fetchall()}
        for job in jobs:
            match_percent, matched, missing = calculate_job_match(profile_skills, job[4])
            job_cards.append({
                "row": job,
                "match_percent": match_percent,
                "matched": matched,
                "missing": missing,
                "can_apply": bool(profile and match_percent >= 50 and job[0] not in application_map),
                "application": application_map.get(job[0]),
            })
        cursor.execute("""
            SELECT job_vacancies.title, job_vacancies.company, job_applications.match_percent,
                   job_applications.status, job_applications.ai_reason, job_applications.created_at
            FROM job_applications
            INNER JOIN job_vacancies ON job_applications.job_id = job_vacancies.id
            WHERE job_applications.student_id=?
            ORDER BY job_applications.created_at DESC
        """, (session["student_id"],))
        applications = cursor.fetchall()
    elif admin_required():
        cursor.execute("""
            SELECT job_applications.job_id, students.name, students.department, students.sem_number,
                   students.phone, students.email, job_applications.match_percent,
                   job_applications.status, job_applications.created_at
            FROM job_applications
            INNER JOIN students ON job_applications.student_id = students.id
            ORDER BY job_applications.created_at DESC
        """)
        for row in cursor.fetchall():
            applicants_by_job[row[0]].append(row)
    conn.close()
    return render_template(
        "placement.html",
        jobs=jobs,
        job_cards=job_cards,
        profile=profile,
        student=student,
        applications=applications,
        applicants_by_job=dict(applicants_by_job),
    )


@app.route("/placement/add", methods=["POST"])
def add_placement_job():
    if not admin_required():
        return redirect("/")
    title = request.form.get("title", "").strip()
    company = request.form.get("company", "").strip()
    domain = request.form.get("domain", "").strip()
    required_skills = request.form.get("required_skills", "").strip()
    description = request.form.get("description", "").strip()
    if title and company and required_skills:
        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO job_vacancies(title, company, domain, required_skills, description)
            VALUES (?, ?, ?, ?, ?)
        """, (title, company, domain, required_skills, description))
        conn.commit()
        conn.close()
    return redirect("/placement")


@app.route("/placement/profile", methods=["POST"])
def update_placement_profile():
    if not student_required():
        return redirect("/")
    cgpa = request.form.get("cgpa", "0").strip() or "0"
    skills = request.form.get("skills", "").strip()
    certifications = request.form.get("certifications", "").strip()
    try:
        cgpa_value = round(float(cgpa), 2)
    except ValueError:
        cgpa_value = 0
    readiness, analysis = analyze_skill_profile(skills, cgpa_value)
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM student_skill_profiles WHERE student_id=?", (session["student_id"],))
    exists = cursor.fetchone()
    if exists:
        cursor.execute("""
            UPDATE student_skill_profiles
            SET cgpa=?, skills=?, certifications=?, readiness_score=?, ai_analysis=?
            WHERE student_id=?
        """, (cgpa_value, skills, certifications, readiness, analysis, session["student_id"]))
    else:
        cursor.execute("""
            INSERT INTO student_skill_profiles(student_id, usn, cgpa, skills, subject_marks, certifications, readiness_score, ai_analysis)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (session["student_id"], f"USN{session['student_id']:04d}", cgpa_value, skills, "{}", certifications, readiness, analysis))
    conn.commit()
    conn.close()
    return redirect("/placement?profile=updated")


@app.route("/placement/apply/<int:job_id>", methods=["POST"])
def apply_placement_job(job_id):
    if not student_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT required_skills FROM job_vacancies WHERE id=?", (job_id,))
    job = cursor.fetchone()
    cursor.execute("SELECT skills FROM student_skill_profiles WHERE student_id=?", (session["student_id"],))
    profile = cursor.fetchone()
    if job and profile:
        match_percent, matched, missing = calculate_job_match(profile[0], job[0])
        if match_percent >= 50:
            reason = f"Matched skills: {', '.join(matched) if matched else 'None'}."
            if missing:
                reason += f" Missing skills: {', '.join(missing)}."
            cursor.execute("""
                INSERT INTO job_applications(student_id, job_id, match_percent, status, ai_reason)
                SELECT ?, ?, ?, 'Applied', ?
                WHERE NOT EXISTS (
                    SELECT 1 FROM job_applications WHERE student_id=? AND job_id=?
                )
            """, (session["student_id"], job_id, match_percent, reason, session["student_id"], job_id))
            conn.commit()
    conn.close()
    return redirect("/placement?applied=1")


@app.route("/placement/export")
def export_placement_applications():
    if not admin_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT students.name, students.department, students.sem_number, students.phone, students.email,
               job_vacancies.company, job_vacancies.title
        FROM job_applications
        INNER JOIN students ON job_applications.student_id = students.id
        INNER JOIN job_vacancies ON job_applications.job_id = job_vacancies.id
        ORDER BY job_vacancies.company, job_vacancies.title, students.name
    """)
    rows = [["Student Name", "Department", "Semester", "Phone Number", "Email ID", "Company", "Job Role"]]
    rows.extend(cursor.fetchall())
    conn.close()
    return build_xlsx_response(rows, "placement_applications.xlsx")


@app.route("/skill_dashboard")
def skill_dashboard():
    return redirect("/placement")


@app.route("/voice_analytics")
def voice_analytics():
    return redirect("/admin_dashboard")


@app.route("/student_dashboard")
def student_dashboard():
    if not student_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT students.id, students.name, students.department, students.attendance,
               students.fees_paid, students.class_id, classes.name, students.sem_number,
               students.photo_filename
        FROM students
        LEFT JOIN classes ON students.class_id = classes.id
        WHERE students.id=?
    """, (session["student_id"],))
    student = cursor.fetchone()

    if not student:
        conn.close()
        session.clear()
        return redirect("/student_login")

    cursor.execute("""
        SELECT title, message, created_at
        FROM notifications
        WHERE class_id IS NULL OR class_id=?
        ORDER BY id DESC
    """, (student[5],))
    notifications = cursor.fetchall()
    cursor.execute("""
        SELECT notes.title, notes.content, notes.file_name, notes.created_at, classes.name,
               notes.resource_type, notes.subject_name
        FROM notes
        LEFT JOIN classes ON notes.class_id = classes.id
        WHERE notes.class_id IS NULL OR notes.class_id=?
        ORDER BY notes.id DESC
    """, (student[5],))
    notes = cursor.fetchall()
    cursor.execute("""
        SELECT tests.id, tests.title, tests.test_date, tests.test_time,
               tests.duration, classes.name, tests.subject_name, tests.end_time
        FROM tests
        LEFT JOIN classes ON tests.class_id = classes.id
        WHERE tests.is_published=1 AND (tests.class_id IS NULL OR tests.class_id=?)
        ORDER BY tests.test_date, tests.test_time
    """, (student[5],))
    tests = [build_test_status(test_row) for test_row in cursor.fetchall()]
    cursor.execute("""
        SELECT student_test_attempts.score, student_test_attempts.total_questions,
               student_test_attempts.submitted_at, tests.title, tests.subject_name
        FROM student_test_attempts
        INNER JOIN tests ON student_test_attempts.test_id = tests.id
        WHERE student_test_attempts.student_id=?
        ORDER BY student_test_attempts.submitted_at DESC
        LIMIT 5
    """, (session["student_id"],))
    recent_results = cursor.fetchall()
    study_recommendations = build_study_recommendations(cursor, session["student_id"], student[5])
    attendance_summary = get_attendance_summaries(cursor, student_ids=[session["student_id"]]).get(
        session["student_id"],
        {"present": student[3] or 0, "total": 0, "percent": 0},
    )
    subject_progress = get_student_subject_progress(cursor, session["student_id"])
    wellness = refresh_wellness_snapshot(cursor, session["student_id"], student[5])
    log_activity(cursor, session["student_id"], "dashboard", "Opened student dashboard")
    conn.commit()
    conn.close()

    return render_template(
        "student_dashboard.html",
        student=student,
        notifications=notifications,
        notes=notes,
        tests=tests,
        recent_results=recent_results,
        study_recommendations=study_recommendations,
        attendance_summary=attendance_summary,
        subject_progress=subject_progress,
        wellness=wellness,
    )


@app.route("/student_subject_progress")
def student_subject_progress():
    if not student_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT students.id, students.name, classes.name, students.department, students.sem_number, students.class_id
        FROM students
        LEFT JOIN classes ON students.class_id = classes.id
        WHERE students.id=?
    """, (session["student_id"],))
    student = cursor.fetchone()
    subject_progress = get_student_subject_progress(cursor, session["student_id"])
    wellness = calculate_wellness_for_student(cursor, session["student_id"], student[5] if student else None)
    log_activity(cursor, session["student_id"], "subject_progress", "Opened subject progress report")
    conn.commit()
    conn.close()
    return render_template(
        "student_subject_progress.html",
        student=student,
        subject_progress=subject_progress,
        wellness=wellness,
    )


@app.route("/student_tests")
def student_tests():
    if not student_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT class_id, name FROM students WHERE id=?", (session["student_id"],))
    student = cursor.fetchone()

    if not student:
        conn.close()
        session.clear()
        return redirect("/student_login")

    cursor.execute("""
        SELECT tests.id, tests.title, tests.test_date, tests.test_time,
               tests.duration, classes.name, tests.subject_name, tests.end_time
        FROM tests
        LEFT JOIN classes ON tests.class_id = classes.id
        WHERE tests.is_published=1 AND (tests.class_id IS NULL OR tests.class_id=?)
        ORDER BY tests.test_date, tests.test_time
    """, (student[0],))
    tests = [build_test_status(test_row) for test_row in cursor.fetchall()]
    cursor.execute("""
        SELECT test_id, score, total_questions, submitted_at
        FROM student_test_attempts
        WHERE student_id=?
    """, (session["student_id"],))
    attempts = {
        row[0]: {
            "score": row[1],
            "total_questions": row[2],
            "submitted_at": row[3],
        }
        for row in cursor.fetchall()
    }
    conn.close()

    return render_template("student_tests.html", tests=tests, attempts=attempts)


@app.route("/student_test/<int:test_id>", methods=["GET", "POST"])
def student_test(test_id):
    if not student_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT class_id FROM students WHERE id=?", (session["student_id"],))
    student = cursor.fetchone()

    if not student:
        conn.close()
        session.clear()
        return redirect("/student_login")

    cursor.execute("""
        SELECT tests.id, tests.title, tests.test_date, tests.test_time,
               tests.duration, classes.name, tests.subject_name, tests.end_time,
               tests.class_id, tests.is_published, tests.test_type
        FROM tests
        LEFT JOIN classes ON tests.class_id = classes.id
        WHERE tests.id=?
    """, (test_id,))
    test = cursor.fetchone()

    if not test or test[9] != 1 or (test[8] is not None and test[8] != student[0]):
        conn.close()
        return redirect("/student_tests")

    test_info = build_test_status(test[:8])
    test_info["test_type"] = test[10] or "Short Answer"
    cursor.execute(
        """
        SELECT id, question, answer, option_a, option_b, option_c, option_d, COALESCE(marks, 1)
        FROM test_questions
        WHERE test_id=?
        ORDER BY id
        """,
        (test_id,),
    )
    questions = cursor.fetchall()
    cursor.execute("""
        SELECT score, total_questions, submitted_at
        FROM student_test_attempts
        WHERE student_id=? AND test_id=?
    """, (session["student_id"], test_id))
    existing_attempt = cursor.fetchone()

    result = None
    selected_answers = {}
    message = None

    if request.method == "POST":
        if existing_attempt:
            result = {
                "score": existing_attempt[0],
                "total_questions": existing_attempt[1],
                "submitted_at": existing_attempt[2],
            }
            message = "You have already submitted this test."
        elif datetime.now() < test_info["start_time"] or datetime.now() > test_info["end_time"] + timedelta(seconds=30):
            message = "This test is available only during the scheduled date and time."
        else:
            score = 0
            answer_entries = []
            needs_manual_review = test_info["test_type"] in ["Short Answer", "Assignment"]
            for question in questions:
                submitted_answer = request.form.get(f"answer_{question[0]}", "").strip()
                selected_answers[question[0]] = submitted_answer
                awarded_marks = None
                if not needs_manual_review and submitted_answer.lower() == (question[2] or "").strip().lower():
                    score += question[7] or 1
                    awarded_marks = question[7] or 1
                elif not needs_manual_review:
                    awarded_marks = 0
                answer_entries.append((question[0], submitted_answer, awarded_marks))

            total_questions = sum((question[7] or 1) for question in questions)
            submitted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                """
                INSERT INTO student_test_attempts(student_id, test_id, score, total_questions, submitted_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session["student_id"], test_id, score, total_questions, submitted_at),
            )
            attempt_id = cursor.lastrowid
            cursor.executemany(
                """
                INSERT OR REPLACE INTO student_answers(
                    attempt_id, student_id, test_id, question_id, submitted_answer, awarded_marks
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (attempt_id, session["student_id"], test_id, question_id, submitted_answer, awarded_marks)
                    for question_id, submitted_answer, awarded_marks in answer_entries
                ],
            )
            conn.commit()
            log_activity(cursor, session["student_id"], "test_submit", f"Submitted {test_info['title']}")
            conn.commit()
            result = {
                "score": score,
                "total_questions": total_questions,
                "submitted_at": submitted_at,
            }
            if needs_manual_review:
                message = "Your answers were submitted for faculty review."
            existing_attempt = (score, total_questions, submitted_at)

    if existing_attempt and not result:
        result = {
            "score": existing_attempt[0],
            "total_questions": existing_attempt[1],
            "submitted_at": existing_attempt[2],
        }

    if not existing_attempt and request.method == "GET" and test_info["status"] == "Live" and not test_info["can_take_now"]:
        message = "The entry window closed five minutes after the test started."

    conn.close()

    return render_template(
        "student_test.html",
        test=test_info,
        questions=questions,
        result=result,
        already_submitted=existing_attempt is not None,
        message=message,
        selected_answers=selected_answers,
    )


@app.route("/student_test_history")
def student_test_history():
    if not student_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT tests.title, tests.subject_name, tests.test_date, tests.test_time, tests.end_time,
               student_test_attempts.score, student_test_attempts.total_questions,
               student_test_attempts.submitted_at, classes.name
        FROM student_test_attempts
        INNER JOIN tests ON student_test_attempts.test_id = tests.id
        LEFT JOIN classes ON tests.class_id = classes.id
        WHERE student_test_attempts.student_id=?
        ORDER BY student_test_attempts.submitted_at DESC
    """, (session["student_id"],))
    attempts = cursor.fetchall()
    conn.close()

    return render_template("student_test_history.html", attempts=attempts)


@app.route("/students")
def students():
    if not faculty_required() and not admin_required():
        return redirect("/")

    selected_class_id = request.args.get("class_id", type=int)
    attendance_date = request.args.get("attendance_date") or datetime.now().strftime("%Y-%m-%d")
    try:
        datetime.strptime(attendance_date, "%Y-%m-%d")
    except ValueError:
        attendance_date = datetime.now().strftime("%Y-%m-%d")
    selected_period_key = request.args.get("period_key")
    attendance_day = get_day_name(attendance_date)
    attendance_slots = []
    selected_attendance_slot = None
    attendance_by_student = {}
    can_mark_attendance = False
    conn = connect_db()
    cursor = conn.cursor()
    if admin_required():
        cursor.execute("SELECT id, name FROM classes ORDER BY name")
        classes = cursor.fetchall()
        if selected_class_id:
            cursor.execute("""
                SELECT students.id, students.name, students.department, students.attendance,
                       students.fees_paid, students.class_id, classes.name, students.sem_number
                FROM students
                LEFT JOIN classes ON students.class_id = classes.id
                WHERE students.class_id=?
                ORDER BY students.name
            """, (selected_class_id,))
            data = cursor.fetchall()
        else:
            data = []
    else:
        class_ids = get_faculty_class_ids(session["faculty_id"])
        if class_ids:
            placeholders = ",".join("?" for _ in class_ids)
            cursor.execute(f"SELECT id, name FROM classes WHERE id IN ({placeholders}) ORDER BY name", class_ids)
            classes = cursor.fetchall()
            if selected_class_id and selected_class_id in class_ids:
                cursor.execute("""
                    SELECT students.id, students.name, students.department, students.attendance,
                           students.fees_paid, students.class_id, classes.name, students.sem_number
                    FROM students
                    LEFT JOIN classes ON students.class_id = classes.id
                    WHERE students.class_id=?
                    ORDER BY students.name
                """, (selected_class_id,))
                data = cursor.fetchall()
            else:
                selected_class_id = None
                data = []
        else:
            classes = []
            data = []
    selected_class_reports = []
    if admin_required() and selected_class_id:
        selected_class_reports = build_class_performance(
            cursor,
            [class_item for class_item in classes if class_item[0] == selected_class_id],
            data,
        )
    if selected_class_id:
        attendance_slots = get_attendance_slots(
            cursor,
            selected_class_id,
            attendance_date,
            session["faculty_id"] if faculty_required() else None,
        )
        if selected_period_key:
            selected_attendance_slot = next(
                (slot for slot in attendance_slots if slot["period_key"] == selected_period_key),
                None,
            )
        if not selected_attendance_slot and attendance_slots:
            selected_attendance_slot = attendance_slots[0]
            selected_period_key = selected_attendance_slot["period_key"]
        if selected_attendance_slot:
            can_mark_attendance = admin_required() or (
                faculty_required() and selected_attendance_slot["faculty_id"] == session["faculty_id"]
            )
            cursor.execute("""
                SELECT student_id, status
                FROM student_attendance
                WHERE class_id=? AND attendance_date=? AND start_time=? AND end_time=?
            """, (
                selected_class_id,
                attendance_date,
                selected_attendance_slot["start_time"],
                selected_attendance_slot["end_time"],
            ))
            attendance_by_student = {row[0]: row[1] for row in cursor.fetchall()}
    conn.close()

    grouped_students = []
    for class_id, class_name in classes:
        if selected_class_id and class_id != selected_class_id:
            continue
        if not selected_class_id:
            continue
        grouped_students.append({
            "id": class_id,
            "name": class_name,
            "students": [student for student in data if student[5] == class_id],
        })

    unassigned = [student for student in data if student[5] is None]
    if unassigned and not admin_required():
        grouped_students.append({
            "id": "",
            "name": "Unassigned Students",
            "students": unassigned,
        })

    return render_template(
        "students.html",
        classes=classes,
        grouped_students=grouped_students,
        selected_class_id=selected_class_id,
        selected_class_reports=selected_class_reports,
        attendance_date=attendance_date,
        attendance_day=attendance_day,
        attendance_slots=attendance_slots,
        selected_period_key=selected_period_key,
        selected_attendance_slot=selected_attendance_slot,
        attendance_by_student=attendance_by_student,
        can_mark_attendance=can_mark_attendance,
    )


@app.route("/add_class", methods=["POST"])
def add_class():
    if not admin_required() and not faculty_required():
        return redirect("/")

    class_name = request.form["class_name"].strip()
    if class_name:
        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO classes(name) VALUES (?)", (class_name,))
        if faculty_required():
            cursor.execute("SELECT id FROM classes WHERE name=?", (class_name,))
            created_class = cursor.fetchone()
            cursor.execute("SELECT primary_subject FROM faculty_accounts WHERE id=?", (session["faculty_id"],))
            faculty_subject = cursor.fetchone()
            subject_name = (faculty_subject[0] if faculty_subject else "") or "General"
            if created_class:
                cursor.execute("""
                    INSERT INTO faculty_class_subjects(faculty_id, class_id, subject_name)
                    SELECT ?, ?, ?
                    WHERE NOT EXISTS (
                        SELECT 1 FROM faculty_class_subjects
                        WHERE faculty_id=? AND class_id=? AND lower(subject_name)=lower(?)
                    )
                """, (session["faculty_id"], created_class[0], subject_name, session["faculty_id"], created_class[0], subject_name))
        conn.commit()
        conn.close()

    return redirect_back("/create_class")


@app.route("/add_department", methods=["POST"])
def add_department():
    if not admin_required():
        return redirect("/")

    department_name = request.form.get("department_name", "").strip()
    if department_name:
        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO departments(name) VALUES (?)", (department_name,))
        conn.commit()
        conn.close()

    return redirect_back("/create_class")


@app.route("/delete_class/<int:class_id>", methods=["POST"])
def delete_class(class_id):
    if not admin_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE students SET class_id=NULL WHERE class_id=?", (class_id,))
    cursor.execute("UPDATE notes SET class_id=NULL WHERE class_id=?", (class_id,))
    cursor.execute("UPDATE notifications SET class_id=NULL WHERE class_id=?", (class_id,))
    cursor.execute("UPDATE tests SET class_id=NULL WHERE class_id=?", (class_id,))
    cursor.execute("DELETE FROM student_attendance WHERE class_id=?", (class_id,))
    cursor.execute("DELETE FROM timetable WHERE class_id=?", (class_id,))
    cursor.execute("DELETE FROM faculty_class_subjects WHERE class_id=?", (class_id,))
    cursor.execute("DELETE FROM classes WHERE id=?", (class_id,))
    conn.commit()
    conn.close()

    return redirect_back("/create_class")


@app.route("/add_student", methods=["POST"])
def add_student():
    if not faculty_required() and not admin_required():
        return redirect("/")

    name = request.form["name"]
    sem_number = request.form["sem_number"]
    dept = request.form["department"]
    class_id = request.form.get("class_id") or None
    if faculty_required() and class_id:
        allowed_classes = get_faculty_class_ids(session["faculty_id"])
        if int(class_id) not in allowed_classes:
            return redirect("/students")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO students(name, sem_number, department, attendance, fees_paid, class_id)
        VALUES (?, ?, ?, 0, 0, ?)
        """,
        (name, sem_number, dept, class_id),
    )

    conn.commit()
    conn.close()

    return redirect_back("/create_class")


@app.route("/delete_student/<int:id>", methods=["POST"])
def delete_student(id):
    if not faculty_required() and not admin_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM student_attendance WHERE student_id=?", (id,))
    cursor.execute("DELETE FROM students WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect_back("/students")


@app.route("/update_student_class/<int:id>", methods=["POST"])
def update_student_class(id):
    if not admin_required():
        return redirect("/")

    class_id = request.form.get("class_id") or None

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE students SET class_id=? WHERE id=?", (class_id, id))
    conn.commit()
    conn.close()

    return redirect_back("/students")


@app.route("/attendance/<int:id>")
def mark_attendance(id):
    if not faculty_required() and not admin_required():
        return redirect("/")

    return redirect_back("/students")


@app.route("/mark_class_attendance", methods=["POST"])
def mark_class_attendance():
    if not faculty_required() and not admin_required():
        return redirect("/")

    class_id = request.form.get("class_id", type=int)
    attendance_date = request.form.get("attendance_date", "")
    period_key = request.form.get("period_key", "")
    status = request.form.get("status", "")
    selected_students = [int(student_id) for student_id in request.form.getlist("student_ids") if student_id.isdigit()]

    if not class_id or status not in {"Present", "Absent"} or not selected_students:
        return redirect_back("/students")

    try:
        datetime.strptime(attendance_date, "%Y-%m-%d")
    except ValueError:
        attendance_date = datetime.now().strftime("%Y-%m-%d")

    conn = connect_db()
    cursor = conn.cursor()
    if faculty_required():
        allowed_classes = get_faculty_class_ids(session["faculty_id"])
        if class_id not in allowed_classes:
            conn.close()
            return redirect("/students")

    attendance_slots = get_attendance_slots(
        cursor,
        class_id,
        attendance_date,
        session["faculty_id"] if faculty_required() else None,
    )
    selected_slot = next((slot for slot in attendance_slots if slot["period_key"] == period_key), None)
    if not selected_slot:
        conn.close()
        return redirect(f"/students?class_id={class_id}&attendance_date={attendance_date}")

    placeholders = ",".join("?" for _ in selected_students)
    cursor.execute(f"""
        SELECT id
        FROM students
        WHERE class_id=? AND id IN ({placeholders})
    """, [class_id, *selected_students])
    valid_student_ids = [row[0] for row in cursor.fetchall()]
    if not valid_student_ids:
        conn.close()
        return redirect(f"/students?class_id={class_id}&attendance_date={attendance_date}&period_key={period_key}")

    day_name = get_day_name(attendance_date)
    marked_by_type = "admin" if admin_required() else "faculty"
    marked_by_id = None if admin_required() else session["faculty_id"]
    marked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    attendance_entries = [
        (
            student_id,
            class_id,
            selected_slot["id"],
            attendance_date,
            day_name,
            period_key,
            selected_slot["start_time"],
            selected_slot["end_time"],
            selected_slot["subject_name"],
            status,
            marked_by_type,
            marked_by_id,
            marked_at,
        )
        for student_id in valid_student_ids
    ]
    cursor.executemany("""
        INSERT INTO student_attendance(
            student_id, class_id, timetable_id, attendance_date, day_name, period_key,
            start_time, end_time, subject_name, status, marked_by_type, marked_by_id, marked_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(student_id, class_id, attendance_date, start_time, end_time)
        DO UPDATE SET
            timetable_id=excluded.timetable_id,
            period_key=excluded.period_key,
            subject_name=excluded.subject_name,
            status=excluded.status,
            marked_by_type=excluded.marked_by_type,
            marked_by_id=excluded.marked_by_id,
            marked_at=excluded.marked_at
    """, attendance_entries)
    refresh_student_attendance_counts(cursor, valid_student_ids)
    conn.commit()
    conn.close()

    return redirect(f"/students?class_id={class_id}&attendance_date={attendance_date}&period_key={period_key}")


@app.route("/fees/<int:id>")
def pay_fees(id):
    if not faculty_required() and not admin_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE students SET fees_paid = 1 WHERE id=?", (id,))

    conn.commit()
    conn.close()

    return redirect_back("/students")


@app.route("/send_notification", methods=["POST"])
def send_notification():
    if not faculty_required():
        return redirect("/")

    title = request.form["title"]
    message = request.form["message"]
    class_id = request.form.get("class_id") or None
    allowed_classes = get_faculty_class_ids(session["faculty_id"])
    if class_id and int(class_id) not in allowed_classes:
        return redirect("/dashboard")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO notifications(title, message, class_id) VALUES (?, ?, ?)",
        (title, message, class_id),
    )
    conn.commit()
    conn.close()

    return redirect("/dashboard")


@app.route("/events")
def events():
    if not faculty_required() and not admin_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM events")
    data = cursor.fetchall()
    conn.close()

    return render_template("events.html", events=data)


@app.route("/add_event", methods=["POST"])
def add_event():
    if not faculty_required() and not admin_required():
        return redirect("/")

    title = request.form["title"]
    date = request.form["date"]

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO events(title, date) VALUES (?, ?)", (title, date))

    conn.commit()
    conn.close()

    return redirect("/events")


@app.route("/delete_event/<int:event_id>", methods=["POST"])
def delete_event(event_id):
    if not faculty_required() and not admin_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM events WHERE id=?", (event_id,))
    conn.commit()
    conn.close()
    return redirect("/events")


@app.route("/lms")
def lms():
    if not faculty_required():
        return redirect("/")

    class_ids = get_faculty_class_ids(session["faculty_id"])
    conn = connect_db()
    cursor = conn.cursor()
    if class_ids:
        placeholders = ",".join("?" for _ in class_ids)
        cursor.execute(f"SELECT id, name FROM classes WHERE id IN ({placeholders}) ORDER BY name", class_ids)
        classes = cursor.fetchall()
        cursor.execute(f"""
            SELECT notes.id, notes.title, notes.content, notes.file_name,
                   notes.created_at, classes.name, notes.resource_type, notes.subject_name
            FROM notes
            LEFT JOIN classes ON notes.class_id = classes.id
            WHERE notes.class_id IS NULL OR notes.class_id IN ({placeholders})
            ORDER BY notes.id DESC
        """, class_ids)
        notes = cursor.fetchall()
    else:
        classes = []
        notes = []
    conn.close()

    return render_template("lms.html", classes=classes, notes=notes)


@app.route("/add_note", methods=["POST"])
def add_note():
    if not faculty_required():
        return redirect("/")

    title = request.form["title"]
    content = request.form.get("content", "")
    subject_name = request.form.get("subject_name", "").strip()
    class_id = request.form.get("class_id") or None
    resource_type = request.form.get("resource_type", "Notes")
    allowed_classes = get_faculty_class_ids(session["faculty_id"])
    if class_id and int(class_id) not in allowed_classes:
        return redirect("/lms")
    uploaded_file = request.files.get("note_file")
    file_name = None

    if uploaded_file and uploaded_file.filename:
        file_name = secure_filename(uploaded_file.filename)
        uploaded_file.save(os.path.join(UPLOAD_FOLDER, file_name))

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO notes(title, content, file_name, subject_name, class_id, resource_type)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (title, content, file_name, subject_name, class_id, resource_type),
    )
    conn.commit()
    conn.close()

    return redirect("/lms")


@app.route("/reports")
def reports():
    if not faculty_required():
        return redirect("/")

    selected_class_id = request.args.get("class_id", type=int)
    class_ids = get_faculty_class_ids(session["faculty_id"])
    conn = connect_db()
    cursor = conn.cursor()
    if class_ids:
        placeholders = ",".join("?" for _ in class_ids)
        cursor.execute(f"SELECT id, name FROM classes WHERE id IN ({placeholders}) ORDER BY name", class_ids)
        classes = cursor.fetchall()
        if selected_class_id not in class_ids:
            selected_class_id = None
        if selected_class_id:
            cursor.execute("""
                SELECT students.id, students.name, students.department, students.attendance,
                       students.fees_paid, students.class_id, classes.name, students.sem_number
                FROM students
                LEFT JOIN classes ON students.class_id = classes.id
                WHERE students.class_id=?
                ORDER BY classes.name, students.name
            """, (selected_class_id,))
            students_data = cursor.fetchall()
        else:
            students_data = []
    else:
        classes = []
        students_data = []
    cursor.execute("""
        SELECT subject_name
        FROM faculty_class_subjects
        WHERE faculty_id=?
    """, (session["faculty_id"],))
    subject_names = [row[0] for row in cursor.fetchall()]
    selected_classes = [class_item for class_item in classes if class_item[0] == selected_class_id]
    class_reports = build_class_performance(cursor, selected_classes, students_data, subject_names) if selected_class_id else []
    conn.close()

    return render_template(
        "reports.html",
        class_reports=class_reports,
        classes=classes,
        selected_class_id=selected_class_id,
    )


@app.route("/tests")
def tests():
    if not faculty_required():
        return redirect("/")

    class_ids = get_faculty_class_ids(session["faculty_id"])
    conn = connect_db()
    cursor = conn.cursor()
    if class_ids:
        placeholders = ",".join("?" for _ in class_ids)
        cursor.execute(f"SELECT id, name FROM classes WHERE id IN ({placeholders}) ORDER BY name", class_ids)
        classes = cursor.fetchall()
        cursor.execute(f"""
            SELECT tests.id, tests.title, tests.subject_name, tests.test_date, tests.test_time,
                   tests.end_time, classes.name, tests.is_published, tests.test_type
            FROM tests
            LEFT JOIN classes ON tests.class_id = classes.id
            WHERE tests.class_id IS NULL OR tests.class_id IN ({placeholders})
            ORDER BY tests.id DESC
        """, class_ids)
        test_rows = cursor.fetchall()
    else:
        classes = []
        cursor.execute("""
            SELECT tests.id, tests.title, tests.subject_name, tests.test_date, tests.test_time,
                   tests.end_time, classes.name, tests.is_published, tests.test_type
            FROM tests
            LEFT JOIN classes ON tests.class_id = classes.id
            WHERE tests.class_id IS NULL
            ORDER BY tests.id DESC
        """)
        test_rows = cursor.fetchall()
    conn.close()

    return render_template(
        "tests.html",
        classes=classes,
        tests=test_rows,
    )


@app.route("/add_test", methods=["POST"])
def add_test():
    if not faculty_required():
        return redirect("/")

    title = request.form["title"]
    subject_name = request.form.get("subject_name", "").strip()
    test_type = request.form.get("test_type", "Short Answer")
    if test_type not in {"Quiz", "Short Answer"}:
        test_type = "Short Answer"
    class_id = request.form.get("class_id") or None
    allowed_classes = get_faculty_class_ids(session["faculty_id"])
    if class_id and int(class_id) not in allowed_classes:
        return redirect("/tests")
    test_date = request.form["test_date"]
    test_time = request.form["start_time"]
    end_time = request.form["end_time"]
    try:
        start_at, end_at, duration_minutes = get_test_window(test_date, test_time, None, end_time)
    except ValueError:
        return redirect("/tests")
    if end_at <= start_at:
        return redirect("/tests")
    duration = f"{duration_minutes} minutes"

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO tests(title, subject_name, class_id, test_date, test_time, end_time, duration, test_type, is_published)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
        """,
        (title, subject_name, class_id, test_date, test_time, end_time, duration, test_type),
    )
    conn.commit()
    conn.close()

    return redirect("/tests")


@app.route("/test_editor/<int:test_id>")
def test_editor(test_id):
    if not faculty_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    if not faculty_can_manage_test(cursor, test_id):
        conn.close()
        return redirect("/tests")

    cursor.execute("""
        SELECT tests.id, tests.title, tests.subject_name, tests.test_date, tests.test_time,
               tests.end_time, classes.name, tests.is_published, tests.test_type
        FROM tests
        LEFT JOIN classes ON tests.class_id = classes.id
        WHERE tests.id=?
    """, (test_id,))
    test = cursor.fetchone()
    cursor.execute("""
        SELECT id, question, answer, option_a, option_b, option_c, option_d, COALESCE(marks, 1)
        FROM test_questions
        WHERE test_id=?
        ORDER BY id
    """, (test_id,))
    questions = cursor.fetchall()
    cursor.execute("""
        SELECT student_answers.id, students.name, students.department, students.sem_number,
               test_questions.question, student_answers.submitted_answer, student_answers.awarded_marks,
               COALESCE(test_questions.marks, 1),
               student_test_attempts.score, student_test_attempts.total_questions,
               student_test_attempts.submitted_at
        FROM student_answers
        INNER JOIN students ON student_answers.student_id = students.id
        INNER JOIN test_questions ON student_answers.question_id = test_questions.id
        INNER JOIN student_test_attempts ON student_answers.attempt_id = student_test_attempts.id
        WHERE student_answers.test_id=?
        ORDER BY students.name, test_questions.id
    """, (test_id,))
    submitted_answers = cursor.fetchall()
    conn.close()

    return render_template(
        "test_editor.html",
        test=test,
        questions=questions,
        submitted_answers=submitted_answers,
    )


@app.route("/publish_test/<int:test_id>", methods=["POST"])
def publish_test(test_id):
    if not faculty_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    if not faculty_can_manage_test(cursor, test_id):
        conn.close()
        return redirect("/tests")
    cursor.execute("UPDATE tests SET is_published=1 WHERE id=?", (test_id,))
    conn.commit()
    conn.close()

    return redirect_back("/tests")


@app.route("/delete_test/<int:test_id>", methods=["POST"])
def delete_test(test_id):
    if not faculty_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    if not faculty_can_manage_test(cursor, test_id):
        conn.close()
        return redirect("/tests")
    cursor.execute("DELETE FROM student_answers WHERE test_id=?", (test_id,))
    cursor.execute("DELETE FROM student_test_attempts WHERE test_id=?", (test_id,))
    cursor.execute("DELETE FROM test_questions WHERE test_id=?", (test_id,))
    cursor.execute("DELETE FROM tests WHERE id=?", (test_id,))
    conn.commit()
    conn.close()

    return redirect("/tests")


@app.route("/add_question/<int:test_id>", methods=["POST"])
def add_question(test_id):
    if not faculty_required():
        return redirect("/")

    question = request.form["question"]
    answer = request.form.get("answer", "").strip()
    option_a = request.form.get("option_a", "").strip()
    option_b = request.form.get("option_b", "").strip()
    option_c = request.form.get("option_c", "").strip()
    option_d = request.form.get("option_d", "").strip()
    marks = request.form.get("marks", type=int) or 1
    marks = max(1, min(100, marks))

    conn = connect_db()
    cursor = conn.cursor()
    if not faculty_can_manage_test(cursor, test_id):
        conn.close()
        return redirect("/tests")
    cursor.execute(
        """
        INSERT INTO test_questions(test_id, question, answer, option_a, option_b, option_c, option_d, marks)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (test_id, question, answer, option_a, option_b, option_c, option_d, marks),
    )
    conn.commit()
    conn.close()

    return redirect(f"/test_editor/{test_id}")


@app.route("/delete_question/<int:question_id>", methods=["POST"])
def delete_question(question_id):
    if not faculty_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT test_id FROM test_questions WHERE id=?", (question_id,))
    question = cursor.fetchone()
    if not question or not faculty_can_manage_test(cursor, question[0]):
        conn.close()
        return redirect("/tests")
    cursor.execute("DELETE FROM student_answers WHERE question_id=?", (question_id,))
    cursor.execute("DELETE FROM test_questions WHERE id=?", (question_id,))
    conn.commit()
    conn.close()

    return redirect_back(f"/test_editor/{question[0]}")


@app.route("/mark_answer/<int:answer_id>", methods=["POST"])
def mark_answer(answer_id):
    if not faculty_required():
        return redirect("/")

    awarded_marks = request.form.get("awarded_marks", type=int)
    if awarded_marks is None:
        awarded_marks = 0
    awarded_marks = max(0, min(1, awarded_marks))

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT student_answers.attempt_id, student_answers.test_id, COALESCE(test_questions.marks, 1)
        FROM student_answers
        INNER JOIN test_questions ON student_answers.question_id = test_questions.id
        WHERE student_answers.id=?
    """, (answer_id,))
    answer_row = cursor.fetchone()
    if not answer_row or not faculty_can_manage_test(cursor, answer_row[1]):
        conn.close()
        return redirect("/tests")
    awarded_marks = max(0, min(answer_row[2] or 1, awarded_marks))

    cursor.execute("UPDATE student_answers SET awarded_marks=? WHERE id=?", (awarded_marks, answer_id))
    cursor.execute("""
        SELECT COALESCE(SUM(COALESCE(student_answers.awarded_marks, 0)), 0),
               COALESCE(SUM(COALESCE(test_questions.marks, 1)), 0)
        FROM student_answers
        INNER JOIN test_questions ON student_answers.question_id = test_questions.id
        WHERE student_answers.attempt_id=?
    """, (answer_row[0],))
    score, total_marks = cursor.fetchone()
    cursor.execute("""
        UPDATE student_test_attempts
        SET score=?, total_questions=?
        WHERE id=?
    """, (score, total_marks, answer_row[0]))
    conn.commit()
    conn.close()

    return redirect_back(f"/test_editor/{answer_row[1]}")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.route("/add_faculty", methods=["POST"])
def add_faculty():
    if not admin_required():
        return redirect("/")

    name = request.form["name"]
    department = request.form["department"]
    username = request.form["username"]
    password = request.form["password"]
    primary_subject = request.form["primary_subject"]

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR IGNORE INTO faculty_accounts(name, department, username, password, primary_subject)
        VALUES (?, ?, ?, ?, ?)
    """, (name, department, username, password, primary_subject))
    conn.commit()
    conn.close()

    return redirect("/faculty_management")


@app.route("/delete_faculty/<int:faculty_id>", methods=["POST"])
def delete_faculty(faculty_id):
    if not admin_required():
        return redirect("/")
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM faculty_class_subjects WHERE faculty_id=?", (faculty_id,))
    cursor.execute("DELETE FROM faculty_attendance WHERE faculty_id=?", (faculty_id,))
    cursor.execute("UPDATE timetable SET faculty_id=NULL WHERE faculty_id=?", (faculty_id,))
    cursor.execute("DELETE FROM faculty_accounts WHERE id=?", (faculty_id,))
    conn.commit()
    conn.close()
    return redirect("/faculty_management")


@app.route("/assign_faculty_subject", methods=["POST"])
def assign_faculty_subject():
    if not admin_required():
        return redirect("/")

    faculty_id = request.form["faculty_id"]
    class_id = request.form["class_id"]
    subject_name = request.form["subject_name"]

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO faculty_class_subjects(faculty_id, class_id, subject_name)
        VALUES (?, ?, ?)
    """, (faculty_id, class_id, subject_name))
    conn.commit()
    conn.close()

    return redirect("/faculty_management")


@app.route("/mark_faculty_attendance", methods=["POST"])
def mark_faculty_attendance():
    if not admin_required():
        return redirect("/")

    attendance_date = request.form["attendance_date"]
    faculty_ids = request.form.getlist("faculty_ids")

    attendance_entries = []
    for faculty_id in faculty_ids:
        status = request.form.get(f"status_{faculty_id}")
        if not status:
            continue
        attendance_entries.append((faculty_id, attendance_date, status))

    conn = connect_db()
    cursor = conn.cursor()
    cursor.executemany("""
        INSERT INTO faculty_attendance(faculty_id, attendance_date, status)
        VALUES (?, ?, ?)
        ON CONFLICT(faculty_id, attendance_date)
        DO UPDATE SET status=excluded.status
    """, attendance_entries)
    conn.commit()
    conn.close()

    return redirect_back("/admin_faculty_attendance")


@app.route("/add_timetable_entry", methods=["POST"])
def add_timetable_entry():
    if not admin_required():
        return redirect("/")

    class_id = request.form["class_id"]
    faculty_id = request.form["faculty_id"]
    subject_name = request.form["subject_name"]
    day_name = request.form["day_name"]
    slot_key = request.form["slot_key"]
    slot = get_slot_by_key(slot_key)
    if not slot or slot["kind"] != "class":
        return redirect_back("/admin_timetable")
    start_time = slot["start"]
    end_time = slot["end"]

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        DELETE FROM timetable
        WHERE class_id=? AND day_name=? AND start_time=? AND end_time=?
    """, (class_id, day_name, start_time, end_time))
    cursor.execute("""
        INSERT INTO timetable(class_id, faculty_id, subject_name, day_name, start_time, end_time)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (class_id, faculty_id, subject_name, day_name, start_time, end_time))
    conn.commit()
    conn.close()

    return redirect_back("/admin_timetable")


@app.route("/save_timetable_profile", methods=["POST"])
def save_timetable_profile():
    if not admin_required():
        return redirect("/")

    class_id = request.form["class_id"]
    program_name = request.form.get("program_name", "")
    semester_name = request.form.get("semester_name", "")
    batch_name = request.form.get("batch_name", "")
    effective_from = request.form.get("effective_from", "")
    section_name = request.form.get("section_name", "")

    conn = connect_db()
    cursor = conn.cursor()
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
    """, (class_id, program_name, semester_name, batch_name, effective_from, section_name))
    conn.commit()
    conn.close()

    return redirect_back("/admin_timetable")


@app.route("/save_timetable_grid", methods=["POST"])
def save_timetable_grid():
    if not admin_required():
        return redirect("/")

    class_id = request.form.get("class_id", type=int)
    if not class_id:
        return redirect("/admin_timetable")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM timetable WHERE class_id=?", (class_id,))

    for day_name in TIMETABLE_DAYS:
        for slot in TIMETABLE_SLOTS:
            if slot["kind"] != "class":
                continue
            field_suffix = f"{day_name}_{slot['key']}"
            subject_name = request.form.get(f"subject_{field_suffix}", "").strip()
            faculty_id = request.form.get(f"faculty_{field_suffix}") or None

            if not subject_name:
                continue

            cursor.execute("""
                INSERT INTO timetable(class_id, faculty_id, subject_name, day_name, start_time, end_time)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (class_id, faculty_id, subject_name, day_name, slot["start"], slot["end"]))

    conn.commit()
    conn.close()

    return redirect(f"/admin_timetable?class_id={class_id}")


@app.route("/delete_timetable_class", methods=["POST"])
def delete_timetable_class():
    if not admin_required():
        return redirect("/")

    class_id = request.form.get("class_id", type=int)
    if not class_id:
        return redirect("/admin_timetable")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM timetable WHERE class_id=?", (class_id,))
    conn.commit()
    conn.close()

    return redirect(f"/admin_timetable?class_id={class_id}")


@app.route("/delete_timetable_entry/<int:entry_id>", methods=["POST"])
def delete_timetable_entry(entry_id):
    if not admin_required():
        return redirect("/")

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM timetable WHERE id=?", (entry_id,))
    conn.commit()
    conn.close()

    return redirect_back("/admin_timetable")


if __name__ == "__main__":
    app.run(debug=True)
