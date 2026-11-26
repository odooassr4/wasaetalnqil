{
    'name': 'Elegant Menu Sidebar',
    'version': '18.0.1.0.0',
    'category': 'Productivity',
    'summary': "Show every menu of the active app in a stylish left panel with smooth expanding submenus",
    'description': """
Elegant Menu Sidebar
====================
* Relocates the active app's navigation from the top bar into a modern,
  always-on left panel, so nothing stays buried inside dropdowns.
* Submenus expand and collapse with a fluid accordion motion.
* Highlights the item you are on, indents by menu depth, and includes an
  instant search box to filter long menus.
* Steps out of the way automatically: hidden on the home screen, on small
  screens, and in apps that have no sub-menus.
* Compatible with both Odoo Community and Enterprise.
    """,
    'author': 'Mindscript Technologies',
    'maintainer': 'Mindscript Technologies',
    'website': 'https://www.mindscriptech.com/',
    'support': 'info@mindscriptech.com',
    'license': 'OPL-1',
    'depends': ['web'],
    'assets': {
        'web.assets_backend': [
            'mindscript_menu_sidebar/static/src/sidebar/**/*',
            # dark-mode styles only belong to the dark color-scheme bundle
            ('remove', 'mindscript_menu_sidebar/static/src/sidebar/**/*.dark.scss'),
        ],
        'web.assets_web_dark': [
            'mindscript_menu_sidebar/static/src/sidebar/**/*.dark.scss',
        ],
    },
    'images': ['static/description/banner.gif'],
    'installable': True,
    'auto_install': False,
    'application': False,
}
