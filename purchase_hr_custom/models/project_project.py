# -*- coding: utf-8 -*-

from odoo import models, fields, api, _, tools
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    type = fields.Selection(
        string="Product Type",
        help="Goods are tangible materials and merchandise you provide.\n"
             "A service is a non-material product you provide.",
        selection=[
            ('consu', "Goods"),
            ('service', "Service"),
            ('combo', "Combo"),
        ],
        required=True,
        default='service',
    )

    @tools.ormcache()
    def _get_default_uom_id(self):
        # Deletion forbidden (at least through unlink)
        x = self.env.ref('uom.product_uom_unit')
        return self.env.ref('uom.product_uom_unit')

    uom_id = fields.Many2one(
        'uom.uom', 'Unit of Measure',
        default=_get_default_uom_id, required=True,
        help="Default unit of measure used for all stock operations.")


class purchase_hr_custom(models.Model):
    _inherit = 'project.project'
    _description = 'purchase_hr_custom.purchase_hr_custom'

    _inherit = 'project.project'

    close_project = fields.Boolean(string="Close Project", default=False)

    _sql_constraints = [
        (
            'unique_project_name',
            'unique(name)',
            'Project name must be unique.'
        )
    ]

    @api.onchange('close_project')
    def _onchange_close_project(self):
        """Move project to Done stage when closed"""
        if self.close_project:
            done_stage = self.env['project.project.stage'].search([
                ('name', 'ilike', 'done')
            ], limit=1)

            if done_stage:
                self.stage_id = done_stage
        else:
            in_progress = self.env['project.project.stage'].search([
                ('name', 'ilike', 'In Progress')
            ], limit=1)

            if in_progress:
                self.stage_id = in_progress

    @api.constrains('name')
    def _check_unique_name(self):
        for record in self:
            if record.name:
                existing = self.search([
                    ('name', '=', record.name),
                    ('id', '!=', record.id)
                ], limit=1)
                if existing:
                    raise ValidationError(f'A project with the name "{record.name}" already exists!')

    def _get_unavailable_plan(self):
        """Get 1 analytic plan with default_applicability == 'unavailable'.
           If none exists → create one."""
        AnalyticPlan = self.env['account.analytic.plan'].sudo()

        plan = AnalyticPlan.search(
            [('default_applicability', '=', 'unavailable')],
            limit=1
        )

        if not plan:
            plan = AnalyticPlan.create({
                "name": "Close Project",
                "default_applicability": "unavailable",
            })

        return plan

    def _get_other_plan(self):
        """Return any plan with mandatory or optional applicability.
           If none exist → create an unavailable plan."""

        AnalyticPlan = self.env['account.analytic.plan'].sudo()

        # Try to fetch an existing plan that is usable (mandatory or optional)
        plan = AnalyticPlan.search(
            [('default_applicability', 'in', ['mandatory', 'optional'])],
            limit=1
        )

        # If no usable plan exists → create an unavailable one
        if not plan:
            plan = AnalyticPlan.create({
                "name": "Close Project",
                "default_applicability": "unavailable",
            })

        return plan

    def toggle_close_project(self):
        """Close/restore project and attach to unavailable analytic plan if needed."""
        for rec in self:

            # Toggle project close flag


            rec.close_project = not rec.close_project

            rec._onchange_close_project()
            # Toggle related analytic account
            if rec.account_id:
                rec.account_id.close_analytical = rec.close_project

            # Apply logic only when closing the project
            if rec.close_project:

                # 1️⃣ Get or create unavailable analytic plan
                plan = rec._get_unavailable_plan()

                # 2️⃣ Assign analytic account to this plan
                if rec.account_id and rec.account_id.plan_id != plan:
                    rec.account_id.plan_id = plan

                # 3️⃣ Enforce mandatory traceability for this plan
            else :
                plan = rec._get_other_plan()
                rec.account_id.plan_id = plan

        return True


# class AccountAnalyticApplicability(models.Model):
#     _inherit = 'account.analytic.applicability'
#     _description = "Analytic Plan's Applicabilities"
#
#     business_domain = fields.Selection(
#         selection_add=[
#             ('close', 'close'), ('open', 'open')
#         ],
#         ondelete={'open': 'cascade'},
#     )
#
#     @api.depends('business_domain')
#     def _compute_display_account_prefix(self):
#         super()._compute_display_account_prefix()
#         for applicability in self.filtered(lambda rec: rec.business_domain == 'open'):
#             applicability.display_account_prefix = True


class AccountAnalyticAccount(models.Model):
    _inherit = 'account.analytic.account'

    close_analytical = fields.Boolean(string="Close Analytical", default=False)

    # def filtered_domain(self, domain):
    #     # Filter based on the accounts used (i.e. allowing a name_search) instead of the distribution
    #     # A domain on a binary field doesn't make sense anymore outside of set or not; and it is still doable.
    #     domain = list(domain) + [('close_analytical', '=', False)]
    #     return super(AccountAnalyticAccount, self.with_context(distribution_ids=True)).filtered_domain(domain)

    # @api.model
    # def _search(self, domain=None, offset=0, limit=None, order=None):
    #     """Exclude closed analytic accounts if context filter_open_analytic is set"""
    #     domain = domain or []
    #
    #     if self._context.get('filter_open_analytic'):
    #         # Add the domain only if it's not already applied
    #         if not any(isinstance(d, (list, tuple)) and d[0] == 'close_analytical' for d in domain):
    #             domain = list(domain) + [('close_analytical', '=', False)]
    #
    #     return super(AccountAnalyticAccount, self)._search(
    #         domain=domain, offset=offset, limit=limit, order=order
    #     )
    #
    # @api.model
    # def name_search(self, name, args=None, operator='ilike', limit=100):
    #     args = args or []
    #     x=self.env.context
    #     if self._context.get('filter_open_analytic'):
    #         # Add the filter for closed accounts if not already present
    #         if not any(a[0] == 'close_analytical' for a in args):
    #             args += [('close_analytical', '=', False)]
    #
    #     return super(AccountAnalyticAccount, self).name_search(
    #         name, args=args, operator=operator, limit=limit
    #     )
