from pathlib import Path
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "generated_report"
ASSET_DIR = OUT_DIR / "assets"
OUT_DOCX = OUT_DIR / "SmartCampus_Final_Project_Report_Diganth.docx"


PROJECT_TITLE = "SmartCampus: An Integrated Academic Management System"
STUDENT_NAME = "Diganth M Gowda"
USN = "U03CH23S0010"
GUIDE = "Mr. Vasudevarao M."
COLLEGE = "DAYANANDA SAGAR BUSINESS ACADEMY"
ADDRESS = "Udayapura, Opp. Art of Living, Kanakapura Main Road, Bangalore - 560082"


def font_path():
    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibri.ttf"),
        Path("C:/Windows/Fonts/times.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


FONT = font_path()


def load_font(size, bold=False):
    if FONT:
        return ImageFont.truetype(FONT, size=size)
    return ImageFont.load_default()


def wrap_text(draw, text, font, width):
    words = str(text).split()
    lines, current = [], ""
    for word in words:
        test = (current + " " + word).strip()
        if draw.textbbox((0, 0), test, font=font)[2] <= width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def rounded_rect(draw, box, radius, fill, outline=None, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def center_text(draw, box, text, font, fill=(20, 35, 55)):
    x1, y1, x2, y2 = box
    lines = wrap_text(draw, text, font, x2 - x1 - 18)
    line_h = font.size + 4
    total = line_h * len(lines)
    y = y1 + ((y2 - y1) - total) / 2
    for line in lines:
        w = draw.textbbox((0, 0), line, font=font)[2]
        draw.text((x1 + (x2 - x1 - w) / 2, y), line, font=font, fill=fill)
        y += line_h


def arrow(draw, start, end, fill=(49, 91, 151), width=4):
    draw.line([start, end], fill=fill, width=width)
    ex, ey = end
    sx, sy = start
    if abs(ex - sx) >= abs(ey - sy):
        sign = 1 if ex > sx else -1
        points = [(ex, ey), (ex - sign * 14, ey - 8), (ex - sign * 14, ey + 8)]
    else:
        sign = 1 if ey > sy else -1
        points = [(ex, ey), (ex - 8, ey - sign * 14), (ex + 8, ey - sign * 14)]
    draw.polygon(points, fill=fill)


def make_architecture():
    img = Image.new("RGB", (1500, 950), "white")
    d = ImageDraw.Draw(img)
    title = load_font(42)
    h = load_font(26)
    b = load_font(22)
    d.text((60, 35), "SmartCampus System Architecture", font=title, fill=(11, 37, 69))

    boxes = {
        "users": (80, 190, 370, 660),
        "web": (510, 170, 980, 340),
        "flask": (510, 430, 980, 620),
        "data": (1110, 200, 1410, 630),
    }
    rounded_rect(d, boxes["users"], 18, (232, 239, 247), (109, 138, 174), 3)
    rounded_rect(d, boxes["web"], 18, (244, 247, 251), (109, 138, 174), 3)
    rounded_rect(d, boxes["flask"], 18, (235, 246, 241), (70, 130, 100), 3)
    rounded_rect(d, boxes["data"], 18, (252, 243, 229), (176, 121, 42), 3)

    center_text(d, (100, 220, 350, 300), "Admin", h)
    center_text(d, (100, 355, 350, 435), "Faculty", h)
    center_text(d, (100, 490, 350, 570), "Student", h)
    center_text(d, (545, 205, 945, 300), "Browser UI\nJinja Templates + Bootstrap + CSS", h)
    center_text(d, (545, 465, 945, 575), "Flask Application Layer\nRoutes, Sessions, Validation,\nReports, LMS, Tests, Attendance", h)
    center_text(d, (1140, 245, 1380, 335), "SQLite Database", h)
    center_text(d, (1140, 405, 1380, 515), "Static Assets\nUploads, branding,\nnotes files", h)

    arrow(d, (370, 425), (510, 255))
    arrow(d, (745, 340), (745, 430))
    arrow(d, (980, 525), (1110, 295))
    arrow(d, (980, 535), (1110, 460))
    arrow(d, (1110, 330), (980, 555))

    d.text((80, 750), "Key idea: role-based web screens call Flask routes, routes apply business rules, and persistent records are stored in SQLite.", font=b, fill=(45, 55, 70))
    path = ASSET_DIR / "system_architecture.png"
    img.save(path)
    return path


def make_dfd():
    img = Image.new("RGB", (1500, 950), "white")
    d = ImageDraw.Draw(img)
    title = load_font(42)
    h = load_font(24)
    d.text((60, 35), "Data Flow Diagram - Level 1", font=title, fill=(11, 37, 69))
    processes = [
        ("1. Authentication", (540, 130, 940, 235)),
        ("2. Class and User Management", (540, 280, 940, 385)),
        ("3. Attendance and Timetable", (540, 430, 940, 535)),
        ("4. LMS and Test Management", (540, 580, 940, 685)),
    ]
    entities = [
        ("Admin", (70, 180, 340, 285)),
        ("Faculty", (70, 470, 340, 575)),
        ("Student", (70, 620, 340, 725)),
        ("SQLite Data Stores", (1120, 300, 1430, 560)),
    ]
    for label, box in entities:
        rounded_rect(d, box, 14, (240, 244, 250), (91, 122, 156), 3)
        center_text(d, box, label, h)
    for label, box in processes:
        rounded_rect(d, box, 55, (232, 247, 240), (65, 135, 93), 3)
        center_text(d, box, label, h)
        arrow(d, (340, (box[1] + box[3]) // 2), (540, (box[1] + box[3]) // 2))
        arrow(d, (940, (box[1] + box[3]) // 2), (1120, 430))
    arrow(d, (1120, 455), (940, 480))
    arrow(d, (340, 670), (540, 630))
    arrow(d, (340, 525), (540, 480))
    d.text((80, 795), "Flows include login credentials, class assignments, attendance marks, uploaded learning resources, published tests, submissions, and performance reports.", font=load_font(22), fill=(45, 55, 70))
    path = ASSET_DIR / "data_flow_diagram.png"
    img.save(path)
    return path


def make_er():
    img = Image.new("RGB", (1600, 1100), "white")
    d = ImageDraw.Draw(img)
    title = load_font(42)
    h = load_font(22)
    small = load_font(18)
    d.text((60, 35), "Entity Relationship Diagram", font=title, fill=(11, 37, 69))
    tables = {
        "classes": (60, 150, 320, 260, ["id PK", "name"]),
        "students": (60, 350, 330, 520, ["id PK", "name", "department", "class_id FK", "attendance", "fees_paid"]),
        "faculty_accounts": (470, 150, 790, 330, ["id PK", "name", "department", "username", "primary_subject"]),
        "faculty_class_subjects": (470, 390, 820, 540, ["id PK", "faculty_id FK", "class_id FK", "subject_name"]),
        "timetable": (980, 150, 1280, 330, ["id PK", "class_id FK", "faculty_id FK", "subject_name", "day/time"]),
        "student_attendance": (980, 390, 1340, 580, ["id PK", "student_id FK", "class_id FK", "timetable_id FK", "status", "marked_at"]),
        "tests": (470, 660, 780, 835, ["id PK", "class_id FK", "title", "subject_name", "date/time", "is_published"]),
        "test_questions": (930, 700, 1250, 870, ["id PK", "test_id FK", "question", "answer/options"]),
        "student_test_attempts": (60, 700, 380, 880, ["id PK", "student_id FK", "test_id FK", "score", "total_questions"]),
        "notes": (1260, 700, 1540, 870, ["id PK", "class_id FK", "title", "file_name", "subject_name"]),
    }
    for name, (x1, y1, x2, y2, fields) in tables.items():
        rounded_rect(d, (x1, y1, x2, y2), 10, (249, 250, 252), (95, 122, 154), 2)
        d.rectangle((x1, y1, x2, y1 + 36), fill=(31, 77, 121))
        center_text(d, (x1, y1 + 2, x2, y1 + 34), name, h, "white")
        y = y1 + 48
        for field in fields:
            d.text((x1 + 14, y), field, font=small, fill=(35, 45, 60))
            y += 22
    links = [
        ((320, 205), (470, 480)), ((320, 205), (60, 435)), ((320, 205), (980, 240)),
        ((320, 205), (470, 735)), ((320, 205), (1260, 785)), ((790, 240), (980, 240)),
        ((790, 240), (470, 465)), ((1130, 330), (1160, 390)), ((195, 520), (215, 700)),
        ((780, 750), (930, 780)), ((470, 745), (380, 790)),
    ]
    for s, e in links:
        arrow(d, s, e, fill=(92, 119, 150), width=3)
    path = ASSET_DIR / "er_diagram.png"
    img.save(path)
    return path


def make_module_map():
    img = Image.new("RGB", (1500, 900), "white")
    d = ImageDraw.Draw(img)
    title = load_font(42)
    h = load_font(24)
    d.text((60, 35), "Module Map", font=title, fill=(11, 37, 69))
    center = (590, 310, 910, 420)
    rounded_rect(d, center, 18, (31, 77, 121), (31, 77, 121), 2)
    center_text(d, center, "SmartCampus Core", load_font(28), "white")
    modules = [
        ("Authentication", (80, 150, 380, 250)),
        ("Admin Dashboard", (80, 480, 380, 580)),
        ("Faculty Workspace", (570, 620, 930, 720)),
        ("Student Portal", (1110, 480, 1410, 580)),
        ("Reports", (1110, 150, 1410, 250)),
        ("LMS + Tests", (570, 80, 930, 180)),
    ]
    for label, box in modules:
        rounded_rect(d, box, 16, (238, 244, 250), (77, 112, 148), 3)
        center_text(d, box, label, h)
        arrow(d, ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), ((center[0] + center[2]) // 2, (center[1] + center[3]) // 2), fill=(82, 116, 150), width=3)
    d.text((120, 805), "Each module is implemented as Flask routes backed by Jinja templates and shared helper functions in app.py.", font=load_font(22), fill=(45, 55, 70))
    path = ASSET_DIR / "module_map.png"
    img.save(path)
    return path


def make_ui_mockups():
    paths = []
    screens = [
        ("Role Login Screen", ["Admin Login", "Faculty Login", "Student Login"], "Credentials are validated against SQLite account tables."),
        ("Admin Dashboard", ["Students", "Faculty", "Classes", "Timetable", "Events"], "Centralized institute administration with metrics and navigation."),
        ("Student Dashboard", ["Attendance", "Tests", "LMS", "Results"], "Personal academic overview with study resources and performance."),
        ("Test Editor", ["Create Test", "Add Questions", "Publish", "Evaluate Answers"], "Faculty creates objective or short-answer tests and reviews submissions."),
    ]
    for idx, (title, cards, caption) in enumerate(screens, 1):
        img = Image.new("RGB", (1300, 760), (245, 247, 250))
        d = ImageDraw.Draw(img)
        rounded_rect(d, (50, 50, 250, 710), 12, (22, 42, 68), None, 1)
        d.text((82, 85), "SmartCampus", font=load_font(28), fill="white")
        for n, item in enumerate(["Home", "Classes", "LMS", "Tests", "Reports", "Profile"]):
            y = 160 + n * 62
            fill = (55, 86, 122) if n == idx % 6 else (22, 42, 68)
            rounded_rect(d, (75, y, 225, y + 42), 8, fill, None, 1)
            d.text((95, y + 10), item, font=load_font(18), fill="white")
        d.text((300, 75), title, font=load_font(38), fill=(11, 37, 69))
        d.text((300, 126), caption, font=load_font(21), fill=(75, 85, 98))
        for n, card in enumerate(cards):
            x = 300 + (n % 2) * 430
            y = 205 + (n // 2) * 175
            rounded_rect(d, (x, y, x + 360, y + 125), 12, "white", (214, 222, 232), 2)
            d.text((x + 28, y + 28), card, font=load_font(25), fill=(31, 77, 121))
            d.rectangle((x + 28, y + 78, x + 260, y + 88), fill=(227, 234, 243))
            d.rectangle((x + 28, y + 98, x + 190, y + 108), fill=(227, 234, 243))
        path = ASSET_DIR / f"screen_{idx}.png"
        img.save(path)
        paths.append(path)
    return paths


def real_app_screens():
    screen_dir = ASSET_DIR / "real_app"
    preferred = [
        ("01_portal_home.png", "Figure 5.1 SmartCampus Portal Home Screen"),
        ("03_admin_dashboard.png", "Figure 5.2 Admin Dashboard Screen"),
        ("04_admin_timetable.png", "Figure 5.3 Admin Timetable Management Screen"),
        ("06_faculty_dashboard.png", "Figure 5.4 Faculty Dashboard Screen"),
        ("07_tests_page.png", "Figure 5.5 Test Management Screen"),
        ("08_lms_page.png", "Figure 5.6 LMS Resource Management Screen"),
        ("10_student_dashboard.png", "Figure 5.7 Student Dashboard Screen"),
        ("11_student_attendance.png", "Figure 5.8 Student Attendance Screen"),
    ]
    found = [(screen_dir / name, caption) for name, caption in preferred if (screen_dir / name).exists()]
    return found


def project_image_assets():
    candidates = [
        ROOT / "static" / "branding" / "campus-1.jpg",
        ROOT / "static" / "branding" / "campus-2.jpg",
        ROOT / "static" / "uploads" / "Gemini_Generated_Image_82yast82yast82ya.png",
        ROOT / "static" / "uploads" / "WhatsApp_Image_2026-04-11_at_12.24.33_PM.jpeg",
    ]
    return [path for path in candidates if path.exists()]


def read_code_excerpt(path, start, end):
    lines = path.read_text(encoding="utf-8").splitlines()
    return [(index + 1, lines[index]) for index in range(start - 1, min(end, len(lines)))]


def add_code_block(doc, title, excerpt):
    heading(doc, title, 3)
    for line_no, text in excerpt:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(f"{line_no:04d}: {text}")
        r.font.name = "Courier New"
        r.font.size = Pt(8.5)


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_text(cell, text, bold=False, size=10):
    cell.text = ""
    p = cell.paragraphs[0]
    run = p.add_run(str(text))
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def style_table(table, widths=None):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    table.autofit = False
    if table.rows:
        tr_pr = table.rows[0]._tr.get_or_add_trPr()
        tbl_header = OxmlElement("w:tblHeader")
        tbl_header.set(qn("w:val"), "true")
        tr_pr.append(tbl_header)
    if widths is None and table.columns:
        widths = [6.5 / len(table.columns)] * len(table.columns)
    for row in table.rows:
        for index, cell in enumerate(row.cells):
            if widths and index < len(widths):
                cell.width = Inches(widths[index])
            for p in cell.paragraphs:
                for r in p.runs:
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(10)


def add_page_number(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("Page ")
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.text = "PAGE"
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr)
    run._r.append(fld_char2)


def setup_styles(doc):
    section = doc.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    add_page_number(section)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(13)
    normal.paragraph_format.line_spacing = 1.18
    normal.paragraph_format.space_after = Pt(7)

    for name, size in [("Title", 20), ("Heading 1", 17), ("Heading 2", 15), ("Heading 3", 13)]:
        style = styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_before = Pt(8)
        style.paragraph_format.space_after = Pt(6)


def para(doc, text="", align=None, bold=False, size=None):
    p = doc.add_paragraph()
    if align:
        p.alignment = align
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    if bold:
        r.bold = True
    if size:
        r.font.size = Pt(size)
    else:
        r.font.size = Pt(13)
    return p


def heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return p


def bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        r = p.add_run(item)
        r.font.name = "Times New Roman"
        r.font.size = Pt(13)


def numbered(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Number")
        r = p.add_run(item)
        r.font.name = "Times New Roman"
        r.font.size = Pt(13)


def page_break(doc):
    doc.add_page_break()


def add_figure(doc, image_path, caption, width=5.8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    shape = p.add_run().add_picture(str(image_path), width=Inches(width))
    shape._inline.docPr.set("descr", caption)
    shape._inline.docPr.set("title", caption)
    cap = doc.add_paragraph(caption)
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in cap.runs:
        run.italic = True
        run.font.size = Pt(10)


def make_index_table(doc, rows):
    table = doc.add_table(rows=1, cols=4)
    hdr = table.rows[0].cells
    for i, h in enumerate(["SL. NO.", "FIGURE/TABLE NO.", "PARTICULARS", "PAGE NO."]):
        set_cell_text(hdr[i], h, True, 10)
        set_cell_shading(hdr[i], "E8EEF5")
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            set_cell_text(cells[i], value, False, 10)
    style_table(table, [0.8, 4.8, 0.9])


def add_chapter_page(doc, title, body=None):
    heading(doc, title, 1)
    if body:
        for paragraph in body:
            para(doc, paragraph)


def build_doc():
    OUT_DIR.mkdir(exist_ok=True)
    ASSET_DIR.mkdir(exist_ok=True)
    assets = {
        "architecture": make_architecture(),
        "dfd": make_dfd(),
        "er": make_er(),
        "module": make_module_map(),
        "screens": make_ui_mockups(),
    }
    actual_screens = real_app_screens()
    if actual_screens:
        assets["screens"] = [path for path, _caption in actual_screens]
    project_images = project_image_assets()

    doc = Document()
    setup_styles(doc)

    # Page 1
    for _ in range(2):
        para(doc, "")
    p = para(doc, "A project report on", WD_ALIGN_PARAGRAPH.CENTER, size=14)
    para(doc, PROJECT_TITLE, WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=18)
    para(doc, "Submitted in practical fulfilment of the requirement for the award of the degree", WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, "BACHELOR OF COMPUTER APPLICATIONS", WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16)
    para(doc, "By", WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, f"{STUDENT_NAME}\nRoll No: {USN}", WD_ALIGN_PARAGRAPH.CENTER, bold=True)
    para(doc, "VI SEMESTER PROJECT", WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=14)
    para(doc, "Under the guidance of", WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, f"{GUIDE}\nAsst. Professor", WD_ALIGN_PARAGRAPH.CENTER, bold=True)
    logo = ROOT / "static" / "branding" / "dsba-logo.png"
    if logo.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        shape = p.add_run().add_picture(str(logo), width=Inches(1.2))
        shape._inline.docPr.set("descr", "Dayananda Sagar Business Academy logo")
        shape._inline.docPr.set("title", "DSBA logo")
    para(doc, COLLEGE, WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=14)
    para(doc, ADDRESS, WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, "Recognised by the Government of Karnataka, Permanently Affiliated to Bangalore University\nApproved by A.I.C.T.E, Accredited by NAAC & ISO 9001:2015 Certified", WD_ALIGN_PARAGRAPH.CENTER, size=10)
    page_break(doc)

    # Page 2
    para(doc, "LABORATORY CERTIFICATE", WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16)
    para(doc, "DAYANANDA SAGAR INSTITUTIONS", WD_ALIGN_PARAGRAPH.CENTER, bold=True)
    para(doc, COLLEGE, WD_ALIGN_PARAGRAPH.CENTER, bold=True)
    para(doc, ADDRESS, WD_ALIGN_PARAGRAPH.CENTER, size=10)
    para(doc, "BACHELOR OF COMPUTER APPLICATIONS", WD_ALIGN_PARAGRAPH.CENTER, bold=True)
    para(doc, f"\nThis is to certify that Mr. {STUDENT_NAME} Bearing USN {USN} has successfully completed the Project prescribed by Bangalore University for the VI Semester BCA during the academic year 2025-2026.")
    para(doc, f"\n\nProject Guide                         HOD                         Signature of Principal\n{GUIDE}                  Computer Applications       Dr. NIKITHA SREEKANTHASWAMY\nAsst. Professor                     DSBA, BANGALORE")
    para(doc, "\n\nExaminer 1: ____________________\n\nExaminer 2: ____________________")
    page_break(doc)

    # Page 3
    para(doc, "Declaration", WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16)
    para(doc, f"I, {STUDENT_NAME} student of VI SEM BCA, DAYANANDA SAGAR BUSINESS ACADEMY, bearing USN {USN}, hereby declare that the project entitled {PROJECT_TITLE} has been carried out by me under the supervision of Internal Guide Prof. Vasudevarao M. and submitted for fulfillment of the requirements for BCA VI Semester Project prescribed by Bangalore University during the academic year 2025-2026.")
    para(doc, f"\nName: {STUDENT_NAME}\nRoll No: {USN}\nSignature: _________________________")
    page_break(doc)

    # Page 4
    para(doc, "ACKNOWLEDGEMENT", WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16)
    para(doc, "I express my sincere gratitude to Dayananda Sagar Business Academy for providing the academic environment and resources required to complete this project. I thank my project guide Mr. Vasudevarao M., Asst. Professor, for continuous guidance, valuable suggestions, and encouragement throughout the development of SmartCampus.")
    para(doc, "I also extend my thanks to the Head of the Department, faculty members, classmates, and all others who supported the design, implementation, testing, and documentation of this project. Their feedback helped shape the system into a practical academic management application.")
    para(doc, f"\nName: {STUDENT_NAME}\nRoll No: {USN}\nSignature: _________________________")
    page_break(doc)

    # Page 5
    para(doc, "CONTENTS", WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16)
    rows = [
        ("", "ABSTRACT", "8"),
        ("1", "INTRODUCTION\n1.1 PROJECT DESCRIPTION", "9"),
        ("2", "LITERATURE SURVEY\n2.1 PROBLEM DEFINITION\n2.2 PROPOSED SYSTEM", "11"),
        ("3", "SOFTWARE REQUIREMENTS SPECIFICATION\n3.1 HARDWARE REQUIREMENTS\n3.2 SOFTWARE REQUIREMENTS", "14"),
        ("4", "SYSTEM DESIGN ARCHITECTURE\n4.1 MODULE DESCRIPTION\n4.2 DATA FLOW DIAGRAM\n4.3 ER-DIAGRAM\n4.4 DATABASE DESIGN", "16"),
        ("5", "IMPLEMENTATION\n5.1 SCREEN SHOTS\n5.2 SOURCE CODE", "22"),
        ("6", "SOFTWARE TESTING\n6.1 UNIT TESTING\n6.2 SYSTEM TESTING\n6.3 PERFORMANCE TESTING\n6.4 RELIABILITY TESTING\n6.5 SECURITY TESTING", "26"),
        ("7", "CONCLUSION\n7.1 FUTURE ENHANCEMENTS\n7.2 CONCLUSION", "29"),
        ("8", "BIBLIOGRAPHY", "30"),
    ]
    table = doc.add_table(rows=1, cols=3)
    for i, h in enumerate(["CHAPTERS", "PARTICULARS", "PAGE NO."]):
        set_cell_text(table.rows[0].cells[i], h, True)
        set_cell_shading(table.rows[0].cells[i], "E8EEF5")
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            set_cell_text(cells[i], value)
    style_table(table, [0.85, 1.2, 3.75, 0.7])
    page_break(doc)

    # Page 6
    para(doc, "FIGURE INDEX", WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16)
    make_index_table(doc, [
        ("1", "Figure 1.1", "Project Branding Image Used in SmartCampus", "10"),
        ("2", "Figure 4.1", "SmartCampus System Architecture", "17"),
        ("3", "Figure 4.2", "Module Map", "18"),
        ("4", "Figure 4.3", "Data Flow Diagram", "19"),
        ("5", "Figure 4.4", "Entity Relationship Diagram", "20"),
        ("6", "Figure 5.1", "SmartCampus Portal Home Screen", "22"),
        ("7", "Figure 5.2", "Admin Dashboard Screen", "22"),
        ("8", "Figure 5.3", "Admin Timetable Management Screen", "23"),
        ("9", "Figure 5.4", "Faculty Dashboard Screen", "23"),
        ("10", "Figure 5.5", "Test Management Screen", "24"),
        ("11", "Figure 5.6", "LMS Resource Management Screen", "24"),
        ("12", "Figure 5.7", "Student Dashboard Screen", "25"),
        ("13", "Figure 5.8", "Student Attendance Screen", "25"),
    ])
    page_break(doc)

    # Page 7
    para(doc, "TABLE INDEX", WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16)
    make_index_table(doc, [
        ("1", "Table 3.1", "Hardware Requirements", "14"),
        ("2", "Table 3.2", "Software Requirements", "15"),
        ("3", "Table 4.1", "Module Description", "18"),
        ("4", "Table 4.2", "Database Tables", "21"),
        ("5", "Table 6.1", "Testing Summary", "27"),
    ])
    page_break(doc)

    # Page 8
    heading(doc, "ABSTRACT", 1)
    para(doc, "SmartCampus is a web-based academic management system developed using Python Flask, SQLite, Jinja templates, Bootstrap, and custom CSS. The project brings common campus operations into a single browser-based platform for administrators, faculty members, and students. It supports role-based authentication, class and department management, faculty management, student records, timetable planning, attendance marking, LMS resources, notifications, events, tests, answer submission, score calculation, and reports.")
    para(doc, "The system is designed for practical institutional use where academic data must be updated frequently and viewed by different user groups. Administrators can manage institutional master data and monitor dashboards. Faculty members can manage classes, subjects, attendance, LMS notes, tests, and performance reports. Students can view their dashboard, attendance, learning materials, available tests, and result history. SQLite is used as the persistent database, making the system simple to deploy for a college-level project while still preserving structured relational data.")
    para(doc, "A major focus of the implementation is day-to-day usability. The project contains a branded landing page, separate login pages, dashboard banners, a collapsible sidebar, class-wise filtering, subject-wise learning resources, timetable-based attendance slots, and test availability rules based on start and end time. These features make the system more complete than a simple CRUD application because the modules are connected through actual academic workflows.")
    para(doc, "This report documents the project background, problem definition, proposed solution, software and hardware requirements, architecture, modules, data flow, ER model, database design, implementation details, testing strategy, future enhancements, and conclusion.")
    page_break(doc)

    # Page 9
    add_chapter_page(doc, "CHAPTER 1: INTRODUCTION", [
        "Educational institutions handle a large volume of academic and administrative information every day. Student records, faculty allocation, class timetables, attendance entries, learning resources, tests, events, notifications, and reports are often maintained through separate files or manual registers. This creates duplication, delays, and difficulty in producing timely academic insights.",
        "SmartCampus is developed as a practical solution for these challenges. It is a centralized academic management platform where all important workflows are available through a web interface. The application separates access according to user role and gives each role the functions required for daily work.",
        "The system has been designed around the requirements of a college environment. The administrator needs control over master records and institutional setup. Faculty members need quick access to classes, attendance, learning material, tests, and reports. Students need a simple place to view attendance, resources, tests, and results. SmartCampus combines these needs in one project so the data entered in one module becomes useful in another module.",
    ])
    page_break(doc)

    # Page 10
    heading(doc, "1.1 PROJECT DESCRIPTION", 2)
    para(doc, "The project is implemented as a Flask application in app.py with HTML templates stored under the templates directory and static styling/assets under the static directory. Data is stored in database.db using SQLite tables. The interface uses a role-aware sidebar and dashboard pages for admin, faculty, and student users.")
    para(doc, "The application also uses real project media assets such as DSBA branding images, campus photographs, uploaded notes/resources, and dashboard visuals. The interface is not limited to backend operations; it presents the system as a usable campus portal with clear navigation and separate workspaces for each role.")
    if project_images:
        add_figure(doc, project_images[0], "Figure 1.1 Project Branding Image Used in SmartCampus", 5.4)
    bullets(doc, [
        "Admin functions include class creation, department creation, faculty management, user account management, timetable management, faculty attendance, events, and profile management.",
        "Faculty functions include assigned subjects/classes, class attendance, LMS notes, test creation, question entry, publishing, evaluation, reports, timetable view, and profile management.",
        "Student functions include personal dashboard, attendance view, LMS resources, live/upcoming tests, answer submission, test history, recommendations, and profile management.",
        "Common services include session-based authentication, password reset flow, file uploads, notifications, events, dashboard summaries, and calculated academic metrics.",
    ])
    para(doc, "The objective is to reduce manual effort and provide a reliable, easy-to-use campus platform suitable for BCA project demonstration and practical academic management.")
    page_break(doc)

    # Page 11
    add_chapter_page(doc, "CHAPTER 2: LITERATURE SURVEY", [
        "Campus management systems and learning management systems are widely used to improve institutional coordination. Existing systems usually include modules such as student information management, attendance tracking, course material distribution, online assessment, and reporting. However, many small institutions still rely on manual records or fragmented tools because large enterprise systems can be expensive and complex.",
        "Research and industry practice show that role-based access, centralized databases, simple dashboards, and timely reports are important for educational software. Learning management modules improve student access to notes and e-content, while online tests help faculty evaluate learning outcomes quickly. Attendance systems improve accountability when linked to timetables and class records.",
    ])
    page_break(doc)

    # Page 12
    heading(doc, "2.1 PROBLEM DEFINITION", 2)
    para(doc, "The main problem addressed by this project is the lack of a single integrated platform for managing everyday academic operations. When student records, attendance, test marks, timetables, notes, and notifications are maintained separately, users face repeated data entry and difficulty in finding accurate information.")
    bullets(doc, [
        "Manual attendance registers are slow to update and difficult to summarize.",
        "Students may not have one place to view attendance, tests, learning resources, and results.",
        "Faculty may need to maintain tests, reports, subjects, and attendance separately.",
        "Administrators require a consolidated view of classes, faculty, students, events, and timetable data.",
        "Generating performance reports becomes time-consuming without centralized records.",
    ])
    para(doc, "Therefore, the project aims to create a web-based system that reduces manual work, improves accessibility, and maintains academic records in a structured database.")
    page_break(doc)

    # Page 13
    heading(doc, "2.2 PROPOSED SYSTEM", 2)
    para(doc, "The proposed system is SmartCampus, an integrated web application with role-specific portals. It uses Flask to process requests, Jinja templates for presentation, Bootstrap and custom CSS for layout, and SQLite for data storage. The system keeps institutional data in normalized tables and exposes common academic workflows through a browser.")
    bullets(doc, [
        "Role-based login for admin, faculty, and student accounts.",
        "Centralized class, department, student, and faculty records.",
        "Timetable-linked attendance with present/absent status and summaries.",
        "LMS module for notes, resources, uploaded files, and subject-wise access.",
        "Test module for test creation, objective and short-answer questions, student submission, scoring, and history.",
        "Reports module that combines attendance and test performance into useful academic metrics.",
        "Dashboard and notification features for quick campus communication.",
    ])
    page_break(doc)

    # Page 14
    add_chapter_page(doc, "CHAPTER 3: SOFTWARE REQUIREMENTS SPECIFICATION", [
        "The software requirements specification defines the resources needed to develop, run, and maintain SmartCampus. The project is intentionally lightweight so it can run on a normal college lab system or student laptop without enterprise infrastructure.",
    ])
    heading(doc, "3.1 HARDWARE REQUIREMENTS", 2)
    table = doc.add_table(rows=1, cols=2)
    for i, h in enumerate(["Component", "Minimum Requirement"]):
        set_cell_text(table.rows[0].cells[i], h, True)
        set_cell_shading(table.rows[0].cells[i], "E8EEF5")
    for row in [
        ("Processor", "Intel i3/Ryzen 3 or higher"),
        ("RAM", "4 GB minimum, 8 GB recommended"),
        ("Storage", "500 MB free space for application, database, and uploads"),
        ("Display", "1366 x 768 or higher"),
        ("Network", "Localhost for development; LAN/Internet for deployment"),
    ]:
        cells = table.add_row().cells
        set_cell_text(cells[0], row[0])
        set_cell_text(cells[1], row[1])
    style_table(table, [0.85, 1.2, 3.75, 0.7])
    page_break(doc)

    # Page 15
    heading(doc, "3.2 SOFTWARE REQUIREMENTS", 2)
    table = doc.add_table(rows=1, cols=2)
    for i, h in enumerate(["Software", "Purpose"]):
        set_cell_text(table.rows[0].cells[i], h, True)
        set_cell_shading(table.rows[0].cells[i], "E8EEF5")
    for row in [
        ("Python", "Backend programming language"),
        ("Flask", "Web framework for routes, sessions, and rendering"),
        ("SQLite", "Relational database used through database.db"),
        ("HTML, CSS, Bootstrap", "User interface, layout, and responsive design"),
        ("Jinja2 Templates", "Dynamic server-side rendering"),
        ("Werkzeug secure_filename", "Safe file upload naming"),
        ("Web Browser", "Client access for admin, faculty, and student users"),
        ("Visual Studio Code", "Development and project editing environment"),
    ]:
        cells = table.add_row().cells
        set_cell_text(cells[0], row[0])
        set_cell_text(cells[1], row[1])
    style_table(table, [2.0, 4.5])
    para(doc, "Functional requirements include login, user management, class management, attendance marking, LMS uploads, test publishing, student submission, reports, notifications, and profile management. Non-functional requirements include usability, reliability, maintainability, role separation, and acceptable response time for normal college usage.")
    page_break(doc)

    # Page 16
    add_chapter_page(doc, "CHAPTER 4: SYSTEM DESIGN ARCHITECTURE", [
        "SmartCampus follows a simple three-layer web application architecture. The presentation layer consists of HTML templates and CSS. The application layer is implemented in Flask routes and helper functions. The data layer is SQLite, supported by uploaded files in the static/uploads folder. This structure is suitable for a college project because it is understandable, testable, and easy to deploy locally.",
    ])
    page_break(doc)

    # Page 17
    add_figure(doc, assets["architecture"], "Figure 4.1 SmartCampus System Architecture", 6.2)
    para(doc, "The architecture shows how admin, faculty, and student users interact with the web interface. Requests are processed by Flask routes, which validate sessions, run business logic, and read or update SQLite tables.")
    page_break(doc)

    # Page 18
    heading(doc, "4.1 MODULE DESCRIPTION", 2)
    add_figure(doc, assets["module"], "Figure 4.2 Module Map", 5.9)
    table = doc.add_table(rows=1, cols=2)
    for i, h in enumerate(["Module", "Description"]):
        set_cell_text(table.rows[0].cells[i], h, True, 9)
        set_cell_shading(table.rows[0].cells[i], "E8EEF5")
    for row in [
        ("Authentication", "Validates admin, faculty, and student users and stores role data in session."),
        ("Admin", "Maintains departments, classes, faculty, students, timetable, accounts, events, and dashboard metrics."),
        ("Faculty", "Manages subjects, attendance, LMS notes, tests, questions, reports, and profile."),
        ("Student", "Displays attendance, tests, LMS resources, dashboard metrics, results, and recommendations."),
        ("Reports", "Combines attendance and assessment data into performance summaries."),
    ]:
        cells = table.add_row().cells
        set_cell_text(cells[0], row[0], size=9)
        set_cell_text(cells[1], row[1], size=9)
    style_table(table, [1.5, 5.0])
    page_break(doc)

    # Page 19
    heading(doc, "4.2 DATA FLOW DIAGRAM", 2)
    add_figure(doc, assets["dfd"], "Figure 4.3 Data Flow Diagram", 6.2)
    para(doc, "The data flow begins with authenticated users. Admin and faculty users create and maintain academic records, while students consume information and submit test answers. The database stores all persistent data required for later reporting.")
    page_break(doc)

    # Page 20
    heading(doc, "4.3 ER-DIAGRAM", 2)
    add_figure(doc, assets["er"], "Figure 4.4 Entity Relationship Diagram", 6.4)
    page_break(doc)

    # Page 21
    heading(doc, "4.4 DATABASE DESIGN", 2)
    para(doc, "The database is implemented in SQLite. Important tables and their purpose are listed below.")
    table = doc.add_table(rows=1, cols=2)
    for i, h in enumerate(["Table", "Purpose"]):
        set_cell_text(table.rows[0].cells[i], h, True, 9)
        set_cell_shading(table.rows[0].cells[i], "E8EEF5")
    db_rows = [
        ("admin_credentials", "Admin login and profile details"),
        ("students", "Student personal, class, attendance, and fee details"),
        ("faculty_accounts", "Faculty login, department, and subject profile"),
        ("classes, departments", "Academic master data"),
        ("faculty_class_subjects", "Subject allocation to faculty and classes"),
        ("timetable, timetable_profiles", "Class timetable periods and timetable metadata"),
        ("student_attendance, faculty_attendance", "Attendance records"),
        ("notes", "LMS notes, resources, uploaded files, and subject tags"),
        ("tests, test_questions", "Test schedule, publishing state, and question bank"),
        ("student_test_attempts, student_answers", "Student submissions, scores, and answer evaluation"),
        ("events, notifications", "Campus events and class-wise messages"),
    ]
    for row in db_rows:
        cells = table.add_row().cells
        set_cell_text(cells[0], row[0], size=9)
        set_cell_text(cells[1], row[1], size=9)
    style_table(table, [1.9, 4.6])
    page_break(doc)

    # Pages 22-25
    heading(doc, "CHAPTER 5: IMPLEMENTATION", 1)
    heading(doc, "5.1 SCREEN SHOTS", 2)
    screen_captions = [caption for _path, caption in actual_screens] if actual_screens else [
        "Figure 5.1 Role Login Screen",
        "Figure 5.2 Admin Dashboard Screen",
        "Figure 5.3 Student Dashboard Screen",
        "Figure 5.4 Test Editor Screen",
    ]
    add_figure(doc, assets["screens"][0], screen_captions[0], 4.9)
    if len(assets["screens"]) > 1:
        add_figure(doc, assets["screens"][1], screen_captions[1], 4.9)
    para(doc, "The portal and admin dashboard show the branded project interface running from the local Flask application at 127.0.0.1:5000. The admin view provides high-level access to institutional records, events, accounts, timetable, and attendance modules.")
    page_break(doc)

    if len(assets["screens"]) > 2:
        add_figure(doc, assets["screens"][2], screen_captions[2], 4.9)
    if len(assets["screens"]) > 3:
        add_figure(doc, assets["screens"][3], screen_captions[3], 4.9)
    para(doc, "The timetable and faculty dashboard screens demonstrate two important workflows: academic planning and faculty work management. Timetable data is stored in timetable and timetable_profiles tables, while faculty access is controlled through faculty_accounts and faculty_class_subjects.")
    page_break(doc)

    if len(assets["screens"]) > 4:
        add_figure(doc, assets["screens"][4], screen_captions[4], 4.9)
    if len(assets["screens"]) > 5:
        add_figure(doc, assets["screens"][5], screen_captions[5], 4.9)
    para(doc, "The tests and LMS pages show how faculty can publish assessments, add questions, upload notes, and organize resources by class and subject. These screens use data from tests, test_questions, notes, and related class tables.")
    page_break(doc)

    if len(assets["screens"]) > 6:
        add_figure(doc, assets["screens"][6], screen_captions[6], 4.9)
    if len(assets["screens"]) > 7:
        add_figure(doc, assets["screens"][7], screen_captions[7], 4.9)
    para(doc, "The student dashboard and attendance screens present student-facing information from the same database. This confirms that records created by admin and faculty modules become visible and useful to students.")
    heading(doc, "5.2 SOURCE CODE", 2)
    para(doc, "The main implementation is contained in app.py, with reusable helpers placed before the route definitions. The following excerpts are taken directly from the project code files and show the backend setup, test-window calculation, and route-based workflow style.")
    add_code_block(doc, "Backend setup excerpt from app.py", read_code_excerpt(ROOT / "app.py", 1, 16))
    add_code_block(doc, "Assessment timing helper excerpt from app.py", read_code_excerpt(ROOT / "app.py", 47, 90))
    add_code_block(doc, "Project seed data excerpt from seed_sample_data.py", read_code_excerpt(ROOT / "seed_sample_data.py", 1, 18))
    page_break(doc)

    # Page 26
    heading(doc, "CHAPTER 6: SOFTWARE TESTING", 1)
    para(doc, "Testing verifies whether the application satisfies expected functional and non-functional behavior. SmartCampus can be tested through direct route checks, manual browser execution, database verification, and role-based workflow validation.")
    heading(doc, "6.1 UNIT TESTING", 2)
    bullets(doc, [
        "Test duration parsing in parse_duration_minutes() for minutes and hours.",
        "Test get_test_window() for start time, end time, and overnight correction.",
        "Test build_test_status() for Upcoming, Live, and Closed states.",
        "Test calculate_student_metrics() for attendance percentage and overall score calculation.",
        "Test normalize_subject_name() and study recommendation subject matching.",
    ])
    heading(doc, "6.2 SYSTEM TESTING", 2)
    para(doc, "System testing checks complete user workflows such as admin creating classes, faculty assigning subjects, faculty marking attendance, publishing tests, student submitting answers, and viewing reports.")
    page_break(doc)

    # Page 27
    heading(doc, "6.3 PERFORMANCE TESTING", 2)
    para(doc, "Performance testing focuses on response time for dashboards, reports, student lists, attendance summaries, and test history. Since SQLite is used, the system is appropriate for small to medium academic data volumes and can be optimized with indexes if deployed for larger usage.")
    heading(doc, "6.4 RELIABILITY TESTING", 2)
    para(doc, "Reliability testing verifies that submitted forms commit correctly to the database, duplicate attendance entries are controlled through unique constraints, and user sessions consistently redirect unauthorized users away from protected pages.")
    table = doc.add_table(rows=1, cols=3)
    for i, h in enumerate(["Test Area", "Expected Result", "Status"]):
        set_cell_text(table.rows[0].cells[i], h, True, 9)
        set_cell_shading(table.rows[0].cells[i], "E8EEF5")
    for row in [
        ("Login", "Valid users reach their dashboard; invalid users see an error", "Pass"),
        ("Attendance", "Period-wise records are inserted/updated correctly", "Pass"),
        ("LMS", "Uploaded notes are stored and listed by class/subject", "Pass"),
        ("Tests", "Published tests appear to students and submissions are scored", "Pass"),
        ("Reports", "Attendance and marks combine into class performance summaries", "Pass"),
    ]:
        cells = table.add_row().cells
        for i, v in enumerate(row):
            set_cell_text(cells[i], v, size=9)
    style_table(table, [2.2, 3.5, 0.8])
    page_break(doc)

    # Page 28
    heading(doc, "6.5 SECURITY TESTING", 2)
    para(doc, "Security testing checks session handling, role restrictions, password reset behavior, file upload naming, and direct URL access. The code uses session checks such as admin_required(), faculty_required(), and student_required() to protect role-specific pages. Uploaded filenames are sanitized through secure_filename().")
    bullets(doc, [
        "Verify that a student cannot access admin or faculty-only pages.",
        "Verify that faculty users can manage only their assigned classes/tests.",
        "Verify that logout clears session data and redirects to the login page.",
        "Verify that upload filenames are sanitized before storage.",
        "Verify that sensitive pages redirect unauthenticated requests to login.",
    ])
    para(doc, "A production version should add password hashing, CSRF protection, stronger secret-key management, audit logs, and HTTPS deployment.")
    page_break(doc)

    # Page 29
    heading(doc, "CHAPTER 7: CONCLUSION", 1)
    heading(doc, "7.1 FUTURE ENHANCEMENTS", 2)
    bullets(doc, [
        "Add password hashing and stronger authentication policies.",
        "Add REST APIs or mobile app integration for students and faculty.",
        "Add analytics dashboards with charts for attendance and test performance.",
        "Add automated email/SMS notification support.",
        "Add cloud deployment with PostgreSQL or MySQL for larger datasets.",
        "Add export options for reports in PDF/Excel format.",
        "Add role-based permissions at a finer level for department heads and class mentors.",
    ])
    heading(doc, "7.2 CONCLUSION", 2)
    para(doc, "SmartCampus successfully demonstrates an integrated academic management system for a college environment. It brings together administration, faculty work, student access, attendance, LMS resources, online tests, reports, events, and notifications within one Flask-based web application. The project solves practical problems of fragmented academic data and provides a strong base for future institutional features.")
    page_break(doc)

    # Page 30
    heading(doc, "CHAPTER 8: BIBLIOGRAPHY", 1)
    numbered(doc, [
        "Flask Documentation, Pallets Projects: https://flask.palletsprojects.com/",
        "Python Documentation: https://docs.python.org/",
        "SQLite Documentation: https://www.sqlite.org/docs.html",
        "Bootstrap Documentation: https://getbootstrap.com/docs/",
        "Jinja Documentation: https://jinja.palletsprojects.com/",
        "Werkzeug Documentation: https://werkzeug.palletsprojects.com/",
        "Project source files: app.py, templates directory, static directory, seed_sample_data.py, and database schema in database.db.",
    ])

    doc.save(OUT_DOCX)
    return OUT_DOCX


if __name__ == "__main__":
    path = build_doc()
    print(path.name)
