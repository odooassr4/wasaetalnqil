# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    project_id = fields.Many2one('project.project',required=True,
        domain=[('close_project', '=', False)], copy=False, help="A task will be created for the project upon sales order confirmation. The analytic distribution of this project will also serve as a reference for newly created sales order items.")

    partner_id = fields.Many2one(
        comodel_name='res.partner',
        string="Customer",
        required=True, change_default=True, index=True,
        tracking=1,domain="[('customer_rank', '>', 0)]",
        check_company=True)

    def _create_invoices(self, grouped=False, final=False, date=None):
        invoices = super(SaleOrder, self)._create_invoices(grouped=grouped, final=final, date=date)

        for order in self:
            # اجلب كل المرفقات المرتبطة بالـ Sale Order
            attachments = self.env['ir.attachment'].search([
                ('res_model', '=', 'sale.order'),
                ('res_id', '=', order.id)
            ])

            for inv in invoices:
                # انسخ كل مرفق إلى الفاتورة
                for att in attachments:
                    att.copy({
                        'res_model': 'account.move',
                        'res_id': inv.id,
                    })

        return invoices
