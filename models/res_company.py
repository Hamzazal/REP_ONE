from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    max_discount_no_approval = fields.Float(
        string='Max Discount Without Approval (%)',
        default=10.0,
    )

    _check_max_discount = models.Constraint(
        'CHECK(max_discount_no_approval >= 0 AND max_discount_no_approval <= 100)',
        'The maximum discount without approval must be between 0 and 100.',
    )