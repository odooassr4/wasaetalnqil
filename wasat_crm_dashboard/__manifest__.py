{
    'name': 'Wasat CRM & Sales Dashboard',
    'version': '18.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Salesperson dashboard: KPIs, pipeline, team comparison, geography, opportunities and breakdowns',
    'author': 'Wasat',
    'license': 'LGPL-3',
    'depends': ['crm', 'sale_crm'],
    'data': [
        'views/dashboard_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'wasat_crm_dashboard/static/src/dashboard/**/*',
        ],
    },
    'installable': True,
    'application': False,
}
