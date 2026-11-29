"""Generate synthetic resume PDFs + ground-truth labels for the parser tests.

    python tests/fixtures/make_fixtures.py          # (re)generate everything

Writes ``resumes/<id>.pdf`` and ``expected/<id>.json`` next to this file.
Everyone here is fictional: emails use @example.com, phones use 555 numbers
(plus one Ofcom drama-range UK number). Skills in the expected JSON use the
canonical gazetteer spellings even where the resume text uses an alias
(Postgres, k8s, Golang, Node, JS, ML).

``total_years`` = merged (overlap-free) months over the experience ranges,
both endpoint months inclusive, / 12, rounded to 1 decimal, with
"present" = 2026-11 (the eval runs with a fixed today of 2026-11-15).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
PDF_DIR = HERE / "resumes"
EXPECTED_DIR = HERE / "expected"

PRESENT = (2026, 11)
SECTION_ORDER = ("header", "summary", "experience", "education", "skills", "projects", "certifications", "other")

PAGE_W, PAGE_H = 612, 792  # US Letter

# ---------------------------------------------------------------- resume specs
#
# Content ops: ("name", text) big bold line, ("title", text) sub-title,
# ("line", text), ("h", heading), ("b", text) bullet using the resume's bullet
# symbol, ("gap", points). Two-column resumes have "banner", "sidebar", "main".

RESUMES: list[dict] = [
    {
        "id": "backend_senior",
        "layout": "single",
        "bullet": "•",
        "content": [
            ("name", "Daniel Okafor"),
            ("title", "Senior Backend Engineer"),
            ("line", "San Francisco, CA | daniel.okafor@example.com | +1 (415) 555-0142"),
            ("h", "Summary"),
            ("line", "Backend engineer with 9 years building payment and logistics platforms in Python and Golang."),
            ("line", "I design REST APIs, event pipelines and the Postgres schemas behind them."),
            ("h", "Professional Experience"),
            ("line", "Senior Backend Engineer, Northwind Payments"),
            ("line", "Jan 2020 – Present"),
            ("b", "Led the migration of the ledger service from a Django monolith to FastAPI microservices."),
            ("b", "Built a Kafka-based settlement pipeline processing 40M events per day."),
            ("b", "Cut p99 latency by 35% with Redis caching and Postgres query tuning."),
            ("line", "Backend Engineer, Bluefin Logistics"),
            ("line", "Jun 2017 – Dec 2019"),
            ("b", "Wrote Golang services for route planning, deployed on k8s in AWS."),
            ("b", "Introduced Terraform and a CI/CD pipeline in Git, cutting release time from days to hours."),
            ("h", "Education"),
            ("line", "B.S. Computer Science, University of Washington, 2017"),
            ("h", "Technical Skills"),
            ("line", "Languages: Python, Golang, SQL"),
            ("line", "Frameworks: Django, FastAPI"),
            ("line", "Data: Postgres, Redis, Kafka"),
            ("line", "Infrastructure: Docker, k8s, AWS, Terraform, Git, CI/CD"),
        ],
        "expected": {
            "name": "Daniel Okafor",
            "email": "daniel.okafor@example.com",
            "phone": "+1 (415) 555-0142",
            "location": "San Francisco, CA",
            "skills": ["Python", "Go", "SQL", "Django", "FastAPI", "PostgreSQL", "Redis", "Kafka", "Docker",
                       "Kubernetes", "AWS", "Terraform", "Git", "CI/CD", "REST APIs"],
            "experience": [
                {"title": "Senior Backend Engineer", "company": "Northwind Payments", "start": "2020-01", "end": None},
                {"title": "Backend Engineer", "company": "Bluefin Logistics", "start": "2017-06", "end": "2019-12"},
            ],
            "education": [{"degree": "B.S. Computer Science", "institution": "University of Washington", "year": "2017"}],
            "sections_present": ["header", "summary", "experience", "education", "skills"],
        },
    },
    {
        "id": "frontend_twocol",
        "layout": "twocol",
        "bullet": "▪",
        "banner": [
            ("name", "Priya Natarajan"),
            ("title", "Frontend Engineer · React, TypeScript and design systems"),
        ],
        "sidebar": [
            ("h", "CONTACT"),
            ("line", "priya.n@example.com"),
            ("line", "415.555.0199"),
            ("line", "Seattle, WA"),
            ("gap", 8),
            ("h", "SKILLS"),
            ("b", "React"),
            ("b", "Next.js"),
            ("b", "TypeScript"),
            ("b", "JS (ES2023)"),
            ("b", "HTML"),
            ("b", "CSS"),
            ("b", "Tailwind CSS"),
            ("b", "GraphQL"),
            ("b", "Figma"),
            ("b", "Git"),
        ],
        "main": [
            ("h", "PROFILE"),
            ("line", "Frontend engineer who turns Figma designs into fast, accessible React applications. "
                     "Eight years shipping customer-facing web apps for health and media products."),
            ("h", "EXPERIENCE"),
            ("line", "Frontend Engineer"),
            ("line", "Lumen Health · 2021 - Present"),
            ("b", "Rebuilt the patient portal in Next.js and TypeScript, lifting Lighthouse scores from 61 to 97."),
            ("b", "Created a Tailwind CSS design system used by 6 product teams."),
            ("line", "UI Developer"),
            ("line", "Cobalt Studio · 2018 - 2020"),
            ("b", "Built interactive marketing sites with HTML, CSS and vanilla JS."),
            ("b", "Integrated a GraphQL content API for 30+ client sites."),
            ("h", "EDUCATION"),
            ("line", "B.A. Interaction Design"),
            ("line", "University of Oregon, 2018"),
        ],
        "expected": {
            "name": "Priya Natarajan",
            "email": "priya.n@example.com",
            "phone": "415.555.0199",
            "location": "Seattle, WA",
            "skills": ["React", "Next.js", "TypeScript", "JavaScript", "HTML", "CSS", "Tailwind CSS", "GraphQL",
                       "Figma", "Git"],
            "experience": [
                {"title": "Frontend Engineer", "company": "Lumen Health", "start": "2021-01", "end": None},
                {"title": "UI Developer", "company": "Cobalt Studio", "start": "2018-01", "end": "2020-12"},
            ],
            "education": [{"degree": "B.A. Interaction Design", "institution": "University of Oregon", "year": "2018"}],
            "sections_present": ["header", "summary", "experience", "education", "skills"],
        },
    },
    {
        "id": "data_scientist_caps",
        "layout": "single",
        "bullet": "●",
        "content": [
            ("name", "Hannah Lindqvist"),
            ("line", "hannah.lindqvist@example.com"),
            ("line", "+44 20 7946 0958"),
            ("line", "London, UK"),
            ("h", "SUMMARY"),
            ("line", "Data scientist specialising in NLP and demand forecasting. Comfortable taking ML models "
                     "from notebook to production on AWS."),
            ("h", "EXPERIENCE"),
            ("line", "Senior Data Scientist | Quanta Retail | 07/2022 - Present"),
            ("b", "Built a PyTorch transformer for product-review NLP, raising tagging accuracy to 93%."),
            ("b", "Orchestrated nightly Spark feature pipelines with Airflow."),
            ("b", "Shared model monitoring dashboards with merchandising teams in Tableau."),
            ("line", "Data Scientist | Meridian Insurance | 04/2019 - 06/2022"),
            ("b", "Trained churn models with scikit-learn and Pandas; deep learning claims triage in TensorFlow."),
            ("b", "Wrote SQL feature stores serving 12 production models."),
            ("h", "EDUCATION"),
            ("line", "M.Sc. Statistics, University of Edinburgh, 2018"),
            ("h", "SKILLS"),
            ("line", "Python, SQL, Machine Learning, Deep Learning, NLP, PyTorch, TensorFlow, scikit-learn, Pandas, "
                     "Spark, Airflow, Tableau, AWS"),
            ("h", "CERTIFICATIONS"),
            ("line", "AWS Certified Machine Learning – Specialty (2023)"),
        ],
        "expected": {
            "name": "Hannah Lindqvist",
            "email": "hannah.lindqvist@example.com",
            "phone": "+44 20 7946 0958",
            "location": "London, UK",
            "skills": ["Python", "SQL", "Machine Learning", "Deep Learning", "NLP", "PyTorch", "TensorFlow",
                       "scikit-learn", "Pandas", "Spark", "Airflow", "Tableau", "AWS"],
            "experience": [
                {"title": "Senior Data Scientist", "company": "Quanta Retail", "start": "2022-07", "end": None},
                {"title": "Data Scientist", "company": "Meridian Insurance", "start": "2019-04", "end": "2022-06"},
            ],
            "education": [{"degree": "M.Sc. Statistics", "institution": "University of Edinburgh", "year": "2018"}],
            "sections_present": ["header", "summary", "experience", "education", "skills", "certifications"],
        },
    },
    {
        "id": "pm_colons",
        "layout": "single",
        "bullet": "-",
        "content": [
            ("name", "Olivia Bennett"),
            ("line", "Product Manager · Chicago, IL · olivia.bennett@example.com"),
            ("h", "Summary:"),
            ("line", "Product manager with 11 years in B2B SaaS. I run discovery with customers, write specs "
                     "and use SQL and Tableau to decide what ships next."),
            ("h", "Experience:"),
            ("line", "Senior Product Manager - Brightline Software"),
            ("line", "July 2019 to Present"),
            ("b", "Own product management for the billing suite ($40M ARR); grew net retention from 104% to 118%."),
            ("b", "Introduced Agile planning and Scrum rituals across 4 engineering squads."),
            ("b", "Ran data analysis on usage logs in SQL and Excel to prioritise the roadmap."),
            ("line", "Associate Product Manager - Harbor Media"),
            ("line", "September 2015 to May 2019"),
            ("b", "Launched the subscription paywall; partnered with design on Figma prototypes."),
            ("b", "Built weekly Tableau KPI reports for leadership."),
            ("h", "Education:"),
            ("line", "MBA, Northwestern University, 2015"),
            ("h", "Skills:"),
            ("line", "Product Management, Agile, Scrum, SQL, Tableau, Excel, Figma, Data Analysis"),
        ],
        "expected": {
            "name": "Olivia Bennett",
            "email": "olivia.bennett@example.com",
            "phone": None,
            "location": "Chicago, IL",
            "skills": ["Product Management", "Agile", "Scrum", "SQL", "Tableau", "Excel", "Figma", "Data Analysis"],
            "experience": [
                {"title": "Senior Product Manager", "company": "Brightline Software", "start": "2019-07", "end": None},
                {"title": "Associate Product Manager", "company": "Harbor Media", "start": "2015-09",
                 "end": "2019-05"},
            ],
            "education": [{"degree": "MBA", "institution": "Northwestern University", "year": "2015"}],
            "sections_present": ["header", "summary", "experience", "education", "skills"],
        },
    },
    {
        "id": "devops_overlap",
        "layout": "single",
        "bullet": "*",
        "content": [
            ("name", "Kwame Asante"),
            ("title", "DevOps / Site Reliability Engineer"),
            ("line", "Denver, CO"),
            ("line", "kwame.asante@example.com | 720-555-0123"),
            ("h", "Profile"),
            ("line", "DevOps engineer who automates everything: Terraform for infrastructure, Kubernetes for "
                     "workloads, CI/CD for every repo."),
            ("h", "Work Experience"),
            ("line", "DevOps Engineer, Ironclad Cloud"),
            ("line", "Mar 2021 – Present"),
            ("b", "Run 14 Kubernetes clusters on AWS and Azure with Terraform and GitOps."),
            ("b", "Built CI/CD templates in Git used by 120 services; containerised legacy apps with Docker."),
            ("line", "Site Reliability Engineer (Contract), Pinecrest Labs"),
            ("line", "Jan 2020 – Aug 2021"),
            ("b", "Part-time contract alongside the role above; wrote Python tooling for on-call automation."),
            ("line", "Systems Administrator, Valley Credit Union"),
            ("line", "2016 - 2019"),
            ("b", "Administered 200 Linux servers and migrated backups to the cloud."),
            ("h", "Skills"),
            ("line", "Docker, Kubernetes, Terraform, AWS, Azure, Linux, CI/CD, Git, Python"),
            ("h", "Licenses & Certifications"),
            ("line", "Certified Kubernetes Administrator (CKA), 2022"),
            ("line", "HashiCorp Terraform Associate, 2021"),
            ("h", "Education"),
            ("line", "B.S. Information Technology, Colorado State University, 2015"),
        ],
        "expected": {
            "name": "Kwame Asante",
            "email": "kwame.asante@example.com",
            "phone": "720-555-0123",
            "location": "Denver, CO",
            "skills": ["Docker", "Kubernetes", "Terraform", "AWS", "Azure", "Linux", "CI/CD", "Git", "Python"],
            "experience": [
                {"title": "DevOps Engineer", "company": "Ironclad Cloud", "start": "2021-03", "end": None},
                {"title": "Site Reliability Engineer (Contract)", "company": "Pinecrest Labs", "start": "2020-01",
                 "end": "2021-08"},
                {"title": "Systems Administrator", "company": "Valley Credit Union", "start": "2016-01",
                 "end": "2019-12"},
            ],
            "education": [{"degree": "B.S. Information Technology", "institution": "Colorado State University",
                           "year": "2015"}],
            "sections_present": ["header", "summary", "experience", "education", "skills", "certifications"],
        },
    },
    {
        "id": "career_changer",
        "layout": "single",
        "bullet": "•",
        "content": [
            ("name", "Maya Goldberg"),
            ("line", "Portland, OR · maya.goldberg@example.com · +1 (503) 555-0177"),
            ("h", "Objective"),
            ("line", "Former maths teacher moving into data analysis. Seven years turning messy school data into "
                     "decisions; now doing it full time with SQL, Python and Tableau."),
            ("h", "Experience"),
            ("line", "Data Analyst — Greenleaf Nonprofit Network — Jan 2025 – Present"),
            ("b", "Automated donor reporting in Python and Pandas, replacing 20 hours a month of Excel work."),
            ("b", "Built Tableau dashboards on top of SQL views for the board."),
            ("line", "Mathematics Teacher — Roosevelt High School — Summer 2017 - 2024"),
            ("b", "Taught algebra and statistics to 150 students a year; analysed assessment results in Excel."),
            ("h", "Projects"),
            ("b", "School Attendance Dashboard: Tableau + SQL view of 5 years of attendance data."),
            ("b", "Housing Price Model: Python, Pandas and scikit-learn regression on public data."),
            ("h", "Education"),
            ("line", "Data Analytics Certificate, Cascade Data Academy, 2024"),
            ("line", "B.A. Mathematics, Portland State University, 2017"),
            ("h", "Skills"),
            ("line", "Excel • SQL • Python • Pandas • Tableau • Data Analysis • scikit-learn"),
            ("h", "Interests"),
            ("line", "Rock climbing, chess, volunteering at the public library"),
        ],
        "expected": {
            "name": "Maya Goldberg",
            "email": "maya.goldberg@example.com",
            "phone": "+1 (503) 555-0177",
            "location": "Portland, OR",
            "skills": ["Excel", "SQL", "Python", "Pandas", "Tableau", "Data Analysis", "scikit-learn"],
            "experience": [
                {"title": "Data Analyst", "company": "Greenleaf Nonprofit Network", "start": "2025-01", "end": None},
                {"title": "Mathematics Teacher", "company": "Roosevelt High School", "start": "2017-06",
                 "end": "2024-12"},
            ],
            "education": [
                {"degree": "Data Analytics Certificate", "institution": "Cascade Data Academy", "year": "2024"},
                {"degree": "B.A. Mathematics", "institution": "Portland State University", "year": "2017"},
            ],
            "sections_present": ["header", "summary", "experience", "education", "skills", "projects", "other"],
        },
    },
    {
        "id": "backend_diacritics",
        "layout": "single",
        "bullet": "•",
        "content": [
            ("name", "Zoë Müller-García"),
            ("title", "Backend Java Developer"),
            ("line", "Austin, TX"),
            ("line", "zoe.mueller@example.com"),
            ("line", "+1 (512) 555-0187"),
            ("h", "About Me"),
            ("line", "Java developer focused on high-throughput Spring Boot services and event-driven systems."),
            ("h", "Work Experience"),
            ("line", "Senior Java Developer at Tidewater Systems (2022 - Present)"),
            ("b", "Designed REST APIs in Spring Boot backed by MySQL and MongoDB."),
            ("b", "Moved batch jobs to Kafka streams running in Docker on Kubernetes (Azure AKS)."),
            ("line", "Java Developer at Orchard Bank (2018 - 2021)"),
            ("b", "Maintained core banking services on Linux; wrote SQL migrations and Git hooks."),
            ("h", "Academic Background"),
            ("line", "B.Sc. Software Engineering, Technical University of Munich, 2017"),
            ("h", "Core Competencies"),
            ("line", "Java, Spring Boot, REST APIs, MySQL, MongoDB, SQL, Kafka, Docker, Kubernetes, Azure, Linux, Git"),
        ],
        "expected": {
            "name": "Zoë Müller-García",
            "email": "zoe.mueller@example.com",
            "phone": "+1 (512) 555-0187",
            "location": "Austin, TX",
            "skills": ["Java", "Spring Boot", "REST APIs", "MySQL", "MongoDB", "SQL", "Kafka", "Docker",
                       "Kubernetes", "Azure", "Linux", "Git"],
            "experience": [
                {"title": "Senior Java Developer", "company": "Tidewater Systems", "start": "2022-01", "end": None},
                {"title": "Java Developer", "company": "Orchard Bank", "start": "2018-01", "end": "2021-12"},
            ],
            "education": [{"degree": "B.Sc. Software Engineering", "institution": "Technical University of Munich",
                           "year": "2017"}],
            "sections_present": ["header", "summary", "experience", "education", "skills"],
        },
    },
    {
        "id": "fullstack_noskills",
        "layout": "single",
        "bullet": "•",
        "content": [
            ("name", "Samir Haddad"),
            ("line", "New York, NY | samir.haddad@example.com | (646) 555-0110"),
            ("h", "PROFESSIONAL SUMMARY"),
            ("line", "Full-stack engineer who likes owning a feature from database to button."),
            ("h", "Employment History"),
            ("line", "Full Stack Engineer, Parcelwise"),
            ("line", "Feb 2019 – Present"),
            ("b", "Built the merchant dashboard in React and Next.js with a Node GraphQL gateway."),
            ("b", "Modelled shipment data in MongoDB with Redis for rate limiting; deployed with Docker on AWS."),
            ("b", "Migrated 80k lines of JavaScript to TypeScript."),
            ("line", "Software Engineer, Fable & Finch"),
            ("line", "Aug 2016 – Jan 2019"),
            ("b", "Shipped e-commerce features in React on a Node.js REST APIs backend."),
            ("h", "Education"),
            ("line", "B.S. Computer Engineering, Rutgers University, 2016"),
        ],
        "expected": {
            "name": "Samir Haddad",
            "email": "samir.haddad@example.com",
            "phone": "(646) 555-0110",
            "location": "New York, NY",
            "skills": ["React", "Next.js", "Node.js", "GraphQL", "MongoDB", "Redis", "Docker", "AWS", "JavaScript",
                       "TypeScript", "REST APIs"],
            "experience": [
                {"title": "Full Stack Engineer", "company": "Parcelwise", "start": "2019-02", "end": None},
                {"title": "Software Engineer", "company": "Fable & Finch", "start": "2016-08", "end": "2019-01"},
            ],
            "education": [{"degree": "B.S. Computer Engineering", "institution": "Rutgers University", "year": "2016"}],
            "sections_present": ["header", "summary", "experience", "education"],
        },
    },
    {
        "id": "scanned_image",
        "layout": "image",
        "bullet": "•",
        "content": [
            ("name", "Lena Fischer"),
            ("line", "Boston, MA | lena.fischer@example.com | 617-555-0168"),
            ("h", "Experience"),
            ("line", "QA Engineer, Harborview Software, 2019 - Present"),
            ("b", "Automated regression suites in Python."),
            ("h", "Education"),
            ("line", "B.S. Computer Science, Boston University, 2019"),
        ],
        "expected": {
            "name": None,
            "email": None,
            "phone": None,
            "location": None,
            "skills": [],
            "experience": [],
            "education": [],
            "total_years": None,
            "sections_present": [],
        },
    },
]

RESUME_IDS: tuple[str, ...] = tuple(r["id"] for r in RESUMES)


# ---------------------------------------------------------------- total_years


def _ym(value: str | None) -> int:
    if value is None:
        y, m = PRESENT
    else:
        y, m = (int(p) for p in value.split("-"))
    return y * 12 + (m - 1)


def total_years(experience: list[dict]) -> float | None:
    """Merged, overlap-free months (endpoints inclusive) / 12, 1 decimal."""
    spans = sorted((_ym(e["start"]), _ym(e["end"])) for e in experience if e.get("start"))
    if not spans:
        return None
    merged: list[list[int]] = []
    for s, e in spans:
        if merged and s <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    months = sum(e - s + 1 for s, e in merged)
    return round(months / 12, 1)


# ---------------------------------------------------------------- rendering


class _Fonts:
    def __init__(self) -> None:
        self.regular = pymupdf.Font("helv")
        self.bold = pymupdf.Font("hebo")
        self.fallback = pymupdf.Font("cjk")  # Droid Sans Fallback: has ▪ ● etc.

    def pick(self, text: str, bold: bool) -> pymupdf.Font:
        font = self.bold if bold else self.regular
        if all(font.has_glyph(ord(c)) for c in text if not c.isspace()):
            return font
        return self.fallback


class _Column:
    """Lays out wrapped lines top-down inside [x0, x1]; appends (y, x, text, font, size) to ``out``."""

    def __init__(self, out: list, fonts: _Fonts, x0: float, x1: float, y: float, bullet: str):
        self.out, self.fonts, self.x0, self.x1, self.y, self.bullet = out, fonts, x0, x1, y, bullet

    def _wrap(self, text: str, font: pymupdf.Font, size: float, width: float) -> list[str]:
        lines, cur = [], ""
        for word in text.split(" "):
            trial = f"{cur} {word}" if cur else word
            if cur and font.text_length(trial, fontsize=size) > width:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        if cur:
            lines.append(cur)
        return lines

    def write(self, text: str, size: float = 10.0, bold: bool = False, indent: float = 0.0,
              first_prefix: str = "") -> None:
        font = self.fonts.pick(first_prefix + text, bold)
        width = self.x1 - self.x0 - indent
        for i, chunk in enumerate(self._wrap(text, font, size, width)):
            self.y += size * 1.35
            if i == 0 and first_prefix:
                self.out.append((self.y, self.x0 + max(indent - 10, 0), first_prefix, font, size))
            self.out.append((self.y, self.x0 + indent, chunk, font, size))
        self.y += 1.5

    def run(self, ops: list[tuple]) -> None:
        for op, *args in ops:
            if op == "name":
                self.write(args[0], size=22, bold=True)
                self.y += 2
            elif op == "title":
                self.write(args[0], size=12)
            elif op == "line":
                self.write(args[0])
            elif op == "h":
                self.y += 9
                self.write(args[0], size=12, bold=True)
                self.y += 2
            elif op == "b":
                self.write(args[0], indent=12, first_prefix=self.bullet)
            elif op == "gap":
                self.y += args[0]
            else:  # pragma: no cover
                raise ValueError(op)


def _render_page(page: pymupdf.Page, resume: dict, fonts: _Fonts) -> None:
    out: list[tuple] = []
    bullet = resume["bullet"]
    if resume["layout"] == "twocol":
        banner = _Column(out, fonts, 36, PAGE_W - 36, 30, bullet)
        banner.run(resume["banner"])
        top = banner.y + 18
        # separator rule under the banner and a gutter line between the columns
        page.draw_line((36, top - 8), (PAGE_W - 36, top - 8), color=(0.6, 0.6, 0.6), width=0.6)
        page.draw_line((200, top), (200, PAGE_H - 40), color=(0.8, 0.8, 0.8), width=0.6)
        _Column(out, fonts, 36, 188, top, bullet).run(resume["sidebar"])
        _Column(out, fonts, 214, PAGE_W - 36, top, bullet).run(resume["main"])
        # Emit text row by row across both columns (like many resume builders do), so the content
        # stream interleaves sidebar and main lines and a naive extractor mixes the columns.
        out.sort(key=lambda item: (round(item[0]), item[1]))
    else:
        _Column(out, fonts, 50, PAGE_W - 50, 36, bullet).run(resume["content"])
    tw = pymupdf.TextWriter(page.rect)
    for y, x, text, font, size in out:
        tw.append((x, y), text, font=font, fontsize=size)
    tw.write_text(page)


def build_pdf(resume: dict) -> bytes:
    fonts = _Fonts()
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    _render_page(page, resume, fonts)
    if resume["layout"] == "image":
        # Rasterise and re-insert as a picture: the result has no text layer.
        pix = page.get_pixmap(dpi=110)
        scan = pymupdf.open()
        scan.new_page(width=PAGE_W, height=PAGE_H).insert_image(pymupdf.Rect(0, 0, PAGE_W, PAGE_H), pixmap=pix)
        doc.close()
        doc = scan
    doc.set_metadata({"title": f"Synthetic resume {resume['id']}", "creator": "make_fixtures.py",
                      "producer": "PyMuPDF", "creationDate": "", "modDate": ""})
    doc.subset_fonts()
    data = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return data


def expected_for(resume: dict) -> dict:
    exp = {"id": resume["id"], "needs_ocr": resume["layout"] == "image", **resume["expected"]}
    if "total_years" not in exp:
        exp["total_years"] = total_years(exp["experience"])
    order = {k: i for i, k in enumerate(SECTION_ORDER)}
    exp["sections_present"] = sorted(exp["sections_present"], key=order.__getitem__)
    keys = ["id", "needs_ocr", "name", "email", "phone", "location", "skills", "experience", "education",
            "total_years", "sections_present"]
    return {k: exp[k] for k in keys}


def generate(out_dir: Path = HERE) -> list[str]:
    """Write every fixture PDF + expected JSON; returns the ids written."""
    pdf_dir, exp_dir = out_dir / "resumes", out_dir / "expected"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    exp_dir.mkdir(parents=True, exist_ok=True)
    for resume in RESUMES:
        (pdf_dir / f"{resume['id']}.pdf").write_bytes(build_pdf(resume))
        (exp_dir / f"{resume['id']}.json").write_text(
            json.dumps(expected_for(resume), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return list(RESUME_IDS)


def fixtures_missing(out_dir: Path = HERE) -> bool:
    return any(not (out_dir / "resumes" / f"{rid}.pdf").exists() or not (out_dir / "expected" / f"{rid}.json").exists()
               for rid in RESUME_IDS)


if __name__ == "__main__":
    ids = generate()
    print(f"wrote {len(ids)} resumes to {PDF_DIR} and labels to {EXPECTED_DIR}", file=sys.stderr)
