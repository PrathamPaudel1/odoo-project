# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import date, timedelta


class HrLeaveRequest(models.Model):

    _name        = 'hr.leave.request'
    _description = 'Employee Leave Request'
    _order       = 'date_from desc'
    _rec_name    = 'employee_name'
    _inherit     = ['mail.thread', 'mail.activity.mixin']

    # ── Basic fields ──────────────────────────────────────────────
    employee_name = fields.Char(
        string='Employee Name',
        required=True,
        tracking=True
    )
    department = fields.Char(string='Department')

    leave_type_id = fields.Many2one(
        comodel_name='hr.leave.type',
        string='Leave Type',
        required=True,
        ondelete='restrict',
        tracking=True
    )

    date_from = fields.Date(string='From Date', required=True, tracking=True)
    date_to   = fields.Date(string='To Date',   required=True, tracking=True)

    number_of_days = fields.Integer(
        string='Number of Days',
        compute='_compute_number_of_days',
        store=True
    )

    reason = fields.Text(string='Reason', tracking=True)

    state = fields.Selection(
        selection=[
            ('draft',     'Draft'),
            ('confirmed', 'Confirmed'),
            ('approved',  'Approved'),
            ('rejected',  'Rejected'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='draft',
        tracking=True
    )

    # ── Computed field ────────────────────────────────────────────
    @api.depends('date_from', 'date_to')
    def _compute_number_of_days(self):
        for rec in self:
            if rec.date_from and rec.date_to:
                delta = rec.date_to - rec.date_from
                rec.number_of_days = delta.days + 1
            else:
                rec.number_of_days = 0

    # ── onchange ──────────────────────────────────────────────────
    @api.onchange('leave_type_id')
    def _onchange_leave_type(self):
        if self.leave_type_id and self.leave_type_id.requires_approval:
            return {
                'warning': {
                    'title': 'Approval Required',
                    'message': '%s requires manager approval before it is granted.'
                               % self.leave_type_id.name,
                }
            }

    # ── Constraints ───────────────────────────────────────────────
    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rec in self:
            if rec.date_from and rec.date_to:
                if rec.date_to < rec.date_from:
                    raise ValidationError('End date cannot be before start date!')

    @api.constrains('number_of_days', 'leave_type_id')
    def _check_max_days(self):
        for rec in self:
            if rec.leave_type_id and rec.number_of_days:
                max_allowed = rec.leave_type_id.max_days
                if rec.number_of_days > max_allowed:
                    raise ValidationError(
                        'You requested %d days but %s only allows %d days maximum.'
                        % (rec.number_of_days, rec.leave_type_id.name, max_allowed)
                    )

    # ── Override create ───────────────────────────────────────────
    def create(self, vals):
        if vals.get('employee_name'):
            vals['employee_name'] = vals['employee_name'].strip().title()
        record = super().create(vals)
        record.message_post(
            body='Leave request created for %s' % record.employee_name,
            message_type='notification'
        )
        return record

    # ── Override write ────────────────────────────────────────────
    def write(self, vals):
        for rec in self:
            if rec.state == 'approved' and 'leave_type_id' in vals:
                raise ValidationError(
                    'You cannot change the leave type of an approved request!'
                )
        return super().write(vals)

    # ── State transition methods ──────────────────────────────────
    def action_confirm(self):
        for rec in self:
            rec.state = 'confirmed'

    def action_approve(self):
        for rec in self:
            rec.state = 'approved'

    def action_reject(self):
        for rec in self:
            rec.state = 'rejected'

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancelled'

    def action_reset_draft(self):
        for rec in self:
            rec.state = 'draft'

    # ── Cron job method ───────────────────────────────────────────
    def action_auto_cancel_old_requests(self):
        cutoff_date = fields.Date.today() - timedelta(days=30)
        old_requests = self.env['hr.leave.request'].search([
            ('state', '=', 'confirmed'),
            ('date_from', '<', cutoff_date),
        ])
        for req in old_requests:
            req.state = 'cancelled'
            req.message_post(
                body='Auto-cancelled: request pending for more than 30 days.',
                message_type='notification'
            )