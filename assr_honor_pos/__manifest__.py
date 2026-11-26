# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name': 'Assr Honor Pos',
    'version': '0.1',
    'category': 'Point of Sales',
    'description': """
    """,
    'depends': [
        'point_of_sale',
    ],
    'data': [
        "security/groups.xml"
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            'assr_honor_pos/static/src/**/*',
        ],

    },
    'installable': True,
    'auto_install': True,
    'license': 'OEEL-1',
}
