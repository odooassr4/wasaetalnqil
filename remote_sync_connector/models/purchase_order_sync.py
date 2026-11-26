# -*- coding: utf-8 -*-
"""
purchase_order_sync.py
----------------------
Extends purchase.order for remote synchronisation.

Triggers (automatic):
  1. button_confirm()  → state 'purchase'
  2. write() intercept → state 'done'

Manual:  "Send to Remote Server" button.

Odoo 18 notes:
  - purchase.order is in the 'purchase' module.
  - State 'purchase' is "In Purchase" (confirmed PO with receipts).
  - State 'done' is locked/completed.
"""

import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class PurchaseOrderSync(models.Model):
    """purchase.order extended with remote sync capability."""

    _name         = 'purchase.order'
    _inherit      = ['purchase.order', 'remote.sync.mixin']
    _description  = 'Purchase Order (Remote Sync)'
    _remote_model = 'purchase.order'

    # ── Mixin overrides ───────────────────────────────────────────────────────

    def _build_search_domain(self):
        if self.remote_sync_id:
            return [('id', '=', self.remote_sync_id)]
        return [('name', '=', self.name)]

    def _build_create_values(self, uid, proxy, cfg):
        SyncService = self.env['remote.sync.service']
        partner_id  = self._get_or_create_remote_partner(
            SyncService, uid, proxy, cfg, self.partner_id
        )
        return {
            'partner_id':  partner_id,
            'state':       'draft',
            'partner_ref': self.partner_ref or '',
            'notes':       self.notes       or '',
        }

    def _build_write_values(self, remote_id):
        return {
            'partner_ref': self.partner_ref or '',
            'notes':       self.notes       or '',
        }

    def _post_hook(self, proxy, uid, cfg, remote_id):
        """Confirm the remote PO when local state is purchase/done."""
        if self.state in ('purchase', 'done'):
            try:
                proxy.execute_kw(
                    cfg.remote_db, uid, cfg.remote_password,
                    'purchase.order', 'button_confirm', [[remote_id]],
                )
            except Exception as exc:
                _logger.warning(
                    '[RemoteSync] Could not confirm remote PO %s: %s', remote_id, exc
                )

    def _get_record_ref(self):
        return self.name or f'PO ID {self.id}'

    # ── Triggers ──────────────────────────────────────────────────────────────

    def button_confirm(self):
        result = super().button_confirm()
        for rec in self:
            try:
                rec._do_sync(action_hint='create')
            except Exception as exc:
                _logger.error(
                    '[RemoteSync] Auto-sync on confirm failed for PO %s: %s', rec.id, exc
                )
        return result

    def write(self, vals):
        result = super().write(vals)
        if vals.get('state') in ('purchase', 'done'):
            for rec in self:
                try:
                    rec._do_sync(action_hint='update')
                except Exception as exc:
                    _logger.error(
                        '[RemoteSync] Auto-sync on state write failed for PO %s: %s',
                        rec.id, exc,
                    )
        return result
