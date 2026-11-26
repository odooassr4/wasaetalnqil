# -*- coding: utf-8 -*-
"""
payment_sync.py
---------------
Extends account.payment (Vendor & Customer payments) for remote synchronisation.

Triggers (automatic):
  1. action_post() – on validation

Manual:  "Send to Remote Server" button + Action Server entry.

Odoo 18 notes:
  - account.payment still has payment_type ('inbound'/'outbound')
    and partner_type ('customer'/'supplier').
  - journal_id is required for creation; we resolve by name or fall back
    to any bank/cash journal on the remote.
  - currency resolution uses ISO code (e.g. 'USD', 'EUR').
  - action_post() is unchanged in Odoo 18.
"""

import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class PaymentSync(models.Model):
    """account.payment extended with remote sync capability."""

    _name         = 'account.payment'
    _inherit      = ['account.payment', 'remote.sync.mixin']
    _description  = 'Payment (Remote Sync)'
    _remote_model = 'account.payment'

    # ── Mixin overrides ───────────────────────────────────────────────────────

    def _build_search_domain(self):
        if self.remote_sync_id:
            return [('id', '=', self.remote_sync_id)]
        domain = [('payment_type', '=', self.payment_type)]
        if self.name:
            domain.append(('name', '=', self.name))
        return domain

    def _build_create_values(self, uid, proxy, cfg):
        SyncService  = self.env['remote.sync.service']
        partner_id   = self._get_or_create_remote_partner(
            SyncService, uid, proxy, cfg, self.partner_id
        )
        journal_id   = self._get_remote_journal(proxy, uid, cfg)
        currency_id  = self._get_remote_currency(proxy, uid, cfg)

        return {
            'payment_type': self.payment_type,
            'partner_type': self.partner_type or 'customer',
            'partner_id':   partner_id,
            'amount':       self.amount,
            'date':         str(self.date) if self.date else False,

            'memo':         self.memo      or '',
            'journal_id':   journal_id,
            'currency_id':  currency_id,
        }

    def _build_write_values(self, remote_id):
        return {

            'memo': self.memo or '',
        }

    def _post_hook(self, proxy, uid, cfg, remote_id):
        """Validate the remote payment when local state is 'posted'."""
        if self.state == 'posted':
            try:
                proxy.execute_kw(
                    cfg.remote_db, uid, cfg.remote_password,
                    'account.payment', 'action_post', [[remote_id]],
                )
            except Exception as exc:
                _logger.warning(
                    '[RemoteSync] Could not post remote payment %s: %s', remote_id, exc
                )

    def _get_record_ref(self):
        return self.name or f'Payment ID {self.id}'

    # ── Remote lookup helpers ─────────────────────────────────────────────────

    def _get_remote_journal(self, proxy, uid, cfg):
        """Match payment journal by name; fall back to any bank/cash journal."""
        SyncService = self.env['remote.sync.service']
        jname = self.journal_id.name if self.journal_id else ''
        if jname:
            existing = SyncService.remote_search(
                proxy, uid, cfg, 'account.journal',
                [('name', '=', jname)], fields_list=['id'],
            )
            if existing:
                return existing[0]['id']

        # Fallback
        fallback = proxy.execute_kw(
            cfg.remote_db, uid, cfg.remote_password,
            'account.journal', 'search',
            [[('type', 'in', ['bank', 'cash'])]],
            {'limit': 1},
        )
        return fallback[0] if fallback else False

    def _get_remote_currency(self, proxy, uid, cfg):
        """Resolve currency by ISO name (e.g. 'USD')."""
        SyncService   = self.env['remote.sync.service']
        currency_name = self.currency_id.name if self.currency_id else 'USD'
        existing = SyncService.remote_search(
            proxy, uid, cfg, 'res.currency',
            [('name', '=', currency_name)],
            fields_list=['id'],
        )
        return existing[0]['id'] if existing else False

    # ── Trigger ───────────────────────────────────────────────────────────────

    def action_post(self):
        result = super().action_post()
        for rec in self:
            try:
                rec._do_sync(action_hint='create')
            except Exception as exc:
                _logger.error(
                    '[RemoteSync] Auto-sync on post failed for payment %s: %s',
                    rec.id, exc,
                )
        return result
