# -*- coding: utf-8 -*-
from odoo import models, fields


class HrLeaveType(models.Model):
    _name        = 'hr.leave.type'
    _description = 'Leave Type'
    _order       = 'name asc'

    name = fields.Char(string='Leave Type', required=True)
    max_days = fields.Integer(string='Maximum Days Allowed', default=30)
    requires_approval = fields.Boolean(string='Requires Approval', default=True)
    color = fields.Integer(string='Color')
    active = fields.Boolean(string='Active', default=True)

    _sql_constraints = [
        ('unique_leave_type_name', 'UNIQUE(name)',
         'A leave type with this name already exists!'),
    ]