{
    'name': 'Advanced Analytical Reporting',
    'version': '18.0.1.0.0',
    'category': 'Accounting',
    'summary': 'Advanced analytical reporting with profit tracking and dashboards',
    'description': """
        Advanced Analytical Reporting Module
        =====================================
        * Track expenses from vendor bills
        * Monitor real income from customer invoices
        * Calculate expected income from quotations
        * Real-time profit calculations
        * Interactive dashboards with drill-down
        * Pivot and graph views
    """,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'depends': ['account', 'analytic', 'sale'],
    'data': [
        'security/ir.model.access.csv',
        'security/security_groups.xml',
        'views/analytical_report_views.xml',
        'views/analytical_dashboard_views.xml',
        'views/menu_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'analytical_reporting/static/src/css/analytical_dashboard.css',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}