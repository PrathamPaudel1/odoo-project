# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class HrLeaveApprovalWizard(models.TransientModel):
    """
    TRANSIENT MODEL — this is a wizard (popup dialog).

    Key differences from models.Model:
    1. Inherits from models.TransientModel instead of models.Model
    2. Records are TEMPORARY — Odoo auto-deletes them after a few hours
    3. No permanent table — just a temporary session table
    4. Used to collect user input before performing a bulk action
    5. Always opened via an ir.actions.act_window with target='new'
    """

    _name        = 'hr.leave.approval.wizard'
    _description = 'Bulk Leave Approval Wizard'

    # ── Fields ────────────────────────────────────────────────────

    # Date fields to filter which requests to approve
    date_from = fields.Date(
        string='Approve requests from',
        required=True,
        default=fields.Date.today
    )
    date_to = fields.Date(
        string='Up to date',
        required=True,
        default=fields.Date.today
    )

    # Summary field — computed, shows how many requests will be affected
    pending_count = fields.Integer(
        string='Pending Requests Found',
        compute='_compute_pending_count'
    )

    note = fields.Text(
        string='Approval Note',
        placeholder='Optional note to add to all approved requests...'
    )

    @api.depends('date_from', 'date_to')
    def _compute_pending_count(self):
        for rec in self:
            if rec.date_from and rec.date_to:
                count = self.env['hr.leave.request'].search_count([
                    ('state', '=', 'confirmed'),
                    ('date_from', '>=', rec.date_from),
                    ('date_from', '<=', rec.date_to),
                ])
                rec.pending_count = count
            else:
                rec.pending_count = 0

    # ── Wizard action ─────────────────────────────────────────────

    def action_bulk_approve(self):
        """
        Called when manager clicks 'Approve All' in the wizard.

        self.env['hr.leave.request'] — this is how you access
        any model from inside another model.
        .search([domain]) — finds records matching the domain.
        """
        if self.date_to < self.date_from:
            raise ValidationError('End date cannot be before start date!')

        # find all confirmed requests in the date range
        requests = self.env['hr.leave.request'].search([
            ('state', '=', 'confirmed'),
            ('date_from', '>=', self.date_from),
            ('date_from', '<=', self.date_to),
        ])

        if not requests:
            raise ValidationError(
                'No confirmed leave requests found in the selected date range!'
            )

        # approve each one and post a note
        for req in requests:
            req.state = 'approved'
            if self.note:
                req.message_post(
                    body='Bulk approved: %s' % self.note,
                    message_type='notification'
                )

        # return an action to show the approved requests
        # this closes the wizard and opens the list view
        return {
            'type': 'ir.actions.act_window',
            'name': 'Approved Requests',
            'res_model': 'hr.leave.request',
            'view_mode': 'list,form',
            'domain': [('state', '=', 'approved')],
            'target': 'current',
        }