# -*- coding: utf-8 -*-
#################################################################################
# Author      : Anand MC
# License     : LGPL-3
#################################################################################
{
    'name': "Save Discard Button",
    'summary': """Save And Discard button in all models makes bigger""",
    'category': 'Sales',
    'version': '0.1',
    "author": "AMC",
    "maintainer": "AMC",
    "email": "anand.mc.ofcl@gmail.com",
    'depends': ['base', 'web'],
    'assets': {
        'web.assets_backend': [
            'save_discard_btton/static/src/**/*',
        ],
    },
    "images": ['static/description/banner.png','static/description/icon.png'],
    'installable': True,
    'auto_install': False,
    "application": False,
    "price": 0,
    "currency": 'USD',
    'license': 'LGPL-3',
}
