# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import datetime

from odoo import models, api, fields,  _
# from odoo.exceptions import except_orm, Warning, RedirectWarning
from odoo.tools.misc import DEFAULT_SERVER_DATE_FORMAT
from datetime import date

# import unicodecsv as csv
import csv
import os
import tempfile
import base64
import shutil

import logging

_logger = logging.getLogger(__name__)


class ReportGlabelsAbstract(models.AbstractModel):
    _name = 'report.report_glabels.abstract'

    @api.model
    def records_glabels_report(self, ids, data):
        ctx = self._context.copy()
        model = ctx['active_model']
        label_name = ctx.get('label_name', False)
        if data.get('model') and data.get('ids'):
            model = data['model']
            ids = data['ids']
        _logger.info("context %s:%s" % (ctx, data))
        if model == "stock.quant.package":
            records = []
            record_obj = self.env[model].browse(ids)
            for package in record_obj:
                partner_name = ''
                origin = ''
                picking_ranges = [['', '']]
                picking_ref_ranges = [['', '']]
                gap_in_ranges = ['']

                picking_id = self._context.get('picking_id') and \
                             self.env['stock.picking'].browse(self._context['picking_id']) or \
                             package.move_line_ids[0].picking_id
                if picking_id:
                    if picking_id.partner_id and picking_id.partner_id.id != picking_id.partner_shipping_id.id:
                        if picking_id.partner_shipping_id:
                            package = package.\
                                with_context(dict(self._context, lang=picking_id.partner_shipping_id.lang))
                            picking_id = picking_id.\
                                with_context(dict(self._context, lang=picking_id.partner_shipping_id.lang))
                            partner_name = picking_id.partner_shipping_id.name
                        else:
                            partner_name = picking_id.partner_id and picking_id.partner_id.name or ''
                    else:
                        if picking_id.partner_id:
                            package = package.\
                                with_context(dict(self._context, lang=picking_id.partner_id.lang))
                            picking_id = picking_id.\
                                with_context(dict(self._context, lang=picking_id.partner_id.lang))
                            partner_name = picking_id.partner_id.name
                        else:
                            partner_name = package.location_id.name
                    origin = picking_id.origin
                    picking_ranges = picking_id.get_range(package=package)
                    picking_ref_ranges = picking_id.get_range(package=package, field_name='ref')
                    gap_in_ranges = picking_id.get_gap_ranges(package=package)

                qty_done = sum(package.move_line_ids.mapped('qty_done'))
                product_uom_qty = sum(package.move_line_ids.mapped('product_uom_qty'))

                product_name = package.move_line_ids.mapped('product_id').mapped('display_name')
                product_ref = package.move_line_ids.mapped('product_id').\
                    filtered(lambda r: r.default_code_external).mapped('default_code_external')
                product_default_code = package.move_line_ids.mapped('product_id').\
                    filtered(lambda r: r.default_code).mapped('default_code')

                # _logger.info("Package %s:%s" % (package, package.move_line_ids))
                records.append({'name': package.name,
                                'display_name': package.display_name,
                                'date': picking_id.date,
                                'location_name': package.location_id and package.location_id.name or '',
                                'location_barcode': package.location_id and package.location_id.barcode or '',
                                'owner_name': package.owner_id and package.owner_id.display_name or '',
                                'partner_name': partner_name,
                                'weight': package.weight,
                                'shipping_weight': package.shipping_weight,
                                'start_range': str(picking_ranges[0][0]),
                                'stop_range': str(picking_ranges[0][1]),
                                'start_ref_range': len(picking_ref_ranges) > 0 and str(picking_ref_ranges[0][0]) or '',
                                'stop_ref_range': len(picking_ref_ranges) > 0 and str(picking_ref_ranges[0][1]) or '',
                                'gap_in_ranges': gap_in_ranges[0] and ';'.join(str(x) for x in gap_in_ranges[0]) or '',
                                'has_gap': gap_in_ranges[0] and 'x' or '',
                                'qty_done': qty_done,
                                'qty_integer': int(qty_done),
                                'product_uom_qty': product_uom_qty,
                                'origin': origin,
                                'date_week': datetime.datetime.strftime(fields.Date.from_string(picking_id.date), '%y%W'),
                                'product_ref': product_ref and ';'.join(product_ref) or '',
                                'product_default_code': product_default_code and ';'.join(product_default_code) or '',
                                'product_name': product_name and ';'.join(product_name) or '',
                                'company_id': picking_id.company_id.name,
                                })
            if records:
                return record_obj, records
        elif model == 'stock.picking':
            records = []
            record_obj = self.env[model].browse(ids)
            for picking in record_obj:
                records.append({'name': picking.get_quick_access_code(),
                                'display_name': picking.display_name,
                                'date': picking.scheduled_date,
                                'location_name': picking.location_id and picking.location_id.name or '',
                                'location_barcode': picking.location_id and picking.location_id.barcode or '',
                                'dest_location_name': picking.location_dest_id and picking.location_dest_id.name or '',
                                'dest_location_barcode': picking.location_id and picking.location_id.barcode or '',
                                'owner_name': picking.owner_id and picking.owner_id.display_name or '',
                                'state': picking.state,
                                })
            if records:
                return record_obj, records
        elif model == 'mrp.production':
            records = []
            record_obj = self.env[model].browse(ids)
            for production in record_obj:
                records.append({'name': production.get_quick_access_code(),
                                'display_name': production.display_name,
                                'date': production.date_planned_start,
                                'location_name': production.location_src_id and production.location_src_id.name or '',
                                'location_barcode': production.location_src_id and production.location_src_id.barcode or '',
                                'dest_location_name': production.location_dest_id and production.location_dest_id.name or '',
                                'dest_location_barcode': production.location_dest_id and production.location_dest_id.barcode or '',
                                'state': production.state,
                                'producing': production.product_qty,
                                'product_name': production.product_id.display_name,
                                'product_default_code': production.product_id.default_code or '',
                                'product_uom': production.product_uom_id.name,
                                })
            if records:
                return record_obj, records
        elif model == 'mrp.workorder':
            records = []
            record_obj = self.env[model].browse(ids)
            for work_order in record_obj:
                records.append({'name': work_order.get_quick_access_code(),
                                'display_name': work_order.name,
                                'date': work_order.date_planned_start,
                                'state': work_order.state,
                                'producing': work_order.qty_production,
                                'product_name': work_order.product_id.display_name,
                                'product_default_code': work_order.product_id.default_code or '',
                                'product_uom': work_order.product_uom_id.name,
                                })
            if records:
                return record_obj, records
        elif model == "stock.production.lot":
            records = []
            record_obj = self.env[model].browse(ids)
            for lot in record_obj:
                qty = sum(x.quantity - x.reserved_quantity for x in lot.quant_ids.filtered(
                    lambda r: r.location_id.usage in ['internal', 'transit'] and not r.location_id.partner_id))
                records.append({'name': "".join([
                                                    'label_prefix_code' in lot.product_id.product_tmpl_id._fields and lot.product_id.product_tmpl_id.label_prefix_code or '' or '',
                                                    lot.name]),
                                'last_letter': lot.name and lot.name[-1] or '',
                                'display_name': "+".join([lot.name or '', lot.ref or '', "%s" % qty]),
                                'ref': lot.ref,
                                'date': lot.create_date,
                                'product_name': lot.product_id.display_name,
                                'product_barcode': lot.product_id.product_tmpl_id.barcode or lot.product_id.barcode,
                                'product_default_code': lot.product_id.product_tmpl_id.default_code or lot.product_id.default_code,
                                'product_electrical_properties_package': 'electrical_properties_package' in lot.product_id.product_tmpl_id._fields and lot.product_id.product_tmpl_id.electrical_properties_package or '',
                                'product_electrical_properties_msl': 'electrical_properties_msl' in lot.product_id.product_tmpl_id._fields and lot.product_id.product_tmpl_id.electrical_properties_msl or '',
                                'gs1': lot.gs1,
                                'hr_gs1': lot.hr_gs1,
                                'use_date': lot.use_date})
            if records:
                return record_obj, records
        elif model == "stock.quant":
            records = []
            record_obj = self.env[model].browse(ids)
            for quant in record_obj:
                qty = quant.quantity
                lot = quant.lot_id
                records.append({'name': "".join([
                                                    'label_prefix_code' in lot.product_id.product_tmpl_id._fields and lot.product_id.product_tmpl_id.label_prefix_code or '' or '',
                                                    lot.name]),
                                'last_letter': lot.name and lot.name[-1] or '',
                                'display_name': "+".join([lot.name or '', lot.ref or '', "%s" % qty]),
                                'ref': lot.ref,
                                'date': lot.create_date,
                                'product_name': lot.product_id.display_name,
                                'product_barcode': lot.product_id.product_tmpl_id.barcode or lot.product_id.barcode,
                                'product_default_code': lot.product_id.product_tmpl_id.default_code or lot.product_id.default_code,
                                'product_electrical_properties_package': 'electrical_properties_package' in lot.product_id.product_tmpl_id._fields and lot.product_id.product_tmpl_id.electrical_properties_package or '',
                                'product_electrical_properties_msl': 'electrical_properties_msl' in lot.product_id.product_tmpl_id._fields and lot.product_id.product_tmpl_id.electrical_properties_msl or '',
                                'gs1': lot.gs1,
                                'hr_gs1': lot.hr_gs1,
                                'use_date': lot.use_date})
            if records:
                return record_obj, records
        elif model == "stock.move.line":
            records = []
            record_obj = self.env[model].browse(ids)
            for move in record_obj:
                # _logger.info("Move %s:%s" % (move, move.lot_id.name))
                if label_name and label_name == 'lot_label':
                    records.append({'name': "".join([
                                                        'label_prefix_code' in move.lot_id.product_id.product_tmpl_id._fields and move.lot_id.product_id.product_tmpl_id.label_prefix_code or '' or '',
                                                        move.lot_id.name]),
                                    'ref': move.lot_id and move.lot_id.ref or '',
                                    'last_letter': move.lot_id and move.lot_id.name[-1] or '',
                                    'display_name': "+".join(
                                        [move.lot_id or '', move.lot_id or '', "%s" % move.qty_done or 0.0]),
                                    'date': move.lot_id.create_date,
                                    'product_name': move.lot_id.product_id.display_name,
                                    'product_barcode': move.lot_id.product_id.product_tmpl_id.barcode or move.lot_id.product_id.barcode,
                                    'product_default_code': move.lot_id.product_id.product_tmpl_id.default_code or move.lot_id.product_id.default_code,
                                    'product_electrical_properties_package': 'electrical_properties_package' in move.lot_id.product_id.product_tmpl_id._fields and move.lot_id.product_id.product_tmpl_id.electrical_properties_package or '',
                                    'product_electrical_properties_msl': 'electrical_properties_msl' in move.lot_id.product_id.product_tmpl_id._fields and move.lot_id.product_id.product_tmpl_id.electrical_properties_msl or '',
                                    'gs1': move.lot_id.gs1,
                                    'hr_gs1': move.lot_id.hr_gs1,
                                    'use_date': move.lot_id.use_date})
                elif label_name and label_name == 'product_label':
                    records.append({'oring': move.move_id.name,
                                    'reference': move.reference,
                                    'name': move.product_id.name,
                                    'display_name': move.product_id.display_name,
                                    'date': move.date[:10],
                                    'barcode': move.product_id.product_tmpl_id.barcode or move.product_id.barcode,
                                    'default_code': move.product_id.product_tmpl_id.default_code or move.product_id.default_code,
                                    'electrical_properties_package': 'electrical_properties_package' in move.product_id.product_tmpl_id._fields and move.product_id.product_tmpl_id.electrical_properties_package or '',
                                    'electrical_properties_msl': 'electrical_properties_msl' in move.product_id.product_tmpl_id._fields and move.product_id.product_tmpl_id.electrical_properties_msl or ''})
                else:
                    records.append({'name': "".join([
                                                        'label_prefix_code' in move.lot_id.product_id.product_tmpl_id._fields and move.lot_id.product_id.product_tmpl_id.label_prefix_code or '' or '',
                                                        move.lot_id.name]),
                                    'last_letter': move.lot_id and move.lot_id.name[-1] or '',
                                    'display_name': "+".join(
                                        [move.lot_id or '', move.lot_id or '', "%s" % move.qty_done or 0.0]),
                                    'ref': move.lot_id and move.lot_id.ref or '',
                                    'date': move.lot_id.create_date,
                                    'product_name': move.lot_id.product_id.display_name,
                                    'product_barcode': move.lot_id.product_id.product_tmpl_id.barcode or move.lot_id.product_id.barcode,
                                    'product_default_code': move.lot_id.product_id.product_tmpl_id.default_code or move.lot_id.product_id.default_code,
                                    'product_electrical_properties_package': 'electrical_properties_package' in move.lot_id.product_id.product_tmpl_id._fields and move.lot_id.product_id.product_tmpl_id.electrical_properties_package and '',
                                    'product_electrical_properties_msl': 'product_electrical_properties_msl' in move.lot_id.product_id.product_tmpl_id._fields and move.lot_id.product_id.product_tmpl_id.electrical_properties_msl or '',
                                    'gs1': move.lot_id.gs1,
                                    'hr_gs1': move.lot_id.hr_gs1,
                                    'use_date': move.lot_id.use_date})
            if records:
                return record_obj, records

        return self.env[model].browse(ids), self.env[model].search([('id', 'in', ids)]).read([])

    def glabels_report(self, ids, data):
        ctx = self._context.copy()
        magic_fields = {}
        cr, uid, context = self._cr, self._uid, self._context

        # _logger.info("Get %s" % data)
        temp = tempfile.NamedTemporaryFile(mode='w+t', suffix='.csv')
        outfile = tempfile.NamedTemporaryFile(mode='w+b', suffix='.pdf')
        glabels = tempfile.NamedTemporaryFile(mode='w+b', suffix='.glabels')
        glabels.write(data.get('template'))
        glabels.seek(0)

        # pool = registry(cr.dbname)

        tax_obj = self.env['account.tax'].sudo()
        obj_precision = self.env['decimal.precision'].sudo()
        currency_obj = self.env['res.currency'].sudo()
        # user_obj = self.env['res.users']
        # user = user_obj.browse(uid)
        user = self.env.user

        # _logger.info("Objs %s:%s:%s:%s:%s:%s:%s" % (ids,ctx, data, tax_obj, obj_precision, currency_obj, user))
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        prec = obj_precision.precision_get('Product Price')
        company_name = user.company_id.name or ''
        company_name = " ".join(company_name.split(" ")[:2])[:15]
        magic_fields.update({'creator': user.name})
        magic_fields.update({'company': company_name})
        magic_fields.update({'date_now': date.today().strftime(DEFAULT_SERVER_DATE_FORMAT)})

        fields = data.get('csv').decode('utf8').replace('"', '').replace('\n', '').replace('\r', '').split(',')
        fields = [v if isinstance(v, (str, bytes)) else v for v in fields]

        ctx['lang'] = user.lang
        if user.company_id:
            magic_fields.update({'curr': user.company_id.currency_id.symbol})
        else:
            magic_fields.update({'curr': currency_obj.search([('rate', '=', 1.0)])[1]})
        for k, v in magic_fields.items():
            if k in fields:
                fields.remove(k)

        # context=ctx,
        record_obj, records = self.records_glabels_report(ids, data)
        labelwriter = None
        for p in records:
            # _logger.info("items %s" % p)
            res = {}
            if not labelwriter:
                labelwriter = csv.DictWriter(temp, fields + [k for k, v in magic_fields.items()])
                # _logger.info("label %s" % labelwriter)
                labelwriter.writeheader()
            for k, v in p.items():
                # _logger.info("Items %s:%s" % (k, v))
                # set print counter ++
                if isinstance(v, (bool)):
                    if k == 'print_count':
                        record_obj.write({'print_count': v and False})
                        continue
                if isinstance(v, tuple):
                    if k + '/id' in fields:
                        res.update({k + '/id': str(v[0])})
                    if k + '/id/name' in fields:
                        res.update({k + '/id/name': _(v[1])})
                elif isinstance(v, str):
                    if k in fields:
                        res.update({k: _(k == 'website_url' and "%s%s" % (base_url, v) or v)})
                elif isinstance(v, (int, float)):
                    if k == 'print_count':
                        p.write({'print_count': v == 0 and 1 or v + 1})
                        continue
                    if k + '/vat' in fields:
                        res.update({k + '/vat': str("{0:.2f}".format(
                            round(tax_obj.browse(p['taxes_id']).compute_all(v, 1)['total_included'], prec)))})
                    if k in fields:
                        res.update({k: str(v)})
                else:
                    if k in fields:
                        res.update({k: v})
            for mk, mv in magic_fields.items():
                # if mk in fields:
                if isinstance(mv, (int, float)):
                    res.update({mk: str(mv)})
                elif isinstance(mv, str):
                    res.update({mk: _(mv)})
            for c in range(data.get('count')):
                labelwriter.writerow({k: isinstance(v, str) and v or v or '' for k, v in res.items()})
        temp.seek(0)

        res = os.system("glabels-3-batch -o %s -i %s %s" % (outfile.name, temp.name, glabels.name))
        outfile.seek(0)
        pdf = outfile.read()

        # shutil.copy(temp.name, "/tmp/out.csv")
        # shutil.copy(glabels.name, "/tmp/out.glabels")
        outfile.close()
        temp.close()
        glabels.close()
        # _logger.info("Return %s-%s:%s" % (pdf, res, "glabels-3-batch -o %s -i %s %s" %(outfile.name,temp.name,glabels.name)))
        return (pdf, 'pdf')


class ReportGlabels_rowsAbstract(models.AbstractModel):
    _name = 'report.report_glabels_rows.abstract'

    def report_glabels_rows(self, ids, data):
        cr, uid, context = self._cr, self._uid, self._context
        active_model = context.get('active_model')
        temp = tempfile.NamedTemporaryFile(mode='w+t', suffix='.csv')
        outfile = tempfile.NamedTemporaryFile(mode='w+b', suffix='.pdf')
        glabels = tempfile.NamedTemporaryFile(mode='w+t', suffix='.glabels')
        glabels.write(base64.b64decode(data.get('template')))
        glabels.seek(0)

        col_name = data.get('col_name')
        col_value = data.get('col_value')

        # pool = registry(self._cr.dbname)
        labelwriter = csv.DictWriter(temp, [h[col_name] for h in
                                            self.env[self.model].read(self.env[self.model].search([]), [col_name])])
        labelwriter.writeheader()
        for c in range(self.count):
            # ~ labelwriter.writerow({p[self.col_name]:isinstance(p[self.col_value], (str, unicode)) and p[self.col_value].encode('utf8') or p[self.col_value] or '' for p in pool.get(self.model).read(cr,uid,pool.get(self.model).search(cr,uid,[]),[self.col_name,self.col_value])])})
            labelwriter.writerow({p[col_name]: str(p[col_value]) if not str(p[col_value]) == '0.0' else '' for p in
                                  self.env[active_model].read(self.env[active_model].search([]),
                                                              [col_name, col_value])})
        temp.seek(0)
        res = os.system("glabels-3-batch -o %s -l -C -i %s %s" % (outfile.name, temp.name, glabels.name))
        outfile.seek(0)
        pdf = outfile.read()
        outfile.close()
        temp.close()
        glabels.close()
        return (pdf, 'pdf')
