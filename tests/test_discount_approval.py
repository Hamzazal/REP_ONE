from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestDiscountApproval(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.max_discount_no_approval = 10.0
        cls.partner = cls.env['res.partner'].create({'name': 'Test Customer'})
        cls.product = cls.env['product.product'].create({
            'name': 'Test Product', 'list_price': 100.0,
        })
        cls.approver = cls.env['res.users'].create({
            'name': 'Approver', 'login': 'approver_test',
            'group_ids': [Command.set([
                cls.env.ref('sale_discount_approval.group_discount_approver').id,
            ])],
        })
        cls.salesman = cls.env['res.users'].create({
            'name': 'Salesman', 'login': 'salesman_test',
            'group_ids': [Command.set([
                cls.env.ref('sales_team.group_sale_salesman').id,
            ])],
        })

    def _make_order(self, discount, company=None):
        return self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'company_id': (company or self.company).id,
            'order_line': [Command.create({
                'product_id': self.product.id,
                'product_uom_qty': 1,
                'discount': discount,
            })],
        })

    def test_under_limit_confirms(self):
        order = self._make_order(5)
        self.assertEqual(order.discount_approval_state, 'not_required')
        order.action_confirm()
        self.assertEqual(order.state, 'sale')

    def test_over_limit_blocks_confirm(self):
        order = self._make_order(30)
        self.assertEqual(order.discount_approval_state, 'required')
        with self.assertRaises(UserError):
            order.action_confirm()

    def test_request_approve_confirm(self):
        order = self._make_order(30)
        order.action_request_discount_approval()
        self.assertEqual(order.discount_approval_state, 'to_approve')
        order.with_user(self.approver).action_approve_discount()
        self.assertEqual(order.discount_approval_state, 'approved')
        self.assertEqual(order.discount_approved_by, self.approver)
        order.action_confirm()
        self.assertEqual(order.state, 'sale')

    def test_request_twice_raises(self):
        order = self._make_order(30)
        order.action_request_discount_approval()
        with self.assertRaises(UserError):
            order.action_request_discount_approval()

    def test_salesman_cannot_approve(self):
        order = self._make_order(30)
        order.action_request_discount_approval()
        with self.assertRaises(AccessError):
            order.with_user(self.salesman).action_approve_discount()

    def test_raise_resets_lower_keeps(self):
        order = self._make_order(30)
        order.action_request_discount_approval()
        order.with_user(self.approver).action_approve_discount()
        order.order_line.discount = 20
        self.assertEqual(order.discount_approval_state, 'approved')
        order.order_line.discount = 40
        self.assertEqual(order.discount_approval_state, 'required')

    def test_reject_then_rerequest(self):
        order = self._make_order(30)
        order.action_request_discount_approval()
        order.with_user(self.approver).action_reject_discount()
        self.assertEqual(order.discount_approval_state, 'rejected')
        order.action_request_discount_approval()
        self.assertEqual(order.discount_approval_state, 'to_approve')

    def test_log_records(self):
        order = self._make_order(30)
        order.action_request_discount_approval()
        order.with_user(self.approver).action_reject_discount()
        order.action_request_discount_approval()
        order.with_user(self.approver).action_approve_discount()
        actions = order.discount_approval_log_ids.sorted('id').mapped('action')
        self.assertEqual(actions, ['request', 'reject', 'request', 'approve'])

    def test_two_companies_different_limits(self):
        company2 = self.env['res.company'].create({
            'name': 'Second Company', 'max_discount_no_approval': 50.0,
        })
        order1 = self._make_order(30)
        order2 = self._make_order(30, company=company2)
        self.assertTrue(order1.requires_discount_approval)
        self.assertFalse(order2.requires_discount_approval)

    def test_company_limit_150_fails(self):
        with self.assertRaises(Exception):
            self.company.max_discount_no_approval = 150
            self.company.flush_recordset()

    def test_line_discount_out_of_range(self):
        order = self._make_order(5)
        with self.assertRaises(ValidationError):
            order.order_line.discount = 150

    def test_duplicate_not_approved(self):
        order = self._make_order(30)
        order.action_request_discount_approval()
        order.with_user(self.approver).action_approve_discount()
        copy = order.copy()
        self.assertEqual(copy.discount_approval_state, 'required')
        self.assertFalse(copy.discount_approved_by)