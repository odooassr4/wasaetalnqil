# -*- coding: utf-8 -*-
from odoo import api, fields, tools, models, _
from odoo.exceptions import UserError, ValidationError


class PurchaseApprovalConfig(models.Model):
    _name = 'sh.purchase.approval.config'
    _description = 'Purchase Approval Configuration'

    name = fields.Char()
    min_amount = fields.Float(string="Minimum Amount", required=True)

    from_amount = fields.Float(string="From Amount", required=True ,default=0)
    to_amount = fields.Float(string="To Amount", required=True,default=0)
    company_ids = fields.Many2many(
        'res.company', string="Allowed Companies", default=lambda self: self.env.company)
    is_boolean = fields.Boolean(string="User Always in CC")
    show_only = fields.Boolean(string="Show only",default=False)
    purchase_approval_line = fields.One2many(
        'sh.purchase.approval.line', 'purchase_approval_config_id')


    auto_validate_receipt = fields.Boolean(
        string="Auto validate stock receipt",
        default=False,
        help="When checked, the system will automatically validate incoming stock receipts "
            "without requiring manual confirmation. This skips the intermediate 'To Validate' "
            "state and moves receipts directly to 'Done' status."
    )

    warehouse_ids = fields.Many2many("stock.warehouse",string="Warehouses")

    @api.constrains('purchase_approval_line')
    def approval_line_level(self):
        if self.purchase_approval_line:
            levels = self.purchase_approval_line.mapped('level')
            if len(levels) != len(set(levels)):
                raise ValidationError('Levels must be different!!!')
