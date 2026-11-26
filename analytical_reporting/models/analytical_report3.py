from odoo import models, fields, api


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
        """Analytical report with percentage-based analytic_distribution"""

        self._cr.execute("""
            DROP VIEW IF EXISTS analytical_report CASCADE;
        """)

        self._cr.execute("""
            CREATE VIEW analytical_report AS (
                WITH expense_data AS (
                    -- Expenses distributed by analytic %
                    SELECT
                        CAST(ad.key AS INTEGER) AS analytic_account_id,
                        CAST(
                            ROUND(
                                SUM(
                                    ABS(aml.balance) *
                                    (CAST(ad.value AS NUMERIC) / 100.0)
                                ),
                                2
                            ) AS NUMERIC(16,2)
                        ) AS total_expenses
                    FROM account_move_line aml
                    JOIN account_move am ON aml.move_id = am.id
                    JOIN account_account acc ON aml.account_id = acc.id
                    JOIN LATERAL jsonb_each_text(aml.analytic_distribution) AS ad(key, value)
                        ON TRUE
                    WHERE  
                        am.state = 'posted'
                      AND aml.analytic_distribution IS NOT NULL
                      AND aml.analytic_distribution <> '{}'::jsonb
                      AND acc.account_type IN (
                            'expense',
                            'expense_depreciation',
                            'expense_direct_cost'
                      )
                    GROUP BY CAST(ad.key AS INTEGER)
                ),

                income_data AS (
                    -- Real income distributed by analytic %
                    SELECT
                        CAST(ad.key AS INTEGER) AS analytic_account_id,
                        CAST(
                            ROUND(
                                SUM(
                                    ABS(aml.balance) *
                                    (CAST(ad.value AS NUMERIC) / 100.0)
                                ),
                                2
                            ) AS NUMERIC(16,2)
                        ) AS total_income
                    FROM account_move_line aml
                    JOIN account_move am ON aml.move_id = am.id
                    JOIN account_account acc ON aml.account_id = acc.id
                    JOIN LATERAL jsonb_each_text(aml.analytic_distribution) AS ad(key, value)
                        ON TRUE
                    WHERE  
                        am.state = 'posted'
                      AND aml.analytic_distribution IS NOT NULL
                      AND aml.analytic_distribution <> '{}'::jsonb
                      AND acc.account_type IN ('income', 'income_other')
                    GROUP BY CAST(ad.key AS INTEGER)
                ),

                expected_data AS (
                    -- Expected income from sales orders distributed by analytic %
                    SELECT
                        CAST(ad.key AS INTEGER) AS analytic_account_id,
                        CAST(
                            ROUND(
                                SUM(
                                    sol.price_subtotal *
                                    (CAST(ad.value AS NUMERIC) / 100.0)
                                ),
                                2
                            ) AS NUMERIC(16,2)
                        ) AS total_expected
                    FROM sale_order_line sol
                    JOIN sale_order so ON sol.order_id = so.id
                    JOIN LATERAL jsonb_each_text(sol.analytic_distribution) AS ad(key, value)
                        ON TRUE
                    WHERE so.state IN ('draft', 'sent', 'sale', 'done')
                      AND sol.analytic_distribution IS NOT NULL
                      AND sol.analytic_distribution <> '{}'::jsonb
                    GROUP BY CAST(ad.key AS INTEGER)
                ),

                date_range AS (
                    SELECT
                        aal.account_id AS analytic_account_id,
                        MIN(aal.date) AS date_from,
                        MAX(aal.date) AS date_to
                    FROM account_analytic_line aal
                    GROUP BY aal.account_id
                )

                SELECT
                    ROW_NUMBER() OVER (ORDER BY aa.id) AS id,
                    aa.id AS analytic_account_id,
                    aa.company_id,
                    COALESCE(
                        rc.currency_id,
                        (SELECT currency_id
                         FROM res_company
                         WHERE id = aa.company_id
                         LIMIT 1)
                    ) AS currency_id,

                    dr.date_from,
                    dr.date_to,

                    COALESCE(ed.total_expenses, 0::NUMERIC(16,2)) AS expenses,
                    COALESCE(id.total_income, 0::NUMERIC(16,2)) AS real_income,
                    COALESCE(exd.total_expected, 0::NUMERIC(16,2)) AS expected_income,

                    CAST(
                        COALESCE(id.total_income, 0) -
                        COALESCE(ed.total_expenses, 0)
                    AS NUMERIC(16,2)) AS real_profit,

                    CAST(
                        COALESCE(exd.total_expected, 0) -
                        COALESCE(ed.total_expenses, 0)
                    AS NUMERIC(16,2)) AS expected_profit

                FROM account_analytic_account aa
                LEFT JOIN res_company rc ON aa.company_id = rc.id
                LEFT JOIN expense_data ed ON aa.id = ed.analytic_account_id
                LEFT JOIN income_data id ON aa.id = id.analytic_account_id
                LEFT JOIN expected_data exd ON aa.id = exd.analytic_account_id
                LEFT JOIN date_range dr ON aa.id = dr.analytic_account_id
                WHERE aa.active = TRUE
                  AND NOT (
                      COALESCE(ed.total_expenses, 0) = 0
                      AND COALESCE(id.total_income, 0) = 0
                  )
                
            );
        """)

    # def init(self):
    #     """Create optimized SQL view for analytical reporting with all calculations in database"""
    #     self._cr.execute("""
    #         CREATE OR REPLACE VIEW analytical_report AS (
    #             WITH expense_data AS (
    #                 -- Calculate expenses from vendor bills
    #                 SELECT
    #                     aal.account_id as analytic_account_id,
    #                     SUM(ABS(aal.amount)) as total_expenses
    #                 FROM account_analytic_line aal
    #                 INNER JOIN account_move_line aml ON aal.move_line_id = aml.id
    #                 INNER JOIN account_move am ON aml.move_id = am.id
    #                 INNER JOIN account_account acc ON aml.account_id = acc.id
    #                 WHERE am.move_type IN ('in_invoice', 'in_refund')
    #                   AND acc.account_type IN ('expense', 'expense_depreciation', 'expense_direct_cost')
    #                 GROUP BY aal.account_id
    #             ),
    #             income_data AS (
    #                 -- Calculate real income from posted invoices
    #                 SELECT
    #                     aal.account_id as analytic_account_id,
    #                     SUM(ABS(aal.amount)) as total_income
    #                 FROM account_analytic_line aal
    #                 INNER JOIN account_move_line aml ON aal.move_line_id = aml.id
    #                 INNER JOIN account_move am ON aml.move_id = am.id
    #                 INNER JOIN account_account acc ON aml.account_id = acc.id
    #                 WHERE am.move_type IN ('out_invoice', 'out_refund')
    #                   AND am.state = 'posted'
    #                   AND acc.account_type IN ('income', 'income_other')
    #                 GROUP BY aal.account_id
    #             ),
    #             expected_data AS (
    #                 -- Calculate expected income from quotations and sales orders
    #                 -- Using JSONB functions to extract analytic distribution
    #                 SELECT
    #                     CAST(ad.key AS INTEGER) AS analytic_account_id,
    #                    Cast( ROUND(
    #                         SUM(
    #                             sol.price_subtotal *
    #                             (CAST(ad.value AS NUMERIC) / 100.0)
    #                         ),
    #                         2
    #                     )   AS NUMERIC(16,2))  AS total_expected
    #                 FROM sale_order_line sol
    #                 JOIN sale_order so
    #                     ON sol.order_id = so.id
    #                 JOIN LATERAL jsonb_each_text(sol.analytic_distribution) AS ad(key, value)
    #                     ON TRUE
    #                 WHERE so.state IN ('draft', 'sent', 'sale', 'done')
    #                   AND sol.analytic_distribution IS NOT NULL
    #                   AND sol.analytic_distribution <> '{}'::jsonb
    #                 GROUP BY CAST(ad.key AS INTEGER)
    #             ),
    #             date_range AS (
    #                 -- Get date range for each analytic account
    #                 SELECT
    #                     aal.account_id as analytic_account_id,
    #                     MIN(aal.date) as date_from,
    #                     MAX(aal.date) as date_to
    #                 FROM account_analytic_line aal
    #                 GROUP BY aal.account_id
    #             )
    #             SELECT
    #                 ROW_NUMBER() OVER (ORDER BY aa.id) as id,
    #                 aa.id as analytic_account_id,
    #                 aa.company_id,
    #                 COALESCE(
    #                     rc.currency_id,
    #                     (SELECT currency_id FROM res_company WHERE id = aa.company_id LIMIT 1)
    #                 ) as currency_id,
    #                 dr.date_from,
    #                 dr.date_to,
    #
    #                 -- Financial metrics
    #                 COALESCE(ed.total_expenses, 0) as expenses,
    #                 COALESCE(id.total_income, 0) as real_income,
    #                 COALESCE(exd.total_expected, 0) as expected_income,
    #
    #                 -- Calculated profits
    #                 COALESCE(id.total_income, 0) - COALESCE(ed.total_expenses, 0) as real_profit,
    #                 COALESCE(exd.total_expected, 0) - COALESCE(ed.total_expenses, 0) as expected_profit
    #
    #             FROM account_analytic_account aa
    #             LEFT JOIN res_company rc ON aa.company_id = rc.id
    #             LEFT JOIN expense_data ed ON aa.id = ed.analytic_account_id
    #             LEFT JOIN income_data id ON aa.id = id.analytic_account_id
    #             LEFT JOIN expected_data exd ON aa.id = exd.analytic_account_id
    #             LEFT JOIN date_range dr ON aa.id = dr.analytic_account_id
    #             WHERE aa.active = true
    #         )
    #     """)

    def action_view_expenses(self):
        """Drill-down to expense analytic lines"""
        self.ensure_one()

        return {
            'name': f'Expenses - {self.analytic_account_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'account.analytic.line',
            'view_mode': 'list,form',
            'domain': [
                ('account_id', '=', self.analytic_account_id.id),

                ('move_line_id.account_id.account_type', 'in',
                 ['expense', 'expense_depreciation', 'expense_direct_cost']),
            ],
            'context': {
                'create': False,
                'search_default_group_date': 1,
            },
        }

    def action_view_real_income(self):
        """Drill-down to real income analytic lines"""
        self.ensure_one()

        return {
            'name': f'Real Income - {self.analytic_account_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'account.analytic.line',
            'view_mode': 'list,form',
            'domain': [
                ('account_id', '=', self.analytic_account_id.id),

                ('move_line_id.move_id.state', '=', 'posted'),
                ('move_line_id.account_id.account_type', 'in', ['income', 'income_other']),
            ],
            'context': {
                'create': False,
                'search_default_group_date': 1,
            },
        }

    def action_view_expected_income(self):
        """Drill-down to expected income from quotations and sales orders"""
        self.ensure_one()

        # Build domain to find sale order lines with this analytic account in distribution
        return {
            'name': f'Expected Income - {self.analytic_account_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order.line',
            'view_mode': 'list,form',
            'domain': [
                ('order_id.state', 'in', ['draft', 'sent', 'sale', 'done']),
                ('analytic_distribution', '!=', False),
            ],
            'context': {
                'create': False,
                'search_default_analytic_account_id': self.analytic_account_id.id,
            },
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
            'context': {
                'create': False,
                'search_default_group_date': 1,
            },
        }
