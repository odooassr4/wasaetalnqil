# -*- coding: utf-8 -*-
from odoo import tools, api, models, _, fields
from odoo.exceptions import UserError
from odoo.tools import config


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model_create_multi
    def create(self, vals_list):
        # Count only active internal users (not portal, not archived)
        active_users = self.env['res.users'].search_count([
            ('active', '=', True),
            ('share', '=', False),  # exclude portal users
        ])

        user_limits = int(tools.config.get('user_limits', 5))

        if active_users >= user_limits:
            raise UserError(
                "Maximum number of active users reached (%d). Please contact your system administrator!"
                % user_limits
            )

        return super(ResUsers, self).create(vals_list)

    # @api.model_create_multi
    # def create(self, vals_list):
    #     users = len(self.env['res.users'].search([]))
    #     user_limits = int(tools.config.get('user_limits', 5))
    #     if user_limits <= users:
    #         raise UserError("Maximum number of users created. Please contact to your system administrator!")
    #     res = super(ResUsers, self).create(vals_list)
    #     return res
