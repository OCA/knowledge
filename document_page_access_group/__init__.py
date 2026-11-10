# Copyright 2022 Manuel Regidor <manuel.regidor@sygel.es>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from . import models


def uninstall_hook(env):
    """Remove the domain set on the document_page permissions.

    It refers to fields of this module, which no longer exist once it is
    uninstalled.
    """
    for xmlid in (
        "document_page.document_page_user",
        "document_page.document_page_editor",
    ):
        if access := env.ref(xmlid, raise_if_not_found=False):
            access.domain = False
