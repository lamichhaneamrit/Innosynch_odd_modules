# Innosynch Odoo Modules

This repository is a collection of Odoo addons maintained by Innosynch. Each addon lives in its own directory and includes its manifest, source files, security rules, views, tests, and module-specific documentation.

## Modules

| Addon | Odoo version | Description | Documentation |
|---|---|---|---|
| [`innosynch_ai`](innosynch_ai/) | 19.0 | AI-assisted product text writing and translation, sales-order summaries, and customer e-mail drafts. | [Module README](innosynch_ai/README.md) |
| [`innosynch_product_feeds`](innosynch_product_feeds/) | 19.0 | Product catalogue feeds for Google Merchant Center, Meta Shops, and CSV/XML integrations. | [Module README](innosynch_product_feeds/README.md) |

Each addon has its own technical name and can be installed independently. Follow the module-specific README for features, configuration, requirements, and tests.

## Install an addon

1. Clone this repository or download the addon directory you need.
2. Add the repository root (or the directory containing the chosen addon) to your Odoo `addons_path`.
3. Restart Odoo, update the Apps list, then install the addon from **Apps**.

For example, the repository root contains `innosynch_ai/`, whose Odoo technical name is `innosynch_ai`.

## Repository layout

```text
.
├── README.md                 # This collection overview
├── innosynch_ai/              # Standalone Odoo addon
│   ├── __manifest__.py
│   ├── README.md              # Addon documentation
│   ├── models/
│   ├── views/
│   ├── wizard/
│   ├── security/
│   ├── tests/
│   └── static/description/
└── innosynch_product_feeds/   # Standalone Odoo addon
    ├── __manifest__.py
    ├── README.md              # Addon documentation
    ├── controllers/
    ├── models/
    ├── views/
    ├── security/
    ├── tests/
    └── static/description/
```

New addons should be added as sibling directories. Include a valid `__manifest__.py` and a README in each addon, and document its supported Odoo version, dependencies, installation, configuration, license, and tests.

## License

Each addon declares its own license in its manifest. See the relevant addon's `LICENSE` file and README before using or redistributing it.
