# Copyright 2024 Tecnativa - Víctor Martínez
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class DocumentPage(models.Model):
    _inherit = "document.page"

    user_ids = fields.Many2many(compute="_compute_user_ids", store=True, readonly=False)
    role_ids = fields.Many2many(
        comodel_name="res.users.role",
        relation="document_page_user_roles_rel",
        column1="page_id",
        column2="role_id",
        string="Roles",
        bypass_search_access=True,
    )

    @api.depends("role_ids", "role_ids.user_ids")
    def _compute_user_ids(self):
        """compute to auto-set all the users of the related roles."""
        for item in self:
            item.user_ids += item.mapped("role_ids.user_ids")

    @api.model_create_multi
    def create(self, vals_list):
        if any("role_ids" in vals for vals in vals_list) and not self.env[
            "res.users.role"
        ].has_access("read"):
            # Related to https://github.com/odoo/odoo/pull/294433#discussion_r4786005429
            self = self.sudo()  # noqa: PLW0642
        return super().create(vals_list)
