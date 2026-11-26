# -*- coding: utf-8 -*-
# Copyright (C) Softhealer Technologies.
from odoo import api, fields, models, tools, SUPERUSER_ID, _, Command
from odoo.osv import expression
from odoo.exceptions import UserError
from odoo.tools import frozendict
from lxml import etree

class ProductProduct(models.Model):
    _inherit = 'product.product'


    def action_lock(self):
        for rec in self:
            rec.write({'lock_state':'lock'})

    def action_unlock(self):
        for rec in self:
            rec.write({'lock_state':'unlock'})


    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)

        or_state_condition = " or (lock_state == 'lock')"
        state_condition = "(lock_state == 'lock')"
        skip_field = ['qty_available','uom_name','virtual_available','nbr_moves_out','nbr_moves_in']

        if view_type == 'form':

            for node in arch.xpath("//button"):
                if node.get('name') not in ['action_unlock']:
                    if node.get('invisible')!=None:

                        node.set('invisible', f"{node.get('invisible')} {or_state_condition}")
                    else:
                        node.set('invisible', f"{state_condition}")

            for node in arch.xpath("//field"):
                if  node.get('name') not in skip_field:
                    if node.get('readonly')!=None:

                        node.set('readonly', f"{node.get('readonly')} {or_state_condition}")
                    else:
                        node.set('readonly', f"{state_condition}")
                        print(etree.tostring(node, encoding='unicode', pretty_print=True))

                    node.set('force_save', "1")
                    node.set('options',"{'no_open':1}")

        return arch, view

class ProductTemplate(models.Model):
    _inherit = 'product.template'

    lock_state = fields.Selection([('unlock','Unlocked'),('lock','locked')],default='unlock',string="Lock state")
    is_storable = fields.Boolean(
        'Track Inventory', store=True, compute='compute_is_storable', readonly=False,
        default=True, precompute=True, help='A storable product is a product for which you manage stock.')
    tracking = fields.Selection([
        ('serial', 'By Unique Serial Number'),
        ('lot', 'By Lots'),
        ('none', 'By Quantity')],
        string="Tracking", required=True, default='none',
        # Not having a default value here causes issues when migrating.
        compute='_compute_tracking', store=True, readonly=False, precompute=True,
        help="Ensure the traceability of a storable product in your warehouse.")



    def action_lock(self):
        for rec in self:
            rec.write({'lock_state':'lock'})

    def action_unlock(self):
        for rec in self:
            rec.write({'lock_state':'unlock'})


    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)

        or_state_condition = " or (lock_state == 'lock')"
        state_condition = "(lock_state == 'lock')"
        skip_field = ['qty_available','uom_name','virtual_available']

        if view_type == 'form':

            for node in arch.xpath("//button"):
                if node.get('name') not in ['action_unlock']:
                    if node.get('invisible')!=None:

                        node.set('invisible', f"{node.get('invisible')} {or_state_condition}")
                    else:
                        node.set('invisible', f"{state_condition}")

            for node in arch.xpath("//field"):
                if  node.get('name') not in skip_field:
                    if node.get('readonly')!=None:

                        node.set('readonly', f"{node.get('readonly')} {or_state_condition}")
                    else:
                        node.set('readonly', f"{state_condition}")
                        print(etree.tostring(node, encoding='unicode', pretty_print=True))

                    node.set('force_save', "1")
                    node.set('options',"{'no_open':1}")

        return arch, view
