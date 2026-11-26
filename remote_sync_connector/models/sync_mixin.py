# -*- coding: utf-8 -*-
"""
sync_mixin.py  (imported via models/__init__.py as part of the package)
------------------------------------------------------------------------
AbstractModel mixin that provides:
  - Shared tracking fields  (remote_sync_id, sync_status, last_sync_date)
  - _do_sync()              – orchestrates connect → create/update → attach → log
  - _notify()               – display_notification helper
  - action_send_to_remote() – manual button handler

Every sync model inherits this mixin PLUS its target Odoo model.

Odoo 18 note:
  AbstractModel fields declared here are inherited by concrete models.
  No SQL table is created for the mixin itself.
"""

import logging
from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class RemoteSyncMixin(models.AbstractModel):
    """
    Shared behaviour for all remote-sync-enabled models.
    Concrete models must implement _remote_model, _build_search_domain(),
    _build_create_values(), _build_write_values(), and optionally _post_hook().
    """
    _name = 'remote.sync.mixin'
    _description = 'Remote Sync Mixin'

    # ── Tracking fields added to every synced model ───────────────────────────
    remote_sync_id = fields.Integer(
        string='Remote Record ID',
        copy=False,
        index=True,
        help='ID of this record on the remote Odoo 18 server.',
    )
    last_sync_date = fields.Datetime(
        string='Last Sync Date',
        copy=False,
        readonly=True,
    )
    sync_status = fields.Selection(
        selection=[
            ('not_synced', 'Not Synced'),
            ('synced',     'Synced'),
            ('error',      'Error'),
        ],
        string='Sync Status',
        default='not_synced',
        copy=False,
        readonly=True,
    )

    # ── Sub-classes must set these class attributes ────────────────────────────
    _remote_model = None          # e.g. 'sale.order'

    # ── Internal helpers that sub-classes override ─────────────────────────────

    def _build_search_domain(self):
        """Return the domain used to locate this record on the remote server."""
        raise NotImplementedError(f'{self._name}._build_search_domain() not implemented')

    def _build_create_values(self, uid, proxy, cfg):
        """Return dict of values to pass to remote_create()."""
        raise NotImplementedError(f'{self._name}._build_create_values() not implemented')

    def _build_write_values(self, remote_id):
        """Return dict of values to pass to remote_write().  Override as needed."""
        return {}

    def _post_hook(self, proxy, uid, cfg, remote_id):
        """
        Optional hook called after create (and after update when overridden).
        Used e.g. to call action_post / action_confirm on the remote record.
        """
        pass

    # ── Attachment count helper ───────────────────────────────────────────────

    def _attachment_count(self):
        return self.env['ir.attachment'].sudo().search_count([
            ('res_model', '=', self._name),
            ('res_id',    '=', self.id),
        ])

    # ══════════════════════════════════════════════════════════════════════════
    # Core orchestrator
    # ══════════════════════════════════════════════════════════════════════════

    def _do_sync(self, action_hint='manual'):
        """
        Full sync cycle for a single record:
          connect → search → create/update → post_hook → sync_attachments → log
        Returns an ir.actions.client notification dict for display in the UI.
        """
        self.ensure_one()

        SyncService = self.env['remote.sync.service']
        SyncLog     = self.env['remote.sync.log']
        record_ref  = self._get_record_ref()

        try:
            uid, proxy, cfg = SyncService.connect()
            search_domain   = self._build_search_domain()

            existing = SyncService.remote_search(
                proxy, uid, cfg, self._remote_model, search_domain
            )

            if existing:
                remote_id = existing[0]['id']
                write_vals = self._build_write_values(remote_id)
                if write_vals:
                    SyncService.remote_write(
                        proxy, uid, cfg, self._remote_model, remote_id, write_vals
                    )
                self._post_hook(proxy, uid, cfg, remote_id)
                action = 'update'
            else:
                create_vals = self._build_create_values(uid, proxy, cfg)
                remote_id   = SyncService.remote_create(
                    proxy, uid, cfg, self._remote_model, create_vals
                )
                self._post_hook(proxy, uid, cfg, remote_id)
                action = 'create'

            # ── Always sync attachments ───────────────────────────────────────
            att_count = self._attachment_count()
            SyncService.sync_attachments(
                proxy, uid, cfg, self, self._remote_model, remote_id
            )

            # ── Persist tracking fields ───────────────────────────────────────
            self.sudo().write({
                'remote_sync_id': remote_id,
                'last_sync_date': fields.Datetime.now(),
                'sync_status':    'synced',
            })

            SyncLog.log_sync(
                model_name=self._name,
                record_id=self.id,
                action=action,
                status='success',
                remote_id=remote_id,
                record_ref=record_ref,
                attachment_count=att_count,
                message=(
                    f'{self._remote_model} {action} on remote server '
                    f'(remote ID {remote_id}).  '
                    f'{att_count} attachment(s) synced.'
                ),
            )

            return self._notify(
                title=f'Synced ({action})',
                message=(
                    f'"{record_ref}" {action} on remote server '
                    f'(ID {remote_id}).  {att_count} attachment(s) pushed.'
                ),
                msg_type='success',
            )

        except Exception as exc:
            error_msg = str(exc)
            self.sudo().write({'sync_status': 'error'})
            SyncLog.log_sync(
                model_name=self._name,
                record_id=self.id,
                action=action_hint,
                status='failed',
                record_ref=record_ref,
                message=error_msg,
            )
            _logger.error(
                '[RemoteSync] %s[%s] ref=%s failed: %s',
                self._name, self.id, record_ref, error_msg,
            )
            return self._notify(
                title='Remote Sync Failed',
                message=error_msg,
                msg_type='danger',
                sticky=True,
            )

    # ── Manual button (all forms) ─────────────────────────────────────────────

    def action_send_to_remote(self):
        """Called by the 'Send to Remote Server' button and Action Server entries."""
        self.ensure_one()
        return self._do_sync(action_hint='manual')

    # ── Subclass helpers ──────────────────────────────────────────────────────

    def _get_record_ref(self):
        """Return a human-readable identifier for use in log messages."""
        for fname in ('name', 'display_name'):
            val = getattr(self, fname, None)
            if val:
                return str(val)
        return f'ID {self.id}'

    @staticmethod
    def _notify(title, message, msg_type, sticky=False):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title':   title,
                'message': message,
                'type':    msg_type,
                'sticky':  sticky,
            },
        }

    # ── Partner resolution helper (shared across models) ─────────────────────

    def _get_or_create_remote_partner(self, SyncService, uid, proxy, cfg, partner):
        """
        Find *partner* on the remote server by name+email, or create it if absent.
        Returns the remote partner ID (int).
        """
        if not partner:
            return False

        domain = [('name', '=', partner.name)]
        if partner.email:
            domain.append(('email', '=', partner.email))

        existing = SyncService.remote_search(proxy, uid, cfg, 'res.partner', domain,
                                             fields_list=['id'])
        if existing:
            return existing[0]['id']

        vals = {
            'name':          partner.name,
            'email':         partner.email         or '',
            'phone':         partner.phone         or '',
            'mobile':        partner.mobile        or '',
            'street':        partner.street        or '',
            'street2':       partner.street2       or '',
            'city':          partner.city          or '',
            'zip':           partner.zip           or '',
            'is_company':    partner.is_company,
            'supplier_rank': partner.supplier_rank,
            'customer_rank': partner.customer_rank,
        }
        return SyncService.remote_create(proxy, uid, cfg, 'res.partner', vals)
