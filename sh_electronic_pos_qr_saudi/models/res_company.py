# -*- coding: utf-8 -*-
# Copyright (C) Softhealer Technologies.
from odoo import models, fields,api


class ResCompanyInherit(models.Model):
    _inherit = 'res.company'

    sh_arabic_name = fields.Char(string='Arabic Name')
    arabic_street = fields.Char(string='Arabic Street...')
    arabic_street2 = fields.Char(string='Arabic Street2...')
    arabic_city = fields.Char(string='Arabic City')
    arabic_zip = fields.Char(string='Arabic Zip')

    @api.model
    def _load_pos_data_fields(self, config_id):
        return super()._load_pos_data_fields(config_id) + ['sh_arabic_name','arabic_street','arabic_street2','arabic_city','arabic_zip']
