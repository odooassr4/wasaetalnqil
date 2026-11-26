# -*- coding: utf-8 -*-
"""
sale_order_sync.py
------------------
Extends sale.order for remote synchronisation.

Triggers (automatic):
  1. On create (draft)
  2. action_confirm  → state 'sale'
  3. action_lock     → state 'done'

Manual:  "Send to Remote Server" button.

Odoo 18 notes:
  - sale_management module still provides sale.order.
  - action_lock() is the method that moves SO to 'done'/'locked'.
  - We inherit RemoteSyncMixin + sale.order (order matters: Odoo MRO).
"""

import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class SaleOrderSync(models.Model):
    """sale.order extended with remote sync capability."""

    _name         = 'sale.order'
    _inherit      = ['sale.order', 'remote.sync.mixin']
    _description  = 'Sale Order (Remote Sync)'
    _remote_model = 'sale.order'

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
            'partner_id':        partner_id,
            'state':             'draft',
            'client_order_ref':  self.client_order_ref or '',
            'note':              self.note             or '',
        }

    def _build_write_values(self, remote_id):
        return {
            'client_order_ref': self.client_order_ref or '',
            'note':             self.note             or '',
        }

    def _post_hook(self, proxy, uid, cfg, remote_id):
        """Confirm the remote SO if local state is 'sale' or 'done'."""
        if self.state in ('sale', 'done'):
            try:
                proxy.execute_kw(
                    cfg.remote_db, uid, cfg.remote_password,
                    'sale.order', 'action_confirm', [[remote_id]],
                )
            except Exception as exc:
                _logger.warning(
                    '[RemoteSync] Could not confirm remote SO %s: %s', remote_id, exc
                )

    def _get_record_ref(self):
        return self.name or f'SO ID {self.id}'

    # ── Triggers ──────────────────────────────────────────────────────────────

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records:
            try:
                rec._do_sync(action_hint='create')
            except Exception as exc:
                _logger.error(
                    '[RemoteSync] Auto-sync on create failed for SO %s: %s', rec.id, exc
                )
        return records

    def action_confirm(self):
        result = super().action_confirm()
        for rec in self:
            try:
                rec._do_sync(action_hint='update')
            except Exception as exc:
                _logger.error(
                    '[RemoteSync] Auto-sync on confirm failed for SO %s: %s', rec.id, exc
                )
        return result

    def action_lock(self):
        result = super().action_lock()
        for rec in self:
            try:
                rec._do_sync(action_hint='update')
            except Exception as exc:
                _logger.error(
                    '[RemoteSync] Auto-sync on lock failed for SO %s: %s', rec.id, exc
                )
        return result
