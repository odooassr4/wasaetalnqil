# -*- coding: utf-8 -*-
{
    "name": "Security User Roles",
    "version": "18.0.1.1.6",
    "category": "Extra Tools",
    "author": "faOtools",
    "website": "https://faotools.com/apps/18.0/security-user-roles-18-0-security-user-roles-906",
    "license": "Other proprietary",
    "application": True,
    "installable": True,
    "auto_install": False,
    "depends": [
        "mail"
    ],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/data.xml",
        "data/cron.xml",
        "views/res_users.xml",
        "views/security_role.xml",
        "views/res_config_settings.xml"
    ],
    "assets": {},
    "demo": [
        
    ],
    "external_dependencies": {},
    "summary": "The tool combines users in roles and simplifies security group assigning. Access group management. Users mass updating. Access groups management. User access roles. User group roles. Access manager. base_user_role. Access organizational structure. Odoo user rights. Odoo user roles. Access rights. User security roles",
    "description": """
For the full details look at static/description/index.html
* Features *- Temporary user blocking and activation
#odootools_proprietary""",
    "images": [
        "static/description/main.png"
    ],
    "price": "38.0",
    "currency": "EUR",
    "post_init_hook": "post_init_hook",
    "live_test_url": "https://faotools.com/my/tickets/newticket?&url_app_id=99&ticket_version=18.0&url_type_id=3",
}