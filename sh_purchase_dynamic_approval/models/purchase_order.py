from odoo import api, fields, tools, models, _

from datetime import datetime, timedelta
from odoo.exceptions import UserError, ValidationError
import math

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'


    # Approval Fields 

    approval_level_id = fields.Many2one(
        'sh.purchase.approval.config', string="Approval Level")
    state = fields.Selection(
        selection_add=[('waiting_for_approval', 'Waiting for Approval'), ('reject', 'Reject'), ('purchase','purchase Order')])

    level = fields.Integer(string="Next Approval Level", readonly=True,copy=False)

    user_ids = fields.Many2many('res.users', string="Users", readonly=True,copy=False)

    group_ids = fields.Many2many('res.groups', string="Groups", readonly=True,copy=False)


    is_boolean_dynamic = fields.Boolean(string="Boolean", compute="_compute_is_boolean", )

    approval_info_line = fields.One2many(
        'sh.approval.info', 'purchase_order_id', readonly=True,copy=False)

    rejection_date = fields.Datetime(string="Reject Date", readonly=True, copy=False)
    reject_by = fields.Many2one('res.users', string="Reject By", readonly=True, copy=False)
    reject_reason = fields.Char(string="Reject Reason", readonly=True, copy=False)

    next_approval_info = fields.Many2one(
        'sh.purchase.approval.line', copy=False)


    def _compute_is_boolean(self):

        if self.env.user.id in self.user_ids.ids or any(
                item in self.env.user.groups_id.ids for item in self.group_ids.ids):
            self.is_boolean_dynamic = True
        else:
            self.is_boolean_dynamic = False

    @api.model_create_multi
    def create(self, vals):
        res = super(PurchaseOrder, self).create(vals)
        self.detect_approval_config()
        return res

    def write(self, vals):
        res = super(PurchaseOrder, self).write(vals)
        if ('order_line' in vals or 'partner_id' in vals):
            self.detect_approval_config()
        return res


    # detect correct approval configration (write -create)
    def detect_approval_config(self):
        for rec in self:
            amount = rec.amount_untaxed if rec.company_id.approval_based_on == 'untaxed_amount' else rec.amount_total
            approvals = self.env['sh.purchase.approval.config'].search(
                [ 
                    ('to_amount', '>', amount*self.currency_rate),
                    ('from_amount', '<=', amount*self.currency_rate),('company_ids.id', 'in', [self.env.company.id])
                ]
            )
            #raise UserError(approvals)
            purchase_approval = approvals

            rec.write({'approval_level_id': purchase_approval[0].id if purchase_approval else False})

    # fill required approvals info and next level
    def fill_required_approvals(self):
        if not self.approval_level_id:
            return

        self.approval_info_line = False
        required_approval = []

        for approval in self.approval_level_id.purchase_approval_line:
            required_approval.append((0, 0,
                                      {
                                       'level': approval.level,
                                       'user_ids': [(6, 0, approval.user_ids.ids)] if approval.user_ids else False,
                                       'group_ids': [(6, 0, approval.group_ids.ids)] if approval.group_ids else False,
                                       }
                                      ))

        self.update({'approval_info_line': required_approval})

        self.get_next_approval()

    def activity_done(self):
        activity_ids = self.env['mail.activity'].sudo().search([('res_id', '=', self.id)])
        if activity_ids:
            activity_ids.write({'active': False})

    # def activity_done(self):
    #     activity_ids = self.env['mail.activity'].sudo().search([('res_id', '=', self.id)])
    #     print(activity_ids)
    #     if activity_ids:
    #         for act in activity_ids:
    #             act.action_done()

    def get_next_approval(self):

        # reset order notification
        self.activity_done()

        doamin = [('purchase_approval_config_id', '=', self.approval_level_id.id)]

        if self.next_approval_info:
            doamin += [('id', '>', self.next_approval_info.id)]

        next_line = self.env['sh.purchase.approval.line'].search(
            doamin, limit=1)

        if next_line:
            self.write({
                'next_approval_info': next_line.id,
                'level': next_line.level,
                'user_ids': [
                    (6, 0, next_line.user_ids.ids)] if next_line.user_ids and next_line.approve_by == 'user' else False,
                'group_ids': [(6, 0,
                               next_line.group_ids.ids)] if next_line.group_ids and next_line.approve_by == 'group' else False
            })


            self.send_activity(self.get_users_to_notify(next_line))

        if not next_line:
            self.write({
                'level': 0,
                'user_ids': False,
                'group_ids': False
            })
            self.with_context(skip_fill=True).button_confirm()

    def send_activity(self, myusers):
        now = fields.datetime.now()
        date_deadline = now.date()
        template_id = self.env.ref(
            "sh_purchase_dynamic_approval.email_template_for_approve_purchase_order")
        #
        # for user in myusers:
        #     actv_id = self.sudo().activity_schedule(
        #         'mail.mail_activity_data_warning', date_deadline,
        #         note=_("Check Purchase Order "),
        #         user_id=user.id,
        #         res_id=self.id,
        #         summary=_("check Purchase Order Approve")
        #     )
        MailActivity = self.env['mail.activity']
        activities = []
        for user in myusers:
            activities.append({
                'res_id': self.id,
                'res_model_id': self.env['ir.model']._get_id(self._name),
                'activity_type_id': self.env.ref('mail.mail_activity_data_warning').id,
                'summary': _("Check Purchase Order Approve"),
                'note': _("Check Purchase Order "),
                'user_id': user.id,
                'date_deadline': date_deadline,
            })
        MailActivity.sudo().create(activities)



    def send_activity_new(self, myusers):
        """Fast bulk activity creation for approval requests."""
        if not myusers:
            return False

        now = fields.Datetime.now()
        date_deadline = now.date()

        template = self.env.ref(
            "sh_purchase_dynamic_approval.email_template_for_approve_purchase_order",
            raise_if_not_found=False
        )
        note = _("Please review and approve this Purchase Order.")
        if template and template.body_html:
            # Use safe short text instead of full HTML
            note = template.body_html[:500]

        model_id = self.env['ir.model']._get_id(self._name)
        activity_type_id = self.env.ref('mail.mail_activity_data_warning').id
        uid = self.env.user.id

        params = [
            (
                self.id,  # res_id
                model_id,  # res_model_id
                self._name,  # res_model
                activity_type_id,  # activity_type_id
                _("Request For Approve Sale Order"),  # summary
                note,  # note
                user.id,  # user_id
                date_deadline,  # date_deadline
                uid,  # create_uid
                now,  # create_date
                uid,  # write_uid
                now,  # write_date
            )
            for user in myusers
        ]

        query = """
            INSERT INTO mail_activity (
                res_id, res_model_id, res_model, activity_type_id,
                summary, note, user_id, date_deadline,
                create_uid, create_date, write_uid, write_date
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        self.env.cr.executemany(query, params)

        # Let ORM know about new activities
        self.env['mail.activity'].invalidate_all()

        return True



    def get_users_to_notify(self, approval_line):
        users = approval_line.user_ids if approval_line.approve_by == 'user' else False

        if approval_line.approve_by == 'group':
            users = approval_line.group_ids.mapped('users').filtered(lambda x: x.company_id in [self.env.company.id])

        return users


    def action_approve_order(self):
        info = self.approval_info_line.filtered(
            lambda x: x.level == self.level)

        if info:
            info.status = True
            info.approval_date = datetime.now()
            info.approved_by = self.env.user

        self.get_next_approval()



    def button_confirm(self):
        for rec in self:
            if not rec.approval_level_id:
                rec.detect_approval_config()
            if not rec._context.get('skip_fill'):
                rec.fill_required_approvals()

            if rec.next_approval_info and rec.state != 'waiting_for_approval':
                rec.write({
                    'state': 'waiting_for_approval'
                })

            else:
                rec.write({'state': 'draft'})

                res = super(PurchaseOrder, rec).button_confirm()
                if not rec.approval_level_id.auto_validate_receipt:
                    return res

                if (rec.approval_level_id.auto_validate_receipt and (not rec.approval_level_id.warehouse_ids or rec.picking_type_id.warehouse_id not in rec.approval_level_id.warehouse_ids)):

                    return res

                rec.auto_validate_stock_receipt()
                rec.write({'state': 'purchase'})

                return res

    def auto_validate_stock_receipt(self):
        tracking_products = self.order_line.filtered(lambda l:l.product_id.tracking!='none')
        if tracking_products:
            raise UserError(_(
                "Products with serial/lot tracking cannot be processed automatically. \n\n"
                "Products requiring manual processing: %s \n\n"
            ) % ', '.join(tracking_products.mapped('product_id.name')))

        for picking in self.picking_ids:
            if picking.state in ('cancel','done'):
                continue

            for move in picking.move_ids:
                move.quantity = move.product_uom_qty

            picking._autoconfirm_picking()
            # picking.with_context(skip_immediate=True).button_validate()

            # if picking.state not in ('done', 'cancel'):
            #     picking.with_context(cancel_backorder=False)._action_done()

            picking.sudo().button_validate()
            # picking.button_validate()

    def action_reset_to_draft(self):
        self.write({'state': 'draft',
                    'approval_level_id': False,
                    'approval_info_line': False,
                    'next_approval_info':False,
                    'level': 0,
                    'user_ids': False,
                    'group_ids': False,
                    })

    def button_draft(self):
        self.write({'state': 'draft',
                    'next_approval_info':False,
                    'approval_level_id': False,
                    'approval_info_line': False,
                    'level': 0,
                    'user_ids': False,
                    'group_ids': False,

                    })
        return {}
