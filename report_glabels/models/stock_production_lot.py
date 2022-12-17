# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
import logging

_logger = logging.getLogger(__name__)


class ProductionLot(models.Model):
    _inherit = 'stock.production.lot'

    has_quants = fields.Boolean('Has quants', compute='_compute_quants')

    @api.multi
    def _compute_quants(self):
        for record in self:
            record.has_quants = record.mapped('quant_ids') and True or False

    @api.multi
    def action_print_lot(self):
        ids = self.env['stock.quant']
        for record in self:
            ids |= record.quant_ids
        ids = ids.filtered(lambda r: r.location_id.usage in ['internal', 'production'])
        ctx = self._context.copy()
        ctx['active_model'] = 'stock.quant'
        ctx['active_ids'] = ids.ids
        docids = self.env['stock.quant'].browse(ids.ids)
        _logger.info("GLABEL CTX %s" % ctx)
        return self.env['ir.actions.report']._get_report_from_name('lot_label'). \
            with_context(ctx).report_action(docids, data={
            'model': 'stock.quant',
            'ids': ids.ids,
        })
