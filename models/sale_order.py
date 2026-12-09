from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    max_line_discount = fields.Float(
        string='Highest Line Discount (%)',
        compute='_compute_max_line_discount',
        store=True,
    )
    requires_discount_approval = fields.Boolean(
        compute='_compute_requires_discount_approval',
        store=True,
    )
    discount_approval_state = fields.Selection(
        [
            ('not_required', 'Not Required'),
            ('required', 'Approval Required'),
            ('to_approve', 'To Approve'),
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
        ],
        string='Approval Status',
        compute='_compute_discount_approval_state',
        store=True,
        readonly=False,
        tracking=True,
        copy=False,
    )
    discount_approved_by = fields.Many2one('res.users', readonly=True, copy=False)
    discount_approved_date = fields.Datetime(readonly=True, copy=False)
    discount_approved_value = fields.Float(readonly=True, copy=False)
    discount_approval_log_ids = fields.One2many(
        'sale.discount.approval.log', 'order_id', string='Approval Log',
    )

    @api.depends('order_line.discount', 'order_line.display_type')
    def _compute_max_line_discount(self):
        for order in self:
            discounts = order.order_line.filtered(lambda l: not l.display_type).mapped('discount')
            order.max_line_discount = max(discounts, default=0.0)

    @api.depends('max_line_discount', 'company_id.max_discount_no_approval')
    def _compute_requires_discount_approval(self):
        for order in self:
            order.requires_discount_approval = (
                order.max_line_discount > order.company_id.max_discount_no_approval
            )

    @api.depends('requires_discount_approval', 'max_line_discount')
    def _compute_discount_approval_state(self):
        for order in self:
            current = order.discount_approval_state
            if not order.requires_discount_approval:
                order.discount_approval_state = 'not_required'
            elif current == 'approved' and order.max_line_discount <= order.discount_approved_value:
                order.discount_approval_state = 'approved'
            elif current == 'to_approve':
                order.discount_approval_state = 'to_approve'
            else:
                order.discount_approval_state = 'required'

    def _create_discount_log(self, action):
        self.ensure_one() #! makes sure it runs for exactly one order.
        self.env['sale.discount.approval.log'].create({
            'order_id': self.id,
            'action': action,
            'max_discount': self.max_line_discount,
        })

    def action_request_discount_approval(self):
        for order in self:
            if order.discount_approval_state == 'to_approve':
                raise UserError(_("Approval was already requested for %s.", order.name))
            if order.discount_approval_state not in ('required', 'rejected'):
                raise UserError(_("Order %s does not need discount approval.", order.name))
            order.discount_approval_state = 'to_approve'

            order._create_discount_log('request') # *! writes the audit row.
            order.message_post(body=_( # ! writes the note in the chatter.
                "Discount approval requested (highest discount: %s%%).",
                order.max_line_discount,
            ))

    def action_approve_discount(self):
        if not self.env.user.has_group('sale_discount_approval.group_discount_approver'):
            raise AccessError(_("Only Discount Approvers can approve discounts."))
        for order in self.sudo():
            if order.discount_approval_state != 'to_approve':
                raise UserError(_("Order %s is not waiting for approval.", order.name))
            order.write({
                'discount_approved_value': order.max_line_discount,
                'discount_approved_by': self.env.user.id,
                'discount_approved_date': fields.Datetime.now(),
                'discount_approval_state': 'approved',
            })
            order._create_discount_log('approve')
            order.message_post(body=_(
                "Discount approved by %(user)s (%(value)s%%).",
                user=self.env.user.name, value=order.max_line_discount,
            ))

    def action_reject_discount(self):
        if not self.env.user.has_group('sale_discount_approval.group_discount_approver'):
            raise AccessError(_("Only Discount Approvers can reject discounts."))
        for order in self.sudo():
            if order.discount_approval_state != 'to_approve':
                raise UserError(_("Order %s is not waiting for approval.", order.name))
            order.discount_approval_state = 'rejected'
            order._create_discount_log('reject')
            order.message_post(body=_(
                "Discount rejected by %s.", self.env.user.name,
            ))

    def action_confirm(self):
        blocked = self.filtered(
            lambda o: o.requires_discount_approval and o.discount_approval_state != 'approved'
        )
        if blocked:
            raise UserError(_(
                "These orders need discount approval before confirming: %s",
                ", ".join(blocked.mapped('name')),
            ))
        return super().action_confirm()