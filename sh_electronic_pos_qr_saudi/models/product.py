# -*- coding: utf-8 -*-
# Copyright (C) Softhealer Technologies.
from odoo import models, fields, api


class Productinherit(models.Model):
    _inherit = 'product.product'

    sh_arabic_name = fields.Char(string='Custom Name')

    @api.model
    def _load_pos_data_fields(self, config_id):
        return super()._load_pos_data_fields(config_id) + ['sh_arabic_name']
