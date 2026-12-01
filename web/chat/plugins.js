(() => {
  "use strict";

  const API = "/api/plugins";
  const CLIENT_HEADER = "X-Satelligence-Client";
  const $ = (id) => document.getElementById(id);
  let dialog;
  let list;
  let status;
  let createForm;
  let createError;
  let lastTrigger = null;
  let pending = false;
  let plugins = [];

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function button(label, action, className = "plugin-button") {
    const element = node("button", className, label);
    element.type = "button";
    element.addEventListener("click", action);
    return element;
  }

  function field(labelText, id, options = {}) {
    const label = node("label", "plugin-field");
    label.htmlFor = id;
    label.append(node("span", "plugin-field-label", labelText));
    const control = options.multiline ? document.createElement("textarea") : document.createElement("input");
    control.id = id;
    control.name = id;
    if (options.multiline) {
      control.rows = options.rows || 4;
      control.maxLength = options.maxLength || 12000;
    } else {
      control.type = options.type || "text";
      control.maxLength = options.maxLength || 120;
    }
    if (options.required) control.required = true;
    if (options.placeholder) control.placeholder = options.placeholder;
    label.append(control);
    return { label, control };
  }

  function buildDialog() {
    if (dialog) return;
    dialog = node("dialog", "plugins-dialog");
    dialog.setAttribute("aria-labelledby", "plugins-title");
    dialog.setAttribute("aria-describedby", "plugins-description");

    const header = node("header", "plugins-header");
    const headingGroup = node("div", "");
    const heading = node("h2", "", "Plugins");
    heading.id = "plugins-title";
    headingGroup.append(heading);
    const close = button("×", () => closeDialog(), "plugins-close");
    close.setAttribute("aria-label", "Close plugins");
    header.append(headingGroup, close);

    const body = node("div", "plugins-body");
    const description = node("p", "plugins-description");
    description.id = "plugins-description";
    description.textContent = "Browse available tools, manage installed plugins, or create a private prompt plugin.";
    status = node("p", "plugins-status");
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    list = node("div", "plugin-list");
    list.setAttribute("aria-label", "Plugin catalogue");

    const sectionHeading = node("h3", "plugins-section-title", "Create a prompt plugin");
    const sectionHelp = node("p", "plugins-help", "Use {input} where the user's text should appear in your instruction.");
    createForm = node("form", "plugin-create-form");
    const name = field("Name", "plugin-create-name", { required: true, placeholder: "For example, Meeting notes" });
    const descriptionField = field("Description", "plugin-create-description", { required: true, maxLength: 500, placeholder: "What this plugin helps with" });
    const template = field("Prompt template", "plugin-create-template", { required: true, multiline: true, rows: 5, placeholder: "Turn this into concise meeting notes:\n{input}" });
    template.control.setAttribute("aria-describedby", "plugin-template-help");
    const templateHelp = node("span", "plugin-help-inline", "Include {input} in the template.");
    templateHelp.id = "plugin-template-help";
    createError = node("p", "plugin-error");
    createError.setAttribute("role", "alert");
    createError.hidden = true;
    const create = node("button", "plugin-button plugin-button-primary", "Create plugin");
    create.type = "submit";
    createForm.append(name.label, descriptionField.label, template.label, templateHelp, createError, create);
    createForm.addEventListener("submit", createPlugin);

    body.append(description, status, list, sectionHeading, sectionHelp, createForm);
    dialog.append(header, body);
    document.body.append(dialog);
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) closeDialog();
    });
    dialog.addEventListener("close", () => lastTrigger?.focus());
  }

  function setBusy(value, message = "") {
    pending = value;
    if (message) status.textContent = message;
    if (dialog?.open) renderPlugins();
    createForm?.querySelectorAll("input, textarea, button").forEach((control) => { control.disabled = value; });
  }

  function chatBusy() {
    try { return window.SatelligenceChat?.getState?.().busy === true; }
    catch { return false; }
  }

  async function api(action, values = {}) {
    const response = await fetch(API, {
      method: "POST",
      headers: { "Content-Type": "application/json", [CLIENT_HEADER]: "web" },
      body: JSON.stringify({ action, ...values })
    });
    let payload;
    try { payload = await response.json(); }
    catch { throw new Error("The plugin service returned an invalid response."); }
    if (!response.ok) {
      const message = typeof payload?.error === "string" ? payload.error : `Plugin request failed (${response.status}).`;
      throw new Error(message);
    }
    return payload;
  }

  function normalizePlugin(item) {
    if (!item || typeof item.id !== "string" || typeof item.name !== "string") return null;
    return {
      id: item.id,
      name: item.name,
      description: typeof item.description === "string" ? item.description : "",
      kind: typeof item.kind === "string" ? item.kind : "prompt",
      installed: item.installed === true,
      enabled: item.enabled === true,
      custom: item.custom === true
    };
  }

  async function loadPlugins() {
    setBusy(true, "Loading plugins…");
    try {
      const payload = await api("list");
      plugins = Array.isArray(payload.plugins) ? payload.plugins.map(normalizePlugin).filter(Boolean) : [];
      if (!Array.isArray(payload.plugins)) throw new Error("The plugin catalogue is unavailable.");
      status.textContent = plugins.length ? `${plugins.length} plugin${plugins.length === 1 ? "" : "s"} available.` : "No plugins are available yet.";
      renderPlugins();
    } catch (error) {
      plugins = [];
      renderPlugins();
      status.textContent = error.message || "Could not load plugins.";
    } finally {
      setBusy(false);
    }
  }

  function addAction(actions, label, action, className) {
    const control = button(label, action, className);
    control.disabled = pending;
    actions.append(control);
  }

  function renderPlugins() {
    if (!list) return;
    list.replaceChildren();
    if (!plugins.length) {
      const empty = node("p", "plugin-empty", pending ? "Loading the catalogue…" : "No plugins to show.");
      list.append(empty);
      return;
    }
    for (const plugin of plugins) {
      const card = node("article", "plugin-card");
      const copy = node("div", "plugin-card-copy");
      const title = node("h4", "plugin-name", plugin.name);
      const desc = node("p", "plugin-description", plugin.description || "No description provided.");
      const meta = node("p", "plugin-meta");
      const tags = [plugin.kind === "mterm" ? "MTerm tool" : plugin.custom ? "Custom prompt" : "Prompt plugin"];
      if (plugin.installed) tags.push(plugin.enabled ? "Installed · enabled" : "Installed · disabled");
      else tags.push("Not installed");
      meta.textContent = tags.join(" · ");
      copy.append(title, desc, meta);
      const actions = node("div", "plugin-card-actions");
      if (!plugin.installed) {
        addAction(actions, "Install", () => mutate("install", plugin), "plugin-button plugin-button-primary");
      } else {
        if (plugin.enabled) {
          addAction(actions, "Disable", () => mutate("disable", plugin), "plugin-button");
        addAction(actions, plugin.kind === "mterm" ? "Check / evaluate" : "Use plugin", () => showRunForm(plugin, card), "plugin-button plugin-button-primary");
        } else {
          addAction(actions, "Enable", () => mutate("enable", plugin), "plugin-button plugin-button-primary");
        }
        addAction(actions, "Uninstall", () => mutate("uninstall", plugin), "plugin-button plugin-button-subtle");
      }
      if (plugin.custom) addAction(actions, "Delete", () => mutate("delete", plugin), "plugin-button plugin-button-danger");
      card.append(copy, actions);
      if (plugin.kind === "mterm" && plugin.enabled) {
        const help = node("p", "plugin-help-inline plugin-mterm-help", "Connection status checks MTerm availability. Read Satelligence overview returns the first 25 lines of the deployment README, not Git status. Calculator evaluates a math expression.");
        card.append(help);
      }
      list.append(card);
    }
  }

  async function mutate(action, plugin) {
    if (pending) return;
    setBusy(true, `${action[0].toUpperCase()}${action.slice(1)}ing ${plugin.name}…`);
    try {
      await api(action, { id: plugin.id });
      await loadPlugins();
      const past = { install: "installed", enable: "enabled", disable: "disabled", uninstall: "uninstalled", delete: "deleted" }[action] || action;
      status.textContent = `${plugin.name} ${past}.`;
    } catch (error) {
      status.textContent = error.message || `Could not ${action} ${plugin.name}.`;
      setBusy(false);
    }
  }

  function showRunForm(plugin, card) {
    if (pending) return;
    if (chatBusy()) {
      status.textContent = "Wait for the current chat response to finish before using a plugin.";
      return;
    }
    dialog.querySelectorAll(".plugin-run-form").forEach((form) => form.remove());
    const form = node("form", "plugin-run-form");
    const runId = `plugin-run-${plugin.id.replace(/[^a-z0-9_-]/gi, "-")}`;
    let inputControl;
    let getRunInput;
    let initialFocus;
    if (plugin.kind === "mterm") {
      const actionLabel = node("label", "plugin-field");
      actionLabel.htmlFor = `${runId}-action`;
      actionLabel.append(node("span", "plugin-field-label", "MTerm action"));
      const actionSelect = document.createElement("select");
      actionSelect.id = `${runId}-action`;
      actionSelect.name = `${runId}-action`;
      for (const optionData of [
        { value: "status", label: "Connection status" },
        { value: "project", label: "Read Satelligence overview" },
        { value: "calculator", label: "Calculator" }
      ]) {
        const option = document.createElement("option");
        option.value = optionData.value;
        option.textContent = optionData.label;
        actionSelect.append(option);
      }
      actionLabel.append(actionSelect);
      const inputField = field("Math expression", runId, { multiline: true, rows: 2, maxLength: 1000, placeholder: "For example, (18 + 6) / 3" });
      inputField.label.hidden = true;
      inputField.control.required = false;
      inputControl = inputField.control;
      initialFocus = actionSelect;
      getRunInput = () => actionSelect.value === "calculator"
        ? inputControl.value
        : actionSelect.value === "project" ? "project" : "";
      const submit = node("button", "plugin-button plugin-button-primary", "Check connection");
      submit.type = "submit";
      actionSelect.addEventListener("change", () => {
        const calculator = actionSelect.value === "calculator";
        inputField.label.hidden = !calculator;
        inputField.control.required = calculator;
        if (!calculator) inputField.control.value = "";
        submit.textContent = calculator
          ? "Evaluate expression"
          : actionSelect.value === "project" ? "Read overview" : "Check connection";
      });
      form.append(actionLabel, inputField.label);
      const actions = node("div", "plugin-result-actions");
      const cancel = button("Cancel", () => form.remove(), "plugin-button");
      actions.append(submit, cancel);
      form.append(actions);
    } else {
      const inputField = field("Plugin input", runId, { multiline: true, rows: 3, maxLength: 12000, placeholder: "Enter text for this plugin" });
      inputControl = inputField.control;
      initialFocus = inputControl;
      getRunInput = () => inputControl.value;
      form.append(inputField.label);
      const actions = node("div", "plugin-result-actions");
      const submit = node("button", "plugin-button plugin-button-primary", "Run plugin");
      submit.type = "submit";
      const cancel = button("Cancel", () => form.remove(), "plugin-button");
      actions.append(submit, cancel);
      form.append(actions);
    }
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      runPlugin(plugin, getRunInput());
    });
    card.append(form);
    initialFocus.focus();
  }

  async function runPlugin(plugin, input) {
    if (pending) return;
    if (chatBusy()) {
      status.textContent = "Wait for the current chat response to finish before using a plugin.";
      return;
    }
    setBusy(true, `Running ${plugin.name}…`);
    try {
      const payload = await api("run", { id: plugin.id, input });
      const result = typeof payload.draft === "string" ? payload.draft : payload.result;
      if (typeof result !== "string") throw new Error("The plugin returned no text result.");
      showResult(plugin, result);
    } catch (error) {
      status.textContent = error.message || `Could not run ${plugin.name}.`;
    } finally {
      setBusy(false);
    }
  }

  function showResult(plugin, result) {
    let panel = dialog.querySelector(".plugin-result");
    if (!panel) {
      panel = node("section", "plugin-result");
      panel.setAttribute("aria-labelledby", "plugin-result-title");
      const heading = node("h3", "plugins-section-title", "Plugin result");
      heading.id = "plugin-result-title";
      const output = node("pre", "plugin-result-output");
      output.setAttribute("aria-live", "polite");
      const actions = node("div", "plugin-result-actions");
      const use = button("Bring into conversation", () => {
        if (chatBusy()) {
          status.textContent = "Wait for the current chat response to finish before adding plugin text.";
          return;
        }
        if (typeof window.SatelligenceChat?.setDraft !== "function") {
          status.textContent = "The conversation composer is unavailable. Copy the result and paste it manually.";
          return;
        }
        window.SatelligenceChat.setDraft(result);
        closeDialog();
      }, "plugin-button plugin-button-primary");
      const copy = button("Copy", async () => {
        try {
          await navigator.clipboard.writeText(result);
          status.textContent = "Plugin result copied.";
        } catch {
          status.textContent = "Clipboard access is unavailable. Select the result text and copy it manually.";
        }
      }, "plugin-button");
      actions.append(use, copy);
      panel.append(heading, output, actions);
      dialog.querySelector(".plugins-body").append(panel);
    }
    panel.querySelector(".plugin-result-output").textContent = result;
    status.textContent = `${plugin.name} finished. Review the result before bringing it into the conversation.`;
  }

  async function createPlugin(event) {
    event.preventDefault();
    if (pending) return;
    const name = $("plugin-create-name").value.trim();
    const description = $("plugin-create-description").value.trim();
    const template = $("plugin-create-template").value.trim();
    createError.hidden = true;
    if (!name || !description || !template) {
      createError.textContent = "Complete all fields before creating the plugin.";
      createError.hidden = false;
      return;
    }
    if (!template.includes("{input}")) {
      createError.textContent = "Add {input} to the template so the plugin can use your text.";
      createError.hidden = false;
      $("plugin-create-template").focus();
      return;
    }
    setBusy(true, "Creating plugin…");
    try {
      await api("create", { name, description, template });
      createForm.reset();
      await loadPlugins();
      status.textContent = `${name} was created. Install it from the catalogue to use it.`;
      $("plugin-create-name").focus();
    } catch (error) {
      createError.textContent = error.message || "Could not create plugin.";
      createError.hidden = false;
      setBusy(false);
    }
  }

  function openDialog(event) {
    buildDialog();
    lastTrigger = event?.currentTarget || $("open-plugins") || document.activeElement;
    if (!dialog.open) dialog.showModal();
    loadPlugins();
    $("plugin-create-name").focus();
  }

  function closeDialog() {
    if (dialog?.open) dialog.close();
    if (window.location.hash === "#plugins") {
      history.replaceState(null, "", window.location.pathname + window.location.search);
    }
  }

  function init() {
    const trigger = $("open-plugins");
    if (trigger) trigger.addEventListener("click", openDialog);
    window.addEventListener("hashchange", () => {
      if (window.location.hash === "#plugins") openDialog({ currentTarget: trigger });
      else if (dialog?.open) closeDialog();
    });
    if (window.location.hash === "#plugins") openDialog({ currentTarget: trigger });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, { once: true });
  else init();
})();
