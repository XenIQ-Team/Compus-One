"""Coherent fictional showcase university dataset for CAMPUS ONE Demo Mode.

Institution: Northbridge Institute of Technology (DEMO)
All identities, student numbers, emails, and cases are strictly fictional.
"""

from __future__ import annotations

from typing import Any

DEMO_INSTITUTION_NAME = "Northbridge Institute of Technology (DEMO)"
DEMO_CONTACT_EMAIL = "registrar@northbridge-demo.edu"
DEMO_DATASET_VERSION = "1.0.0"

DEMO_SETTINGS: list[tuple[str, str, Any, str]] = [
    ("institution.name", "institutional", DEMO_INSTITUTION_NAME, "Demo showcase university display name."),
    ("institution.contact_email", "operational", DEMO_CONTACT_EMAIL, "Demo registrar contact address."),
    ("system.demo_mode", "operational", True, "Explicit marker identifying an isolated CAMPUS ONE demo database."),
    ("system.demo_dataset_version", "operational", DEMO_DATASET_VERSION, "Version of loaded demo showcase dataset."),
    ("auth.self_registration_enabled", "operational", True, "Allow student self-registration showcase during demos."),
]

FACULTIES: list[dict[str, str]] = [
    {"code": "FENG", "name": "Faculty of Engineering & Computing"},
    {"code": "FSCI", "name": "Faculty of Mathematical & Natural Sciences"},
    {"code": "FBUS", "name": "Faculty of Economics & Technology Management"},
]

DEPARTMENTS: list[dict[str, str]] = [
    {"code": "CS", "faculty_code": "FENG", "name": "Computer Science & Software Engineering"},
    {"code": "EE", "faculty_code": "FENG", "name": "Electrical & Embedded Systems Engineering"},
    {"code": "MATH", "faculty_code": "FSCI", "name": "Applied Mathematics & Data Science"},
    {"code": "BIO", "faculty_code": "FSCI", "name": "Computational Life Sciences"},
    {"code": "MGT", "faculty_code": "FBUS", "name": "Technology Management & Finance"},
]

PROGRAMS: list[dict[str, str]] = [
    {"code": "BS-CS", "department_code": "CS", "name": "B.Sc. in Computer Science", "degree_level": "Bachelor"},
    {"code": "MS-SE", "department_code": "CS", "name": "M.Sc. in Software Systems Engineering", "degree_level": "Master"},
    {"code": "BS-EE", "department_code": "EE", "name": "B.Sc. in Electrical & IoT Engineering", "degree_level": "Bachelor"},
    {"code": "BS-DS", "department_code": "MATH", "name": "B.Sc. in Applied Data Science", "degree_level": "Bachelor"},
    {"code": "BA-FIN", "department_code": "MGT", "name": "B.A. in Digital Finance & Operations", "degree_level": "Bachelor"},
]

TERMS: list[dict[str, Any]] = [
    {
        "code": "2025-2026-S2",
        "name": "Spring 2026 Semester",
        "start_date": "2026-02-02",
        "end_date": "2026-06-19",
        "is_active": False,
    },
    {
        "code": "2026-2027-S1",
        "name": "Fall 2026 Semester",
        "start_date": "2026-09-07",
        "end_date": "2027-01-22",
        "is_active": True,
    },
]

COURSES: list[dict[str, Any]] = [
    {
        "code": "CS-301",
        "department_code": "CS",
        "term_code": "2026-2027-S1",
        "title": "Distributed Systems & LAN Architecture",
        "credits": 4,
        "schedule": {"days": ["Mon", "Wed"], "time": "09:00-10:30", "room": "ENG-204", "type": "Lecture + Lab"},
    },
    {
        "code": "CS-210",
        "department_code": "CS",
        "term_code": "2026-2027-S1",
        "title": "Database Internals & Transaction Processing",
        "credits": 4,
        "schedule": {"days": ["Tue", "Thu"], "time": "10:45-12:15", "room": "ENG-112", "type": "Lecture"},
    },
    {
        "code": "CS-412",
        "department_code": "CS",
        "term_code": "2026-2027-S1",
        "title": "Applied Machine Learning on Edge CPUs",
        "credits": 3,
        "schedule": {"days": ["Wed", "Fri"], "time": "14:00-15:30", "room": "LAB-301", "type": "Seminar"},
    },
    {
        "code": "EE-205",
        "department_code": "EE",
        "term_code": "2026-2027-S1",
        "title": "Digital Logic & Embedded Microcontrollers",
        "credits": 4,
        "schedule": {"days": ["Mon", "Thu"], "time": "13:30-15:00", "room": "ELEC-108", "type": "Lecture + Lab"},
    },
    {
        "code": "EE-310",
        "department_code": "EE",
        "term_code": "2026-2027-S1",
        "title": "Campus Wireless & Industrial Telemetry",
        "credits": 3,
        "schedule": {"days": ["Tue"], "time": "15:30-17:30", "room": "ELEC-202", "type": "Lab"},
    },
    {
        "code": "MATH-204",
        "department_code": "MATH",
        "term_code": "2026-2027-S1",
        "title": "Linear Optimization & Statistical Inference",
        "credits": 3,
        "schedule": {"days": ["Mon", "Wed"], "time": "11:00-12:30", "room": "SCI-105", "type": "Lecture"},
    },
    {
        "code": "MGT-220",
        "department_code": "MGT",
        "term_code": "2026-2027-S1",
        "title": "Institutional Operations & Governance",
        "credits": 3,
        "schedule": {"days": ["Fri"], "time": "09:30-12:00", "room": "BUS-301", "type": "Workshop"},
    },
    {
        "code": "CS-190",
        "department_code": "CS",
        "term_code": "2025-2026-S2",
        "title": "Foundations of Operating Systems (Prior Term)",
        "credits": 4,
        "schedule": {"days": ["Tue", "Thu"], "time": "08:30-10:00", "room": "ENG-101", "type": "Completed"},
    },
]

DEMO_USERS: list[dict[str, Any]] = [
    {
        "institutional_id": "SUP-DEMO-01",
        "email": "superadmin@northbridge-demo.edu",
        "full_name": "Dr. Karim Mansouri",
        "role": "super_admin",
        "password": "DemoSuperUser!2026",
        "phone": "+1-555-0101",
        "admin_profile": {
            "staff_number": "STF-DEMO-001",
            "office_unit": "IT Architecture & Governance",
            "department_code": "CS",
        },
    },
    {
        "institutional_id": "ADM-DEMO-01",
        "email": "registrar@northbridge-demo.edu",
        "full_name": "Nadia Belkacem",
        "role": "admin",
        "password": "DemoRegistrar!2026",
        "phone": "+1-555-0102",
        "admin_profile": {
            "staff_number": "STF-DEMO-002",
            "office_unit": "Office of the Registrar",
            "department_code": None,
        },
    },
    {
        "institutional_id": "ADM-DEMO-02",
        "email": "academics@northbridge-demo.edu",
        "full_name": "Thomas Lindholm",
        "role": "admin",
        "password": "DemoAcademics!2026",
        "phone": "+1-555-0103",
        "admin_profile": {
            "staff_number": "STF-DEMO-003",
            "office_unit": "Student Affairs & Mobility",
            "department_code": "MGT",
        },
    },
    {
        "institutional_id": "TCH-DEMO-01",
        "email": "leila.haddad@northbridge-demo.edu",
        "full_name": "Prof. Leila Haddad",
        "role": "teacher",
        "password": "DemoTeacher!2026",
        "phone": "+1-555-0111",
        "teacher_profile": {
            "employee_number": "EMP-DEMO-101",
            "department_code": "CS",
            "academic_rank": "Professor",
            "office_location": "Engineering Wing B-304",
        },
    },
    {
        "institutional_id": "TCH-DEMO-02",
        "email": "marcus.chen@northbridge-demo.edu",
        "full_name": "Dr. Marcus Chen",
        "role": "teacher",
        "password": "DemoTeacher2!2026",
        "phone": "+1-555-0112",
        "teacher_profile": {
            "employee_number": "EMP-DEMO-102",
            "department_code": "CS",
            "academic_rank": "Associate Professor",
            "office_location": "Engineering Wing B-218",
        },
    },
    {
        "institutional_id": "TCH-DEMO-03",
        "email": "elena.kovacs@northbridge-demo.edu",
        "full_name": "Dr. Elena Kovacs",
        "role": "teacher",
        "password": "DemoTeacher3!2026",
        "phone": "+1-555-0113",
        "teacher_profile": {
            "employee_number": "EMP-DEMO-103",
            "department_code": "EE",
            "academic_rank": "Associate Professor",
            "office_location": "Electronics Building E-109",
        },
    },
    {
        "institutional_id": "TCH-DEMO-04",
        "email": "samuel.osei@northbridge-demo.edu",
        "full_name": "Dr. Samuel Osei",
        "role": "teacher",
        "password": "DemoTeacher4!2026",
        "phone": "+1-555-0114",
        "teacher_profile": {
            "employee_number": "EMP-DEMO-104",
            "department_code": "MATH",
            "academic_rank": "Senior Lecturer",
            "office_location": "Science Hall S-215",
        },
    },
    {
        "institutional_id": "STU-DEMO-01",
        "email": "amina.khelifi@northbridge-demo.edu",
        "full_name": "Amina Khelifi",
        "role": "student",
        "password": "DemoStudent!2026",
        "phone": "+1-555-0201",
        "student_profile": {
            "student_number": "NIT-2024-0101",
            "program_code": "BS-CS",
            "admission_year": 2024,
            "academic_standing": "honors",
            "advisor_inst_id": "TCH-DEMO-01",
        },
    },
    {
        "institutional_id": "STU-DEMO-02",
        "email": "youssef.amrani@northbridge-demo.edu",
        "full_name": "Youssef Amrani",
        "role": "student",
        "password": "DemoStudent2!2026",
        "phone": "+1-555-0202",
        "student_profile": {
            "student_number": "NIT-2024-0102",
            "program_code": "BS-CS",
            "admission_year": 2024,
            "academic_standing": "good",
            "advisor_inst_id": "TCH-DEMO-02",
        },
    },
    {
        "institutional_id": "STU-DEMO-03",
        "email": "clara.moreau@northbridge-demo.edu",
        "full_name": "Clara Moreau",
        "role": "student",
        "password": "DemoStudent3!2026",
        "phone": "+1-555-0203",
        "student_profile": {
            "student_number": "NIT-2025-0203",
            "program_code": "MS-SE",
            "admission_year": 2025,
            "academic_standing": "honors",
            "advisor_inst_id": "TCH-DEMO-01",
        },
    },
    {
        "institutional_id": "STU-DEMO-04",
        "email": "lucas.fernandez@northbridge-demo.edu",
        "full_name": "Lucas Fernandez",
        "role": "student",
        "password": "DemoStudent4!2026",
        "phone": "+1-555-0204",
        "student_profile": {
            "student_number": "NIT-2024-0304",
            "program_code": "BS-EE",
            "admission_year": 2024,
            "academic_standing": "good",
            "advisor_inst_id": "TCH-DEMO-03",
        },
    },
    {
        "institutional_id": "STU-DEMO-05",
        "email": "hana.takahashi@northbridge-demo.edu",
        "full_name": "Hana Takahashi",
        "role": "student",
        "password": "DemoStudent5!2026",
        "phone": "+1-555-0205",
        "student_profile": {
            "student_number": "NIT-2023-0305",
            "program_code": "BS-EE",
            "admission_year": 2023,
            "academic_standing": "honors",
            "advisor_inst_id": "TCH-DEMO-03",
        },
    },
    {
        "institutional_id": "STU-DEMO-06",
        "email": "omar.ziani@northbridge-demo.edu",
        "full_name": "Omar Ziani",
        "role": "student",
        "password": "DemoStudent6!2026",
        "phone": "+1-555-0206",
        "student_profile": {
            "student_number": "NIT-2025-0406",
            "program_code": "BS-DS",
            "admission_year": 2025,
            "academic_standing": "good",
            "advisor_inst_id": "TCH-DEMO-04",
        },
    },
    {
        "institutional_id": "STU-DEMO-07",
        "email": "sofia.rossi@northbridge-demo.edu",
        "full_name": "Sofia Rossi",
        "role": "student",
        "password": "DemoStudent7!2026",
        "phone": "+1-555-0207",
        "student_profile": {
            "student_number": "NIT-2026-0107",
            "program_code": "BS-CS",
            "admission_year": 2026,
            "academic_standing": "good",
            "advisor_inst_id": "TCH-DEMO-02",
        },
    },
    {
        "institutional_id": "STU-DEMO-08",
        "email": "daniel.mensah@northbridge-demo.edu",
        "full_name": "Daniel Mensah",
        "role": "student",
        "password": "DemoStudent8!2026",
        "phone": "+1-555-0208",
        "student_profile": {
            "student_number": "NIT-2024-0508",
            "program_code": "BA-FIN",
            "admission_year": 2024,
            "academic_standing": "probation",
            "advisor_inst_id": "TCH-DEMO-04",
        },
    },
    {
        "institutional_id": "STU-DEMO-09",
        "email": "nour.elhouda@northbridge-demo.edu",
        "full_name": "Nour El-Houda Mansour",
        "role": "student",
        "password": "DemoStudent9!2026",
        "phone": "+1-555-0209",
        "student_profile": {
            "student_number": "NIT-2025-0409",
            "program_code": "BS-DS",
            "admission_year": 2025,
            "academic_standing": "honors",
            "advisor_inst_id": "TCH-DEMO-04",
        },
    },
    {
        "institutional_id": "STU-DEMO-10",
        "email": "maya.patel@northbridge-demo.edu",
        "full_name": "Maya Patel",
        "role": "student",
        "password": "DemoStudent10!2026",
        "phone": "+1-555-0210",
        "student_profile": {
            "student_number": "NIT-2026-0210",
            "program_code": "MS-SE",
            "admission_year": 2026,
            "academic_standing": "good",
            "advisor_inst_id": "TCH-DEMO-01",
        },
    },
]

TEACHER_ASSIGNMENTS: list[tuple[str, str, str]] = [
    ("TCH-DEMO-01", "CS-301", "lead"),
    ("TCH-DEMO-01", "CS-412", "lead"),
    ("TCH-DEMO-01", "CS-190", "lead"),
    ("TCH-DEMO-02", "CS-210", "lead"),
    ("TCH-DEMO-02", "CS-301", "assistant"),
    ("TCH-DEMO-03", "EE-205", "lead"),
    ("TCH-DEMO-03", "EE-310", "lead"),
    ("TCH-DEMO-04", "MATH-204", "lead"),
    ("TCH-DEMO-04", "MGT-220", "lead"),
]

ENROLLMENTS: list[tuple[str, str, str]] = [
    ("STU-DEMO-01", "CS-301", "enrolled"),
    ("STU-DEMO-01", "CS-210", "enrolled"),
    ("STU-DEMO-01", "CS-412", "enrolled"),
    ("STU-DEMO-01", "MATH-204", "enrolled"),
    ("STU-DEMO-01", "CS-190", "completed"),
    ("STU-DEMO-02", "CS-301", "enrolled"),
    ("STU-DEMO-02", "CS-210", "enrolled"),
    ("STU-DEMO-02", "MATH-204", "enrolled"),
    ("STU-DEMO-03", "CS-301", "enrolled"),
    ("STU-DEMO-03", "CS-412", "enrolled"),
    ("STU-DEMO-03", "MGT-220", "enrolled"),
    ("STU-DEMO-04", "EE-205", "enrolled"),
    ("STU-DEMO-04", "EE-310", "enrolled"),
    ("STU-DEMO-04", "MATH-204", "enrolled"),
    ("STU-DEMO-05", "EE-205", "enrolled"),
    ("STU-DEMO-05", "EE-310", "enrolled"),
    ("STU-DEMO-05", "CS-301", "enrolled"),
    ("STU-DEMO-06", "MATH-204", "enrolled"),
    ("STU-DEMO-06", "CS-412", "enrolled"),
    ("STU-DEMO-06", "CS-210", "enrolled"),
    ("STU-DEMO-07", "CS-210", "enrolled"),
    ("STU-DEMO-07", "EE-205", "enrolled"),
    ("STU-DEMO-08", "MGT-220", "enrolled"),
    ("STU-DEMO-08", "MATH-204", "enrolled"),
    ("STU-DEMO-09", "MATH-204", "enrolled"),
    ("STU-DEMO-09", "CS-412", "enrolled"),
    ("STU-DEMO-10", "CS-301", "enrolled"),
    ("STU-DEMO-10", "CS-412", "enrolled"),
]

DOCUMENT_TEMPLATES: list[dict[str, Any]] = [
    {
        "slug": "demo-enrollment-certificate",
        "title": "OFFICIAL CERTIFICATE OF ENROLLMENT",
        "form_schema": {
            "fields": ["purpose", "academic_year"],
            "requires_attachment": False,
        },
        "pdf_layout_config": {
            "document_heading": "OFFICIAL CERTIFICATE OF ENROLLMENT",
            "header_subtitle": "Northbridge Institute of Technology — Office of the University Registrar",
            "opening_statement": (
                "This certifies that {student_name} (ID: {student_institutional_id}, Student No: {student_number}), "
                "admitted in {admission_year} to {program_name} ({department_name}), is actively enrolled in good "
                "academic standing for the requested period."
            ),
            "closing_statement": "Issued solely upon student request for '{purpose}' ({academic_year}).",
            "signatory_title": "University Registrar",
            "seal_label": "NORTHBRIDGE REGISTRAR SEAL",
            "include_courses_table": True,
        },
    },
    {
        "slug": "demo-attendance-attestation",
        "title": "COURSE ATTENDANCE & LAB ATTESTATION",
        "form_schema": {
            "fields": ["purpose", "course_section"],
            "requires_attachment": False,
        },
        "pdf_layout_config": {
            "document_heading": "COURSE ATTENDANCE ATTESTATION",
            "header_subtitle": "Academic Affairs & Faculty Verification Office",
            "opening_statement": (
                "Faculty records confirm regular attendance and laboratory participation for {student_name} "
                "({student_institutional_id}) under {program_name}."
            ),
            "closing_statement": "Reference purpose: {purpose}.",
            "signatory_title": "Dean of Academic Records",
            "seal_label": "FACULTY VERIFIED",
            "include_courses_table": True,
        },
    },
    {
        "slug": "demo-official-transcript",
        "title": "INTERIM ACADEMIC RECORD EXTRACT",
        "form_schema": {
            "fields": ["purpose", "destination_institution"],
            "requires_attachment": True,
        },
        "pdf_layout_config": {
            "document_heading": "INTERIM ACADEMIC RECORD EXTRACT",
            "header_subtitle": "Northbridge Institute of Technology — Examinations & Transcripts Unit",
            "opening_statement": (
                "Authorized interim extract of registered coursework and academic standing ({academic_standing}) "
                "for {student_name} ({student_institutional_id}), {program_name}."
            ),
            "closing_statement": "Prepared for recipient: {destination_institution}. Purpose: {purpose}.",
            "signatory_title": "Director of Academic Records",
            "seal_label": "OFFICIAL TRANSCRIPT SEAL",
            "include_courses_table": True,
        },
    },
    {
        "slug": "demo-internship-endorsement",
        "title": "INDUSTRIAL INTERNSHIP ENDORSEMENT LETTER",
        "form_schema": {
            "fields": ["purpose", "host_organization", "start_date"],
            "requires_attachment": True,
        },
        "pdf_layout_config": {
            "document_heading": "INTERNSHIP ENDORSEMENT LETTER",
            "header_subtitle": "Faculty Advisory & Cooperative Training Office",
            "opening_statement": (
                "Northbridge Institute of Technology endorses {student_name} ({student_institutional_id}), "
                "{program_name}, to complete supervised industrial training starting {start_date} at {host_organization}."
            ),
            "closing_statement": "Endorsed by faculty advisor and Registrar ({purpose}).",
            "signatory_title": "Dean of Engineering & Co-op Programs",
            "seal_label": "INTERNSHIP ENDORSEMENT",
            "include_courses_table": True,
        },
    },
    {
        "slug": "demo-scholarship-standing",
        "title": "SCHOLARSHIP & GOOD STANDING ATTESTATION",
        "form_schema": {
            "fields": ["purpose", "scholarship_body"],
            "requires_attachment": False,
        },
        "pdf_layout_config": {
            "document_heading": "SCHOLARSHIP GOOD STANDING ATTESTATION",
            "header_subtitle": "Student Financial Aid & Fellowships Office",
            "opening_statement": (
                "This document confirms that {student_name} ({student_institutional_id}) maintains "
                "academic standing '{academic_standing}' in {program_name}."
            ),
            "closing_statement": "Issued for submission to {scholarship_body} ({purpose}).",
            "signatory_title": "Financial Aid & Registrar Officer",
            "seal_label": "FELLOWSHIP VERIFICATION",
            "include_courses_table": False,
        },
    },
]

ADMINISTRATIVE_SERVICES: list[dict[str, Any]] = [
    {
        "code": "CERT-ENROLL",
        "title": "Enrollment Verification Certificate",
        "category": "enrollment",
        "description": "Official bilingual-ready proof of active university registration for visas, housing, or grants.",
        "template_slug": "demo-enrollment-certificate",
        "requires_teacher_endorsement": False,
        "sla_hours": 24,
    },
    {
        "code": "ATT-CLASS",
        "title": "Course Attendance Attestation",
        "category": "enrollment",
        "description": "Course-linked verification of lab and lecture attendance requiring instructor endorsement.",
        "template_slug": "demo-attendance-attestation",
        "requires_teacher_endorsement": True,
        "sla_hours": 48,
    },
    {
        "code": "REC-TRANSCRIPT",
        "title": "Interim Academic Transcript Extract",
        "category": "academic_records",
        "description": "Stamped academic record listing current enrollments and standing for exchange applications.",
        "template_slug": "demo-official-transcript",
        "requires_teacher_endorsement": False,
        "sla_hours": 48,
    },
    {
        "code": "REC-STANDING",
        "title": "Academic Standing Verification",
        "category": "academic_records",
        "description": "Verification of current GPA tier and good academic standing for departmental progression.",
        "template_slug": "demo-scholarship-standing",
        "requires_teacher_endorsement": False,
        "sla_hours": 48,
    },
    {
        "code": "INT-ENDORSE",
        "title": "Industrial Internship Endorsement",
        "category": "internship",
        "description": "Supervisor-endorsed placement letter required before starting external technical internships.",
        "template_slug": "demo-internship-endorsement",
        "requires_teacher_endorsement": True,
        "sla_hours": 72,
    },
    {
        "code": "FIN-SCHOLAR",
        "title": "Scholarship Renewal Attestation",
        "category": "financial_aid",
        "description": "Registrar attestation confirming full-time course load for merit scholarship disbursement.",
        "template_slug": "demo-scholarship-standing",
        "requires_teacher_endorsement": False,
        "sla_hours": 36,
    },
]

# 14 requests across all 8 statuses and >=3 samples per category for clean local AI Stratified K-Fold CV
DEMO_REQUESTS: list[dict[str, Any]] = [
    {
        "reference_code": "REQ-DEMO-2026-001",
        "service_code": "CERT-ENROLL",
        "student_inst_id": "STU-DEMO-01",
        "course_code": "CS-301",
        "teacher_inst_id": None,
        "admin_inst_id": "ADM-DEMO-01",
        "status": "issued",
        "priority": "high",
        "payload": {
            "purpose": "National Housing Stipend Renewal",
            "academic_year": "2026-2027",
            "reason": "Annual university residence eligibility proof.",
        },
        "days_ago_submitted": 12,
        "official_verification_code": "VER-DEMO-0001",
        "attachment": {
            "filename": "housing_renewal_notice.pdf",
            "title": "Housing Stipend Eligibility Form",
            "text": "Student Amina Khelifi requires active 2026-2027 enrollment proof for campus housing subsidy.",
        },
        "history": [
            ("submitted", "STU-DEMO-01", "Submitted enrollment certificate request for student housing.", 12),
            ("in_review", "ADM-DEMO-01", "Assigned to Registrar intake desk.", 11),
            ("approved", "ADM-DEMO-01", "Active Fall 2026 CS enrollment verified.", 10),
            ("issued", "ADM-DEMO-01", "Official QR-stamped enrollment PDF issued (VER-DEMO-0001).", 10),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-002",
        "service_code": "CERT-ENROLL",
        "student_inst_id": "STU-DEMO-02",
        "course_code": "CS-210",
        "teacher_inst_id": None,
        "admin_inst_id": "ADM-DEMO-01",
        "status": "completed",
        "priority": "normal",
        "payload": {
            "purpose": "Transit Pass Validation",
            "academic_year": "2026-2027",
            "reason": "Student metropolitan transit card renewal.",
        },
        "days_ago_submitted": 15,
        "official_verification_code": "VER-DEMO-0002",
        "attachment": None,
        "history": [
            ("submitted", "STU-DEMO-02", "Submitted request for student transit card validation.", 15),
            ("approved", "ADM-DEMO-01", "Verified Fall 2026 registration.", 14),
            ("issued", "ADM-DEMO-01", "Issued official certificate (VER-DEMO-0002).", 14),
            ("completed", "ADM-DEMO-01", "Confirmed downloaded and verified by student.", 13),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-003",
        "service_code": "ATT-CLASS",
        "student_inst_id": "STU-DEMO-04",
        "course_code": "EE-205",
        "teacher_inst_id": "TCH-DEMO-03",
        "admin_inst_id": "ADM-DEMO-01",
        "status": "issued",
        "priority": "normal",
        "payload": {
            "purpose": "Engineering Hardware Lab Clearance",
            "course_section": "EE-205-A",
            "reason": "Required lab attendance confirmation for robotics workshop access.",
        },
        "days_ago_submitted": 9,
        "official_verification_code": "VER-DEMO-0003",
        "attachment": None,
        "history": [
            ("submitted", "STU-DEMO-04", "Requested EE-205 laboratory attendance attestation.", 9),
            ("in_review", "TCH-DEMO-03", "Faculty endorsed 100% lab attendance in EE-205.", 8),
            ("approved", "ADM-DEMO-01", "Approved following Dr. Kovacs endorsement.", 7),
            ("issued", "ADM-DEMO-01", "Generated attendance attestation PDF (VER-DEMO-0003).", 7),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-004",
        "service_code": "CERT-ENROLL",
        "student_inst_id": "STU-DEMO-06",
        "course_code": "MATH-204",
        "teacher_inst_id": None,
        "admin_inst_id": "ADM-DEMO-02",
        "status": "issued",
        "priority": "urgent",
        "payload": {
            "purpose": "Embassy Visa Extension Appointment",
            "academic_year": "2026-2027",
            "reason": "Urgent student visa interview next Tuesday requiring official enrollment proof.",
        },
        "days_ago_submitted": 8,
        "official_verification_code": "VER-DEMO-0004",
        "attachment": {
            "filename": "visa_appointment_slip.pdf",
            "title": "Consulate Appointment Confirmation",
            "text": "Embassy interview scheduled for Omar Ziani (NIT-2025-0406); urgent enrollment confirmation needed.",
        },
        "history": [
            ("submitted", "STU-DEMO-06", "Submitted urgent visa enrollment verification request.", 8),
            ("in_review", "ADM-DEMO-02", "Prioritized for consulate deadline.", 7),
            ("approved", "ADM-DEMO-02", "Approved enrollment proof.", 7),
            ("issued", "ADM-DEMO-02", "Issued official visa-grade PDF (VER-DEMO-0004).", 6),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-005",
        "service_code": "ATT-CLASS",
        "student_inst_id": "STU-DEMO-01",
        "course_code": "CS-301",
        "teacher_inst_id": "TCH-DEMO-01",
        "admin_inst_id": None,
        "status": "submitted",
        "priority": "normal",
        "payload": {
            "purpose": "Hackathon Travel Grant Proof",
            "course_section": "CS-301-L1",
            "reason": "Proof of distributed systems course attendance for national student hackathon.",
        },
        "days_ago_submitted": 2,
        "official_verification_code": None,
        "attachment": None,
        "history": [
            ("submitted", "STU-DEMO-01", "Submitted CS-301 attendance attestation for teacher review.", 2),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-006",
        "service_code": "REC-TRANSCRIPT",
        "student_inst_id": "STU-DEMO-01",
        "course_code": "CS-210",
        "teacher_inst_id": None,
        "admin_inst_id": "ADM-DEMO-01",
        "status": "action_required",
        "priority": "high",
        "payload": {
            "purpose": "ERASMUS Semester Exchange",
            "destination_institution": "TU Delft Exchange Office",
            "reason": "Exchange dossier interim transcript extract.",
        },
        "days_ago_submitted": 6,
        "official_verification_code": None,
        "attachment": {
            "filename": "exchange_nomination_draft.pdf",
            "title": "Exchange Office Checklist",
            "text": "Draft exchange nomination sheet missing coordinator signature page.",
        },
        "history": [
            ("submitted", "STU-DEMO-01", "Requested interim transcript for TU Delft exchange.", 6),
            ("in_review", "ADM-DEMO-01", "Started transcript audit.", 5),
            ("action_required", "ADM-DEMO-01", "Please upload the signed International Office nomination acknowledgment.", 4),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-007",
        "service_code": "REC-TRANSCRIPT",
        "student_inst_id": "STU-DEMO-03",
        "course_code": "CS-412",
        "teacher_inst_id": None,
        "admin_inst_id": "ADM-DEMO-01",
        "status": "approved",
        "priority": "normal",
        "payload": {
            "purpose": "Doctoral Fellowship Pre-Application",
            "destination_institution": "ETH Research Mobility",
            "reason": "Interim graduate transcript requested for fellowship dossier.",
        },
        "days_ago_submitted": 5,
        "official_verification_code": None,
        "attachment": {
            "filename": "fellowship_checklist.pdf",
            "title": "Graduate Fellowship Checklist",
            "text": "Clara Moreau MS-SE transcript attachment supporting doctoral mobility application.",
        },
        "history": [
            ("submitted", "STU-DEMO-03", "Submitted interim M.Sc. transcript request.", 5),
            ("in_review", "ADM-DEMO-01", "Verified honors standing and CS-412 coursework.", 4),
            ("approved", "ADM-DEMO-01", "Approved and queued for official PDF generation.", 3),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-008",
        "service_code": "REC-STANDING",
        "student_inst_id": "STU-DEMO-07",
        "course_code": "CS-210",
        "teacher_inst_id": None,
        "admin_inst_id": "ADM-DEMO-02",
        "status": "in_review",
        "priority": "normal",
        "payload": {
            "purpose": "Academic Honors Verification",
            "scholarship_body": "Northbridge Dean's List",
            "reason": "Standing confirmation for freshman merit cohort.",
        },
        "days_ago_submitted": 3,
        "official_verification_code": None,
        "attachment": None,
        "history": [
            ("submitted", "STU-DEMO-07", "Submitted academic standing verification.", 3),
            ("in_review", "ADM-DEMO-02", "Checking Fall 2026 registration credits.", 2),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-009",
        "service_code": "INT-ENDORSE",
        "student_inst_id": "STU-DEMO-02",
        "course_code": "CS-301",
        "teacher_inst_id": "TCH-DEMO-01",
        "admin_inst_id": None,
        "status": "submitted",
        "priority": "high",
        "payload": {
            "purpose": "Winter Engineering Co-op Placement",
            "host_organization": "Aether Grid Systems Ltd.",
            "start_date": "2027-02-01",
            "reason": "Industry systems engineering internship endorsement.",
        },
        "days_ago_submitted": 2,
        "official_verification_code": None,
        "attachment": {
            "filename": "coop_offer_aether.pdf",
            "title": "Co-op Placement Summary",
            "text": "Offer of 16-week Systems Engineering Internship for Youssef Amrani at Aether Grid Systems.",
        },
        "history": [
            ("submitted", "STU-DEMO-02", "Submitted internship endorsement awaiting Prof. Haddad sign-off.", 2),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-010",
        "service_code": "INT-ENDORSE",
        "student_inst_id": "STU-DEMO-05",
        "course_code": "EE-310",
        "teacher_inst_id": "TCH-DEMO-03",
        "admin_inst_id": "ADM-DEMO-02",
        "status": "in_review",
        "priority": "normal",
        "payload": {
            "purpose": "Embedded Firmware Co-op",
            "host_organization": "Nordic Telemetry Corp",
            "start_date": "2027-01-25",
            "reason": "Faculty-endorsed internship agreement.",
        },
        "days_ago_submitted": 4,
        "official_verification_code": None,
        "attachment": None,
        "history": [
            ("submitted", "STU-DEMO-05", "Submitted embedded firmware internship endorsement.", 4),
            ("in_review", "TCH-DEMO-03", "Faculty advisor confirmed course alignment with EE-310.", 3),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-011",
        "service_code": "INT-ENDORSE",
        "student_inst_id": "STU-DEMO-10",
        "course_code": "CS-412",
        "teacher_inst_id": "TCH-DEMO-01",
        "admin_inst_id": "ADM-DEMO-02",
        "status": "action_required",
        "priority": "normal",
        "payload": {
            "purpose": "Applied AI Research Practicum",
            "host_organization": "Cortex Civic Lab",
            "start_date": "2027-02-10",
            "reason": "Faculty endorsement for M.Sc. industry practicum.",
        },
        "days_ago_submitted": 7,
        "official_verification_code": None,
        "attachment": None,
        "history": [
            ("submitted", "STU-DEMO-10", "Submitted practicum endorsement request.", 7),
            ("action_required", "TCH-DEMO-01", "Please attach signed host supervisor contact letter before endorsement.", 5),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-012",
        "service_code": "FIN-SCHOLAR",
        "student_inst_id": "STU-DEMO-09",
        "course_code": "MATH-204",
        "teacher_inst_id": None,
        "admin_inst_id": None,
        "status": "submitted",
        "priority": "urgent",
        "payload": {
            "purpose": "STEM Merit Scholarship Disbursement",
            "scholarship_body": "National STEM Foundation",
            "reason": "Scholarship renewal deadline approaching next week.",
        },
        "days_ago_submitted": 1,
        "official_verification_code": None,
        "attachment": None,
        "history": [
            ("submitted", "STU-DEMO-09", "Submitted urgent scholarship renewal attestation.", 1),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-013",
        "service_code": "FIN-SCHOLAR",
        "student_inst_id": "STU-DEMO-08",
        "course_code": "MGT-220",
        "teacher_inst_id": None,
        "admin_inst_id": "ADM-DEMO-01",
        "status": "rejected",
        "priority": "normal",
        "payload": {
            "purpose": "Honors Bursary Attestation",
            "scholarship_body": "Dean Excellence Fund",
            "reason": "Bursary renewal attestation.",
        },
        "days_ago_submitted": 11,
        "official_verification_code": None,
        "attachment": None,
        "history": [
            ("submitted", "STU-DEMO-08", "Submitted honors bursary verification request.", 11),
            ("in_review", "ADM-DEMO-01", "Reviewed student academic standing.", 10),
            (
                "rejected",
                "ADM-DEMO-01",
                "Student is on academic probation and ineligible for Dean Excellence honors attestation.",
                9,
            ),
        ],
    },
    {
        "reference_code": "REQ-DEMO-2026-014",
        "service_code": "FIN-SCHOLAR",
        "student_inst_id": "STU-DEMO-03",
        "course_code": "CS-412",
        "teacher_inst_id": None,
        "admin_inst_id": None,
        "status": "cancelled",
        "priority": "low",
        "payload": {
            "purpose": "Duplicate Grant Form",
            "scholarship_body": "Regional Mobility Stipend",
            "reason": "Submitted before external grant confirmed schedule.",
        },
        "days_ago_submitted": 9,
        "official_verification_code": None,
        "attachment": None,
        "history": [
            ("submitted", "STU-DEMO-03", "Submitted mobility stipend attestation.", 9),
            ("cancelled", "STU-DEMO-03", "Cancelled by student: grant cycle deferred to Spring 2027.", 8),
        ],
    },
]

DEMO_ANNOUNCEMENTS: list[dict[str, Any]] = [
    {
        "author_inst_id": "ADM-DEMO-01",
        "scope_type": "campus",
        "scope_target": None,
        "title": "Fall 2026 Official Document & QR Verification Desk Open",
        "body": (
            "All official enrollment certificates, interim transcripts, and internship letters generated in CAMPUS ONE "
            "carry a verifiable QR code under /api/v1/documents/verify."
        ),
        "is_pinned": True,
        "days_ago": 10,
    },
    {
        "author_inst_id": "SUP-DEMO-01",
        "scope_type": "campus",
        "scope_target": None,
        "title": "Campus LAN HTTPS & Local AI Advisory Notice",
        "body": (
            "This campus network operates strictly offline over local institutional infrastructure. "
            "Advisory triage suggestions never auto-approve administrative requests."
        ),
        "is_pinned": False,
        "days_ago": 7,
    },
    {
        "author_inst_id": "ADM-DEMO-02",
        "scope_type": "role",
        "scope_target": "student",
        "title": "Winter 2027 Co-op Internship Endorsement Deadlines",
        "body": (
            "Students seeking external technical internships starting January-February 2027 should attach a host "
            "placement summary and select their faculty advisor."
        ),
        "is_pinned": True,
        "days_ago": 5,
    },
    {
        "author_inst_id": "ADM-DEMO-01",
        "scope_type": "role",
        "scope_target": "teacher",
        "title": "Faculty Endorsement Queue SLA Reminder",
        "body": (
            "Please review course-linked Attendance and Internship Endorsement requests assigned to your "
            "sections within 48 hours."
        ),
        "is_pinned": False,
        "days_ago": 4,
    },
    {
        "author_inst_id": "TCH-DEMO-01",
        "scope_type": "course",
        "scope_target": "CS-301",
        "title": "CS-301 Lab Session & Distributed Consensus Milestone",
        "body": (
            "Wednesday's lab in ENG-204 covers local LAN discovery and idempotent retry testing. "
            "Bring your course attendance slips if applying for hackathon travel grants."
        ),
        "is_pinned": True,
        "days_ago": 2,
    },
    {
        "author_inst_id": "TCH-DEMO-03",
        "scope_type": "course",
        "scope_target": "EE-205",
        "title": "EE-205 Microcontroller Bench Checkouts Next Week",
        "body": (
            "Bench kits are available in ELEC-108 during lab hours. Attendance attestations for "
            "robotics workshop clearance have been processed."
        ),
        "is_pinned": False,
        "days_ago": 3,
    },
]

DEMO_MESSAGE_THREADS: list[dict[str, Any]] = [
    {
        "key": "demo-thread-amina-registrar",
        "request_ref": "REQ-DEMO-2026-006",
        "messages": [
            (
                "STU-DEMO-01",
                "ADM-DEMO-01",
                "Hello Registrar Belkacem, I uploaded the draft TU Delft checklist for REQ-DEMO-2026-006.",
                5,
                True,
            ),
            (
                "ADM-DEMO-01",
                "STU-DEMO-01",
                "Thanks Amina! Please upload the coordinator-signed nomination sheet so we can generate your extract.",
                4,
                False,
            ),
        ],
    },
    {
        "key": "demo-thread-amina-prof-haddad",
        "request_ref": "REQ-DEMO-2026-005",
        "messages": [
            (
                "STU-DEMO-01",
                "TCH-DEMO-01",
                "Prof. Haddad, I submitted CS-301 attendance request REQ-DEMO-2026-005 for the hackathon grant.",
                2,
                True,
            ),
            (
                "TCH-DEMO-01",
                "STU-DEMO-01",
                "Received Amina — I will endorse your CS-301 attendance after today's lab session.",
                1,
                False,
            ),
        ],
    },
    {
        "key": "demo-thread-youssef-prof-haddad",
        "request_ref": "REQ-DEMO-2026-009",
        "messages": [
            (
                "STU-DEMO-02",
                "TCH-DEMO-01",
                "Good morning Professor, I attached my Aether Grid Systems co-op summary for endorsement.",
                2,
                False,
            ),
        ],
    },
    {
        "key": "demo-thread-faculty-admin",
        "request_ref": None,
        "messages": [
            (
                "TCH-DEMO-03",
                "ADM-DEMO-02",
                "Thomas, Lucas Fernandez's EE-205 lab attendance is confirmed; you can close his lab clearance.",
                6,
                True,
            ),
            (
                "ADM-DEMO-02",
                "TCH-DEMO-03",
                "Great, noted and updated in the Fall 2026 clearance tracker.",
                5,
                True,
            ),
        ],
    },
]

DEMO_POLICY_DOCUMENTS: list[dict[str, str]] = [
    {
        "title": "Enrollment Verification & Visa Issuance Policy",
        "category": "enrollment",
        "content_text": (
            "Active full-time students may request official enrollment certificates for housing, transit, "
            "or consulate visa renewals within 24h SLA."
        ),
    },
    {
        "title": "Course Attendance & Laboratory Attestation Procedure",
        "category": "enrollment",
        "content_text": (
            "Attendance attestations require course selection and instructor endorsement confirming "
            "minimum 80% lab and lecture participation."
        ),
    },
    {
        "title": "Interim Academic Transcript & Exchange Policy",
        "category": "academic_records",
        "content_text": (
            "Exchange applicants submitting interim transcript requests must attach an exchange checklist "
            "or nomination sheet before final stamping."
        ),
    },
    {
        "title": "Industrial Co-op Internship Endorsement Guidelines",
        "category": "internship",
        "content_text": (
            "Technical internship placements require a host organization offer summary and endorsement "
            "by a departmental faculty advisor."
        ),
    },
    {
        "title": "Scholarship Good Standing Eligibility Rules",
        "category": "financial_aid",
        "content_text": (
            "Merit scholarship and Dean Excellence honors attestations require active registration and "
            "good or honors academic standing (probation ineligible)."
        ),
    },
    {
        "title": "Offline QR Code & Document Integrity Verification",
        "category": "verification",
        "content_text": (
            "Every issued PDF carries a SHA-256 hash in the vault and a VER-* QR verification code "
            "checked publicly without exposing student PII."
        ),
    },
]
