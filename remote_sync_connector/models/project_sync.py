# -*- coding: utf-8 -*-
"""
project_sync.py
---------------
Extends project.project for remote synchronisation.

Trigger:  On create (automatic).
Manual:   "Send to Remote Server" button on project form.

Odoo 18 notes:
  - project.project still lives in the 'project' module.
  - User field is project_user_id in Odoo 18 (was user_id in earlier versions).
  - We inherit RemoteSyncMixin for all shared fields and orchestration logic.
"""

import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class ProjectSync(models.Model):
    """project.project extended with remote sync capability."""

    _name            = 'project.project'
    _inherit         = ['project.project', 'remote.sync.mixin']
    _description     = 'Project (Remote Sync)'
    _remote_model    = 'project.project'

    # ── Mixin overrides ───────────────────────────────────────────────────────

    def _build_search_domain(self):
        if self.remote_sync_id:
            return [('id', '=', self.remote_sync_id)]
        return [('name', '=', self.name)]

    def _build_create_values(self, uid, proxy, cfg):
        return {
            'name':        self.name,
            'description': self.description or '',
            'active':      self.active,
        }

    def _build_write_values(self, remote_id):
        return {
            'name':        self.name,
            'description': self.description or '',
            'active':      self.active,
        }

    def _get_record_ref(self):
        return self.name or f'Project ID {self.id}'

    # ── Trigger: on create ────────────────────────────────────────────────────

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records:
            try:
                rec._do_sync(action_hint='create')
            except Exception as exc:
                _logger.error(
                    '[RemoteSync] Auto-sync on create failed for project %s: %s',
                    rec.id, exc,
                )
        return records
