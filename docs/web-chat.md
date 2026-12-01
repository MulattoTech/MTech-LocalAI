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

## Memory, archiving and moving hosts

**Memory & archive** controls two independent options for local chat. **Archive conversations** saves newly completed local turns on the host until you delete them. **Use saved memory** lets Qwen use relevant saved facts and human messages from previous archived conversations. Both options start enabled in each browser. The archive can keep a message for years. The model sees a bounded selection of relevant text in each answer, so an item can still be available in archive search even if Qwen misses it.

Add a fact under **Saved memory**, or send a local message such as `Remember that my project codename is Marigold` with archiving enabled. To remove a fact from future retrieval, remove the saved memory and any archived conversation that contains the original statement. Search the archive and open an old conversation to continue it on another device. The archive database has a 1 GiB limit and reports an error if it fills. It keeps existing records until you delete them. The sidebar also keeps a browser-specific cache of up to 100 conversations. Removing a sidebar entry only clears that browser copy. Sending another message in an older browser-only conversation archives the new completed turn.

On Windows the host stores the archive and plugin catalogue under `%LOCALAPPDATA%\Satelligence\web`. On Linux it uses `$XDG_DATA_HOME/Satelligence/web` (default `~/.local/share/Satelligence/web`). On macOS it uses `~/Library/Application Support/Satelligence/web`. To choose another location, set `SATELLIGENCE_DATA_DIR` to an absolute, private directory before starting the server. To move hosts or make an offline backup, stop the web server, copy that entire data directory to private storage, then start the destination server with the copied directory configured. The databases contain readable personal content. Protect them and their backups using the host's access controls and disk encryption.

Browser preferences are scoped to the scheme, host and port. The owner can access the same host archive through localhost or the authenticated M-TechLabs site. Selecting the OpenAI provider sends the current thread context to OpenAI after the browser's consent step for an existing chat. Archive retrieval, suggestions and the Ralph Loop use the local model. Saving and retrieving text does not train or change model weights.

## Next-message suggestions and the Ralph Loop

After a local exchange, request suggestions to see follow-up prompts based on that conversation. Selecting a suggestion puts it in the composer for editing. For work on Satelligence itself, give Qwen a goal and a way to judge the result, such as a design constraint or acceptance criterion.

Start **Ralph Loop** to have Qwen propose its own next prompt, answer it and repeat up to your chosen turn count. The generated prompts and answers appear in the thread. Stop the loop to take over. The loop can critique a plan, draft code and suggest tests in the conversation. Applying a patch, running a test, deploying a build or changing model weights requires a separate action.

## Plugins and MTerm-CLI

Open **Plugins** to browse the local catalogue. Install and enable a plugin to use it. A custom prompt plugin has a name, description and template with a literal `{input}` placeholder. Run it with your text and place the draft in the composer when you want to use it. You can disable, uninstall or delete custom entries later.

The MTerm-CLI plugin connects to the host's installed MCP gateway. Choose **Connection status**, **Read Satelligence overview**, or **Calculator**. The overview reads the opening 25 lines of the running checkout's README through MTerm. Review the result and choose **Bring into conversation** to use it in a follow-up or a Ralph Loop design discussion. [Open the plugin manager](https://satelligence.m-techlabs.com/#plugins).

This adapter uses the managed Windows installation. It starts the installed Node executable at `C:\Program Files\nodejs\node.exe` and opens a short-lived local stdio MCP session. The gateway defaults to `H:\MTechLabs\MCP`. A host administrator can set `SATELLIGENCE_MTERM_HOME` to the absolute directory of another trusted installation containing `runtime\gateway.mjs` and `state\manager.json`. Its existing manager policy applies. This installation is a separate prerequisite when moving the app to a new host.

## Optional OpenAI API provider

This provider is disabled unless the **server process** has both `SATELLIGENCE_OPENAI_API_KEY` and `SATELLIGENCE_OPENAI_MODEL` set. The model value is an OpenAI model identifier, not a URL. Set them in the server process environment using your normal secret-handling method, then restart the server. Never put the key in browser settings, source control, or a shared command example. The settings page reports whether the server has made the provider available; selecting it is an explicit opt-in.

OpenAI API usage is billed to the API account/organization associated with the key and may incur charges for the key owner. ChatGPT subscription credits or usage should not be assumed to cover API requests; any API credit benefit must be explicitly available in the configured API organization. See [OpenAI's billing guidance](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform). The local Qwen provider remains the default and has no cloud fallback.

## Optional Cloudflare Access gateway

The M-TechLabs instance uses [satelligence.m-techlabs.com](https://satelligence.m-techlabs.com). Access is restricted to the owner. The PC must stay awake with the local model, web server and tunnel running. The browser sends remote chat traffic through Cloudflare. Model generation takes place on the PC with the local provider selected.

The Python server always binds to loopback. The `--access-*` options let it validate requests arriving through a separately configured HTTPS gateway; they do not create a hostname, tunnel, Cloudflare resource, or Access policy. Use a real hostname, team domain, and Access application audience from the owner-managed configuration. For example, this is a placeholder template only:

```powershell
python -B scripts/satelligence_web.py --port 8765 --access-host chat.example.invalid --access-team YOUR_TEAM --access-aud YOUR_ACCESS_APPLICATION_AUDIENCE
```

For a gateway, install the optional signature-verification library in the same Python environment with `python -m pip install -r scripts/requirements-web-access.txt`. Local-only chat uses the Python standard library. All three Access options are required together. Configure the gateway to proxy to the loopback server and configure Cloudflare Access to restrict the application to the owner’s identity before publishing any hostname. Verify that the policy and the protected HTTPS route work before sharing or enabling external access. This deployment has one owner and one shared host archive and plugin catalogue.
