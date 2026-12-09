# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import common


class TestDocumentPageForm(common.TransactionCase):
    def setUp(self):
        super(TestDocumentPageForm, self).setUp()
        self.page_obj = self.env["document.page"]
        self.history_obj = self.env["document.page.history"]
        self.approver_gid = self.env.ref(
            "document_page_approval.group_document_approver_user"
        )
        self.env.ref("base.user_root").write({"groups_id": [(4, self.approver_gid.id)]})
        self.user = self.env["res.users"].create(
            {
                "name": "Page editor",
                "login": "page_editor",
                "groups_id": [
                    (6, 0, [self.env.ref("document_page.group_document_editor").id])
                ],
            }
        )
        self.category = self.page_obj.create(
            {
                "name": "This category requires approval",
                "type": "category",
                "approval_required": True,
                "approver_gid": self.approver_gid.id,
            }
        )
        self.page = self.page_obj.with_user(self.user).create(
            {
                "name": "This page requires approval",
                "parent_id": self.category.id,
                "content": "<p>First content</p>",
            }
        )
        self.change_request = self.history_obj.search([("page_id", "=", self.page.id)])

    def test_page_without_version_rename(self):
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.name = "Renamed page"
        page_form.save()
        self.assertEqual(self.page.name, "Renamed page")

    def test_page_with_cancelled_change_request_rename(self):
        self.change_request.action_cancel()
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.name = "Renamed page"
        page_form.save()
        self.assertEqual(self.page.name, "Renamed page")

    def test_page_without_version_change_without_name(self):
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.content = "<p>Second content</p>"
        page_form.draft_summary = "Second version"
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_without_version_change_without_summary(self):
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.content = "<p>Second content</p>"
        page_form.draft_name = "2.0"
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_without_version_change_request(self):
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.content = "<p>Second content</p>"
        page_form.draft_name = "2.0"
        page_form.draft_summary = "Second version"
        page_form.save()
        change_request = (
            self.history_obj.search([("page_id", "=", self.page.id)])
            - self.change_request
        )
        self.assertEqual(change_request.state, "to approve")
        self.assertEqual(change_request.name, "2.0")
        self.assertEqual(change_request.summary, "Second version")
        self.assertEqual(change_request.content, "<p>Second content</p>")

    def test_page_create_empty(self):
        page_form = common.Form(
            self.page_obj.with_user(self.user), view="document_page.view_wiki_form"
        )
        page_form.name = "New page"
        page_form.parent_id = self.category
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_create_without_content(self):
        page_form = common.Form(
            self.page_obj.with_user(self.user), view="document_page.view_wiki_form"
        )
        page_form.name = "New page"
        page_form.parent_id = self.category
        # Form only checks required fields that are False
        page_form.content = False
        page_form.draft_name = "1.0"
        page_form.draft_summary = "First version"
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_create_without_name(self):
        page_form = common.Form(
            self.page_obj.with_user(self.user), view="document_page.view_wiki_form"
        )
        page_form.name = "New page"
        page_form.parent_id = self.category
        page_form.content = "<p>First content</p>"
        page_form.draft_summary = "First version"
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_create_without_summary_no_approval(self):
        category = self.page_obj.create(
            {"name": "This category requires no approval", "type": "category"}
        )
        page_form = common.Form(
            self.page_obj.with_user(self.user), view="document_page.view_wiki_form"
        )
        page_form.name = "New page"
        page_form.parent_id = category
        page_form.content = "<p>First content</p>"
        page_form.draft_name = "1.0"
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_with_version_change_without_name(self):
        self.change_request.action_approve()
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.content = "<p>Second content</p>"
        page_form.draft_name = False
        page_form.draft_summary = "Second version"
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_with_version_change_without_summary(self):
        self.change_request.action_approve()
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.content = "<p>Second content</p>"
        page_form.draft_name = "2.0"
        page_form.draft_summary = False
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_with_version_empty_change(self):
        self.change_request.action_approve()
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.content = "<p><br></p>"
        page_form.draft_name = False
        page_form.draft_summary = False
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_with_version_change_request(self):
        self.change_request.action_approve()
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.content = "<p>Second content</p>"
        page_form.draft_name = "2.0"
        page_form.draft_summary = "Second version"
        page_form.save()
        change_request = (
            self.history_obj.search([("page_id", "=", self.page.id)])
            - self.change_request
        )
        self.assertEqual(change_request.state, "to approve")
        self.assertEqual(change_request.name, "2.0")
