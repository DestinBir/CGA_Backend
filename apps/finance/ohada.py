"""
OHADA/SYSCOHADA account helpers used by finance records.
"""

from decimal import Decimal


ACCOUNTING_STANDARD = "SYSCOHADA"


OHADA_ACCOUNTS = {
    "client_receivable": ("411", "Clients"),
    "service_revenue": ("706", "Prestations de services"),
    "vat_collected": ("443", "Etat, TVA facturee"),
    "cash": ("571", "Caisse"),
    "bank": ("521", "Banques"),
    "mobile_money": ("5218", "Monnaie electronique"),
    "salary": ("661", "Remunerations directes versees au personnel"),
    "equipment": ("244", "Materiel et mobilier"),
    "software": ("624", "Entretien, reparations et maintenance"),
    "rent": ("622", "Locations et charges locatives"),
    "utilities": ("628", "Frais de telecommunications et charges diverses"),
    "marketing": ("625", "Publicite, publications, relations publiques"),
    "transport": ("618", "Transports"),
    "other_expense": ("658", "Charges diverses"),
}


EXPENSE_CATEGORY_ACCOUNT_CODES = {
    "salary": OHADA_ACCOUNTS["salary"][0],
    "equipment": OHADA_ACCOUNTS["equipment"][0],
    "software": OHADA_ACCOUNTS["software"][0],
    "rent": OHADA_ACCOUNTS["rent"][0],
    "utilities": OHADA_ACCOUNTS["utilities"][0],
    "marketing": OHADA_ACCOUNTS["marketing"][0],
    "transport": OHADA_ACCOUNTS["transport"][0],
    "other": OHADA_ACCOUNTS["other_expense"][0],
}


PAYMENT_METHOD_ACCOUNT_CODES = {
    "cash": OHADA_ACCOUNTS["cash"][0],
    "bank_transfer": OHADA_ACCOUNTS["bank"][0],
    "mobile_money": OHADA_ACCOUNTS["mobile_money"][0],
    "check": OHADA_ACCOUNTS["bank"][0],
    "card": OHADA_ACCOUNTS["bank"][0],
}


def account_label(code):
    for account_code, label in OHADA_ACCOUNTS.values():
        if account_code == code:
            return label
    return ""


def quantize_amount(amount):
    return Decimal(amount or 0).quantize(Decimal("0.01"))
