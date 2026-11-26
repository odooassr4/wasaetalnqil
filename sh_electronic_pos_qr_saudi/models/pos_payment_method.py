# -*- coding: utf-8 -*-
# Copyright (C) Softhealer Technologies.
from odoo import models, fields,api


class PaymentMethod(models.Model):
    _inherit = 'pos.payment.method'

    sh_payment_method_arabic_name = fields.Char(
        string='Payment Method Arabic Name')

    @api.model
    def _load_pos_data_fields(self, config_id):
        return super()._load_pos_data_fields(config_id) + ['sh_payment_method_arabic_name']
