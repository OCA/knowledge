# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import base64

from psycopg2 import IntegrityError

from odoo.tests import TransactionCase
from odoo.tools import mute_logger

from ..hooks import post_init_hook

# 1x1 transparent PNG
PNG = base64.b64encode(
    bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
        "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
    )
)


class TestSignageIso7010(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Symbol = cls.env["iso7010.symbol"]
        cls.Signage = cls.env["signage"]

    def _create_symbol(self, code="M004", category="mandatory", **vals):
        return self.Symbol.create(
            dict(
                {
                    "iso_code": code,
                    "name": "Wear eye protection",
                    "category": category,
                    "image": PNG,
                },
                **vals,
            )
        )

    def test_create_symbol_creates_sign(self):
        symbol = self._create_symbol(description="Safety glasses")
        sign = symbol.signage_ids
        self.assertEqual(len(sign), 1)
        self.assertEqual(sign.iso7010_symbol_id, symbol)
        self.assertEqual(sign.display_name, "[M004] Wear eye protection")
        self.assertEqual(sign.description, "Safety glasses")
        self.assertEqual(
            sign.category_id, self.env.ref("signage_iso7010.signage_category_mandatory")
        )
        self.assertTrue(sign.image)

    def test_category_mapping(self):
        for code, category in (
            ("P001", "prohibition"),
            ("W001", "warning"),
            ("E001", "emergency"),
            ("F001", "fire"),
            ("X001", "supplementary"),
        ):
            sign = self._create_symbol(code=code, category=category).signage_ids
            self.assertEqual(
                sign.category_id,
                self.env.ref(f"signage_iso7010.signage_category_{category}"),
            )

    def test_post_init_hook_creates_missing_signs(self):
        symbol = self._create_symbol()
        symbol.signage_ids.unlink()
        post_init_hook(self.env)
        self.assertEqual(len(symbol.signage_ids), 1)
        # Running it again does not duplicate the signs
        post_init_hook(self.env)
        self.assertEqual(len(symbol.signage_ids), 1)

    def test_symbol_used_by_one_sign(self):
        symbol = self._create_symbol()
        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            self.Signage.create({"name": "Copy", "iso7010_symbol_id": symbol.id})
            self.env.flush_all()

    def test_delete_symbol_keeps_sign(self):
        symbol = self._create_symbol()
        sign = symbol.signage_ids
        symbol.unlink()
        self.assertTrue(sign.exists())
        self.assertFalse(sign.iso7010_symbol_id)
