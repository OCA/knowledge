# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import fields, models


class Signage(models.Model):
    _inherit = "signage"

    iso7010_symbol_id = fields.Many2one(
        comodel_name="iso7010.symbol",
        string="ISO 7010 Symbol",
        ondelete="set null",
        index="btree_not_null",
        copy=False,
    )

    _sql_constraints = [
        (
            "iso7010_symbol_uniq",
            "unique(iso7010_symbol_id)",
            "An ISO 7010 symbol can only be used by one sign.",
        )
    ]
