# Copyright 2015-2017 Akretion (http://www.akretion.com)
# @author Alexis de Lattre <alexis.delattre@akretion.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import _, api, models, fields
from odoo.exceptions import ValidationError, UserError
from odoo.tools import config, float_compare

#
# class StockQuantmove(models.Model):
#     _inherit = "stock.move"
#
#     @api.model
#     def get_main_hand_qty(self, main_product_id, warehouse):
#         try:
#             if warehouse:
#                 warehouse_locations = self.env['stock.location'].sudo().search(
#                     [('warehouse_id', 'in', warehouse.ids), ('usage', '=', 'internal')]).ids
#                 query = """
#                               SELECT SUM(quantity) AS main_hand_qty
#                               FROM stock_quant
#                               WHERE location_id IN %s
#                               AND company_id = %s
#                               AND quantity > 0
#                               AND product_id = %s;
#                           """
#                 self.env.cr.execute(query, (tuple(warehouse_locations), self.env.company.id, main_product_id.id))
#                 result = self.env.cr.fetchone()
#                 if result:
#                     main_hand_qty = result[0] or 0
#                 else:
#                     main_hand_qty = 0
#             else:
#                 main_hand_qty = 0
#
#         except Exception as e:
#             _logger = self.env['ir.logging']
#             _logger.create({
#                 'name': 'get_main_hand_qty',
#                 'type': 'server',
#                 'level': 'error',
#                 'message': str(e),
#                 'path': 'your.model',
#                 'func': 'get_main_hand_qty',
#                 'line': 'try/except block',
#             })
#             raise UserError(_("Unable to fetch main hand quantity due to an internal error."))
#
#         return main_hand_qty
#
#     def _action_done(self, cancel_backorder=False):
#         res = super(StockQuantmove, self)._action_done(cancel_backorder)
#         for move in res:
#             disallowed_by_product = (
#                     not move.product_id.allow_negative_stock
#                     and not move.product_id.categ_id.allow_negative_stock
#             )
#             disallowed_by_location = not move.location_id.allow_negative_stock
#             picking_id = move.picking_id
#             if picking_id:
#                 warehouse = picking_id.picking_type_id.warehouse_id
#                 picking_type = picking_id.picking_type_id.code == 'outgoing'
#                 # if warehouse.same_date_schedule
#                 if warehouse and picking_type and disallowed_by_product and disallowed_by_location:
#                     for rec in move.move_line_ids:
#                         qty_on_hand = self.get_main_hand_qty(rec.product_id, warehouse)
#                         if rec.quantity > qty_on_hand:
#                             raise ValidationError(
#                                 _(
#                                     "You cannot validate this stock operation because the "
#                                     "stock level of the product '{name}'  would "
#                                     "become negative "
#                                     "({q_quantity}) on the stock location '{complete_name}' "
#                                     "and negative stock is "
#                                     "not allowed for this product and/or location."
#                                 ).format(
#                                     name=move.product_id.display_name,
#                                     q_quantity=move.quantity,
#                                     complete_name=move.location_id.complete_name,
#                                 ))
#
#         return res

class StockQuant(models.Model):
    _inherit = "stock.quant"

    @api.constrains("product_id", "quantity")
    def check_negative_qty(self):
        # To provide an option to skip the check when necessary.
        # e.g. mrp_subcontracting_skip_no_negative - passes the context
        # for subcontracting receipts.
        if self.env.context.get("skip_negative_qty_check"):
            return
        p = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        check_negative_qty = (
            config["test_enable"] and self.env.context.get("test_stock_no_negative")
        ) or not config["test_enable"]
        if not check_negative_qty:
            return


        for quant in self:
            disallowed_by_product = (
                not quant.product_id.allow_negative_stock
                and not quant.product_id.categ_id.allow_negative_stock
            )
            disallowed_by_location = not quant.location_id.allow_negative_stock
            if (
                float_compare(quant.quantity, 0, precision_digits=p) == -1
                and quant.product_id.is_storable
                and quant.location_id.usage in ["internal", "transit"]
                and disallowed_by_product
                and disallowed_by_location
            ):
                msg_add = ""
                if quant.lot_id:
                    msg_add = _(" lot %(name)s", name=quant.lot_id.display_name)
                raise ValidationError(
                    _(
                        "You cannot validate this stock operation because the "
                        "stock level of the product '{name}'{name_lot} would "
                        "become negative "
                        "({q_quantity}) on the stock location '{complete_name}' "
                        "and negative stock is "
                        "not allowed for this product and/or location."
                    ).format(
                        name=quant.product_id.display_name,
                        name_lot=msg_add,
                        q_quantity=quant.quantity,
                        complete_name=quant.location_id.complete_name,
                    )
                )

