# Copyright (C) 2019 Creu Blanca
# License AGPL-3.0 or later (https://www.gnuorg/licenses/agpl.html).

from odoo.addons.web.controllers import main as report
from odoo.http import content_disposition, route, request
from odoo.tools.safe_eval import safe_eval

import json
import time


class ReportController(report.ReportController):
    @route()
    def report_routes(self, reportname, docids=None, converter=None, **data):
        if converter == 'merged':
            context = dict(request.env.context)
            if docids:
                docids = [int(i) for i in docids.split(',')]
            if data.get('options'):
                data.update(json.loads(data.pop('options')))
            if data.get('context'):
                # Ignore 'lang' here, because the context in data is the one
                # from the webclient *but* if the user explicitely wants to
                # change the lang, this mechanism overwrites it.
                data['context'] = json.loads(data['context'])
                if data['context'].get('lang'):
                    del data['context']['lang']
                context.update(data['context'])
            action_report_obj = request.env['ir.actions.report']
            report = action_report_obj._get_report_from_name(reportname)
            merged = report.with_context(context).render_merged(docids, data=data)
            filename = "%s.%s" % (report.name, merged[1])
            mimetype = 'text/html'

            if merged[1] == 'qweb-html':
                mimetype = 'text/html'
            elif merged[1] == 'qweb-pdf':
                mimetype = 'application/pdf'
            elif merged[1] in ('csv', 'txt'):
                mimetype = 'text/plain'

            if docids:
                obj = request.env[report.model].browse(docids)
                if report.print_report_name and not len(obj) > 1:
                    report_name = safe_eval(
                        report.print_report_name,
                        {'object': obj, 'time': time, 'multi': False})
                    filename = "%s.%s" % (report_name, merged[1])
                # When we print multiple records we still allow a custom
                # filename.
                elif report.print_report_name and len(obj) > 1:
                    report_name = safe_eval(
                        report.print_report_name,
                        {'objects': obj, 'time': time, 'multi': True})
                    filename = "%s.%s" % (report_name, merged[1])
            csvhttpheaders = [
                ('Content-Type', mimetype),
                ('Content-Length', len(merged[0])),
                (
                    'Content-Disposition',
                    content_disposition(filename)
                )
            ]
            return request.make_response(merged[0], headers=csvhttpheaders)
        return super(ReportController, self).report_routes(
            reportname, docids, converter, **data
        )
