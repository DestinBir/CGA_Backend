#!/usr/bin/env python3

import os
import math
import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")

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
DARK_TEAL = (0.015, 0.29, 0.30)
TEAL = (0.08, 0.48, 0.48)
GOLD = (0.95, 0.68, 0.05)
LIGHT_GRAY = (0.72, 0.72, 0.72)
GRAY = (0.35, 0.35, 0.35)

# Logo CGA
CGA_LOGO = "cga_logo.png"

# Texte
CERTIFICATE_TITLE = "CERTIFICATE"
CERTIFICATE_SUBTITLE = "OF ACHIEVEMENT"

RECIPIENT = "Name & Family Name"

DESCRIPTION_TITLE = "Lorem ipsum dolor sit amet, consectetur adipiscing elit."

DESCRIPTION = (
    "Suspendisse leo dolor, laoreet nec posuere ac, fringilla in nunc.\n"
    "Aliquam commodo ante eleifend malesuada semper.\n"
    "Suspendisse laoreet non odio elementum bibendum."
)

DATE_TEXT = "DATE"


# ============================================================
# UTILS
# ============================================================

def set_source_rgb(ctx, color):
    ctx.set_source_rgb(*color)


def draw_rounded_rectangle(ctx, x, y, width, height, radius):
    """Dessine un rectangle aux coins arrondis."""
    ctx.new_path()

    ctx.arc(
        x + width - radius,
        y + radius,
        radius,
        -math.pi / 2,
        0
    )

    ctx.arc(
        x + width - radius,
        y + height - radius,
        radius,
        0,
        math.pi / 2
    )

    ctx.arc(
        x + radius,
        y + height - radius,
        radius,
        math.pi / 2,
        math.pi
    )

    ctx.arc(
        x + radius,
        y + radius,
        radius,
        math.pi,
        3 * math.pi / 2
    )

    ctx.close_path()


# ============================================================
# PANGO TEXT
# ============================================================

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
):
    """
    Dessine du texte avec Pango.

    x/y = position du bloc
    width = largeur disponible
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
    layout.set_text(text, -1)

    ctx.save()

    set_source_rgb(ctx, color)
    ctx.move_to(x, y)

    PangoCairo.show_layout(ctx, layout)

    ctx.restore()

    return layout


# ============================================================
# DECORATIONS
# ============================================================

def draw_top_right_decoration(ctx):
    """
    Grande décoration courbe dans le coin supérieur droit.
    """

    # Forme teal
    ctx.save()

    set_source_rgb(ctx, DARK_TEAL)

    ctx.new_path()

    ctx.move_to(360, 0)
    ctx.line_to(PAGE_WIDTH, 0)

    ctx.line_to(PAGE_WIDTH, 122)

    ctx.curve_to(
        735, 75,
        660, 45,
        580, 28
    )

    ctx.curve_to(
        500, 12,
        420, 3,
        360, 0
    )

    ctx.close_path()

    ctx.fill()

    # Bande dorée
    set_source_rgb(ctx, GOLD)

    ctx.new_path()

    ctx.move_to(470, 0)
    ctx.line_to(PAGE_WIDTH, 0)

    ctx.line_to(PAGE_WIDTH, 72)

    ctx.curve_to(
        710, 48,
        635, 26,
        550, 13
    )

    ctx.curve_to(
        520, 8,
        495, 4,
        470, 0
    )

    ctx.close_path()

    ctx.fill()

    # Bande teal secondaire
    set_source_rgb(ctx, TEAL)

    ctx.new_path()

    ctx.move_to(395, 0)
    ctx.line_to(PAGE_WIDTH, 0)
    ctx.line_to(PAGE_WIDTH, 30)

    ctx.curve_to(
        650, 16,
        520, 4,
        395, 0
    )

    ctx.close_path()

    ctx.fill()

    ctx.restore()


def draw_bottom_left_decoration(ctx):
    """
    Grande décoration courbe dans le coin inférieur gauche.
    """

    ctx.save()

    # Forme principale teal
    set_source_rgb(ctx, DARK_TEAL)

    ctx.new_path()

    ctx.move_to(0, PAGE_HEIGHT - 135)

    ctx.curve_to(
        90,
        PAGE_HEIGHT - 85,
        190,
        PAGE_HEIGHT - 30,
        380,
        PAGE_HEIGHT
    )

    ctx.line_to(0, PAGE_HEIGHT)

    ctx.close_path()

    ctx.fill()

    # Bande dorée
    set_source_rgb(ctx, GOLD)

    ctx.new_path()

    ctx.move_to(0, PAGE_HEIGHT - 78)

    ctx.curve_to(
        95,
        PAGE_HEIGHT - 42,
        195,
        PAGE_HEIGHT - 12,
        315,
        PAGE_HEIGHT
    )

    ctx.line_to(0, PAGE_HEIGHT)

    ctx.close_path()

    ctx.fill()

    # Bande teal claire
    set_source_rgb(ctx, TEAL)

    ctx.new_path()

    ctx.move_to(0, PAGE_HEIGHT - 108)

    ctx.curve_to(
        80,
        PAGE_HEIGHT - 65,
        180,
        PAGE_HEIGHT - 22,
        265,
        PAGE_HEIGHT
    )

    ctx.line_to(0, PAGE_HEIGHT)

    ctx.close_path()

    ctx.fill()

    ctx.restore()


# ============================================================
# LOGO
# ============================================================

def draw_logo(ctx, path, x, y, max_width, max_height):
    """
    Charge et dessine le logo CGA en conservant ses proportions.
    """

    if not os.path.exists(path):
        print(f"[WARNING] Logo introuvable : {path}")
        return

    try:
        surface = cairo.ImageSurface.create_from_png(path)

        logo_width = surface.get_width()
        logo_height = surface.get_height()

        scale = min(
            max_width / logo_width,
            max_height / logo_height
        )

        new_width = logo_width * scale
        new_height = logo_height * scale

        ctx.save()

        ctx.translate(
            x + (max_width - new_width) / 2,
            y + (max_height - new_height) / 2
        )

        ctx.scale(scale, scale)
        ctx.set_source_surface(surface, 0, 0)
        ctx.paint()

        ctx.restore()

    except Exception as e:
        print(f"[WARNING] Impossible de charger le logo : {e}")


# ============================================================
# CENTRAL BANNER
# ============================================================

def draw_banner(ctx):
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
        DESCRIPTION_TITLE,
        x + 15,
        y + 7,
        width - 30,
        font_family="Arial",
        font_size=11,
        color=WHITE,
        bold=True
    )

    ctx.restore()


# ============================================================
# CERTIFICATE
# ============================================================

def draw_certificate(ctx):
    # --------------------------------------------------------
    # BACKGROUND
    # --------------------------------------------------------

    set_source_rgb(ctx, WHITE)
    ctx.paint()

    # --------------------------------------------------------
    # BORDER
    # --------------------------------------------------------

    ctx.save()

    ctx.set_line_width(1)

    set_source_rgb(ctx, DARK_TEAL)

    ctx.rectangle(
        16,
        16,
        PAGE_WIDTH - 32,
        PAGE_HEIGHT - 32
    )

    ctx.stroke()

    ctx.restore()

    # --------------------------------------------------------
    # DECORATIONS
    # --------------------------------------------------------

    draw_top_right_decoration(ctx)
    draw_bottom_left_decoration(ctx)

    # --------------------------------------------------------
    # CGA LOGO
    # --------------------------------------------------------

    draw_logo(
        ctx,
        CGA_LOGO,
        x=30,
        y=35,
        max_width=125,
        max_height=80
    )

    # --------------------------------------------------------
    # COMPANY
    # --------------------------------------------------------

    draw_text(
        ctx,
        "CODE, GROWTH ALIVE",
        x=230,
        y=72,
        width=380,
        font_family="Arial",
        font_size=10,
        color=DARK_TEAL,
        bold=True
    )

    # --------------------------------------------------------
    # CERTIFICATE
    # --------------------------------------------------------

    draw_text(
        ctx,
        CERTIFICATE_TITLE,
        x=250,
        y=103,
        width=340,
        font_family="Georgia",
        font_size=21,
        color=DARK_TEAL,
        bold=False
    )

    draw_text(
        ctx,
        CERTIFICATE_SUBTITLE,
        x=270,
        y=128,
        width=300,
        font_family="Georgia",
        font_size=11,
        color=DARK_TEAL
    )

    # --------------------------------------------------------
    # PRESENTED TO
    # --------------------------------------------------------

    draw_text(
        ctx,
        "THIS CERTIFICATE IS PRESENTED TO",
        x=220,
        y=190,
        width=400,
        font_family="Arial",
        font_size=9,
        color=GRAY
    )

    # --------------------------------------------------------
    # RECIPIENT NAME
    # --------------------------------------------------------

    draw_text(
        ctx,
        RECIPIENT,
        x=160,
        y=214,
        width=520,
        font_family="URW Chancery L",
        font_size=29,
        color=TEAL,
        italic=False
    )

    # --------------------------------------------------------
    # DOTTED LINE
    # --------------------------------------------------------

    ctx.save()

    ctx.set_dash([1, 5])
    ctx.set_line_width(1)
    set_source_rgb(ctx, GRAY)

    ctx.move_to(165, 260)
    ctx.line_to(675, 260)

    ctx.stroke()

    ctx.restore()

    # --------------------------------------------------------
    # BANNER
    # --------------------------------------------------------

    draw_banner(ctx)

    # --------------------------------------------------------
    # DESCRIPTION
    # --------------------------------------------------------

    draw_text(
        ctx,
        DESCRIPTION,
        x=190,
        y=415,
        width=460,
        font_family="Arial",
        font_size=8.5,
        color=GRAY
    )

    # --------------------------------------------------------
    # DATE
    # --------------------------------------------------------

    draw_text(
        ctx,
        DATE_TEXT,
        x=275,
        y=505,
        width=120,
        font_family="Arial Narrow",
        font_size=9,
        color=DARK_TEAL
    )

    # Ligne sous DATE
    ctx.save()

    set_source_rgb(ctx, LIGHT_GRAY)
    ctx.set_line_width(0.7)

    ctx.move_to(240, 525)
    ctx.line_to(390, 525)

    ctx.stroke()

    ctx.restore()

    # --------------------------------------------------------
    # SIGNATURE REMOVED
    # --------------------------------------------------------
    #
    # La zone signature a volontairement été supprimée.
    #
    # --------------------------------------------------------


# ============================================================
# EXPORT PNG
# ============================================================

def create_png(output_path="certificate.png"):

    width = int(PAGE_WIDTH * SCALE)
    height = int(PAGE_HEIGHT * SCALE)

    surface = cairo.ImageSurface(
        cairo.FORMAT_ARGB32,
        width,
        height
    )

    ctx = cairo.Context(surface)

    # Mise à l'échelle pour travailler en points
    ctx.scale(SCALE, SCALE)

    draw_certificate(ctx)

    surface.write_to_png(output_path)

    print(f"[OK] PNG généré : {output_path}")


# ============================================================
# EXPORT PDF
# ============================================================

def create_pdf(output_path="certificate.pdf"):

    surface = cairo.PDFSurface(
        output_path,
        PAGE_WIDTH,
        PAGE_HEIGHT
    )

    ctx = cairo.Context(surface)

    draw_certificate(ctx)

    ctx.show_page()

    surface.finish()

    print(f"[OK] PDF généré : {output_path}")


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    create_png("certificate.png")
    create_pdf("certificate.pdf")