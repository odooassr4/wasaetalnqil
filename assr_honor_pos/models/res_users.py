from odoo import models, api
from odoo.exceptions import UserError
class ResUsers(models.Model):
    _inherit = 'res.users'

    def _load_pos_data(self, data):
        current_user_id = data['pos.config']['data'][0]['current_user_id'] 
        user = self.env['res.users'].browse(current_user_id)
        res = super(ResUsers,self)._load_pos_data(data)
        res['data'][0]['price_control'] = True if user.has_group('assr_honor_pos.group_price_control') else False
        res['data'][0]['discount_control'] = True if user.has_group('assr_honor_pos.group_discount_control') else False
        return res 
