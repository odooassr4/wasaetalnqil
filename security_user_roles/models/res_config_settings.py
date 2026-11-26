# -*- coding: utf-8 -*-

from odoo import fields, models


class res_config_settings(models.TransientModel):
    """
    The model to keep settings of business appointments
    """
    _inherit = "res.config.settings"

    group_security_user_roles_noone = fields.Boolean(
        "Always Show Technical Groups",
        implied_group="security_user_roles.group_security_user_roles_noone",
    )
