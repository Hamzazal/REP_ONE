from odoo import fields, models


class SaleDiscountApprovalLog(models.Model):
    _name = 'sale.discount.approval.log'
    _description = 'Sales Discount Approval Log'
    _order = 'date desc' # shows the newest row first.

    order_id = fields.Many2one(
        'sale.order', required=True, ondelete='cascade', index=True,
    )
    user_id = fields.Many2one(
        'res.users', string='User', default=lambda self: self.env.user,
    )
    action = fields.Selection(
        [('request', 'Request'), ('approve', 'Approve'), ('reject', 'Reject')],
    )
    max_discount = fields.Float(string='Max Discount (%)')
    date = fields.Datetime(default=fields.Datetime.now)
    company_id = fields.Many2one(
        related='order_id.company_id', store=True,
    )

    # ondelete='cascade': deleting an order deletes its log rows.
    # _order = 'date desc' : Rows are listed newest first.