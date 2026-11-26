# -*- coding: utf-8 -*-
# from odoo import http


# class PurchaseHrCustom(http.Controller):
#     @http.route('/purchase_hr_custom/purchase_hr_custom', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/purchase_hr_custom/purchase_hr_custom/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('purchase_hr_custom.listing', {
#             'root': '/purchase_hr_custom/purchase_hr_custom',
#             'objects': http.request.env['purchase_hr_custom.purchase_hr_custom'].search([]),
#         })

#     @http.route('/purchase_hr_custom/purchase_hr_custom/objects/<model("purchase_hr_custom.purchase_hr_custom"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('purchase_hr_custom.object', {
#             'object': obj
#         })

