{
    'name': 'Sales Discount Approval',
    'version': '19.0.1.0.0',
    'category': 'Sales',
    'summary': 'Require approval for high line discounts before confirming quotations',
    'author': 'Hamza Zalloum',
    'depends': ['sale_management', 'mail'],
    'data': [
    'security/security.xml',
    'security/ir.model.access.csv',
    'views/res_config_settings_views.xml',
    'views/sale_order_views.xml',
    'views/sale_discount_approval_log_views.xml',
    'reports/sale_order_report.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
    'application': False,
}