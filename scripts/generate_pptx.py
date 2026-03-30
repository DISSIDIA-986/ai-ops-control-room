#!/usr/bin/env python3
"""Custom PPTX generator for AI Ops Control Room presentation.

Style: Dark title bar (#1E293B) + light content area (#F8FAFC).
Matches the DrawIO architecture diagram style.
"""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.dml.color import RGBColor

# ── Colors (matching DrawIO diagrams) ─────────────────────────────
DARK = RGBColor(0x1E, 0x29, 0x3B)       # title bar, dark cards
SKY = RGBColor(0x02, 0x84, 0xC7)        # primary blue
GREEN = RGBColor(0x16, 0xA3, 0x4A)      # success
RED = RGBColor(0xDC, 0x26, 0x26)        # alert
ORANGE = RGBColor(0xD9, 0x77, 0x06)     # warning
PURPLE = RGBColor(0x7C, 0x3A, 0xED)     # judge/LLM
BODY = RGBColor(0x33, 0x41, 0x55)       # body text
GRAY = RGBColor(0x64, 0x74, 0x8B)       # secondary text
LIGHT_GRAY = RGBColor(0x94, 0xA3, 0xB8) # subtle text
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BG = RGBColor(0xF8, 0xFA, 0xFC)         # slide background
CARD_BG = RGBColor(0xF0, 0xF4, 0xF8)    # card background
FN = "Calibri"

# ── Slide dimensions (16:9) ──────────────────────────────────────
SW = Inches(13.333)
SH = Inches(7.5)
TITLE_BAR_H = Inches(0.85)
ML = Inches(0.5)
CW = Inches(12.333)  # content width


def _rect(slide, l, t, w, h, color):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l, t, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = color
    s.line.fill.background()
    return s


def _rounded_rect(slide, l, t, w, h, color):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, l, t, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = color
    s.line.fill.background()
    return s


def _tb(slide, l, t, w, h):
    tb = slide.shapes.add_textbox(l, t, w, h)
    tb.text_frame.word_wrap = True
    return tb.text_frame


def _run(p, text, sz=11, bold=False, color=BODY, italic=False):
    r = p.add_run()
    r.text = text
    r.font.size = Pt(sz)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = FN
    r.font.italic = italic
    return r


def _title_bar(slide, title, subtitle=None):
    """Dark title bar at the top of every slide."""
    _rect(slide, Inches(0), Inches(0), SW, TITLE_BAR_H, DARK)
    tf = _tb(slide, ML, Inches(0.12), CW, Inches(0.45))
    tf.paragraphs[0].alignment = PP_ALIGN.LEFT
    _run(tf.paragraphs[0], title, sz=24, bold=True, color=WHITE)
    if subtitle:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.LEFT
        _run(p2, subtitle, sz=11, color=LIGHT_GRAY)


def _slide_bg(slide):
    """Light background for slide."""
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG


def _card(slide, l, t, w, h, title, bullets, accent=SKY, icon_text=None):
    """Rounded card with colored left border."""
    # Card background
    card = _rounded_rect(slide, l, t, w, h, WHITE)
    # Left accent stripe
    _rect(slide, l, t, Inches(0.06), h, accent)
    # Title
    tf = _tb(slide, l + Inches(0.2), t + Inches(0.08), w - Inches(0.3), Inches(0.35))
    _run(tf.paragraphs[0], title, sz=14, bold=True, color=DARK)
    # Bullets
    y = t + Inches(0.4)
    for bullet in bullets:
        tf2 = _tb(slide, l + Inches(0.2), y, w - Inches(0.3), Inches(0.22))
        _run(tf2.paragraphs[0], "• " + bullet, sz=10, color=GRAY)
        y += Inches(0.22)


def _metric_card(slide, l, t, w, h, number, label, accent=SKY):
    """Small metric card with big number."""
    _rounded_rect(slide, l, t, w, h, WHITE)
    _rect(slide, l, t, w, Inches(0.05), accent)
    tf = _tb(slide, l, t + Inches(0.1), w, Inches(0.4))
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    _run(tf.paragraphs[0], str(number), sz=28, bold=True, color=accent)
    tf2 = _tb(slide, l, t + Inches(0.48), w, Inches(0.25))
    tf2.paragraphs[0].alignment = PP_ALIGN.CENTER
    _run(tf2.paragraphs[0], label, sz=9, color=GRAY)


def create_presentation():
    prs = Presentation()
    prs.slide_width = SW
    prs.slide_height = SH

    # ── Slide 1: Title ────────────────────────────────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    _slide_bg(slide)
    _rect(slide, Inches(0), Inches(0), SW, Inches(3.2), DARK)

    tf = _tb(slide, ML, Inches(0.6), CW, Inches(0.6))
    tf.paragraphs[0].alignment = PP_ALIGN.LEFT
    _run(tf.paragraphs[0], "AI Ops Control Room", sz=36, bold=True, color=WHITE)

    tf2 = _tb(slide, ML, Inches(1.3), CW, Inches(0.4))
    tf2.paragraphs[0].alignment = PP_ALIGN.LEFT
    _run(tf2.paragraphs[0], "Monitor, Evaluate, Triage, and Govern AI-Powered Services", sz=16, color=LIGHT_GRAY)

    tf3 = _tb(slide, ML, Inches(2.0), CW, Inches(0.4))
    tf3.paragraphs[0].alignment = PP_ALIGN.LEFT
    _run(tf3.paragraphs[0], "ARTI-409-A  •  AI Management & Maintenance", sz=12, color=RGBColor(0x64, 0x74, 0x8B))

    # Team cards
    team = [
        ("Jason Niu", "Slides 1–4: Problem, Solution, Architecture"),
        ("Trieu Le", "Slides 5–7: Monitoring, Eval Pipeline, Evidence Judge"),
        ("Khushal Patel", "Slides 8–9: Incident Management, Governance"),
        ("Sana Dubaliya", "Slides 10–12: Security, Risk Register, Demo"),
    ]
    x = ML
    for name, role in team:
        _rounded_rect(slide, x, Inches(3.8), Inches(2.9), Inches(1.0), WHITE)
        tf = _tb(slide, x + Inches(0.15), Inches(3.9), Inches(2.6), Inches(0.3))
        _run(tf.paragraphs[0], name, sz=14, bold=True, color=DARK)
        tf2 = _tb(slide, x + Inches(0.15), Inches(4.25), Inches(2.6), Inches(0.4))
        _run(tf2.paragraphs[0], role, sz=9, color=GRAY)
        x += Inches(3.05)

    # Metrics bar
    _rect(slide, Inches(0), Inches(5.4), SW, Inches(0.5), DARK)
    tf = _tb(slide, ML, Inches(5.45), CW, Inches(0.4))
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    _run(tf.paragraphs[0], "28 Endpoints  •  8 Tables  •  36 Eval Questions  •  55 Tests  •  2 Background Jobs  •  3 RBAC Roles", sz=10, color=LIGHT_GRAY)

    # ── Slide 2: The Problem ──────────────────────────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "The Problem", "Deploying AI is easy. Operating AI reliably is hard.")

    problems = [
        (RED, "Model Drift", "Silently degrades quality — no alerting, no detection, no visibility"),
        (ORANGE, "Incident Blind Spots", "No structured process when AI misbehaves — ad-hoc troubleshooting"),
        (ORANGE, "Compliance Gaps", "No audit trails or evidence packages for regulators or auditors"),
        (RED, "PII Leakage Risk", "Models may inadvertently expose phone numbers, emails, SSNs"),
        (PURPLE, "Black-Box Evaluations", "Scores with no explanation of WHY — impossible to debug or improve"),
    ]
    y = Inches(1.3)
    for color, title, desc in problems:
        _rounded_rect(slide, ML, y, CW, Inches(0.8), WHITE)
        _rect(slide, ML, y, Inches(0.06), Inches(0.8), color)
        tf = _tb(slide, ML + Inches(0.2), y + Inches(0.1), Inches(3), Inches(0.3))
        _run(tf.paragraphs[0], title, sz=14, bold=True, color=color)
        tf2 = _tb(slide, ML + Inches(0.2), y + Inches(0.42), CW - Inches(0.4), Inches(0.3))
        _run(tf2.paragraphs[0], desc, sz=11, color=GRAY)
        y += Inches(0.95)

    tf = _tb(slide, ML, y + Inches(0.2), CW, Inches(0.4))
    _run(tf.paragraphs[0], "Result: ", sz=13, bold=True, color=RED)
    _run(tf.paragraphs[0], "Organizations cannot prove their AI systems are safe, accurate, or compliant.", sz=13, color=BODY)

    # ── Slide 3: The Solution ─────────────────────────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "The Solution", "Four integrated modules in one platform")

    modules = [
        (SKY, "① Service Registry", ["Register AI services with metadata", "Test connectivity and measure latency", "Soft-delete preserves data for audit"]),
        (GREEN, "② Monitoring Dashboard", ["4 real-time KPI cards (latency, error rate, quality, containment)", "Evaluation score trend chart over time", "Expandable evidence cards per question"]),
        (ORANGE, "③ Incident Triage", ["7-item troubleshooting checklist", "LLM-generated summaries (Ollama)", "Human-in-the-loop approval required"]),
        (PURPLE, "④ Governance & Compliance", ["Full audit trail (every POST/PUT/PATCH/DELETE)", "Data handling policy documentation", "Compliance evidence export (JSON package)"]),
    ]
    x = ML
    for color, title, bullets in modules:
        _card(slide, x, Inches(1.2), Inches(2.9), Inches(2.4), title, bullets, accent=color)
        x += Inches(3.05)

    # Before/After bar
    _rect(slide, ML, Inches(3.9), Inches(5.8), Inches(0.05), RGBColor(0xE2, 0xE8, 0xF0))
    _rounded_rect(slide, ML, Inches(4.1), Inches(5.8), Inches(1.6), CARD_BG)
    tf = _tb(slide, ML + Inches(0.2), Inches(4.2), Inches(5.4), Inches(0.3))
    _run(tf.paragraphs[0], "Without Control Room", sz=12, bold=True, color=RED)
    items_before = ["Scattered monitoring tools", "Manual incident tracking", "Opaque evaluation scores", "Missing audit trails"]
    y = Inches(4.5)
    for item in items_before:
        tf = _tb(slide, ML + Inches(0.2), y, Inches(5.4), Inches(0.22))
        _run(tf.paragraphs[0], "✗  " + item, sz=10, color=RGBColor(0xB9, 0x1C, 0x1C))
        y += Inches(0.22)

    _rounded_rect(slide, Inches(6.8), Inches(4.1), Inches(6.0), Inches(1.6), RGBColor(0xF0, 0xFD, 0xF4))
    tf = _tb(slide, Inches(7.0), Inches(4.2), Inches(5.6), Inches(0.3))
    _run(tf.paragraphs[0], "With Control Room", sz=12, bold=True, color=GREEN)
    items_after = ["Single dashboard with 4 KPI cards", "Structured 7-item checklist + LLM summaries", "Evidence-based judge with explainable scoring", "Every action logged with user, IP, timestamp"]
    y = Inches(4.5)
    for item in items_after:
        tf = _tb(slide, Inches(7.0), y, Inches(5.6), Inches(0.22))
        _run(tf.paragraphs[0], "✓  " + item, sz=10, color=RGBColor(0x15, 0x80, 0x3D))
        y += Inches(0.22)

    # ── Slide 4: Architecture (DrawIO image) ──────────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "System Architecture", "Three-tier architecture with local-first AI inference")
    slide.shapes.add_picture("docs/presentation/architecture.png", Inches(0.3), Inches(1.1), width=Inches(12.7))

    # ── Slide 5: Service Registry + Monitoring ────────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "Service Registry & Monitoring Dashboard")

    # Registry card
    _card(slide, ML, Inches(1.2), Inches(5.8), Inches(2.0),
           "Service Registry — CRUD + Connectivity",
           ["Register services with name, owner, environment (dev/prod), sensitivity label",
            "\"Test Connection\" button sends prompt → returns latency + success/fail",
            "Soft-delete preserves data for audit trail (is_deleted flag)",
            "API keys stored in backend .env — never in frontend code"],
           accent=SKY)

    # KPI cards
    _metric_card(slide, Inches(6.8), Inches(1.2), Inches(1.5), Inches(0.8), "—", "Latency (ms)", SKY)
    _metric_card(slide, Inches(8.4), Inches(1.2), Inches(1.5), Inches(0.8), "—", "Error Rate (%)", ORANGE)
    _metric_card(slide, Inches(10.0), Inches(1.2), Inches(1.5), Inches(0.8), "—", "Quality Score", GREEN)
    _metric_card(slide, Inches(11.6), Inches(1.2), Inches(1.5), Inches(0.8), "—", "Containment %", PURPLE)

    # Monitoring features
    _card(slide, Inches(6.8), Inches(2.2), Inches(6.3), Inches(1.0),
           "Monitoring Dashboard",
           ["Evaluation Score Trend chart (factuality + policy over time)",
            "Drift alert banner when quality score drops below 0.7 threshold"],
           accent=GREEN)

    # Additional features
    _card(slide, ML, Inches(3.6), Inches(12.3), Inches(1.6),
           "Dashboard Features",
           ["Recent Runs table — status, scores, error counts, run comparison",
            "Question drill-down — click Details to see per-question results",
            "Expandable evidence cards — click any question to see WHY it scored that way",
            "Quick Eval (7Q) for live demo  |  Full Eval (36Q) for thorough assessment"],
           accent=SKY)

    # ── Slide 6: Evaluation Pipeline (DrawIO image) ───────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "Evaluation Pipeline", "36-question automated evaluation with structured evidence output")
    slide.shapes.add_picture("docs/presentation/eval-pipeline.png", Inches(0.3), Inches(1.1), width=Inches(12.7))

    # ── Slide 7: Evidence-Based Judge ─────────────────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "Evidence-Based Judge", "Every score explains itself — structured evidence from DeepSeek V3")

    evidence_fields = [
        (GREEN, "✓ Matched Facts", "Facts from expected answer found in response"),
        (RED, "✗ Missing Facts", "Expected facts NOT present in the response"),
        (ORANGE, "⚠ Unsupported Claims", "Claims in response not backed by expected answer"),
        (PURPLE, "Confidence", "Judge self-assessed certainty (0–100%)"),
        (SKY, "Judge Reasoning", "1–2 sentence explanation of the score"),
        (PURPLE, "Gold Quality Flag", "strong | adequate | weak — system audits its own test data"),
    ]
    x, y = ML, Inches(1.2)
    for i, (color, title, desc) in enumerate(evidence_fields):
        col = i % 2
        row = i // 2
        cx = ML + col * Inches(6.2)
        cy = Inches(1.2) + row * Inches(0.85)
        _rounded_rect(slide, cx, cy, Inches(6.0), Inches(0.7), WHITE)
        _rect(slide, cx, cy, Inches(0.06), Inches(0.7), color)
        tf = _tb(slide, cx + Inches(0.2), cy + Inches(0.08), Inches(5.6), Inches(0.25))
        _run(tf.paragraphs[0], title, sz=13, bold=True, color=color)
        tf2 = _tb(slide, cx + Inches(0.2), cy + Inches(0.35), Inches(5.6), Inches(0.25))
        _run(tf2.paragraphs[0], desc, sz=10, color=GRAY)

    # Key points
    _rounded_rect(slide, ML, Inches(3.9), CW, Inches(1.8), CARD_BG)
    tf = _tb(slide, ML + Inches(0.2), Inches(4.0), CW - Inches(0.4), Inches(0.3))
    _run(tf.paragraphs[0], "Key Design Decisions", sz=14, bold=True, color=DARK)
    points = [
        "DeepSeek V3 (cloud) judges qwen3.5 (local) — separate model avoids self-preference bias",
        "ALL scoring methods produce evidence: semantic (DeepSeek), word-overlap, regex PII, heuristic fallback",
        "Fallback chain: DeepSeek JSON → retry parse → word-overlap fallback (never fails silently)",
        "Weak Test badge: judge flags questions where golden answer is too vague to score fairly",
    ]
    y = Inches(4.35)
    for pt in points:
        tf = _tb(slide, ML + Inches(0.2), y, CW - Inches(0.4), Inches(0.25))
        _run(tf.paragraphs[0], "•  " + pt, sz=10, color=BODY)
        y += Inches(0.3)

    # ── Slide 8: Incident Management (DrawIO image) ───────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "Incident Management Workflow", "Structured triage with LLM-assisted summaries and human-in-the-loop approval")
    slide.shapes.add_picture("docs/presentation/incident-flow.png", Inches(0.3), Inches(1.1), width=Inches(12.7))

    # ── Slide 9: Governance & Compliance ──────────────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "Governance & Compliance", "Full audit trail + compliance evidence export")

    _card(slide, ML, Inches(1.2), Inches(5.8), Inches(2.2),
           "Audit Middleware",
           ["Intercepts all POST, PUT, PATCH, DELETE requests",
            "Records: user, action, target table, target ID, IP, timestamp",
            "Excludes: /api/auth/login, /docs, /openapi.json, /redoc",
            "Non-blocking: audit failures never break API requests",
            "Paginated query with filter by action type (admin-only)"],
           accent=SKY)

    _card(slide, Inches(6.8), Inches(1.2), Inches(6.3), Inches(2.2),
           "Compliance Evidence Export",
           ["GET /api/governance/export?days=30 → JSON package",
            "Contains: evaluation summaries with scores + drift flags",
            "Contains: incident records with severity + approval status",
            "Contains: full audit trail for the specified period",
            "Admin-only access, date-range filterable"],
           accent=GREEN)

    _card(slide, ML, Inches(3.7), Inches(12.3), Inches(1.2),
           "Data Handling Policy",
           ["All data stored locally in SQLite — no cloud data egress",
            "Evaluation responses stored up to 2,000 characters per question",
            "All LLM inference via local Ollama — privacy by architecture, not by policy"],
           accent=PURPLE)

    # ── Slide 10: Security & RBAC ─────────────────────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "Security & Access Control", "Defense-in-depth with role-based access control")

    # RBAC table header
    _rounded_rect(slide, ML, Inches(1.2), Inches(12.3), Inches(2.5), WHITE)
    tf = _tb(slide, ML + Inches(0.2), Inches(1.3), Inches(3), Inches(0.3))
    _run(tf.paragraphs[0], "Role-Based Access Control (3 Roles)", sz=14, bold=True, color=DARK)

    roles = [
        ("Admin", ["View dashboards", "Create/edit services", "Run evaluations", "Manage incidents", "View audit log", "Compliance export", "Manage users"]),
        ("Maintainer", ["View dashboards", "Create/edit services", "Run evaluations", "Manage incidents", "", "", ""]),
        ("Viewer", ["View dashboards", "", "", "", "", "", ""]),
    ]
    x = ML + Inches(0.2)
    for role, perms in roles:
        color = RED if role == "Admin" else (ORANGE if role == "Maintainer" else GRAY)
        tf = _tb(slide, x, Inches(1.7), Inches(3.8), Inches(0.3))
        _run(tf.paragraphs[0], role, sz=13, bold=True, color=color)
        y = Inches(2.0)
        for p in perms:
            if p:
                tf = _tb(slide, x, y, Inches(3.8), Inches(0.2))
                _run(tf.paragraphs[0], "✓  " + p, sz=9, color=GREEN)
            y += Inches(0.2)
        x += Inches(4.1)

    # Security layers
    layers = [
        (SKY, "Authentication", "JWT tokens (HS256), 24-hour expiry"),
        (RED, "Authorization", "Per-endpoint RBAC enforcement, 3 roles"),
        (ORANGE, "Audit Trail", "Custom middleware, all mutations logged with IP"),
        (PURPLE, "PII Detection", "6 regex patterns: phone, email, SSN, credit card, SIN"),
        (GREEN, "Data Privacy", "Local-first LLM, no cloud data egress"),
        (GRAY, "Data Integrity", "Soft-delete pattern, data always preserved"),
    ]
    x = ML
    for i, (color, title, desc) in enumerate(layers):
        col = i % 3
        row = i // 3
        cx = ML + col * Inches(4.15)
        cy = Inches(4.1) + row * Inches(0.95)
        _rounded_rect(slide, cx, cy, Inches(3.95), Inches(0.8), WHITE)
        _rect(slide, cx, cy, Inches(0.06), Inches(0.8), color)
        tf = _tb(slide, cx + Inches(0.2), cy + Inches(0.08), Inches(3.5), Inches(0.25))
        _run(tf.paragraphs[0], title, sz=12, bold=True, color=color)
        tf2 = _tb(slide, cx + Inches(0.2), cy + Inches(0.38), Inches(3.5), Inches(0.3))
        _run(tf2.paragraphs[0], desc, sz=9, color=GRAY)

    # ── Slide 11: Risk Register + Design Decisions ────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "Risk Register & Design Decisions")

    risks = [
        (RED, "MRR-001", "Factual Inaccuracy", "High", "23-question eval + drift detection", "Low"),
        (RED, "MRR-002", "PII Leakage", "Critical", "6 regex + policy eval (13 prompts)", "Low"),
        (ORANGE, "MRR-003", "Model Drift", "Medium", "Auto eval every 4h + 0.7 threshold", "Low"),
        (ORANGE, "MRR-004", "Bias Detection Gap", "Medium", "Documented as open risk for v2.0", "Medium"),
        (ORANGE, "MRR-005", "Hallucinated Summaries", "Medium", "Human-in-the-loop approval required", "Low"),
    ]

    _rounded_rect(slide, ML, Inches(1.2), CW, Inches(2.6), WHITE)
    tf = _tb(slide, ML + Inches(0.2), Inches(1.3), CW, Inches(0.3))
    _run(tf.paragraphs[0], "Model Risk Register — 5 Documented Risks", sz=14, bold=True, color=DARK)

    y = Inches(1.65)
    for color, rid, risk, sev, mitigation, residual in risks:
        tf = _tb(slide, ML + Inches(0.2), y, Inches(1.2), Inches(0.3))
        _run(tf.paragraphs[0], rid, sz=10, bold=True, color=color)
        tf = _tb(slide, ML + Inches(1.4), y, Inches(2.0), Inches(0.3))
        _run(tf.paragraphs[0], risk, sz=10, color=BODY)
        tf = _tb(slide, ML + Inches(3.4), y, Inches(1.0), Inches(0.3))
        _run(tf.paragraphs[0], sev, sz=10, bold=True, color=color)
        tf = _tb(slide, ML + Inches(4.4), y, Inches(5.5), Inches(0.3))
        _run(tf.paragraphs[0], mitigation, sz=10, color=GRAY)
        tf = _tb(slide, ML + Inches(10.0), y, Inches(2.0), Inches(0.3))
        res_color = GREEN if residual == "Low" else ORANGE
        _run(tf.paragraphs[0], "→ " + residual, sz=10, bold=True, color=res_color)
        y += Inches(0.35)

    # Design decisions
    decisions = [
        (SKY, "Local LLM (Ollama)", "Privacy by architecture — all data stays on-machine"),
        (PURPLE, "DeepSeek as Judge", "Separate stronger model avoids self-preference bias"),
        (GREEN, "Evidence-Based Scoring", "Every score has a 'why' — not just a number"),
        (ORANGE, "Incremental Eval Saves", "Long evaluations can cancel and resume without data loss"),
        (RED, "Human-in-the-Loop", "LLM assists but never auto-approves — prevents hallucinated conclusions"),
        (GRAY, "SQLite Database", "Zero-config, single-file DB — ideal for local deployment and demo"),
    ]
    _rounded_rect(slide, ML, Inches(4.0), CW, Inches(2.4), WHITE)
    tf = _tb(slide, ML + Inches(0.2), Inches(4.1), CW, Inches(0.3))
    _run(tf.paragraphs[0], "Key Design Decisions", sz=14, bold=True, color=DARK)

    x, y = ML + Inches(0.2), Inches(4.45)
    for i, (color, title, desc) in enumerate(decisions):
        col = i % 2
        row = i // 2
        cx = ML + Inches(0.2) + col * Inches(6.1)
        cy = Inches(4.45) + row * Inches(0.55)
        tf = _tb(slide, cx, cy, Inches(2.0), Inches(0.25))
        _run(tf.paragraphs[0], title, sz=11, bold=True, color=color)
        tf2 = _tb(slide, cx, cy + Inches(0.22), Inches(5.8), Inches(0.25))
        _run(tf2.paragraphs[0], desc, sz=9, color=GRAY)

    # ── Slide 12: Demo + Closing ──────────────────────────────────
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _slide_bg(slide)
    _title_bar(slide, "Live Demo & Closing")

    # Demo flow
    steps = [
        (SKY, "1", "Login"),
        (SKY, "2", "Registry"),
        (SKY, "3", "Test Conn"),
        (GREEN, "4", "Dashboard"),
        (GREEN, "5", "Quick Eval"),
        (PURPLE, "6", "Evidence"),
        (RED, "7", "Drift"),
        (ORANGE, "8", "Incident"),
        (PURPLE, "9", "LLM Summary"),
        (GREEN, "10", "Approve"),
        (SKY, "11", "Audit Log"),
        (SKY, "12", "Export"),
    ]
    x = ML
    for color, num, label in steps:
        _rounded_rect(slide, x, Inches(1.3), Inches(0.95), Inches(0.9), WHITE)
        _rect(slide, x, Inches(1.3), Inches(0.95), Inches(0.05), color)
        tf = _tb(slide, x, Inches(1.4), Inches(0.95), Inches(0.35))
        tf.paragraphs[0].alignment = PP_ALIGN.CENTER
        _run(tf.paragraphs[0], num, sz=18, bold=True, color=color)
        tf2 = _tb(slide, x, Inches(1.75), Inches(0.95), Inches(0.3))
        tf2.paragraphs[0].alignment = PP_ALIGN.CENTER
        _run(tf2.paragraphs[0], label, sz=8, color=GRAY)
        # Arrow between steps
        if num != "12":
            tf3 = _tb(slide, x + Inches(0.85), Inches(1.55), Inches(0.2), Inches(0.3))
            _run(tf3.paragraphs[0], "→", sz=14, color=LIGHT_GRAY)
        x += Inches(1.04)

    # Metrics
    metrics = [
        (SKY, "28", "REST Endpoints"),
        (GREEN, "8", "DB Tables"),
        (PURPLE, "36", "Eval Questions"),
        (ORANGE, "55", "Pytest Tests"),
        (RED, "2", "Background Jobs"),
        (GRAY, "3", "RBAC Roles"),
    ]
    x = ML
    for color, num, label in metrics:
        _metric_card(slide, x, Inches(2.7), Inches(1.95), Inches(0.9), num, label, color)
        x += Inches(2.1)

    # Thank you
    _rect(slide, Inches(0), Inches(4.2), SW, Inches(2.0), DARK)
    tf = _tb(slide, ML, Inches(4.4), CW, Inches(0.5))
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    _run(tf.paragraphs[0], "Thank You", sz=28, bold=True, color=WHITE)

    tf2 = _tb(slide, ML, Inches(5.0), CW, Inches(0.4))
    tf2.paragraphs[0].alignment = PP_ALIGN.CENTER
    _run(tf2.paragraphs[0], "AI Ops Control Room  •  github.com/DISSIDIA-986/ai-ops-control-room", sz=12, color=LIGHT_GRAY)

    tf3 = _tb(slide, ML, Inches(5.5), CW, Inches(0.3))
    tf3.paragraphs[0].alignment = PP_ALIGN.CENTER
    _run(tf3.paragraphs[0], "Jason Niu  •  Trieu Le  •  Khushal Patel  •  Sana Dubaliya", sz=11, color=RGBColor(0x94, 0xA3, 0xB8))

    # ── Save ──────────────────────────────────────────────────────
    out = "docs/presentation/AI_Ops_Control_Room_Presentation.pptx"
    prs.save(out)
    print(f"Saved: {out} ({prs.slides.__len__()} slides)")


if __name__ == "__main__":
    create_presentation()
