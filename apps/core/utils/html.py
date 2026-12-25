"""Cleaning of the HTML that editors write (legal pages, newsletters).

An allowlist, applied when the text is shown, so text saved earlier is covered too.
"""
import nh3

TEXT = {'a', 'abbr', 'b', 'blockquote', 'br', 'code', 'dd', 'div', 'dl', 'dt', 'em', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'hr',
        'i', 'li', 'ol', 'p', 'pre', 's', 'small', 'span', 'strong', 'sub', 'sup', 'table', 'tbody', 'td', 'tfoot', 'th',
        'thead', 'tr', 'u', 'ul', 'img', 'figure', 'figcaption'}
ATTRIBUTES = {
    'a': {'href', 'title'}, 'img': {'src', 'alt', 'width', 'height'},
    'td': {'colspan', 'rowspan'}, 'th': {'colspan', 'rowspan', 'scope'},
}
# Mail programs ignore stylesheets: newsletters are laid out with tables and inline styles.
EMAIL_ATTRIBUTES = {**ATTRIBUTES, '*': {'style', 'align', 'width', 'height', 'bgcolor'},
                    'table': {'cellpadding', 'cellspacing', 'border', 'role'}, 'td': {'colspan', 'rowspan', 'valign'}}
EMAIL_STYLES = {
    'background', 'background-color', 'border', 'border-bottom', 'border-collapse', 'border-left', 'border-radius',
    'border-right', 'border-top', 'color', 'display', 'font-family', 'font-size', 'font-style', 'font-weight', 'height',
    'letter-spacing', 'line-height', 'margin', 'margin-bottom', 'margin-left', 'margin-right', 'margin-top', 'max-width',
    'padding', 'padding-bottom', 'padding-left', 'padding-right', 'padding-top', 'text-align', 'text-decoration',
    'text-transform', 'vertical-align', 'width',
}
SCHEMES = {'http', 'https', 'mailto', 'tel'}


def clean_page(html):
    return nh3.clean(html or '', tags=TEXT, attributes=ATTRIBUTES, url_schemes=SCHEMES)


def clean_email(html):
    return nh3.clean(html or '', tags=TEXT | {'center'}, attributes=EMAIL_ATTRIBUTES, url_schemes=SCHEMES,
                     filter_style_properties=EMAIL_STYLES)
