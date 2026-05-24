#!/usr/bin/env python3
"""
Synthetic financial document generator.

Generates PDFs for:
  - 3 Profit & Loss statements
  - 3 Balance sheets
  - 2 Cash flow statements
  - 1 Life insurance policy
  - 1 Commercial property insurance policy

Also generates data/eval/golden_qa.json with 30 Q&A pairs.

Usage:
    python scripts/generate_synthetic_data.py
"""

import json
import random
from datetime import date
from pathlib import Path

from faker import Faker
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

fake = Faker()
random.seed(42)
Faker.seed(42)

FISCAL_YEAR = 2023
OUTPUT_DIR = Path("data/synthetic")
EVAL_DIR = Path("data/eval")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
EVAL_DIR.mkdir(parents=True, exist_ok=True)


# ── Formatting helpers ────────────────────────────────────────────────────────

def fmt_usd(amount: int) -> str:
    if amount < 0:
        return f"(${abs(amount):,.0f})"
    return f"${amount:,.0f}"


def fmt_pct(value: float) -> str:
    return f"{value:.1f}%"


def rand_int(lo: int, hi: int, step: int = 1000) -> int:
    lo_s = int(lo / step)
    hi_s = max(int(hi / step), lo_s + 1)
    return random.randint(lo_s, hi_s) * step


# ── ReportLab styles ──────────────────────────────────────────────────────────

def get_styles():
    base = getSampleStyleSheet()
    extra = [
        ParagraphStyle("CoName", parent=base["Normal"], fontSize=16,
                       fontName="Helvetica-Bold", alignment=TA_CENTER, spaceAfter=4),
        ParagraphStyle("DocTitle", parent=base["Normal"], fontSize=12,
                       fontName="Helvetica-Bold", alignment=TA_CENTER, spaceAfter=2),
        ParagraphStyle("SubTitle", parent=base["Normal"], fontSize=9,
                       fontName="Helvetica", alignment=TA_CENTER, spaceAfter=10),
        ParagraphStyle("SecHdr", parent=base["Normal"], fontSize=10,
                       fontName="Helvetica-Bold", spaceAfter=4, spaceBefore=8),
        ParagraphStyle("Body9", parent=base["Normal"], fontSize=9,
                       fontName="Helvetica", spaceAfter=2),
        ParagraphStyle("Footer8", parent=base["Normal"], fontSize=8,
                       fontName="Helvetica", textColor=colors.gray, alignment=TA_CENTER),
    ]
    for s in extra:
        base.add(s)
    return base


def _fin_table_style():
    return TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1),
         [colors.white, colors.Color(0.96, 0.96, 0.97)]),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ])


def _hdr_table_style(hdr_color):
    return TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), hdr_color),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.Color(0.95, 0.96, 0.98)]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.82, 0.82, 0.82)),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ])


def _doc(path, story):
    doc = SimpleDocTemplate(
        str(path), pagesize=letter,
        rightMargin=0.75 * inch, leftMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
    )
    doc.build(story)


# ── Data generators ───────────────────────────────────────────────────────────

def gen_pnl(name, ticker, industry, year):
    rev = rand_int(10_000_000, 400_000_000)
    prod = int(rev * random.uniform(0.60, 0.78))
    svc = int(rev * random.uniform(0.15, 0.30))
    other = rev - prod - svc

    cogs = int(rev * random.uniform(0.35, 0.62))
    gp = rev - cogs

    rd = int(gp * random.uniform(0.10, 0.25)) if industry == "Technology" else 0
    sga = int(gp * random.uniform(0.30, 0.50))
    da = int(gp * random.uniform(0.06, 0.13))
    other_opex = int(gp * random.uniform(0.05, 0.12))
    total_opex = rd + sga + da + other_opex

    ebit = gp - total_opex
    interest = rand_int(100_000, max(300_000, int(rev * 0.025)))
    ebt = ebit - interest
    tax_rate = random.uniform(0.19, 0.27)
    tax = max(0, int(ebt * tax_rate))
    ni = ebt - tax

    return dict(
        company_name=name, ticker=ticker, industry=industry,
        fiscal_year=year, period_end=f"December 31, {year}",
        revenue=rev, product_sales=prod, service_revenue=svc, other_income=other,
        cogs=cogs, gross_profit=gp, gross_margin=gp / rev * 100,
        rd_expense=rd, sga=sga, depreciation_amort=da, other_opex=other_opex,
        total_opex=total_opex,
        ebit=ebit, ebit_margin=ebit / rev * 100,
        interest_expense=interest,
        ebt=ebt, tax_rate=tax_rate * 100, tax_expense=tax,
        net_income=ni, net_margin=ni / rev * 100,
    )


def gen_balance_sheet(name, ticker, industry, year):
    total_assets = rand_int(25_000_000, 800_000_000)

    tca = int(total_assets * random.uniform(0.35, 0.55))
    cash = int(tca * random.uniform(0.20, 0.38))
    ar = int(tca * random.uniform(0.25, 0.38))
    inv = int(tca * random.uniform(0.15, 0.28))
    prepaid = tca - cash - ar - inv

    tnca = total_assets - tca
    ppe_gross = int(tnca * random.uniform(0.50, 0.68))
    accum_dep = int(ppe_gross * random.uniform(0.22, 0.48))
    ppe_net = ppe_gross - accum_dep
    intang = int(tnca * random.uniform(0.12, 0.28))
    other_nca = tnca - ppe_net - intang

    total_liab = int(total_assets * random.uniform(0.35, 0.63))
    tcl = int(total_liab * random.uniform(0.35, 0.50))
    ap = int(tcl * random.uniform(0.30, 0.48))
    std = int(tcl * random.uniform(0.15, 0.28))
    accrued = tcl - ap - std

    tncl = total_liab - tcl
    ltd = int(tncl * random.uniform(0.62, 0.84))
    deferred_tax = int(tncl * random.uniform(0.06, 0.14))
    other_ncl = tncl - ltd - deferred_tax

    total_equity = total_assets - total_liab
    cs = rand_int(1_000_000, max(2_000_000, int(total_equity * 0.35)))
    apic = int(total_equity * random.uniform(0.20, 0.38))
    re = total_equity - cs - apic

    return dict(
        company_name=name, ticker=ticker, industry=industry,
        fiscal_year=year, as_of_date=f"December 31, {year}",
        cash=cash, accounts_receivable=ar, inventory=inv, prepaid_expenses=prepaid,
        total_current_assets=tca,
        ppe_gross=ppe_gross, accumulated_depreciation=accum_dep, ppe_net=ppe_net,
        intangibles=intang, other_noncurrent_assets=other_nca,
        total_noncurrent_assets=tnca,
        total_assets=total_assets,
        accounts_payable=ap, short_term_debt=std, accrued_liabilities=accrued,
        total_current_liabilities=tcl,
        long_term_debt=ltd, deferred_tax_liability=deferred_tax,
        other_noncurrent_liabilities=other_ncl,
        total_noncurrent_liabilities=tncl,
        total_liabilities=total_liab,
        common_stock=cs, additional_paid_in_capital=apic, retained_earnings=re,
        total_equity=total_equity,
        total_liabilities_and_equity=total_assets,  # always balanced
        current_ratio=tca / tcl,
        debt_to_equity=total_liab / total_equity,
    )


def gen_cash_flow(name, ticker, industry, year, net_income):
    dep = rand_int(500_000, max(1_500_000, int(abs(net_income) * 0.45)))
    ar_chg = rand_int(-2_000_000, 2_000_000)
    inv_chg = rand_int(-2_500_000, 1_000_000)
    ap_chg = rand_int(-1_000_000, 2_000_000)
    other_wc = rand_int(-400_000, 400_000)
    cfo = net_income + dep - ar_chg - inv_chg + ap_chg + other_wc

    capex = -rand_int(1_000_000, max(2_000_000, int(abs(net_income) * 1.8)))
    acq = -rand_int(0, max(1_000_000, int(abs(net_income) * 0.8)))
    asset_sales = rand_int(0, 800_000)
    cfi = capex + acq + asset_sales

    debt_repay = -rand_int(500_000, 4_000_000)
    divs = -rand_int(0, max(0, int(net_income * 0.25)))
    buybacks = -rand_int(0, max(0, int(net_income * 0.18)))
    cff = debt_repay + divs + buybacks

    net_chg = cfo + cfi + cff
    beg_cash = rand_int(3_000_000, 25_000_000)
    end_cash = beg_cash + net_chg

    return dict(
        company_name=name, ticker=ticker, industry=industry,
        fiscal_year=year, period_end=f"December 31, {year}",
        net_income=net_income, depreciation=dep,
        ar_change=ar_chg, inventory_change=inv_chg, ap_change=ap_chg,
        other_working_capital=other_wc,
        net_cash_from_operations=cfo,
        capex=capex, acquisitions=acq, asset_sales_proceeds=asset_sales,
        net_cash_from_investing=cfi,
        debt_repayments=debt_repay, dividends_paid=divs, share_buybacks=buybacks,
        net_cash_from_financing=cff,
        net_change_in_cash=net_chg,
        beginning_cash=beg_cash, ending_cash=end_cash,
    )


def gen_life_insurance():
    insured = fake.name()
    dob = fake.date_of_birth(minimum_age=28, maximum_age=62)
    policy_num = f"LP-{fake.bothify('####-??????').upper()}"
    coverage = random.choice([250_000, 500_000, 750_000, 1_000_000, 2_000_000])
    annual_prem = int(coverage * random.uniform(0.003, 0.008))
    monthly_prem = annual_prem // 12
    issue_dt = fake.date_between(start_date="-5y", end_date="-1y")
    term_yrs = random.choice([10, 15, 20, 25, 30])
    expiry_dt = date(issue_dt.year + term_yrs, issue_dt.month, issue_dt.day)
    primary = fake.name()
    secondary = fake.name()
    rel_p = random.choice(["Spouse", "Child", "Parent", "Sibling"])
    rel_s = random.choice(["Child", "Parent", "Sibling"])
    riders = random.sample([
        "Accelerated Death Benefit Rider",
        "Waiver of Premium Rider",
        "Accidental Death Benefit Rider",
        "Child Term Rider",
        "Disability Income Rider",
    ], k=random.randint(2, 3))
    return dict(
        policy_number=policy_num, policy_type="Term Life Insurance",
        insured_name=insured, date_of_birth=dob.strftime("%B %d, %Y"),
        gender=random.choice(["Male", "Female"]), occupation=fake.job(),
        coverage_amount=coverage,
        annual_premium=annual_prem, monthly_premium=monthly_prem,
        issue_date=issue_dt.strftime("%B %d, %Y"),
        expiry_date=expiry_dt.strftime("%B %d, %Y"),
        term_years=term_yrs,
        primary_beneficiary=primary, primary_relationship=rel_p,
        secondary_beneficiary=secondary, secondary_relationship=rel_s,
        riders=riders,
        exclusions=[
            "Suicide within first 2 years of policy issue",
            "Death resulting from illegal activity or self-inflicted harm",
            "Death caused by declared or undeclared war",
            "Pre-existing conditions not disclosed at application",
        ],
        insurer_name=fake.company() + " Life Insurance Company",
        agent_name=fake.name(),
        agent_license=f"LA-{fake.bothify('######')}",
    )


def gen_commercial_property():
    biz = fake.company()
    addr = fake.address().replace("\n", ", ")
    policy_num = f"CP-{fake.bothify('####-??????').upper()}"
    bldg = rand_int(600_000, 8_000_000)
    contents = int(bldg * random.uniform(0.22, 0.55))
    bi = int(bldg * random.uniform(0.30, 0.75))
    equip = rand_int(50_000, 400_000)
    total_cov = bldg + contents + bi + equip
    annual_prem = int((bldg + contents) * random.uniform(0.006, 0.014))
    ded_bldg = random.choice([5_000, 10_000, 25_000, 50_000])
    ded_contents = random.choice([2_500, 5_000, 10_000])
    bi_wait = random.choice([3, 5, 7, 14])
    issue_dt = fake.date_between(start_date="-2y", end_date="-1y")
    expiry_dt = date(issue_dt.year + 1, issue_dt.month, issue_dt.day)
    return dict(
        policy_number=policy_num, policy_type="Commercial Property Insurance",
        insured_business=biz, insured_address=addr,
        property_description=(
            f"{random.choice(['Office','Warehouse','Retail','Industrial','Mixed-Use'])} Building — "
            f"{fake.city()}, {fake.state_abbr()}"
        ),
        year_built=random.randint(1972, 2015),
        square_footage=rand_int(2_000, 45_000, 500),
        construction_type=random.choice(["Frame", "Masonry", "Fire-Resistive", "Non-Combustible"]),
        occupancy=random.choice(["Owner-Occupied", "Tenant-Occupied", "Mixed"]),
        building_coverage=bldg, contents_coverage=contents,
        business_interruption_limit=bi, bi_waiting_period_days=bi_wait,
        equipment_breakdown=equip, total_coverage=total_cov,
        annual_premium=annual_prem, monthly_installment=annual_prem // 12,
        deductible_building=ded_bldg, deductible_contents=ded_contents,
        coverage_basis="Replacement Cost Value",
        issue_date=issue_dt.strftime("%B %d, %Y"),
        expiry_date=expiry_dt.strftime("%B %d, %Y"),
        exclusions=[
            "Flood damage (separate flood policy required)",
            "Earthquake and earth movement",
            "Normal wear, tear, and maintenance issues",
            "Acts of war or terrorism",
            "Nuclear hazard",
        ],
        insurer_name=fake.company() + " Commercial Insurance Group",
        agent_name=fake.name(),
        agent_license=f"CA-{fake.bothify('######')}",
    )


# ── PDF builders ──────────────────────────────────────────────────────────────

def build_pnl_pdf(d, path):
    S = get_styles()
    W = [4.5 * inch, 2 * inch]

    def total_row(label, amount, bg=None):
        tbl = Table([[label, fmt_usd(amount)]], colWidths=W)
        style = [
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("LINEABOVE", (0, 0), (-1, 0), 1, colors.black),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]
        if bg:
            style.append(("BACKGROUND", (0, 0), (-1, -1), bg))
        tbl.setStyle(TableStyle(style))
        return tbl

    story = [
        Paragraph(d["company_name"], S["CoName"]),
        Paragraph(f"({d['ticker']})  ·  {d['industry']}", S["SubTitle"]),
        Paragraph("Consolidated Statement of Income (Profit & Loss)", S["DocTitle"]),
        Paragraph(f"Fiscal Year Ended {d['period_end']}", S["SubTitle"]),
        HRFlowable(width="100%", thickness=2, color=colors.darkblue),
        Spacer(1, 0.12 * inch),
        Paragraph("REVENUE", S["SecHdr"]),
    ]

    rev_rows = [
        ["", "Amount (USD)"],
        ["  Product Sales", fmt_usd(d["product_sales"])],
        ["  Service Revenue", fmt_usd(d["service_revenue"])],
        ["  Other Income", fmt_usd(d["other_income"])],
    ]
    t = Table(rev_rows, colWidths=W)
    t.setStyle(_fin_table_style())
    story += [t, total_row("Total Revenue", d["revenue"]), Spacer(1, 0.1 * inch)]

    story.append(Paragraph("COST OF GOODS SOLD", S["SecHdr"]))
    t = Table([["  Cost of Goods Sold", fmt_usd(d["cogs"])]], colWidths=W)
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [t, Spacer(1, 0.05 * inch)]

    gp_bg = colors.Color(0.88, 0.92, 0.88)
    story += [
        total_row("GROSS PROFIT", d["gross_profit"], bg=gp_bg),
        Paragraph(f"  Gross Profit Margin: {fmt_pct(d['gross_margin'])}", S["Body9"]),
        Spacer(1, 0.1 * inch),
        Paragraph("OPERATING EXPENSES", S["SecHdr"]),
    ]

    opex_rows = [["", "Amount (USD)"]]
    if d["rd_expense"]:
        opex_rows.append(["  Research & Development", fmt_usd(d["rd_expense"])])
    opex_rows += [
        ["  Selling, General & Administrative (SG&A)", fmt_usd(d["sga"])],
        ["  Depreciation & Amortization", fmt_usd(d["depreciation_amort"])],
        ["  Other Operating Expenses", fmt_usd(d["other_opex"])],
    ]
    t = Table(opex_rows, colWidths=W)
    t.setStyle(_fin_table_style())
    story += [t, total_row("Total Operating Expenses", d["total_opex"]), Spacer(1, 0.1 * inch)]

    ebit_bg = colors.Color(0.90, 0.90, 0.96)
    ni_bg = colors.Color(0.82, 0.92, 0.82)
    bottom = [
        ["EARNINGS BEFORE INTEREST & TAX (EBIT)", fmt_usd(d["ebit"])],
        [f"  EBIT Margin: {fmt_pct(d['ebit_margin'])}", ""],
        [f"  Interest Expense", fmt_usd(-d["interest_expense"])],
        ["EARNINGS BEFORE TAX (EBT)", fmt_usd(d["ebt"])],
        [f"  Income Tax Expense ({fmt_pct(d['tax_rate'])})", fmt_usd(-d["tax_expense"])],
        ["NET INCOME", fmt_usd(d["net_income"])],
        [f"  Net Profit Margin: {fmt_pct(d['net_margin'])}", ""],
    ]
    t = Table(bottom, colWidths=W)
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
        ("FONTNAME", (0, 5), (-1, 5), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("BACKGROUND", (0, 0), (-1, 0), ebit_bg),
        ("BACKGROUND", (0, 3), (-1, 3), ebit_bg),
        ("BACKGROUND", (0, 5), (-1, 5), ni_bg),
        ("LINEABOVE", (0, 0), (-1, 0), 2, colors.darkblue),
        ("LINEABOVE", (0, 3), (-1, 3), 0.5, colors.gray),
        ("LINEABOVE", (0, 5), (-1, 5), 1.5, colors.darkblue),
        ("LINEBELOW", (0, 5), (-1, 5), 2, colors.darkblue),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [t, Spacer(1, 0.25 * inch),
              HRFlowable(width="100%", thickness=0.5, color=colors.gray),
              Paragraph(
                  f"For demonstration purposes only. Audited by {fake.company()} CPA Firm. "
                  f"Prepared: {fake.date_this_year().strftime('%B %d, %Y')}.",
                  S["Footer8"])]
    _doc(path, story)


def build_balance_sheet_pdf(d, path):
    S = get_styles()
    W = [4.5 * inch, 2 * inch]
    blue = colors.Color(0.18, 0.28, 0.58)
    red = colors.Color(0.58, 0.18, 0.18)
    green = colors.Color(0.18, 0.48, 0.28)

    def section_table(rows, hdr_color):
        t = Table(rows, colWidths=W)
        ts = _fin_table_style()
        ts.add("BACKGROUND", (0, 0), (-1, 0), hdr_color)
        ts.add("TEXTCOLOR", (0, 0), (-1, 0), colors.white)
        ts.add("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold")
        ts.add("LINEABOVE", (0, -1), (-1, -1), 1, colors.black)
        t.setStyle(ts)
        return t

    def grand_total(label, amount, accent):
        t = Table([[label, fmt_usd(amount)]], colWidths=W)
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("BACKGROUND", (0, 0), (-1, -1), accent),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
            ("LINEABOVE", (0, 0), (-1, 0), 2, colors.black),
            ("LINEBELOW", (0, 0), (-1, 0), 2, colors.black),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        return t

    story = [
        Paragraph(d["company_name"], S["CoName"]),
        Paragraph(f"({d['ticker']})  ·  {d['industry']}", S["SubTitle"]),
        Paragraph("Consolidated Balance Sheet", S["DocTitle"]),
        Paragraph(f"As of {d['as_of_date']}", S["SubTitle"]),
        HRFlowable(width="100%", thickness=2, color=colors.darkblue),
        Spacer(1, 0.12 * inch),
        Paragraph("ASSETS", S["SecHdr"]),
        section_table([
            ["Current Assets", ""],
            ["  Cash and Cash Equivalents", fmt_usd(d["cash"])],
            ["  Accounts Receivable, Net", fmt_usd(d["accounts_receivable"])],
            ["  Inventories", fmt_usd(d["inventory"])],
            ["  Prepaid Expenses and Other", fmt_usd(d["prepaid_expenses"])],
            ["Total Current Assets", fmt_usd(d["total_current_assets"])],
        ], blue),
        Spacer(1, 0.08 * inch),
        section_table([
            ["Non-Current Assets", ""],
            ["  Property, Plant & Equipment (Gross)", fmt_usd(d["ppe_gross"])],
            ["  Accumulated Depreciation", fmt_usd(-d["accumulated_depreciation"])],
            ["  Property, Plant & Equipment, Net", fmt_usd(d["ppe_net"])],
            ["  Intangible Assets and Goodwill", fmt_usd(d["intangibles"])],
            ["  Other Non-Current Assets", fmt_usd(d["other_noncurrent_assets"])],
            ["Total Non-Current Assets", fmt_usd(d["total_noncurrent_assets"])],
        ], blue),
        Spacer(1, 0.05 * inch),
        grand_total("TOTAL ASSETS", d["total_assets"], blue),
        Spacer(1, 0.15 * inch),
        Paragraph("LIABILITIES", S["SecHdr"]),
        section_table([
            ["Current Liabilities", ""],
            ["  Accounts Payable", fmt_usd(d["accounts_payable"])],
            ["  Short-Term Debt & Current Portion of LTD", fmt_usd(d["short_term_debt"])],
            ["  Accrued Liabilities", fmt_usd(d["accrued_liabilities"])],
            ["Total Current Liabilities", fmt_usd(d["total_current_liabilities"])],
        ], red),
        Spacer(1, 0.08 * inch),
        section_table([
            ["Non-Current Liabilities", ""],
            ["  Long-Term Debt", fmt_usd(d["long_term_debt"])],
            ["  Deferred Tax Liabilities", fmt_usd(d["deferred_tax_liability"])],
            ["  Other Non-Current Liabilities", fmt_usd(d["other_noncurrent_liabilities"])],
            ["Total Non-Current Liabilities", fmt_usd(d["total_noncurrent_liabilities"])],
        ], red),
        Spacer(1, 0.05 * inch),
        grand_total("TOTAL LIABILITIES", d["total_liabilities"], red),
        Spacer(1, 0.15 * inch),
        Paragraph("SHAREHOLDERS' EQUITY", S["SecHdr"]),
        section_table([
            ["Shareholders' Equity", ""],
            ["  Common Stock", fmt_usd(d["common_stock"])],
            ["  Additional Paid-In Capital", fmt_usd(d["additional_paid_in_capital"])],
            ["  Retained Earnings", fmt_usd(d["retained_earnings"])],
            ["Total Shareholders' Equity", fmt_usd(d["total_equity"])],
        ], green),
        Spacer(1, 0.05 * inch),
        grand_total("TOTAL LIABILITIES AND SHAREHOLDERS' EQUITY",
                    d["total_liabilities_and_equity"], blue),
        Spacer(1, 0.12 * inch),
        Paragraph(
            f"Current Ratio: {d['current_ratio']:.2f}x  |  "
            f"Debt-to-Equity Ratio: {d['debt_to_equity']:.2f}x",
            S["Body9"]),
        Spacer(1, 0.2 * inch),
        HRFlowable(width="100%", thickness=0.5, color=colors.gray),
        Paragraph(
            f"For demonstration purposes only. Prepared by {fake.company()} Accounting Group. "
            f"Report Date: {fake.date_this_year().strftime('%B %d, %Y')}.",
            S["Footer8"]),
    ]
    _doc(path, story)


def build_cash_flow_pdf(d, path):
    S = get_styles()
    W = [4.5 * inch, 2 * inch]

    def cf_section(title, rows, total_label, total_val, bg):
        story_part = [Paragraph(title, S["SecHdr"])]
        t = Table(rows, colWidths=W)
        t.setStyle(_fin_table_style())
        story_part.append(t)
        tot = Table([[total_label, fmt_usd(total_val)]], colWidths=W)
        tot.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("LINEABOVE", (0, 0), (-1, 0), 1, colors.black),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        story_part += [tot, Spacer(1, 0.1 * inch)]
        return story_part

    ops_bg = colors.Color(0.88, 0.94, 0.88)
    inv_bg = colors.Color(0.94, 0.88, 0.88)
    fin_bg = colors.Color(0.88, 0.90, 0.96)

    story = [
        Paragraph(d["company_name"], S["CoName"]),
        Paragraph(f"({d['ticker']})  ·  {d['industry']}", S["SubTitle"]),
        Paragraph("Consolidated Statement of Cash Flows", S["DocTitle"]),
        Paragraph(f"For the Year Ended {d['period_end']}", S["SubTitle"]),
        Paragraph("(Indirect Method — all amounts in USD)", S["SubTitle"]),
        HRFlowable(width="100%", thickness=2, color=colors.darkblue),
        Spacer(1, 0.12 * inch),
    ]

    story += cf_section("OPERATING ACTIVITIES", [
        ["", "Amount (USD)"],
        ["  Net Income", fmt_usd(d["net_income"])],
        ["  Depreciation & Amortization", fmt_usd(d["depreciation"])],
        ["  (Increase) / Decrease in Accounts Receivable", fmt_usd(-d["ar_change"])],
        ["  (Increase) / Decrease in Inventories", fmt_usd(-d["inventory_change"])],
        ["  Increase / (Decrease) in Accounts Payable", fmt_usd(d["ap_change"])],
        ["  Other Working Capital Changes", fmt_usd(d["other_working_capital"])],
    ], "Net Cash Provided by Operating Activities", d["net_cash_from_operations"], ops_bg)

    story += cf_section("INVESTING ACTIVITIES", [
        ["", "Amount (USD)"],
        ["  Capital Expenditures", fmt_usd(d["capex"])],
        ["  Acquisitions, Net of Cash Acquired", fmt_usd(d["acquisitions"])],
        ["  Proceeds from Asset Disposals", fmt_usd(d["asset_sales_proceeds"])],
    ], "Net Cash Used in Investing Activities", d["net_cash_from_investing"], inv_bg)

    story += cf_section("FINANCING ACTIVITIES", [
        ["", "Amount (USD)"],
        ["  Repayment of Long-Term Debt", fmt_usd(d["debt_repayments"])],
        ["  Dividends Paid to Shareholders", fmt_usd(d["dividends_paid"])],
        ["  Share Repurchases (Buybacks)", fmt_usd(d["share_buybacks"])],
    ], "Net Cash Used in Financing Activities", d["net_cash_from_financing"], fin_bg)

    summary = [
        ["NET INCREASE / (DECREASE) IN CASH", fmt_usd(d["net_change_in_cash"])],
        ["Cash and Equivalents — Beginning of Year", fmt_usd(d["beginning_cash"])],
        ["CASH AND EQUIVALENTS — END OF YEAR", fmt_usd(d["ending_cash"])],
    ]
    t = Table(summary, colWidths=W)
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("BACKGROUND", (0, 2), (-1, 2), colors.Color(0.80, 0.86, 0.96)),
        ("LINEABOVE", (0, 0), (-1, 0), 2, colors.darkblue),
        ("LINEBELOW", (0, 2), (-1, 2), 2, colors.darkblue),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [t, Spacer(1, 0.25 * inch),
              HRFlowable(width="100%", thickness=0.5, color=colors.gray),
              Paragraph(
                  f"For demonstration purposes only. Indirect method used. "
                  f"Prepared: {fake.date_this_year().strftime('%B %d, %Y')}.",
                  S["Footer8"])]
    _doc(path, story)


def build_life_insurance_pdf(d, path):
    S = get_styles()
    hdr_blue = colors.Color(0.18, 0.28, 0.56)
    W2 = [2.5 * inch, 4.0 * inch]

    def info_table(rows):
        t = Table(rows, colWidths=W2)
        t.setStyle(_hdr_table_style(hdr_blue))
        return t

    story = [
        Paragraph(d["insurer_name"], S["CoName"]),
        Paragraph("LIFE INSURANCE POLICY", S["DocTitle"]),
        Paragraph(f"Policy Number: {d['policy_number']}", S["SubTitle"]),
        HRFlowable(width="100%", thickness=2, color=hdr_blue),
        Spacer(1, 0.12 * inch),
        Paragraph("POLICY SUMMARY", S["SecHdr"]),
        info_table([
            ["Field", "Details"],
            ["Policy Type", d["policy_type"]],
            ["Policy Number", d["policy_number"]],
            ["Issue Date", d["issue_date"]],
            ["Expiry Date", d["expiry_date"]],
            ["Policy Term", f"{d['term_years']} Years"],
            ["Coverage Amount (Death Benefit)", fmt_usd(d["coverage_amount"])],
            ["Annual Premium", fmt_usd(d["annual_premium"])],
            ["Monthly Premium", fmt_usd(d["monthly_premium"])],
            ["Payment Frequency", "Monthly"],
        ]),
        Spacer(1, 0.12 * inch),
        Paragraph("INSURED INFORMATION", S["SecHdr"]),
        info_table([
            ["Field", "Details"],
            ["Full Name", d["insured_name"]],
            ["Date of Birth", d["date_of_birth"]],
            ["Gender", d["gender"]],
            ["Occupation", d["occupation"]],
        ]),
        Spacer(1, 0.12 * inch),
        Paragraph("BENEFICIARY DESIGNATIONS", S["SecHdr"]),
    ]

    bene_t = Table(
        [
            ["Type", "Name", "Relationship", "Share"],
            ["Primary", d["primary_beneficiary"], d["primary_relationship"], "100%"],
            ["Secondary (Contingent)", d["secondary_beneficiary"], d["secondary_relationship"], "100%"],
        ],
        colWidths=[1.5 * inch, 2.5 * inch, 1.5 * inch, 1.0 * inch],
    )
    bene_t.setStyle(_hdr_table_style(hdr_blue))
    story += [bene_t, Spacer(1, 0.12 * inch)]

    story.append(Paragraph("POLICY RIDERS AND ENDORSEMENTS", S["SecHdr"]))
    for r in d["riders"]:
        story.append(Paragraph(f"• {r}", S["Body9"]))
    story.append(Spacer(1, 0.12 * inch))

    story.append(Paragraph("EXCLUSIONS AND LIMITATIONS", S["SecHdr"]))
    for e in d["exclusions"]:
        story.append(Paragraph(f"• {e}", S["Body9"]))
    story.append(Spacer(1, 0.12 * inch))

    story.append(Paragraph("CLAIMS PROCEDURE", S["SecHdr"]))
    story.append(Paragraph(
        "To file a claim, the beneficiary must submit: (1) Completed claim form signed by beneficiary, "
        "(2) Certified copy of the death certificate issued by civil authority, "
        "(3) Original policy document or affidavit of loss. "
        f"Claims must be submitted within 90 days of the insured's death. "
        f"Contact the claims department at claims@{fake.domain_name()} "
        f"or call 1-800-{fake.numerify('###-####')}.",
        S["Body9"]))
    story += [
        Spacer(1, 0.2 * inch),
        HRFlowable(width="100%", thickness=0.5, color=colors.gray),
        Paragraph(
            f"Specimen policy — not a valid insurance contract. "
            f"Licensed Agent: {d['agent_name']} | License #: {d['agent_license']}",
            S["Footer8"]),
    ]
    _doc(path, story)


def build_commercial_property_pdf(d, path):
    S = get_styles()
    hdr_green = colors.Color(0.12, 0.38, 0.22)
    W2 = [2.5 * inch, 4.0 * inch]

    def info_table(rows):
        t = Table(rows, colWidths=W2)
        t.setStyle(_hdr_table_style(hdr_green))
        return t

    story = [
        Paragraph(d["insurer_name"], S["CoName"]),
        Paragraph("COMMERCIAL PROPERTY INSURANCE POLICY", S["DocTitle"]),
        Paragraph(f"Policy Number: {d['policy_number']}", S["SubTitle"]),
        HRFlowable(width="100%", thickness=2, color=hdr_green),
        Spacer(1, 0.12 * inch),
        Paragraph("POLICY PERIOD AND PREMIUM", S["SecHdr"]),
        info_table([
            ["Field", "Details"],
            ["Policy Number", d["policy_number"]],
            ["Policy Type", d["policy_type"]],
            ["Effective Date", d["issue_date"]],
            ["Expiration Date", d["expiry_date"]],
            ["Annual Premium", fmt_usd(d["annual_premium"])],
            ["Monthly Installment", fmt_usd(d["monthly_installment"])],
            ["Payment Frequency", "Annual"],
        ]),
        Spacer(1, 0.12 * inch),
        Paragraph("NAMED INSURED AND PROPERTY", S["SecHdr"]),
        info_table([
            ["Field", "Details"],
            ["Insured Business", d["insured_business"]],
            ["Business Address", d["insured_address"]],
            ["Property Description", d["property_description"]],
            ["Year Built", str(d["year_built"])],
            ["Square Footage", f"{d['square_footage']:,} sq ft"],
            ["Construction Type", d["construction_type"]],
            ["Occupancy", d["occupancy"]],
            ["Coverage Basis", d["coverage_basis"]],
        ]),
        Spacer(1, 0.12 * inch),
        Paragraph("COVERAGE SCHEDULE", S["SecHdr"]),
    ]

    cov_t = Table(
        [
            ["Coverage Type", "Limit / Amount", "Deductible"],
            ["Building — Replacement Cost",
             fmt_usd(d["building_coverage"]), fmt_usd(d["deductible_building"])],
            ["Business Personal Property (Contents)",
             fmt_usd(d["contents_coverage"]), fmt_usd(d["deductible_contents"])],
            ["Business Interruption / Loss of Income",
             fmt_usd(d["business_interruption_limit"]),
             f"{d['bi_waiting_period_days']}-Day Waiting Period"],
            ["Equipment Breakdown", fmt_usd(d["equipment_breakdown"]), "$1,000"],
            ["TOTAL POLICY LIMIT", fmt_usd(d["total_coverage"]), "—"],
        ],
        colWidths=[2.8 * inch, 2.0 * inch, 1.7 * inch],
    )
    ts = _hdr_table_style(hdr_green)
    ts.add("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold")
    ts.add("BACKGROUND", (0, -1), (-1, -1), colors.Color(0.85, 0.94, 0.87))
    ts.add("LINEABOVE", (0, -1), (-1, -1), 1.5, hdr_green)
    ts.add("ALIGN", (1, 0), (2, -1), "RIGHT")
    cov_t.setStyle(ts)
    story += [cov_t, Spacer(1, 0.12 * inch)]

    story.append(Paragraph("POLICY EXCLUSIONS", S["SecHdr"]))
    for e in d["exclusions"]:
        story.append(Paragraph(f"• {e}", S["Body9"]))
    story += [
        Spacer(1, 0.2 * inch),
        HRFlowable(width="100%", thickness=0.5, color=colors.gray),
        Paragraph(
            f"Specimen policy — not a valid insurance contract. "
            f"Licensed Agent: {d['agent_name']} | License #: {d['agent_license']}",
            S["Footer8"]),
    ]
    _doc(path, story)


# ── Golden Q&A builder ────────────────────────────────────────────────────────

def build_golden_qa(pnl_docs, bs_docs, cf_docs, life_ins, comm_prop):
    pairs = []
    n = 1

    def qa(doc_file, doc_type, question, answer, ans_type, hint):
        nonlocal n
        pairs.append({
            "id": f"q{n:03d}",
            "document": doc_file,
            "document_type": doc_type,
            "question": question,
            "ground_truth": answer,
            "answer_type": ans_type,
            "context_hint": hint,
        })
        n += 1

    # P&L — 9 questions (3 per company)
    for rec in pnl_docs:
        d, f = rec["data"], rec["filename"]
        qa(f, "pnl_statement",
           f"What was the total revenue of {d['company_name']} for fiscal year {d['fiscal_year']}?",
           fmt_usd(d["revenue"]), "extraction", "Total Revenue row in REVENUE section")
        qa(f, "pnl_statement",
           f"What was the net income reported by {d['company_name']} for the year ended {d['period_end']}?",
           fmt_usd(d["net_income"]), "extraction", "NET INCOME row at the bottom of the statement")
        qa(f, "pnl_statement",
           f"What was the gross profit margin percentage for {d['company_name']} in fiscal year {d['fiscal_year']}?",
           fmt_pct(d["gross_margin"]), "reasoning", "Gross Profit Margin shown under GROSS PROFIT")

    # Balance sheet — 9 questions (3 per company)
    for rec in bs_docs:
        d, f = rec["data"], rec["filename"]
        qa(f, "balance_sheet",
           f"What were the total assets of {d['company_name']} as of {d['as_of_date']}?",
           fmt_usd(d["total_assets"]), "extraction", "TOTAL ASSETS grand-total row")
        qa(f, "balance_sheet",
           f"What was the total shareholders' equity for {d['company_name']} as of December 31, {d['fiscal_year']}?",
           fmt_usd(d["total_equity"]), "extraction",
           "Total Shareholders' Equity row in SHAREHOLDERS' EQUITY section")
        qa(f, "balance_sheet",
           f"What was {d['company_name']}'s current ratio as of {d['as_of_date']}?",
           f"{d['current_ratio']:.2f}x", "reasoning",
           "Current ratio shown in financial ratios at bottom of balance sheet")

    # Cash flow — 6 questions (3 per company)
    for rec in cf_docs:
        d, f = rec["data"], rec["filename"]
        qa(f, "cash_flow_statement",
           f"What was the net cash provided by operating activities for {d['company_name']} in {d['fiscal_year']}?",
           fmt_usd(d["net_cash_from_operations"]), "extraction",
           "Net Cash Provided by Operating Activities in OPERATING ACTIVITIES section")
        qa(f, "cash_flow_statement",
           f"What were the capital expenditures for {d['company_name']} in fiscal year {d['fiscal_year']}?",
           fmt_usd(d["capex"]), "extraction",
           "Capital Expenditures row in INVESTING ACTIVITIES section")
        qa(f, "cash_flow_statement",
           f"What was the ending cash balance for {d['company_name']} at the end of {d['fiscal_year']}?",
           fmt_usd(d["ending_cash"]), "extraction",
           "CASH AND EQUIVALENTS — END OF YEAR row in the cash flow summary")

    # Life insurance — 3 questions
    d, f = life_ins["data"], life_ins["filename"]
    qa(f, "life_insurance",
       f"What is the total coverage amount (death benefit) of the life insurance policy for {d['insured_name']}?",
       fmt_usd(d["coverage_amount"]), "extraction",
       "Coverage Amount (Death Benefit) in POLICY SUMMARY table")
    qa(f, "life_insurance",
       f"What is the annual premium for {d['insured_name']}'s life insurance policy?",
       fmt_usd(d["annual_premium"]), "extraction",
       "Annual Premium in POLICY SUMMARY table")
    qa(f, "life_insurance",
       f"Who is listed as the primary beneficiary in the life insurance policy for {d['insured_name']}?",
       f"{d['primary_beneficiary']} ({d['primary_relationship']})", "extraction",
       "Primary row in BENEFICIARY DESIGNATIONS section")

    # Commercial property — 3 questions
    d, f = comm_prop["data"], comm_prop["filename"]
    qa(f, "commercial_property_insurance",
       f"What is the building replacement cost coverage amount in the commercial property policy for {d['insured_business']}?",
       fmt_usd(d["building_coverage"]), "extraction",
       "Building — Replacement Cost row in COVERAGE SCHEDULE")
    qa(f, "commercial_property_insurance",
       f"What is the annual premium for {d['insured_business']}'s commercial property insurance policy?",
       fmt_usd(d["annual_premium"]), "extraction",
       "Annual Premium in POLICY PERIOD AND PREMIUM table")
    qa(f, "commercial_property_insurance",
       f"What is the waiting period deductible for business interruption coverage in {d['insured_business']}'s policy?",
       f"{d['bi_waiting_period_days']} days", "extraction",
       "Business Interruption row in COVERAGE SCHEDULE — Deductible column")

    extraction_count = sum(1 for q in pairs if q["answer_type"] == "extraction")
    reasoning_count = sum(1 for q in pairs if q["answer_type"] == "reasoning")

    return {
        "metadata": {
            "version": "1.0",
            "created_date": date.today().isoformat(),
            "total_questions": len(pairs),
            "description": "Golden Q&A pairs for evaluating financial document RAG pipeline (RAGAS-compatible)",
            "answer_types": {"extraction": extraction_count, "reasoning": reasoning_count},
            "documents_covered": {
                "pnl_statements": len(pnl_docs),
                "balance_sheets": len(bs_docs),
                "cash_flow_statements": len(cf_docs),
                "life_insurance_policies": 1,
                "commercial_property_policies": 1,
            },
        },
        "questions": pairs,
    }


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Generating synthetic financial documents...\n")

    companies = [
        {"name": fake.company() + " Technologies", "ticker": "TXNV", "industry": "Technology"},
        {"name": fake.company() + " Retail Group",  "ticker": "RGRP", "industry": "Retail"},
        {"name": fake.company() + " Manufacturing", "ticker": "MFCI", "industry": "Manufacturing"},
    ]

    pnl_docs, bs_docs, cf_docs = [], [], []

    # P&L statements (3)
    for co in companies:
        data = gen_pnl(co["name"], co["ticker"], co["industry"], FISCAL_YEAR)
        fname = f"pnl_{co['ticker'].lower()}_{FISCAL_YEAR}.pdf"
        build_pnl_pdf(data, OUTPUT_DIR / fname)
        pnl_docs.append({"data": data, "filename": fname})
        print(f"  [P&L]           {fname}")

    # Balance sheets (3 — same companies)
    for co in companies:
        data = gen_balance_sheet(co["name"], co["ticker"], co["industry"], FISCAL_YEAR)
        fname = f"balance_sheet_{co['ticker'].lower()}_{FISCAL_YEAR}.pdf"
        build_balance_sheet_pdf(data, OUTPUT_DIR / fname)
        bs_docs.append({"data": data, "filename": fname})
        print(f"  [Balance Sheet] {fname}")

    # Cash flow statements (2 — first two companies, uses P&L net income)
    for i, co in enumerate(companies[:2]):
        ni = pnl_docs[i]["data"]["net_income"]
        data = gen_cash_flow(co["name"], co["ticker"], co["industry"], FISCAL_YEAR, ni)
        fname = f"cash_flow_{co['ticker'].lower()}_{FISCAL_YEAR}.pdf"
        build_cash_flow_pdf(data, OUTPUT_DIR / fname)
        cf_docs.append({"data": data, "filename": fname})
        print(f"  [Cash Flow]     {fname}")

    # Life insurance policy
    life_data = gen_life_insurance()
    life_fname = "life_insurance_policy_001.pdf"
    build_life_insurance_pdf(life_data, OUTPUT_DIR / life_fname)
    life_ins = {"data": life_data, "filename": life_fname}
    print(f"  [Life Ins]      {life_fname}")

    # Commercial property policy
    cp_data = gen_commercial_property()
    cp_fname = "commercial_property_policy_001.pdf"
    build_commercial_property_pdf(cp_data, OUTPUT_DIR / cp_fname)
    comm_prop = {"data": cp_data, "filename": cp_fname}
    print(f"  [Comm. Prop]    {cp_fname}")

    # Golden Q&A pairs
    golden = build_golden_qa(pnl_docs, bs_docs, cf_docs, life_ins, comm_prop)
    qa_path = EVAL_DIR / "golden_qa.json"
    with open(qa_path, "w") as fh:
        json.dump(golden, fh, indent=2)

    total_pdfs = len(pnl_docs) + len(bs_docs) + len(cf_docs) + 2
    print(f"\nDone!")
    print(f"  PDFs generated : {total_pdfs}  →  {OUTPUT_DIR}/")
    print(f"  Q&A pairs      : {golden['metadata']['total_questions']}  →  {qa_path}")
    print(f"  Extraction Qs  : {golden['metadata']['answer_types']['extraction']}")
    print(f"  Reasoning Qs   : {golden['metadata']['answer_types']['reasoning']}")


if __name__ == "__main__":
    main()
