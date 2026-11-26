# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    def button_draft(self):
        """Override button_draft to also reset linked payment to draft."""
        res = super(AccountMove, self).button_draft()

        for move in self:
            if move.move_type == 'in_invoice':
                # Find linked payment
                payment = move._find_existing_payment()

                if not payment:
                    continue

                # 1️⃣ Remove reconciliations on bill payable lines
                move.line_ids.filtered(
                    lambda l: l.account_id.account_type == 'liability_payable'
                ).remove_move_reconcile()

                # 2️⃣ Remove reconciliations on payment payable lines
                payment.move_id.line_ids.filtered(
                    lambda l: l.account_id.account_type == 'liability_payable'
                ).remove_move_reconcile()

                # 3️⃣ Reset payment to draft ONLY if posted
                if payment.state == 'paid' or payment.state == 'in_process':
                    payment.action_draft()

        return res

    def _find_existing_payment(self):
        """Find any payment previously linked to this bill."""
        self.ensure_one()

        # 1st: search via partial reconcile (when bill is posted & reconciled)
        self.env.cr.execute("""
            SELECT DISTINCT ap.id
            FROM account_payment ap
            JOIN account_move am ON am.id = ap.move_id
            JOIN account_move_line aml ON aml.move_id = am.id
            JOIN account_partial_reconcile apr
                ON apr.credit_move_id = aml.id OR apr.debit_move_id = aml.id
            JOIN account_move_line aml2
                ON (apr.debit_move_id = aml2.id OR apr.credit_move_id = aml2.id)
                AND aml2.id != aml.id
            WHERE aml2.move_id = %s
              AND ap.state != 'cancel'
            LIMIT 1
        """, (self.id,))

        row = self.env.cr.fetchone()
        if row:
            return self.env['account.payment'].browse(row[0])

        # 2nd: after reset to draft reconciliation is removed so search by ref + partner
        # memo field is stored as ref on account.move (the payment's journal entry)
        # ref = f'Payment for {self.name}'
        ref = f'%{self.name}%'

        self.env.cr.execute("""
            SELECT ap.id
            FROM account_payment ap
            JOIN account_move am ON am.id = ap.move_id
            WHERE am.ref like %s
              AND ap.payment_type = 'outbound'
              AND ap.state != 'cancel'
            LIMIT 1
        """, (ref,))

        row = self.env.cr.fetchone()
        if row:
            return self.env['account.payment'].browse(row[0])

        return False

    # def _update_existing_payment(self, payment):
    #     """Reset existing payment to draft, update values, and re-post."""
    #     self.ensure_one()
    #
    #     purchase_user = False
    #     if self.invoice_origin:
    #         purchase = self.env['purchase.order'].search([
    #             ('name', '=', self.invoice_origin)
    #         ], limit=1)
    #
    #         if purchase and purchase.user_id:
    #             purchase_user = purchase.user_id
    #
    #         # 🔹 Find employee linked to Purchase Order user
    #         employee = self.env['hr.employee'].search([
    #             ('user_id', '=', purchase_user.id)
    #         ], limit=1)
    #
    #         # 🔹 Fallback to current user
    #
    #         # 🔹 Errors
    #         if not employee:
    #             raise UserError(_(
    #                 'No employee found for user "%s". '
    #                 'Please create an employee record linked to this user.'
    #             ) % purchase_user.name)
    #     employee = self.env['hr.employee'].search([
    #         ('user_id', '=', purchase_user.id)
    #     ], limit=1)
    #     # 1️⃣ Remove reconciliations on bill payable lines
    #     self.line_ids.filtered(
    #         lambda l: l.account_id.account_type == 'liability_payable'
    #     ).remove_move_reconcile()
    #
    #     # 2️⃣ Remove reconciliations on payment payable lines
    #     payment.move_id.line_ids.filtered(
    #         lambda l: l.account_id.account_type == 'liability_payable'
    #     ).remove_move_reconcile()
    #
    #     # 3️⃣ Reset payment to draft ONLY if posted
    #     #    action_draft() on account.payment also resets its move_id internally
    #     if payment.state == 'posted':
    #         payment.action_draft()
    #
    #     # 4️⃣ At this point payment.state and payment.move_id.state should both be draft
    #     #    Log a warning if something is still off
    #     if payment.move_id.state not in ('draft', 'cancel'):
    #         raise UserError(_(
    #             'Cannot reset payment move to draft. '
    #             'Current move state: "%s". '
    #             'Please reset it manually.'
    #         ) % payment.move_id.state)
    #
    #     # 5️⃣ Write updated values while in draft
    #     payment.write({
    #         'payment_type': 'outbound',
    #         'partner_type': 'supplier',
    #         'partner_id': self.partner_id.id,
    #         'amount': self.amount_total,
    #         'currency_id': self.currency_id.id,
    #         'date': self.invoice_date or fields.Date.context_today(self),
    #         'journal_id': employee.journal_id.id if employee and employee.journal_id else payment.journal_id.id ,
    #         'payment_method_line_id': self._get_payment_method_line(employee.journal_id),
    #         'memo': _('Payment for %s') % self.name,
    #     })
    #
    #     # 6️⃣ Re-post payment
    #     if payment.state == 'draft':
    #         payment.action_post()
    #         if payment.state == 'in_process':
    #             payment.action_validate()
    #
    #     # 7️⃣ Flush all pending writes to DB before reconcile
    #     self.env['account.move.line'].flush_model()
    #     self.env['account.payment'].flush_model()
    #     self.env['account.move'].flush_model()
    #     self._do_reconcile(payment)

    def _update_existing_payment(self, payment):
        """Reset existing payment to draft, update values, and re-post."""
        self.ensure_one()

        employee = False
        purchase_user = False

        if self.invoice_origin:
            purchase = self.env['purchase.order'].search([
                ('name', '=', self.invoice_origin)
            ], limit=1)

            if purchase and purchase.user_id:
                purchase_user = purchase.user_id

            if purchase_user:
                employee = self.env['hr.employee'].search([
                    ('user_id', '=', purchase_user.id)
                ], limit=1)

                if not employee:
                    raise UserError(_(
                        'No employee found for user "%s". '
                        'Please create an employee record linked to this user.'
                    ) % purchase_user.name)

        # 1) Remove reconciliations on bill payable lines
        self.line_ids.filtered(
            lambda l: l.account_id.account_type == 'liability_payable'
        ).remove_move_reconcile()

        # 2) Remove reconciliations on payment payable lines
        payment.move_id.line_ids.filtered(
            lambda l: l.account_id.account_type == 'liability_payable'
        ).remove_move_reconcile()

        # 3) Reset payment to draft if posted
        if payment.state == 'posted':
            payment.action_draft()

        # 4) Ensure payment move is in draft or cancel
        if payment.move_id.state not in ('draft', 'cancel'):
            raise UserError(_(
                'Cannot reset payment move to draft. '
                'Current move state: "%s". '
                'Please reset it manually.'
            ) % payment.move_id.state)

        # 5) Determine journal
        journal = employee.journal_id if (employee and employee.journal_id) else payment.journal_id

        # 6) Get payment method line (ID, not record)
        payment_method_line_id = self._get_payment_method_line(journal)

        # 7) Update payment
        payment.write({
            'payment_type': 'outbound',
            'partner_type': 'supplier',
            'partner_id': self.partner_id.id,
            'amount': self.amount_total,
            'currency_id': self.currency_id.id,
            'date': self.invoice_date or fields.Date.context_today(self),
            'journal_id': journal.id,
            'payment_method_line_id': payment_method_line_id or False,
            'memo': _('Payment for %s') % self.name,
        })

        # 8) Re-post payment
        if payment.state == 'draft':
            payment.action_post()
            if payment.state == 'in_process':
                payment.action_validate()

        # 9) Flush
        self.env['account.move.line'].flush_model()
        self.env['account.payment'].flush_model()
        self.env['account.move'].flush_model()

        # 10) Reconcile
        self._do_reconcile(payment)

    def action_post(self):
        """Override action_post to auto-create and reconcile payment for vendor bills."""
        res = super(AccountMove, self).action_post()

        for move in self:
            # Only process vendor bills (in_invoice)

            if move.move_type == 'in_invoice' and move.state == 'posted':
                existing_payment = self._find_existing_payment()
                if existing_payment:
                    move._update_existing_payment(existing_payment)
                else:
                    move._auto_create_payment()


        return res

    def _do_reconcile(self, payment):
        """Reconcile the payment with the vendor bill using direct DB reads."""
        self.ensure_one()

        # Flush all pending ORM writes to DB first
        self.env['account.move.line'].flush_model()

        # Read payment payable lines directly from DB (bypasses stale ORM cache)
        self.env.cr.execute("""
               SELECT aml.id
               FROM account_move_line aml
               JOIN account_account aa ON aa.id = aml.account_id
               WHERE aml.move_id = %s
                 AND aa.account_type = 'liability_payable'
                 AND aml.reconciled = FALSE
           """, (payment.move_id.id,))

        payment_line_ids = [r[0] for r in self.env.cr.fetchall()]

        # Read bill payable lines directly from DB
        self.env.cr.execute("""
               SELECT aml.id
               FROM account_move_line aml
               JOIN account_account aa ON aa.id = aml.account_id
               WHERE aml.move_id = %s
                 AND aa.account_type = 'liability_payable'
                 AND aml.reconciled = FALSE
           """, (self.id,))

        bill_line_ids = [r[0] for r in self.env.cr.fetchall()]

        if not bill_line_ids:
            raise UserError(_(
                'No payable lines found on bill "%s" to reconcile.'
            ) % self.name)

        if not payment_line_ids:
            raise UserError(_(
                'No payable lines found on payment to reconcile with bill "%s".'
            ) % self.name)

        bill_lines = self.env['account.move.line'].browse(bill_line_ids)
        payment_lines = self.env['account.move.line'].browse(payment_line_ids)

        (bill_lines + payment_lines).reconcile()

    def _auto_create_payment(self):
        """Automatically create, post, and reconcile payment for vendor bill."""
        self.ensure_one()
        purchase_user = False
        if self.invoice_origin:
            purchase = self.env['purchase.order'].search([
                ('name', '=', self.invoice_origin)
            ], limit=1)

            if purchase and purchase.user_id:
                purchase_user = purchase.user_id

            # 🔹 Find employee linked to Purchase Order user
            employee = self.env['hr.employee'].search([
                ('user_id', '=', purchase_user.id)
            ], limit=1)

            # 🔹 Fallback to current user

            # 🔹 Errors
            if not employee:
                raise UserError(_(
                    'No employee found for user "%s". '
                    'Please create an employee record linked to this user.'
                ) % purchase_user.name)

            # Prepare payment values
            payment_vals = {
                'payment_type': 'outbound',
                'partner_type': 'supplier',
                'partner_id': self.partner_id.id,
                'amount': self.amount_total,
                'currency_id': self.currency_id.id,
                'date': fields.Date.context_today(self),
                'journal_id': employee.journal_id.id,
                'payment_method_line_id': self._get_payment_method_line(employee.journal_id),
                'memo': _('Payment for %s') % self.name,
            }

            if employee.journal_id:

                # raise UserError(_(
                #     'Employee "%s" does not have a payment journal configured. '
                #     'Please set the Payment Journal in Employee Settings.'
                # ) % employee.name)
                # Create payment
                payment = self.env['account.payment'].create(payment_vals)

                # Post payment
                payment.action_post()

                # 5️⃣ Automatic reconciliation with vendor bill
                # Get payable lines from the bill (liability account)
                bill_lines = self.line_ids.filtered(
                    lambda l: l.account_id.account_type == 'liability_payable'
                              and not l.reconciled
                              and l.partner_id == self.partner_id
                )

                # Get payable lines from payment journal entry
                payment_lines = payment.move_id.line_ids.filtered(
                    lambda l: l.account_id.account_type == 'liability_payable'
                              and not l.reconciled
                              and l.partner_id == self.partner_id
                )

                # Reconcile if both exist
                if bill_lines and payment_lines:
                    (bill_lines + payment_lines).reconcile()
                if payment.state == 'in_process':
                    payment.action_validate()

                return payment

        return True
        # Reconcile payment with bill
        # self._reconcile_payment(payment)

    def _get_payment_method_line(self, journal):
        """Get available payment method line for the journal."""
        payment_method_line = journal.outbound_payment_method_line_ids.filtered(
            lambda l: l.payment_method_id.code == 'manual'
        )[:1]

        if not payment_method_line:
            # Fallback to any available outbound method
            payment_method_line = journal.outbound_payment_method_line_ids[:1]

        if not payment_method_line:
            raise UserError(_(
                'No outbound payment method found for journal "%s". '
                'Please configure payment methods for this journal.'
            ) % journal.name)

        return payment_method_line.id

    def _reconcile_payment(self, payment):
        """Reconcile the payment with the vendor bill."""
        self.ensure_one()

        # Get payable line from bill
        bill_lines = self.line_ids.filtered(
            lambda l: l.account_id.account_type == 'liability_payable' and not l.reconciled
        )

        # Get payment line
        payment_lines = payment.move_id.line_ids.filtered(
            lambda l: l.account_id.account_type == 'liability_payable' and not l.reconciled
        )

        # Reconcile
        if bill_lines and payment_lines:
            (bill_lines + payment_lines).reconcile()
