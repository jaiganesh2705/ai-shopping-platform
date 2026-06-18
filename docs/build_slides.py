"""Generate an editable PPTX matching Franklin's slide style.

Run:    python docs/build_slides.py
Output: docs/frontend-backend-slides.pptx
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from lxml import etree

# ---------- Colors ----------
BLUE      = RGBColor(0x1F, 0x9F, 0xD6)
GREEN     = RGBColor(0x41, 0xAD, 0x49)
ORANGE    = RGBColor(0xF4, 0x7B, 0x20)
PURPLE    = RGBColor(0x8A, 0x4F, 0x9E)
NAVY      = RGBColor(0x14, 0x3D, 0x6B)
DARK_TEXT = RGBColor(0x1F, 0x1F, 0x1F)
GRAY_TEXT = RGBColor(0x6B, 0x6B, 0x6B)
LIGHT_BG  = RGBColor(0xF5, 0xF8, 0xFB)
BEIGE     = RGBColor(0xF7, 0xC8, 0x73)
WHITE     = RGBColor(0xFF, 0xFF, 0xFF)

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


def add_rect(slide, x, y, w, h, color):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def add_text(slide, x, y, w, h, text, *, size=14, bold=False, color=DARK_TEXT,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font="Segoe UI"):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Emu(0)
    tf.margin_top = tf.margin_bottom = Emu(0)
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    return tb


def add_top_stripe(slide):
    h = Inches(0.1)
    w = SLIDE_W / 4
    x = 0
    for c in (BLUE, GREEN, ORANGE, PURPLE):
        add_rect(slide, x, 0, w, h, c)
        x += w


def add_circle(slide, x, y, d, color, alpha_pct=10):
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, x, y, d, d)
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    shp.line.fill.background()
    # add transparency
    sppr = shp.fill._xPr
    solid = sppr.find(qn('a:solidFill'))
    if solid is not None:
        srgb = solid.find(qn('a:srgbClr'))
        if srgb is not None:
            a = etree.SubElement(srgb, qn('a:alpha'))
            a.set('val', str(int(alpha_pct * 1000)))
    return shp


def add_title_block(slide, title, subtitle):
    add_rect(slide, Inches(0.6), Inches(0.55), Inches(0.08), Inches(0.7), ORANGE)
    add_text(slide, Inches(0.85), Inches(0.45), Inches(12), Inches(0.9),
             title, size=32, bold=True, color=NAVY)
    add_text(slide, Inches(0.85), Inches(1.15), Inches(12), Inches(0.4),
             subtitle, size=14, color=GRAY_TEXT)


def add_section_title(slide, x, y, text):
    add_text(slide, x, y, Inches(5), Inches(0.4), text, size=18, bold=True, color=NAVY)
    add_rect(slide, x, y + Inches(0.4), Inches(1.6), Emu(28575), BLUE)


def add_bullet(slide, x, y, bar_color, heading, body):
    add_rect(slide, x, y, Inches(0.08), Inches(0.7), bar_color)
    add_text(slide, x + Inches(0.2), y, Inches(5.5), Inches(0.3),
             heading.upper(), size=11, bold=True, color=NAVY)
    add_text(slide, x + Inches(0.2), y + Inches(0.28), Inches(5.5), Inches(0.5),
             body, size=12, color=DARK_TEXT)


def add_chevron(slide, x, y, w, h, color, big, small):
    shp = slide.shapes.add_shape(MSO_SHAPE.CHEVRON, x, y, w, h)
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    shp.line.fill.background()
    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Emu(36000)
    tf.margin_top = tf.margin_bottom = Emu(18000)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = big
    r.font.bold = True; r.font.size = Pt(12); r.font.color.rgb = WHITE; r.font.name = "Segoe UI"
    p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run(); r2.text = small
    r2.font.size = Pt(9); r2.font.color.rgb = WHITE; r2.font.name = "Segoe UI"


def add_tick_item(slide, x, y, color, text):
    add_rect(slide, x, y + Inches(0.07), Inches(0.13), Inches(0.13), color)
    add_text(slide, x + Inches(0.25), y, Inches(5.7), Inches(0.45),
             text, size=12, color=DARK_TEXT)


def add_design_intent(slide, text):
    add_rect(slide, Inches(0.6), Inches(6.35), Inches(12.1), Emu(50800), BEIGE)
    tb = slide.shapes.add_textbox(Inches(0.6), Inches(6.45), Inches(12.1), Inches(0.5))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = Emu(0)
    p = tf.paragraphs[0]
    r1 = p.add_run(); r1.text = "Design intent: "
    r1.font.bold = True; r1.font.size = Pt(12); r1.font.color.rgb = NAVY; r1.font.name = "Segoe UI"
    r2 = p.add_run(); r2.text = text
    r2.font.size = Pt(12); r2.font.color.rgb = DARK_TEXT; r2.font.name = "Segoe UI"


def add_footer(slide, left, center):
    add_text(slide, Inches(0.6), Inches(7.1), Inches(4), Inches(0.3),
             left, size=10, color=GRAY_TEXT)
    add_text(slide, Inches(6.0), Inches(7.1), Inches(1.3), Inches(0.3),
             center, size=10, color=GRAY_TEXT, align=PP_ALIGN.CENTER)
    add_text(slide, Inches(11.5), Inches(7.1), Inches(1.3), Inches(0.3),
             "Infosys", size=11, bold=True, color=NAVY, align=PP_ALIGN.RIGHT)


def build_slide(prs, *, title, subtitle, left_section, bullets,
                right_section, chevrons, ticks_section, ticks,
                intent, footer_left, footer_center):
    blank = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank)
    add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, LIGHT_BG)
    add_top_stripe(slide)
    add_circle(slide, Inches(-0.5), Inches(1.3), Inches(1.6), BLUE, alpha_pct=10)
    add_circle(slide, Inches(11.2), Inches(1.3), Inches(1.8), PURPLE, alpha_pct=10)
    add_circle(slide, Inches(10.0), Inches(5.5), Inches(1.0), ORANGE, alpha_pct=15)

    add_title_block(slide, title, subtitle)

    # LEFT
    lx = Inches(0.6)
    add_section_title(slide, lx, Inches(1.75), left_section)
    by = Inches(2.35)
    for color, heading, body in bullets:
        add_bullet(slide, lx, by, color, heading, body)
        by += Inches(0.85)

    # RIGHT
    rx = Inches(7.0)
    add_section_title(slide, rx, Inches(1.75), right_section)
    cx = rx; cy = Inches(2.4)
    cw, ch = Inches(1.7), Inches(0.95)
    for color, big, small in chevrons:
        add_chevron(slide, cx, cy, cw, ch, color, big, small)
        cx += cw - Inches(0.20)

    add_section_title(slide, rx, Inches(3.7), ticks_section)
    ty = Inches(4.25)
    for color, text in ticks:
        add_tick_item(slide, rx, ty, color, text)
        ty += Inches(0.45)

    add_design_intent(slide, intent)
    add_footer(slide, footer_left, footer_center)


def main():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    build_slide(
        prs,
        title="Using React on Nginx for the Frontend",
        subtitle="Single Page Application foundation and containerized delivery for the POC",
        left_section="Frontend type",
        bullets=[
            (ORANGE, "Framework",  "React 18 with TypeScript"),
            (GREEN,  "Build tool", "Vite — fast bundling and tree-shaken production assets"),
            (ORANGE, "Runtime",    "Nginx Alpine container — static asset server with reverse-proxy capability"),
            (PURPLE, "POC usage",  "User-facing storefront UI: registration, login, browsing and checkout flows"),
        ],
        right_section="Architecture overview",
        chevrons=[
            (BLUE,   "Browser",      "End user device"),
            (ORANGE, "Nginx Pod",    "Static React build"),
            (GREEN,  "user-service", "FastAPI backend"),
        ],
        ticks_section="Delivery and controls",
        ticks=[
            (BLUE,   "Multi-stage Docker build: Node compiles, Nginx serves"),
            (GREEN,  "Image stored in JFrog Artifactory and pulled by GKE"),
            (ORANGE, "ClusterIP Service exposes the UI inside the GKE cluster"),
            (PURPLE, "Proxies /api/* calls to the user-service over cluster DNS"),
        ],
        intent="a lightweight, container-native SPA that builds in seconds, deploys as a tiny Nginx image, and stays decoupled from the backend through a single API contract.",
        footer_left="Frontend POC",
        footer_center="2",
    )

    build_slide(
        prs,
        title="Using FastAPI for the Backend",
        subtitle="Python microservice foundation and managed runtime for the POC",
        left_section="Backend type",
        bullets=[
            (ORANGE, "Service",    "user-service (Python FastAPI)"),
            (GREEN,  "Framework",  "FastAPI + SQLAlchemy ORM, served by Uvicorn ASGI worker"),
            (ORANGE, "Deployment", "Containerized on GKE Autopilot — no node infrastructure to manage"),
            (PURPLE, "POC usage",  "Authentication, user registration, and JWT-protected REST APIs"),
        ],
        right_section="Architecture overview",
        chevrons=[
            (BLUE,   "Frontend",    "React SPA"),
            (ORANGE, "FastAPI Pod", "user-service"),
            (GREEN,  "Cloud SQL",   "PostgreSQL 17"),
        ],
        ticks_section="Connectivity and controls",
        ticks=[
            (BLUE,   "Stateless container — horizontally scalable by GKE Autopilot"),
            (GREEN,  "Secrets injected via Kubernetes Secret (user-service-db-secret)"),
            (ORANGE, "Private DB access through Private Service Connect (no public IP)"),
            (PURPLE, "JWT-based auth and password hashing with bcrypt"),
        ],
        intent="a small, fast Python service that exposes a clean REST API, holds no state, and connects privately to managed PostgreSQL through the POC service layer.",
        footer_left="Backend POC",
        footer_center="3",
    )

    out = "docs/frontend-backend-slides.pptx"
    prs.save(out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
