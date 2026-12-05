# Innosynch AI Assistant for Odoo 19

![Innosynch AI](static/description/banner.png)

Write product texts, translate your catalogue into every language you sell in,
summarize sales orders and draft customer e-mails, directly inside Odoo.

**Bring your own AI:** ChatGPT (OpenAI), Claude (Anthropic), Gemini (Google),
Mistral AI (France), or any OpenAI-compatible service such as **Ollama** on your own server,
OpenRouter, Groq or DeepSeek. You only paste an API key. You pay the provider
directly; there is no extra subscription.

- Free and open source (LGPL-3)
- Odoo 19, Community and Enterprise
- No extra Python packages needed

---

## Contents

1. [Features](#features)
2. [How it works](#how-it-works)
3. [Requirements](#requirements)
4. [Installation](#installation)
5. [Setup in 3 steps](#setup-in-3-steps)
6. [Supported AI providers](#supported-ai-providers)
7. [Using the AI features](#using-the-ai-features)
8. [Permissions: who may use which AI](#permissions-who-may-use-which-ai)
9. [Privacy and data protection](#privacy-and-data-protection)
10. [Troubleshooting](#troubleshooting)
11. [For developers](#for-developers)
12. [Publishing and releases](#publishing-and-releases)
13. [License](#license)

---

## Features

| Feature | Where | What it does |
|---|---|---|
| **AI Writer** | Product form, or select many products in the list | Writes the sales description and the website shop description. Choose language, tone, length, SEO keywords and extra instructions. Preview and edit before saving. |
| **AI Translate** | Product form, or select many products in the list | Translates product name, sales description and shop description into all your active languages at once. HTML layout is kept exactly. |
| **AI Summary** | Sales order | Posts a short summary of the order (status, open delivery, invoice, payment, next step) as an internal note. |
| **AI E-mail** | Sales order | Drafts an e-mail to the customer **in the customer's language**: status update, thank you, follow-up, delay apology, payment reminder or your own purpose. Opens in the normal e-mail editor; nothing is sent automatically. |
| **AI Connections** | Sales > Configuration > Innosynch AI | Add as many AI providers and models as you like. Archive or delete them at any time. |
| **Which AI does what** | Settings > Innosynch AI | Choose a default AI and, optionally, a different AI for each feature (e.g. a strong model for shop texts, a cheap one for summaries). |
| **Permissions** | User settings, connection form | Decide who may use AI, and limit expensive connections to certain user groups. |
| **Brand voice** | Settings > Innosynch AI | Style rules added to every AI text, e.g. "friendly, short sentences, informal Du in German". |
| **Usage log** | Sales > Configuration > Innosynch AI > Usage Log | Every request with user, feature, model, tokens and duration. Prompts and answers are **not** stored. |

---

## How it works

The module does not include or host an AI model. It connects your Odoo database to an AI service that you configure and pay directly.

1. A user with the **Innosynch AI: User** access right clicks an AI action in Odoo.
2. The relevant wizard gathers the options and the product or order information needed for that action.
3. The AI service chooses the connection assigned to that feature in Settings. If none is assigned, it uses the default connection. If that is not available, it looks for an active connection the user is permitted to use.
4. The service builds the provider request, sends it from the Odoo server, and waits up to 120 seconds. Temporary provider errors (HTTP 500, 502, 503, 504 or 529) are retried up to two times.
5. The answer is checked and then used by the feature: product text can be reviewed before applying, translations are written to their target languages, order summaries are posted as internal notes, and e-mails open in Odoo's regular composer.
6. The module records request metadata in the usage log. It does not save the prompt or generated answer in that log.

Product descriptions are sanitized before they are saved as HTML. For translated HTML, tags that do not match the source are rejected. The AI output should still be reviewed: generated text can be inaccurate, and users remain responsible for checking it before publication or sending.

---

## Requirements

- **Odoo 19.0** (the addon manifest version is `19.0.1.0.0`).
- Odoo's **Sales** application (`sale_management`).
- The Python package **requests**. It is an Odoo runtime dependency and is normally included in standard Odoo installations; the module declares it in its manifest.
- Outbound network access from the Odoo server to the selected AI provider. For a self-hosted OpenAI-compatible service, the Odoo server must be able to reach its configured base URL.
- At least one configured AI connection. An API key is required for hosted providers; it may be left blank for compatible services that do not require authentication, such as a local Ollama server.

The module works with Odoo Community and Enterprise editions. The website shop description is available only when the relevant eCommerce field is present in the installed Odoo database; the other product and sales features do not require eCommerce.

---

## Installation

1. Put the **`innosynch_ai` addon directory** in an Odoo addons directory included in `addons_path`
   (for Docker, this is commonly a directory mounted at `/mnt/extra-addons`).
2. Restart Odoo.
3. Go to **Apps**, click **Update Apps List**, search for **Innosynch AI** and click **Activate**.

The addon's technical name is the directory name `innosynch_ai`. Keep that directory name when installing or packaging it.

---

## Setup in 3 steps

### Step 1: Get an API key

Create a key at your AI provider (links in the [provider table](#supported-ai-providers)).
Google Gemini has a free tier, which is the easiest way to try the module.

### Step 2: Add an AI connection

Go to **Sales > Configuration > Innosynch AI > Connections** and click **New**.

1. Choose the **Provider**. The recommended model is filled in for you.
2. Paste your **API key**.
3. Click **Test Connection**. You should see "Connection works".

![AI connections](static/description/screenshots/02_connections.png)

![Connection form](static/description/screenshots/03_connection_form.png)

### Step 3: Choose which AI does what

Go to **Settings > Innosynch AI** and pick the **Default AI**. That's all.
Optionally choose a different connection per feature and add your brand voice.

![Settings](static/description/screenshots/01_settings.png)

> The administrator who installs the module gets the access right
> **Innosynch AI: Administrator** automatically. Give other users the right
> **Innosynch AI: User** (see [Permissions](#permissions-who-may-use-which-ai)).

---

## Supported AI providers

| Provider | Recommended model (default) | Get a key | Notes |
|---|---|---|---|
| **Google Gemini** | `gemini-3.8-flash` | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | Free tier available |
| **OpenAI (ChatGPT)** | `gpt-5-mini` | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) | |
| **Anthropic Claude** | `claude-opus-5-5` | [platform.claude.com/settings/keys](https://platform.claude.com/settings/keys) | Use `claude-haiku-5-5` for a cheaper option |
| **Mistral AI** | `mistral-small-latest` | [console.mistral.ai/api-keys](https://console.mistral.ai/api-keys) | Company based in the EU |
| **Other (OpenAI-compatible)** | you enter it | depends on the service | Ollama, LM Studio, vLLM, OpenRouter, Groq, DeepSeek, Together and others |

You can type **any model name** your provider offers into the **Model** field, for
example a newer or cheaper model. Leave it empty to use the recommended one.

### Using "Other (OpenAI-compatible)"

Enter the **Base URL** and the **Model**. The API key is optional (a local Ollama needs none).

| Service | Base URL | Model example |
|---|---|---|
| Ollama (own server) | `http://YOUR-SERVER:11434/v1` | `llama3.3`, `mistral-small3.2`, `qwen3` |
| Ollama on the same machine as Odoo in Docker | `http://host.docker.internal:11434/v1` | `llama3.3` |
| OpenRouter | `https://openrouter.ai/api/v1` | `mistralai/mistral-small-3.2-24b-instruct` |
| Groq | `https://api.groq.com/openai/v1` | see Groq console |
| DeepSeek | `https://api.deepseek.com` | `deepseek-chat` |

> **Docker tip:** inside a Docker container, `localhost` is the container itself.
> Use `host.docker.internal` (Docker Desktop) or the server's IP address.

---

## Using the AI features

### Write product texts (AI Writer)

Open a product and click **AI Writer** at the top.

![Product buttons](static/description/screenshots/04_product_buttons.png)

Choose language, tone and length, optionally add SEO keywords and instructions,
then click **Generate**.

![AI Writer](static/description/screenshots/05_ai_writer.png)

Review and edit the result, then click **Apply**. Click **Regenerate** for a new version.
The example below was written in German:

![AI Writer preview](static/description/screenshots/06_ai_writer_preview_de.png)

**Many products at once:** in the product list, select products and use
**Actions > AI: Write Product Texts**. The texts are generated and saved directly.

### Translate products (AI Translate)

First activate the languages you sell in: **Settings > Languages**.
Then open a product and click **AI Translate**, choose the target languages and click **Translate**.

![AI Translate](static/description/screenshots/07_ai_translate.png)

Check or edit any translation with the language button next to a field:

![Translations](static/description/screenshots/08_translations_result.png)

**Many products at once:** select products in the list and use **Actions > AI: Translate Products**.

### Summarize a sales order (AI Summary)

Open a sales order and click **AI Summary**. A short summary is posted as an internal note,
in the language of the user who clicked.

![Order summary](static/description/screenshots/09_order_summary.png)

### Draft a customer e-mail (AI E-mail)

Open a sales order and click **AI E-mail**. The language is preset to the customer's language.
Choose the purpose, add instructions if you like, and click **Write Draft**.

![E-mail wizard](static/description/screenshots/10_email_wizard.png)

The draft opens in the normal Odoo e-mail editor. Edit it and click **Send** when you are happy.

![E-mail draft](static/description/screenshots/11_email_draft_de.png)

---

## Permissions: who may use which AI

The module adds two access rights (**Settings > Users > a user > Access Rights > Innosynch AI**):

| Access right | Can do |
|---|---|
| *(none)* | Does not see any AI buttons |
| **User** | Uses the AI buttons, with the connections allowed for their groups. Sees only their own usage log. |
| **Administrator** | Everything above, plus: adds, edits and deletes connections, sees API keys, chooses which AI does what, sees the usage of all users. |

![Access rights](static/description/screenshots/12_access_rights.png)

**Limit a connection:** in a connection, fill **Allowed Groups** (e.g. only *Sales / Administrator*
may use the expensive model). Empty means every AI user may use it.

**Add or remove AI later:** create new connections, archive them to pause them, or delete them.
If a feature's connection is archived, the module falls back to the default AI.

Users still need the normal Odoo rights for what they change: for example, only users who
may edit products can apply AI texts to products.

---

## Privacy and data protection

- **You choose where data goes.** Only the data needed for one request is sent to the provider
  you selected: product facts (name, category, price, descriptions, variants) or order facts
  (products, quantities, status, customer name).
- **Nothing is sent automatically.** AI only runs when a user clicks a button.
- **No prompts or answers are stored** in the usage log; only metadata (user, feature, model, tokens, duration).
  Log entries older than 180 days are deleted automatically.
- **API keys** are readable by AI administrators only.
- **Keep data in the EU or on your own server:** use Mistral AI, or run an open model with
  Ollama on your own server via "Other (OpenAI-compatible)". Then no data leaves your infrastructure.
- Check your provider's data processing terms (DPA) before sending personal data.
  This module does not change what the provider does with the data.

---

## Troubleshooting

| Message | What to do |
|---|---|
| *No AI connection is set up yet* | Add a connection (Setup, step 2). |
| *The AI connection "..." has no API key* | Open the connection and paste the key. |
| *... rejected the API key* | The key is wrong, expired or has no credit. Create a new key at the provider. |
| *... does not know the model "..."* | Check the spelling of the model name, or empty the field to use the default. |
| *... rate limit or quota reached* | Wait a minute, or check your plan and billing at the provider. Free tiers have daily limits. |
| *... did not answer within 120 seconds* | The provider is busy. Try again, or use a faster model. |
| *You are not allowed to use AI features* | Ask your administrator for the access right **Innosynch AI: User**. |
| The AI buttons are missing | The user lacks the access right **Innosynch AI: User**. |
| Translating many products stops after about 2 minutes | Odoo stops long requests (`limit_time_real`, default 120 s). Translate fewer products per run, or raise `limit_time_real` in the Odoo configuration. |

Every request, including errors, appears in the **Usage Log**:

![Usage log](static/description/screenshots/13_usage_log.png)

---

## For developers

### Service API

All features call the abstract model `innosynch.ai.service`. Other server-side Odoo modules can use it too:

```python
text = self.env["innosynch.ai.service"].generate(
    "Write a one-line slogan for our summer sale",
    purpose="other",  # short purpose code recorded in the usage log
    record=self,      # optional Odoo record associated with the request
)
data = self.env["innosynch.ai.service"].generate_json(
    'Return a JSON object with the key "slogan".'
)
```

`generate()` returns answer text; `generate_json()` parses a JSON object from the answer and raises an Odoo `UserError` if it is invalid. Both methods check connection permissions and write a usage-log entry. Optional arguments include `system`, `purpose`, `record`, and `connection`; see `models/ai_service.py` for the method signatures and provider behavior.

### Project layout

| Path | Responsibility |
|---|---|
| `__manifest__.py` | Addon metadata, Odoo dependency, access/data files, and listing image |
| `models/ai_service.py` | Provider-neutral service, HTTP requests, provider adapters, retries, JSON parsing, and logging |
| `models/ai_connection.py` | Provider/model/API-key configuration and connection permissions |
| `models/ai_log.py` | Usage metadata and automatic cleanup of entries older than 180 days |
| `models/res_config_settings.py` | Default and per-feature connection selection and brand voice |
| `models/product_template.py`, `models/sale_order.py` | Product and sales-order actions and the business facts supplied to prompts |
| `wizard/` | Product text generation, translation, and customer e-mail draft flows |
| `views/` | Odoo forms, menus, settings, and product/order actions |
| `security/` | User groups, record rules, and model access rights |
| `static/description/` | Odoo Apps listing description, banner, icon, and screenshots |
| `i18n/innosynch_ai.pot` | Translation template |
| `tests/` | Odoo transaction tests; external HTTP calls are mocked |

Run the module tests against a disposable Odoo test database:

```bash
odoo -d <db> -u innosynch_ai --test-tags /innosynch_ai --stop-after-init
```

The command requires an installed Odoo server and a database configured for it. The tests mock provider HTTP responses, so they do not need a real API key or make requests to AI providers.

**Add a provider:** add its metadata to `PROVIDERS` and implement `_call_<code>(config, system_prompt, prompt, json_mode)` in `models/ai_service.py`. Return the answer text and token counts as `(text, {"in": input_tokens, "out": output_tokens})`. Add focused mocked tests for request formatting, response parsing, and errors.

---

## Publishing and releases

### GitHub

The addon technical name and directory are **`innosynch_ai`**. This project is published in the GitHub repository [`lamichhaneamrit/Innosynch_odd_modules`](https://github.com/lamichhaneamrit/Innosynch_odd_modules); the repository name does not need to match the Odoo addon name. Keep the addon directory and technical name unchanged because Odoo model names, access rules, tests, and translations refer to it.

To publish a copy of this addon to GitHub, create a repository under your account, then run these commands from the addon directory:

```bash
git init
git add .
git commit -m "Initial release of Innosynch AI Assistant"
git branch -M main
git remote add origin https://github.com/<YOUR-ACCOUNT>/Innosynch_odd_modules.git
git push -u origin main
```

Replace `<YOUR-ACCOUNT>` with your GitHub username or organization. Before making a repository public, review the staged files and confirm that they contain no API keys, customer data, database backups, or other private material. The `.pyc` files sometimes created by Python are not source files and should not be included in a public release.

### Odoo Apps

The addon is structured as a single Odoo module. For an Odoo Apps submission, prepare a release archive containing the `innosynch_ai` addon directory with `__manifest__.py` directly inside it, plus the required Python, XML, CSV, translation, license, and static description files. Do not include local virtual environments, databases, API keys, or Python cache files.

Before submitting a release:

- Install the archive into a clean Odoo 19 database and run the module tests.
- Check the manifest version, dependencies, license, author/maintainer details, and listing images.
- Review the listing description and screenshots in `static/description/`.
- Verify that the archive has the expected top-level module directory and that the module installs and upgrades.
- Check the current Odoo Apps submission requirements and complete the submission through your Odoo account. A README and a GitHub repository do not by themselves publish or certify an app.

Use a versioned Git tag and matching addon manifest version for each release so users can identify the exact source version.

---

## License

Copyright 2026 Innosynch.
Licensed under the GNU Lesser General Public License v3.0 or later (LGPL-3). See [LICENSE](LICENSE).

AI provider names (OpenAI, ChatGPT, Anthropic, Claude, Google, Gemini, Mistral, Ollama and others)
are trademarks of their owners. This module is not affiliated with or endorsed by them.

---

## Custom development

Need another AI feature, a connector or an Odoo customization? **Innosynch** builds
Odoo modules for companies across Europe.
<!-- TODO (Innosynch): add your contact e-mail and website here -->
