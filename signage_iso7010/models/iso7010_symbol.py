# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import api, fields, models

# ISO 7010 symbol category -> signage category of this module
CATEGORY_XMLIDS = {
    "mandatory": "signage_iso7010.signage_category_mandatory",
    "warning": "signage_iso7010.signage_category_warning",
    "prohibition": "signage_iso7010.signage_category_prohibition",
    "emergency": "signage_iso7010.signage_category_emergency",
    "fire": "signage_iso7010.signage_category_fire",
    "supplementary": "signage_iso7010.signage_category_supplementary",
}


class Iso7010Symbol(models.Model):
    _inherit = "iso7010.symbol"

    signage_ids = fields.One2many(
        comodel_name="signage",
        inverse_name="iso7010_symbol_id",
        string="Signs",
    )

    @api.model_create_multi
    def create(self, vals_list):
        symbols = super().create(vals_list)
        symbols._create_missing_signage()
        return symbols

    def _get_signage_category(self):
        self.ensure_one()
        xmlid = CATEGORY_XMLIDS.get(self.category)
        return self.env.ref(xmlid, raise_if_not_found=False) if xmlid else None

    def _prepare_signage_vals(self):
        self.ensure_one()
        category = self._get_signage_category()
        return {
            "name": self.display_name,
            "description": self.description,
            "image": self.image,
            "category_id": category.id if category else False,
            "iso7010_symbol_id": self.id,
        }

    def _create_missing_signage(self):
        """Create a sign for each symbol that has none yet."""
        symbols = self.filtered(lambda symbol: not symbol.signage_ids)
        if not symbols:
            return self.env["signage"]
        return (
            self.env["signage"]
            .sudo()
            .create([symbol._prepare_signage_vals() for symbol in symbols])
        )
