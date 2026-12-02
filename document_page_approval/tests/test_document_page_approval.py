# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import common


class TestDocumentPageApproval(common.TransactionCase):
    def setUp(self):
        super(TestDocumentPageApproval, self).setUp()
        self.page_obj = self.env["document.page"]
        self.history_obj = self.env["document.page.history"]
        # demo
        self.category1 = self.env.ref("document_page.demo_category1")
        self.page1 = self.env.ref("document_page.demo_page1")
        self.approver_gid = self.env.ref(
            "document_page_approval.group_document_approver_user"
        )
        self.env.ref("base.user_root").write({"groups_id": [(4, self.approver_gid.id)]})
        self.env.ref("base.user_admin").write(
            {"groups_id": [(4, self.approver_gid.id)]}
        )
        self.user2 = self.env["res.users"].create(
            {
                "name": "Test user 2",
                "login": "Test user 2",
                "groups_id": [
                    (6, 0, [self.env.ref("base.group_user").id, self.approver_gid.id])
                ],
            }
        )
        # demo_approval
        self.category2 = self.page_obj.create(
            {
                "name": "This category requires approval",
                "type": "category",
                "approval_required": True,
                "approver_gid": self.approver_gid.id,
            }
        )
        self.page2 = self.page_obj.create(
            {
                "name": "This page requires approval",
                "parent_id": self.category2.id,
                "content": "This content will require approval",
            }
        )

    def test_approval_required(self):
        page = self.page2
        self.assertTrue(page.is_approval_required)
        self.assertTrue(page.has_changes_pending_approval)
        self.assertEqual(len(page.history_ids), 0)

    def test_change_request_approve(self):
        page = self.page2
        chreq = self.history_obj.search(
            [("page_id", "=", page.id), ("state", "!=", "approved")]
        )[0]

        # It should automatically be in 'to approve' state
        self.assertEqual(chreq.state, "to approve")
        user_admin = self.env.ref("base.user_admin")
        self.assertTrue(user_admin.partner_id.id in chreq.message_partner_ids.ids)
        self.assertTrue(self.user2.partner_id.id in chreq.message_partner_ids.ids)

        # Needed to compute calculated fields
        page.refresh()
        self.assertNotEqual(chreq.content, page.content)

        # who_am_i
        self.assertTrue(chreq.am_i_owner)
        self.assertTrue(chreq.am_i_approver)

        # approve
        chreq.action_approve()
        self.assertEqual(chreq.state, "approved")
        self.assertEqual(chreq.content, page.content)

        # new changes should create change requests
        page.write({"content": "New content"})
        # Needed to compute calculated fields
        page.refresh()
        self.assertNotEqual(page.content, "<p>New content</p>")
        chreq = self.history_obj.search(
            [("page_id", "=", page.id), ("state", "!=", "approved")]
        )[0]
        chreq.action_approve()
        self.assertEqual(page.content, "<p>New content</p>")

    def test_change_request_auto_approve(self):
        page = self.page1
        self.assertFalse(page.is_approval_required)
        page.write({"content": "New content"})
        self.assertEqual(page.content, "<p>New content</p>")

    def test_change_request_email_from_company(self):
        """Check the change request is sent from the page's company, not the user's."""
        # the approval category of the setUp belongs to the main company
        company_a = self.env.ref("base.main_company")
        company_a.email = "company_a@example.com"
        company_b = self.env["res.company"].create(
            {"name": "Company B", "email": "company_b@example.com"}
        )
        editor = self.env.ref("document_page.group_document_editor")
        user = self.env["res.users"].create(
            {
                "name": "Page editor of company B",
                "login": "page_editor_company_b",
                "company_id": company_b.id,
                "company_ids": [(6, 0, [company_a.id, company_b.id])],
                "groups_id": [(6, 0, [self.env.ref("base.group_user").id, editor.id])],
            }
        )
        page = self.page_obj.create(
            {
                "name": "Page of company A",
                "parent_id": self.category2.id,
                "company_id": company_a.id,
            }
        )
        # drop the cache so that the user's record rules apply
        self.env["res.company"].invalidate_cache()
        page.with_user(user).with_context(allowed_company_ids=company_a.ids).write(
            {"content": "New content"}
        )
        chreq = self.history_obj.search([("page_id", "=", page.id)])
        message = self.env["mail.message"].search(
            [
                ("model", "=", "document.page.history"),
                ("res_id", "=", chreq.id),
                ("subject", "like", "needs your approval"),
            ]
        )
        self.assertEqual(message.email_from, "company_a@example.com")

    def test_change_request_email_from_fallback(self):
        """Check the change request of a page without company is sent from noreply."""
        company_a = self.env.ref("base.main_company")
        company_a.email = "company_a@example.com"
        company_b = self.env["res.company"].create(
            {"name": "Company B", "email": "company_b@example.com"}
        )
        editor = self.env.ref("document_page.group_document_editor")
        user = self.env["res.users"].create(
            {
                "name": "Page editor of company B",
                "login": "page_editor_company_b",
                "company_id": company_b.id,
                "company_ids": [(6, 0, [company_a.id, company_b.id])],
                "groups_id": [(6, 0, [self.env.ref("base.group_user").id, editor.id])],
            }
        )
        page = self.page_obj.create(
            {
                "name": "Page without company",
                "parent_id": self.category2.id,
                "company_id": False,
            }
        )
        self.env["res.company"].invalidate_cache()
        page.with_user(user).with_context(allowed_company_ids=company_a.ids).write(
            {"content": "New content"}
        )
        chreq = self.history_obj.search([("page_id", "=", page.id)])
        message = self.env["mail.message"].search(
            [
                ("model", "=", "document.page.history"),
                ("res_id", "=", chreq.id),
                ("subject", "like", "needs your approval"),
            ]
        )
        self.assertEqual(message.email_from, "noreply@localhost.com")

    def test_change_request_from_scratch(self):
        page = self.page2

        # aprove everything
        self.history_obj.search(
            [("page_id", "=", page.id), ("state", "!=", "approved")]
        ).action_approve()

        # new change request from scrath
        chreq = self.history_obj.create(
            {
                "page_id": page.id,
                "summary": "Changed something",
                "content": "<p>New content</p>",
            }
        )

        self.assertEqual(chreq.state, "draft")
        self.assertNotEqual(page.content, chreq.content)
        self.assertNotEqual(page.approved_date, chreq.approved_date)
        self.assertNotEqual(page.approved_uid, chreq.approved_uid)

        chreq.action_to_approve()
        self.assertEqual(chreq.state, "to approve")
        self.assertNotEqual(page.content, chreq.content)
        self.assertNotEqual(page.approved_date, chreq.approved_date)
        self.assertNotEqual(page.approved_uid, chreq.approved_uid)

        chreq.action_cancel()
        self.assertEqual(chreq.state, "cancelled")
        self.assertNotEqual(page.content, chreq.content)
        self.assertNotEqual(page.approved_date, chreq.approved_date)
        self.assertNotEqual(page.approved_uid, chreq.approved_uid)

        chreq.action_draft()
        self.assertEqual(chreq.state, "draft")
        self.assertNotEqual(page.content, chreq.content)
        self.assertNotEqual(page.approved_date, chreq.approved_date)
        self.assertNotEqual(page.approved_uid, chreq.approved_uid)

        chreq.action_approve()
        self.assertEqual(chreq.state, "approved")
        self.assertEqual(page.content, chreq.content)
        self.assertEqual(page.approved_date, chreq.approved_date)
        self.assertEqual(page.approved_uid, chreq.approved_uid)

    def test_get_approvers_guids(self):
        """Get approver guids."""
        page = self.page2
        self.assertTrue(len(page.approver_group_ids) > 0)

    def test_get_page_url(self):
        """Test if page url exist."""
        pages = self.env["document.page.history"].search([])
        page = pages[0]
        self.assertIsNotNone(page.page_url)
