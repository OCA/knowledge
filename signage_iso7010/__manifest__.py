# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Signage ISO 7010",
    "summary": "Use the ISO 7010 safety symbols as signs",
    "version": "18.0.1.0.0",
    "category": "Knowledge Management",
    "website": "https://github.com/OCA/knowledge",
    "author": "bosd, Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "depends": [
        "base_iso7010",
        "signage",
    ],
    "data": [
        "data/signage_category_data.xml",
        "views/signage_view.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
}
