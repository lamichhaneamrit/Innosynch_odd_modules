# Copyright 2026 Innosynch
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
{
    "name": "Innosynch AI Assistant",
    "summary": "AI product texts, one-click translations into all your languages, "
               "order summaries and customer e-mail drafts. Bring your own key: "
               "OpenAI, Anthropic Claude, Google Gemini or Mistral AI.",
    "version": "19.0.1.0.0",
    "category": "Productivity",
    "author": "Innosynch",
    "maintainer": "Innosynch",
    "website": "https://innosynch.com",
    "license": "LGPL-3",
    "depends": ["sale_management"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/innosynch_ai_security.xml",
        "security/ir.model.access.csv",
        "views/ai_connection_views.xml",
        "views/ai_log_views.xml",
        "views/res_config_settings_views.xml",
        "wizard/ai_product_text_wizard_views.xml",
        "wizard/ai_translate_wizard_views.xml",
        "wizard/ai_email_wizard_views.xml",
        "views/product_template_views.xml",
        "views/sale_order_views.xml",
        "views/menus.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}
