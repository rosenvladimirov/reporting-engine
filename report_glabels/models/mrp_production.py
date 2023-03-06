# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _


class MrpProduction(models.Model):
    """ Manufacturing Orders """
    _inherit = 'mrp.production'

    def action_quick_access_print(self):
        return self.env['ir.actions.report'].\
            _get_report_from_name('mrp_production_quick_label').\
            with_context(dict(self._context,
                              active_model='mrp.production',
                              active_ids=self.ids,
                              active_id=self._context.get('default_active_id'),
                              label_name='mrp_production_quick_label'
                              )).report_action(self.ids)
