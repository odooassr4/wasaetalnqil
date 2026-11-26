# -*- coding: utf-8 -*-
"""
remote_config.py  (Odoo 18 - cloud-server fixed)
-------------------------------------------------
Configuration model for the remote Odoo 18 server.

New fields added for cloud compatibility
-----------------------------------------
  skip_ssl_verify        – disable SSL certificate verification (self-signed certs)
  max_attachment_size_mb – skip attachments larger than this (nginx body size limit)
  use_api_key            – use an API key instead of password (Odoo 16+ feature)
  remote_api_key         – the API key value
"""

import logging
import ssl
import socket
import xmlrpc.client

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class RemoteSyncConfig(models.Model):
    """
    Persistent configuration for one remote Odoo 18 server.
    Settings → Technical → Remote Sync Connector → Configuration
    """
    _name        = 'remote.sync.config'
    _description = 'Remote Sync Connector – Configuration'
    _rec_name    = 'name'
    _order       = 'sequence, id'

    # ── Identity ──────────────────────────────────────────────────────────────
    sequence = fields.Integer(default=10)
    name     = fields.Char(
        string='Configuration Name',
        required=True,
        default='Remote Odoo 18',
    )
    active = fields.Boolean(default=True)

    # ── Connection ────────────────────────────────────────────────────────────
    remote_url = fields.Char(
        string='Remote Server URL',
        required=True,
        help=(
            'Full URL including scheme.\n'
            'Examples:\n'
            '  https://erp.company.com          ← cloud (recommended)\n'
            '  https://erp.company.com:8069     ← cloud with port\n'
            '  http://192.168.1.50:8069         ← local/dev only\n'
            'No trailing slash.'
        ),
    )
    remote_db = fields.Char(
        string='Remote Database Name',
        required=True,
        help='Exact database name — case-sensitive.',
    )
    remote_username = fields.Char(
        string='Remote Username (Email)',
        required=True,
    )
    remote_password = fields.Char(
        string='Remote Password',
        password=True,
        help='Leave blank if using an API Key instead.',
    )

    # ── API Key (preferred for cloud Odoo) ────────────────────────────────────
    use_api_key = fields.Boolean(
        string='Use API Key',
        default=False,
        help=(
            'Odoo 16+ supports API keys as a safer alternative to passwords.\n'
            'Generate one in: Remote → Settings → Account Security → API Keys.'
        ),
    )
    remote_api_key = fields.Char(
        string='API Key',
        password=True,
        help='Paste the API key generated on the remote server.',
    )

    # ── Options ───────────────────────────────────────────────────────────────
    sync_attachments = fields.Boolean(
        string='Sync Attachments',
        default=True,
    )
    max_attachment_size_mb = fields.Integer(
        string='Max Attachment Size (MB)',
        default=25,
        help=(
            'Attachments larger than this limit are skipped to avoid hitting\n'
            'the web server body size limit (nginx default: 1 MB, often increased).\n'
            'Set to 0 to disable the check.'
        ),
    )
    rpc_timeout = fields.Integer(
        string='RPC Timeout (seconds)',
        default=60,
        help='Increase for slow cloud servers or large payloads.',
    )
    skip_ssl_verify = fields.Boolean(
        string='Skip SSL Verification',
        default=False,
        help=(
            'Disable SSL certificate verification.\n'
            'Use ONLY for development servers with self-signed certificates.\n'
            'NEVER enable this in production — it removes HTTPS security.'
        ),
    )

    # ── Status ────────────────────────────────────────────────────────────────
    connection_status = fields.Selection(
        selection=[
            ('not_tested', 'Not Tested'),
            ('success',    'Connected'),
            ('failed',     'Failed'),
        ],
        string='Status',
        default='not_tested',
        readonly=True,
    )
    last_test_date    = fields.Datetime(string='Last Tested',  readonly=True)
    last_test_message = fields.Text(string='Last Result',      readonly=True)

    # ── Constraint ────────────────────────────────────────────────────────────
    _sql_constraints = [
        (
            'unique_url_db',
            'UNIQUE(remote_url, remote_db)',
            'A configuration for this URL + database already exists.',
        )
    ]

    # ── Helpers ───────────────────────────────────────────────────────────────

    @api.model
    def get_active_config(self):
        """Return the first active config or raise a helpful error."""
        cfg = self.search([('active', '=', True)], limit=1, order='sequence asc')
        if not cfg:
            raise UserError(
                'No active Remote Sync configuration found.\n'
                'Go to: Settings → Technical → Remote Sync Connector → Configuration'
            )
        return cfg

    def _effective_password(self):
        """Return API key if enabled, otherwise password."""
        self.ensure_one()
        if self.use_api_key and self.remote_api_key:
            return self.remote_api_key
        return self.remote_password

    # ── Test Connection ───────────────────────────────────────────────────────

    def action_test_connection(self):
        """Authenticate against the remote and show a notification."""
        self.ensure_one()

        url        = (self.remote_url or '').strip().rstrip('/')
        db         = (self.remote_db or '').strip()
        username   = (self.remote_username or '').strip()
        password   = self._effective_password()
        timeout    = self.rpc_timeout or 60
        verify_ssl = not self.skip_ssl_verify

        # Pre-flight checks
        if not url:
            return self._fail_test('Remote Server URL is empty.')
        if not db:
            return self._fail_test('Remote Database Name is empty.')
        if not username:
            return self._fail_test('Remote Username is empty.')
        if not password:
            return self._fail_test('Remote Password / API Key is empty.')

        if url.startswith('http://') and 'localhost' not in url and '127.0.0.1' not in url:
            _logger.warning(
                '[RemoteSync] URL uses http:// for a non-local host. '
                'Cloud servers almost always require https://'
            )

        try:
            # Build the correct transport
            if url.startswith('https://'):
                if verify_ssl:
                    transport = xmlrpc.client.SafeTransport()
                else:
                    ctx = ssl.create_default_context()
                    ctx.check_hostname = False
                    ctx.verify_mode    = ssl.CERT_NONE
                    transport = xmlrpc.client.SafeTransport(context=ctx)
            else:
                transport = xmlrpc.client.Transport()

            # Inject timeout
            _orig_make = transport.make_connection
            _t         = timeout
            def _make_with_timeout(host):
                c = _orig_make(host)
                c.timeout = _t
                return c
            transport.make_connection = _make_with_timeout

            common = xmlrpc.client.ServerProxy(
                f'{url}/xmlrpc/2/common',
                transport=transport,
                allow_none=True,
            )
            uid = common.authenticate(db, username, password, {})

            if not uid:
                return self._fail_test(
                    'Authentication returned empty UID.\n\n'
                    f'  URL:      {url}\n'
                    f'  Database: {db}\n'
                    f'  Username: {username}\n\n'
                    'Check credentials and that the user is active on the remote.'
                )

            msg = f'Connected successfully!\nRemote UID: {uid}'
            self.write({
                'connection_status': 'success',
                'last_test_date':    fields.Datetime.now(),
                'last_test_message': msg,
            })
            return self._notify('Connection Successful', msg, 'success')

        except xmlrpc.client.ProtocolError as exc:
            if exc.errcode in (301, 302, 307, 308):
                msg = (
                    f'HTTP {exc.errcode} redirect — server is forcing HTTPS.\n\n'
                    f'Change your URL from:\n  {url}\nTo:\n  {url.replace("http://","https://",1)}'
                )
            elif exc.errcode in (401, 403):
                msg = (
                    f'HTTP {exc.errcode} — server rejected the connection.\n'
                    'This usually means IP whitelisting or nginx basic-auth is blocking you.\n'
                    f'Detail: {exc.errmsg}'
                )
            else:
                msg = f'HTTP {exc.errcode}: {exc.errmsg}'
            return self._fail_test(msg)

        except ssl.SSLCertVerificationError as exc:
            return self._fail_test(
                f'SSL Certificate Error: {exc}\n\n'
                'Enable "Skip SSL Verification" if using a self-signed certificate.'
            )

        except ssl.SSLError as exc:
            return self._fail_test(f'SSL Error: {exc}')

        except socket.timeout:
            return self._fail_test(
                f'Timed out after {timeout}s.\n'
                f'URL: {url}\n'
                'Check the URL, firewall rules, and that Odoo is running.'
            )

        except (ConnectionRefusedError, OSError) as exc:
            return self._fail_test(
                f'Cannot connect: {exc}\n\n'
                f'URL: {url}\n'
                'Check the URL scheme (https:// vs http://), port, and firewall.'
            )

        except Exception as exc:
            return self._fail_test(f'{type(exc).__name__}: {exc}')

    def _fail_test(self, msg):
        self.write({
            'connection_status': 'failed',
            'last_test_date':    fields.Datetime.now(),
            'last_test_message': msg,
        })
        _logger.warning('[RemoteSync] Test connection failed: %s', msg)
        return self._notify('Connection Failed', msg, 'danger', sticky=True)

    @staticmethod
    def _notify(title, message, msg_type, sticky=False):
        return {
            'type': 'ir.actions.client',
            'tag':  'display_notification',
            'params': {
                'title':   title,
                'message': message,
                'type':    msg_type,
                'sticky':  sticky,
            },
        }
