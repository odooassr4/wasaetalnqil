# -*- coding: utf-8 -*-
{
    'name': 'Attachment Viewer Enhancement',
    'version': '18.0.1.0.0',
    'category': 'Tools',
    'summary': 'View attachments (images/PDFs) directly in forms - Odoo 18',
    'description': """
        Attachment Viewer Enhancement for Odoo 18
        ==========================================
        * View images and PDFs directly in form views
        * Preview attachments without downloading
        * Support for multiple file types
        * Gallery view for images
        * Integrated PDF viewer
        * Compatible with Odoo 18 OWL framework
    """,
    'author': 'Your Company',
    'depends': ['base', 'web'],
    'data': [],
    'assets': {
        'web.assets_backend': [
            'attachment_viewer/static/src/js/attachment_viewer_field.js',
            'attachment_viewer/static/src/xml/attachment_viewer_templates.xml',
            'attachment_viewer/static/src/css/attachment_viewer.css',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
