"""Export of a group's history as CSV (streamed) and PDF (reportlab).

Both formats share the same filters and the same rows, so what you see in one is what you get in the other.
Only people who belong to the group can reach these endpoints (the view looks the group up among their own),
and only what the group already shows its members is exported: names, amounts, states and dates. Never an e-mail or a phone.
"""

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from xml.sax.saxutils import escape

from django.http import HttpResponse, StreamingHttpResponse
from django.utils import timezone
from django.utils.text import slugify
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from rest_framework.exceptions import ValidationError

from .models import Contribution, Group, Round

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CHUNK = 500  # rows read from the database at a time while streaming the CSV


# --- Filters -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Filters:
    date_from: date | None = None
    date_to: date | None = None
    round_status: str | None = None
    contribution_status: str | None = None

    def describe(self) -> str:
        """The filters in words ('' when there are none), for the PDF and the activity log."""
        parts = []
        if self.date_from or self.date_to:
            parts.append(f"fechas {self.date_from:%d/%m/%Y}" if self.date_from and not self.date_to else
                         f"hasta {self.date_to:%d/%m/%Y}" if self.date_to and not self.date_from else
                         f"del {self.date_from:%d/%m/%Y} al {self.date_to:%d/%m/%Y}")
        if self.round_status:
            parts.append(f"rondas {self.round_status.replace('_', ' ')}")
        if self.contribution_status:
            parts.append(f"aportes {self.contribution_status}")
        return ", ".join(parts)


def parse_filters(params) -> Filters:
    """Reads and validates the optional query parameters. Anything invalid is a 400 that says which one and why."""
    errors: dict[str, list[str]] = {}

    def read_date(key: str) -> date | None:
        raw = (params.get(key) or "").strip()
        if not raw:
            return None
        if not DATE_RE.match(raw):
            errors[key] = ["Usa el formato AAAA-MM-DD, por ejemplo 2026-11-30."]
            return None
        try:
            return datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            errors[key] = ["Esa fecha no existe en el calendario."]
            return None

    def read_choice(key: str, allowed: list[str]) -> str | None:
        raw = (params.get(key) or "").strip()
        if not raw:
            return None
        if raw not in allowed:
            errors[key] = [f"Valor no válido. Opciones: {', '.join(allowed)}."]
            return None
        return raw

    date_from, date_to = read_date("from"), read_date("to")
    round_status = read_choice("round_status", list(Round.Status.values))
    contribution_status = read_choice("contribution_status", list(Contribution.Status.values))
    if date_from and date_to and date_from > date_to and "from" not in errors and "to" not in errors:
        errors["to"] = ["La fecha final no puede ser anterior a la inicial."]
    if errors:
        raise ValidationError(errors)
    return Filters(date_from, date_to, round_status, contribution_status)


def rounds_for(group: Group, f: Filters):
    qs = Round.objects.filter(group=group)
    if f.date_from:
        qs = qs.filter(scheduled_date__gte=f.date_from)
    if f.date_to:
        qs = qs.filter(scheduled_date__lte=f.date_to)
    if f.round_status:
        qs = qs.filter(status=f.round_status)
    if f.contribution_status:
        qs = qs.filter(contributions__status=f.contribution_status).distinct()
    return qs.select_related("beneficiary__user").order_by("number")


def contributions_for(group: Group, f: Filters):
    qs = Contribution.objects.filter(round__group=group)
    if f.date_from:
        qs = qs.filter(round__scheduled_date__gte=f.date_from)
    if f.date_to:
        qs = qs.filter(round__scheduled_date__lte=f.date_to)
    if f.round_status:
        qs = qs.filter(round__status=f.round_status)
    if f.contribution_status:
        qs = qs.filter(status=f.contribution_status)
    return qs.select_related("round__beneficiary__user", "membership__user", "recorded_by").order_by(
        "round__number", "membership__order", "membership__joined_at", "id"
    )


# --- Shared helpers ----------------------------------------------------------------------------


def person(user) -> str:
    return (user.first_name or user.username) if user else ""


def filename_for(group: Group, extension: str) -> str:
    slug = slugify(group.name) or "grupo"
    return f"pasanaku-{slug}-{timezone.localdate():%Y-%m-%d}.{extension}"


def attachment(response, filename: str):
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


class Summary:
    """Totals of what is being exported, accumulated row by row so the CSV never needs the whole history in memory."""

    def __init__(self):
        self.paid_total = Decimal("0")
        self.pending = 0
        self.late = 0
        self.fees_pending = Decimal("0")
        self.fees_collected = Decimal("0")
        self.received: dict[str, Decimal] = {}  # beneficiary -> what their closed rounds gathered

    def add(self, c: Contribution) -> None:
        if c.status == Contribution.Status.PAID:
            self.paid_total += c.amount
            if c.round.status == Round.Status.CLOSED:
                name = person(c.round.beneficiary.user)
                self.received[name] = self.received.get(name, Decimal("0")) + c.amount
        elif c.status == Contribution.Status.PENDING:
            self.pending += 1
        else:
            self.late += 1
        if c.fee_status == Contribution.FeeStatus.PENDING:
            self.fees_pending += c.late_fee
        elif c.fee_status == Contribution.FeeStatus.COLLECTED:
            self.fees_collected += c.late_fee


# --- CSV ---------------------------------------------------------------------------------------

CSV_HEADERS = [
    "Ronda", "Fecha programada", "Fecha de cierre", "Beneficiario", "Participante", "Importe",
    "Estado del aporte", "Fecha de pago", "Registrado por", "Multa por retraso", "Estado de la multa",
]


class _Echo:
    """A file-like object that 'writes' by handing the text back: the csv writer then yields it chunk by chunk."""

    def write(self, value):
        return value


def safe_cell(value) -> str:
    """Spreadsheets run a cell that starts with = + - @ as a formula. Names are typed by users, so they get a quote in front."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def csv_amount(value) -> str:
    value = Decimal(value)
    return f"{value:.2f}".replace(".", ",")  # a Spanish spreadsheet reads 50,00 as a number


def local_dt(value) -> str:
    return timezone.localtime(value).strftime("%Y-%m-%d %H:%M") if value else ""


def csv_lines(group: Group, f: Filters):
    writer = csv.writer(_Echo(), delimiter=";", lineterminator="\r\n")
    yield "﻿" + writer.writerow(CSV_HEADERS)  # the BOM makes Excel read accents correctly
    summary = Summary()
    for c in contributions_for(group, f).iterator(chunk_size=CHUNK):
        summary.add(c)
        yield writer.writerow([
            c.round.number,
            c.round.scheduled_date.isoformat(),
            local_dt(c.round.closed_at),
            safe_cell(person(c.round.beneficiary.user)),
            safe_cell(person(c.membership.user)),
            csv_amount(c.amount),
            c.status,
            local_dt(c.paid_at),
            safe_cell(person(c.recorded_by)),
            csv_amount(c.late_fee),
            c.fee_status,
        ])
    closed = rounds_for(group, f).filter(status=Round.Status.CLOSED).count()
    yield writer.writerow([])
    yield writer.writerow(["Resumen" + (f" ({f.describe()})" if f.describe() else "")])
    yield writer.writerow(["Total aportado", csv_amount(summary.paid_total), group.currency])
    yield writer.writerow(["Rondas cerradas", closed])
    yield writer.writerow(["Aportes pendientes", summary.pending])
    yield writer.writerow(["Aportes retrasados", summary.late])
    yield writer.writerow(["Multas pendientes", csv_amount(summary.fees_pending), group.currency])
    yield writer.writerow(["Multas cobradas", csv_amount(summary.fees_collected), group.currency])
    yield writer.writerow(["Total recibido por beneficiario"])
    for name, total in summary.received.items():
        yield writer.writerow([safe_cell(name), csv_amount(total), group.currency])


def csv_response(group: Group, f: Filters) -> StreamingHttpResponse:
    response = StreamingHttpResponse(csv_lines(group, f), content_type="text/csv; charset=utf-8")
    return attachment(response, filename_for(group, "csv"))


# --- PDF ---------------------------------------------------------------------------------------

INDIGO = colors.HexColor("#232A6B")
FUCHSIA = colors.HexColor("#D6246E")
PAPER = colors.HexColor("#F5F6FA")
LINE = colors.HexColor("#D5D9EA")
INK = colors.HexColor("#1B2040")
MUTED = colors.HexColor("#5A6080")
STATE_COLOUR = {"pagado": "#12806A", "retrasado": "#C8372D", "pendiente": "#8A5A00", "cerrada": "#232A6B", "en_curso": "#D6246E"}

BASE = ParagraphStyle("base", fontName="Helvetica", fontSize=8.5, leading=11, textColor=INK)
SMALL = ParagraphStyle("small", parent=BASE, fontSize=8, leading=10)
CELL_RIGHT = ParagraphStyle("right", parent=SMALL, alignment=TA_RIGHT)
HEAD = ParagraphStyle("head", parent=SMALL, fontName="Helvetica-Bold", textColor=colors.white)
HEAD_RIGHT = ParagraphStyle("headr", parent=HEAD, alignment=TA_RIGHT)
KICKER = ParagraphStyle("kicker", parent=BASE, fontName="Helvetica-Bold", fontSize=9, textColor=FUCHSIA, leading=12)
TITLE = ParagraphStyle("title", parent=BASE, fontName="Helvetica-Bold", fontSize=24, leading=28, textColor=INDIGO)
H2 = ParagraphStyle("h2", parent=BASE, fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=INDIGO, spaceBefore=14, spaceAfter=6)
NOTE = ParagraphStyle("note", parent=BASE, fontSize=8, textColor=MUTED)


def pdf_text(value) -> str:
    """Standard PDF fonts cover Spanish (accents, ñ, ¿ ¡, €). Anything outside that becomes '?' instead of breaking the file."""
    text = str(value if value is not None else "")
    return escape(text.encode("cp1252", "replace").decode("cp1252"))


def money(value, currency: str) -> str:
    value = Decimal(value)
    text = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} {pdf_text(currency)}"


def dmy(value) -> str:
    return value.strftime("%d/%m/%Y") if value else "—"


def dmy_hm(value) -> str:
    return timezone.localtime(value).strftime("%d/%m/%Y %H:%M") if value else "—"


def state(word: str) -> str:
    colour = STATE_COLOUR.get(word, "#1B2040")
    return f'<font color="{colour}"><b>{pdf_text(word.replace("_", " "))}</b></font>'  # the word carries the meaning, the colour only helps


class NumberedCanvas(canvas.Canvas):
    """Draws the footer once the total number of pages is known ('Página 2 de 5')."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for page_state in self._saved:
            self.__dict__.update(page_state)
            self._footer(total)
            super().showPage()
        super().save()

    def _footer(self, total: int):
        width, _ = A4
        self.setStrokeColor(LINE)
        self.line(18 * mm, 14 * mm, width - 18 * mm, 14 * mm)
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(INDIGO)
        self.drawString(18 * mm, 9.5 * mm, "Pasanaku")
        self.setFont("Helvetica", 8)
        self.setFillColor(MUTED)
        self.drawRightString(width - 18 * mm, 9.5 * mm, f"Página {self._pageNumber} de {total}")


def table(data, widths, header=True, align_right=()):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), INDIGO), ("LINEBELOW", (0, 0), (-1, 0), 0, INDIGO)]
        style += [("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPER])]
    t.setStyle(TableStyle(style))
    return t


def pdf_bytes(group: Group, f: Filters, generated_by) -> bytes:
    rounds = list(rounds_for(group, f))
    summary, rows = Summary(), []
    for c in contributions_for(group, f).iterator(chunk_size=CHUNK):
        summary.add(c)
        rows.append(c)
    paid_by_round: dict[int, int] = {}
    total_by_round: dict[int, int] = {}
    gathered: dict[int, Decimal] = {}
    for c in rows:
        total_by_round[c.round_id] = total_by_round.get(c.round_id, 0) + 1
        if c.status == Contribution.Status.PAID:
            paid_by_round[c.round_id] = paid_by_round.get(c.round_id, 0) + 1
            gathered[c.round_id] = gathered.get(c.round_id, Decimal("0")) + c.amount

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=20 * mm,
        title=f"Historial de {group.name}", author="Pasanaku", subject="Historial del pasanaku",
    )
    width = A4[0] - 36 * mm
    P = lambda text, style=SMALL: Paragraph(text, style)  # noqa: E731
    story = [P("PASANAKU · HISTORIAL", KICKER), Spacer(1, 2 * mm), P(pdf_text(group.name), TITLE), Spacer(1, 4 * mm)]

    period = "Todas las fechas"
    if f.date_from or f.date_to:
        period = f"{dmy(f.date_from) if f.date_from else 'el principio'} – {dmy(f.date_to) if f.date_to else 'hoy'}"
    info = [
        ("Estado del grupo", group.get_status_display()),
        ("Moneda", group.currency),
        ("Aporte por ronda", money(group.amount, group.currency)),
        ("Frecuencia", group.get_frequency_display()),
        ("Participantes", f"{group.memberships.filter(is_active=True).count()} de {group.max_participants}"),
        ("Periodo", period),
        ("Filtros", f.describe() or "Ninguno"),
        ("Generado el", timezone.localtime().strftime("%d/%m/%Y %H:%M")),
        ("Generado por", person(generated_by)),
    ]
    cover = Table([[P(f"<b>{label}</b>", SMALL), P(pdf_text(value) if label != "Aporte por ronda" else value, SMALL)] for label, value in info], colWidths=[width * 0.28, width * 0.72])
    cover.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [cover]

    closed = sum(1 for r in rounds if r.status == Round.Status.CLOSED)
    story += [P("Resumen general", H2)]
    resume = [
        ("Total aportado", money(summary.paid_total, group.currency)),
        ("Rondas cerradas", str(closed)),
        ("Aportes pendientes", str(summary.pending)),
        ("Aportes retrasados", str(summary.late)),
        ("Multas pendientes de cobrar", money(summary.fees_pending, group.currency)),
        ("Multas cobradas", money(summary.fees_collected, group.currency)),
    ]
    story += [table([[P(f"<b>{a}</b>"), P(b, CELL_RIGHT)] for a, b in resume], [width * 0.6, width * 0.4], header=False)]
    if summary.received:
        story += [Spacer(1, 3 * mm), P("Total recibido por cada beneficiario", ParagraphStyle("b", parent=BASE, fontName="Helvetica-Bold"))]
        story += [table([[P(pdf_text(n)), P(money(v, group.currency), CELL_RIGHT)] for n, v in summary.received.items()], [width * 0.6, width * 0.4], header=False)]
    if f.describe():
        story += [Spacer(1, 2 * mm), P("Los totales corresponden solo a lo filtrado: " + pdf_text(f.describe()) + ".", NOTE)]

    story += [P("Rondas", H2)]
    if rounds:
        data = [[P("Ronda", HEAD), P("Fecha", HEAD), P("Beneficiario", HEAD), P("Estado", HEAD), P("Aportes", HEAD_RIGHT), P("Total reunido", HEAD_RIGHT)]]
        for r in rounds:
            data.append([
                P(str(r.number)), P(dmy(r.scheduled_date)), P(pdf_text(person(r.beneficiary.user))), P(state(r.status)),
                P(f"{paid_by_round.get(r.id, 0)}/{total_by_round.get(r.id, 0)}", CELL_RIGHT), P(money(gathered.get(r.id, Decimal("0")), group.currency), CELL_RIGHT),
            ])
        story += [table(data, [width * 0.09, width * 0.17, width * 0.28, width * 0.14, width * 0.12, width * 0.20])]
    else:
        story += [P("No hay rondas con estos filtros.", NOTE)]

    story += [P("Detalle de aportes", H2)]
    if rows:
        data = [[P("Ronda", HEAD), P("Participante", HEAD), P("Importe", HEAD_RIGHT), P("Estado", HEAD), P("Fecha de pago", HEAD), P("Registrado por", HEAD), P("Multa", HEAD_RIGHT)]]
        for c in rows:
            fee = money(c.late_fee, group.currency) + ("" if c.fee_status == Contribution.FeeStatus.NONE else f" ({pdf_text(c.get_fee_status_display().replace('Multa ', '').lower())})") if c.late_fee else "—"
            data.append([
                P(str(c.round.number)), P(pdf_text(person(c.membership.user))), P(money(c.amount, group.currency), CELL_RIGHT), P(state(c.status)),
                P(dmy_hm(c.paid_at)), P(pdf_text(person(c.recorded_by)) or "—"), P(fee, CELL_RIGHT),
            ])
        story += [table(data, [width * 0.09, width * 0.21, width * 0.13, width * 0.11, width * 0.16, width * 0.16, width * 0.14])]
    else:
        story += [P("No hay aportes con estos filtros.", NOTE)]
    story += [Spacer(1, 6 * mm), P("Pasanaku solo organiza turnos y aportes: el dinero se entrega fuera de la app. Este documento refleja lo que los participantes han marcado en ella.", NOTE)]

    doc.build(story, canvasmaker=NumberedCanvas)
    return buffer.getvalue()


def pdf_response(group: Group, f: Filters, generated_by) -> HttpResponse:
    response = HttpResponse(pdf_bytes(group, f, generated_by), content_type="application/pdf")
    return attachment(response, filename_for(group, "pdf"))
