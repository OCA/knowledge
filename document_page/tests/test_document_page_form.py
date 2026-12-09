# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import common


class TestDocumentPageForm(common.TransactionCase):
    def setUp(self):
        super(TestDocumentPageForm, self).setUp()
        self.page_obj = self.env["document.page"]
        self.category = self.page_obj.create(
            {"name": "Test Category", "type": "category"}
        )
        self.page = self.page_obj.create(
            {"name": "Page without content", "parent_id": self.category.id}
        )

    def test_page_without_version_rename(self):
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        page_form.name = "Renamed page"
        page_form.save()
        self.assertEqual(self.page.name, "Renamed page")

    def test_page_without_version_rename_without_content(self):
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        # Form only checks required fields that are False
        page_form.content = False
        page_form.name = "Renamed page"
        page_form.save()
        self.assertEqual(self.page.name, "Renamed page")

    def test_page_without_version_name_without_content(self):
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        # Form only checks required fields that are False
        page_form.content = False
        page_form.draft_name = "1.0"
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_without_version_summary_without_content(self):
        page_form = common.Form(self.page, view="document_page.view_wiki_form")
        # Form only checks required fields that are False
        page_form.content = False
        page_form.draft_summary = "First version"
        with self.assertRaises(AssertionError):
            page_form.save()

    def test_page_without_version_empty_content(self):
        self.page.content = "<p><br></p>"
        self.assertEqual(len(self.page.history_ids), 0)

    def test_page_with_version_empty_content(self):
        self.page.content = "<p>Test content</p>"
        self.page.content = "<p><br></p>"
        self.assertEqual(len(self.page.history_ids), 2)
