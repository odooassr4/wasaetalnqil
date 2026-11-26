# -*- coding: utf-8 -*-
{
    'name': 'Form Control Buttons',
    'summary': 'Replace icon-only form Save button with plain text "Save" globally',
    'version': '18.0.1.0.0',
    'author': 'ERP23',
    'website': 'https://erp-23.com',
    'category': 'Web',
    'license': 'LGPL-3',
    'support': 'erp23@brainstation-23.com',
    'depends': ['web'],
    'data': [],
    'images':['static/description/banner.gif'],
    'assets': {
        'web.assets_backend': [
            '/form_control_buttons_18_0/static/src/css/save_button_text.css',
            '/form_control_buttons_18_0/static/src/js/save_button_text.js',
        ],
    },
    'installable': True,
    'application': False,
    'company': 'ERP23',
}

