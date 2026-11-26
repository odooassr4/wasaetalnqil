# -*- coding: utf-8 -*-
# from odoo import http


# class AttaAnalyticalReporting(http.Controller):
#     @http.route('/analytical_reporting/analytical_reporting', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/analytical_reporting/analytical_reporting/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('analytical_reporting.listing', {
#             'root': '/analytical_reporting/analytical_reporting',
#             'objects': http.request.env['analytical_reporting.analytical_reporting'].search([]),
#         })

#     @http.route('/analytical_reporting/analytical_reporting/objects/<model("analytical_reporting.analytical_reporting"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('analytical_reporting.object', {
#             'object': obj
#         })

