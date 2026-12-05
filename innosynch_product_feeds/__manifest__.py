# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
{
    "name": "Innosynch Product Feeds: Meta, Google Merchant, CSV/XML",
    "summary": "Product catalogue feeds for Facebook & Instagram Shops, Google Merchant Center "
               "and any price comparison or marketplace tool. Prices with VAT, stock, variants, languages.",
    "version": "19.0.1.0.0",
    "category": "Website/eCommerce",
    "author": "Innosynch",
    "maintainer": "Innosynch",
    "website": "https://innosynch.com",
    "license": "LGPL-3",
    "depends": ["website_sale", "stock"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/product_feed_views.xml",
        "views/product_public_category_views.xml",
        "views/product_template_views.xml",
        "views/menus.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}
