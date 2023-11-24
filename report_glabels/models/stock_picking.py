# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _

import logging
_logger = logging.getLogger(__name__)

class Picking(models.Model):
    _inherit = "stock.picking"

    @api.depends('move_lines')
    def _has_tracking(self):
        for picking in self:
            picking.has_tracking = len([x.has_tracking for x in picking.move_lines if x.has_tracking != 'none']) > 0

    has_tracking = fields.Boolean(compute=_has_tracking, string='Product with Tracking')

    @api.multi
    def get_range(self, package=False, field_name='name', tracking=None):
        ranges = []
        if isinstance(tracking, str):
            tracking = [tracking]
        if tracking is None:
            tracking = ['serial']
        for record in self:
            if package:
                move_line_ids = record.move_line_ids.filtered(lambda r: r.result_package_id.id in package.ids)
            else:
                move_line_ids = record.move_line_ids
            move_line_ids = move_line_ids.filtered(lambda r: r.product_id.product_tmpl_id.tracking in tracking)
            product_id = move_line_ids.mapped('product_id')
            # _logger.info('PRODUCT_ID %s' % product_id)
            if len(product_id.ids) > 1:
                product_id = product_id[0]
            if product_id:
                move_line_ids = move_line_ids.filtered(lambda r: r.product_id.id == product_id.id)

            if len(move_line_ids.ids) > 0:
                lots = [getattr(x, field_name) for x in move_line_ids.mapped('lot_id') if x.name.isdigit()]
                if len(lots) > 100:
                    lots = lots[:100]
                if len(lots) > 0:
                    try:
                        lots = list(map(int, lots))
                        lots = sorted(lots, key=lambda r: r)
                        ranges.append([lots[0], lots[-1]])
                    except ValueError:
                        _logger.info("Convert SN/Lot impossible %s" % [getattr(x, field_name) for x in move_line_ids.mapped('lot_id') if x.name.isdigit()])
            else:
                ranges.append([0, 0])
        return ranges

    @api.multi
    def get_gap_ranges(self, package=False, field_name='name', tracking=None):
        gaps = []
        for record in self:
            for ranges in record.get_range(package=package, field_name=field_name, tracking=tracking):
                base_ranges = range(ranges[0], ranges[1]+1)
                gaps.append(set(base_ranges) - set(ranges))
        return gaps

    def action_package_glabel_print(self):
        self.ensure_one()
        packages = self.move_line_ids.mapped('result_package_id')
        ctx = self._context.copy()
        ctx['active_model'] = 'stock.quant.package'
        ctx['active_ids'] = packages.ids
        ctx['picking_id'] = self.id
        docids = self.env['stock.quant.package'].browse(packages.ids)
        if docids:
        #_logger.info("Actions %s" % self.env['ir.actions.report']._get_report_from_name('package_label_60_30'))
            return self.env['ir.actions.report']._get_report_from_name('package_label').with_context(ctx).report_action(docids)
        else:
            return False

    def action_lots_glabel_print(self):
        self.ensure_one()
        lots = self.move_line_ids.mapped('lot_id')
        ctx = self._context.copy()
        ctx['active_model'] = 'stock.production.lot'
        ctx['active_ids'] = lots.ids
        docids = self.env['stock.production.lot'].browse(lots.ids)
        #_logger.info("Actions ++ %s" % self.env['ir.actions.report']._get_report_from_name('lot_label_60_30'))
        return self.env['ir.actions.report']._get_report_from_name('lot_label').with_context(ctx).report_action(docids)

    def action_move_glabel_print(self):
        self.ensure_one()
        move_id = self._context.get('default_active_id', False)
        ctx = self._context.copy()
        ctx['active_model'] = 'stock.move.line'
        ctx['active_ids'] = [x.id for x in self.move_line_ids]
        ctx['active_id'] = move_id
        docids = self.move_line_ids
        #_logger.info("Actions ++ %s:%" % (self.move_line_ids, self.env['ir.actions.report']._get_report_from_name('lot_label_60_30')))
        return self.env['ir.actions.report']._get_report_from_name('lot_label').with_context(ctx).report_action(docids)

    def action_product_glabel_print(self):
        self.ensure_one()
        move_id = self._context.get('default_active_id', False)
        ctx = self._context.copy()
        ctx['active_model'] = 'stock.move.line'
        ctx['active_ids'] = [x.id for x in self.move_line_ids]
        ctx['active_id'] = move_id
        ctx['label_name'] = 'product_label'
        docids = self.move_line_ids
        #_logger.info("Actions ++ %s:%" % (self.move_line_ids, self.env['ir.actions.report']._get_report_from_name('lot_label_60_30')))
        return self.env['ir.actions.report']._get_report_from_name('product_label').with_context(ctx).report_action(docids)

    def action_quick_access_print(self):
        return self.env['ir.actions.report'].\
            _get_report_from_name('picking_quick_label').\
            with_context(dict(self._context,
                              active_model='stock.picking',
                              active_ids=self.ids,
                              active_id=self._context.get('default_active_id'),
                              label_name='picking_quick_label'
                              )).report_action(self.ids)

    #@api.multi
    #def write(self, vals):
    #    res = super(Picking, self).write(vals)
    #    for record in self:
    #        all_done = len([x.id for x in record.move_line_ids]) > 0 and len([x.id for x in record.move_line_ids if x.qty_done > 0]) == len([x.id for x in record.move_line_ids])
    #        if record.state == 'assigned' and all_done:
    #            record.action_move_glabel_print()
    #        _logger.info("What return %s:%s" % (res, [x.id for x in record.move_line_ids if x.qty_done > 0]))
    #    return res
