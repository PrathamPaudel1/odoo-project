# -*- coding: utf-8 -*-
{
    'name': 'Employee Leave Tracker',
    'version': '19.0.1.0.0',
    'summary': 'Track employee leave requests',
    'sequence': 1,
    'author': 'Pratham',
    'category': 'Human Resources',
    'depends': ['base', 'mail'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/leave_views.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
