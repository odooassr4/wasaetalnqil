# -*- coding: utf-8 -*-
"""
sync_log.py
-----------
Persistent log of every synchronisation attempt.
One record per sync event; never auto-deleted so admins have a full audit trail.
"""

import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class RemoteSyncLog(models.Model):
    """Audit log – one record per sync attempt (automatic or manual)."""

    _name = 'remote.sync.log'
    _description = 'Remote Sync – Audit Log'
    _order = 'sync_date desc, id desc'
    # Keep logs forever; disable default deletion of old transient records
    _transient = False

    # ── What was synced ───────────────────────────────────────────────────────
    model_name = fields.Char(
        string='Model',
        required=True,
        index=True,
        help='Technical model name, e.g. sale.order',
    )
    record_id = fields.Integer(
        string='Local Record ID',
        required=True,
        index=True,
    )
    record_ref = fields.Char(
        string='Reference',
        help='Human-readable identifier (order number, invoice number, project name…)',
    )

    # ── How & when ────────────────────────────────────────────────────────────
    action = fields.Selection(
        selection=[
            ('create',          'Create'),
            ('update',          'Update'),
            ('push_attachment', 'Push Attachment'),
            ('manual',          'Manual Push'),
        ],
        string='Action',
        required=True,
    )
    sync_date = fields.Datetime(
        string='Date',
        default=fields.Datetime.now,
        required=True,
        index=True,
    )

    # ── Outcome ───────────────────────────────────────────────────────────────
    status = fields.Selection(
        selection=[
            ('success', 'Success'),
            ('failed',  'Failed'),
        ],
        string='Status',
        required=True,
        index=True,
    )
    remote_id = fields.Integer(
        string='Remote Record ID',
        help='ID of the record on the remote Odoo instance (0 = unknown).',
    )
    attachment_count = fields.Integer(
        string='Attachments Synced',
        default=0,
    )
    message = fields.Text(string='Message / Error Detail')

    # ── Computed display name ─────────────────────────────────────────────────
    name = fields.Char(
        string='Name',
        compute='_compute_name',
        store=True,
    )

    @api.depends('model_name', 'record_ref', 'record_id', 'sync_date')
    def _compute_name(self):
        for rec in self:
            ref = rec.record_ref or f'ID {rec.record_id}'
            rec.name = f'[{rec.model_name}] {ref} @ {rec.sync_date}'

    # ── Helper called by every sync model ─────────────────────────────────────

    @api.model
    def log_sync(
        self,
        model_name,
        record_id,
        action,
        status,
        message='',
        remote_id=None,
        record_ref='',
        attachment_count=0,
    ):
        """
        Create a sync log entry.  Called from every sync method via try/except.

        :param model_name:        e.g. 'sale.order'
        :param record_id:         Local record ID (int).
        :param action:            'create' | 'update' | 'push_attachment' | 'manual'
        :param status:            'success' | 'failed'
        :param message:           Description or traceback string.
        :param remote_id:         Remote record ID if known.
        :param record_ref:        Human-readable ref (order number, name…).
        :param attachment_count:  Number of attachments pushed in this operation.
        :return:                  New remote.sync.log record.
        """
        vals = {
            'model_name':       model_name,
            'record_id':        record_id,
            'action':           action,
            'status':           status,
            'message':          message or '',
            'sync_date':        fields.Datetime.now(),
            'attachment_count': attachment_count,
        }
        if remote_id:
            vals['remote_id'] = remote_id
        if record_ref:
            vals['record_ref'] = str(record_ref)

        log = self.sudo().create(vals)

        if status == 'failed':
            _logger.warning(
                '[RemoteSync] FAILED  %s[%s] ref=%s  %s',
                model_name, record_id, record_ref, message,
            )
        else:
            _logger.info(
                '[RemoteSync] SUCCESS %s[%s] ref=%s → remote %s  attachments=%s',
                model_name, record_id, record_ref, remote_id, attachment_count,
            )
        return log
