# -*- coding: utf-8 -*-
from odoo import models, fields, api


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    journal_id = fields.Many2one(
        'account.journal',
        string='Payment Journal',
        help='Journal used for registering payments for this employee',
        domain="[('type', 'in', ['bank', 'cash'])]",
        tracking=True,
    )
    
    account_id = fields.Many2one(
        'account.account',
        string='Employee Account',
        help='Account used to track employee balance',

        tracking=True,
    )
    
    total_balance = fields.Monetary(
        string='Total Balance',
        compute='_compute_total_balance',
        currency_field='currency_id',
        help='Remaining balance for this employee',
    )
    
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        default=lambda self: self.env.company.currency_id,
    )
    
    @api.depends('account_id')
    def _compute_total_balance(self):
        """Compute the total balance from the linked account."""
        for employee in self:
            if employee.account_id:
                # Get the balance from account.move.line
                domain = [
                    ('account_id', '=', employee.account_id.id),
                    ('parent_state', '=', 'posted'),
                ]
                
                lines = self.env['account.move.line'].search(domain)
                balance = sum(lines.mapped('balance'))
                employee.total_balance = balance
            else:
                employee.total_balance = 0.0
