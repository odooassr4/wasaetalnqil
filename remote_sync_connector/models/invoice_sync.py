# -*- coding: utf-8 -*-
"""
invoice_sync.py
---------------
Extends account.move (Invoices & Bills) for remote synchronisation.

Triggers (automatic):
  1. create()      – only for invoice/refund move types
  2. action_post() – after posting, posts on remote too

Manual:  "Send to Remote Server" button (hidden on journal entries).

Odoo 18 notes:
  - account.move covers invoices, bills, refunds, and journal entries.
  - Only move_type in INVOICE_TYPES is synced.
  - action_post() in Odoo 18 is still the standard posting method.
  - journal_id resolution on remote uses type='sale'/'purchase' fallback.
"""

import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)

# Only these move types are relevant for sync
INVOICE_TYPES = ('out_invoice', 'in_invoice', 'out_refund', 'in_refund')


class InvoiceSync(models.Model):
    """account.move extended with remote sync capability."""

    _name         = 'account.move'
    _inherit      = ['account.move', 'remote.sync.mixin']
    _description  = 'Invoice / Bill (Remote Sync)'
    _remote_model = 'account.move'

    # ── Mixin overrides ───────────────────────────────────────────────────────

    def _build_search_domain(self):
        if self.remote_sync_id:
            return [('id', '=', self.remote_sync_id)]
        # name may be '/' for drafts; fall back to move_type + partner
        if self.name and self.name != '/':
            return [('name', '=', self.name), ('move_type', '=', self.move_type)]
        return [
            ('move_type',  '=', self.move_type),
            ('partner_id.name', '=', self.partner_id.name if self.partner_id else False),
            ('ref',        '=', self.ref or False),
        ]

    def _build_create_values(self, uid, proxy, cfg):
        SyncService = self.env['remote.sync.service']
        partner_id  = self._get_or_create_remote_partner(
            SyncService, uid, proxy, cfg, self.partner_id
        )
        journal_id  = self._get_remote_journal(proxy, uid, cfg)
        return {
            'move_type':        self.move_type,
            'partner_id':       partner_id,
            'journal_id':       journal_id,
            'invoice_date':     str(self.invoice_date)     if self.invoice_date     else False,
            'invoice_date_due': str(self.invoice_date_due) if self.invoice_date_due else False,
            'ref':              self.ref                   or '',
            'narration':        self.narration             or '',
        }

    def _build_write_values(self, remote_id):
        return {
            'ref':       self.ref       or '',
            'narration': self.narration or '',
        }

    def _post_hook(self, proxy, uid, cfg, remote_id):
        """Post the remote invoice if the local one is already posted."""
        if self.state == 'posted':
            try:
                proxy.execute_kw(
                    cfg.remote_db, uid, cfg.remote_password,
                    'account.move', 'action_post', [[remote_id]],
                )
            except Exception as exc:
                _logger.warning(
                    '[RemoteSync] Could not post remote invoice %s: %s', remote_id, exc
                )

    def _get_record_ref(self):
        return self.name or self.ref or f'Move ID {self.id}'

    # ── Journal resolution ────────────────────────────────────────────────────

    def _get_remote_journal(self, proxy, uid, cfg):
        """Match the journal by name; fall back to first sale/purchase journal."""
        SyncService = self.env['remote.sync.service']
        jname = self.journal_id.name if self.journal_id else ''
        if jname:
            existing = SyncService.remote_search(
                proxy, uid, cfg, 'account.journal',
                [('name', '=', jname)], fields_list=['id'],
            )
            if existing:
                return existing[0]['id']

        # Fallback: pick any journal of the right type
        jtype = 'sale' if self.move_type.startswith('out') else 'purchase'
        fallback = proxy.execute_kw(
            cfg.remote_db, uid, cfg.remote_password,
            'account.journal', 'search', [[('type', '=', jtype)]], {'limit': 1},
        )
        return fallback[0] if fallback else False

    # ── Triggers ──────────────────────────────────────────────────────────────

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records:
            if rec.move_type in INVOICE_TYPES:
                try:
                    rec._do_sync(action_hint='create')
                except Exception as exc:
                    _logger.error(
                        '[RemoteSync] Auto-sync on create failed for invoice %s: %s',
                        rec.id, exc,
                    )
        return records

    def action_post(self):
        result = super().action_post()
        for rec in self:
            if rec.move_type in INVOICE_TYPES:
                try:
                    rec._do_sync(action_hint='update')
                except Exception as exc:
                    _logger.error(
                        '[RemoteSync] Auto-sync on post failed for invoice %s: %s',
                        rec.id, exc,
                    )
        return result

    # ── Guard manual button for non-invoice moves ─────────────────────────────

    def action_send_to_remote(self):
        self.ensure_one()
        if self.move_type not in INVOICE_TYPES:
            return self._notify(
                'Not an Invoice',
                'Only customer invoices, vendor bills and refunds are synced.',
                'warning',
            )
        return self._do_sync(action_hint='manual')
