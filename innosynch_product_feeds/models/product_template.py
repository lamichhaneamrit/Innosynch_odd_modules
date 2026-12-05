# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    isy_feed_exclude = fields.Boolean(
        string="Exclude from Product Feeds",
        help="Never list this product in any product feed (Meta, Google, CSV/XML).")
    isy_feed_brand = fields.Char(
        string="Brand",
        help="Brand in the product feeds. Empty: the feed's default brand is used.")
    isy_google_category = fields.Char(
        string="Google Product Category",
        help="Overrides the Google category of the website category for this product.")
    isy_feed_condition = fields.Selection(
        [("new", "New"), ("refurbished", "Refurbished"), ("used", "Used")],
        string="Condition", default="new", required=True)
