from odoo import models, api
from odoo.exceptions import UserError
class StockLot(models.Model):
    _inherit = 'stock.lot'

    @api.model
    def create(self,vals):
        res = super(StockLot,self).create(vals)
        # Check if name contains any whitespace (spaces, tabs, etc.)
        if res.name and any(char.isspace() for char in res.name):
            # Remove all whitespace characters
            cleaned_name = ''.join(res.name.split())
            res.write({'name': cleaned_name})
    
        return res