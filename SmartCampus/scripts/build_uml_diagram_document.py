from pathlib import Path
from datetime import datetime

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

import build_college_project_report as report


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "generated_report"
OUT_DOCX = OUT_DIR / "SmartCampus_StarUML_Diagrams_Document.docx"


def add_caption(doc, text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(10)
    run.italic = True


def add_diagram(doc, title, image_path, caption, explanation, page_break=True):
    report.h(doc, title, 1)
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.add_run().add_picture(str(image_path), width=Inches(6.7))
    add_caption(doc, caption)
    report.p(doc, explanation)
    if page_break:
        doc.add_page_break()


def build():
    OUT_DIR.mkdir(exist_ok=True)
    report.ASSET_DIR.mkdir(exist_ok=True)
    schema, _counts = report.get_schema()
    assets = {
        "System Architecture Diagram": report.save_architecture(),
        "Data Flow Diagram": report.save_dfd(),
        "Use Case Diagram": report.save_use_case(),
        "ER Diagram": report.save_er(schema),
        "Database Design Diagram": report.save_database_design_diagram(),
        "Class Diagram": report.save_class_diagram(),
        "Sequence Diagram": report.save_sequence_diagram(),
        "Workflow Diagram": report.save_workflow(),
        "Module Diagram": report.save_module(),
    }
    report.create_staruml_project(schema)

    doc = Document()
    report.setup_document(doc)
    report.p(doc, "SMARTCAMPUS UML AND DATABASE DIAGRAMS", WD_ALIGN_PARAGRAPH.CENTER, True, 18)
    report.p(doc, "StarUML-style editable diagram reference document", WD_ALIGN_PARAGRAPH.CENTER, True, 14)
    report.p(doc, "Prepared from the actual SmartCampus Flask, SQLite, Jinja, HTML, CSS, and JavaScript codebase.", WD_ALIGN_PARAGRAPH.CENTER)
    report.p(doc, f"Generated on {datetime.now().strftime('%d-%m-%Y')}", WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_page_break()

    add_diagram(
        doc,
        "SYSTEM ARCHITECTURE DIAGRAM",
        assets["System Architecture Diagram"],
        "Figure 1: System Architecture Diagram",
        "This diagram shows the three-layer architecture of SmartCampus. Admin, faculty, and student users access browser pages rendered through Jinja templates. Flask routes process authentication, academic workflows, attendance, LMS resources, tests, placements, wellness, and voice assistant requests. SQLite stores persistent records, while static storage keeps uploaded files and branding assets.",
    )
    add_diagram(
        doc,
        "DATA FLOW DIAGRAM",
        assets["Data Flow Diagram"],
        "Figure 2: Data Flow Diagram",
        "The data flow diagram explains how credentials, academic records, attendance entries, LMS resources, test submissions, doubt messages, placement applications, and voice commands move through SmartCampus. Each process validates input through Flask and stores or retrieves structured records from SQLite.",
    )
    add_diagram(
        doc,
        "USE CASE DIAGRAM",
        assets["Use Case Diagram"],
        "Figure 3: Use Case Diagram",
        "The use case diagram identifies the main actors and their responsibilities. Admin users manage institutional records, faculty users handle teaching and assessment workflows, and students access learning resources, tests, attendance, progress, doubts, placements, and the voice assistant.",
    )
    add_diagram(
        doc,
        "ER DIAGRAM",
        assets["ER Diagram"],
        "Figure 4: ER Diagram",
        "The ER diagram represents the major relationships between SmartCampus entities such as students, classes, faculty, timetable, attendance, tests, questions, answers, doubts, job vacancies, applications, wellness records, and assistant history.",
    )
    add_diagram(
        doc,
        "DATABASE DESIGN DIAGRAM",
        assets["Database Design Diagram"],
        "Figure 5: Database Design Diagram",
        "The database design diagram gives a schema-focused view of the project tables and important columns. It is based on the actual SQLite database used by the application and supports academic, LMS, testing, attendance, placement, doubt, complaint, and AI assistant modules.",
    )
    add_diagram(
        doc,
        "CLASS DIAGRAM",
        assets["Class Diagram"],
        "Figure 6: Class Diagram",
        "The class diagram summarizes the logical controller and service structure of the Flask implementation. Role controllers handle admin, faculty, and student requests, while services represent reusable attendance, assessment, placement, wellness, voice assistant, and database operations.",
    )
    add_diagram(
        doc,
        "SEQUENCE DIAGRAM",
        assets["Sequence Diagram"],
        "Figure 7: Sequence Diagram",
        "The sequence diagram describes a student assessment workflow. The student sends a request through the browser, Flask validates the session and test window, SQLite returns questions, answers are stored, scores are calculated, and the dashboard/report pages show updated progress.",
    )
    add_diagram(
        doc,
        "WORKFLOW DIAGRAM",
        assets["Workflow Diagram"],
        "Figure 8: Workflow Diagram",
        "The workflow diagram shows the overall movement from login to role dashboard, module selection, form submission, validation, database storage, and updated output pages.",
    )
    add_diagram(
        doc,
        "MODULE DIAGRAM",
        assets["Module Diagram"],
        "Figure 9: Module Diagram",
        "The module diagram groups the implemented system into authentication, admin management, faculty workspace, student portal, LMS/tests, reports, placement, attendance, doubts, wellness, and AI voice assistant features.",
        page_break=False,
    )
    if doc.paragraphs and not doc.paragraphs[-1].text:
        pass
    doc.core_properties.title = "SmartCampus StarUML Diagrams"
    doc.core_properties.author = report.STUDENT_NAME
    doc.save(OUT_DOCX)
    return OUT_DOCX


if __name__ == "__main__":
    print(build().name)
