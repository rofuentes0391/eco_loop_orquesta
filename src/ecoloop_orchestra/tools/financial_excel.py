from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ecoloop_orchestra.core.types import Artifact, ArtifactType


# -------------------------
# Small helpers
# -------------------------

def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def _mk_artifact_id() -> str:
    # Must match regex a-\d{4,}
    return f"a-{int(time.time())}"


def _safe_float(x: Any, default: float) -> float:
    try:
        if x is None:
            return default
        return float(x)
    except Exception:
        return default


def _safe_int(x: Any, default: int) -> int:
    try:
        if x is None:
            return default
        return int(x)
    except Exception:
        return default


def _ensure_dir(p: str) -> Path:
    path = Path(p)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _sanitize_filename(name: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_", " ") else "_" for ch in (name or "").strip())
    safe = safe.replace("  ", " ")
    return (safe[:120] if safe else "financial_model").strip().replace(" ", "_")


def _style_header(cell) -> None:
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="1F4E79")
    cell.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)
    thin = Side(style="thin", color="9E9E9E")
    cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)


def _style_label(cell) -> None:
    cell.font = Font(bold=True)
    cell.alignment = Alignment(vertical="center", horizontal="left")


def _style_money(cell) -> None:
    # Generic money format; user can change to CLP/USD as needed
    cell.number_format = '#,##0.00'


def _style_percent(cell) -> None:
    cell.number_format = "0.00%"


def _set_col_width(ws, col: int, width: float) -> None:
    ws.column_dimensions[get_column_letter(col)].width = width


# -------------------------
# Main tool function
# -------------------------

def build_financial_model(inputs: Dict[str, Any]) -> Artifact:
    """
    Genera un Excel (.xlsx) con:
      - Inputs
      - Cashflow
      - Metrics
      - Sensitivity

    Retorna Artifact (core/types.py) con ruta del archivo generado.

    Inputs esperados (todos opcionales; se aplican defaults):
      - output_dir: str (default "out")
      - filename: str (opcional)
      - project_id: str (opcional)
      - currency: str (opcional, solo etiqueta)
      - horizon_years: int (default 10)
      - discount_rate: float (default 0.12)  # decimal, ej 0.12
      - tax_rate: float (default 0.27)
      - capex: float (default 0)
      - revenue_year1: float (default 0)
      - opex_year1: float (default 0)
      - revenue_growth: float (default 0.00)
      - opex_growth: float (default 0.00)
      - depreciation_years: int (default 5)
      - maintenance_capex_annual: float (default 0)
      - terminal_value: float (default 0)  # se suma en el último año como ingreso adicional

    Nota sobre sensibilidad:
      - Sensitivity incluye:
         A) VAN vs tasa descuento (exacto sobre cashflows base)
         B) VAN vs multiplicador de FCF operacional (aprox: escala FCF años 1..N, capex año 0 fijo)
    """
    inputs = dict(inputs or {})

    output_dir = str(inputs.get("output_dir") or "out")
    _ensure_dir(output_dir)

    project_id = str(inputs.get("project_id") or "eco-loop").strip()
    currency = str(inputs.get("currency") or "CLP").strip()

    horizon_years = _safe_int(inputs.get("horizon_years"), 10)
    horizon_years = max(1, min(horizon_years, 50))  # keep reasonable

    discount_rate = _safe_float(inputs.get("discount_rate"), 0.12)
    tax_rate = _safe_float(inputs.get("tax_rate"), 0.27)

    capex = _safe_float(inputs.get("capex"), 0.0)
    revenue_y1 = _safe_float(inputs.get("revenue_year1"), 0.0)
    opex_y1 = _safe_float(inputs.get("opex_year1"), 0.0)

    revenue_growth = _safe_float(inputs.get("revenue_growth"), 0.0)
    opex_growth = _safe_float(inputs.get("opex_growth"), 0.0)

    depreciation_years = _safe_int(inputs.get("depreciation_years"), 5)
    depreciation_years = max(1, min(depreciation_years, 30))

    maintenance_capex_annual = _safe_float(inputs.get("maintenance_capex_annual"), 0.0)
    terminal_value = _safe_float(inputs.get("terminal_value"), 0.0)

    # Filename
    filename = inputs.get("filename")
    if not filename:
        base = _sanitize_filename(f"financial_{project_id}")
        filename = f"{base}_{int(time.time())}.xlsx"
    if not str(filename).lower().endswith(".xlsx"):
        filename = f"{filename}.xlsx"

    out_path = (Path(output_dir) / filename).resolve()

    # -------------------------
    # Workbook + styles
    # -------------------------
    wb = Workbook()
    # default sheet -> rename to Inputs
    ws_inputs = wb.active
    ws_inputs.title = "Inputs"
    ws_cf = wb.create_sheet("Cashflow")
    ws_metrics = wb.create_sheet("Metrics")
    ws_sens = wb.create_sheet("Sensitivity")

    # =========================
    # Inputs sheet
    # =========================
    ws_inputs["A1"] = "Financial Model Inputs"
    ws_inputs["A1"].font = Font(bold=True, size=16)
    ws_inputs["A2"] = "Edita SOLO la columna 'Value'."
    ws_inputs["A2"].font = Font(italic=True, color="555555")

    headers = ["Key", "Value", "Notes"]
    for j, h in enumerate(headers, start=1):
        c = ws_inputs.cell(row=4, column=j, value=h)
        _style_header(c)

    rows = [
        ("project_id", project_id, "Identificador del proyecto"),
        ("currency", currency, "Etiqueta de moneda (no afecta fórmulas)"),
        ("horizon_years", horizon_years, "Horizonte en años (1..50)"),
        ("discount_rate", discount_rate, "Tasa descuento (decimal). Ej: 0.12 = 12%"),
        ("tax_rate", tax_rate, "Impuesto (decimal). Ej: 0.27 = 27%"),
        ("capex", capex, "CAPEX (año 0), valor positivo (se resta en cashflow)"),
        ("revenue_year1", revenue_y1, "Ingresos año 1"),
        ("opex_year1", opex_y1, "OPEX año 1"),
        ("revenue_growth", revenue_growth, "Crecimiento anual ingresos (decimal)"),
        ("opex_growth", opex_growth, "Crecimiento anual OPEX (decimal)"),
        ("depreciation_years", depreciation_years, "Años de depreciación lineal (>=1)"),
        ("maintenance_capex_annual", maintenance_capex_annual, "CAPEX anual de mantención (años 1..N)"),
        ("terminal_value", terminal_value, "Valor terminal (se suma en último año)"),
    ]

    key_to_cell: Dict[str, str] = {}
    start_row = 5
    for i, (k, v, note) in enumerate(rows):
        r = start_row + i
        ws_inputs.cell(row=r, column=1, value=k)
        ws_inputs.cell(row=r, column=2, value=v)
        ws_inputs.cell(row=r, column=3, value=note)

        _style_label(ws_inputs.cell(row=r, column=1))

        # formats
        if k in {"discount_rate", "tax_rate", "revenue_growth", "opex_growth"}:
            _style_percent(ws_inputs.cell(row=r, column=2))
        if k in {"capex", "revenue_year1", "opex_year1", "maintenance_capex_annual", "terminal_value"}:
            _style_money(ws_inputs.cell(row=r, column=2))

        key_to_cell[k] = f"Inputs!{ws_inputs.cell(row=r, column=2).coordinate}"

    _set_col_width(ws_inputs, 1, 28)
    _set_col_width(ws_inputs, 2, 20)
    _set_col_width(ws_inputs, 3, 60)
    ws_inputs.freeze_panes = "A5"

    # =========================
    # Cashflow sheet
    # =========================
    ws_cf["A1"] = "Cashflow (Free Cash Flow)"
    ws_cf["A1"].font = Font(bold=True, size=16)

    ws_cf["A2"] = "Modelo base: EBITDA - impuestos + depreciación - CAPEX. (Impuesto = MAX(0, EBIT * tax_rate))"
    ws_cf["A2"].font = Font(italic=True, color="555555")

    cf_headers = [
        "Year",
        "Revenue",
        "Opex",
        "EBITDA",
        "Depreciation",
        "EBIT",
        "Taxes",
        "Net Income",
        "+Depreciation",
        "-Capex",
        "Free Cash Flow",
        "Discount Factor",
        "Present Value",
        "Cumulative FCF",
    ]
    header_row = 4
    for j, h in enumerate(cf_headers, start=1):
        c = ws_cf.cell(row=header_row, column=j, value=h)
        _style_header(c)

    # Column indexes for readability
    COL_YEAR = 1
    COL_REV = 2
    COL_OPEX = 3
    COL_EBITDA = 4
    COL_DEP = 5
    COL_EBIT = 6
    COL_TAX = 7
    COL_NI = 8
    COL_ADD_DEP = 9
    COL_CAPEX = 10
    COL_FCF = 11
    COL_DF = 12
    COL_PV = 13
    COL_CUM = 14

    # years from 0..N
    first_data_row = header_row + 1
    last_data_row = first_data_row + horizon_years  # includes year 0

    disc_rate_cell = key_to_cell["discount_rate"]
    tax_rate_cell = key_to_cell["tax_rate"]
    capex_cell = key_to_cell["capex"]
    rev_y1_cell = key_to_cell["revenue_year1"]
    opex_y1_cell = key_to_cell["opex_year1"]
    rev_g_cell = key_to_cell["revenue_growth"]
    opex_g_cell = key_to_cell["opex_growth"]
    dep_years_cell = key_to_cell["depreciation_years"]
    maint_capex_cell = key_to_cell["maintenance_capex_annual"]
    terminal_value_cell = key_to_cell["terminal_value"]

    # Row for Year 0
    r0 = first_data_row
    ws_cf.cell(row=r0, column=COL_YEAR, value=0)
    ws_cf.cell(row=r0, column=COL_REV, value=0.0)
    ws_cf.cell(row=r0, column=COL_OPEX, value=0.0)

    # EBITDA, Dep, EBIT, Taxes, NI
    ws_cf.cell(row=r0, column=COL_EBITDA, value=f"=B{r0}-C{r0}")
    ws_cf.cell(row=r0, column=COL_DEP, value=0.0)
    ws_cf.cell(row=r0, column=COL_EBIT, value=f"=D{r0}-E{r0}")
    ws_cf.cell(row=r0, column=COL_TAX, value=f"=MAX(0,F{r0}*{tax_rate_cell})")
    ws_cf.cell(row=r0, column=COL_NI, value=f"=F{r0}-G{r0}")
    ws_cf.cell(row=r0, column=COL_ADD_DEP, value=f"=E{r0}")

    # Capex in year 0 is negative cashflow
    ws_cf.cell(row=r0, column=COL_CAPEX, value=f"=-{capex_cell}")
    ws_cf.cell(row=r0, column=COL_FCF, value=f"=H{r0}+I{r0}+J{r0}")

    # Discount factor and PV
    ws_cf.cell(row=r0, column=COL_DF, value=1.0)
    ws_cf.cell(row=r0, column=COL_PV, value=f"=K{r0}*L{r0}")
    ws_cf.cell(row=r0, column=COL_CUM, value=f"=K{r0}")

    # Years 1..N
    for year in range(1, horizon_years + 1):
        r = first_data_row + year
        ws_cf.cell(row=r, column=COL_YEAR, value=year)

        # Revenue: revenue_year1 * (1+growth)^(year-1)
        ws_cf.cell(row=r, column=COL_REV, value=f"={rev_y1_cell}*(1+{rev_g_cell})^{year-1}")

        # Opex: opex_year1 * (1+growth)^(year-1)
        ws_cf.cell(row=r, column=COL_OPEX, value=f"={opex_y1_cell}*(1+{opex_g_cell})^{year-1}")

        ws_cf.cell(row=r, column=COL_EBITDA, value=f"=B{r}-C{r}")

        # Depreciation: capex / depreciation_years for years <= depreciation_years
        ws_cf.cell(row=r, column=COL_DEP, value=f"=IF(A{r}<={dep_years_cell},{capex_cell}/{dep_years_cell},0)")

        ws_cf.cell(row=r, column=COL_EBIT, value=f"=D{r}-E{r}")

        # Taxes: MAX(0, EBIT*tax_rate)
        ws_cf.cell(row=r, column=COL_TAX, value=f"=MAX(0,F{r}*{tax_rate_cell})")

        ws_cf.cell(row=r, column=COL_NI, value=f"=F{r}-G{r}")
        ws_cf.cell(row=r, column=COL_ADD_DEP, value=f"=E{r}")

        # Capex: maintenance capex each year (negative)
        # plus terminal value in last year (positive), added into capex column as net
        if year == horizon_years:
            ws_cf.cell(row=r, column=COL_CAPEX, value=f"=-{maint_capex_cell}+{terminal_value_cell}")
        else:
            ws_cf.cell(row=r, column=COL_CAPEX, value=f"=-{maint_capex_cell}")

        ws_cf.cell(row=r, column=COL_FCF, value=f"=H{r}+I{r}+J{r}")

        # Discount factor: 1/(1+rate)^year
        ws_cf.cell(row=r, column=COL_DF, value=f"=1/(1+{disc_rate_cell})^A{r}")
        ws_cf.cell(row=r, column=COL_PV, value=f"=K{r}*L{r}")
        ws_cf.cell(row=r, column=COL_CUM, value=f"=N{r-1}+K{r}")

    # Formatting columns
    for r in range(first_data_row, last_data_row + 1):
        _style_money(ws_cf.cell(row=r, column=COL_REV))
        _style_money(ws_cf.cell(row=r, column=COL_OPEX))
        _style_money(ws_cf.cell(row=r, column=COL_EBITDA))
        _style_money(ws_cf.cell(row=r, column=COL_DEP))
        _style_money(ws_cf.cell(row=r, column=COL_EBIT))
        _style_money(ws_cf.cell(row=r, column=COL_TAX))
        _style_money(ws_cf.cell(row=r, column=COL_NI))
        _style_money(ws_cf.cell(row=r, column=COL_ADD_DEP))
        _style_money(ws_cf.cell(row=r, column=COL_CAPEX))
        _style_money(ws_cf.cell(row=r, column=COL_FCF))
        _style_percent(ws_cf.cell(row=r, column=COL_DF))
        _style_money(ws_cf.cell(row=r, column=COL_PV))
        _style_money(ws_cf.cell(row=r, column=COL_CUM))

    widths = {
        COL_YEAR: 8,
        COL_REV: 16,
        COL_OPEX: 16,
        COL_EBITDA: 16,
        COL_DEP: 16,
        COL_EBIT: 16,
        COL_TAX: 16,
        COL_NI: 16,
        COL_ADD_DEP: 16,
        COL_CAPEX: 16,
        COL_FCF: 18,
        COL_DF: 14,
        COL_PV: 16,
        COL_CUM: 18,
    }
    for col, w in widths.items():
        _set_col_width(ws_cf, col, w)

    ws_cf.freeze_panes = f"A{first_data_row}"

    # =========================
    # Metrics sheet
    # =========================
    ws_metrics["A1"] = "Metrics"
    ws_metrics["A1"].font = Font(bold=True, size=16)
    ws_metrics["A2"] = "VAN (NPV) y TIR (IRR) se calculan desde Free Cash Flow."
    ws_metrics["A2"].font = Font(italic=True, color="555555")

    # labels
    ws_metrics["A4"] = "Project"
    ws_metrics["B4"] = project_id
    _style_label(ws_metrics["A4"])

    ws_metrics["A5"] = "Currency"
    ws_metrics["B5"] = currency
    _style_label(ws_metrics["A5"])

    ws_metrics["A7"] = "Discount rate"
    ws_metrics["B7"] = f"={disc_rate_cell}"
    _style_label(ws_metrics["A7"])
    _style_percent(ws_metrics["B7"])

    ws_metrics["A8"] = "Tax rate"
    ws_metrics["B8"] = f"={tax_rate_cell}"
    _style_label(ws_metrics["A8"])
    _style_percent(ws_metrics["B8"])

    # Ranges
    fcf0 = f"Cashflow!{get_column_letter(COL_FCF)}{first_data_row}"
    fcf_1n = f"Cashflow!{get_column_letter(COL_FCF)}{first_data_row+1}:{get_column_letter(COL_FCF)}{last_data_row}"

    ws_metrics["A10"] = "VAN (NPV)"
    ws_metrics["B10"] = f"=NPV({disc_rate_cell},{fcf_1n})+{fcf0}"
    _style_label(ws_metrics["A10"])
    _style_money(ws_metrics["B10"])

    ws_metrics["A11"] = "TIR (IRR)"
    ws_metrics["B11"] = f"=IRR(Cashflow!{get_column_letter(COL_FCF)}{first_data_row}:{get_column_letter(COL_FCF)}{last_data_row})"
    _style_label(ws_metrics["A11"])
    _style_percent(ws_metrics["B11"])

    ws_metrics["A12"] = "Payback (aprox.)"
    ws_metrics["B12"] = "Ver 'Cumulative FCF' en Cashflow"
    _style_label(ws_metrics["A12"])

    ws_metrics["A14"] = "Total PV"
    ws_metrics["B14"] = f"=SUM(Cashflow!{get_column_letter(COL_PV)}{first_data_row}:{get_column_letter(COL_PV)}{last_data_row})"
    _style_label(ws_metrics["A14"])
    _style_money(ws_metrics["B14"])

    _set_col_width(ws_metrics, 1, 26)
    _set_col_width(ws_metrics, 2, 34)

    # =========================
    # Sensitivity sheet
    # =========================
    ws_sens["A1"] = "Sensitivity"
    ws_sens["A1"].font = Font(bold=True, size=16)
    ws_sens["A2"] = "Nota: sensibilidad de FCF por multiplicador es una aproximación (escala FCF años 1..N; CAPEX año 0 fijo)."
    ws_sens["A2"].font = Font(italic=True, color="555555")

    # A) Discount rate sensitivity (exact on cashflows)
    ws_sens["A4"] = "A) VAN vs tasa de descuento"
    ws_sens["A4"].font = Font(bold=True)

    ws_sens["A5"] = "Discount rate"
    ws_sens["B5"] = "VAN (NPV)"
    _style_header(ws_sens["A5"])
    _style_header(ws_sens["B5"])

    # Create rate scenarios
    # default: from 6% to 20% step 2%
    base = 0.06
    step = 0.02
    n_rows = 8  # 6,8,10,12,14,16,18,20
    start = 6
    for i in range(n_rows):
        r = start + i
        rate = base + step * i
        ws_sens.cell(row=r, column=1, value=rate)
        ws_sens.cell(row=r, column=2, value=f"=NPV(A{r},{fcf_1n})+{fcf0}")
        _style_percent(ws_sens.cell(row=r, column=1))
        _style_money(ws_sens.cell(row=r, column=2))

    _set_col_width(ws_sens, 1, 18)
    _set_col_width(ws_sens, 2, 22)

    # B) Operating FCF multiplier sensitivity (approx)
    ws_sens["D4"] = "B) VAN vs multiplicador de FCF operacional (aprox.)"
    ws_sens["D4"].font = Font(bold=True)

    ws_sens["D5"] = "FCF multiplier"
    ws_sens["E5"] = "VAN (NPV) @ tasa base"
    _style_header(ws_sens["D5"])
    _style_header(ws_sens["E5"])

    # Discounted PV of years 1..N at base rate, but scaled
    # NPV(m) = FCF0 + SUM( (FCF_t * m) / (1+base_rate)^t ), t=1..N
    # We'll compute PV base for each year in hidden/helper columns to keep formula readable.
    # Helper columns in Sensitivity: G=Year, H=FCF, I=DF(base), J=PV(base), K=PV(scaled)
    ws_sens["G4"] = "Helper (do not edit)"
    ws_sens["G4"].font = Font(bold=True, color="555555")

    ws_sens["G5"] = "Year"
    ws_sens["H5"] = "FCF"
    ws_sens["I5"] = "DF(base)"
    ws_sens["J5"] = "PV(base)"
    ws_sens["K5"] = "PV(scaled)"
    for col in range(7, 12):
        _style_header(ws_sens.cell(row=5, column=col))

    helper_start = 6
    for y in range(1, horizon_years + 1):
        rr = helper_start + (y - 1)
        ws_sens.cell(row=rr, column=7, value=y)  # Year
        ws_sens.cell(row=rr, column=8, value=f"=Cashflow!{get_column_letter(COL_FCF)}{first_data_row+y}")  # FCF
        ws_sens.cell(row=rr, column=9, value=f"=1/(1+{disc_rate_cell})^G{rr}")  # DF base
        ws_sens.cell(row=rr, column=10, value=f"=H{rr}*I{rr}")  # PV base
        # PV(scaled) depends on multiplier in D column (we'll point to a cell per scenario row)
        # We'll keep K as template and override in scenario formula as SUMPRODUCT.
        _style_money(ws_sens.cell(row=rr, column=8))
        _style_percent(ws_sens.cell(row=rr, column=9))
        _style_money(ws_sens.cell(row=rr, column=10))

    # Multiplier scenarios
    multipliers = [0.8, 0.9, 1.0, 1.1, 1.2]
    for i, m in enumerate(multipliers):
        rr = start + i
        ws_sens.cell(row=rr, column=4, value=m)
        ws_sens.cell(
            row=rr,
            column=5,
            value=f"={fcf0}+SUMPRODUCT(H{helper_start}:H{helper_start+horizon_years-1}*D{rr},I{helper_start}:I{helper_start+horizon_years-1})",
        )
        _style_percent(ws_sens.cell(row=rr, column=4))
        _style_money(ws_sens.cell(row=rr, column=5))

    _set_col_width(ws_sens, 4, 18)
    _set_col_width(ws_sens, 5, 28)

    # Freeze panes on sensitivity sheet
    ws_sens.freeze_panes = "A6"

    # =========================
    # Save
    # =========================
    wb.save(str(out_path))

    return Artifact(
        artifact_id=_mk_artifact_id(),
        artifact_type=ArtifactType.file,
        created_at=_now_dt(),
        description="Modelo financiero Excel (VAN/TIR + sensibilidades)",
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=out_path.name,
        path=str(out_path),
        produced_by="financial_excel.build_financial_model",
        citations=[],
        metadata={
            "tool_name": "financial_excel",
            "project_id": project_id,
            "currency": currency,
            "horizon_years": horizon_years,
            "discount_rate": discount_rate,
            "tax_rate": tax_rate,
            "note": "Sensitivity FCF multiplier is approximation; discount-rate sensitivity is exact on base cashflows.",
        },
    )