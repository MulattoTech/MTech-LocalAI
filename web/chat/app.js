(() => {
  "use strict";

  const HISTORY_KEY = "satelligence.chat.history.v1";
  const PREFS_KEY = "satelligence.chat.preferences.v1";
  const DEFAULT_PREFS = { provider: "local", maxTokens: 1024 };
  const MAX_HISTORY = 100;
  const $ = (id) => document.getElementById(id);
  const elements = {
    history: $("history"), historyCount: $("history-count"),
    newChat: $("new-chat"), title: $("conversation-title"),
    welcome: $("welcome"), messages: $("messages"), scroll: $("chat-scroll"),
    prompt: $("prompt"), composer: $("composer"), send: $("send-button"),
    stop: $("stop-button"), notice: $("notice"), hint: $("composer-hint"),
    providerPill: $("provider-pill"), providerDot: $("provider-dot"),
    providerLabel: $("provider-label"), underComposer: $("under-composer"),
    settings: $("settings-dialog"), openSettings: $("open-settings"),
    saveSettings: $("save-settings"), openaiOption: $("openai-option"),
    providerDetail: $("provider-detail"), maxTokens: $("max-tokens"),
    sidebar: $("sidebar"), scrim: $("sidebar-scrim"), menu: $("menu-button")
  };
  let conversations = readHistory();
  let activeId = conversations[0]?.id || null;
  let preferences = readPreferences();
  let status = null;
  let statusFailed = false;
  let request = null;
  let generatedRequest = false;
  let noticeTimer = null;
  let storageWarningShown = false;
  const openaiConsent = new Set();

  function readHistory() {
    try {
      const parsed = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
      if (!Array.isArray(parsed)) return [];
      return parsed.filter((item) =>
        item && typeof item.id === "string" && typeof item.title === "string" &&
        Array.isArray(item.messages)
      ).slice(0, MAX_HISTORY).map((item) => ({
        id: item.id,
        title: item.title.slice(0, 100),
        updated: Number.isFinite(item.updated) ? item.updated : Date.now(),
        messages: item.messages.filter((message) =>
          message && ["user", "assistant"].includes(message.role) &&
          typeof message.content === "string"
        ).map((message) => ({
          role: message.role, content: message.content,
          interrupted: Boolean(message.interrupted), generated: message.generated === true
        }))
      }));
    } catch {
      return [];
    }
  }

  function readPreferences() {
    try {
      const parsed = JSON.parse(localStorage.getItem(PREFS_KEY) || "{}");
      return {
        provider: parsed.provider === "openai" ? "openai" : "local",
        maxTokens: validTokenCount(parsed.maxTokens) || DEFAULT_PREFS.maxTokens
      };
    } catch {
      return { ...DEFAULT_PREFS };
    }
  }

  function validTokenCount(value) {
    const count = Number(value);
    return Number.isInteger(count) && count >= 64 && count <= 3072 ? count : null;
  }

  function save(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch {
      if (!storageWarningShown) {
        storageWarningShown = true;
        showNotice("Browser storage is unavailable or full. This session will work, but new history may not survive a refresh.");
      }
      return false;
    }
  }

  function saveHistory() {
    conversations.sort((a, b) => b.updated - a.updated);
    if (conversations.length > MAX_HISTORY) conversations.length = MAX_HISTORY;
    save(HISTORY_KEY, conversations);
  }

  function current() {
    return conversations.find((conversation) => conversation.id === activeId) || null;
  }

  function getState() {
    return { provider: preferences.provider, busy: Boolean(request),
      ready: preferences.provider === "local" && Boolean(status?.local_ready), conversation: current() };
  }

  function setDraft(text) {
    if (typeof text !== "string" || (request && !generatedRequest)) return false;
    elements.prompt.value = text;
    resizePrompt();
    elements.prompt.focus();
    return true;
  }

  function openArchived(thread) {
    if (request || !thread || typeof thread.id !== "string" || !Array.isArray(thread.messages)) return false;
    const prior = conversations.find((chat) => chat.id === thread.id);
    const incoming = thread.messages.map(({role, content, generated}) => ({
      role, content, generated: generated === true, interrupted: false
    }));
    if (prior && prior.messages.length && !prior.messages.every((msg, index) =>
      msg.role === incoming[index]?.role && msg.content === incoming[index]?.content)) {
      // A different device or a paused archive can leave a unique local draft.
      prior.id = makeId();
      prior.title = prior.title.slice(0, 80) + " (browser copy)";
    }
    conversations = conversations.filter((chat) => chat.id !== thread.id);
    conversations.unshift({ id: thread.id, title: String(thread.title || "Archived conversation"),
      updated: Date.now(), messages: incoming });
    activeId = thread.id;
    saveHistory();
    render();
    closeSidebar();
    return true;
  }

  function makeId() {
    if (globalThis.crypto?.randomUUID) return crypto.randomUUID();
    return String(Date.now()) + "-" + Math.random().toString(36).slice(2);
  }

  function createConversation() {
    const conversation = { id: makeId(), title: "New conversation", updated: Date.now(), messages: [] };
    conversations.unshift(conversation);
    activeId = conversation.id;
    saveHistory();
    render();
    elements.prompt.focus();
    return conversation;
  }

  function selectConversation(id) {
    if (!conversations.some((conversation) => conversation.id === id)) return;
    if (request) cancelResponse();
    activeId = id;
    render();
    closeSidebar();
  }

  function deleteConversation(id) {
    const conversation = conversations.find((item) => item.id === id);
    if (!conversation || !window.confirm("Delete this conversation from this browser?")) return;
    if (request && activeId === id) cancelResponse();
    conversations = conversations.filter((item) => item.id !== id);
    if (activeId === id) activeId = conversations[0]?.id || null;
    saveHistory();
    render();
  }

  function formatDate(timestamp) {
    try {
      return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(timestamp);
    } catch {
      return "";
    }
  }

  function renderHistory() {
    elements.history.replaceChildren();
    elements.historyCount.textContent = String(conversations.length);
    if (!conversations.length) {
      const empty = document.createElement("p");
      empty.className = "history-empty";
      empty.textContent = "Your conversations will appear here.";
      elements.history.append(empty);
      return;
    }
    for (const conversation of conversations) {
      const row = document.createElement("div");
      row.className = "history-item" + (conversation.id === activeId ? " active" : "");
      const select = document.createElement("button");
      select.type = "button";
      select.className = "history-select";
      if (conversation.id === activeId) select.setAttribute("aria-current", "page");
      const title = document.createElement("span");
      title.className = "history-title";
      title.textContent = conversation.title;
      const date = document.createElement("span");
      date.className = "history-date";
      date.textContent = formatDate(conversation.updated);
      select.append(title, date);
      select.addEventListener("click", () => selectConversation(conversation.id));
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "history-delete";
      remove.setAttribute("aria-label", "Delete " + conversation.title);
      remove.textContent = "×";
      remove.addEventListener("click", () => deleteConversation(conversation.id));
      row.append(select, remove);
      elements.history.append(row);
    }
  }

  function messageNode(message) {
    const article = document.createElement("article");
    article.className = "message " + message.role;
    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = message.role === "user" ? "You" : "S";
    const body = document.createElement("div");
    body.className = "message-body";
    const label = document.createElement("div");
    label.className = message.generated ? "message-label message-generated" : "message-label";
    label.textContent = message.role === "user"
      ? (message.generated ? "Ralph Loop · prompt" : "You")
      : (message.generated ? "Satelligence · Ralph Loop" : "Satelligence");
    const content = document.createElement("div");
    content.className = "message-text";
    content.textContent = message.content;
    body.append(label, content);
    if (message.pending && !message.content) {
      const typing = document.createElement("span");
      typing.className = "typing";
      typing.setAttribute("aria-label", "Generating response");
      for (let i = 0; i < 3; i += 1) typing.append(document.createElement("i"));
      body.append(typing);
    }
    if (message.interrupted && !message.pending) {
      const note = document.createElement("small");
      note.className = "message-note";
      note.textContent = message.role === "user"
        ? "This turn has no completed response. It will not be sent as context."
        : "Response stopped or interrupted. It will not be sent as context.";
      body.append(note);
    }
    article.append(avatar, body);
    return { article, content, body };
  }

  function renderMessages() {
    elements.messages.replaceChildren();
    const conversation = current();
    elements.title.textContent = conversation?.title || "New conversation";
    const messages = conversation?.messages || [];
    elements.welcome.hidden = messages.length > 0;
    for (const message of messages) elements.messages.append(messageNode(message).article);
    if (messages.length) scrollToEnd();
    else elements.scroll.scrollTop = 0;
  }

  function render() {
    renderHistory();
    renderMessages();
    updateControls();
  }

  function scrollToEnd() {
    elements.scroll.scrollTop = elements.scroll.scrollHeight;
  }

  function showNotice(message, kind = "error") {
    clearTimeout(noticeTimer);
    elements.notice.textContent = message;
    elements.notice.className = kind === "info" ? "notice info" : "notice";
    elements.notice.hidden = false;
    if (kind === "info") noticeTimer = setTimeout(() => { elements.notice.hidden = true; }, 5000);
  }

  function clearNotice() {
    clearTimeout(noticeTimer);
    elements.notice.hidden = true;
    elements.notice.textContent = "";
  }

  function updateProviderUI() {
    const byok = preferences.provider === "openai";
    elements.providerPill.classList.toggle("byok", byok);
    const ready = byok ? status?.byok_available : status?.local_ready;
    elements.providerPill.classList.toggle("unavailable", !ready);
    elements.providerLabel.textContent = !status
      ? "Server offline"
      : byok ? "OpenAI · BYOK" : ready ? "Local model" : "Local unavailable";
    elements.underComposer.textContent = byok
      ? "OpenAI requests may incur charges. Your key stays on this server."
      : window.SatelligenceLibrary?.options().archive
        ? "Completed local chats are archived on your host."
        : "Host archiving is off for this browser.";
    const selected = elements.settings.querySelector('input[name="provider"]:checked')?.value || preferences.provider;
    elements.providerDetail.textContent = selected === "local"
      ? status?.local_ready
        ? "Ready: " + (status.local_model || "local model")
        : "The local model is not ready. Check the server before sending."
      : status?.byok_available
        ? "Configured model: " + (status.byok_model || "OpenAI model")
        : "OpenAI is unavailable. Set the server environment variables and restart the server to enable it.";
  }

  function updateControls() {
    const available = preferences.provider === "openai" ? Boolean(status?.byok_available) : Boolean(status?.local_ready);
    elements.send.disabled = Boolean(request) || !available || !elements.prompt.value.trim();
    elements.stop.hidden = !request;
    elements.send.hidden = Boolean(request);
    elements.prompt.disabled = Boolean(request) && !generatedRequest;
    if (!status) {
      elements.hint.textContent = statusFailed ? "Server unavailable" : "Checking server…";
    } else if (!available) {
      elements.hint.textContent = preferences.provider === "openai"
        ? "OpenAI is not configured on this server"
        : "Local model is not ready";
    } else {
      elements.hint.textContent = "Enter to send · Shift+Enter for a new line";
    }
    updateProviderUI();
    document.dispatchEvent(new CustomEvent("satelligence:state"));
  }

  async function refreshStatus() {
    try {
      const response = await fetch("/api/status", { headers: { "X-Satelligence-Client": "web" }, cache: "no-store" });
      if (!response.ok) throw new Error("Server returned " + response.status);
      const result = await response.json();
      if (!result || typeof result !== "object") throw new Error("Invalid server status");
      status = {
        local_model: typeof result.local_model === "string" ? result.local_model : "",
        local_ready: result.local_ready === true,
        byok_available: result.byok_available === true,
        byok_model: typeof result.byok_model === "string" ? result.byok_model : ""
      };
      statusFailed = false;
      if (preferences.provider === "openai" && !status.byok_available) {
        preferences.provider = "local";
        save(PREFS_KEY, preferences);
        showNotice("OpenAI is not configured on this server. Switched to the local model.", "info");
      }
      elements.openaiOption.disabled = !status.byok_available;
      updateControls();
    } catch {
      status = null;
      statusFailed = true;
      elements.openaiOption.disabled = true;
      showNotice("Cannot reach the Satelligence server. Start it and reload this page.");
      updateControls();
    }
  }

  function titleFrom(text) {
    const first = text.trim().split(/\s+/).slice(0, 7).join(" ");
    return first.length > 55 ? first.slice(0, 52) + "…" : first;
  }

  function contextMessages(messages) {
    const completed = [];
    let pendingUser = null;
    for (const message of messages) {
      if (message.interrupted) {
        pendingUser = null;
      } else if (message.role === "user") {
        pendingUser = { role: "user", content: message.content };
      } else if (message.role === "assistant" && pendingUser) {
        completed.push(pendingUser, { role: "assistant", content: message.content });
        pendingUser = null;
      }
    }
    if (pendingUser) completed.push(pendingUser);
    // Keep the original goal where it fits, and the newest complete pairs.
    // The archive still holds full turns when the model's input window fills.
    const tail = completed.slice(-1);
    const size = (items) => new TextEncoder().encode(JSON.stringify(items)).length;
    for (let i = completed.length - 3; i >= 0 && tail.length + 2 <= 61; i -= 2) {
      const pair = completed.slice(i, i + 2);
      if (size([...pair, ...tail]) > 28672) break;
      tail.unshift(...pair);
    }
    if (tail.length < completed.length && completed.length >= 3 &&
        size([...completed.slice(0, 2), ...tail]) <= 28672) {
      tail.unshift(...completed.slice(0, 2));
    }
    return tail;
  }

  function parseEvent(line, onDelta) {
    let event;
    try { event = JSON.parse(line); }
    catch { throw new Error("The server sent an invalid response."); }
    if (!event || typeof event.type !== "string") throw new Error("The server sent an invalid response.");
    if (event.type === "delta") {
      if (typeof event.text !== "string") throw new Error("The server sent an invalid response.");
      onDelta(event.text);
      return false;
    }
    if (event.type === "done") return true;
    if (event.type === "error") throw new Error(typeof event.message === "string" ? event.message : "The response failed.");
    throw new Error("The server sent an unknown response event.");
  }

  async function consumeStream(response, onDelta) {
    if (!response.body) throw new Error("Streaming is unavailable in this browser.");
    const sse = response.headers.get("Content-Type")?.split(";")[0].trim().toLowerCase() === "text/event-stream";
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let done = false;
    let dataLines = [];
    function handleLine(line) {
      if (!sse) {
        if (line.trim()) done = parseEvent(line.trim(), onDelta);
        return;
      }
      if (!line) {
        if (dataLines.length) done = parseEvent(dataLines.join("\n"), onDelta);
        dataLines = [];
        return;
      }
      if (line.startsWith(":")) return; // SSE keepalive comment.
      const colon = line.indexOf(":");
      const field = colon < 0 ? line : line.slice(0, colon);
      if (field !== "data") return;
      let value = colon < 0 ? "" : line.slice(colon + 1);
      if (value.startsWith(" ")) value = value.slice(1);
      dataLines.push(value);
    }
    function drain(final = false) {
      while (!done) {
        const index = buffer.search(/[\r\n]/);
        if (index < 0) {
          if (final && buffer) {
            handleLine(buffer);
            buffer = "";
          }
          break;
        }
        if (!final && buffer[index] === "\r" && index === buffer.length - 1) break;
        const line = buffer.slice(0, index);
        const width = buffer[index] === "\r" && buffer[index + 1] === "\n" ? 2 : 1;
        buffer = buffer.slice(index + width);
        handleLine(line);
      }
    }
    try {
      while (true) {
        const part = await reader.read();
        if (part.done) break;
        buffer += decoder.decode(part.value, { stream: true });
        drain();
        if (done) return;
      }
      buffer += decoder.decode();
      drain(true);
      if (sse && !done && dataLines.length) done = parseEvent(dataLines.join("\n"), onDelta);
      if (!done) throw new Error("The response ended before completion.");
    } finally {
      reader.releaseLock();
    }
  }

  function cancelResponse() {
    if (request) request.abort();
  }

  async function sendMessage(generatedText, expectedId) {
    const generated = typeof generatedText === "string";
    const text = (generated ? generatedText : elements.prompt.value).trim();
    if (!text || request) return false;
    const provider = preferences.provider;
    if (generated && (provider !== "local" || current()?.id !== expectedId || elements.prompt.value.trim())) return false;
    if (!status || (provider === "local" && !status.local_ready) || (provider === "openai" && !status.byok_available)) {
      showNotice("The selected model is unavailable. Check Settings or restart the server.");
      return;
    }
    let conversation = current();
    if (!conversation) conversation = createConversation();
    if (provider === "openai" && conversation.messages.length > 0 && !openaiConsent.has(conversation.id)) {
      const approved = window.confirm(
        "Send this conversation's completed messages to OpenAI with your next message? " +
        "OpenAI requests may incur charges on your account. Select Cancel to keep this conversation on this device."
      );
      if (!approved) return;
      openaiConsent.add(conversation.id);
    }
    const user = { role: "user", content: text, generated, interrupted: true, pending: true };
    conversation.messages.push(user);
    if (conversation.messages.length === 1) conversation.title = titleFrom(text);
    conversation.updated = Date.now();
    user.interrupted = false;
    const payloadMessages = contextMessages(conversation.messages);
    user.interrupted = true;
    if (!generated) elements.prompt.value = "";
    resizePrompt();
    clearNotice();
    const assistant = { role: "assistant", content: "", generated, interrupted: true, pending: true };
    conversation.messages.push(assistant);
    saveHistory();
    render();
    const view = elements.messages.lastElementChild?.querySelector(".message-text");
    const typing = elements.messages.lastElementChild?.querySelector(".typing");
    const controller = new AbortController();
    request = controller;
    generatedRequest = generated;
    updateControls();
    try {
      const body = { messages: payloadMessages, provider, max_tokens: preferences.maxTokens };
      if (provider === "local" && window.SatelligenceLibrary) {
        const { archive, recall } = window.SatelligenceLibrary.options();
        body.workspace = { thread_id: conversation.id, turn_id: makeId(), archive, recall, generated };
      }
      if (provider === "openai" && status.byok_model) body.model = status.byok_model;
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Accept": "text/event-stream", "X-Satelligence-Client": "web" },
        body: JSON.stringify(body),
        signal: controller.signal
      });
      if (!response.ok) {
        let message = "Chat request failed (" + response.status + ").";
        try {
          const error = await response.json();
          if (typeof error.message === "string") message = error.message;
          else if (typeof error.error === "string") message = error.error;
        } catch { /* Keep the status message. */ }
        throw new Error(message);
      }
      await consumeStream(response, (delta) => {
        assistant.content += delta;
        assistant.pending = false;
        if (typing) typing.remove();
        if (view) view.textContent = assistant.content;
        scrollToEnd();
      });
      assistant.pending = false;
      if (!assistant.content.trim()) {
        conversation.messages.pop();
        showNotice("The model returned an empty response. Try again.");
      } else {
        user.interrupted = false;
        assistant.interrupted = false;
      }
    } catch (error) {
      assistant.pending = false;
      if (!assistant.content) conversation.messages.pop();
      if (error.name === "AbortError") {
        showNotice("Response stopped. You can send another message.", "info");
      } else {
        showNotice(error.message || "The response failed. Try again.");
      }
    } finally {
      user.pending = false;
      if (request === controller) {
        request = null;
        generatedRequest = false;
      }
      conversation.updated = Date.now();
      saveHistory();
      render();
      elements.prompt.focus();
    }
    return !user.interrupted && !assistant.interrupted;
  }

  function resizePrompt() {
    elements.prompt.style.height = "auto";
    elements.prompt.style.height = Math.min(elements.prompt.scrollHeight, 180) + "px";
    updateControls();
  }

  function openSettings() {
    const provider = preferences.provider === "openai" && status?.byok_available ? "openai" : "local";
    elements.settings.querySelector('input[name="provider"][value="' + provider + '"]').checked = true;
    elements.maxTokens.value = String(preferences.maxTokens);
    updateProviderUI();
    elements.settings.showModal();
    closeSidebar();
  }

  function saveSettings() {
    const selected = elements.settings.querySelector('input[name="provider"]:checked')?.value;
    const count = validTokenCount(elements.maxTokens.value);
    if (!count) {
      elements.maxTokens.setCustomValidity("Choose a whole number from 64 to 3072.");
      elements.maxTokens.reportValidity();
      return;
    }
    elements.maxTokens.setCustomValidity("");
    if (selected === "openai" && !status?.byok_available) {
      showNotice("OpenAI is not configured on this server.");
      return;
    }
    preferences = { provider: selected === "openai" ? "openai" : "local", maxTokens: count };
    if (preferences.provider === "local") openaiConsent.clear();
    save(PREFS_KEY, preferences);
    elements.settings.close();
    updateControls();
    showNotice(preferences.provider === "openai"
      ? "OpenAI is selected. Requests may incur charges on your OpenAI account."
      : "Local model selected.", "info");
  }

  function openSidebar() {
    elements.sidebar.classList.add("open");
    elements.scrim.hidden = false;
    elements.menu.setAttribute("aria-expanded", "true");
  }
  function closeSidebar() {
    elements.sidebar.classList.remove("open");
    elements.scrim.hidden = true;
    elements.menu.setAttribute("aria-expanded", "false");
  }

  elements.newChat.addEventListener("click", () => {
    if (request) cancelResponse();
    createConversation();
    closeSidebar();
  });
  elements.prompt.addEventListener("input", resizePrompt);
  elements.prompt.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      sendMessage();
    }
  });
  elements.composer.addEventListener("submit", (event) => { event.preventDefault(); sendMessage(); });
  elements.stop.addEventListener("click", cancelResponse);
  elements.openSettings.addEventListener("click", openSettings);
  elements.providerPill.addEventListener("click", openSettings);
  elements.saveSettings.addEventListener("click", saveSettings);
  elements.settings.querySelectorAll('input[name="provider"]').forEach((input) =>
    input.addEventListener("change", updateProviderUI));
  elements.maxTokens.addEventListener("input", () => elements.maxTokens.setCustomValidity(""));
  elements.menu.addEventListener("click", () => {
    if (elements.sidebar.classList.contains("open")) closeSidebar();
    else openSidebar();
  });
  elements.scrim.addEventListener("click", closeSidebar);
  document.addEventListener("satelligence:library", updateControls);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && elements.sidebar.classList.contains("open")) closeSidebar();
  });
  document.querySelectorAll(".starter").forEach((button) => button.addEventListener("click", () => {
    elements.prompt.value = button.dataset.prompt || "";
    resizePrompt();
    elements.prompt.focus();
  }));

  window.SatelligenceChat = { getState, setDraft, openArchived, cancel: cancelResponse,
    sendGenerated: (text, id) => sendMessage(text, id), notify: (text) => showNotice(text, "info") };
  render();
  refreshStatus();
})();
