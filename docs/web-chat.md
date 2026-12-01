# Satelligence browser chat

The browser chat is an optional local interface to the managed Qwen model. It is served by a small Python process bound to `127.0.0.1`; it does not start, stop, or manage LM Studio. The default provider is the local model, with no automatic cloud fallback.

## Start and stop

From the repository root, open PowerShell and start the managed model:

```powershell
python -B scripts/local_ai.py start --console
```

Leave that window open. In a second PowerShell window, start the browser server:

```powershell
python -B scripts/satelligence_web.py --port 8765
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) in a browser on the same computer. Keep using this address consistently: `localhost` and `127.0.0.1` are different browser origins and have separate site storage.

Use **Ctrl+C** in the server window to stop browser chat. This leaves the local model alone. To unload the managed model separately, run this in another PowerShell window:

```powershell
python -B scripts/local_ai.py stop --console
```

That command unloads this deployment's model; LM Studio may remain open. The web server only contacts the configured local model endpoint when the local provider is selected. It does not load a model or stop the model server.

## Using chat and settings

- Start a conversation, switch among saved conversations, or delete one from the history list. Responses stream as they are generated; **Stop** interrupts the browser request. An interrupted assistant response is shown but excluded from later conversation context.
- The **Settings** dialog selects the local provider or, when configured on the server, the optional OpenAI provider. It also saves a maximum response-token setting (64–3072; default 1024). Settings are saved in this browser's site storage.
- The local Qwen provider is selected by default and makes no paid API request. If the local model is unavailable, chat remains unavailable until it is ready; there is no cloud fallback.

## Conversation storage and privacy

Conversation history and preferences are stored in this browser profile's `localStorage`, under the Satelligence origin. History is capped at 100 conversations. It is not stored in a Satelligence server-side conversation database. Deleting a conversation removes it from the site's browser storage; clearing browser site data also removes the saved history and preferences.

Browser storage is scoped to an origin (scheme, host, and port). The loopback URL above, `http://localhost:8765`, and the HTTPS gateway hostname each have separate history and settings. Anyone who can use the same browser profile and origin may be able to read that browser's saved conversations, so use browser/device access controls appropriate for the content.

With the local provider, each submitted turn and the conversation context needed for the response go to the local Satelligence server and then the configured loopback LM Studio endpoint. With the optional OpenAI provider, that context is sent from the server to the OpenAI API. Do not select that provider for content you do not want sent to OpenAI. The API key is held by the server process and is never entered into or saved by the browser.

## Optional OpenAI API provider

This provider is disabled unless the **server process** has both `SATELLIGENCE_OPENAI_API_KEY` and `SATELLIGENCE_OPENAI_MODEL` set. The model value is an OpenAI model identifier, not a URL. Set them in the server process environment using your normal secret-handling method, then restart the server. Never put the key in browser settings, source control, or a shared command example. The settings page reports whether the server has made the provider available; selecting it is an explicit opt-in.

OpenAI API usage is billed to the API account/organization associated with the key and may incur charges for the key owner. ChatGPT subscription credits or usage should not be assumed to cover API requests; any API credit benefit must be explicitly available in the configured API organization. See [OpenAI's billing guidance](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform). The local Qwen provider remains the default and has no cloud fallback.

## Optional Cloudflare Access gateway

The M-TechLabs instance uses [satelligence.m-techlabs.com](https://satelligence.m-techlabs.com). Access is restricted to the owner. The PC must stay awake with the local model, web server and tunnel running. The browser sends remote chat traffic through Cloudflare. Model generation takes place on the PC with the local provider selected.

The Python server always binds to loopback. The `--access-*` options let it validate requests arriving through a separately configured HTTPS gateway; they do not create a hostname, tunnel, Cloudflare resource, or Access policy. Use a real hostname, team domain, and Access application audience from the owner-managed configuration. For example, this is a placeholder template only:

```powershell
python -B scripts/satelligence_web.py --port 8765 --access-host chat.example.invalid --access-team YOUR_TEAM --access-aud YOUR_ACCESS_APPLICATION_AUDIENCE
```

For a gateway, install the optional signature-verification library in the same Python environment with `python -m pip install -r scripts/requirements-web-access.txt`. Local-only chat uses the Python standard library. All three Access options are required together. Configure the gateway to proxy to the loopback server and configure Cloudflare Access to restrict the application to the owner’s identity before publishing any hostname. Verify that the policy and the protected HTTPS route work before sharing or enabling external access. Without that owner-only Access policy, do not publish the service. The configured gateway hostname has its own browser history because it is a different origin from `127.0.0.1`.
