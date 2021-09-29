# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from io import StringIO
import tempfile

from odoo import models, api
from odoo.tools.safe_eval import safe_eval
from odoo.tools.osutil import tempdir, zip_dir

import os
import time

import logging
_logger = logging.getLogger(__name__)


class ReportZIPAbstract(models.AbstractModel):
    _name = 'report.report_zip.abstract'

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

    def create_zip_report(self, docids, data):
        context = dict(self.env.context)
        model = self._context.get("active_model", False)
        with tempdir() as dump_dir:
            for action in self._context.get('active_report_ids'):
                #_logger.info("REPORT %s::%s::%s" % (action, action.report_id, action.sub_model))
                report_id = action.report_id
                sub_model = action.sub_model
                if sub_model:
                    report = getattr(self.with_context(dict(context, active_model=model))._get_objs_for_report(docids, data), sub_model)
                    data_report = report_id.with_context(context, active_model=report._name).report_action(report)
                    data_file_to_save, ext = report_id.render(data_report['context'].get('active_ids'), data=data_report['data'])
                else:
                    report = self.with_context(dict(context, active_model=model))._get_objs_for_report(docids, data)
                    data_report = report_id.with_context(context, active_model=model).report_action(report)
                    data_file_to_save, ext = report_id.render(data_report['context'].get('active_ids'), data=data_report['data'] is not None or {})

                #_logger.info("REPORTS %s::%s::%s" % (report, self._get_report_charset_from_name(report_id.print_report_name), data_file))
                report_name = safe_eval(report_id.print_report_name, {'objects': report, 'time': time, 'multi': True})
                if len(data_file_to_save) > 0:
                    if not isinstance(data_file_to_save, (bytes, bytearray)):
                        data_file_to_save = data_file_to_save.encode(self._get_report_charset_from_name(report_id.print_report_name))
                    with open(os.path.join(dump_dir, report_name) + "." + ext, 'wb') as fh:
                        fh.write(data_file_to_save)

            zip_file = tempfile.TemporaryFile()
            zip_dir(dump_dir, zip_file, include_dir=False)
            zip_file.seek(0)
        return zip_file.read(), 'zip'
