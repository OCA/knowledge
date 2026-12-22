# Copyright 2024 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.fields import Command

from odoo.addons.document_page_access_group.tests.common import (
    TestDocumentPageAccessGroupBase,
)


class TestDocumentPageAccessGroupUserRole(TestDocumentPageAccessGroupBase):
    _test_user_groups = ("document_page.group_document_manager",)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        group_doc_user = cls.env.ref("document_knowledge.group_document_user")
        cls.user_role = cls.env["res.users.role"].create(
            {
                "name": "Test role",
                "implied_ids": [Command.set([cls.group.id, group_doc_user.id])],
                "line_ids": [Command.create({"user_id": cls.manager_user.id})],
            }
        )
        cls.role_page = cls.env["document.page"].create(
            {
                "name": "Role Page (test role)",
                "type": "content",
                "role_ids": [Command.set([cls.user_role.id])],
            }
        )

    def test_document_page_role_misc(self):
        self.assertFalse(self.role_page.groups_id)
        self.assertTrue(self.role_page.user_ids)

    def test_document_page_role_access_01(self):
        pages = self.env["document.page"].with_user(self.user).search([])
        self.assertIn(self.public_page, pages)
        self.assertNotIn(self.knowledge_page, pages)
        self.assertIn(self.user_page, pages)
        self.assertNotIn(self.role_page, pages)

    def test_document_page_role_access_02(self):
        pages = self.env["document.page"].with_user(self.manager_user).search([])
        self.assertIn(self.public_page, pages)
        self.assertIn(self.knowledge_page, pages)
        self.assertNotIn(self.user_page, pages)
        self.assertIn(self.role_page, pages)
