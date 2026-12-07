# -*- coding: utf-8 -*-
{
    'name': 'Wasaet Al-Naqil - Quotation Report',
    'version': '18.0.1.2.0',
    'summary': 'Branded Arabic quotation / sale order PDF with product images',
    'description': """
Replaces the standard "Quotation / Order" PDF of sale orders with the
Wasaet Al-Naqil branded design: company header with logo, quotation band,
customer and offer details, order lines with product images, totals with
VAT, terms and signature block.
    """,
    'category': 'Sales',
    'author': 'Wasaet Al-Naqil',
    'license': 'LGPL-3',
    'depends': ['sale'],
    'data': [
        'views/sale_order_views.xml',
        'report/paperformat.xml',
        'report/sale_order_report.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'wasat_quotation_report/static/src/product_gallery/*',
        ],
    },
    'installable': True,
    'application': False,
}
