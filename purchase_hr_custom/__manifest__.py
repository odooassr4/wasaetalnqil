# -*- coding: utf-8 -*-
{
    'name': 'Custom Purchase & HR Module',
    'version': '18.0.1.0.0',
    'category': 'Customization',
    'summary': 'Extended Purchase, HR, and Accounting with custom workflows',
    'description': """
        Custom Odoo 18 Module
        =====================
        * Custom security groups (Salesman, Manager, Super Manager, Director)
        * Extended HR Employee with journal and account fields
        * Enhanced Purchase Order with attachments, amount, and project
        * Automatic payment creation and reconciliation on vendor bills
        * Computed total balance per user
    """,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'depends': [
        'base',
        'hr',
        'purchase',
        'account','sale_project',
        'project_purchase','analytic','sh_purchase_dynamic_approval'
    ],
    'data': [
        # Security
        'security/security_groups.xml',
        'security/ir.model.access.csv',
        'security/record_rules.xml',
        
        # Views
        'views/purchase_order_views_users.xml',
        'views/hr_employee_views.xml',
        'views/purchase_order_views.xml',
        'views/purchase_order_views_users.xml',
        'views/account_move.xml',

        # 'views/purchase_order_sales_man_views.xml',
        'views/sale_order_view.xml',
'views/views.xml',
        
        # Data
        'data/product_data.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
