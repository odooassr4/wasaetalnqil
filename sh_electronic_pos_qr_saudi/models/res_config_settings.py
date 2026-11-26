# -*- coding: utf-8 -*-
# Copyright (C) Softhealer Technologies.
from odoo import models, fields


class ResConfigSettiongsInhert(models.TransientModel):
    _inherit = "res.config.settings"

    display_qr_code = fields.Boolean(
        related="pos_config_id.display_qr_code", readonly=False)
    qr_code_setting = fields.Selection(
        related="pos_config_id.qr_code_setting", readonly=False)
    sh_display_arabic_name = fields.Boolean(related="pos_config_id.sh_display_arabic_name",
                                            readonly=False)
    sh_display_arabic_address = fields.Boolean(related="pos_config_id.sh_display_arabic_address",
                                               readonly=False)
    qr_code_size = fields.Integer(related="pos_config_id.qr_code_size",
                                  readonly=False)
    show_return_order_ref = fields.Boolean(
        related="pos_config_id.show_return_order_ref", readonly=False)
