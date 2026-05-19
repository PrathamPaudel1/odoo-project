# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import date


class HrLeaveRequest(models.Model):

    _name        = 'hr.leave.request'
    _description = 'Employee Leave Request'
    _order       = 'date_from desc'   # newest requests shown first
    _rec_name    = 'employee_name'

    # mail.thread  → gives chatter (message log) on every record
    # mail.activity.mixin → gives activity scheduling (to-do, call, etc.)
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # ── Basic fields ──────────────────────────────────────────────

    employee_name = fields.Char(
        string='Employee Name',
        required=True,
        tracking=True    # logs every change in chatter
    )
    department = fields.Char(
        string='Department'
    )

    # ── Many2one field — links to hr.leave.type ───────────────────
    # This is a relational field — one leave request belongs to ONE leave type
    # 'hr.leave.type' is the model we link to
    # ondelete='restrict' means: block deletion of a leave type if requests use it
    leave_type_id = fields.Many2one(
        comodel_name='hr.leave.type',
        string='Leave Type',
        required=True,
        ondelete='restrict',
        tracking=True
    )

    # ── Date fields ───────────────────────────────────────────────
    date_from = fields.Date(
        string='From Date',
        required=True,
        tracking=True
    )
    date_to = fields.Date(
        string='To Date',
        required=True,
        tracking=True
    )

    # ── Computed field — calculated from date_from and date_to ────
    # store=True means the value IS saved in the database
    # This is different from store=False (calculated live)
    # We use store=True here so we can search and filter by number_of_days
    number_of_days = fields.Integer(
        string='Number of Days',
        compute='_compute_number_of_days',
        store=True
    )

    @api.depends('date_from', 'date_to')   # re-run when either date changes
    def _compute_number_of_days(self):
        for rec in self:
            if rec.date_from and rec.date_to:
                # timedelta gives us the difference between two dates
                delta = rec.date_to - rec.date_from
                rec.number_of_days = delta.days + 1  # +1 to include both days
            else:
                rec.number_of_days = 0

    reason = fields.Text(
        string='Reason',
        tracking=True
    )

    # ── State field — drives the workflow ─────────────────────────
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
        tracking=True    # every state change logged in chatter
    )

@api.onchange('leave_type_id')
def _onchange_leave_type(self):
    """Runs live in the form when leave_type_id changes"""
    if self.leave_type_id:
        # show a warning if leave type needs approval
        if self.leave_type_id.requires_approval:
            return {
                'warning': {
                    'title': 'Approval Required',
                    'message': '%s requires manager approval before it is granted.'
                               % self.leave_type_id.name,
                }
            }

    # ── Python constraint — validates business rules on save ──────
    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rec in self:
            if rec.date_from and rec.date_to:
                if rec.date_to < rec.date_from:
                    raise ValidationError(
                        'End date cannot be before start date!'
                    )

    @api.constrains('number_of_days', 'leave_type_id')
    def _check_max_days(self):
        for rec in self:
            if rec.leave_type_id and rec.number_of_days:
                max_allowed = rec.leave_type_id.max_days
                if rec.number_of_days > max_allowed:
                    raise ValidationError(
                        'You requested %d days but %s only allows %d days maximum.'
                        % (rec.number_of_days,
                           rec.leave_type_id.name,
                           max_allowed)
                    )

    # ── State transition methods — called by buttons in the form ──

    def action_confirm(self):
        """Employee submits the leave request for approval"""
        for rec in self:
            rec.state = 'confirmed'

    def action_approve(self):
        """Manager approves the leave request"""
        for rec in self:
            rec.state = 'approved'

    def action_reject(self):
        """Manager rejects the leave request"""
        for rec in self:
            rec.state = 'rejected'

    def action_cancel(self):
        """Cancel the leave request"""
        for rec in self:
            rec.state = 'cancelled'

    def action_reset_draft(self):
        """Reset back to draft to allow editing"""
        for rec in self:
            rec.state = 'draft'

# ── Override create ───────────────────────────────────────────
def create(self, vals):
    """
    Runs every time a NEW leave request is created.
    vals = dictionary of field values being saved.
    e.g. {'employee_name': 'Pratham', 'state': 'draft', ...}
    """
    # we can modify vals before saving
    if vals.get('employee_name'):
        # auto capitalize the employee name
        vals['employee_name'] = vals['employee_name'].strip().title()

    # MUST call super() — this actually creates the record
    record = super().create(vals)

    # we can do things AFTER the record is created
    # e.g. log a message in the chatter
    record.message_post(
        body='Leave request created for %s' % record.employee_name,
        message_type='notification'
    )
    return record

# ── Override write ────────────────────────────────────────────
def write(self, vals):
    """
    Runs every time an EXISTING leave request is edited.
    vals = only the fields that changed.
    """
    # example: prevent editing if already approved
    for rec in self:
        if rec.state == 'approved' and 'leave_type_id' in vals:
            raise ValidationError(
                'You cannot change the leave type of an approved request!'
            )

    # MUST call super() — this actually saves the changes
    return super().write(vals)

def action_auto_cancel_old_requests(self):
    """
    Called automatically by the cron job every day.
    Finds confirmed requests older than 30 days and cancels them.

    self.env['hr.leave.request'] — access model from inside itself
    fields.Date.today() — current date as a Date object
    timedelta — imported from datetime, used for date arithmetic
    """
    from datetime import timedelta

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


            