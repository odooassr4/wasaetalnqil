# -*- coding: utf-8 -*-
"""
sync_service.py  (Odoo 18 - cloud-server fixed)
------------------------------------------------
ROOT CAUSES FOR CLOUD FAILURES — all fixed here
================================================
1. SSL/HTTPS  – old code always used plain Transport even for https:// URLs.
                Cloud Odoo servers use HTTPS. Plain Transport fails silently.
                FIX: auto-detect scheme → SafeTransport for https://.

2. SSL cert   – some VPS/cloud hosts use self-signed or Let's Encrypt certs
                that Python rejects.
                FIX: skip_ssl_verify config option + custom SSLContext.

3. HTTP 3xx   – http:// URL but server redirects to https://.
                xmlrpc.client does NOT follow redirects, it just raises
                ProtocolError 301/302/307/308 with no explanation.
                FIX: detect 3xx and show "change to https://" message.

4. Large files – big attachments can hit nginx client_max_body_size (default 1MB).
                FIX: max_attachment_size_mb config field; skip oversized files
                with a warning instead of crashing the whole sync.

5. Base64 bug – att.datas from Odoo ORM is bytes that are ALREADY base64-
                encoded. Old code called base64.b64encode() on them again,
                producing double-encoded garbage on the remote.
                FIX: only .decode('utf-8') the bytes; never re-encode.

6. Trailing slash – nginx strips /xmlrpc/2/* when URL has trailing slash.
                FIX: always strip before appending endpoint.
"""

import logging
import socket
import ssl
import xmlrpc.client

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT   = 60     # generous default for cloud latency
_DEFAULT_MAX_MB    = 25     # skip attachments larger than this by default
_BYTES_PER_MB      = 1024 * 1024


# ─────────────────────────────────────────────────────────────────────────────
# Custom transports (timeout + optional SSL bypass)
# ─────────────────────────────────────────────────────────────────────────────

class _TimeoutTransport(xmlrpc.client.Transport):
    """Plain HTTP transport with configurable socket timeout."""
    def __init__(self, timeout=_DEFAULT_TIMEOUT, **kw):
        super().__init__(**kw)
        self._timeout = timeout

    def make_connection(self, host):
        conn = super().make_connection(host)
        conn.timeout = self._timeout
        return conn


class _TimeoutSafeTransport(xmlrpc.client.SafeTransport):
    """
    HTTPS transport with configurable timeout and optional cert verification bypass.
    Skip verification only in dev / when the remote has a self-signed cert.
    """
    def __init__(self, timeout=_DEFAULT_TIMEOUT, verify_ssl=True, **kw):
        super().__init__(**kw)
        self._timeout    = timeout
        self._verify_ssl = verify_ssl

    def make_connection(self, host):
        conn = super().make_connection(host)
        conn.timeout = self._timeout
        if not self._verify_ssl:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode    = ssl.CERT_NONE
            conn._context      = ctx
        return conn


# ─────────────────────────────────────────────────────────────────────────────
# Service model
# ─────────────────────────────────────────────────────────────────────────────

class RemoteSyncService(models.TransientModel):
    """Stateless XML-RPC service layer.  No persistent fields."""

    _name        = 'remote.sync.service'
    _description = 'Remote Sync – RPC Service'

    # ── Proxy builder ─────────────────────────────────────────────────────────

    @api.model
    def _build_proxy(self, base_url, endpoint,
                     timeout=_DEFAULT_TIMEOUT, verify_ssl=True):
        """
        Return an xmlrpc.client.ServerProxy using the correct transport.

          https://... → _TimeoutSafeTransport  (HTTPS + timeout)
          http://...  → _TimeoutTransport      (plain + timeout)

        Trailing slash is stripped before the endpoint is appended.
        """
        clean_url = base_url.strip().rstrip('/')
        full_url  = clean_url + endpoint

        if clean_url.lower().startswith('https://'):
            transport = _TimeoutSafeTransport(
                timeout=timeout, verify_ssl=verify_ssl
            )
        else:
            transport = _TimeoutTransport(timeout=timeout)

        _logger.debug(
            '[RemoteSync] Proxy → %s  timeout=%ss  ssl_verify=%s',
            full_url, timeout, verify_ssl,
        )
        return xmlrpc.client.ServerProxy(
            full_url, transport=transport, allow_none=True
        )

    # ── Authentication ────────────────────────────────────────────────────────

    @api.model
    def _authenticate(self, url, db, username, password,
                      timeout=_DEFAULT_TIMEOUT, verify_ssl=True):
        """
        Authenticate against /xmlrpc/2/common and return remote UID (int).
        Raises UserError with a clear, actionable message for every failure type.
        """
        try:
            common = self._build_proxy(url, '/xmlrpc/2/common', timeout, verify_ssl)
            uid    = common.authenticate(db, username, password, {})

            # authenticate() returns False or 0 on bad credentials
            if not uid:
                raise UserError(
                    'Authentication failed.\n\n'
                    f'  URL      : {url}\n'
                    f'  Database : {db}\n'
                    f'  Username : {username}\n\n'
                    'Check:\n'
                    '  - Password is correct\n'
                    '  - Database name is correct (it is case-sensitive)\n'
                    '  - User exists and is NOT archived on the remote\n'
                    '  - User has the "Technical" access right to use the API'
                )

            _logger.info(
                '[RemoteSync] Auth OK — remote UID %s @ %s / %s', uid, url, db
            )
            return int(uid)

        except UserError:
            raise

        except xmlrpc.client.ProtocolError as exc:
            # HTTP redirect: server wants https but user typed http
            if exc.errcode in (301, 302, 307, 308):
                https_url = url.replace('http://', 'https://', 1)
                raise UserError(
                    f'HTTP {exc.errcode} redirect — the server is redirecting to HTTPS.\n\n'
                    f'Change your URL to:  {https_url}'
                )
            if exc.errcode in (401, 403):
                raise UserError(
                    f'HTTP {exc.errcode} — server refused the connection.\n\n'
                    'Possible causes:\n'
                    '  - IP whitelist / firewall blocking this server\n'
                    '  - HTTP basic-auth configured on nginx/apache\n'
                    f'  - Raw error: {exc.errmsg}'
                )
            raise UserError(
                f'HTTP {exc.errcode} from {url}: {exc.errmsg}\n'
                'Verify the URL is correct and the Odoo server is running.'
            )

        except ssl.SSLCertVerificationError as exc:
            raise UserError(
                f'SSL Certificate Error: {exc}\n\n'
                'The remote server certificate could not be verified.\n'
                'Fix: enable "Skip SSL Verification" in the sync configuration,\n'
                'OR install a valid Let\'s Encrypt certificate on the remote server.'
            )

        except ssl.SSLError as exc:
            raise UserError(f'SSL error when connecting to {url}: {exc}')

        except socket.timeout:
            raise UserError(
                f'Connection timed out after {timeout} seconds.\n\n'
                f'URL: {url}\n'
                'Check:\n'
                '  - The URL is reachable from this server\n'
                '  - Outbound HTTPS (port 443) or HTTP (port 8069) is allowed\n'
                '  - The remote Odoo service is running\n'
                '  - Try increasing the RPC Timeout in configuration'
            )

        except (ConnectionRefusedError, OSError) as exc:
            raise UserError(
                f'Cannot connect to {url}: {exc}\n\n'
                'Check:\n'
                '  - URL is correct (include https:// or http://)\n'
                '  - Remote Odoo service is running\n'
                '  - Port is open in the firewall (443 for HTTPS, 8069 for direct)\n'
                '  - No proxy or VPN blocking the connection'
            )

        except Exception as exc:
            raise UserError(
                f'Unexpected error during authentication: {type(exc).__name__}: {exc}'
            )

    # ── Main connect entry-point ──────────────────────────────────────────────

    @api.model
    def connect(self):
        """
        Load the active configuration, authenticate, return (uid, proxy, cfg).
        This is the single entry-point called by all sync models.
        """
        cfg        = self.env['remote.sync.config'].get_active_config()
        timeout    = cfg.rpc_timeout or _DEFAULT_TIMEOUT
        verify_ssl = not cfg.skip_ssl_verify

        uid   = self._authenticate(
            cfg.remote_url, cfg.remote_db,
            cfg.remote_username, cfg.remote_password,
            timeout=timeout, verify_ssl=verify_ssl,
        )
        proxy = self._build_proxy(
            cfg.remote_url, '/xmlrpc/2/object',
            timeout=timeout, verify_ssl=verify_ssl,
        )
        return uid, proxy, cfg

    # ── CRUD helpers ──────────────────────────────────────────────────────────

    @api.model
    def remote_search(self, proxy, uid, cfg, model,
                      domain, fields_list=None, limit=1):
        """Search remote; return list of dicts or []."""
        fields_list = fields_list or ['id']
        ids = proxy.execute_kw(
            cfg.remote_db, uid, cfg.remote_password,
            model, 'search', [domain], {'limit': limit},
        )
        if not ids:
            return []
        return proxy.execute_kw(
            cfg.remote_db, uid, cfg.remote_password,
            model, 'read', [ids], {'fields': fields_list},
        )

    @api.model
    def remote_create(self, proxy, uid, cfg, model, values):
        """Create a record on the remote; return new remote ID."""
        remote_id = proxy.execute_kw(
            cfg.remote_db, uid, cfg.remote_password,
            model, 'create', [values],
        )
        _logger.info('[RemoteSync] Created %s → remote ID %s', model, remote_id)
        return remote_id

    @api.model
    def remote_write(self, proxy, uid, cfg, model, remote_id, values):
        """Update a record on the remote."""
        result = proxy.execute_kw(
            cfg.remote_db, uid, cfg.remote_password,
            model, 'write', [[remote_id], values],
        )
        _logger.info('[RemoteSync] Updated %s[%s]', model, remote_id)
        return result

    @api.model
    def remote_call(self, proxy, uid, cfg, model, method, args=None, kwargs=None):
        """Call an arbitrary method on a remote model."""
        return proxy.execute_kw(
            cfg.remote_db, uid, cfg.remote_password,
            model, method, args or [], kwargs or {},
        )

    # ══════════════════════════════════════════════════════════════════════════
    # Attachment synchronisation
    # ══════════════════════════════════════════════════════════════════════════

    @api.model
    def sync_attachments(self, proxy, uid, cfg,
                         local_record, remote_model, remote_id):
        """
        Push EVERY attachment of local_record to the remote record.

        Per-attachment algorithm
        ------------------------
        1. Read binary via sudo() — avoids ACL issues.
        2. Check file size against max_attachment_size_mb — skip if too large.
        3. att.datas is already base64-encoded bytes from Odoo ORM.
           Just .decode('utf-8') to get a str for XML-RPC.
           NEVER call base64.b64encode() again — that would double-encode.
        4. Search remote for (res_model, res_id, name) — create or update.

        Failures on individual attachments are logged but do not abort the sync.
        """
        if not cfg.sync_attachments:
            return

        attachments = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', local_record._name),
            ('res_id',    '=', local_record.id),
        ])

        if not attachments:
            _logger.debug(
                '[RemoteSync] No attachments for %s[%s].',
                local_record._name, local_record.id,
            )
            return

        _logger.info(
            '[RemoteSync] Syncing %d attachment(s) for %s[%s] → %s[%s]',
            len(attachments), local_record._name, local_record.id,
            remote_model, remote_id,
        )

        max_bytes = (cfg.max_attachment_size_mb or _DEFAULT_MAX_MB) * _BYTES_PER_MB

        for att in attachments:
            try:
                self._push_single_attachment(
                    proxy, uid, cfg, att,
                    remote_model, remote_id, max_bytes,
                )
            except Exception as exc:
                _logger.error(
                    '[RemoteSync] Attachment "%s" (ID %s) failed: %s',
                    att.name, att.id, exc,
                )

    @api.model
    def _push_single_attachment(self, proxy, uid, cfg,
                                att, remote_model, remote_id, max_bytes):
        """Push one ir.attachment to the remote server."""
        att_sudo = att.sudo()

        # ── 1. Build base64 payload ───────────────────────────────────────────
        if att_sudo.type == 'url':
            file_data_b64 = None          # URL attachments carry no binary
        else:
            raw_datas = att_sudo.datas    # bytes, already b64-encoded by ORM
            if not raw_datas:
                _logger.warning(
                    '[RemoteSync] Attachment "%s" has no data — skipped.', att.name
                )
                return

            # Size check: raw_datas is base64 so actual file is ~75% of this
            if len(raw_datas) > max_bytes:
                _logger.warning(
                    '[RemoteSync] Attachment "%s" is %.1f MB — exceeds limit of %.0f MB, skipped.',
                    att.name,
                    len(raw_datas) / _BYTES_PER_MB,
                    max_bytes / _BYTES_PER_MB,
                )
                return

            # CORRECT: datas is already base64 bytes — just decode to str
            if isinstance(raw_datas, bytes):
                file_data_b64 = raw_datas.decode('utf-8')
            else:
                file_data_b64 = raw_datas   # already a str (shouldn't happen)

        # ── 2. Search for existing attachment on remote ───────────────────────
        existing_ids = proxy.execute_kw(
            cfg.remote_db, uid, cfg.remote_password,
            'ir.attachment', 'search',
            [[
                ('res_model', '=', remote_model),
                ('res_id',    '=', remote_id),
                ('name',      '=', att.name),
            ]],
            {'limit': 1},
        )

        # ── 3. Build values dict ──────────────────────────────────────────────
        att_vals = {
            'name':      att_sudo.name,
            'type':      att_sudo.type,
            'res_model': remote_model,
            'res_id':    remote_id,
            'mimetype':  att_sudo.mimetype or 'application/octet-stream',
        }
        if att_sudo.description:
            att_vals['description'] = att_sudo.description
        if file_data_b64 is not None:
            att_vals['datas'] = file_data_b64
        if att_sudo.type == 'url' and att_sudo.url:
            att_vals['url'] = att_sudo.url

        # ── 4. Create or update ───────────────────────────────────────────────
        if existing_ids:
            proxy.execute_kw(
                cfg.remote_db, uid, cfg.remote_password,
                'ir.attachment', 'write', [existing_ids, att_vals],
            )
            _logger.info(
                '[RemoteSync] Updated attachment "%s" on %s[%s].',
                att.name, remote_model, remote_id,
            )
        else:
            new_id = proxy.execute_kw(
                cfg.remote_db, uid, cfg.remote_password,
                'ir.attachment', 'create', [att_vals],
            )
            _logger.info(
                '[RemoteSync] Created attachment "%s" (remote att ID %s) on %s[%s].',
                att.name, new_id, remote_model, remote_id,
            )

    # ══════════════════════════════════════════════════════════════════════════
    # Generic sync dispatcher (used by sync_mixin._do_sync as fallback)
    # ══════════════════════════════════════════════════════════════════════════

    @api.model
    def sync_record(self, local_record, remote_model, search_domain,
                    create_values_fn, write_values_fn=None, post_hook_fn=None):
        """
        Full create-or-update cycle including attachment sync.
        Returns (remote_id, action_str).
        """
        uid, proxy, cfg = self.connect()

        existing = self.remote_search(proxy, uid, cfg, remote_model, search_domain)

        if existing:
            remote_id = existing[0]['id']
            if write_values_fn:
                self.remote_write(proxy, uid, cfg, remote_model,
                                  remote_id, write_values_fn(remote_id))
            if post_hook_fn:
                post_hook_fn(proxy, uid, cfg, remote_id)
            action = 'update'
        else:
            remote_id = self.remote_create(proxy, uid, cfg, remote_model,
                                           create_values_fn())
            if post_hook_fn:
                post_hook_fn(proxy, uid, cfg, remote_id)
            action = 'create'

        # Always sync attachments after any create or update
        self.sync_attachments(proxy, uid, cfg, local_record, remote_model, remote_id)

        return remote_id, action
