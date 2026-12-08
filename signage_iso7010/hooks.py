# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).


def post_init_hook(env):
    """Create a sign for the symbols loaded before this module."""
    env["iso7010.symbol"].search([])._create_missing_signage()
