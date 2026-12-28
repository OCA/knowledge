# Copyright 2015-24 Therp BV <https://therp.nl>
# Copyright 2026 CIT Services
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    document_page_ids = fields.One2many(
        comodel_name="document.page",
        inverse_name="partner_id",
        string="Document Pages",
        domain=[("type", "=", "content")],
    )
    document_page_count = fields.Integer(compute="_compute_document_page_count")

    @api.depends("document_page_ids")
    def _compute_document_page_count(self):
        for rec in self:
            rec.document_page_count = len(rec.document_page_ids)
