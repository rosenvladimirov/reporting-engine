# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from io import StringIO
import tempfile
import shutil
from os import walk
from PyPDF2 import PdfFileMerger
import pdfkit

from odoo import models, api
from odoo.tools.safe_eval import safe_eval
from odoo.tools.osutil import tempdir, zip_dir

import os
import time

import logging
_logger = logging.getLogger(__name__)


class ReportMERGEDAbstract(models.AbstractModel):
    _name = 'report.report_merged.abstract'

    def _get_objs_for_report(self, docids, data):
        """
        Returns objects for csv report.  From WebUI these
        are either as docids taken from context.active_ids or
        in the case of wizard are in data.  Manual calls may rely
        on regular context, setting docids, or setting data.

        :param docids: list of integers, typically provided by
            qwebactionmanager for regular Models.
        :param data: dictionary of data, if present typically provided
            by qwebactionmanager for TransientModels.
        :param ids: list of integers, provided by overrides.
        :return: recordset of active model for ids.
        """
        if docids:
            ids = docids
        elif data and 'context' in data:
            ids = data["context"].get('active_ids', [])
        else:
            ids = self.env.context.get('active_ids', [])
        return self.env[self.env.context.get('active_model')].browse(ids)

    @api.model
    def _get_report_charset_from_name(self, reportname):
        return 'utf8'

    def create_merged_report(self, docids, data):
        context = dict(self.env.context)
        model = self._context.get("active_model", False)
        type = 'qweb-html'
        ext = set([])
        filenames = {}
        with tempdir() as dump_dir:
            for action in self._context.get('active_report_ids').sorted(lambda r: r.sequence):
                #_logger.info("REPORT %s::%s::%s::%s::%s::%s" % (action, self.with_context(dict(context, active_model=model))._get_objs_for_report(docids, data), docids, data, action.report_id and action.report_id.name or action.report_id, action.sub_model))
                report_id = action.report_id
                sub_model = action.sub_model
                if sub_model:
                    report = getattr(self.with_context(dict(context, active_model=model))._get_objs_for_report(docids, data), sub_model)
                    data_report = report_id.with_context(context, active_model=report._name).report_action(report)
                    data_file = report_id.render(data_report['context'].get('active_ids'), data=data_report['data'])
                else:
                    report = self.with_context(dict(context, active_model=model))._get_objs_for_report(docids, data)
                    data_report = action.with_context(context, active_model=model).report_action(report)
                    data_file = report_id.render(data_report['context'].get('active_ids'), data=data_report['data'] is not None or {})

                if len(data_file[0]) == 0:
                    return '', type
                #_logger.info("REPORTS %s::%s::%s::%s" % (report, data_file, self._get_report_charset_from_name(report_id.print_report_name), data_report))
                ext.update([data_file[1]])
                report_name = safe_eval(report_id.print_report_name, {'objects': report, 'time': time, 'multi': True})
                with open(os.path.join(dump_dir, report_name) + "." + data_file[1], 'wb') as fh:
                    filenames[action.sequence] = os.path.join(dump_dir, report_name) + "." + data_file[1]
                    if data_file[1] in ('csv', 'txt'):
                        fh.write(data_file[0].encode(self._get_report_charset_from_name(report_id.print_report_name)))
                    else:
                        fh.write(data_file[0])

            report_name_pdf = False
            merged_file = tempfile.NamedTemporaryFile(delete=False)
            filenames = dict(sorted(filenames.items(), key=lambda kv: kv[0])).values()
            #_logger.info("MERGED %s" % list(filenames))
            if filenames and any([x for x in ext if x == "pdf"]):
                # start for pdf merging
                type = "qweb-pdf"
                merger = PdfFileMerger()
                for report_name in filenames:
                    if not report_name.lower().endswith(".pdf"):
                        old_file = report_name
                        report_name_pdf = tempfile.NamedTemporaryFile()
                        pdfkit.from_file(old_file, report_name_pdf.name, options={'encoding': self._get_report_charset_from_name(report_id.print_report_name)})
                    merger.append(open(report_name, 'rb'))
                with merged_file as outfile:
                    merger.write(outfile)
                    outfile.seek(0)
                    data = outfile.read()
            elif filenames and len([x for x in ext if x in ('csv', 'txt')]) == len(ext):
                type = list(ext)[0]
                with merged_file as outfile:
                    for filename in filenames:
                        if filename == merged_file.name:
                            # don't want to copy the output into the output
                            continue
                        with open(filename, 'rb') as report_name:
                            #_logger.info("FILES %s:%s" % (filename, filenames))
                            shutil.copyfileobj(report_name, outfile)
                    outfile.seek(0)
                    data = outfile.read()
            os.unlink(merged_file.name)
            if report_name_pdf and os.path.isfile(report_name_pdf.name):
                os.unlink(report_name_pdf.name)
        return data, type
