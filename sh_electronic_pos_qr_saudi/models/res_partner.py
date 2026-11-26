# -*- coding: utf-8 -*-
# Copyright (C) Softhealer Technologies.
from odoo import models, fields,api


class ResPartnerInherit(models.Model):
    _inherit = 'res.partner'

    sh_cr_no = fields.Char(string='CR No.')

    @api.model
    def _load_pos_data_fields(self, config_id):
        return super()._load_pos_data_fields(config_id) + ['sh_cr_no']
