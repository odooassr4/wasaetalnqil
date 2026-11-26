# -*- coding: utf-8 -*-
{
    'name': 'Remote Sync Connector',
    'version': '18.0.1.0.0',
    'category': 'Technical',
    'summary': 'Sync Projects, Sales, Purchases, Invoices & Payments to a remote Odoo 18 server via XML-RPC',
    'description': """
Remote Sync Connector — Odoo 18
================================
Bidirectional synchronisation connector that pushes local records and ALL their
attachments to a remote Odoo 18 instance using standard XML-RPC.

Supported objects
-----------------
* project.project  – on create
* sale.order       – on create / confirm / done
* purchase.order   – on confirm / purchase / done
* account.move     – on create / post  (invoices & bills)
* account.payment  – on post           (vendor & customer)

Features
--------
* Settings panel  : Settings → Technical → Remote Sync Connector
* Test Connection button with live feedback
* Automatic triggers via model overrides + ir.automation rules
* Manual "Send to Remote Server" button on every form + Action Server entries
* Full attachment sync (base64, duplicate-safe, ALL attachments per record)
* remote.sync.log audit trail per attempt
* Graceful timeout / auth error handling with user notifications
    """,
    'author': 'Custom Development',
    'depends': [
        'base',
        'project',
        'sale_management',
        'purchase',
        'account',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/security_groups.xml',
        'views/remote_config_views.xml',
        'views/sync_log_views.xml',
        # 'views/sync_panel_template.xml',
        'views/project_sync_views.xml',
        'views/sale_order_sync_views.xml',
        'views/purchase_order_sync_views.xml',
        'views/invoice_sync_views.xml',
        'views/payment_sync_views.xml',
        'views/menu_views.xml',
        'data/action_server_data.xml',
        # 'data/automated_actions_data.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
    'icon': '/remote_sync_connector/static/description/icon.png',
}
