# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import fields, models


class ProductPublicCategory(models.Model):
    _inherit = "product.public.category"

    isy_google_category = fields.Char(
        string="Google Product Category",
        help="Google's product taxonomy, as ID (e.g. 6392) or full path "
             "(e.g. 'Furniture > Tables'). Used by the product feeds for all products "
             "of this category, unless the product has its own value. Meta accepts it too.",
    )
