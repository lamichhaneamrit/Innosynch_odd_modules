# Innosynch Odoo Modules

Open-source Odoo addons maintained by Innosynch. This repository groups independently installable modules in one place. Every addon keeps its own manifest, documentation, license, tests, and Odoo Apps listing assets.

## Addons

| Addon | Odoo | Main features | Dependencies | Documentation |
|---|---|---|---|---|
| **Innosynch AI Assistant** (`innosynch_ai`) | 19.0 | Generate and translate product text; summarize sales orders; draft customer e-mails; connect to hosted or self-hosted AI providers. | Sales (`sale_management`); Python `requests` | [Full module guide](innosynch_ai/README.md) |
| **Innosynch Product Feeds** (`innosynch_product_feeds`) | 19.0 | Publish product catalogues for Google Merchant Center, Meta Shops, and other services using CSV or XML feeds. Includes pricing, taxes, stock, variants, languages, and feed diagnostics. | eCommerce (`website_sale`), Inventory (`stock`) | [Full module guide](innosynch_product_feeds/README.md) |

Use each module's guide for its setup steps, settings, screenshots, troubleshooting, and developer notes. The module directories are the Odoo technical names; keep them unchanged when installing or packaging an addon.

## Installation

Clone the collection on the release branch:

```bash
git clone --branch innosynch_odoo_modules https://github.com/lamichhaneamrit/Innosynch_odd_modules.git
```

Add the cloned repository directory to your Odoo `addons_path`, restart Odoo, update the Apps list, and install the addon you need. Odoo will require the dependencies listed in that addon's manifest. For Docker, mount the repository directory into the Odoo container and include the mounted path in `addons_path`.

You can also install a single addon by copying its directory into an addons directory already on `addons_path`. For example, copy `innosynch_ai/` or `innosynch_product_feeds/` as a directory; the matching `__manifest__.py` should be directly inside it.

## Repository layout

```text
.
├── README.md
├── innosynch_ai/
│   ├── __manifest__.py
│   ├── README.md
│   ├── models/
│   ├── views/
│   ├── wizard/
│   ├── security/
│   ├── tests/
│   └── static/description/
└── innosynch_product_feeds/
    ├── __manifest__.py
    ├── README.md
    ├── controllers/
    ├── models/
    ├── views/
    ├── security/
    ├── tests/
    └── static/description/
```

## Adding another addon

Add each new Odoo module as a sibling directory. Include a valid `__manifest__.py`, a module README, its license, and the source, security, views, tests, and listing assets it needs. Add a row and documentation link to this index. Keep module-specific requirements and licensing in that module's own documentation and manifest.

## License

Each addon declares its license in its manifest. See the corresponding module's `LICENSE` file and README before using or redistributing it.
