# Copyright 2025 Rosen
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).

import base64
import csv
import io
import logging
import tempfile

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

# Знаците, които парсерът на gLabels НЕ приема в име на поле
# (glabels-qt model/SubstitutionField.cpp:144): `:` започва формата,
# `}` затваря полето. Колона с тях никога няма да се попълни.
GLABELS_FORBIDDEN_CHARS = (":", "}")


def glabels_media_option(width_mm, height_mm):
    """Размерът на страницата като стойност на опцията ``media`` на CUPS.

    ``Custom.<ширина>x<дължина>mm`` — синтаксисът на CUPS за размер по поръчка
    (виж „Command-Line Printing and Options“ на CUPS). До стотни от милиметъра,
    без излишни нули: 283,46 pt → 100 мм, не 99.99.
    """

    def fmt(value):
        return ("%.2f" % round(value, 2)).rstrip("0").rstrip(".")

    return f"Custom.{fmt(width_mm)}x{fmt(height_mm)}mm"


def parse_glabels_columns(csv_bytes):
    """Имената на колоните от първия ред на CSV-то.

    Първият ред е договорът между шаблона и двигателя (ADR report-glabels/0001):
    имената му са имената на `${полетата}` в шаблона. Останалите редове са
    примерни данни на дизайнера и тук не значат нищо.
    """
    if not csv_bytes:
        return []
    # utf-8-sig маха BOM-а, който Excel и LibreOffice слагат в началото —
    # иначе първата колона се казва „﻿name“ и никога не съвпада
    text = csv_bytes.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text))
    header = next(reader, [])
    return [col.strip() for col in header if col.strip()]


class ReportAction(models.Model):
    _inherit = "ir.actions.report"

    report_type = fields.Selection(
        selection_add=[("glabels", "gLabels (PDF labels)")],
        ondelete={"glabels": "set default"},
    )

    glabels_template_file = fields.Binary(
        string="gLabels Template File",
        attachment=True,
        help="The .glabels file as saved by gLabels. The label layout, fonts "
        "and embedded images all come from it.",
    )
    glabels_template_filename = fields.Char(string="gLabels Template File Name")
    glabels_csv_file = fields.Binary(
        string="CSV Data File",
        attachment=True,
        help="The CSV file the label was designed with. Its first line lists "
        "the columns, i.e. the ${fields} used in the template. Each column is "
        "filled from the printed record: a field path such as default_code or "
        "categ_id.name, a magic value (creator, company, date_now, currency) "
        "or a column provided by another module. The other lines are ignored.",
    )
    glabels_csv_filename = fields.Char(string="CSV Data File Name")
    glabels_columns = fields.Text(
        string="Columns",
        compute="_compute_glabels_columns",
        help="Columns read from the first line of the CSV data file.",
    )

    glabels_template = fields.Char(
        string="gLabels Template",
        help="Used only when no template file is uploaded: a template name "
        "from the gLabels database (e.g. 'Avery 5160') or a path to a "
        ".glabels file on the server.",
    )

    glabels_copies = fields.Integer(
        string="Copies per record",
        default=1,
        help="Number of label copies per record.",
    )

    glabels_crop_marks = fields.Boolean(
        string="Crop marks",
        default=False,
    )

    glabels_outlines = fields.Boolean(
        string="Label outlines",
        default=False,
    )

    # 19.0.2.3.0 (Росен, 19.12.2026): задача към CUPS без размер се печата с
    # размера ПО ПОДРАЗБИРАНЕ на опашката — Godex G500 на Полигруп е с 100×50,
    # етикетът 100×150 излизаше смален и завъртян, а драйверът пращаше `^Q50`
    # и принтерът светваше червено. Мерено с cupsfilter: с
    # `media=Custom.100x150mm` драйверът праща `^Q150`.
    glabels_send_media = fields.Boolean(
        string="Send Label Size to the Printer",
        default=True,
        help="When the label goes straight to a printer, the print job carries "
        "the page size of the template (CUPS option media=Custom.WxHmm) and is "
        "not scaled. Without it the printer queue uses its default media size "
        "and the label may come out shrunk, rotated or cut.",
    )

    def _glabels_print_media(self):
        """Опцията ``media`` на CUPS от размера на страницата на шаблона.

        False, ако отчетът не е gLabels, отметката е махната или библиотеката
        я няма — тогава задачата отива както досега, без размер.
        """
        self.ensure_one()
        if self.report_type != "glabels" or not self.glabels_send_media:
            return False
        engine = self.env["report.report_glabels.abstract"]
        if engine._glabels_lib() is None:
            return False
        with tempfile.TemporaryDirectory(prefix="odoo-glabels-") as workdir:
            template = engine._glabels_open_label(self, workdir).template
            return glabels_media_option(
                template.page_width().to_mm(), template.page_height().to_mm()
            )

    @api.depends("glabels_csv_file")
    def _compute_glabels_columns(self):
        for report in self:
            report.glabels_columns = "\n".join(report._glabels_get_columns())

    def _glabels_get_columns(self):
        self.ensure_one()
        # 🚨 Уеб клиентът чете действията с bin_size=True: тогава Binary полето
        # връща РАЗМЕРА като текст („225 bytes“), не съдържанието, и base64
        # пада — печатът от бутона Print гърмеше още при зареждането на формата
        csv_file = self.with_context(bin_size=False).glabels_csv_file
        if not csv_file:
            return []
        return parse_glabels_columns(base64.b64decode(csv_file))

    @api.constrains("glabels_csv_file")
    def _check_glabels_csv_file(self):
        for report in self.filtered("glabels_csv_file"):
            try:
                columns = report._glabels_get_columns()
            except (UnicodeDecodeError, csv.Error) as exc:
                raise ValidationError(
                    _("The CSV data file cannot be read as UTF-8 CSV: %s", exc)
                ) from exc
            if not columns:
                raise ValidationError(
                    _("The first line of the CSV data file lists no columns.")
                )
            bad = [
                col
                for col in columns
                if any(ch in col for ch in GLABELS_FORBIDDEN_CHARS)
            ]
            if bad:
                raise ValidationError(
                    _(
                        "gLabels cannot use a field name containing ':' or '}'. "
                        "Rename these columns: %s",
                        ", ".join(bad),
                    )
                )

    def glabels_preview_values(self, res_ids, columns=None):
        """Стойностите на колоните така, както ги попълва печатът.

        За прегледа в gLabels: редакторът там показва записите с цените от
        ценовата листа на формата, опаковките и магическите стойности —
        всичко минава през `_glabels_value` на същия двигател, който печата,
        затова на екрана е точно това, което ще излезе на етикета.

        Етикетът тук се проектира, затова непознатата колона НЕ е грешка
        (при печат е): клетката е празна, а колоната се връща в `unknown`.

        :param res_ids: записи на модела на формата (чужди и изтрити се пропускат)
        :param columns: колоните; по подразбиране — първият ред на CSV-то
        :return: {"rows": [{"id": id, колона: текст, ...}], "unknown": [колони]}
        """
        self.ensure_one()
        if self.report_type != "glabels":
            raise UserError(_("The report %s is not a gLabels report.", self.name))
        columns = list(columns) if columns else self._glabels_get_columns()
        # Същият двигател като при печат, и със собствения модел на формата
        engine = self.env.get(f"report.{self.report_name}")
        if engine is None:
            engine = self.env["report.report_glabels.abstract"]
        engine = engine.with_context(
            active_model=self.model, glabels_report_id=self.id
        )
        engine = engine.with_context(
            glabels_magic_values=engine._glabels_magic_values()
        )
        rows = []
        unknown = set()
        for record in self.env[self.model].browse(res_ids).exists():
            row = {"id": record.id}
            for column in columns:
                value = engine._glabels_value(record, column)
                if value is None:
                    unknown.add(column)
                    value = ""
                row[column] = value
            rows.append(row)
        return {"rows": rows, "unknown": sorted(unknown)}

    @api.model
    def _render_glabels(self, report_ref, docids, data):
        report_sudo = self._get_report(report_ref)
        # Формата, създадена от човек в базата, няма свой модел
        # `report.<име>` — тогава работи общият двигател
        report_model = self.env.get(f"report.{report_sudo.report_name}")
        if report_model is None:
            report_model = self.env["report.report_glabels.abstract"]
        return (
            report_model.with_context(
                active_model=report_sudo.model,
                glabels_report_id=report_sudo.id,
            )
            .sudo(False)
            .create_glabels_report(docids, data)
        )

    @api.model
    def _get_report_from_name(self, report_name):
        res = super()._get_report_from_name(report_name)
        if res:
            return res
        report_obj = self.env["ir.actions.report"]
        conditions = [
            ("report_type", "in", ["glabels"]),
            ("report_name", "=", report_name),
        ]
        context = self.env["res.users"].context_get()
        return report_obj.with_context(**context).search(conditions, limit=1)
