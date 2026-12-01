(() => {
  "use strict";
  const KEY = "satelligence.library.preferences.v1";
  let preferences = { archive: true, recall: true };
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || "{}");
    if (typeof saved.archive === "boolean") preferences.archive = saved.archive;
    if (typeof saved.recall === "boolean") preferences.recall = saved.recall;
  } catch { /* Defaults remain available for this session. */ }
  window.SatelligenceLibrary = { options: () => ({ ...preferences }) };

  const dialog = document.createElement("dialog");
  dialog.className = "library-dialog";
  dialog.setAttribute("aria-labelledby", "library-title");
  dialog.innerHTML = `<div class="library-head"><h2 id="library-title">Memory &amp; archive</h2><button type="button" class="library-close" aria-label="Close memory and archive">×</button></div>
    <div class="library-body"><p class="library-intro">Choose what to save and revisit conversations stored on this host.</p>
    <fieldset class="library-preferences"><legend>For new local conversations</legend>
      <label><input type="checkbox" name="archive"><span><strong>Archive conversations</strong><small>Save local conversations to this host.</small></span></label>
      <label><input type="checkbox" name="recall"><span><strong>Use memory and archive for recall</strong><small>Include relevant saved memories and human messages from archived conversations in local chats.</small></span></label>
      <p>Both are on by default in this browser. These choices do not import older browser history or remove anything already saved.</p></fieldset>
    <p class="library-status" role="status" aria-live="polite"></p>
    <section aria-labelledby="library-threads-title"><h3 id="library-threads-title">Archived conversations</h3>
      <form class="library-search"><label for="library-query">Search archive</label><div><input id="library-query" type="search" placeholder="Search conversations"><button type="submit">Search</button></div></form>
      <div class="library-threads" aria-live="polite"></div></section>
    <section aria-labelledby="library-memories-title"><h3 id="library-memories-title">Saved memory</h3><p class="library-help">Add details you want available to future local conversations. Removing a saved memory does not remove the original human messages in archived conversations; delete those conversations separately to remove those sources.</p>
      <form class="library-add"><label for="library-memory">New memory</label><div><input id="library-memory" type="text" required placeholder="Something to remember"><button type="submit">Add memory</button></div></form>
      <div class="library-memories" aria-live="polite"></div></section></div>`;
  document.body.append(dialog);
  const find = (selector) => dialog.querySelector(selector);
  const status = find(".library-status");
  const threads = find(".library-threads");
  const memories = find(".library-memories");
  const archiveOption = find('[name="archive"]');
  const recallOption = find('[name="recall"]');
  let threadRequest = 0;
  let memoryRequest = 0;
  let operation = false;
  let returnFocus = null;

  async function api(body) {
    const response = await fetch("/api/library", {
      method: "POST", headers: { "Content-Type": "application/json", "X-Satelligence-Client": "web" },
      body: JSON.stringify(body)
    });
    let result;
    try { result = await response.json(); } catch { throw new Error("The server returned an invalid response."); }
    if (!response.ok || result?.ok === false) throw new Error(typeof result?.error === "string" ? result.error : "The request failed.");
    return result;
  }
  function report(message) { status.textContent = message; }
  function setOperation(value) {
    operation = value;
    dialog.querySelectorAll("button, input").forEach((item) => { item.disabled = value; });
  }
  function element(tag, text, className) {
    const item = document.createElement(tag);
    item.textContent = text;
    if (className) item.className = className;
    return item;
  }
  function empty(target, message) { target.replaceChildren(element("p", message, "library-empty")); }
  function rowButton(text, label, handler) {
    const button = element("button", text);
    button.type = "button";
    button.setAttribute("aria-label", label);
    button.addEventListener("click", handler);
    return button;
  }
  async function loadThreads() {
    const request = ++threadRequest;
    empty(threads, "Loading conversations…");
    try {
      const result = await api({ action: "threads", query: find("#library-query").value.trim() });
      if (request !== threadRequest || !dialog.open) return;
      if (!Array.isArray(result.threads)) throw new Error("Invalid archive response.");
      threads.replaceChildren();
      const valid = result.threads.filter((item) => item && typeof item.id === "string" && typeof item.title === "string");
      if (!valid.length) return empty(threads, "No archived conversations found.");
      for (const item of valid) {
        const row = element("div", "", "library-row");
        const details = element("div", "", "library-row-details");
        details.append(element("strong", item.title || "Untitled conversation"));
        if (item.updated != null) {
          const date = new Date(item.updated * 1000);
          if (!Number.isNaN(date.getTime())) details.append(element("small", `Updated ${date.toLocaleString()}`));
        }
        const actions = element("div", "", "library-row-actions");
        actions.append(rowButton("Open", `Open ${item.title}`, () => openThread(item.id)));
        actions.append(rowButton("Delete", `Delete ${item.title}`, () => deleteThread(item)));
        row.append(details, actions); threads.append(row);
      }
    } catch (error) { if (request === threadRequest && dialog.open) empty(threads, `Could not load archive: ${error.message}`); }
  }
  async function loadMemories() {
    const request = ++memoryRequest;
    empty(memories, "Loading memories…");
    try {
      const result = await api({ action: "memories" });
      if (request !== memoryRequest || !dialog.open) return;
      if (!Array.isArray(result.memories)) throw new Error("Invalid memory response.");
      memories.replaceChildren();
      const valid = result.memories.filter((item) => item && typeof item.id === "string" && typeof item.text === "string");
      if (!valid.length) return empty(memories, "No saved memories yet.");
      for (const item of valid) {
        const row = element("div", "", "library-row");
        row.append(element("span", item.text, "library-memory-text"));
        row.append(rowButton("Remove", `Remove memory: ${item.text}`, () => removeMemory(item.id)));
        memories.append(row);
      }
    } catch (error) { if (request === memoryRequest && dialog.open) empty(memories, `Could not load memories: ${error.message}`); }
  }
  async function openThread(id) {
    if (operation) return;
    if (window.SatelligenceChat?.getState()?.busy) { report("Wait for the current response to finish before opening a conversation."); return; }
    setOperation(true); report("Opening conversation…");
    try {
      let result = await api({ action: "thread", id });
      if (!dialog.open) return;
      const thread = result.thread;
      if (!thread || thread.id !== id || typeof thread.title !== "string" || !Array.isArray(thread.messages)) throw new Error("Invalid conversation response.");
      const pages = [thread.messages];
      const seen = new Set();
      let before = thread.before;
      while (before !== null) {
        if (!Number.isSafeInteger(before) || before <= 0 || seen.has(before)) throw new Error("Invalid archive page cursor; conversation was not opened.");
        seen.add(before);
        report(`Loading earlier messages (${pages.length} pages loaded)…`);
        result = await api({ action: "thread", id, before });
        if (!dialog.open) return;
        const page = result.thread;
        if (!page || page.id !== id || !Array.isArray(page.messages) || (page.before !== null && (!Number.isSafeInteger(page.before) || page.before <= 0 || page.before >= before))) throw new Error("Invalid archive page; conversation was not opened.");
        pages.push(page.messages);
        before = page.before;
      }
      if (window.SatelligenceChat?.getState()?.busy) throw new Error("Wait for the current response to finish before opening a conversation.");
      if (!window.SatelligenceChat?.openArchived) throw new Error("Chat is not ready yet.");
      window.SatelligenceChat.openArchived({ id: thread.id, title: thread.title, messages: pages.reverse().flat() });
      dialog.close();
    } catch (error) { if (dialog.open) report(`Could not open conversation: ${error.message}`); }
    finally { setOperation(false); }
  }
  async function deleteThread(item) {
    if (operation || !window.confirm(`Delete the archived conversation “${item.title}”? This cannot be undone.`)) return;
    setOperation(true); report("Deleting conversation…");
    try { const result = await api({ action: "delete_thread", id: item.id }); if (result.ok !== true) throw new Error("The server did not confirm deletion."); report("Conversation deleted."); await loadThreads(); }
    catch (error) { report(`Could not delete conversation: ${error.message}`); }
    finally { setOperation(false); }
  }
  async function removeMemory(id) {
    if (operation) return;
    setOperation(true); report("Removing memory…");
    try { const result = await api({ action: "forget_memory", id }); if (result.ok !== true) throw new Error("The server did not confirm removal."); report("Memory removed."); await loadMemories(); }
    catch (error) { report(`Could not remove memory: ${error.message}`); }
    finally { setOperation(false); }
  }
  function savePreferences() {
    preferences = { archive: archiveOption.checked, recall: recallOption.checked };
    document.dispatchEvent(new CustomEvent("satelligence:library"));
    try { localStorage.setItem(KEY, JSON.stringify(preferences)); report("Preferences saved in this browser."); }
    catch { report("Preferences apply for this session, but could not be saved in this browser."); }
  }
  archiveOption.addEventListener("change", savePreferences);
  recallOption.addEventListener("change", savePreferences);
  find(".library-close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => { if (operation) event.preventDefault(); });
  dialog.addEventListener("close", () => { threadRequest++; memoryRequest++; if (returnFocus?.isConnected) returnFocus.focus(); });
  find(".library-search").addEventListener("submit", (event) => { event.preventDefault(); report(""); loadThreads(); });
  find(".library-add").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = find("#library-memory"); const text = input.value.trim();
    if (!text || operation) return;
    setOperation(true); report("Saving memory…");
    try { const result = await api({ action: "remember", text }); if (result.ok !== true) throw new Error("The server did not confirm saving."); input.value = ""; report("Memory saved."); await loadMemories(); }
    catch (error) { report(`Could not save memory: ${error.message}`); }
    finally { setOperation(false); }
  });
  document.getElementById("open-library")?.addEventListener("click", (event) => {
    if (dialog.open) return;
    returnFocus = event.currentTarget;
    archiveOption.checked = preferences.archive; recallOption.checked = preferences.recall;
    report(""); dialog.showModal(); loadThreads(); loadMemories();
  });
})();
