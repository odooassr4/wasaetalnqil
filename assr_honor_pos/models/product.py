# Part of Odoo. See LICENSE file for full copyright and licensing details.
from odoo import api, fields, models, _

class ProductProduct(models.Model):
    _inherit = 'product.product'

    @api.model
    def _load_pos_data_fields(self, config_id):
        res = super(ProductProduct,self)._load_pos_data_fields(config_id)
        res.append('qty_available')
        return res

    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        res['is_storable'] = True
        res['tracking'] = 'serial'
        return res


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        res['is_storable'] = True
        res['tracking'] = 'serial'
        return res
