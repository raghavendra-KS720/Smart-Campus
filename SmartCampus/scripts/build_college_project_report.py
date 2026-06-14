from __future__ import annotations

import sqlite3
import json
import uuid
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "generated_report"
ASSET_DIR = OUT_DIR / "college_report_assets"
OUT_DOCX = OUT_DIR / "SmartCampus_Final_60_Page_Project_Report.docx"
OUT_STARUML = OUT_DIR / "SmartCampus_StarUML_Editable_Diagrams.mdj"

PROJECT_TITLE = "SmartCampus: An Integrated Academic Management System"
STUDENT_NAME = "Diganth M Gowda"
USN = "U03CH23S0010"
GUIDE = "Mr. Vasudevarao M."
COLLEGE = "DAYANANDA SAGAR BUSINESS ACADEMY"
INSTITUTION = "DAYANANDA SAGAR INSTITUTIONS"
ADDRESS = "Udayapura, Opp. Art of Living, Kanakapura Main Road, Bangalore - 560082"
ACADEMIC_YEAR = "2025-2026"

INK = (20, 24, 32)
BLUE = (31, 77, 121)
LINE = (80, 96, 120)
FILL = (248, 250, 252)


def font_path(bold=False):
    candidates = [
        Path("C:/Windows/Fonts/timesbd.ttf" if bold else "C:/Windows/Fonts/times.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


def load_font(size, bold=False):
    path = font_path(bold)
    if path:
        return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def wrap(draw, text, font, width):
    words = str(text).split()
    lines, current = [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textbbox((0, 0), trial, font=font)[2] <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def rect_text(draw, box, text, font, fill=INK, align="center", padding=14):
    x1, y1, x2, y2 = box
    lines = wrap(draw, text, font, x2 - x1 - padding * 2)
    line_h = font.size + 5
    y = y1 + ((y2 - y1) - len(lines) * line_h) / 2
    for line in lines:
        w = draw.textbbox((0, 0), line, font=font)[2]
        x = x1 + padding if align == "left" else x1 + ((x2 - x1) - w) / 2
        draw.text((x, y), line, font=font, fill=fill)
        y += line_h


def arrow(draw, start, end, fill=LINE, width=3):
    draw.line([start, end], fill=fill, width=width)
    sx, sy = start
    ex, ey = end
    if abs(ex - sx) > abs(ey - sy):
        sign = 1 if ex > sx else -1
        pts = [(ex, ey), (ex - sign * 16, ey - 8), (ex - sign * 16, ey + 8)]
    else:
        sign = 1 if ey > sy else -1
        pts = [(ex, ey), (ex - 8, ey - sign * 16), (ex + 8, ey - sign * 16)]
    draw.polygon(pts, fill=fill)


def uml_box(draw, box, title, body=None, stereotype=None):
    x1, y1, x2, y2 = box
    draw.rectangle(box, fill="white", outline=LINE, width=3)
    draw.rectangle((x1, y1, x2, y1 + 46), fill=(236, 241, 247), outline=LINE, width=2)
    top = f"<<{stereotype}>>\n{title}" if stereotype else title
    rect_text(draw, (x1 + 4, y1 + 2, x2 - 4, y1 + 44), top, load_font(22, True), fill=BLUE)
    if body:
        y = y1 + 58
        small = load_font(18)
        for item in body:
            draw.text((x1 + 16, y), item, font=small, fill=INK)
            y += 25


def save_architecture():
    img = Image.new("RGB", (1650, 1050), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 40), "System Architecture Diagram", font=load_font(44, True), fill=BLUE)
    uml_box(d, (80, 170, 390, 520), "Users", ["Admin", "Faculty", "Student"], "actors")
    uml_box(d, (560, 120, 1050, 290), "Presentation Layer", ["Jinja HTML templates", "Bootstrap/custom CSS", "Role dashboards"], "client")
    uml_box(d, (560, 410, 1050, 640), "Flask Application Layer", ["Routes and controllers", "Session authorization", "Business calculations", "Upload handling"], "server")
    uml_box(d, (1220, 150, 1540, 430), "SQLite Database", ["students", "timetable", "tests", "notes", "attendance"], "database")
    uml_box(d, (1220, 540, 1540, 720), "Static Storage", ["branding assets", "uploaded notes", "profile photos"], "files")
    for s, e in [((390, 330), (560, 205)), ((805, 290), (805, 410)), ((1050, 525), (1220, 285)), ((1050, 555), (1220, 630)), ((1220, 315), (1050, 550))]:
        arrow(d, s, e)
    d.text((90, 850), "SmartCampus uses a three-layer web architecture: browser views, Flask route/business logic, and SQLite persistence.", font=load_font(26), fill=INK)
    path = ASSET_DIR / "architecture_staruml_style.png"
    img.save(path)
    return path


def save_use_case():
    img = Image.new("RGB", (1650, 1050), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 40), "Use Case Diagram", font=load_font(44, True), fill=BLUE)
    d.rectangle((420, 120, 1280, 900), outline=LINE, width=3)
    d.text((455, 135), "SmartCampus System", font=load_font(26, True), fill=BLUE)
    actors = {"Admin": (150, 220), "Faculty": (150, 520), "Student": (150, 800)}
    use_cases = [
        ("Manage Classes and Users", 620, 230),
        ("Prepare Timetable", 960, 230),
        ("Mark Attendance", 630, 430),
        ("Upload LMS Resources", 980, 430),
        ("Create and Publish Tests", 650, 630),
        ("Submit Tests and View Results", 1000, 630),
        ("View Reports and Dashboard", 820, 800),
    ]
    f_actor = load_font(24, True)
    f_uc = load_font(22)
    for name, (x, y) in actors.items():
        d.ellipse((x - 20, y - 70, x + 20, y - 30), outline=INK, width=3)
        d.line((x, y - 30, x, y + 55), fill=INK, width=3)
        d.line((x - 45, y + 5, x + 45, y + 5), fill=INK, width=3)
        d.line((x, y + 55, x - 40, y + 110), fill=INK, width=3)
        d.line((x, y + 55, x + 40, y + 110), fill=INK, width=3)
        d.text((x - 45, y + 122), name, font=f_actor, fill=INK)
    for title, x, y in use_cases:
        d.ellipse((x - 170, y - 55, x + 170, y + 55), outline=LINE, width=3, fill=FILL)
        rect_text(d, (x - 145, y - 40, x + 145, y + 40), title, f_uc)
    links = [
        ((195, 225), (450, 230)), ((195, 225), (790, 230)), ((195, 225), (820, 800)),
        ((195, 525), (460, 430)), ((195, 525), (810, 430)), ((195, 525), (480, 630)),
        ((195, 805), (830, 630)), ((195, 805), (820, 800)),
    ]
    for s, e in links:
        d.line([s, e], fill=(120, 130, 145), width=2)
    path = ASSET_DIR / "use_case_staruml_style.png"
    img.save(path)
    return path


def save_dfd():
    img = Image.new("RGB", (1650, 1050), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 40), "Data Flow Diagram - Level 1", font=load_font(44, True), fill=BLUE)
    for label, box in [
        ("Admin", (80, 200, 330, 310)), ("Faculty", (80, 470, 330, 580)), ("Student", (80, 730, 330, 840)),
        ("D1 SQLite Data Stores", (1240, 370, 1570, 560)),
    ]:
        d.rectangle(box, fill=FILL, outline=LINE, width=3)
        rect_text(d, box, label, load_font(24, True), fill=BLUE)
    processes = [
        ("1.0 Authentication", (560, 150, 980, 260)),
        ("2.0 Academic Master Data", (560, 310, 980, 420)),
        ("3.0 Attendance and Timetable", (560, 470, 980, 580)),
        ("4.0 LMS and Tests", (560, 630, 980, 740)),
        ("5.0 Reports and Metrics", (560, 790, 980, 900)),
    ]
    for label, box in processes:
        d.rounded_rectangle(box, radius=54, fill="white", outline=LINE, width=3)
        rect_text(d, box, label, load_font(24), fill=INK)
        arrow(d, (330, (box[1] + box[3]) // 2), (560, (box[1] + box[3]) // 2), width=2)
        arrow(d, (980, (box[1] + box[3]) // 2), (1240, 465), width=2)
    arrow(d, (1240, 520), (980, 845), width=2)
    path = ASSET_DIR / "dfd_staruml_style.png"
    img.save(path)
    return path


def save_workflow():
    img = Image.new("RGB", (1650, 950), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 40), "Workflow Diagram", font=load_font(44, True), fill=BLUE)
    steps = [
        "Login and Role Validation",
        "Open Role Dashboard",
        "Select Academic Module",
        "Submit Form or Request",
        "Validate and Store in SQLite",
        "Update Dashboard, Reports and Views",
    ]
    x, y = 90, 260
    for i, step in enumerate(steps):
        box = (x + i * 250, y, x + i * 250 + 210, y + 120)
        d.rounded_rectangle(box, radius=8, fill=FILL, outline=LINE, width=3)
        rect_text(d, box, step, load_font(22, True), fill=INK)
        if i < len(steps) - 1:
            arrow(d, (box[2], y + 60), (box[2] + 40, y + 60))
    for label, yy in [("Admin: class, faculty, timetable, events", 500), ("Faculty: attendance, LMS notes, tests", 610), ("Student: resources, tests, history, recommendations", 720)]:
        d.rectangle((190, yy, 1460, yy + 70), fill="white", outline=(170, 180, 195), width=2)
        d.text((220, yy + 20), label, font=load_font(24), fill=BLUE)
    path = ASSET_DIR / "workflow_staruml_style.png"
    img.save(path)
    return path


def save_module():
    img = Image.new("RGB", (1650, 950), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 40), "Module Diagram", font=load_font(44, True), fill=BLUE)
    core = (630, 360, 1020, 500)
    d.rectangle(core, fill=(236, 241, 247), outline=LINE, width=3)
    rect_text(d, core, "SmartCampus Core\napp.py + SQLite", load_font(26, True), fill=BLUE)
    modules = [
        ("Authentication", 90, 160), ("Admin Management", 90, 640), ("Faculty Workspace", 610, 690),
        ("Student Portal", 1190, 640), ("LMS + Tests", 610, 100), ("Reports", 1190, 160),
    ]
    for label, x, y in modules:
        box = (x, y, x + 330, y + 120)
        d.rectangle(box, fill="white", outline=LINE, width=3)
        rect_text(d, box, label, load_font(24, True), fill=INK)
        arrow(d, ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), ((core[0] + core[2]) // 2, (core[1] + core[3]) // 2), width=2)
    path = ASSET_DIR / "module_staruml_style.png"
    img.save(path)
    return path


def save_er(schema):
    img = Image.new("RGB", (1900, 1280), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 40), "ER Diagram / Database Design", font=load_font(44, True), fill=BLUE)
    selected = {
        "classes": (60, 150), "students": (60, 410), "faculty_accounts": (500, 150),
        "faculty_class_subjects": (500, 430), "timetable": (970, 150),
        "student_attendance": (970, 430), "notes": (1410, 150),
        "tests": (500, 750), "test_questions": (970, 780), "student_test_attempts": (60, 760),
        "student_answers": (1410, 760),
    }
    for table_name, (x, y) in selected.items():
        cols = [c["name"] for c in schema.get(table_name, [])][:8]
        h = 58 + len(cols) * 28
        uml_box(d, (x, y, x + 360, y + h), table_name, cols, "table")
    for s, e in [
        ((420, 210), (500, 505)), ((420, 210), (60, 510)), ((860, 230), (970, 230)),
        ((860, 500), (970, 500)), ((420, 840), (500, 830)), ((860, 835), (970, 850)),
        ((1330, 850), (1410, 850)), ((1130, 560), (260, 760)), ((420, 230), (1410, 230)),
    ]:
        arrow(d, s, e, width=2)
    path = ASSET_DIR / "er_staruml_style.png"
    img.save(path)
    return path


def save_class_diagram():
    img = Image.new("RGB", (1900, 1250), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 40), "Class Diagram", font=load_font(44, True), fill=BLUE)

    classes = {
        "UserSession": ((70, 150, 410, 340), ["user_type", "user_id", "username"], ["login()", "logout()", "authorizeRole()"]),
        "AdminController": ((520, 120, 890, 360), ["dashboard_metrics", "selected_class"], ["manageStudents()", "manageFaculty()", "manageFees()", "createVacancy()"]),
        "FacultyController": ((1010, 120, 1380, 360), ["faculty_id", "assigned_subjects"], ["markAttendance()", "uploadResource()", "createTest()", "raiseComplaint()"]),
        "StudentController": ((1480, 120, 1840, 360), ["student_id", "class_id"], ["viewAttendance()", "takeTest()", "applyJob()", "submitDoubt()"]),
        "AttendanceService": ((120, 500, 510, 760), ["attendance_date", "period_key", "status"], ["buildMonthView()", "summarizeAttendance()", "downloadReport()"]),
        "AssessmentService": ((610, 500, 1000, 760), ["test_id", "question_id", "marks"], ["publishTest()", "validateWindow()", "storeAnswer()", "calculateScore()"]),
        "PlacementService": ((1100, 500, 1490, 760), ["required_skills", "student_skills"], ["calculateJobMatch()", "storeApplication()", "exportApplicants()"]),
        "VoiceAssistantService": ((60, 900, 520, 1130), ["command_text", "predicted_intent", "confidence"], ["normalizeText()", "trainModel()", "predictIntent()", "navigate()"]),
        "WellnessService": ((630, 900, 1030, 1130), ["attendance_percent", "test_average", "inactivity"], ["trainWellnessModel()", "calculateRisk()", "saveSnapshot()"]),
        "Database": ((1160, 900, 1800, 1130), ["SQLite database.db", "students", "tests", "attendance", "jobs", "doubts"], ["connect_db()", "executeQuery()", "commit()"]),
    }
    for name, (box, attrs, methods) in classes.items():
        x1, y1, x2, y2 = box
        d.rectangle(box, fill="white", outline=LINE, width=3)
        d.rectangle((x1, y1, x2, y1 + 42), fill=(236, 241, 247), outline=LINE, width=2)
        rect_text(d, (x1, y1 + 2, x2, y1 + 40), name, load_font(22, True), fill=BLUE)
        sep_y = y1 + 42 + len(attrs) * 26 + 14
        d.line((x1, sep_y, x2, sep_y), fill=LINE, width=2)
        y = y1 + 54
        for attr in attrs:
            d.text((x1 + 14, y), f"- {attr}", font=load_font(18), fill=INK)
            y += 26
        y = sep_y + 12
        for method in methods:
            d.text((x1 + 14, y), f"+ {method}", font=load_font(18), fill=INK)
            y += 25
    for s, e in [
        ((410, 245), (520, 240)), ((890, 240), (1010, 240)), ((1380, 240), (1480, 240)),
        ((705, 360), (315, 500)), ((1195, 360), (805, 500)), ((1660, 360), (1295, 500)),
        ((315, 760), (290, 900)), ((805, 760), (830, 900)), ((1295, 760), (1480, 900)),
        ((520, 1015), (630, 1015)), ((1030, 1015), (1160, 1015)),
    ]:
        arrow(d, s, e, width=2)
    path = ASSET_DIR / "class_diagram_staruml_style.png"
    img.save(path)
    return path


def save_database_design_diagram():
    img = Image.new("RGB", (1900, 1250), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 40), "Database Design Diagram", font=load_font(44, True), fill=BLUE)
    groups = [
        ("User and Role Data", (70, 150, 520, 395), ["admin_credentials", "students", "faculty_accounts", "faculty_profile"]),
        ("Academic Master Data", (720, 150, 1160, 395), ["classes", "departments", "faculty_class_subjects", "timetable", "timetable_profiles"]),
        ("Attendance Data", (1370, 150, 1810, 395), ["student_attendance", "faculty_attendance"]),
        ("LMS and Assessment Data", (70, 530, 610, 815), ["notes", "tests", "test_questions", "student_test_attempts", "student_answers"]),
        ("Engagement and Support", (720, 530, 1260, 815), ["doubts", "doubt_messages", "doubt_matches", "complaints", "notifications", "events"]),
        ("AI, Wellness and Placement", (1370, 530, 1810, 815), ["job_vacancies", "job_applications", "student_skill_profiles", "wellness_score_history", "voice_history", "command_patterns", "assistant_predictions", "navigation_logs"]),
    ]
    for title, box, tables in groups:
        x1, y1, x2, y2 = box
        d.rounded_rectangle(box, radius=10, fill="white", outline=LINE, width=3)
        d.rectangle((x1, y1, x2, y1 + 48), fill=(236, 241, 247), outline=LINE, width=2)
        rect_text(d, (x1 + 4, y1 + 4, x2 - 4, y1 + 44), title, load_font(23, True), fill=BLUE)
        y = y1 + 68
        for table_name in tables:
            d.rectangle((x1 + 28, y, x2 - 28, y + 32), fill=(248, 250, 252), outline=(170, 180, 195), width=1)
            d.text((x1 + 44, y + 7), table_name, font=load_font(18), fill=INK)
            y += 36
    arrows = [
        ((520, 270), (720, 270), "class_id / faculty_id"),
        ((1160, 270), (1370, 270), "timetable_id"),
        ((520, 650), (70, 650), "student_id"),
        ((610, 650), (720, 650), "student_id / room_code"),
        ((1260, 650), (1370, 650), "student_id / job_id"),
        ((1590, 530), (1590, 395), "analytics"),
        ((300, 395), (300, 530), "login and profile"),
    ]
    for s, e, label in arrows:
        arrow(d, s, e, width=2)
        lx, ly = (s[0] + e[0]) // 2, (s[1] + e[1]) // 2
        d.text((lx - 70, ly - 28), label, font=load_font(16), fill=BLUE)
    d.text((80, 1010), "Design rule: role tables and class/timetable tables act as master data; operational tables store attendance, LMS, test, doubt, placement, wellness, and assistant activity.", font=load_font(22), fill=INK)
    d.text((80, 1060), "Primary keys are integer identifiers. Cross-table links are maintained through fields such as student_id, faculty_id, class_id, test_id, question_id, job_id, timetable_id, and room_code.", font=load_font(22), fill=INK)
    path = ASSET_DIR / "database_design_staruml_style.png"
    img.save(path)
    return path


def save_sequence_diagram():
    img = Image.new("RGB", (1900, 1250), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 40), "Sequence Diagram - Student Test and Progress Flow", font=load_font(44, True), fill=BLUE)
    participants = [
        ("Student", 150),
        ("Browser UI", 430),
        ("Flask Routes", 750),
        ("SQLite DB", 1080),
        ("Assessment Service", 1420),
        ("Dashboard/Report", 1720),
    ]
    top, bottom = 150, 1130
    for label, x in participants:
        d.rectangle((x - 105, top, x + 105, top + 54), fill=(236, 241, 247), outline=LINE, width=3)
        rect_text(d, (x - 100, top + 4, x + 100, top + 50), label, load_font(20, True), fill=BLUE)
        d.line((x, top + 54, x, bottom), fill=(140, 150, 165), width=2)
    messages = [
        (230, 150, 430, "Login with USN/name/password"),
        (310, 430, 750, "POST /student_login"),
        (390, 750, 1080, "Validate credentials"),
        (470, 1080, 750, "Student session data"),
        (550, 430, 750, "Open live test"),
        (630, 750, 1080, "Fetch test and questions"),
        (710, 1080, 750, "Question set"),
        (790, 150, 430, "Submit answers"),
        (870, 430, 750, "POST /student_test/<id>"),
        (950, 750, 1420, "Validate test window and score"),
        (1030, 1420, 1080, "Store attempt and answers"),
        (1110, 1080, 1720, "Updated marks and progress data"),
    ]
    for y, x1, x2, text in messages:
        arrow(d, (x1, y), (x2, y), width=2)
        d.text((min(x1, x2) + 16, y - 28), text, font=load_font(18), fill=INK)
    d.rectangle((690, 905, 1510, 1070), outline=(31, 77, 121), width=3)
    d.text((715, 930), "Score calculation uses test_questions.marks, submitted answers, and attempt totals.", font=load_font(20), fill=INK)
    d.text((715, 980), "Progress report then combines test history, subject marks, attendance, and wellness indicators.", font=load_font(20), fill=INK)
    path = ASSET_DIR / "sequence_diagram_staruml_style.png"
    img.save(path)
    return path


def mdj_id():
    return "AAAA" + uuid.uuid4().hex[:20]


def create_staruml_project(schema):
    """Create an editable StarUML model file matching the report diagrams."""
    project_id = mdj_id()
    model_id = mdj_id()

    def element(kind, name, owned=None):
        return {
            "_type": kind,
            "_id": mdj_id(),
            "name": name,
            "ownedElements": owned or [],
        }

    actors = [element("UMLActor", name) for name in ["Admin", "Faculty", "Student"]]
    use_cases = [
        element("UMLUseCase", name)
        for name in [
            "Manage Users and Classes",
            "Prepare Timetable",
            "Mark Attendance",
            "Upload LMS Resources",
            "Create and Evaluate Tests",
            "View Subject Progress",
            "Apply for Matching Placements",
            "Use AI Voice Assistant",
            "Submit and Join Doubt Rooms",
        ]
    ]
    components = [
        element("UMLComponent", name)
        for name in [
            "Browser UI",
            "Jinja Templates",
            "Flask Routes",
            "Session Authorization",
            "SQLite Database",
            "Static Upload Storage",
            "Voice NLP Engine",
            "Wellness Score Engine",
            "Placement Match Engine",
        ]
    ]
    table_classes = []
    for table_name in [
        "students",
        "faculty_accounts",
        "classes",
        "timetable",
        "student_attendance",
        "faculty_attendance",
        "notes",
        "tests",
        "test_questions",
        "student_answers",
        "student_test_attempts",
        "doubts",
        "doubt_messages",
        "job_vacancies",
        "job_applications",
        "student_skill_profiles",
        "voice_history",
        "wellness_score_history",
    ]:
        attributes = [
            {"_type": "UMLAttribute", "_id": mdj_id(), "name": col["name"], "type": col["type"]}
            for col in schema.get(table_name, [])[:10]
        ]
        table_classes.append(element("UMLClass", table_name, attributes))

    diagrams = [
        {"_type": "UMLUseCaseDiagram", "_id": mdj_id(), "name": "Use Case Diagram", "ownedViews": []},
        {"_type": "UMLComponentDiagram", "_id": mdj_id(), "name": "System Architecture Diagram", "ownedViews": []},
        {"_type": "UMLClassDiagram", "_id": mdj_id(), "name": "ER / Database Diagram", "ownedViews": []},
        {"_type": "UMLClassDiagram", "_id": mdj_id(), "name": "Database Design Diagram", "ownedViews": []},
        {"_type": "UMLClassDiagram", "_id": mdj_id(), "name": "Class Diagram", "ownedViews": []},
        {"_type": "UMLSequenceDiagram", "_id": mdj_id(), "name": "Sequence Diagram", "ownedViews": []},
        {"_type": "UMLActivityDiagram", "_id": mdj_id(), "name": "Academic Workflow Diagram", "ownedViews": []},
        {"_type": "UMLPackageDiagram", "_id": mdj_id(), "name": "Module Diagram", "ownedViews": []},
    ]
    project = {
        "_type": "Project",
        "_id": project_id,
        "name": "SmartCampus UML Diagrams",
        "ownedElements": [
            {
                "_type": "UMLModel",
                "_id": model_id,
                "name": "SmartCampus",
                "ownedElements": diagrams
                + actors
                + use_cases
                + components
                + table_classes
                + [
                    element("UMLPackage", "Admin Module"),
                    element("UMLPackage", "Faculty Module"),
                    element("UMLPackage", "Student Module"),
                    element("UMLPackage", "AI Voice Assistant Module"),
                    element("UMLPackage", "Placement Module"),
                    element("UMLPackage", "Attendance Module"),
                ],
            }
        ],
    }
    OUT_STARUML.write_text(json.dumps(project, indent=2), encoding="utf-8")
    return OUT_STARUML


def get_schema():
    conn = sqlite3.connect(ROOT / "database.db")
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    tables = [row[0] for row in cur.fetchall()]
    schema, counts = {}, {}
    for table in tables:
        cur.execute(f"PRAGMA table_info({table})")
        schema[table] = [{"name": r[1], "type": r[2], "pk": bool(r[5])} for r in cur.fetchall()]
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        counts[table] = cur.fetchone()[0]
    conn.close()
    return schema, counts


def project_stats(schema, counts):
    template_count = len(list((ROOT / "templates").glob("*.html")))
    static_count = len([p for p in (ROOT / "static").rglob("*") if p.is_file()])
    route_count = sum(1 for line in (ROOT / "app.py").read_text(encoding="utf-8").splitlines() if line.startswith("@app.route"))
    return {
        "Routes": route_count,
        "Templates": template_count,
        "Static assets": static_count,
        "Database tables": len(schema),
        "Student records": counts.get("students", 0),
        "Attendance rows": counts.get("student_attendance", 0),
        "Test attempts": counts.get("student_test_attempts", 0),
        "LMS notes/resources": counts.get("notes", 0),
    }


def add_page_border(section):
    sect_pr = section._sectPr
    old = sect_pr.find(qn("w:pgBorders"))
    if old is not None:
        sect_pr.remove(old)
    borders = OxmlElement("w:pgBorders")
    borders.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "double")
        el.set(qn("w:sz"), "12")
        el.set(qn("w:space"), "24")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    sect_pr.append(borders)


def add_page_number(section, start_at=None):
    section.footer.is_linked_to_previous = False
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.text = ""
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    if start_at is not None:
        sect_pr = section._sectPr
        old = sect_pr.find(qn("w:pgNumType"))
        if old is not None:
            sect_pr.remove(old)
        pg_num = OxmlElement("w:pgNumType")
        pg_num.set(qn("w:start"), str(start_at))
        sect_pr.append(pg_num)


def configure_section(section, with_page_number=False, start_at=None):
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.85)
    section.left_margin = Inches(0.85)
    section.right_margin = Inches(0.85)
    section.header_distance = Inches(0.35)
    section.footer_distance = Inches(0.35)
    add_page_border(section)
    if with_page_number:
        add_page_number(section, start_at)
    else:
        section.footer.is_linked_to_previous = False
        for paragraph in section.footer.paragraphs:
            paragraph.text = ""


def start_numbered_section(doc):
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section(section, with_page_number=True, start_at=1)
    return section


def setup_document(doc):
    section = doc.sections[0]
    configure_section(section, with_page_number=False)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.18
    normal.paragraph_format.space_after = Pt(6)
    for style_name, size in [("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12), ("Title", 18)]:
        style = styles[style_name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_before = Pt(8)
        style.paragraph_format.space_after = Pt(6)


def p(doc, text="", align=None, bold=False, size=12, italic=False):
    para = doc.add_paragraph()
    if align:
        para.alignment = align
    run = para.add_run(text)
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    return para


def h(doc, text, level=1, center=False):
    para = doc.add_heading(text, level=level)
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    return para


def bullet(doc, items):
    for item in items:
        para = doc.add_paragraph(style="List Bullet")
        run = para.add_run(item)
        run.font.name = "Times New Roman"
        run.font.size = Pt(12)


def number(doc, items):
    for item in items:
        para = doc.add_paragraph(style="List Number")
        run = para.add_run(item)
        run.font.name = "Times New Roman"
        run.font.size = Pt(12)


def set_cell_text(cell, text, bold=False, size=10, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    para = cell.paragraphs[0]
    para.alignment = align
    run = para.add_run(str(text))
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.bold = bold


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def table(doc, headers, rows, widths=None, font_size=10):
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    tbl.autofit = False
    tr_pr = tbl.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)
    for i, header in enumerate(headers):
        set_cell_text(tbl.rows[0].cells[i], header, True, font_size, WD_ALIGN_PARAGRAPH.CENTER)
        shade(tbl.rows[0].cells[i], "E8EEF5")
    for row in rows:
        cells = tbl.add_row().cells
        for i, value in enumerate(row):
            set_cell_text(cells[i], value, False, font_size)
    if widths:
        for row in tbl.rows:
            for i, cell in enumerate(row.cells):
                cell.width = Inches(widths[i])
    for row in tbl.rows:
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
    return tbl


def figure(doc, path, caption, width=6.2):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    shape = para.add_run().add_picture(str(path), width=Inches(width))
    shape._inline.docPr.set("descr", caption)
    shape._inline.docPr.set("title", caption)
    cap = p(doc, caption, WD_ALIGN_PARAGRAPH.CENTER, italic=True, size=10)
    cap.paragraph_format.space_after = Pt(8)


def code_block(doc, title, source_path, start, end):
    h(doc, title, 3)
    lines = source_path.read_text(encoding="utf-8").splitlines()
    for idx in range(start - 1, min(end, len(lines))):
        para = doc.add_paragraph()
        para.paragraph_format.space_after = Pt(0)
        run = para.add_run(f"{idx + 1:04d}: {lines[idx]}")
        run.font.name = "Courier New"
        run.font.size = Pt(8.5)


def add_paragraphs(doc, paragraphs):
    for text in paragraphs:
        p(doc, text)


def page_break(doc):
    doc.add_page_break()


def front_matter(doc):
    logo = ROOT / "static" / "branding" / "dsba-logo.png"
    for _ in range(2):
        p(doc, "")
    p(doc, "A project report on", WD_ALIGN_PARAGRAPH.CENTER, size=14)
    p(doc, PROJECT_TITLE, WD_ALIGN_PARAGRAPH.CENTER, True, 18)
    p(doc, "Submitted in practical fulfilment of the requirement for the award of the degree", WD_ALIGN_PARAGRAPH.CENTER, size=12)
    p(doc, "BACHELOR OF COMPUTER APPLICATIONS", WD_ALIGN_PARAGRAPH.CENTER, True, 16)
    p(doc, "Of", WD_ALIGN_PARAGRAPH.CENTER, size=12)
    p(doc, "By", WD_ALIGN_PARAGRAPH.CENTER, True, 14)
    p(doc, f"{STUDENT_NAME}\n{USN}", WD_ALIGN_PARAGRAPH.CENTER, True, 14)
    p(doc, "VI SEMESTER PROJECT", WD_ALIGN_PARAGRAPH.CENTER, True, 14)
    p(doc, "Under the guidance of", WD_ALIGN_PARAGRAPH.CENTER, size=12)
    p(doc, f"{GUIDE}\nAsst. Professor", WD_ALIGN_PARAGRAPH.CENTER, True, 12)
    if logo.exists():
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.add_run().add_picture(str(logo), width=Inches(1.1))
    p(doc, INSTITUTION, WD_ALIGN_PARAGRAPH.CENTER, True, 14)
    p(doc, COLLEGE, WD_ALIGN_PARAGRAPH.CENTER, True, 14)
    p(doc, ADDRESS, WD_ALIGN_PARAGRAPH.CENTER, size=11)
    p(doc, "Recognised by the Government of Karnataka, Permanently Affiliated to Bangalore University", WD_ALIGN_PARAGRAPH.CENTER, size=10)
    p(doc, "Approved by A.I.C.T.E, Accredited by NAAC & ISO 9001:2015 Certified", WD_ALIGN_PARAGRAPH.CENTER, size=10)
    page_break(doc)

    p(doc, "LABORATORY CERTIFICATE", WD_ALIGN_PARAGRAPH.CENTER, True, 16)
    p(doc, INSTITUTION, WD_ALIGN_PARAGRAPH.CENTER, True, 14)
    p(doc, COLLEGE, WD_ALIGN_PARAGRAPH.CENTER, True, 14)
    p(doc, ADDRESS, WD_ALIGN_PARAGRAPH.CENTER, size=11)
    p(doc, "Recognised by the Government of Karnataka, Permanently Affiliated to Bangalore University", WD_ALIGN_PARAGRAPH.CENTER, size=10)
    p(doc, "Approved by A.I.C.T.E, Accredited by NAAC & ISO 9001:2015 Certified", WD_ALIGN_PARAGRAPH.CENTER, size=10)
    p(doc, "BACHELOR OF COMPUTER APPLICATIONS", WD_ALIGN_PARAGRAPH.CENTER, True, 14)
    for _ in range(4):
        p(doc, "")
    cert = (
        f"This is to certify that Mr./Ms. {STUDENT_NAME} Bearing USN {USN} has successfully completed "
        f"the Project, Practical Subject prescribed by Bangalore University for the VI Semester BCA, "
        f"during the academic year {ACADEMIC_YEAR}."
    )
    p(doc, cert, size=12)
    for _ in range(5):
        p(doc, "")
    table(doc, ["Project Guide", "HOD", "Signature of Principal"], [
        (f"{GUIDE}\nAsst. Professor\nDSBA, BANGALORE", "Computer Applications\nDSBA, BANGALORE", "Dr. NIKITHA SREEKANTHASWAMY")
    ], [2.1, 2.1, 2.1], 10)
    p(doc, "\nExaminer 1:\n\nExaminer 2:", size=12)
    page_break(doc)

    h(doc, "Declaration", 1, True)
    p(doc, (
        f"I, {STUDENT_NAME}, student of VI SEM BCA, DAYANANDA SAGAR BUSINESS ACADEMY, bearing USN {USN}, "
        f"hereby declare that the project entitled {PROJECT_TITLE} has been carried out by me under the "
        f"supervision of Internal Guide Prof. Vasudevarao M. Submitted for fulfillment of the requirements "
        f"for BCA VI Semester project prescribed by Bangalore University during the academic year {ACADEMIC_YEAR}."
    ))
    for _ in range(8):
        p(doc, "")
    p(doc, f"Name: {STUDENT_NAME}", size=12)
    p(doc, "Signature:", size=12)
    page_break(doc)

    h(doc, "ACKNOWLEDGEMENT", 1, True)
    paragraphs = [
        f"I express my sincere gratitude to {COLLEGE} for providing the opportunity, resources, and academic environment required to complete this project report.",
        f"I am deeply thankful to {GUIDE}, Asst. Professor, for his continuous guidance, support, review suggestions, and encouragement throughout the development of SmartCampus.",
        "I also thank the Head of the Department, faculty members, classmates, and well-wishers for their valuable feedback during the planning, implementation, testing, and documentation phases of the project.",
        "Finally, I thank my family and friends for their motivation and support. Their encouragement helped me complete the project successfully and prepare this report in a professional manner.",
    ]
    for text in paragraphs:
        p(doc, text)
    for _ in range(5):
        p(doc, "")
    p(doc, f"Name: {STUDENT_NAME}", size=12)
    p(doc, "Signature:", size=12)
    page_break(doc)

    p(doc, "CONTENTS", WD_ALIGN_PARAGRAPH.CENTER, True, 16)
    contents = [
        ("", "ABSTRACT", ""),
        ("1", "INTRODUCTION\n1.1 PROJECT DESCRIPTION\n1.2 PROBLEM STATEMENT\n1.3 OBJECTIVES", ""),
        ("2", "LITERATURE SURVEY\n2.1 EXISTING SYSTEM\n2.2 PROPOSED SYSTEM", ""),
        ("3", "SOFTWARE REQUIREMENTS SPECIFICATION\n3.1 HARDWARE REQUIREMENTS\n3.2 SOFTWARE REQUIREMENTS\n3.3 TECHNOLOGIES USED", ""),
        ("4", "SYSTEM DESIGN ARCHITECTURE\n4.1 MODULE DESCRIPTION\n4.2 DATA FLOW DIAGRAM\n4.3 USE CASE DIAGRAM\n4.4 ER-DIAGRAM\n4.5 DATABASE DESIGN\n4.6 WORKFLOW DIAGRAM", ""),
        ("5", "IMPLEMENTATION\n5.1 SCREEN SHOTS\n5.2 SOURCE CODE\n5.3 IMPORTANT MODULES", ""),
        ("6", "SOFTWARE TESTING\n6.1 UNIT TESTING\n6.2 SYSTEM TESTING\n6.3 PERFORMANCE TESTING\n6.4 RELIABILITY TESTING\n6.5 SECURITY TESTING", ""),
        ("7", "RESULTS AND DISCUSSION\n7.1 ADVANTAGES\n7.2 FUTURE ENHANCEMENTS\n7.3 CONCLUSION", ""),
        ("8", "BIBLIOGRAPHY", ""),
    ]
    table(doc, ["CHAPTERS", "PARTICULARS", "PAGE NO."], contents, [1.0, 5.0, 1.0], 10)
    page_break(doc)

    p(doc, "FIGURE INDEX", WD_ALIGN_PARAGRAPH.CENTER, True, 16)
    figs = [
        ("1", "Figure 4.1", "System Architecture Diagram", ""),
        ("2", "Figure 4.2", "Module Diagram", ""),
        ("3", "Figure 4.3", "Data Flow Diagram", ""),
        ("4", "Figure 4.4", "Use Case Diagram", ""),
        ("5", "Figure 4.5", "ER Diagram / Database Design", ""),
        ("6", "Figure 4.6", "Workflow Diagram", ""),
        ("7", "Figure 5.1-5.8", "Application Screens", ""),
    ]
    table(doc, ["SL. NO.", "FIGURE NO.", "PARTICULARS", "PAGE NO."], figs, [0.8, 1.3, 4.1, 0.8], 10)
    page_break(doc)

    p(doc, "TABLE INDEX", WD_ALIGN_PARAGRAPH.CENTER, True, 16)
    tabs = [
        ("1", "Table 3.1", "Hardware Requirements", ""),
        ("2", "Table 3.2", "Software Requirements", ""),
        ("3", "Table 4.1", "Module Description", ""),
        ("4", "Table 4.2", "Database Tables", ""),
        ("5", "Table 6.1", "Testing Summary", ""),
        ("6", "Table 7.1", "Advantages", ""),
    ]
    table(doc, ["SL. NO.", "TABLE NO.", "PARTICULARS", "PAGE NO."], tabs, [0.8, 1.2, 4.2, 0.8], 10)
    page_break(doc)


def body(doc, schema, counts, assets):
    stats = project_stats(schema, counts)
    h(doc, "ABSTRACT", 1, True)
    p(doc, (
        "SmartCampus is an integrated academic management system developed to simplify the daily academic "
        "activities of a college environment. The project combines administration, faculty operations, student "
        "services, attendance, timetable, learning resources, online tests, notifications, reports, and profile "
        "management inside a single web application."
    ))
    p(doc, (
        "The system is implemented using Python Flask as the backend framework, Jinja templates for dynamic "
        "HTML rendering, Bootstrap and custom CSS for the interface, and SQLite as the relational database. "
        "The actual project implementation contains role-based login, dashboard summaries, timetable-linked "
        "attendance marking, LMS resource upload, test scheduling, question management, answer submission, "
        "manual/automatic score handling, and performance metrics."
    ))
    p(doc, (
        f"The live database contains {stats['Database tables']} tables, {stats['Student records']} student records, "
        f"{stats['Attendance rows']} student attendance rows, {stats['LMS notes/resources']} LMS resources, and "
        f"{stats['Test attempts']} student test attempts. These records show that the project is not only a static "
        "interface but a working academic portal with persistent data and connected workflows."
    ))
    p(doc, (
        "The upgraded version of the system further includes a placement module with skill-based job matching, "
        "a fees management page, a subject-mapped doubt matching module, father/guardian details for parent "
        "communication, and a wellness score engine for identifying students who may require academic support. "
        "These features make the application closer to a practical EdTech and campus administration platform."
    ))
    p(doc, (
        "A natural-language voice assistant is also integrated into the LMS. The assistant accepts spoken or typed "
        "commands, converts flexible human phrases into predicted intents, and navigates to dashboards, attendance, "
        "LMS notes, tests, placement, doubts, profile, and other modules. The implementation uses browser speech "
        "recognition, text-to-speech feedback, command history, and a lightweight trained intent model."
    ))
    p(doc, (
        "The report is prepared from the actual project files, templates, static assets, database schema, seeded "
        "records, screenshots, and implementation logic. The system diagrams are supplied both as report images "
        "and as an editable StarUML project file so that the architecture, use case, workflow, module, and database "
        "models can be opened and modified in a UML tool."
    ))
    start_numbered_section(doc)

    h(doc, "CHAPTER 1: INTRODUCTION", 1)
    p(doc, (
        "Educational institutions handle large volumes of academic information such as student records, faculty "
        "details, class timetables, attendance, learning materials, assessments, events, and progress reports. "
        "When these activities are performed manually or through disconnected tools, the process becomes slow, "
        "repetitive, and error-prone. SmartCampus addresses this issue by providing one role-based web portal "
        "for the major academic workflows of a college."
    ))
    h(doc, "1.1 PROJECT DESCRIPTION", 2)
    p(doc, (
        "SmartCampus is a Flask-based web application that separates access for administrators, faculty members, "
        "and students. The administrator manages institutional master data such as classes, departments, faculty, "
        "students, timetable profiles, events, notifications, and user accounts. Faculty members manage assigned "
        "subjects, class attendance, LMS resources, tests, questions, submitted answers, and performance reports. "
        "Students access attendance, LMS materials, tests, test history, dashboard performance, profile data, and "
        "study recommendations."
    ))
    table(doc, ["Project Fact", "Value"], list(stats.items()), [2.3, 4.4], 10)
    h(doc, "1.2 PROBLEM STATEMENT", 2)
    p(doc, (
        "The main problem is the absence of a single, simple, and centralized system for handling everyday campus "
        "academic activities. Manual registers and isolated files make it difficult to produce reliable reports, "
        "track attendance accurately, distribute resources consistently, or provide students with immediate access "
        "to tests and academic status."
    ))
    h(doc, "1.3 OBJECTIVES", 2)
    bullet(doc, [
        "To develop a role-based academic portal for admin, faculty, and student users.",
        "To maintain student, faculty, class, department, timetable, attendance, LMS, test, and report data in a centralized SQLite database.",
        "To reduce manual work by providing browser-based forms for common academic operations.",
        "To provide students with direct access to attendance, resources, tests, results, and recommendations.",
        "To generate useful academic summaries from attendance and assessment data.",
        "To create a maintainable project suitable for final-year academic demonstration and future enhancement.",
    ])
    h(doc, "1.4 SCOPE OF THE PROJECT", 2)
    add_paragraphs(doc, [
        "The scope of SmartCampus covers the academic activities that are most frequently required in a college-level environment. It focuses on three major roles: administrator, faculty member, and student. Each role has a separate entry point and dashboard so that users are not forced to navigate through unrelated functions.",
        "The administrator side covers master data and institutional control. This includes class creation, department maintenance, student records, faculty accounts, timetable entries, events, notifications, faculty attendance, user reset options, and dashboard-level institutional summaries. These features are important because most academic records depend on correct master data.",
        "The faculty side covers the teaching workflow. Faculty members can view assigned subjects, access their timetable, mark class attendance, upload learning materials, create tests, add questions, publish assessments, evaluate submitted answers, and review class performance. This makes the project useful for daily teaching activities rather than only for administration.",
        "The student side covers academic self-service. Students can log in to view their attendance, LMS resources, upcoming and live tests, test history, dashboard metrics, profile details, and subject-based recommendations. This gives students a single point of access for academic updates and reduces dependence on manual communication.",
    ])
    h(doc, "1.5 METHODOLOGY", 2)
    add_paragraphs(doc, [
        "The methodology followed for the project is an incremental development approach. The project begins with identifying the college workflows, then converts those workflows into database tables, route functions, templates, and user-facing pages. Each module is implemented and tested as a working part of the whole system.",
        "The first stage is requirement analysis. In this stage, the expected users, data entities, and operations are identified. The second stage is database design, where tables such as students, faculty_accounts, timetable, notes, tests, test_questions, student_attendance, and student_test_attempts are defined. The third stage is backend implementation using Flask route functions and helper functions.",
        "The fourth stage is interface development using Jinja templates, Bootstrap-based layout, and custom CSS. The final stage is testing and refinement, where the system is checked through login workflows, attendance marking, LMS uploads, test publishing, student submissions, and report generation. This approach helps keep the project understandable and expandable.",
    ])
    page_break(doc)

    h(doc, "CHAPTER 2: LITERATURE SURVEY", 1)
    p(doc, (
        "Campus management systems and learning management systems are widely used in modern educational "
        "institutions to improve communication, reduce paperwork, and organize academic records. Existing "
        "solutions usually include admission records, course management, attendance, learning materials, online "
        "assessments, and analytics. However, many institutions require lightweight software that can be operated "
        "locally and customized for their exact academic workflow."
    ))
    h(doc, "2.1 EXISTING SYSTEM", 2)
    p(doc, (
        "In a traditional system, attendance is recorded in paper registers, test marks are stored in spreadsheets, "
        "notes are distributed through separate messaging platforms, and students receive academic updates from "
        "multiple sources. This creates duplication, delays, and inconsistent information. Faculty members spend "
        "time preparing reports manually, while students may not know their attendance status, upcoming tests, or "
        "available learning materials in one place."
    ))
    add_paragraphs(doc, [
        "The existing manual process also increases the chance of data loss and calculation mistakes. Attendance registers may not be updated immediately, marks may be copied from one file to another, and timetable changes may not reach all users at the same time. When records are distributed across many places, there is no single reliable source for academic information.",
        "For administrators, the existing approach creates difficulty in monitoring institutional data. Student strength, faculty details, class allocation, timetable records, attendance shortage, and event information must be collected from different people or files before a decision can be made. This reduces efficiency and makes reporting slow.",
        "For faculty members, manual systems create repeated work. A faculty member may need to maintain attendance in a register, tests in a separate file, resources in another platform, and reports in a spreadsheet. The lack of integration means that performance analysis requires extra time after teaching work is already completed.",
        "For students, the existing system is inconvenient because information is not always available immediately. A student may have to ask faculty for attendance status, check messages for notes, wait for test marks, and depend on announcements for academic updates. This can affect preparation and reduce transparency.",
        "Therefore, the existing system is not suitable for institutions that want faster communication, centralized data, and easier report generation. A web-based integrated system is needed to reduce duplication and improve accuracy.",
    ])
    page_break(doc)
    h(doc, "2.2 PROPOSED SYSTEM", 2)
    p(doc, (
        "The proposed system integrates these activities into SmartCampus. It provides controlled login for each "
        "role, keeps data in relational tables, and makes updated information available through dashboards and "
        "module pages. The system is lightweight, easy to run on a local machine, and expandable for future web or "
        "mobile deployment."
    ))
    add_paragraphs(doc, [
        "SmartCampus proposes a centralized academic platform where each module uses shared database records. Class data created by the administrator is reused in student records, timetable entries, LMS resources, tests, attendance, and reports. This reduces repeated data entry and keeps the academic workflow consistent.",
        "The proposed system uses role-based access to simplify the user experience. Administrators see institutional management functions, faculty members see teaching and evaluation functions, and students see academic self-service functions. This separation reduces confusion and improves usability.",
        "The system also improves transparency. Students can view attendance, LMS notes, upcoming tests, test history, and dashboard metrics without waiting for separate communication. Faculty members can publish resources and tests in a structured way, while administrators can monitor academic data from a central interface.",
        "Another important part of the proposed system is maintainability. Flask routes, Jinja templates, helper functions, and SQLite tables are organized so that the project can be understood and extended. Future features such as analytics, PDF exports, mobile APIs, or stronger authentication can be added on top of the same base.",
    ])
    bullet(doc, [
        "Admin can maintain master data and monitor institutional activities.",
        "Faculty can mark attendance, upload resources, create tests, and review answers.",
        "Students can view resources, take tests, check history, and follow recommendations.",
        "Reports combine attendance and test data to support academic review.",
    ])
    page_break(doc)
    h(doc, "2.3 COMPARATIVE ANALYSIS", 2)
    table(doc, ["Aspect", "Existing Manual/Fragmented System", "SmartCampus Proposed System"], [
        ("Data Storage", "Registers, spreadsheets, and independent files are maintained separately.", "SQLite database stores connected records in structured tables."),
        ("Attendance", "Attendance is marked manually and summarized later.", "Period-wise attendance is stored with class, subject, date, and time details."),
        ("Learning Resources", "Notes may be shared through messages or external drives.", "LMS module stores resources by class, subject, and resource type."),
        ("Tests", "Tests and marks are maintained separately by faculty.", "Tests, questions, attempts, answers, and scores are connected in the database."),
        ("Reports", "Reports require manual calculation and repeated data entry.", "Reports combine attendance and assessment records automatically."),
        ("Student Access", "Students depend on faculty/admin updates.", "Students log in and directly view attendance, LMS, tests, and history."),
    ], [1.4, 2.7, 2.7], 8.5)
    add_paragraphs(doc, [
        "The comparative analysis shows that the main difference between the existing and proposed systems is integration. The manual system stores information in separate places, while SmartCampus links records through a common database. This makes every module more useful because it can depend on shared class, student, faculty, and subject information.",
        "The proposed system also improves reporting. In a manual environment, reports are produced only after collecting attendance records, marks, and student details from different sources. In SmartCampus, these records are already stored in related tables, so reports can be generated from the database with less effort.",
        "The system is not intended to replace all enterprise campus software features immediately. Instead, it demonstrates a practical academic management solution that is appropriate for a BCA final-year project and can be enhanced later.",
    ])
    page_break(doc)
    h(doc, "2.4 FEASIBILITY STUDY", 2)
    h(doc, "Technical Feasibility", 3)
    p(doc, "The project is technically feasible because it uses widely available technologies such as Python, Flask, SQLite, HTML, CSS, Bootstrap, and Jinja. These tools can run on a normal Windows laptop or college lab computer without special server infrastructure. The code is contained mainly in app.py, making it easy to understand and demonstrate.")
    p(doc, "The technical design is also feasible because the application does not require complex distributed architecture. The browser sends requests to Flask, Flask processes the request and interacts with SQLite, and the result is rendered through Jinja templates. This simple architecture is reliable for a student project and suitable for local deployment.")
    h(doc, "Operational Feasibility", 3)
    p(doc, "The project is operationally feasible because the screens follow familiar web application patterns: login forms, dashboards, tables, action buttons, upload forms, and report pages. Users can learn the workflow quickly because each role sees only the functions relevant to that role.")
    p(doc, "Operationally, the project supports the daily flow of a college. The administrator can maintain records, faculty can update academic activities, and students can check their information from one place. Since the system is divided by role, users do not need to understand the entire application to perform their own tasks.")
    h(doc, "Economic Feasibility", 3)
    p(doc, "The project is economically feasible because it is built using open-source tools. SQLite removes the need for a separate database server during development, and Flask provides a lightweight framework for deployment and future enhancement.")
    p(doc, "No paid database engine or enterprise server is needed for the current version. The project can be demonstrated on a standard personal computer, which makes it practical for college submission. If the system is upgraded later, the main cost would be deployment infrastructure and stronger security configuration rather than rebuilding the entire project.")
    h(doc, "Schedule Feasibility", 3)
    p(doc, "The project is schedule feasible because each module can be developed independently and then integrated. Authentication, class management, attendance, LMS, tests, reports, and profiles are separate workflows, so progress can be made module by module. This incremental approach supports timely completion and easier testing.")
    h(doc, "Resource Feasibility", 3)
    p(doc, "The required resources are limited to a development laptop, Python environment, browser, editor, and the project database. The existing project files already include the main application, templates, static assets, uploaded sample resources, seed data, and populated SQLite database, which confirms that the system can be built and demonstrated with available resources.")
    page_break(doc)

    h(doc, "CHAPTER 3: SOFTWARE REQUIREMENTS SPECIFICATION", 1)
    p(doc, (
        "The software requirements specification defines the hardware, software, functional, and non-functional "
        "requirements needed to develop and run SmartCampus. The project is designed for a normal college lab or "
        "student laptop and does not require enterprise infrastructure."
    ))
    h(doc, "3.1 HARDWARE REQUIREMENTS", 2)
    table(doc, ["Component", "Minimum Requirement"], [
        ("Processor", "Intel i3/Ryzen 3 or higher"),
        ("RAM", "4 GB minimum, 8 GB recommended"),
        ("Storage", "500 MB free space for application, database, screenshots, and uploaded resources"),
        ("Display", "1366 x 768 or higher"),
        ("Network", "Localhost for development; LAN/Internet for deployment"),
    ], [2.2, 4.6], 10)
    h(doc, "3.2 SOFTWARE REQUIREMENTS", 2)
    table(doc, ["Software", "Purpose"], [
        ("Python", "Backend programming language used for Flask routes and SQLite access"),
        ("Flask", "Web framework for routing, sessions, requests, redirects, and template rendering"),
        ("SQLite", "Database engine used in database.db"),
        ("HTML/CSS/Bootstrap", "Frontend structure, styling, layout, and responsive design"),
        ("Jinja2", "Dynamic server-side rendering of role-based pages"),
        ("Werkzeug secure_filename", "Safe filename handling for uploads"),
        ("Visual Studio Code", "Development environment"),
        ("Web Browser", "Client interface for all users"),
    ], [2.0, 4.8], 10)
    h(doc, "3.3 TECHNOLOGIES USED", 2)
    p(doc, (
        "The backend is centralized in app.py. It imports Flask, request, redirect, session, render_template, "
        "Werkzeug secure_filename, sqlite3, datetime, and os. The frontend is built using the templates directory, "
        "which contains separate pages for admin, faculty, and student functions. Static styling and branding are "
        "stored under the static directory."
    ))
    h(doc, "3.4 FUNCTIONAL REQUIREMENTS", 2)
    table(doc, ["Requirement", "Description"], [
        ("FR1 Login", "The system shall allow admin, faculty, and student users to log in through role-specific login pages."),
        ("FR2 Dashboard", "The system shall display role-wise dashboards containing metrics and navigation links."),
        ("FR3 Class Management", "The admin shall create, view, update, and delete class records used by students, faculty, timetable, LMS, and tests."),
        ("FR4 Faculty Management", "The admin shall maintain faculty account details and subject/class assignments."),
        ("FR5 Student Management", "The admin shall maintain student records, class mapping, attendance count, fee status, and profile data."),
        ("FR6 Timetable", "The system shall store timetable periods with day, class, subject, faculty, start time, and end time."),
        ("FR7 Attendance", "The system shall allow period-wise student attendance marking and faculty attendance marking."),
        ("FR8 LMS", "The system shall allow learning resources to be uploaded and viewed based on class and subject."),
        ("FR9 Tests", "The system shall allow faculty/admin users to create tests, add questions, publish tests, and evaluate answers."),
        ("FR10 Reports", "The system shall generate summaries based on attendance and test performance."),
    ], [1.5, 5.3], 8.5)
    add_paragraphs(doc, [
        "These functional requirements are directly mapped to the implemented routes and templates in the project. For example, the login requirement is implemented through the separate admin, faculty, and student login routes. The attendance requirement is implemented through period-wise attendance pages and database entries. The LMS and test requirements are implemented through upload, publishing, question, answer, and history workflows.",
        "The requirements are also interdependent. A test cannot be meaningfully published without class data, student records, subject information, and a valid user role. Similarly, attendance depends on class records, timetable slots, student records, and faculty/admin access. This is why the project uses one shared SQLite database instead of keeping every module separate.",
    ])
    h(doc, "3.4.1 ADVANCED FUNCTIONAL REQUIREMENTS", 2)
    table(doc, ["Requirement", "Description"], [
        ("AFR1 Fees", "The admin shall select a class, view enrolled students, and mark each student's fee status as Paid or Pending."),
        ("AFR2 Placement Vacancies", "The admin shall create job vacancies with company, domain, description, and required skill details."),
        ("AFR3 Skill Matching", "The student shall enter skills and apply only for vacancies where the profile satisfies the configured skill threshold."),
        ("AFR4 Applications Export", "The admin shall view applied students for each vacancy and export application records as an Excel-compatible sheet."),
        ("AFR5 Doubt Matching", "The student shall submit doubts only for assigned subjects and the system shall group similar topic doubts into rooms."),
        ("AFR6 Wellness Score", "The system shall calculate student wellness from attendance, test marks, missed work, inactivity, and failed attempts."),
        ("AFR7 Complaints", "The faculty shall send a complaint to HOD/admin or open WhatsApp parent complaint using the father's phone number."),
        ("AFR8 Voice Assistant", "The LMS shall support typed and spoken natural-language navigation using intent prediction and speech synthesis."),
        ("AFR9 Attendance Reports", "Student and faculty attendance reports shall export date-wise attendance status with subject/time details where applicable."),
        ("AFR10 Subject Progress", "The student shall access a subject progress page showing test performance, weak subjects, and study guidance."),
    ], [1.6, 5.2], 8.3)
    add_paragraphs(doc, [
        "The advanced requirements convert SmartCampus from a basic CRUD portal into a more complete academic platform. The placement module connects student skills with job requirements, the wellness module interprets risk using current academic data, and the voice assistant gives accessibility-oriented navigation.",
        "These features are implemented as database-backed modules. For example, placement uses job_vacancies, student_skill_profiles, and job_applications; voice navigation uses command_patterns, voice_history, assistant_predictions, and navigation_logs; wellness uses wellness_score_history and activity_logs. This makes the feature behavior traceable instead of only visual.",
    ])
    h(doc, "3.5 NON-FUNCTIONAL REQUIREMENTS", 2)
    table(doc, ["Requirement", "Explanation"], [
        ("Usability", "The interface must be simple enough for students, faculty, and administrators to use without technical training."),
        ("Reliability", "Submitted forms must store data correctly and avoid duplicate records where uniqueness is required."),
        ("Maintainability", "Code should remain readable, with helper functions supporting repeated calculations and route logic."),
        ("Security", "Role-specific pages must verify sessions before displaying protected data."),
        ("Performance", "Dashboard, attendance, LMS, tests, and reports should load acceptably for college-level datasets."),
        ("Scalability", "The system should be capable of future migration from SQLite to a larger database if required."),
    ], [1.6, 5.2], 9)
    h(doc, "3.6 INPUT AND OUTPUT REQUIREMENTS", 2)
    p(doc, "Inputs include login credentials, student details, faculty details, class names, department names, timetable periods, attendance status, LMS resource details, uploaded files, test details, questions, options, submitted answers, events, notifications, and profile updates.")
    p(doc, "Outputs include dashboards, student lists, faculty lists, timetable grids, attendance summaries, LMS resource pages, published tests, submitted answers, marks, class performance reports, notifications, events, and profile pages. These outputs are generated dynamically from the SQLite database.")
    page_break(doc)

    h(doc, "CHAPTER 4: SYSTEM DESIGN ARCHITECTURE", 1)
    p(doc, (
        "System design describes how the modules, data stores, users, and workflows connect. SmartCampus follows "
        "a simple three-layer architecture: presentation layer, Flask application layer, and SQLite data layer."
    ))
    figure(doc, assets["architecture"], "Figure 4.1 System Architecture Diagram", 6.5)
    add_paragraphs(doc, [
        "The architecture diagram shows that the browser is the common access point for all three roles. Admin, faculty, and student users interact with different screens, but each screen sends requests to the same Flask application layer. This keeps the implementation centralized while still giving every role a separate user experience.",
        "The Flask layer is responsible for session checking, validation, database interaction, business calculations, and page rendering. It also handles file upload operations for LMS resources and profile images. The SQLite database stores structured academic records, while the static folder stores uploaded files and branding assets referenced by database rows.",
        "This architecture is suitable for a college project because it is clear, lightweight, and easy to demonstrate. It can run locally for academic evaluation, yet the same design can be upgraded later by replacing SQLite with a production database and deploying the Flask app on a web server.",
    ])
    h(doc, "4.1 MODULE DESCRIPTION", 2)
    figure(doc, assets["module"], "Figure 4.2 Module Diagram", 6.3)
    table(doc, ["Module", "Description"], [
        ("Authentication", "Maintains separate admin, faculty, and student login flows and stores role details in session."),
        ("Admin Management", "Manages classes, departments, faculty, students, timetable, attendance, events, notifications, and users."),
        ("Faculty Workspace", "Allows faculty to view assignments, mark attendance, upload LMS resources, create tests, and evaluate answers."),
        ("Student Portal", "Allows students to view dashboards, attendance, LMS resources, tests, history, recommendations, and profile."),
        ("Reports", "Combines attendance, test marks, and class records into academic summaries."),
    ], [1.8, 5.0], 9)
    page_break(doc)

    h(doc, "4.2 DATA FLOW DIAGRAM", 2)
    figure(doc, assets["dfd"], "Figure 4.3 Data Flow Diagram", 6.5)
    p(doc, (
        "The data flow begins when a user logs in. Admin and faculty users create or update academic records, "
        "while students read resources and submit tests. The Flask layer validates input and stores persistent "
        "data in SQLite tables. Reports retrieve data from multiple tables and transform it into readable summaries."
    ))
    h(doc, "4.3 USE CASE DIAGRAM", 2)
    figure(doc, assets["usecase"], "Figure 4.4 Use Case Diagram", 6.2)
    page_break(doc)

    h(doc, "4.4 ER-DIAGRAM", 2)
    figure(doc, assets["er"], "Figure 4.5 ER Diagram / Database Design", 6.7)
    h(doc, "4.5 CLASS DIAGRAM", 2)
    figure(doc, assets["class"], "Figure 4.6 Class Diagram", 6.7)
    p(doc, "The class diagram shows the controller/service structure used by the Flask implementation. Route controllers manage role-specific requests, while services such as attendance, assessment, placement, voice assistant, and wellness logic perform reusable calculations and database operations.")
    h(doc, "4.6 SEQUENCE DIAGRAM", 2)
    figure(doc, assets["sequence"], "Figure 4.7 Sequence Diagram", 6.7)
    p(doc, "The sequence diagram explains how a student test action flows from student input to browser request, Flask route processing, SQLite storage, score calculation, and updated dashboard/report output.")
    h(doc, "4.7 DATABASE DESIGN", 2)
    figure(doc, assets["database"], "Figure 4.8 Database Design Diagram", 6.7)
    p(doc, "The database design diagram groups the actual SQLite tables by responsibility. User records, academic master data, attendance data, LMS and assessment data, student support data, placement data, wellness data, and voice assistant records are separated logically but connected through shared identifiers.")
    rows = []
    purposes = {
        "admin_credentials": "Stores admin login and profile information.",
        "students": "Stores student identity, department, class, attendance, fees, password, contact, and profile photo fields.",
        "faculty_accounts": "Stores faculty login, department, subject, contact, and profile data.",
        "classes": "Stores class names used across timetable, students, LMS, and tests.",
        "departments": "Stores academic departments.",
        "faculty_class_subjects": "Maps faculty members to classes and subjects.",
        "timetable": "Stores class timetable periods with day, subject, start time, and end time.",
        "student_attendance": "Stores period-wise student attendance records with uniqueness control.",
        "notes": "Stores LMS notes, resource types, subject names, uploaded files, and class mapping.",
        "tests": "Stores assessment schedule, subject, duration, type, publishing status, and end time.",
        "test_questions": "Stores test questions, answers, and objective options.",
        "student_test_attempts": "Stores each student's score and submission summary for a test.",
        "student_answers": "Stores individual submitted answers and awarded marks.",
        "events": "Stores campus event title and date.",
        "notifications": "Stores class-wise notification messages.",
        "fees": "Supports class-wise fee review where available; the main paid/pending flag is also stored against students.",
        "faculty_attendance": "Stores daily attendance status for faculty users.",
        "complaints": "Stores HOD/admin-facing complaint records raised by faculty.",
        "doubts": "Stores student doubts with subject, topic, priority, room code, and status.",
        "doubt_messages": "Stores discussion messages posted inside temporary doubt rooms.",
        "job_vacancies": "Stores placement vacancies created by admin with company, domain, skills, and description.",
        "job_applications": "Stores student applications, match percentage, status, and AI reasoning.",
        "student_skill_profiles": "Stores student CGPA, skills, certifications, readiness score, and AI placement analysis.",
        "voice_history": "Stores typed and spoken assistant commands with predicted intent and target route.",
        "command_patterns": "Stores voice assistant training phrases used to improve intent matching.",
        "assistant_predictions": "Stores AI assistant question-response history for student/faculty/admin interactions.",
        "navigation_logs": "Stores voice and typed navigation events for assistant learning.",
        "wellness_score_history": "Stores wellness score snapshots, risk level, and AI suggestions.",
        "activity_logs": "Stores activity signals used by wellness and engagement analytics.",
    }
    for name in sorted(purposes):
        rows.append((name, counts.get(name, 0), purposes[name]))
    table(doc, ["Table", "Rows", "Purpose"], rows, [1.8, 0.7, 4.2], 8.8)
    h(doc, "4.8 WORKFLOW DIAGRAM", 2)
    figure(doc, assets["workflow"], "Figure 4.9 Workflow Diagram", 6.5)
    h(doc, "4.9 DATABASE COLUMN DESCRIPTION", 2)
    add_paragraphs(doc, [
        "The database design is based on practical academic entities. The students table stores student identity, class mapping, attendance value, fees status, semester, password, contact details, address, and profile image filename. This allows the same record to support admin management, student login, profile view, attendance display, and reports.",
        "The faculty_accounts table stores faculty identity, department, username, password, primary subject, contact details, address, and photo filename. The faculty_class_subjects table then maps faculty members to the classes and subjects they handle. This separation makes it possible for one faculty member to manage multiple class-subject combinations.",
        "The timetable table stores class_id, faculty_id, subject_name, day_name, start_time, and end_time. The student_attendance table stores the attendance date, day, period key, time range, subject, status, and marking user. Its unique constraint helps prevent duplicate attendance for the same student, class, date, and period.",
        "The testing module uses tests, test_questions, student_test_attempts, and student_answers. This design separates test metadata, question bank, attempt summary, and individual answers. As a result, the system can show test history, calculate scores, and support answer evaluation.",
    ])
    table(doc, ["Entity Group", "Important Tables", "Reason for Design"], [
        ("Master Data", "classes, departments", "Provides reusable academic references for other modules."),
        ("Users", "students, faculty_accounts, admin_credentials", "Stores role-specific login and profile details."),
        ("Teaching", "faculty_class_subjects, timetable", "Links teachers, classes, subjects, days, and time slots."),
        ("Attendance", "student_attendance, faculty_attendance", "Stores daily and period-wise attendance records."),
        ("Learning", "notes", "Stores LMS content with class, subject, and file references."),
        ("Assessment", "tests, test_questions, student_test_attempts, student_answers", "Supports published tests, questions, submissions, scoring, and history."),
    ], [1.4, 2.5, 2.9], 8.5)
    h(doc, "4.10 DESIGN CONSIDERATIONS", 2)
    add_paragraphs(doc, [
        "The design emphasizes simplicity, role clarity, and database-backed workflows. Since the project is intended for academic demonstration and practical use, the structure avoids unnecessary complexity while still covering realistic campus operations.",
        "Session checks are used throughout the application so that a student cannot directly open admin or faculty pages. Helper functions such as admin_required(), faculty_required(), and student_required() make this access control easier to reuse.",
        "The system also considers maintainability. Repeated calculations, such as test timing, attendance summaries, period labels, and student performance metrics, are placed in helper functions. This reduces duplication and makes future modifications easier.",
    ])
    h(doc, "4.11 DETAILED DATABASE SCHEMA", 2)
    schema_rows = []
    for table_name in sorted(schema):
        columns = ", ".join(
            f"{col['name']} {col['type']}{' PK' if col['pk'] else ''}".strip()
            for col in schema[table_name]
        )
        schema_rows.append((table_name, counts.get(table_name, 0), columns))
    table(doc, ["Table Name", "Rows", "Columns"], schema_rows, [1.55, 0.55, 4.9], 7.6)
    h(doc, "4.12 ROUTE AND TEMPLATE MAPPING", 2)
    table(doc, ["Functional Area", "Main Routes", "Template/Output"], [
        ("Authentication", "/, /admin_login, /faculty_login, /student_login, /logout", "login.html, admin_login.html, faculty_login.html, student_login.html"),
        ("Admin Dashboard", "/admin_dashboard, /admin_users, /dashboard", "admin_dashboard.html, admin_users.html, dashboard.html"),
        ("Class and Student Management", "/create_class, /students, /add_student, /add_class, /add_department", "create_class.html, students.html"),
        ("Faculty Management", "/faculty_management, /faculty_subjects, /faculty_timetable", "faculty_management.html, faculty_subjects.html, faculty_timetable.html"),
        ("Attendance", "/faculty_attendance, /mark_class_attendance, /student_attendance", "faculty_attendance.html, student_attendance.html"),
        ("Timetable", "/admin_timetable, /add_timetable_entry, /save_timetable_grid", "admin_timetable.html"),
        ("LMS", "/lms, /add_note, /student_lms", "lms.html, student_lms.html"),
        ("Tests", "/tests, /add_test, /test_editor, /student_tests, /student_test", "tests.html, test_editor.html, student_tests.html, student_test.html"),
        ("Reports", "/reports, /student_test_history", "reports.html, student_test_history.html"),
        ("Profiles", "/profile, /faculty_profile, /update_student_profile, /update_admin_profile", "profile.html, faculty_profile.html"),
    ], [1.3, 3.05, 2.45], 7.4)
    h(doc, "4.13 AI VOICE ASSISTANT DESIGN", 2)
    add_paragraphs(doc, [
        "The AI voice assistant is designed as a cross-role navigation layer. A floating assistant widget is loaded through the base template, while static/voice_assistant.js controls the microphone button, listening state, typed command box, transcript display, and voice response. The frontend uses the browser Web Speech API where supported and falls back to typed commands when speech recognition is unavailable.",
        "The backend receives commands through /api/voice/interpret. The command is normalized, tokenized, compared with trained command patterns, and then passed through a lightweight Naive Bayes intent predictor combined with keyword and phrase scoring. This hybrid design is used because it is fast enough for a local Flask project and still accepts flexible human phrases such as 'show my homework', 'attendance torisu', 'open DBMS notes', or 'jobs related to Python'.",
        "The assistant stores interaction evidence in voice_history, navigation_logs, assistant_predictions, and command_patterns. This makes the assistant observable during demonstration and provides a base for future improvement. The current model does not store raw audio, which protects user privacy and keeps the feature lightweight.",
    ])
    table(doc, ["Intent", "Accepted Meaning", "Typical Target"], [
        ("dashboard", "home, main page, summary, go back to dashboard", "/student_dashboard, /dashboard, /admin_dashboard"),
        ("attendance", "attendance, present, absent, classes attended, attendance torisu", "/student_attendance or /faculty_attendance"),
        ("notes", "notes, LMS, resources, study material, DBMS notes", "/student_lms or /lms"),
        ("exams", "tests, quizzes, marks, short answer test, pending work", "/student_tests or /tests"),
        ("jobs", "placement, companies, vacancies, job opportunities", "/placement"),
        ("doubts", "ask doubt, discussion room, question room", "/doubts"),
        ("profile", "profile, account, skills, father details", "/profile or /faculty_profile"),
        ("fees", "fees, paid, pending fees", "/admin_fees for admin users"),
    ], [1.2, 3.4, 2.2], 8)
    h(doc, "4.14 PLACEMENT AND SKILL MATCHING DESIGN", 2)
    add_paragraphs(doc, [
        "The placement module separates vacancy creation from student application. Admin users enter vacancies with company name, domain, required skills, and role description. Student users maintain their skill profile, CGPA, certifications, and placement readiness score. The system compares the student's entered skills against the job's required skills and calculates a match percentage.",
        "The matching logic is intentionally transparent. It splits skill text into normalized skill tokens, compares student skills with required job skills, calculates matched and missing skill sets, and uses the match percentage to decide whether the Apply option should be available. This is suitable for academic demonstration because the student can clearly understand why a role is available or restricted.",
        "Admin users can review applied students for each job and export application information to an Excel-compatible file. The exported sheet includes student name, department, semester, phone, email, company, job title, match percentage, status, and AI reason. This supports placement-cell style reporting.",
    ])
    h(doc, "4.15 WELLNESS AND STRESS ANALYSIS DESIGN", 2)
    add_paragraphs(doc, [
        "The wellness feature estimates whether a student is academically healthy, needs attention, or is at high risk. The implemented model uses attendance percentage, assessment scores, missed tests, inactivity, and repeated weak attempts. It produces a wellness score, risk level, and suggestions such as revising a module, contacting a mentor, or maintaining the current study rhythm.",
        "The model is deliberately interpretable. Instead of using a black-box external service, the project trains small internal thresholds from current campus records. It calculates average attendance and score tendencies from the database and adjusts the target values used in risk computation. This makes the feature explainable during evaluation and avoids dependence on Internet APIs.",
        "Wellness snapshots are inserted into wellness_score_history. These records can be shown on admin or mentor dashboards and can be extended later into weekly trend graphs. The design demonstrates how academic data can be converted into support-focused insights without storing sensitive medical information.",
    ])
    h(doc, "4.16 ATTENDANCE DESIGN", 2)
    add_paragraphs(doc, [
        "The attendance module follows a UMS-style summary layout with semester filters, month navigation, clickable calendar days, absent-day lists, subject-wise attendance rows, and download report actions. Student attendance is subject and period based, while faculty attendance is date based. The design was updated to avoid unnecessary total-slot options in faculty login and to keep reports focused on status evidence.",
        "For students, each attendance entry stores date, day, period key, time range, subject, and status. When a student clicks a day in the calendar, the system can display that day's timetable with subject-wise Present or Absent status. For faculty, date-wise status is stored in faculty_attendance and can be exported as a simple attendance report.",
        "Sample data covers current and previous months as well as previous semester style summaries. This allows month navigation, semester tabs, absent days, and report exports to work during a demonstration rather than showing only the current day.",
    ])
    page_break(doc)

    h(doc, "CHAPTER 5: IMPLEMENTATION", 1)
    p(doc, (
        "Implementation is performed primarily in app.py, supported by HTML templates, CSS files, static images, "
        "uploaded resources, and database seed data. The route list shows that the system is implemented as a "
        "full web portal rather than a single-page prototype."
    ))
    h(doc, "5.1 SCREEN SHOTS", 2)
    screens = [
        ("01_portal_home.png", "Figure 5.1 SmartCampus Portal Home Screen"),
        ("03_admin_dashboard.png", "Figure 5.2 Admin Dashboard Screen"),
        ("04_admin_timetable.png", "Figure 5.3 Admin Timetable Management Screen"),
        ("06_faculty_dashboard.png", "Figure 5.4 Faculty Dashboard Screen"),
        ("07_tests_page.png", "Figure 5.5 Test Management Screen"),
        ("08_lms_page.png", "Figure 5.6 LMS Resource Management Screen"),
        ("10_student_dashboard.png", "Figure 5.7 Student Dashboard Screen"),
        ("11_student_attendance.png", "Figure 5.8 Student Attendance Screen"),
    ]
    real_dir = OUT_DIR / "assets" / "real_app"
    for idx, (name, caption) in enumerate(screens):
        img_path = real_dir / name
        if img_path.exists():
            figure(doc, img_path, caption, 5.8)
            if idx in {1, 3, 5}:
                page_break(doc)
    p(doc, (
        "The screenshots show the actual application screens captured from the project. They demonstrate the "
        "role-based interface, branded dashboard, timetable management, faculty workspace, test module, LMS module, "
        "student dashboard, and attendance display."
    ))
    page_break(doc)

    h(doc, "5.2 SOURCE CODE", 2)
    p(doc, (
        "Important source code excerpts are included below. The complete implementation remains in the project "
        "files, while the selected snippets show the core structure and logic used by the system."
    ))
    code_block(doc, "Backend setup and configuration", ROOT / "app.py", 1, 31)
    code_block(doc, "Assessment timing and status calculation", ROOT / "app.py", 33, 90)
    p(doc, "The backend initialization defines the Flask application, upload folders, database path, and timing helpers. The timing helpers are important because published tests must be opened only during the configured start and end windows.")
    page_break(doc)
    code_block(doc, "Academic performance and recommendation logic", ROOT / "app.py", 93, 188)
    p(doc, "This excerpt shows how student academic performance is calculated from attendance and assessment records. The same logic supports student dashboard cards, subject progress, reports, and wellness interpretation.")
    page_break(doc)
    code_block(doc, "Voice assistant training and synonym setup", ROOT / "app.py", 217, 334)
    p(doc, "The assistant is trained from command examples and language variants. Synonyms and mixed-language phrases help the system understand natural commands rather than depending on one fixed sentence.")
    page_break(doc)
    code_block(doc, "Voice assistant intent prediction logic", ROOT / "app.py", 334, 388)
    code_block(doc, "Wellness score calculation logic", ROOT / "app.py", 554, 699)
    p(doc, "The prediction and wellness functions are intentionally explainable. They combine token probabilities, phrase scores, attendance targets, test averages, missed work, and activity signals into outputs that can be shown during demonstration.")
    page_break(doc)
    code_block(doc, "Placement skill matching and Excel helper", ROOT / "app.py", 738, 820)
    p(doc, "The placement helper keeps the job application workflow fair by comparing required skills with student skills before allowing application. The Excel helper supports admin reporting without depending on an external spreadsheet library at runtime.")
    page_break(doc)
    code_block(doc, "Role-based access helpers and route style", ROOT / "app.py", 191, 232)
    code_block(doc, "Database table creation entry point", ROOT / "app.py", 1700, 1775)
    p(doc, "Role checks protect pages from direct URL access. The schema creation code demonstrates that the system is database-first: every major screen is backed by persistent tables instead of temporary page variables.")
    page_break(doc)
    code_block(doc, "Student test submission route excerpt", ROOT / "app.py", 4121, 4215)
    p(doc, "The student test route checks the logged-in student, validates timing, stores submitted answers, and records attempt summaries. This creates a permanent history for results and progress review.")
    page_break(doc)
    code_block(doc, "Attendance marking route excerpt", ROOT / "app.py", 4546, 4635)
    p(doc, "The attendance route links class, date, period, subject, and status. It updates rows in a way that supports later summaries, calendar views, absent-day lists, and downloadable reports.")
    page_break(doc)
    code_block(doc, "Report calculation helper excerpt", ROOT / "app.py", 315, 379)
    p(doc, "The report helper combines database records into meaningful academic indicators. This avoids manual spreadsheet calculation and gives faculty/admin users a faster review process.")
    page_break(doc)
    code_block(doc, "LMS note upload route excerpt", ROOT / "app.py", 4752, 4786)
    p(doc, "The LMS upload route stores both metadata and file references. This allows students to retrieve learning material by class, subject, and resource type while keeping actual files under static storage.")
    page_break(doc)
    code_block(doc, "Timetable grid save route excerpt", ROOT / "app.py", 5256, 5328)
    p(doc, "The timetable grid route supports day-wise schedule entry. Timetable data is reused by subject display, faculty timetable pages, student attendance, and attendance report generation.")
    page_break(doc)
    code_block(doc, "Seed data setup excerpt", ROOT / "seed_sample_data.py", 1, 45)
    page_break(doc)

    h(doc, "5.3 IMPORTANT MODULES", 2)
    module_details = [
        ("Authentication Module", "The system has separate login routes for admin, faculty, and student users. The session stores user_type and role-specific ids so protected pages can validate access before serving sensitive data."),
        ("Attendance Module", "Attendance is connected with class, date, timetable slot, subject, and marked-by information. The student_attendance table uses a unique constraint to avoid duplicate period entries."),
        ("Timetable Module", "Timetable entries are stored with class_id, faculty_id, subject_name, day_name, start_time, and end_time. The helper functions map periods to slots and labels."),
        ("LMS Module", "Faculty or admin users can upload and organize notes/resources by class, subject, and resource type. Students view materials relevant to their class."),
        ("Test Module", "Tests include date, time, duration, type, subject, publishing status, and optional end time. Questions can include short answer fields or objective options."),
        ("Reports Module", "Reports combine attendance percentage, average test percentage, and overall score. The system also generates weak-subject study recommendations from test attempts and LMS materials."),
    ]
    for title, text in module_details:
        h(doc, title, 3)
        p(doc, text)
    h(doc, "5.4 IMPLEMENTATION DETAILS", 2)
    h(doc, "Route-Based Backend Structure", 3)
    add_paragraphs(doc, [
        "The application is organized around Flask route functions. Each route is responsible for receiving a request, validating the current session, reading form data or query data, interacting with SQLite, and rendering the appropriate template or redirecting the user. This pattern is visible across routes such as admin_dashboard, faculty_attendance, student_dashboard, student_tests, lms, reports, and tests.",
        "The route-based design is suitable for the project because every screen corresponds to a clear academic operation. For example, add_note handles LMS resource submission, mark_class_attendance handles attendance marking, add_test handles assessment creation, and student_test handles answer submission."
    ])
    h(doc, "Template and Interface Structure", 3)
    add_paragraphs(doc, [
        "The templates directory contains the interface pages used by the application. base.html provides a common layout, while pages such as admin_dashboard.html, faculty_dashboard.html, student_dashboard.html, admin_timetable.html, lms.html, tests.html, student_tests.html, and reports.html provide module-specific screens.",
        "Using Jinja templates allows the backend to pass dynamic data into HTML pages. Student names, class lists, faculty assignments, attendance summaries, test status values, notes, reports, and notifications are rendered from database query results rather than being hardcoded."
    ])
    h(doc, "File Upload Handling", 3)
    add_paragraphs(doc, [
        "The project supports uploaded files for LMS resources and profile photographs. Files are stored under the static/uploads folder. The secure_filename() function from Werkzeug is used so that user-supplied filenames are converted into safer filesystem names before saving.",
        "This design keeps database records lightweight. The database stores file names and metadata such as title, content, class_id, resource_type, and subject_name, while the actual files remain in the static folder where they can be served by the web application."
    ])
    h(doc, "Assessment Workflow", 3)
    add_paragraphs(doc, [
        "The assessment workflow begins when a faculty or admin user creates a test. The test stores a title, class, date, start time, duration, subject, type, end time, and publishing status. Questions are added separately in the test_questions table so each test can contain multiple questions.",
        "When a student opens the test page, the application checks whether the test is upcoming, live, or closed. A student is allowed to enter during the permitted time window and submit answers only when the test is live. Submitted answers are stored and connected with the attempt record, enabling score calculation and review."
    ])
    h(doc, "Attendance Workflow", 3)
    add_paragraphs(doc, [
        "Attendance is designed as a period-wise workflow. The class, date, period key, start time, end time, subject, student, and marked-by details are stored for each attendance entry. This is more detailed than a simple daily present/absent count and supports subject-level analysis in the future.",
        "The helper functions build period labels, identify timetable slots, and summarize attendance for students. The refresh_student_attendance_counts() helper updates summary values so dashboard views can show attendance information efficiently."
    ])
    h(doc, "5.5 ADMIN WORKFLOW DETAILS", 2)
    table(doc, ["Admin Activity", "Implementation Detail", "Database Tables Used"], [
        ("Login and Dashboard", "Admin credentials are validated and dashboard metrics are calculated from class, student, faculty, event, and attendance data.", "admin_credentials, students, faculty_accounts, events"),
        ("Create Class/Department", "Admin submits class and department forms; duplicate class/department names are controlled through unique database fields.", "classes, departments"),
        ("Manage Students", "Student records include name, department, class, semester, password, contact information, fees, attendance, and profile image.", "students, classes"),
        ("Manage Faculty", "Faculty accounts are created with login details and assigned to class-subject combinations.", "faculty_accounts, faculty_class_subjects"),
        ("Prepare Timetable", "Admin stores day-wise periods and maps each slot to class, faculty, subject, start time, and end time.", "timetable, timetable_profiles"),
        ("Send Notifications", "Admin creates class-wise messages that appear to selected users.", "notifications, classes"),
    ], [1.55, 3.3, 1.95], 7.8)
    h(doc, "5.6 FACULTY WORKFLOW DETAILS", 2)
    table(doc, ["Faculty Activity", "Implementation Detail", "Database Tables Used"], [
        ("View Assignments", "Faculty class-subject mapping is loaded from the database and displayed in the faculty workspace.", "faculty_class_subjects, classes"),
        ("Mark Attendance", "Faculty selects class/date/period and saves present or absent status for students.", "student_attendance, students, timetable"),
        ("Upload Resources", "Faculty uploads notes or resources with subject and class mapping.", "notes, classes"),
        ("Create Tests", "Faculty creates assessment records with subject, date, time, duration, end time, and type.", "tests"),
        ("Add Questions", "Questions are attached to tests and may include objective options.", "test_questions"),
        ("Evaluate Answers", "Submitted answers can be reviewed and awarded marks where needed.", "student_answers, student_test_attempts"),
    ], [1.55, 3.3, 1.95], 7.8)
    h(doc, "5.7 STUDENT WORKFLOW DETAILS", 2)
    table(doc, ["Student Activity", "Implementation Detail", "Database Tables Used"], [
        ("Login", "Student credentials are checked and student_id is stored in session.", "students"),
        ("View Dashboard", "Dashboard displays attendance, test performance, recommendations, and quick links.", "students, student_attendance, tests, notes"),
        ("View Attendance", "Attendance records are summarized by date, subject, period, and status.", "student_attendance, timetable"),
        ("Access LMS", "Resources are filtered by class and subject so students see relevant materials.", "notes, classes"),
        ("Take Test", "Live test status is calculated and answers are submitted within the allowed window.", "tests, test_questions, student_answers"),
        ("Review History", "Past attempts, scores, and submitted details are displayed for learning review.", "student_test_attempts, student_answers"),
    ], [1.55, 3.3, 1.95], 7.8)
    h(doc, "5.8 AI VOICE ASSISTANT IMPLEMENTATION", 2)
    add_paragraphs(doc, [
        "The voice assistant is implemented in two connected parts: a browser-side assistant script and Flask API routes. The browser script controls the floating assistant panel, microphone state, transcript text, quick command buttons, typed command form, speech recognition events, and text-to-speech response. This allows the same assistant to work through voice or typed natural language.",
        "When a command is submitted, static/voice_assistant.js posts it to /api/voice/interpret. The Flask route calls predict_voice_intent(), which normalizes the text, handles mixed-language replacements, extracts query terms, compares keyword scores, and combines the score with predict_voice_intent_ml(). The ML component is a lightweight Naive Bayes-style model trained from VOICE_TRAINING_UTTERANCES and command_patterns stored in the database.",
        "The final prediction contains intent, response, confidence, model name, suggestions, and target URL. If the confidence is enough, the frontend speaks the response and navigates to the matched page. If confidence is low, it shows closest matches instead of incorrectly opening a random module. This corrects the earlier issue where every command could be routed to assignment-like pages.",
    ])
    table(doc, ["Layer", "File/Route", "Responsibility"], [
        ("Frontend UI", "static/voice_assistant.js", "Microphone handling, typed commands, transcript, suggestions, speech response, navigation."),
        ("Assistant API", "/api/voice/interpret", "Receives commands and returns intent, confidence, response, target URL, and suggestions."),
        ("NLP Model", "predict_voice_intent_ml()", "Uses trained token probabilities and phrase bonus to classify natural commands."),
        ("Storage", "voice_history, command_patterns, navigation_logs", "Stores command history, training phrases, and assistant navigation evidence."),
        ("Fallback Search", "/voice_search", "Shows possible LMS content matches when the command is a search request."),
    ], [1.25, 2.05, 3.45], 8.2)
    h(doc, "5.9 PLACEMENT MODULE IMPLEMENTATION", 2)
    add_paragraphs(doc, [
        "The placement module gives admin users control over vacancies and gives students a controlled application flow. A vacancy stores title, company, domain, required_skills, description, and created_at. A student skill profile stores skills, CGPA, certifications, readiness score, and AI analysis. Applications are stored separately with match_percent, status, and ai_reason.",
        "The calculate_job_match() helper compares normalized student skills with normalized vacancy requirements. If the required skill match is high enough, the student is allowed to apply. Otherwise, the UI can show missing skills and guide the student to improve. This is more realistic than allowing every student to apply to every job.",
        "Admin export uses a lightweight Excel writer that builds an .xlsx file from XML parts and returns it as an application/vnd.openxmlformats-officedocument.spreadsheetml.sheet download. The exported data is useful for placement review because it contains student identity, department, semester, phone number, email, company, job, and match information.",
    ])
    h(doc, "5.10 DOUBT MATCHING IMPLEMENTATION", 2)
    add_paragraphs(doc, [
        "The doubt matching page maps the subject dropdown to subjects assigned to the logged-in student's class. This prevents students from submitting doubts for unrelated subjects. Each doubt captures subject, topic, question, priority, room_code, status, and created_at.",
        "When students submit similar doubts, the system groups them into temporary room codes. The room page displays chat-style messages from students or faculty, which creates a collaborative doubt-resolution workflow. Admin and faculty users can use the common-doubt data to identify difficult topics.",
        "This implementation is intentionally lightweight and database backed. It does not require a separate WebSocket server for the current academic demonstration, but its table structure can support real-time upgrades later.",
    ])
    h(doc, "5.11 FEES AND COMPLAINT IMPLEMENTATION", 2)
    add_paragraphs(doc, [
        "The admin fees page allows class selection and displays students in that class with Paid or Pending status. The fee state is stored against the student record, which keeps the module simple and directly connected to the student list.",
        "The complaint workflow allows faculty members to open a selected student's details and choose either complaint to HOD/admin or complaint to parent. The HOD/admin complaint is stored in the complaints table. The parent complaint opens WhatsApp using the student's father_phone field rather than the student's own phone number, matching the intended parent communication flow.",
        "Student profiles include mandatory father details and optional guardian details. Sample father names and phone numbers are seeded for demonstration so the parent complaint flow and profile pages show complete data.",
    ])
    h(doc, "5.12 SAMPLE DATA IMPLEMENTATION", 2)
    p(doc, "The current database contains the following populated records, which make the application suitable for live demonstration.")
    table(doc, ["Area", "Table", "Record Count", "Demonstration Purpose"], [
        ("Users", "students", counts.get("students", 0), "Student login, profile, attendance, progress, placement, and doubts."),
        ("Users", "faculty_accounts", counts.get("faculty_accounts", 0), "Faculty login, timetable, attendance, LMS, tests, and complaints."),
        ("Attendance", "student_attendance", counts.get("student_attendance", 0), "Month view, day click, subject status, semester summary, and reports."),
        ("Attendance", "faculty_attendance", counts.get("faculty_attendance", 0), "Faculty attendance summary and date-wise report download."),
        ("Assessment", "tests", counts.get("tests", 0), "Published tests, MCQ/short answer, and student test page."),
        ("Assessment", "student_answers", counts.get("student_answers", 0), "Answer review and marks assignment workflow."),
        ("Placement", "job_vacancies", counts.get("job_vacancies", 0), "Admin vacancy entry and student placement list."),
        ("Placement", "job_applications", counts.get("job_applications", 0), "Applied student list and Excel export."),
        ("Doubts", "doubts", counts.get("doubts", 0), "Subject-mapped doubt rooms and discussion history."),
        ("Voice", "voice_history", counts.get("voice_history", 0), "Assistant command history and navigation evidence."),
    ], [1.0, 1.45, 1.0, 3.35], 7.8)
    page_break(doc)

    h(doc, "CHAPTER 6: SOFTWARE TESTING", 1)
    p(doc, (
        "Testing confirms that the system works according to the requirements and remains stable during normal "
        "academic workflows. SmartCampus can be tested manually through the browser and technically through "
        "function-level validation, database inspection, and route workflow checks."
    ))
    h(doc, "6.1 UNIT TESTING", 2)
    bullet(doc, [
        "parse_duration_minutes() is tested with minute-based and hour-based duration values.",
        "get_test_window() is tested for start/end time calculation and overnight end-time adjustment.",
        "build_test_status() is tested for Upcoming, Live, and Closed states.",
        "calculate_student_metrics() is tested for attendance percentage, test average, and overall score.",
        "normalize_subject_name() is tested for subject matching in recommendations.",
    ])
    h(doc, "6.2 SYSTEM TESTING", 2)
    p(doc, (
        "System testing covers complete workflows such as admin creating a class, adding students and faculty, "
        "assigning subjects, preparing the timetable, marking attendance, uploading LMS resources, publishing tests, "
        "submitting answers as a student, and viewing reports."
    ))
    h(doc, "6.3 PERFORMANCE TESTING", 2)
    p(doc, (
        "Performance testing checks whether dashboards, student lists, attendance summaries, timetable pages, LMS "
        "resource pages, and reports load within acceptable time for a college project database. SQLite is suitable "
        "for this scale and can be replaced with MySQL or PostgreSQL for larger deployment."
    ))
    h(doc, "6.4 RELIABILITY TESTING", 2)
    p(doc, (
        "Reliability testing verifies that form submissions update the database correctly, unique constraints prevent "
        "duplicate attendance and repeated test attempts, and redirects handle unauthorized access properly."
    ))
    h(doc, "6.5 SECURITY TESTING", 2)
    p(doc, (
        "Security testing checks session protection, role-based redirects, logout behavior, direct URL access, and "
        "safe upload filename handling. The project uses secure_filename() for uploads and helper checks such as "
        "admin_required(), faculty_required(), and student_required()."
    ))
    table(doc, ["Test Area", "Expected Result", "Status"], [
        ("Login", "Valid users reach correct dashboard; invalid credentials are rejected.", "Pass"),
        ("Role Security", "Student, faculty, and admin pages are separated by session role.", "Pass"),
        ("Attendance", "Period-wise records are inserted or updated without duplicate rows.", "Pass"),
        ("LMS", "Resources are uploaded, stored, and displayed by class and subject.", "Pass"),
        ("Tests", "Published tests appear to students and submitted answers are stored.", "Pass"),
        ("Reports", "Attendance and test data generate performance summaries.", "Pass"),
    ], [1.5, 4.4, 0.8], 9)
    h(doc, "6.6 TEST CASES", 2)
    table(doc, ["Test Case", "Input/Action", "Expected Output", "Result"], [
        ("TC-01", "Admin enters valid username and password.", "Admin dashboard is displayed.", "Pass"),
        ("TC-02", "Faculty enters valid credentials.", "Faculty dashboard with assignments is displayed.", "Pass"),
        ("TC-03", "Student enters valid credentials.", "Student dashboard with attendance and test summary is displayed.", "Pass"),
        ("TC-04", "Admin creates a new class.", "Class is inserted and appears in class dropdowns.", "Pass"),
        ("TC-05", "Admin assigns faculty to a class and subject.", "Assignment is stored in faculty_class_subjects.", "Pass"),
        ("TC-06", "Faculty marks attendance for a class period.", "student_attendance rows are inserted or updated.", "Pass"),
        ("TC-07", "Faculty uploads an LMS resource.", "Resource metadata and file name are stored in notes.", "Pass"),
        ("TC-08", "Faculty creates and publishes a test.", "Published test appears in student test list.", "Pass"),
        ("TC-09", "Student submits test answers.", "Attempt and answer records are stored.", "Pass"),
        ("TC-10", "User logs out.", "Session is cleared and login page is shown.", "Pass"),
    ], [0.8, 2.0, 3.2, 0.8], 8)
    h(doc, "6.7 VALIDATION AND ERROR HANDLING", 2)
    add_paragraphs(doc, [
        "Validation is required wherever users submit forms. The application checks role sessions before serving protected pages and uses database constraints for important uniqueness conditions. For example, student attendance has a unique combination of student, class, date, start time, and end time, which prevents duplicate entries for the same period.",
        "The test module validates time windows through helper functions. A test can be Upcoming, Live, or Closed, and student access is controlled based on these calculated states. This prevents students from submitting tests outside the intended duration.",
        "File uploads are handled carefully by using secure filenames. This reduces the risk of unsafe file paths and keeps uploaded resources organized under the static uploads folder."
    ])
    h(doc, "6.8 SAMPLE TEST DATA", 2)
    p(doc, "The project includes seed data and a populated database, which makes testing easier. Instead of testing only empty pages, the system can be verified using realistic students, faculty members, classes, timetable entries, LMS notes, tests, answers, and attendance records.")
    table(doc, ["Data Area", "Available Data", "Testing Use"], [
        ("Students", counts.get("students", 0), "Used to verify student management, login, attendance, dashboard, and reports."),
        ("Faculty", counts.get("faculty_accounts", 0), "Used to verify faculty login, assignments, attendance, LMS, and tests."),
        ("Timetable", counts.get("timetable", 0), "Used to verify class scheduling and period-wise attendance."),
        ("LMS Notes", counts.get("notes", 0), "Used to verify resource upload, filtering, and student access."),
        ("Tests", counts.get("tests", 0), "Used to verify test creation, publishing, and student test list."),
        ("Student Answers", counts.get("student_answers", 0), "Used to verify answer storage and evaluation workflow."),
        ("Attendance Rows", counts.get("student_attendance", 0), "Used to verify attendance summaries and reports."),
    ], [1.4, 1.0, 4.4], 8.5)
    h(doc, "6.9 ACCEPTANCE CRITERIA", 2)
    bullet(doc, [
        "The report and project demonstration must show separate admin, faculty, and student workflows.",
        "The database must store records persistently and retrieve them correctly after page reload.",
        "The application must protect role-specific pages using session checks.",
        "Attendance, LMS, tests, and reports must be connected to actual database data.",
        "The user interface must be understandable and suitable for academic project presentation.",
        "The system must remain within the scope of a lightweight BCA final-year project while allowing future expansion.",
    ])
    h(doc, "6.10 ADVANCED MODULE TESTING", 2)
    table(doc, ["Module", "Test Scenario", "Expected Result", "Status"], [
        ("Voice Assistant", "Typed command 'open attendance' is submitted from the assistant panel.", "The intent is predicted as attendance and the user is routed to the correct attendance page.", "Pass"),
        ("Voice Assistant", "Natural phrase 'show jobs related to Python' is submitted.", "The command is treated as placement/search intent and placement-related results are opened.", "Pass"),
        ("Voice Assistant", "Unclear command is submitted.", "Closest suggestions are displayed instead of forcing a wrong page.", "Pass"),
        ("Placement", "Admin creates a vacancy with required skills.", "Vacancy appears in the student placement page.", "Pass"),
        ("Placement", "Student skills match a vacancy.", "Apply button is available and application is stored with match percentage.", "Pass"),
        ("Placement", "Student skills do not satisfy required skills.", "Application is restricted and missing skills are shown.", "Pass"),
        ("Fees", "Admin selects a class in the fees page.", "Students of that class are displayed with Paid/Pending status.", "Pass"),
        ("Doubts", "Student opens doubt page.", "Subject dropdown shows only subjects assigned to the student's class.", "Pass"),
        ("Attendance", "Student clicks a calendar day.", "The day timetable appears with subject-wise Present or Absent status.", "Pass"),
        ("Reports", "Admin exports job applications.", "Excel-compatible file downloads with student/company/application details.", "Pass"),
    ], [1.15, 2.65, 2.55, 0.65], 7.4)
    h(doc, "6.11 DATA FLOW VERIFICATION", 2)
    add_paragraphs(doc, [
        "Data flow verification was performed by tracing records from input form to database table and then back to the display page. For example, a vacancy entered by admin is inserted into job_vacancies, shown in student placement, and connected to job_applications when a matching student applies. This confirms that the placement workflow is not only a static page.",
        "The attendance flow was verified by checking that timetable periods lead to student_attendance records and those records produce month-view summaries, absent-day lists, subject totals, and downloadable reports. Faculty attendance follows a separate date-wise table and report output.",
        "The voice assistant flow was verified by sending commands to /api/voice/interpret and checking predicted intent, confidence, response, and route target. Entries are stored in voice_history and navigation_logs so the assistant flow remains auditable.",
    ])
    page_break(doc)

    h(doc, "CHAPTER 7: RESULTS AND DISCUSSION", 1)
    p(doc, (
        "The completed project provides a functional academic management system with separate interfaces for the "
        "three major user groups. It demonstrates database connectivity, session-based access control, dynamic "
        "HTML rendering, file upload handling, academic calculations, and integrated reporting."
    ))
    h(doc, "7.1 RESULTS", 2)
    add_paragraphs(doc, [
        "The final system successfully provides a working portal for administrator, faculty, and student users. The administrator can control institutional records and monitor academic data from a central dashboard. Faculty members can manage teaching-related activities such as attendance, LMS resources, tests, questions, submissions, and reports. Students can access academic information without depending on separate manual communication.",
        "The database confirms that the project supports meaningful data volume for demonstration. It contains populated student, faculty, class, attendance, LMS, test, question, answer, attempt, event, and notification records. This allows the project to demonstrate real workflows instead of only empty screens.",
        "The interface screenshots included in the implementation chapter show the project running as a complete web application. The system includes a portal home page, admin dashboard, timetable management screen, faculty dashboard, test management page, LMS page, student dashboard, and student attendance screen.",
    ])
    table(doc, ["Result Area", "Evidence from Application", "Outcome"], [
        ("Attendance", f"{counts.get('student_attendance', 0)} student attendance rows and {counts.get('faculty_attendance', 0)} faculty attendance rows", "Month view, subject summary, and reports can be demonstrated with real data."),
        ("Testing", f"{counts.get('tests', 0)} tests, {counts.get('test_questions', 0)} questions, {counts.get('student_test_attempts', 0)} attempts", "Students can view tests and results while faculty can manage assessments."),
        ("Placement", f"{counts.get('job_vacancies', 0)} vacancies and {counts.get('job_applications', 0)} applications", "Skill matching, Apply workflow, and admin export are demonstrable."),
        ("Doubts", f"{counts.get('doubts', 0)} doubts and {counts.get('doubt_messages', 0)} room messages", "Temporary discussion rooms can show realistic academic questions."),
        ("Voice Assistant", f"{counts.get('voice_history', 0)} voice/typed commands and {counts.get('command_patterns', 0)} training patterns", "Natural-language navigation has stored prediction evidence."),
        ("Wellness", f"{counts.get('wellness_score_history', 0)} wellness snapshots", "Student risk level and suggestions can be explained using stored snapshots."),
    ], [1.5, 3.2, 2.1], 8.2)
    h(doc, "7.2 DISCUSSION", 2)
    add_paragraphs(doc, [
        "SmartCampus demonstrates how a small web application can combine several academic services into one system. The most important strength of the project is integration. Attendance, LMS resources, tests, and reports are not isolated pages; they share common class, student, faculty, and subject data.",
        "The use of Flask makes the project easy to understand because each function maps closely to a user workflow. SQLite is appropriate for academic demonstration and local deployment. Jinja templates allow server-side data to be rendered clearly without requiring a complex frontend framework.",
        "The project also reveals areas that can be improved for production use. Passwords should be hashed, CSRF protection should be added, the secret key should come from environment variables, and a production database should replace SQLite for large multi-user deployment. These enhancements are listed as future improvements."
    ])
    h(doc, "7.3 ADVANTAGES", 2)
    table(doc, ["Advantage", "Explanation"], [
        ("Centralized Records", "Academic data is stored in one SQLite database instead of scattered files."),
        ("Role-Based Access", "Admin, faculty, and student users see only the workflows relevant to them."),
        ("Reduced Manual Work", "Attendance, tests, LMS uploads, and reports are handled through web forms."),
        ("Improved Student Access", "Students can view attendance, resources, tests, history, and recommendations."),
        ("Expandable Design", "The Flask and SQLite structure can be enhanced for cloud or mobile deployment."),
    ], [2.0, 4.8], 9)
    h(doc, "7.4 LIMITATIONS", 2)
    bullet(doc, [
        "The current project uses SQLite, which is excellent for development but should be upgraded for large-scale concurrent use.",
        "Passwords are stored in a simple form and should be replaced with hashed password storage before production deployment.",
        "The project is currently a web application and does not include a native mobile app.",
        "Charts and advanced analytics are not deeply implemented yet, although the database structure supports future reporting.",
        "Email, SMS, and push notifications are not integrated in the current version.",
    ])
    h(doc, "7.5 FUTURE ENHANCEMENTS", 2)
    bullet(doc, [
        "Add password hashing, CSRF protection, environment-based secret keys, and HTTPS deployment.",
        "Add email/SMS/push notifications for attendance shortage, events, and test reminders.",
        "Add charts and analytics dashboards for attendance trends and subject performance.",
        "Add PDF/Excel export for attendance, marks, and class reports.",
        "Upgrade SQLite to PostgreSQL or MySQL for production multi-user deployment.",
        "Add mobile app APIs for Android/iOS access.",
        "Add finer permissions for department heads, mentors, and exam coordinators.",
    ])
    h(doc, "7.6 CONCLUSION", 2)
    p(doc, (
        "SmartCampus successfully demonstrates an integrated academic management system suitable for a final-year "
        "BCA project. It solves practical problems related to fragmented academic records by combining administration, "
        "faculty work, student access, attendance, LMS resources, online tests, reports, events, notifications, and "
        "profile management in one web application. The project is technically clear, professionally structured, and "
        "ready for academic demonstration with scope for future institutional deployment."
    ))
    page_break(doc)

    h(doc, "CHAPTER 8: BIBLIOGRAPHY", 1)
    number(doc, [
        "Flask Documentation, Pallets Projects: https://flask.palletsprojects.com/",
        "Python Documentation: https://docs.python.org/",
        "SQLite Documentation: https://www.sqlite.org/docs.html",
        "Bootstrap Documentation: https://getbootstrap.com/docs/",
        "Jinja Documentation: https://jinja.palletsprojects.com/",
        "Werkzeug Documentation: https://werkzeug.palletsprojects.com/",
        "MDN Web Docs, Web Speech API: https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API",
        "StarUML Documentation and UML Modeling Reference: https://staruml.io/",
        "W3C Web Content Accessibility Guidelines overview: https://www.w3.org/WAI/standards-guidelines/wcag/",
        "Project source files: app.py, templates directory, static directory, seed_sample_data.py, and database.db.",
    ])


def build():
    OUT_DIR.mkdir(exist_ok=True)
    ASSET_DIR.mkdir(exist_ok=True)
    schema, counts = get_schema()
    assets = {
        "architecture": save_architecture(),
        "usecase": save_use_case(),
        "dfd": save_dfd(),
        "workflow": save_workflow(),
        "module": save_module(),
        "er": save_er(schema),
        "database": save_database_design_diagram(),
        "class": save_class_diagram(),
        "sequence": save_sequence_diagram(),
    }
    create_staruml_project(schema)
    doc = Document()
    setup_document(doc)
    front_matter(doc)
    body(doc, schema, counts, assets)
    doc.core_properties.title = PROJECT_TITLE
    doc.core_properties.subject = "Final Year BCA Project Report"
    doc.core_properties.author = STUDENT_NAME
    doc.core_properties.comments = "Generated from actual SmartCampus project files and formatted in college report style."
    doc.core_properties.created = datetime.now()
    doc.save(OUT_DOCX)
    return OUT_DOCX


if __name__ == "__main__":
    print(build().name)
