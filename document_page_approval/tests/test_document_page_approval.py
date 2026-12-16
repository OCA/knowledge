# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import new_test_user
from odoo.tools import mute_logger

from odoo.addons.base.tests.common import BaseCommon


class TestDocumentPageApproval(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.page_obj = cls.env["document.page"]
        cls.history_obj = cls.env["document.page.history"]

        # Demo Data
        cls.category1 = cls.env.ref("document_page.demo_category1")
        cls.page1 = cls.env.ref("document_page.demo_page1")

        # Create test user without groups first
        cls.user2 = new_test_user(
            cls.env,
            login="test-user2",
            groups="document_page_approval.group_document_approver_user",
        )
        cls.user_normal = new_test_user(
            cls.env,
            login="test_normal",
            groups="document_knowledge.group_document_user,document_page.group_document_editor",
            name="Test Normal User",
            email="normal@example.com",
        )
        cls.manager_user = new_test_user(
            cls.env,
            login="test_manager",
            groups="document_page.group_document_manager",
            name="Test Manager",
            email="manager@example.com",
        )

        # Ensure user2 has the approver group
        cls.approver_gid = cls.env.ref(
            "document_page_approval.group_document_approver_user"
        )
        cls.user2.write({"groups_id": [Command.link(cls.approver_gid.id)]})

        # Create category and page that require approval
        cls.category2 = cls.page_obj.create(
            {
                "name": "This category requires approval",
                "type": "category",
                "approval_required": True,
                "approver_gid": cls.approver_gid.id,
            }
        )
        cls.page2 = cls.page_obj.create(
            {
                "name": "This page requires approval",
                "parent_id": cls.category2.id,
                "content": "<p>This content will require approval</p>",
            }
        )

    def test_approval_required(self):
        """Test that the page requires approval."""
        page = self.page2
        self.assertTrue(page.is_approval_required)
        self.assertTrue(page.has_changes_pending_approval)
        self.assertEqual(len(page.history_ids), 0)

    @mute_logger("odoo.models.unlink")
    def test_change_request_approve(self):
        """Test that an approver can approve a change request."""
        page = self.page2

        # Get the change request for this page
        chreq = self.history_obj.search(
            [("page_id", "=", page.id), ("state", "!=", "approved")], limit=1
        )

        self.assertEqual(chreq.state, "to approve")

        # Ensure user2 is listed as an approver
        self.assertTrue(chreq.with_user(self.user2).am_i_approver)

        # Approve the request as user2 (approver)
        chreq.with_user(self.user2).action_approve()
        self.assertEqual(chreq.state, "approved")
        self.assertEqual(chreq.content, page.content)

        # Remove the linked mail.message and define a specific context to simulate that
        # when accessing from the category smart button, there is no error when creating
        # the history and sending the email
        self.env["mail.message"].browse(page.parent_id.id).unlink()
        page = page.with_context(default_parent_id=page.parent_id.id)
        # Create new change request
        page.write({"content": "<p>New content</p>"})
        page.invalidate_model()  # Recompute fields
        chreq = self.history_obj.search(
            [("page_id", "=", page.id), ("state", "!=", "approved")], limit=1
        )

        # Approve new changes
        chreq.with_user(self.user2).action_approve()
        self.assertEqual(page.content, "<p>New content</p>")

    def test_change_request_auto_approve(self):
        """Test that a page without approval required auto-approves changes."""
        page = self.page1
        self.assertFalse(page.is_approval_required)
        page.write({"content": "<p>New content</p>"})
        self.assertEqual(page.content, "<p>New content</p>")

    def test_change_request_email_from_company(self):
        """Check the change request is sent from the page's company, not the user's."""
        # the approval category of the setUp belongs to the main company
        company_a = self.env.ref("base.main_company")
        company_a.email = "company_a@example.com"
        company_b = self.env["res.company"].create(
            {"name": "Company B", "email": "company_b@example.com"}
        )
        user = new_test_user(
            self.env,
            login="page_editor_company_b",
            groups="base.group_user,document_page.group_document_editor",
            company_id=company_b.id,
            company_ids=[Command.set([company_a.id, company_b.id])],
        )
        page = self.page_obj.create(
            {
                "name": "Page of company A",
                "parent_id": self.category2.id,
                "company_id": company_a.id,
            }
        )
        # drop the cache so that the user's record rules apply
        self.env.invalidate_all()
        page.with_user(user).with_context(allowed_company_ids=company_a.ids).write(
            {"content": "<p>New content</p>"}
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
        user = new_test_user(
            self.env,
            login="page_editor_company_b",
            groups="base.group_user,document_page.group_document_editor",
            company_id=company_b.id,
            company_ids=[Command.set([company_a.id, company_b.id])],
        )
        page = self.page_obj.create(
            {
                "name": "Page without company",
                "parent_id": self.category2.id,
                "company_id": False,
            }
        )
        self.env.invalidate_all()
        page.with_user(user).with_context(allowed_company_ids=company_a.ids).write(
            {"content": "<p>New content</p>"}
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

    @mute_logger("odoo.models.unlink")
    def test_change_request_from_scratch(self):
        """Test a full change request lifecycle from draft to approval."""
        page = self.page2

        # Approve all pending change requests
        self.history_obj.search(
            [("page_id", "=", page.id), ("state", "!=", "approved")]
        ).with_user(self.user2).action_approve()

        # Create new change request
        chreq = self.history_obj.create(
            {
                "page_id": page.id,
                "summary": "Changed something",
                "content": "<p>New content</p>",
            }
        )

        self.assertEqual(chreq.state, "draft")
        chreq.action_to_approve()
        self.assertEqual(chreq.state, "to approve")

        # Cancel and return to draft
        chreq.with_user(self.user2).action_cancel()
        self.assertEqual(chreq.state, "cancelled")

        chreq.with_user(self.user2).action_draft()
        self.assertEqual(chreq.state, "draft")

        chreq.action_to_approve()
        self.assertEqual(chreq.state, "to approve")
        chreq.with_user(self.user2).action_approve()
        self.assertEqual(chreq.state, "approved")
        self.assertEqual(page.content, chreq.content)
        self.assertEqual(page.approved_date, chreq.approved_date)
        self.assertEqual(page.approved_uid, chreq.approved_uid)

    def test_get_approvers_guids(self):
        """Test that approver groups are properly assigned."""
        page = self.page2
        self.assertTrue(len(page.approver_group_ids) > 0)

    def test_get_page_url(self):
        """Test that the page URL exists."""
        pages = self.env["document.page.history"].search([])
        page = pages[0]
        self.assertIsNotNone(page.page_url)

    def test_compute_is_approval_required(self):
        """Ensure approval rules are inherited correctly"""
        self.assertTrue(self.page2.is_approval_required)
        self.page2.parent_id.approval_required = False
        self.page2.invalidate_model()
        self.assertFalse(self.page2.is_approval_required)

    def test_compute_approver_group_ids(self):
        """Ensure approver groups are inherited correctly"""
        self.assertIn(self.approver_gid, self.page2.approver_group_ids)
        self.page2.parent_id.approver_gid = False
        self.page2.invalidate_model()
        self.assertFalse(self.page2.approver_group_ids)

    def test_can_user_approve_this_page(self):
        """Check different approval conditions"""
        self.assertTrue(
            self.page2.with_user(self.user2).can_user_approve_this_page(self.user2)
        )

        # Remove approval group from user2
        self.user2.write({"groups_id": [(3, self.approver_gid.id)]})
        self.assertFalse(
            self.page2.with_user(self.user2).can_user_approve_this_page(self.user2)
        )

    @mute_logger("odoo.models.unlink")
    def test_pending_approval_detection(self):
        """Ensure the system detects pending approval changes"""
        # Reset page2 by removing previous history
        self.history_obj.search([("page_id", "=", self.page2.id)]).unlink()

        self.page2.invalidate_model()
        self.assertFalse(self.page2.has_changes_pending_approval)

        # Create a new change request
        self.history_obj.create(
            {
                "page_id": self.page2.id,
                "state": "to approve",
            }
        )

        self.page2.invalidate_model()
        self.assertTrue(self.page2.has_changes_pending_approval)

    def test_user_has_drafts(self):
        """Ensure the system detects drafts correctly"""
        self.page2.invalidate_model()
        self.assertFalse(self.page2.user_has_drafts)

        self.history_obj.create(
            {
                "page_id": self.page2.id,
                "state": "draft",
            }
        )
        self.page2.invalidate_model()
        self.assertTrue(self.page2.user_has_drafts)

    def test_action_draft_requires_cancellation(self):
        """Ensure a change request must be cancelled before setting to draft"""
        chreq = self.history_obj.create(
            {
                "page_id": self.page2.id,
                "state": "to approve",
            }
        )
        with self.assertRaises(UserError):
            chreq.action_draft()

    def test_action_to_approve_only_from_draft(self):
        """Ensure only draft requests can be sent for approval"""
        chreq = self.history_obj.create(
            {
                "page_id": self.page2.id,
                "state": "approved",
            }
        )
        with self.assertRaises(UserError):
            chreq.action_to_approve()

    def test_approval_permission_check(self):
        """Ensure approval is restricted to approvers"""
        chreq = self.history_obj.create(
            {
                "page_id": self.page2.id,
                "state": "to approve",
            }
        )

        with self.assertRaises(UserError):
            chreq.with_user(self.env.ref("base.user_demo")).action_approve()

        # Grant approval rights
        chreq.with_user(self.user2).action_approve()
        self.assertEqual(chreq.state, "approved")

    def test_page_url_computation(self):
        """Ensure page URLs are generated correctly"""
        chreq = self.history_obj.create({"page_id": self.page2.id})
        self.assertIn("web#db=", chreq.page_url)

    def test_diff_computation(self):
        """Ensure document diff is calculated properly"""
        self.history_obj.create(
            {
                "page_id": self.page2.id,
                "content": "<p>Version 1</p>",
                "state": "approved",
            }
        )

        chreq2 = self.history_obj.create(
            {
                "page_id": self.page2.id,
                "content": "<p>Version 2</p>",
            }
        )
        chreq2._compute_diff()
        self.assertIsNotNone(chreq2.diff)

    def test_cache_am_i_approver(self):
        """Ensure 'am_i_approver' is computed per-user and not cached globally."""
        page = self.page2

        # Normal user evaluates the field first (Calculates and caches: False)
        self.assertFalse(page.with_user(self.user_normal).am_i_approver)

        # Approver user evaluates it next.
        self.assertTrue(page.with_user(self.user2).am_i_approver)

    def test_cache_am_i_owner(self):
        """Ensure 'am_i_owner' is computed per-user and not cached globally."""
        page = self.page2
        # Normal user creates the change request (they are the owner)
        chreq = self.history_obj.with_user(self.user_normal).create(
            {
                "page_id": page.id,
                "summary": "Cache Test",
                "content": "<p>User Normal Changes</p>",
            }
        )

        # Approver user evaluates the field first (Calculates and caches: False)
        self.assertFalse(chreq.with_user(self.user2).am_i_owner)

        # Normal user evaluates it next
        self.assertTrue(chreq.with_user(self.user_normal).am_i_owner)

    def test_cache_user_has_drafts(self):
        """Ensure 'user_has_drafts' is computed per-user and not cached globally."""
        page = self.page2
        # Normal user creates a draft change request
        self.history_obj.with_user(self.user_normal).create(
            {
                "page_id": page.id,
                "state": "draft",
            }
        )

        # Approver evaluates the field first
        self.assertFalse(page.with_user(self.user2).user_has_drafts)

        # Normal user evaluates it next
        self.assertTrue(page.with_user(self.user_normal).user_has_drafts)

    def test_cache_has_changes_pending_approval(self):
        """Ensure 'has_changes_pending_approval' is computed per-user and not cached."""
        page = self.page2
        # Create a pending approval change request using the Manager
        # so it's NOT owned by the normal user.
        chreq = self.history_obj.with_user(self.manager_user).create(
            {"page_id": page.id, "content": "<p>Manager Change</p>"}
        )
        chreq.with_user(self.manager_user).action_to_approve()

        # Normal user evaluates the field.
        self.assertFalse(page.with_user(self.user_normal).has_changes_pending_approval)

        # Approver user evaluates it.
        self.assertTrue(page.with_user(self.user2).has_changes_pending_approval)
