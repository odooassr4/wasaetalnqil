# -*- coding: utf-8 -*-
# Copyright (C) Softhealer Technologies.
{
    "name": "Electronic invoice KSA - Point of sale | Saudi Invoice QR Code  | Invoice based on TLV Base64 string QR Code | Saudi Electronic Invoice with Base64 TLV QRCode",
    'author': 'Softhealer Technologies',
    'website': 'https://www.softhealer.com',
    "support": "support@softhealer.com",
    'version': '0.0.3',
    'category': "Point of Sale",
    'summary': "Electronic invoice KSA POS Saudi Electronic Invoice for POS Receipt Saudi VAT E-Invoice for POS Electronic Pos QR Saudi Saudi VAT E Invoice for POS Electronic Invoice with QR code arabic translations saudi pos Invoice Arabic headers arabic name all pos in one retail ksa retail saudi retail KSA saudi retail electronic saudi ksa saudi ksa electronic Odoo",
    'description': """This module allows you to print a Saudi electronic invoice with a QR code in a POS receipt. You can customize the size (height and width) and position of QRCode on POS receipts (top & bottom). You can print POS receipts in regional and global languages, such as Arabic and English so you can print product names and company address in both languages in POS receipt. You can print receipt QRCode elements that include VAT, tax information, and other elements as needed. We provide a POS order line notes option and POS users can print the order line notes in the receipt. As per Saudi Arabia Zakat's regulations to apply specific terms to the electronic invoice by 4th of Dec 2021.""",
    "depends": ["point_of_sale","l10n_sa_pos"],
    "data": [
        'views/pos_payment_method_views.xml',
        'views/product_product_views.xml',
        'views/res_company_views.xml',
        'views/res_config_settings_views.xml',
        'views/res_partner_views.xml',
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            "sh_electronic_pos_qr_saudi/static/src/css/arabic_fonts.css",
            "sh_electronic_pos_qr_saudi/static/src/overrides/models/models.js",
            "sh_electronic_pos_qr_saudi/static/src/overrides/components/TicketScreen/TicketScreen.js",
            "sh_electronic_pos_qr_saudi/static/src/overrides/components/order_receipt_saudi/order_receipt.scss",
            "sh_electronic_pos_qr_saudi/static/src/app/order_receipt_saudi/order_receipt_saudi.js",
            "sh_electronic_pos_qr_saudi/static/src/app/order_receipt_saudi/order_receipt_saudi.xml",
            "sh_electronic_pos_qr_saudi/static/src/overrides/components/order_receipt_saudi/receipt_screen.js",
            "sh_electronic_pos_qr_saudi/static/src/overrides/components/order_receipt_saudi/receipt_screen.xml",
            
        ],
    },
    'images': ['static/description/background.png', ],
    "license": "OPL-1",
    "installable": True,
    "application": True,
    "autoinstall": False,
    "price": 55,
    "currency": "EUR"
}
