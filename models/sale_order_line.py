from odoo import _, api, models
from odoo.exceptions import ValidationError


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    @api.constrains('discount')
    def _check_discount_range(self):
        for line in self:
            if line.discount < 0 or line.discount > 100:
                raise ValidationError(
                    _("The discount must be between 0 and 100 (line: %s).", line.display_name)
                )