# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from lxml import etree
import logging

_logger = logging.getLogger(__name__)


class PurchaseOrder(models.Model):
    _inherit = ["purchase.order", 'analytic.mixin']
    _name = "purchase.order"

    partner_id = fields.Many2one('res.partner', string='Vendor', required=True, change_default=True, tracking=True,
                                 check_company=True,
                                 help="You can find a vendor by its Name, TIN, Email or Internal Reference.",
                                 domain="[('supplier_rank', '>', 0)]",
                                 default=lambda self: self.env.ref('purchase_hr_custom.partner_default_vendor').id)

    # att_project_ids = fields.Json(
    #     string=_("Projects"), required=True,)

    att_project_ids = fields.Json(string="Projects", required=True, context={'filter_open_analytic': 1})

    # @api.depends("partner_id", "att_project_ids")
    # def _compute_analytic_distribution(self):
    #     for line in self:
    #         line = line.
    #         super(PurchaseOrder, line)._compute_analytic_distribution()
    #     return

    @api.constrains('att_project_ids')
    def _check_analytic_distribution_total(self):
        for record in self:
            if not record.att_project_ids:
                continue

            total = sum(record.att_project_ids.values())

            # analytic_distribution values are percentages
            if total > 100.0:
                raise ValidationError(_(
                    "Projects  total cannot exceed 100%%.\n"
                    "Current total: %.2f%%"
                ) % total)

    attachment_ids = fields.Many2many(
        'ir.attachment',
        'purchase_order_attachment_rel',
        'purchase_id',
        'attachment_id', required=True,
        string=_('Attachments'),
        help='Invoice or receipt attachments',
    )

    amount = fields.Float(
        string=_('Amount'),
        digits='Product Price', required=True,
        help='Enter amount to auto-create a service product line',
    )

    @api.model
    def get_view(self, view_id=None, view_type='form', **options):
        view = super().get_view(view_id, view_type, **options)

        user = self.env.user

        is_salesman = user.has_group('purchase_hr_custom.group_purchase_hr_salesman')
        is_manager = user.has_group('purchase_hr_custom.group_purchase_hr_manager')

        full_access_groups = (
                user.has_group('purchase_hr_custom.group_purchase_hr_super_manager')
                or user.has_group('purchase_hr_custom.group_purchase_hr_director')
        )

        if view_type == 'kanban' and (is_salesman or is_manager) and not full_access_groups:
            doc = etree.fromstring(view['arch'])

            # 🔥 REMOVE js_class FROM KANBAN VIEW
            for kanban in doc.xpath("//kanban[@js_class]"):
                kanban.attrib.pop('js_class', None)

            view['arch'] = etree.tostring(doc, encoding='unicode')

        if view_type == 'list' and (is_salesman or is_manager) and not full_access_groups:
            doc = etree.fromstring(view['arch'])

            # 🔥 REMOVE js_class FROM LIST VIEW
            for lst in doc.xpath("//list[@js_class]"):
                lst.attrib.pop('js_class', None)

            view['arch'] = etree.tostring(doc, encoding='unicode')

        if view_type == 'form' and (is_salesman or is_manager) and not full_access_groups:
            allowed_fields = ['state', 'project_id', 'is_boolean_dynamic', 'att_project_ids', 'attachment_ids',
                              'amount', 'total_balance', 'user_id']

            doc = etree.fromstring(view['arch'])

            # 🔹 Hide all notebook pages
            for page in doc.xpath("//page"):
                page.set('invisible', '1')

            # 🔹 Hide all fields except allowed
            for field in doc.xpath("//field"):
                if field.get('name') not in allowed_fields:
                    field.set('invisible', '1')

            # 🔹 Header buttons logic (FIXED)
            for button in doc.xpath("//header//button"):
                btn_name = button.get('name')

                # Always show Confirm
                if btn_name == 'button_confirm':
                    continue

                # Show Approve ONLY for Manager
                if btn_name == 'action_approve_order' and is_manager:
                    continue
                if btn_name == 'reject' and is_manager:
                    continue

                # Hide everything else
                button.set('invisible', '1')

            # 🔹 Hide specific spans
            for span in doc.xpath("//span"):
                text = (span.text or '').strip()
                if text in (
                        "No On-time Delivery Data",
                        "Ask confirmation",
                        "لا توجد بيانات للتوصيل في الوقت المحدد",
                        "طلب التأكيد",
                ):
                    span.set('invisible', '1')

                    # 🔥 HIDE CHATTER (THIS WORKS)
            for chatter in doc.xpath("//chatter"):
                chatter.getparent().remove(chatter)

            view['arch'] = etree.tostring(doc, encoding='unicode')

        return view

    # @api.model
    # def get_view2(self, view_id=None, view_type='form', **options):
    #     """Restrict form for Salesman & Manager only"""
    #     view = super().get_view(view_id, view_type, **options)
    #
    #     user = self.env.user
    #
    #     restrict_groups = (
    #             user.has_group('purchase_hr_custom.group_purchase_hr_salesman')
    #             or user.has_group('purchase_hr_custom.group_purchase_hr_manager')
    #     )
    #
    #     full_access_groups = (
    #             user.has_group('purchase_hr_custom.group_purchase_hr_super_manager')
    #             or user.has_group('purchase_hr_custom.group_purchase_hr_director')
    #     )
    #
    #     # ✅ Apply restriction only if NOT full access
    #     if view_type == 'form' and restrict_groups and not full_access_groups:
    #         allowed_fields = ['state', 'project_id', 'attachment_ids', 'amount', 'total_balance']
    #
    #         doc = etree.fromstring(view['arch'])
    #
    #         # 🔹 Hide all notebook pages (tabs)
    #         for page in doc.xpath("//page"):
    #             page.set('invisible', '1')
    #
    #         # 🔹 Hide all fields except allowed
    #         for field in doc.xpath("//field"):
    #             if field.get('name') not in allowed_fields:
    #                 field.set('invisible', '1')
    #
    #         # 🔹 Show ONLY Confirm button
    #         for button in doc.xpath("//header//button"):
    #             if button.get('name') != 'button_confirm' or button.get('name') != 'action_approve_order' :
    #                 button.set('invisible', '1')
    #
    #         # 🔹 Hide specific spans (EN + AR)
    #         for span in doc.xpath("//span"):
    #             text = (span.text or '').strip()
    #             if text in (
    #                     "No On-time Delivery Data",
    #                     "Ask confirmation",
    #                     "لا توجد بيانات للتوصيل في الوقت المحدد",
    #                     "طلب التأكيد",
    #             ):
    #                 span.set('invisible', '1')
    #
    #         view['arch'] = etree.tostring(doc, encoding='unicode')
    #
    #     return view
    # project_id = fields.Many2one(
    #     'project.project',
    #     string='Project',
    #     help='Related project',
    #     tracking=True,
    # )

    total_balance = fields.Monetary(
        string=_('Total Balance'),
        related='user_id.employee_id.total_balance',  # links to employee

        readonly=True,
        currency_field='currency_id',  # purchase.order already has currency_id
        help='Employee balance for current user'
    )

    def _sync_service_line_and_analytics(self):
        for order in self:
            try:
                # ❌ Skip if amount is invalid
                if not order.amount or order.amount <= 0 or not order.attachment_ids or not order.att_project_ids:
                    continue

                default_product = self.env.ref(
                    'purchase_hr_custom.product_default_service',
                    raise_if_not_found=False
                )
                if not default_product:
                    raise UserError(_(
                        'Default service product not found. '
                        'Please تثبيت بيانات المنتج بشكل صحيح.'
                    ))

                # Find existing service line
                line = order.order_line.filtered(
                    lambda l: l.product_id == default_product
                )[:1]

                # Prepare values
                vals = {
                    'product_qty': 1.0,
                    'price_unit': order.amount,
                }

                # Add analytic distribution if present
                if order.att_project_ids:
                    vals['analytic_distribution'] = order.att_project_ids

                if line:
                    # Update existing line safely
                    line.sudo().with_context(force_price=True).write(vals)
                else:
                    # Create a new line safely
                    vals.update({
                        'order_id': order.id,  # mandatory!
                        'product_id': default_product.id,
                        'name': default_product.name,
                        'product_uom': default_product.uom_po_id.id,
                        'date_planned': fields.Datetime.now(),
                    })
                    self.env['purchase.order.line'].sudo().with_context(force_price=True).create(vals)

            except Exception as e:

                # 🔹 Use Python logging instead of ir.logging
                _logger.error('Error syncing service line for PO %s: %s', order.name, str(e))

        # --------------------------------------------------
        # ONCHANGE
        # --------------------------------------------------

    # @api.onchange('amount', 'partner_id', 'att_project_ids')
    # def _onchange_amount(self):
    #     if self:
    #         self._sync_service_line_and_analytics()

    def write(self, vals):

        res = super().write(vals)
        self._sync_service_line_and_analytics()
        return res

    # @api.model_create_multi
    # def create(self, vals_list):
    # --------------------------------------------------
    # ACTION CONFIRM
    # --------------------------------------------------
    def copy_attachments(self):

        for order in self:
            # Save attachments before confirmation
            po_attachments = order.attachment_ids
            # Copy attachments into PO chatter
            for attachment in po_attachments:
                new_attachment = self.env['ir.attachment'].sudo().create({
                    'name': attachment.name,
                    'type': attachment.type,
                    'datas': attachment.datas,
                    'res_model': 'purchase.order',
                    'res_id': order.id,
                    'mimetype': attachment.mimetype,
                })

                order.message_post(
                    body=f"Attachment copied on confirmation of PO {order.name}",
                    attachment_ids=[new_attachment.id],
                )

    def action_confirm(self):

        self._sync_service_line_and_analytics()
        res = super().action_confirm()
        self.copy_attachments()

        return res

    def action_create_invoice(self):
        """Override to copy attachments to invoice chatter and set invoice_user_id."""
        self.ensure_one()

        # Save PO attachments before invoice creation
        po_attachments = self.attachment_ids

        # Call original method
        result = super(PurchaseOrder, self).action_create_invoice()

        for order in self:
            for invoice in order.invoice_ids:

                # ✔ Set invoice_user_id = user_id from PO
                if order.user_id:
                    invoice.invoice_user_id = order.user_id.id

                # ✔ Copy attachments from PO → Invoice
                for attachment in po_attachments:
                    new_attachment = self.env['ir.attachment'].sudo().create({
                        'name': attachment.name,
                        'type': attachment.type,
                        'datas': attachment.datas,
                        'res_model': 'account.move',
                        'res_id': invoice.id,
                        'mimetype': attachment.mimetype,
                    })

                    invoice.message_post(
                        body=f"Attachment copied from Purchase Order {order.name}",
                        attachment_ids=[new_attachment.id],
                    )

        return result

    # total_balance = fields.Monetary(
    #     string=_('Total Balance'),
    #     compute='_compute_user_total_balance',
    #     currency_field='currency_id',
    #     help='Employee balance for current user'
    # )
    #
    # @api.depends('user_id')
    # def _compute_user_total_balance(self):
    #     """Compute the total balance for the logged-in user's employee."""
    #     for order in self:
    #         employee = self.env['hr.employee'].search([
    #             ('user_id', '=', order.user_id.id)
    #         ], limit=1)
    #
    #         if employee:
    #             order.total_balance = employee.total_balance
    #         else:
    #             order.total_balance = 0.0

    # @api.onchange('amount', 'partner_id')
    # def _onchange_amount(self):
    #     if not self.amount or self.amount <= 0:
    #         return
    #
    #     default_product = self.env.ref(
    #         'purchase_hr_custom.product_default_service',
    #         raise_if_not_found=False
    #     )
    #
    #     if not default_product:
    #         raise UserError(_(
    #             'Default service product not found. '
    #             'Please install the module data properly.'
    #         ))
    #
    #     # Find existing line
    #     line = self.order_line.filtered(
    #         lambda l: l.product_id == default_product
    #     )[:1]
    #
    #     # Create line if missing
    #     if not line:
    #         line = self.order_line.new({
    #             'product_id': default_product.id,
    #             'name': default_product.name,
    #             'product_qty': 1.0,
    #             'product_uom': default_product.uom_po_id.id,
    #             'date_planned': fields.Datetime.now(),
    #         })
    #         self.order_line += line
    #
    #     # 🔒 FORCE price & qty (after Odoo onchange chain)
    #     line.with_context(force_price=True).price_unit = self.amount
    #     line.product_qty = 1.0
