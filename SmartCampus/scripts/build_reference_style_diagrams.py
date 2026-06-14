from __future__ import annotations

import math
import sqlite3
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt
except ModuleNotFoundError:
    Document = None
    WD_ALIGN_PARAGRAPH = None
    Inches = None
    Pt = None


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "generated_report" / "reference_style_diagrams"
OUT_DOCX = ROOT / "generated_report" / "SmartCampus_Reference_Style_Diagrams.docx"
OUT_PDF = ROOT / "generated_report" / "SmartCampus_Reference_Style_Diagrams.pdf"

BG = (250, 250, 250)
FILL = (238, 238, 238)
HEAD = (232, 232, 232)
LINE = (150, 150, 150)
DARK = (35, 35, 35)
MID = (95, 95, 95)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf"),
        Path("C:/Windows/Fonts/timesbd.ttf" if bold else "C:/Windows/Fonts/times.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


F10 = font(18)
F11 = font(20)
F12 = font(22)
F13 = font(24)
F14 = font(26)
F14B = font(26, True)
F16B = font(30, True)


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def wrap_text(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in str(text).split():
        candidate = f"{current} {word}".strip()
        if text_size(draw, candidate, fnt)[0] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def centered_text(draw: ImageDraw.ImageDraw, box, text: str, fnt=F12, fill=DARK, pad: int = 12):
    x1, y1, x2, y2 = box
    lines = wrap_text(draw, text, fnt, max(20, x2 - x1 - pad * 2))
    line_h = fnt.size + 5
    y = y1 + ((y2 - y1) - len(lines) * line_h) / 2
    for line in lines:
        w, _ = text_size(draw, line, fnt)
        draw.text((x1 + (x2 - x1 - w) / 2, y), line, font=fnt, fill=fill)
        y += line_h


def left_text(draw: ImageDraw.ImageDraw, pos, text: str, fnt=F11, fill=DARK):
    draw.text(pos, text, font=fnt, fill=fill)


def rect(draw, box, text: str, fnt=F12, fill=FILL):
    draw.rectangle(box, fill=fill, outline=LINE, width=2)
    centered_text(draw, box, text, fnt)


def oval(draw, box, text: str, fnt=F11):
    draw.ellipse(box, fill=FILL, outline=LINE, width=2)
    centered_text(draw, box, text, fnt)


def diamond(draw, cx: int, cy: int, w: int, h: int, text: str):
    pts = [(cx, cy - h // 2), (cx + w // 2, cy), (cx, cy + h // 2), (cx - w // 2, cy)]
    draw.polygon(pts, fill=FILL, outline=LINE)
    draw.line([pts[0], pts[1], pts[2], pts[3], pts[0]], fill=LINE, width=2)
    centered_text(draw, (cx - w // 2 + 10, cy - h // 2 + 10, cx + w // 2 - 10, cy + h // 2 - 10), text, F11)


def arrow(draw, start, end, label: str | None = None, width: int = 2):
    draw.line([start, end], fill=MID, width=width)
    sx, sy = start
    ex, ey = end
    angle = math.atan2(ey - sy, ex - sx)
    size = 12
    pts = [
        (ex, ey),
        (ex - size * math.cos(angle - math.pi / 6), ey - size * math.sin(angle - math.pi / 6)),
        (ex - size * math.cos(angle + math.pi / 6), ey - size * math.sin(angle + math.pi / 6)),
    ]
    draw.polygon(pts, fill=MID)
    if label:
        mx, my = (sx + ex) / 2, (sy + ey) / 2
        draw.rectangle((mx - 6, my - 18, mx + text_size(draw, label, F10)[0] + 8, my + 8), fill=BG)
        draw.text((mx, my - 16), label, font=F10, fill=DARK)


def poly_arrow(draw, points: list[tuple[int, int]], label: str | None = None):
    for a, b in zip(points, points[1:]):
        draw.line([a, b], fill=MID, width=2)
    arrow(draw, points[-2], points[-1], None, 2)
    if label:
        p = points[len(points) // 2]
        draw.text((p[0] + 8, p[1] - 24), label, font=F10, fill=DARK)


def table_box(draw, x: int, y: int, w: int, name: str, fields: list[tuple[str, str]]) -> tuple[int, int, int, int]:
    row_h = 40
    h = row_h * (len(fields) + 1)
    draw.rectangle((x, y, x + w, y + h), fill=FILL, outline=LINE, width=2)
    draw.rectangle((x, y, x + w, y + row_h), fill=HEAD, outline=LINE, width=2)
    centered_text(draw, (x, y, x + w, y + row_h), name.upper(), F12, DARK)
    split = x + int(w * 0.42)
    draw.line((split, y + row_h, split, y + h), fill=LINE, width=1)
    for idx, (typ, field) in enumerate(fields, start=1):
        yy = y + idx * row_h
        draw.line((x, yy, x + w, yy), fill=LINE, width=1)
        left_text(draw, (x + 14, yy + 9), typ, F10)
        left_text(draw, (split + 14, yy + 9), field, F10)
    return x, y, x + w, y + h


def lifeline(draw, x: int, label: str, top: int, bottom: int):
    draw.rectangle((x - 85, top, x + 85, top + 58), fill=FILL, outline=LINE, width=2)
    centered_text(draw, (x - 78, top + 4, x + 78, top + 54), label, F10)
    draw.line((x, top + 58, x, bottom), fill=(190, 190, 190), width=2)
    draw.rectangle((x - 85, bottom - 58, x + 85, bottom), fill=FILL, outline=LINE, width=2)
    centered_text(draw, (x - 78, bottom - 54, x + 78, bottom - 4), label, F10)


def get_schema() -> dict[str, list[tuple[str, str]]]:
    conn = sqlite3.connect(ROOT / "database.db")
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    schema = {}
    for (table,) in cur.fetchall():
        cur.execute(f"PRAGMA table_info({table})")
        schema[table] = [(row[2].lower() or "text", row[1]) for row in cur.fetchall()]
    conn.close()
    return schema


def save_workflow() -> Path:
    img = Image.new("RGB", (1600, 2200), BG)
    d = ImageDraw.Draw(img)
    rect(d, (640, 40, 960, 110), "User Opens SmartCampus", F12)
    rect(d, (660, 170, 940, 240), "Select Login Type", F12)
    diamond(d, 800, 350, 260, 150, "Role Valid?")
    rect(d, (300, 500, 560, 570), "Admin Dashboard", F12)
    rect(d, (670, 500, 930, 570), "Faculty Dashboard", F12)
    rect(d, (1040, 500, 1300, 570), "Student Dashboard", F12)
    arrow(d, (800, 110), (800, 170))
    arrow(d, (800, 240), (800, 275))
    arrow(d, (670, 350), (430, 500), "Admin")
    arrow(d, (800, 425), (800, 500), "Faculty")
    arrow(d, (930, 350), (1170, 500), "Student")
    poly_arrow(d, [(930, 350), (1080, 350), (1080, 210), (940, 210)], "No")

    branches = [
        (430, ["Manage Classes", "Manage Faculty/Students", "Prepare Timetable", "Fees and Reports", "Events and Notifications"]),
        (800, ["View Assigned Subjects", "Mark Attendance", "Upload LMS Notes", "Create Tests", "Review Student Progress"]),
        (1170, ["View Attendance", "Access LMS Resources", "Take Tests", "Doubt Room Chat", "Placement and Voice Assistant"]),
    ]
    for x, steps in branches:
        y = 650
        for step in steps:
            rect(d, (x - 140, y, x + 140, y + 70), step, F11)
            arrow(d, (x, y - 80), (x, y)) if y == 650 else arrow(d, (x, y - 45), (x, y))
            y += 135
        rect(d, (x - 140, y + 10, x + 140, y + 80), "Store / Read SQLite Data", F11)
        arrow(d, (x, y - 45), (x, y + 10))
    rect(d, (660, 1490, 940, 1560), "Updated Pages and Reports", F12)
    for x in (430, 800, 1170):
        arrow(d, (x, 1405), (800, 1490))
    rect(d, (670, 1660, 930, 1730), "Logout / Continue Session", F12)
    arrow(d, (800, 1560), (800, 1660))
    path = OUT_DIR / "01_workflow_flowchart.png"
    img.save(path)
    return path


def save_er(schema: dict[str, list[tuple[str, str]]]) -> Path:
    img = Image.new("RGB", (2200, 1600), BG)
    d = ImageDraw.Draw(img)
    tables = {
        "admin_credentials": (90, 60, 330),
        "faculty_accounts": (620, 60, 390),
        "classes": (1130, 60, 290),
        "events": (1580, 60, 330),
        "students": (880, 430, 390),
        "faculty_class_subjects": (310, 480, 390),
        "timetable": (1430, 430, 390),
        "student_attendance": (90, 900, 430),
        "notes": (610, 900, 390),
        "tests": (1090, 900, 390),
        "test_questions": (1540, 900, 390),
        "student_test_attempts": (310, 1260, 430),
        "student_answers": (870, 1260, 390),
        "doubts": (1350, 1260, 390),
        "job_applications": (1780, 1260, 360),
    }
    boxes = {}
    for name, (x, y, w) in tables.items():
        boxes[name] = table_box(d, x, y, w, name, schema.get(name, [])[:6])
    rels = [
        ("classes", "students"), ("classes", "timetable"), ("classes", "notes"), ("classes", "tests"),
        ("faculty_accounts", "faculty_class_subjects"), ("faculty_class_subjects", "classes"),
        ("faculty_accounts", "timetable"), ("students", "student_attendance"), ("timetable", "student_attendance"),
        ("tests", "test_questions"), ("students", "student_test_attempts"), ("tests", "student_test_attempts"),
        ("student_test_attempts", "student_answers"), ("test_questions", "student_answers"),
        ("students", "doubts"), ("students", "job_applications"), ("admin_credentials", "events"),
    ]
    for a, b in rels:
        ax1, ay1, ax2, ay2 = boxes[a]
        bx1, by1, bx2, by2 = boxes[b]
        start = ((ax1 + ax2) // 2, ay2 if ay2 < by1 else ay1)
        end = ((bx1 + bx2) // 2, by1 if ay2 < by1 else by2)
        arrow(d, start, end)
        ex, ey = end
        d.text((ex - 32, ey - 34), "0..*", font=F10, fill=MID)
    path = OUT_DIR / "02_er_diagram.png"
    img.save(path)
    return path


def save_use_case() -> Path:
    img = Image.new("RGB", (1000, 2450), BG)
    d = ImageDraw.Draw(img)
    actors = {
        "Admin User": (140, 1620, [
            ("Login", 575), ("Manage Users", 730), ("Manage Faculty", 885),
            ("Create Timetable", 1040), ("Manage Fees", 1195), ("Manage Events", 1350),
            ("View Reports", 1505), ("Monitor Voice Analytics", 1660),
        ]),
        "Faculty User": (140, 920, [
            ("Login", 120), ("View Assigned Classes", 275), ("Mark Attendance", 430),
            ("Upload LMS Resources", 585), ("Create Tests", 740), ("Review Students", 895),
            ("Raise Complaint", 1050),
        ]),
        "Student User": (140, 300, [
            ("Student Login", 120), ("View Dashboard", 275), ("View Attendance", 430),
            ("Access LMS", 585), ("Take Online Test", 740), ("Ask Doubt / Chat Room", 895),
            ("Apply Placement", 1050), ("Use Voice Assistant", 1205),
        ]),
    }
    for actor, (ax, ay, cases) in actors.items():
        rect(d, (ax - 90, ay - 38, ax + 90, ay + 38), actor, F10)
        for label, y in cases:
            x1, x2 = 520, 875
            oval(d, (x1, y - 60, x2, y + 60), label, F10)
            arrow(d, (ax + 90, ay), (x1, y))
    path = OUT_DIR / "03_use_case_diagram.png"
    img.save(path)
    return path


def save_dfd() -> Path:
    img = Image.new("RGB", (2200, 1150), BG)
    d = ImageDraw.Draw(img)
    rect(d, (40, 420, 250, 500), "Admin User", F12)
    rect(d, (40, 630, 250, 710), "Faculty User", F12)
    rect(d, (40, 840, 250, 920), "Student User", F12)
    processes = [
        ("1.0 Authentication and Profiles", (560, 70, 910, 150), "credentials", "D1 Users and Roles"),
        ("2.0 Academic Master Management", (560, 230, 910, 310), "classes/faculty", "D2 Academic Data"),
        ("3.0 Attendance and Timetable", (560, 390, 910, 470), "attendance", "D3 Attendance Records"),
        ("4.0 LMS and Test Management", (560, 550, 910, 630), "notes/tests", "D4 LMS and Assessment"),
        ("5.0 Doubt, Placement and Wellness", (560, 710, 910, 790), "support data", "D5 Engagement Records"),
        ("6.0 Reports, Events and Voice Assistant", (560, 870, 910, 950), "requests", "D6 Analytics and Reports"),
    ]
    stores = []
    for label, box, in_label, store_label in processes:
        rect(d, box, label, F11)
        sx1, sy1, sx2, sy2 = 1220, box[1] - 18, 1510, box[3] + 18
        d.ellipse((sx1, sy1, sx2, sy1 + 38), fill=FILL, outline=LINE, width=2)
        d.rectangle((sx1, sy1 + 19, sx2, sy2 - 19), fill=FILL, outline=LINE, width=2)
        d.ellipse((sx1, sy2 - 38, sx2, sy2), fill=FILL, outline=LINE, width=2)
        centered_text(d, (sx1 + 12, sy1 + 16, sx2 - 12, sy2 - 12), store_label, F10)
        stores.append((sx1, sy1, sx2, sy2))
        arrow(d, (250, (box[1] + box[3]) // 2), (560, (box[1] + box[3]) // 2), in_label)
        arrow(d, (910, (box[1] + box[3]) // 2), (1220, (box[1] + box[3]) // 2), "store/read")
    rect(d, (1760, 250, 2130, 330), "Role Dashboards", F12)
    rect(d, (1760, 520, 2130, 600), "Reports and Progress Views", F12)
    rect(d, (1760, 790, 2130, 870), "Voice Navigation Results", F12)
    for sy in [110, 270, 430, 590]:
        arrow(d, (1510, sy), (1760, 290), "page data")
    arrow(d, (1510, 750), (1760, 560), "insights")
    arrow(d, (1510, 910), (1760, 830), "intent")
    path = OUT_DIR / "04_data_flow_diagram.png"
    img.save(path)
    return path


def class_box(draw, box, title: str, attrs: list[str], methods: list[str]):
    x1, y1, x2, y2 = box
    draw.rectangle(box, fill=FILL, outline=LINE, width=2)
    draw.rectangle((x1, y1, x2, y1 + 52), fill=HEAD, outline=LINE, width=2)
    centered_text(draw, (x1, y1, x2, y1 + 52), title, F12, DARK)
    sep = y1 + 70 + len(attrs) * 30
    draw.line((x1, sep, x2, sep), fill=LINE, width=1)
    y = y1 + 70
    for attr in attrs:
        left_text(draw, (x1 + 18, y), f"+{attr}", F10)
        y += 30
    y = sep + 18
    for method in methods:
        left_text(draw, (x1 + 18, y), f"+{method}()", F10)
        y += 30


def save_class_diagram() -> Path:
    img = Image.new("RGB", (2200, 1500), BG)
    d = ImageDraw.Draw(img)
    boxes = {
        "User": (850, 360, 1210, 640),
        "AdminUser": (760, 60, 1080, 270),
        "FacultyUser": (1160, 60, 1480, 270),
        "StudentUser": (360, 60, 680, 300),
        "Database": (1540, 90, 1870, 360),
        "Class": (90, 520, 410, 760),
        "Attendance": (510, 760, 850, 1030),
        "Timetable": (60, 890, 400, 1130),
        "Note": (1010, 760, 1350, 1030),
        "Test": (1420, 520, 1760, 790),
        "Question": (1780, 870, 2120, 1110),
        "Doubt": (1000, 1120, 1340, 1390),
        "Placement": (1450, 1120, 1810, 1390),
    }
    data = {
        "User": (["String name", "String email", "String password", "String role"], ["login", "logout", "updateProfile"]),
        "AdminUser": (["String username"], ["manageUsers", "manageClasses", "viewReports", "manageEvents"]),
        "FacultyUser": (["String department", "String subject"], ["markAttendance", "uploadNote", "createTest", "reviewStudent"]),
        "StudentUser": (["String usn", "Integer classId"], ["viewAttendance", "takeTest", "submitDoubt", "applyJob"]),
        "Database": (["SQLite database.db"], ["storeUsers", "storeAttendance", "storeTests", "storeAnalytics"]),
        "Class": (["String name", "String department"], ["addClass", "assignFaculty"]),
        "Attendance": (["Date attendanceDate", "String status"], ["markAttendance", "buildSummary"]),
        "Timetable": (["String subjectName", "Time startTime"], ["addEntry", "deleteEntry"]),
        "Note": (["String title", "String fileName"], ["uploadNote", "searchContent"]),
        "Test": (["String title", "Date testDate"], ["publishTest", "calculateScore"]),
        "Question": (["String question", "Integer marks"], ["addQuestion", "deleteQuestion"]),
        "Doubt": (["String topic", "String roomCode"], ["createRoom", "sendMessage"]),
        "Placement": (["String skills", "Real matchPercent"], ["calculateMatch", "applyJob"]),
    }
    for name, box in boxes.items():
        attrs, methods = data[name]
        class_box(d, box, name, attrs, methods)
    for child in ["AdminUser", "FacultyUser", "StudentUser"]:
        x1, y1, x2, y2 = boxes[child]
        ux1, uy1, ux2, uy2 = boxes["User"]
        arrow(d, ((x1 + x2) // 2, y2), ((ux1 + ux2) // 2, uy1))
    rels = [
        ("StudentUser", "Class", "belongs to"), ("FacultyUser", "Class", "teaches"),
        ("FacultyUser", "Attendance", "marks"), ("FacultyUser", "Note", "uploads"),
        ("FacultyUser", "Test", "creates"), ("Test", "Question", "contains"),
        ("StudentUser", "Attendance", "views"), ("StudentUser", "Test", "attempts"),
        ("StudentUser", "Doubt", "creates"), ("StudentUser", "Placement", "applies"),
        ("AdminUser", "Database", "controls"), ("Database", "Attendance", "stores"),
        ("Database", "Test", "stores"), ("Database", "Placement", "stores"),
    ]
    for a, b, label in rels:
        ax1, ay1, ax2, ay2 = boxes[a]
        bx1, by1, bx2, by2 = boxes[b]
        arrow(d, ((ax1 + ax2) // 2, (ay1 + ay2) // 2), ((bx1 + bx2) // 2, (by1 + by2) // 2), label)
    path = OUT_DIR / "05_class_diagram.png"
    img.save(path)
    return path


def save_sequence() -> Path:
    img = Image.new("RGB", (1700, 2500), BG)
    d = ImageDraw.Draw(img)
    participants = [
        ("Student", 120), ("Admin", 330), ("Frontend", 600),
        ("Flask Server", 900), ("SQLite", 1210), ("Voice/ML Services", 1510),
    ]
    top, bottom = 60, 2410
    for label, x in participants:
        lifeline(d, x, label, top, bottom)
    steps = [
        (170, 120, 600, "Student Login Request"),
        (240, 600, 900, "POST /student_login"),
        (310, 900, 1210, "Validate Credentials"),
        (380, 1210, 900, "Student Found"),
        (450, 900, 600, "Open Dashboard"),
        (550, 120, 600, "View Attendance"),
        (620, 600, 900, "GET /student_attendance"),
        (690, 900, 1210, "Fetch Attendance Rows"),
        (760, 1210, 900, "Attendance Summary"),
        (830, 900, 600, "Render Calendar/Percent"),
        (960, 120, 600, "Take Online Test"),
        (1030, 600, 900, "GET /student_test/<id>"),
        (1100, 900, 1210, "Fetch Test Questions"),
        (1170, 1210, 900, "Question Data"),
        (1240, 120, 600, "Submit Answers"),
        (1310, 600, 900, "POST Answers"),
        (1380, 900, 1210, "Store Attempt and Answers"),
        (1450, 1210, 900, "Score Saved"),
        (1580, 120, 600, "Ask Doubt / Send Message"),
        (1650, 600, 900, "POST Doubt Room Message"),
        (1720, 900, 1210, "Store Chat Message"),
        (1790, 900, 600, "Updated Room Messages"),
        (1910, 330, 600, "Manage Timetable / Events"),
        (1980, 600, 900, "Admin POST Request"),
        (2050, 900, 1210, "Update Records"),
        (2120, 900, 600, "Success Response"),
        (2240, 120, 600, "Voice Command"),
        (2310, 600, 900, "POST /api/voice/interpret"),
        (2380, 900, 1510, "Predict Intent and Target URL"),
    ]
    for y, x1, x2, label in steps:
        if x1 < x2:
            arrow(d, (x1, y), (x2, y), label)
        else:
            arrow(d, (x1, y), (x2, y), label)
    path = OUT_DIR / "06_sequence_diagram.png"
    img.save(path)
    return path


def add_doc_page(doc, title: str, image_path: Path, caption: str):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run(title)
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(16)
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.add_run().add_picture(str(image_path), width=Inches(6.9))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cr = cap.add_run(caption)
    cr.italic = True
    cr.font.name = "Times New Roman"
    cr.font.size = Pt(10)
    doc.add_page_break()


def save_bundle(paths: list[Path]):
    if Document is None:
        save_pdf_bundle(paths)
        return

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.45)
    section.bottom_margin = Inches(0.45)
    section.left_margin = Inches(0.45)
    section.right_margin = Inches(0.45)
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("SmartCampus Reference-Style UML Diagrams")
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(18)
    intro = doc.add_paragraph()
    intro.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ir = intro.add_run("Prepared from the actual Flask, SQLite, Jinja, CSS, and JavaScript project structure.")
    ir.font.name = "Times New Roman"
    ir.font.size = Pt(11)
    doc.add_page_break()
    titles = [
        "Workflow / Flowchart Diagram",
        "Entity Relationship Diagram",
        "Use Case Diagram",
        "Data Flow Diagram",
        "Class Diagram",
        "Sequence Diagram",
    ]
    for i, (path, title_text) in enumerate(zip(paths, titles), start=1):
        add_doc_page(doc, title_text, path, f"Figure {i}: {title_text}")
    if doc.paragraphs[-1].text == "":
        pass
    doc.save(OUT_DOCX)

    save_pdf_bundle(paths)


def save_pdf_bundle(paths: list[Path]):
    pages = []
    for path in paths:
        img = Image.open(path).convert("RGB")
        img.thumbnail((1600, 2200))
        canvas = Image.new("RGB", (1700, 2400), "white")
        canvas.paste(img, ((1700 - img.width) // 2, (2400 - img.height) // 2))
        pages.append(canvas)
    pages[0].save(OUT_PDF, save_all=True, append_images=pages[1:])


def build() -> list[Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    schema = get_schema()
    paths = [
        save_workflow(),
        save_er(schema),
        save_use_case(),
        save_dfd(),
        save_class_diagram(),
        save_sequence(),
    ]
    save_bundle(paths)
    return paths


if __name__ == "__main__":
    for generated in build():
        print(generated.name)
    print(OUT_DOCX.name if OUT_DOCX.exists() else "DOCX skipped: python-docx is not installed")
    print(OUT_PDF.name)
