"""
Rendu des certificats de stage en cairo/Pango (adapté de internship_certificate_model.py).

Génère un certificat A4 paysage au design CGA (PNG ou PDF) à partir d'un objet
`Certificate`, avec le nom du stagiaire, le stage, le département, les dates, le
numéro de certificat et un QR code de validation pointant vers l'URL de vérification.
"""

import math
import os
from io import BytesIO

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")

from django.conf import settings
from gi.repository import Pango, PangoCairo


# ============================================================
# CONFIGURATION
# ============================================================

# A4 paysage en points
PAGE_WIDTH = 841.89
PAGE_HEIGHT = 595.28

# Résolution PNG
SCALE = 3

# Couleurs
WHITE = (1.0, 1.0, 1.0)
DARK_TEAL = (0.063, 0.235, 0.251)
TEAL = (0.141, 0.361, 0.357)
GOLD = (0.835, 0.667, 0.29)
LIGHT_GRAY = (0.72, 0.72, 0.72)
GRAY = (0.35, 0.35, 0.35)

COMPANY = "CODE, GROWTH ALIVE"
CERTIFICATE_TITLE = "CERTIFICAT"
CERTIFICATE_SUBTITLE = "DE STAGE"


def _logo_path():
    candidates = [
        os.path.join(settings.BASE_DIR, 'static', 'images', 'logo.png'),
        os.path.join(settings.BASE_DIR, 'static', 'images', 'logo dark.png'),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


# ============================================================
# UTILS
# ============================================================

def set_source_rgb(ctx, color):
    ctx.set_source_rgb(*color)


def draw_rounded_rectangle(ctx, x, y, width, height, radius):
    """Dessine un rectangle aux coins arrondis."""
    ctx.new_path()

    ctx.arc(x + width - radius, y + radius, radius, -math.pi / 2, 0)
    ctx.arc(x + width - radius, y + height - radius, radius, 0, math.pi / 2)
    ctx.arc(x + radius, y + height - radius, radius, math.pi / 2, math.pi)
    ctx.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)

    ctx.close_path()


def draw_text(
    ctx,
    text,
    x,
    y,
    width,
    font_family="Arial",
    font_size=20,
    color=DARK_TEAL,
    align=Pango.Alignment.CENTER,
    bold=False,
    italic=False,
    line_spacing=0,
):
    """
    Dessine du texte avec Pango.

    x/y = position du bloc
    width = largeur disponible
    line_spacing = interligne supplémentaire en points
    """
    layout = PangoCairo.create_layout(ctx)

    font_desc = Pango.FontDescription()
    font_desc.set_family(font_family)
    font_desc.set_size(font_size * Pango.SCALE)

    if bold:
        font_desc.set_weight(Pango.Weight.BOLD)
    else:
        font_desc.set_weight(Pango.Weight.NORMAL)

    if italic:
        font_desc.set_style(Pango.Style.ITALIC)

    layout.set_font_description(font_desc)
    layout.set_width(int(width * Pango.SCALE))
    layout.set_alignment(align)
    if line_spacing > 0:
        layout.set_spacing(int(line_spacing * Pango.SCALE))
    layout.set_text(text, -1)

    ctx.save()

    set_source_rgb(ctx, color)
    ctx.move_to(x, y)

    PangoCairo.show_layout(ctx, layout)

    ctx.restore()

    return layout


def draw_qr(ctx, url, x, y, size, bg_color=WHITE, fg_color=DARK_TEAL):
    """
    Génère un QR code (bibliothèque `qrcode` + Pillow) et le dessine
    dans un cadre arrondi à la position donnée.
    """
    try:
        import qrcode
    except ImportError:
        return

    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(url)
        qr.make(fit=True)
        image = qr.make_image(fill_color=f"rgb({int(fg_color[0]*255)},{int(fg_color[1]*255)},{int(fg_color[2]*255)})", back_color="white")

        buf = BytesIO()
        image.save(buf, format='PNG')
        buf.seek(0)

        surface = cairo.ImageSurface.create_from_png(buf)

        pad = size * 0.14
        frame_size = size + pad * 2

        ctx.save()

        # Cadre blanc arrondi derrière le QR
        ctx.set_source_rgb(*bg_color)
        draw_rounded_rectangle(ctx, x - pad, y - pad, frame_size, frame_size, 10)
        ctx.fill()

        # Liseré doré
        ctx.set_source_rgb(*GOLD)
        ctx.set_line_width(1.2)
        draw_rounded_rectangle(ctx, x - pad, y - pad, frame_size, frame_size, 10)
        ctx.stroke()

        ctx.translate(x, y)
        ctx.scale(size / surface.get_width(), size / surface.get_height())
        ctx.set_source_surface(surface, 0, 0)
        ctx.paint()

        ctx.restore()
    except Exception:
        pass


# ============================================================
# DECORATIONS
# ============================================================

def draw_top_right_decoration(ctx):
    """Grande décoration courbe dans le coin supérieur droit."""
    ctx.save()

    # Forme teal
    set_source_rgb(ctx, DARK_TEAL)
    ctx.new_path()
    ctx.move_to(360, 0)
    ctx.line_to(PAGE_WIDTH, 0)
    ctx.line_to(PAGE_WIDTH, 122)
    ctx.curve_to(735, 75, 660, 45, 580, 28)
    ctx.curve_to(500, 12, 420, 3, 360, 0)
    ctx.close_path()
    ctx.fill()

    # Bande dorée
    set_source_rgb(ctx, GOLD)
    ctx.new_path()
    ctx.move_to(470, 0)
    ctx.line_to(PAGE_WIDTH, 0)
    ctx.line_to(PAGE_WIDTH, 72)
    ctx.curve_to(710, 48, 635, 26, 550, 13)
    ctx.curve_to(520, 8, 495, 4, 470, 0)
    ctx.close_path()
    ctx.fill()

    # Bande teal secondaire
    set_source_rgb(ctx, TEAL)
    ctx.new_path()
    ctx.move_to(395, 0)
    ctx.line_to(PAGE_WIDTH, 0)
    ctx.line_to(PAGE_WIDTH, 30)
    ctx.curve_to(650, 16, 520, 4, 395, 0)
    ctx.close_path()
    ctx.fill()

    ctx.restore()


def draw_bottom_left_decoration(ctx):
    """Grande décoration courbe dans le coin inférieur gauche."""
    ctx.save()

    # Forme principale teal
    set_source_rgb(ctx, DARK_TEAL)
    ctx.new_path()
    ctx.move_to(0, PAGE_HEIGHT - 135)
    ctx.curve_to(90, PAGE_HEIGHT - 85, 190, PAGE_HEIGHT - 30, 380, PAGE_HEIGHT)
    ctx.line_to(0, PAGE_HEIGHT)
    ctx.close_path()
    ctx.fill()

    # Bande dorée
    set_source_rgb(ctx, GOLD)
    ctx.new_path()
    ctx.move_to(0, PAGE_HEIGHT - 78)
    ctx.curve_to(95, PAGE_HEIGHT - 42, 195, PAGE_HEIGHT - 12, 315, PAGE_HEIGHT)
    ctx.line_to(0, PAGE_HEIGHT)
    ctx.close_path()
    ctx.fill()

    # Bande teal claire
    set_source_rgb(ctx, TEAL)
    ctx.new_path()
    ctx.move_to(0, PAGE_HEIGHT - 108)
    ctx.curve_to(80, PAGE_HEIGHT - 65, 180, PAGE_HEIGHT - 22, 265, PAGE_HEIGHT)
    ctx.line_to(0, PAGE_HEIGHT)
    ctx.close_path()
    ctx.fill()

    ctx.restore()


def draw_logo(ctx, path, x, y, max_width, max_height):
    """
    Charge et dessine le logo CGA en conservant ses proportions.
    """
    if not path or not os.path.exists(path):
        return

    try:
        surface = cairo.ImageSurface.create_from_png(path)

        logo_width = surface.get_width()
        logo_height = surface.get_height()

        scale = min(max_width / logo_width, max_height / logo_height)

        new_width = logo_width * scale
        new_height = logo_height * scale

        ctx.save()

        ctx.translate(x + (max_width - new_width) / 2, y + (max_height - new_height) / 2)
        ctx.scale(scale, scale)
        ctx.set_source_surface(surface, 0, 0)
        ctx.paint()

        ctx.restore()

    except Exception:
        pass


# ============================================================
# CENTRAL BANNER
# ============================================================

def draw_banner(ctx, text):
    x = 165
    y = 365
    width = 510
    height = 35

    ctx.save()

    # Ombre légère
    ctx.set_source_rgba(0, 0, 0, 0.08)
    ctx.rectangle(x + 2, y + 2, width, height)
    ctx.fill()

    # Forme principale
    set_source_rgb(ctx, TEAL)
    ctx.new_path()
    ctx.move_to(x + 18, y)
    ctx.line_to(x + width - 18, y)
    ctx.line_to(x + width, y + height / 2)
    ctx.line_to(x + width - 18, y + height)
    ctx.line_to(x + 18, y + height)
    ctx.line_to(x, y + height / 2)
    ctx.close_path()
    ctx.fill()

    # Petite ligne dorée
    set_source_rgb(ctx, GOLD)
    ctx.set_line_width(1.5)
    ctx.move_to(x + 20, y + height - 5)
    ctx.line_to(x + width - 20, y + height - 5)
    ctx.stroke()

    # Texte du bandeau
    draw_text(
        ctx,
        text,
        x + 15,
        y + 8,
        width - 30,
        font_family="Arial",
        font_size=11,
        color=WHITE,
        bold=True,
    )

    ctx.restore()


# ============================================================
# CERTIFICATE
# ============================================================

def draw_certificate(ctx, data):
    set_source_rgb(ctx, (0.96, 0.97, 0.97))
    ctx.paint()

    set_source_rgb(ctx, WHITE)
    draw_rounded_rectangle(ctx, 18, 18, PAGE_WIDTH - 36, PAGE_HEIGHT - 36, 12)
    ctx.fill()

    ctx.save()
    ctx.set_line_width(1)
    set_source_rgb(ctx, (0.86, 0.89, 0.89))
    draw_rounded_rectangle(ctx, 18, 18, PAGE_WIDTH - 36, PAGE_HEIGHT - 36, 12)
    ctx.stroke()
    ctx.set_line_width(0.5)
    set_source_rgb(ctx, (0.86, 0.89, 0.89))
    draw_rounded_rectangle(ctx, 27, 35, PAGE_WIDTH - 54, PAGE_HEIGHT - 62, 6)
    ctx.stroke()
    set_source_rgb(ctx, DARK_TEAL)
    ctx.rectangle(18, 18, PAGE_WIDTH - 36, 9)
    ctx.fill()
    set_source_rgb(ctx, GOLD)
    ctx.rectangle(18, 27, PAGE_WIDTH - 36, 2)
    ctx.fill()
    ctx.restore()

    draw_logo(ctx, data.get('logo'), x=42, y=42, max_width=100, max_height=54)
    draw_text(
        ctx, data.get('company', COMPANY), x=155, y=51, width=320,
        font_family="Arial", font_size=10, color=DARK_TEAL, bold=True,
        align=Pango.Alignment.LEFT,
    )
    draw_text(
        ctx, "BUKAVU · RÉPUBLIQUE DÉMOCRATIQUE DU CONGO",
        x=155, y=68, width=360, font_family="Arial", font_size=7,
        color=GRAY, align=Pango.Alignment.LEFT,
    )

    draw_rounded_rectangle(ctx, 620, 43, 175, 46, 8)
    set_source_rgb(ctx, (0.95, 0.97, 0.96))
    ctx.fill()
    draw_text(
        ctx, "CERTIFICAT OFFICIEL", x=628, y=50, width=159,
        font_family="Arial", font_size=7, color=GRAY, bold=True,
    )
    draw_text(
        ctx, data.get('certificate_number', ''), x=628, y=66, width=159,
        font_family="Arial", font_size=9, color=DARK_TEAL, bold=True,
    )

    draw_text(
        ctx, data.get('title', CERTIFICATE_TITLE), x=140, y=116,
        width=PAGE_WIDTH - 280, font_family="DejaVu Serif",
        font_size=25, color=DARK_TEAL, bold=True,
    )
    draw_text(
        ctx, data.get('subtitle', CERTIFICATE_SUBTITLE), x=180, y=151,
        width=PAGE_WIDTH - 360, font_family="Arial", font_size=10,
        color=TEAL, bold=True,
    )
    ctx.save()
    set_source_rgb(ctx, GOLD)
    ctx.set_line_width(2)
    ctx.move_to(370, 176)
    ctx.line_to(472, 176)
    ctx.stroke()
    ctx.restore()

    draw_text(
        ctx, data.get('presented_to', "CE CERTIFICAT EST DÉCERNÉ À"),
        x=150, y=194, width=PAGE_WIDTH - 300, font_family="Arial",
        font_size=8, color=GRAY, bold=True,
    )
    draw_text(
        ctx, data.get('recipient', ''), x=72, y=216,
        width=PAGE_WIDTH - 144, font_family="DejaVu Serif",
        font_size=27, color=TEAL, bold=True,
    )
    draw_text(
        ctx, "POUR SON PARCOURS DE STAGE AU SEIN DE CODE, GROWTH ALIVE",
        x=160, y=258, width=PAGE_WIDTH - 320, font_family="Arial",
        font_size=8, color=GRAY,
    )

    draw_rounded_rectangle(ctx, 115, 284, PAGE_WIDTH - 230, 41, 7)
    set_source_rgb(ctx, DARK_TEAL)
    ctx.fill()
    set_source_rgb(ctx, GOLD)
    ctx.rectangle(130, 323, PAGE_WIDTH - 260, 2)
    ctx.fill()
    draw_text(
        ctx, data.get('banner_text', ''), x=130, y=296,
        width=PAGE_WIDTH - 260, font_family="Arial", font_size=12,
        color=WHITE, bold=True,
    )
    draw_text(
        ctx, data.get('description', ''), x=120, y=340,
        width=PAGE_WIDTH - 240, font_family="Arial", font_size=9,
        color=GRAY, line_spacing=3,
    )

    panel_x, panel_y, panel_width, panel_height = 54, 395, 620, 74
    draw_rounded_rectangle(ctx, panel_x, panel_y, panel_width, panel_height, 8)
    set_source_rgb(ctx, (0.96, 0.97, 0.97))
    ctx.fill()
    detail_columns = (
        ("PÉRIODE DU STAGE", data.get('period', '')),
        ("DÉPARTEMENT", data.get('department', '')),
        ("DATE D'ÉMISSION", data.get('date_label', '').replace("DATE : ", "")),
    )
    column_width = panel_width / 3
    for index, (label, value) in enumerate(detail_columns):
        x = panel_x + index * column_width
        if index:
            ctx.save()
            set_source_rgb(ctx, (0.84, 0.88, 0.88))
            ctx.set_line_width(0.7)
            ctx.move_to(x, panel_y + 13)
            ctx.line_to(x, panel_y + panel_height - 13)
            ctx.stroke()
            ctx.restore()
        draw_text(
            ctx, label, x=x + 8, y=panel_y + 14, width=column_width - 16,
            font_family="Arial", font_size=7, color=GRAY, bold=True,
        )
        draw_text(
            ctx, value, x=x + 8, y=panel_y + 34, width=column_width - 16,
            font_family="Arial", font_size=8, color=DARK_TEAL, bold=True,
        )

    ctx.save()
    set_source_rgb(ctx, (0.84, 0.88, 0.88))
    ctx.set_line_width(0.8)
    ctx.move_to(58, 503)
    ctx.line_to(350, 503)
    ctx.stroke()
    ctx.restore()
    if data.get('signature'):
        draw_text(
            ctx, data['signature'], x=58, y=480, width=292,
            font_family="DejaVu Serif", font_size=11, color=DARK_TEAL,
            italic=True, align=Pango.Alignment.LEFT,
        )
    draw_text(
        ctx, "SIGNATURE AUTORISÉE · DIRECTION", x=58, y=509,
        width=292, font_family="Arial", font_size=7, color=GRAY,
        align=Pango.Alignment.LEFT,
    )

    if data.get('verify_url'):
        draw_qr(ctx, data['verify_url'], x=715, y=478, size=48)
        draw_text(
            ctx, "VÉRIFIER L'AUTHENTICITÉ", x=665, y=545, width=145,
            font_family="Arial", font_size=6, color=GRAY, bold=True,
        )

    if data.get('certificate_number'):
        draw_text(
            ctx, data['certificate_number'], x=360, y=523, width=280,
            font_family="Arial", font_size=7, color=GRAY,
        )


# ============================================================
# DATA BUILDING
# ============================================================

def _verification_url(certificate):
    """URL absolue de vérification (utilisée pour le QR code)."""
    return settings.SITE_URL.rstrip('/') + certificate.get_verify_url()


def _certificate_data(certificate):
    intern = certificate.intern
    internship = intern.internship

    description = (
        "Ce certificat atteste de la réalisation du stage au sein de "
        f"Code Growth Alive, dans le département {internship.department.name}."
    )

    return {
        'logo': _logo_path(),
        'company': COMPANY,
        'title': CERTIFICATE_TITLE,
        'subtitle': CERTIFICATE_SUBTITLE,
        'presented_to': "CE CERTIFICAT EST DÉCERNÉ À",
        'recipient': intern.full_name,
        'banner_text': internship.title,
        'description': description,
        'date_label': f"DATE : {certificate.issue_date:%d/%m/%Y}",
        'period': f"{intern.start_date:%d/%m/%Y} — {intern.end_date:%d/%m/%Y}",
        'department': internship.department.name,
        'date': certificate.issue_date,
        'signature': certificate.authorized_signature,
        'certificate_number': certificate.certificate_number,
        'verify_url': _verification_url(certificate),
    }


# ============================================================
# EXPORT
# ============================================================

def render_png_bytes(certificate):
    data = _certificate_data(certificate)

    width = int(PAGE_WIDTH * SCALE)
    height = int(PAGE_HEIGHT * SCALE)

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surface)

    # Mise à l'échelle pour travailler en points
    ctx.scale(SCALE, SCALE)

    draw_certificate(ctx, data)

    buf = BytesIO()
    surface.write_to_png(buf)
    surface.finish()
    return buf.getvalue()


def render_pdf_bytes(certificate):
    data = _certificate_data(certificate)

    buf = BytesIO()
    surface = cairo.PDFSurface(buf, PAGE_WIDTH, PAGE_HEIGHT)
    ctx = cairo.Context(surface)

    draw_certificate(ctx, data)

    ctx.show_page()
    surface.finish()
    return buf.getvalue()
