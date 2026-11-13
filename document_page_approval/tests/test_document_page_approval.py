from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, new_test_user

from odoo.addons.base.tests.common import BaseCommon


class TestDocumentPageApproval(BaseCommon):
    _test_user_groups = ["document_page.group_document_manager"]

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.page_obj = cls.env["document.page"]
        cls.history_obj = cls.env["document.page.history"]
        cls.category_model = cls.env["document.page"]

        # Create test users
        cls.manager_user = new_test_user(
            cls.env,
            login="test_manager",
            groups="document_page.group_document_manager",
            name="Test Manager",
            email="manager@example.com",
        )
        cls.user2 = new_test_user(
            cls.env,
            login="test-user2",
            groups="document_page_approval.group_document_approver_user,document_knowledge.group_document_user",
            name="Test Approver",
            email="approver@example.com",
        )

        # Create category and page
        cls.category1 = cls.category_model.create(
            {
                "name": "Demo Category 1",
                "type": "category",
            }
        )
        cls.page1 = cls.page_obj.create(
            {
                "name": "Demo Page 1",
                "parent_id": cls.category1.id,
                "content": "<p>Content</p>",
                "type": "content",
            }
        )

        # Ensure user2 has the approver group
        cls.approver_gid = cls.env.ref(
            "document_page_approval.group_document_approver_user"
        )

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
        company_a.sudo().email = "company_a@example.com"
        company_b = (
            self.env["res.company"]
            .sudo()
            .create({"name": "Company B", "email": "company_b@example.com"})
        )
        user = new_test_user(
            self.env,
            login="page_editor_company_b",
            groups="base.group_user,document_page.group_document_editor",
            company_id=company_b.id,
            company_ids=[(6, 0, [company_a.id, company_b.id])],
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
        company_a.sudo().email = "company_a@example.com"
        company_b = (
            self.env["res.company"]
            .sudo()
            .create({"name": "Company B", "email": "company_b@example.com"})
        )
        user = new_test_user(
            self.env,
            login="page_editor_company_b",
            groups="base.group_user,document_page.group_document_editor",
            company_id=company_b.id,
            company_ids=[(6, 0, [company_a.id, company_b.id])],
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
        self.assertTrue(self.page2.can_user_approve_this_page(self.user2))

        editor = new_test_user(
            self.env,
            login="non_approver_editor",
            groups="document_page.group_document_editor",
        )
        self.assertFalse(self.page2.can_user_approve_this_page(editor))

    def test_pending_approval_detection(self):
        """Ensure the system detects pending approval changes"""
        # Approve existing requests so the page has no pending changes.
        self.history_obj.search(
            [("page_id", "=", self.page2.id), ("state", "=", "to approve")]
        ).action_approve()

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

    def test_pending_approval_detection_unsaved_page(self):
        """Ensure the system detects pending approval changes of unsaved pages"""
        self.assertTrue(self.page2.has_changes_pending_approval)
        with self.assertNoLogs("odoo.domains", level="WARNING"):
            self.assertTrue(
                self.page_obj.new(origin=self.page2).has_changes_pending_approval
            )
            self.assertFalse(self.page_obj.new().has_changes_pending_approval)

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

    def test_user_has_drafts_unsaved_page(self):
        """Ensure the system detects drafts of unsaved pages"""
        self.history_obj.create(
            {
                "page_id": self.page2.id,
                "state": "draft",
            }
        )
        with self.assertNoLogs("odoo.domains", level="WARNING"):
            self.assertTrue(self.page_obj.new(origin=self.page2).user_has_drafts)
            self.assertFalse(self.page_obj.new().user_has_drafts)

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
        random_user = new_test_user(
            self.env,
            login="random_user",
            groups="document_page.group_document_editor",
        )
        chreq = self.history_obj.with_user(random_user).create(
            {
                "page_id": self.page2.id,
                "state": "to approve",
            }
        )

        with self.assertRaises(UserError):
            chreq.with_user(random_user).action_approve()

        # Grant approval rights
        chreq.with_user(self.user2).action_approve()
        self.assertEqual(chreq.state, "approved")

    def test_page_url_computation(self):
        """Ensure page URLs are generated correctly"""
        chreq = self.history_obj.create({"page_id": self.page2.id})
        self.assertIn("web#db=", chreq.page_url)

    def test_history_access_by_role(self):
        """Access domains apply to users, editors, approvers and managers."""
        reader = new_test_user(
            self.env,
            login="history_reader",
            groups="document_knowledge.group_document_user",
        )
        editor = new_test_user(
            self.env,
            login="history_editor",
            groups="document_page.group_document_editor",
        )
        histories = self.history_obj.create(
            [
                {"page_id": self.page2.id, "state": state}
                for state in ("draft", "to approve", "approved", "cancelled")
            ]
        )
        own_draft = self.history_obj.with_user(editor).create(
            {"page_id": self.page2.id}
        )
        domain = [("id", "in", (histories | own_draft).ids)]
        approved = histories.filtered(lambda rec: rec.state == "approved")
        for user, expected in (
            (reader, approved),
            (editor, approved | own_draft),
            (self.user2, histories.filtered(lambda rec: rec.state != "draft")),
            (self.manager_user, histories | own_draft),
        ):
            with self.subTest(user=user.login):
                self.assertEqual(
                    set(self.history_obj.with_user(user).search(domain).ids),
                    set(expected.ids),
                )
        own_draft.with_user(editor).write({"summary": "Own draft"})
        with self.assertRaises(AccessError):
            approved.with_user(reader).check_access("write")
        with self.assertRaises(AccessError):
            histories.filtered(lambda rec: rec.state == "draft").with_user(
                editor
            ).check_access("write")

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

    def test_approval_required_unreadable_parent(self):
        """A user files a page under a shared folder of another company's tree."""
        other_company = self.env["res.company"].sudo().create({"name": "Other company"})
        user = new_test_user(
            self.env,
            login="page_editor",
            name="Page editor",
            groups="document_page.group_document_editor",
            company_id=self.company.id,
        )
        hidden_folder = self.page_obj.create(
            {
                "name": "Folder of the other company",
                "type": "category",
                "company_id": other_company.id,
                "approval_required": True,
                "approver_gid": self.approver_gid.id,
            }
        )
        shared_folder = self.page_obj.create(
            {
                "name": "Folder shared by all companies",
                "type": "category",
                "parent_id": hidden_folder.id,
                "company_id": False,
            }
        )
        self.env.flush_all()
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            hidden_folder.with_user(user).read(["name"])
        page_form = Form(
            self.page_obj.with_user(user), view="document_page.view_wiki_form"
        )
        page_form.parent_id = shared_folder
        page_form.name = "Page of my company"
        page_form.content = "<p>Content</p>"
        page_form.draft_name = "1.0"
        page_form.draft_summary = "First version"
        page = page_form.save()
        change_request = self.history_obj.search([("page_id", "=", page.id)])
        self.assertEqual(change_request.state, "to approve")
        self.assertTrue(page.is_approval_required)
        self.env.invalidate_all()
        self.assertEqual(page.approver_group_ids, self.approver_gid)
