from odoo import models, fields, api
from odoo.tools import float_round


class AnalyticalReport(models.Model):
    _name = 'analytical.report'
    _description = 'Analytical Report'
    _auto = False
    _rec_name = 'analytic_account_id'

    analytic_account_id = fields.Many2one('account.analytic.account', string='Project', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    currency_id = fields.Many2one('res.currency', string='Currency', readonly=True)

    # Financial Metrics
    expenses = fields.Monetary(string='Expenses', readonly=True, currency_field='currency_id')
    real_income = fields.Monetary(string='Real Income from Invoices', readonly=True, currency_field='currency_id')
    expected_income = fields.Monetary(string='Expected Income from Quotations', readonly=True,
                                      currency_field='currency_id')
    real_profit = fields.Monetary(string='Real Profit', readonly=True, currency_field='currency_id')
    expected_profit = fields.Monetary(string='Expected Profit', readonly=True, currency_field='currency_id')

    # Date fields for filtering
    date_from = fields.Date(string='Date From', readonly=True)
    date_to = fields.Date(string='Date To', readonly=True)

    def init(self):
        """Create SQL view for analytical reporting"""
        self._cr.execute("""
            CREATE OR REPLACE VIEW analytical_report AS (
                SELECT
                    ROW_NUMBER() OVER (ORDER BY aa.id) as id,
                    aa.id as analytic_account_id,
                    aa.company_id,
                    COALESCE(rc.currency_id, (SELECT currency_id FROM res_company WHERE id = aa.company_id LIMIT 1)) as currency_id,
                    MIN(aal.date) as date_from,
                    MAX(aal.date) as date_to,

                    -- Expenses: Sum from vendor bills (expense accounts)
                    COALESCE(SUM(
                        CASE 
                            WHEN am.move_type IN ('in_invoice', 'in_refund') 
                            AND aml.account_id IN (
                                SELECT id FROM account_account 
                                WHERE account_type IN ('expense', 'expense_depreciation', 'expense_direct_cost')
                            )
                            THEN ABS(aal.amount)
                            ELSE 0
                        END
                    ), 0) as expenses,

                    -- Real Income: Sum from posted customer invoices
                    COALESCE(SUM(
                        CASE 
                            WHEN am.move_type IN ('out_invoice', 'out_refund') 
                            AND am.state = 'posted'
                            AND aml.account_id IN (
                                SELECT id FROM account_account 
                                WHERE account_type IN ('income', 'income_other')
                            )
                            THEN ABS(aal.amount)
                            ELSE 0
                        END
                    ), 0) as real_income,

                    -- Expected Income: Will be computed separately from sale orders
                    0 as expected_income,

                    -- Real Profit: Real Income - Expenses (computed in compute method)
                    0 as real_profit,

                    -- Expected Profit: Expected Income - Expenses (computed in compute method)
                    0 as expected_profit

                FROM account_analytic_account aa
                LEFT JOIN account_analytic_line aal ON aal.account_id = aa.id
                LEFT JOIN account_move_line aml ON aal.move_line_id = aml.id
                LEFT JOIN account_move am ON aml.move_id = am.id
                LEFT JOIN res_company rc ON aa.company_id = rc.id
                WHERE aa.active = true
                GROUP BY aa.id, aa.company_id, rc.currency_id
            )
        """)

    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        """Override read_group to add expected income from quotations"""
        res = super(AnalyticalReport, self).read_group(domain, fields, groupby, offset, limit, orderby, lazy)

        if 'expected_income' in fields or 'expected_profit' in fields:
            for line in res:
                if '__domain' in line:
                    records = self.search(line['__domain'])
                    total_expected = 0

                    for record in records:
                        # Get expected income from confirmed quotations
                        sale_lines = self.env['sale.order.line'].search([
                            ('order_id.state', 'in', ['draft', 'sent', 'sale', 'done']),
                            ('analytic_distribution', '!=', False)

                        ])

                        for sol in sale_lines:
                            if sol.analytic_distribution:
                                for account_id_str, percentage in sol.analytic_distribution.items():
                                    if int(account_id_str) == record.analytic_account_id.id:
                                        # uninvoiced_qty = sol.product_uom_qty - sol.qty_invoiced
                                        uninvoiced_amount = sol.price_subtotal if sol.product_uom_qty else 0
                                        total_expected += uninvoiced_amount

                    line['expected_income'] = total_expected
                    line['expected_profit'] = line.get('expected_income', 0) - line.get('expenses', 0)

        return res

    @api.depends('analytic_account_id')
    def _compute_financial_metrics(self):
        """Compute expected income and profit metrics"""
        for record in self:
            # Get expected income from sale orders
            expected_income = 0

            sale_lines = self.env['sale.order.line'].search([
                ('order_id.state', 'in', ['draft', 'sent', 'sale', 'done']),
                ('analytic_distribution', '!=', False),

            ])

            for sol in sale_lines:
                if sol.analytic_distribution:
                    for account_id_str, percentage in sol.analytic_distribution.items():
                        if int(account_id_str) == record.analytic_account_id.id:
                            # Calculate uninvoiced amount
                            uninvoiced_qty = sol.price_subtotal
                            expected_income += uninvoiced_qty

            record.expected_income = expected_income
            record.real_profit = record.real_income - record.expenses
            record.expected_profit = expected_income - record.expenses

    def action_view_expenses(self):
        """Drill-down to expense analytic lines"""
        self.ensure_one()

        expense_account_ids = self.env['account.account'].search([
            ('account_type', 'in', ['expense', 'expense_depreciation', 'expense_direct_cost'])
        ]).ids

        return {
            'name': f'Expenses - {self.analytic_account_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'account.analytic.line',
            'view_mode': 'list,form',
            'domain': [
                ('account_id', '=', self.analytic_account_id.id),
                ('move_line_id.account_id', 'in', expense_account_ids),
                ('move_line_id.move_id.move_type', 'in', ['in_invoice', 'in_refund']),
            ],
            'context': {'create': False},
        }

    def action_view_real_income(self):
        """Drill-down to real income analytic lines"""
        self.ensure_one()

        income_account_ids = self.env['account.account'].search([
            ('account_type', 'in', ['income', 'income_other'])
        ]).ids

        return {
            'name': f'Real Income - {self.analytic_account_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'account.analytic.line',
            'view_mode': 'list,form',
            'domain': [
                ('account_id', '=', self.analytic_account_id.id),
                ('move_line_id.account_id', 'in', income_account_ids),
                ('move_line_id.move_id.move_type', 'in', ['out_invoice', 'out_refund']),
                ('move_line_id.move_id.state', '=', 'posted'),
            ],
            'context': {'create': False},
        }

    def action_view_expected_income(self):
        """Drill-down to expected income from quotations"""
        self.ensure_one()

        # Find sale order lines with this analytic account
        sale_line_ids = []
        sale_lines = self.env['sale.order.line'].search([
            ('order_id.state', 'in', ['draft', 'sent', 'sale', 'done']),
            ('analytic_distribution', '!=', False),
        ])

        for sol in sale_lines:
            if sol.analytic_distribution and str(self.analytic_account_id.id) in sol.analytic_distribution:
                sale_line_ids.append(sol.id)

        return {
            'name': f'Expected Income - {self.analytic_account_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order.line',
            'view_mode': 'list,form',
            'domain': [('id', 'in', sale_line_ids)],
            'context': {'create': False},
        }

    def action_view_profit_details(self):
        """Drill-down to all analytic lines contributing to profit"""
        self.ensure_one()

        return {
            'name': f'Profit Details - {self.analytic_account_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'account.analytic.line',
            'view_mode': 'list,form,pivot,graph',
            'domain': [('account_id', '=', self.analytic_account_id.id)],
            'context': {'create': False},
        }
