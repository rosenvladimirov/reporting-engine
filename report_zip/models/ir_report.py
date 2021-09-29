# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import UserError

import logging
_logger = logging.getLogger(__name__)


class ReportAction(models.Model):
    _inherit = 'ir.actions.report'

    report_type = fields.Selection(selection_add=[("zip", "Bundle of reports")])
    report_ids = fields.Many2many("ir.actions.report.merged", string="Merged reports")

    @api.model
    def render_zip(self, docids, data):
        report_model_name = 'report.%s' % self.report_name
        report_model = self.env.get(report_model_name)
        if report_model is None:
            raise UserError(_('%s model was not found' % report_model_name))
        return report_model.with_context({
            'active_model': self.model,
            'active_report_ids': self.report_ids,
        }).create_zip_report(docids, data)

    @api.model
    def _get_report_from_name(self, report_name):
        res = super(ReportAction, self)._get_report_from_name(report_name)
        if res:
            return res
        report_obj = self.env['ir.actions.report']
        qwebtypes = ['zip']
        conditions = [('report_type', 'in', qwebtypes),
                      ('report_name', '=', report_name)]
        context = self.env['res.users'].context_get()
        return report_obj.with_context(context).search(conditions, limit=1)


class ReportActionMerged(models.Model):
    _name = 'ir.actions.report.merged'
    _description = 'Merged reports'
    _order = 'sequence'

    sequence = fields.Integer(string='Sequence', default=1)
    report_id = fields.Many2one('ir.actions.report', 'Merged report')
    sub_model = fields.Char("Sub model")

    #def __init__(self, pool, cr):
    #    cr.execute("SELECT column_name FROM information_schema.columns "
    #               "WHERE table_name = 'ir_actions_report_merged' AND column_name = 'sequence'")
    #    if not cr.fetchone():
    #        cr.execute('ALTER TABLE ir_actions_report_merged '
    #                   'ADD COLUMN sequence integer;')
    #    return super(ReportActionMerged, self).__init__(pool, cr)

    @api.multi
    @api.depends('report_id', 'sub_model')
    def name_get(self):
        result = []
        for merged in self:
            name = '%s%s' % (merged.sub_model and '[%s] ' % merged.sub_model or '', merged.report_id.name)
            result.append((merged.id, name))
        return result
