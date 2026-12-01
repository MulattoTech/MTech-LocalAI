(() => {
  "use strict";

  const mount = document.getElementById("iteration-tools");
  const composer = document.getElementById("prompt");
  const chat = window.SatelligenceChat;
  if (!mount || !composer || !chat) return;

  const maximumTurns = 12;
  const contextBytes = 20000;
  const contentBytes = 4096;
  const encoder = new TextEncoder();

  mount.innerHTML = `
    <section class="iteration-tools" aria-label="Local chat follow-ups">
      <div class="iteration-actions">
        <button id="iteration-suggest" class="iteration-button" type="button">Suggest next messages</button>
        <div class="iteration-loop" role="group" aria-label="Ralph Loop">
          <label for="iteration-limit">Turn limit</label>
          <input id="iteration-limit" type="number" inputmode="numeric" min="1" max="${maximumTurns}" step="1" value="3">
          <button id="iteration-start" class="iteration-button" type="button" aria-describedby="iteration-help">Start Ralph Loop</button>
          <button id="iteration-stop" class="iteration-button iteration-stop" type="button" hidden>Stop Ralph Loop</button>
        </div>
      </div>
      <p class="iteration-help" id="iteration-help">Ralph Loop sends follow-ups automatically with the local model.</p>
      <p class="iteration-status" id="iteration-status" role="status"></p>
      <ul class="iteration-suggestions" id="iteration-suggestions" aria-label="Suggested next messages" hidden></ul>
    </section>`;

  const suggest = document.getElementById("iteration-suggest");
  const limit = document.getElementById("iteration-limit");
  const start = document.getElementById("iteration-start");
  const stop = document.getElementById("iteration-stop");
  const status = document.getElementById("iteration-status");
  const suggestions = document.getElementById("iteration-suggestions");
  let active = null;
  let suggestionContext = null;
  let previousProvider;
  let previousThread;

  function isLocalReady(state) {
    return state.provider === "local" && state.ready;
  }

  function isComplete(message, role) {
    return message?.role === role && !message.interrupted && Boolean(message.content.trim());
  }

  function hasCompletedTurn(messages) {
    for (let i = messages.length - 1; i > 0; i--) {
      if (isComplete(messages[i], "assistant") && isComplete(messages[i - 1], "user")) return true;
    }
    return false;
  }

  function transcriptContext(state) {
    const messages = state.conversation.messages;
    const last = messages.at(-1);
    return {
      id: state.conversation.id, length: messages.length,
      role: last?.role, content: last?.content, interrupted: Boolean(last?.interrupted)
    };
  }

  function sameContext(state, expected) {
    if (state.conversation?.id !== expected.id) return false;
    const actual = transcriptContext(state);
    return actual.length === expected.length && actual.role === expected.role
      && actual.content === expected.content && actual.interrupted === expected.interrupted;
  }

  function encodedSize(value) {
    return encoder.encode(JSON.stringify(value)).length;
  }

  function boundedMessage({ role, content }) {
    if (encodedSize(content) <= contentBytes) return { role, content };
    const characters = Array.from(content);
    let lower = 0;
    let upper = characters.length;
    while (lower < upper) {
      const middle = Math.ceil((lower + upper) / 2);
      const sample = characters.slice(0, middle).join("") + "…";
      if (encodedSize(sample) <= contentBytes) lower = middle;
      else upper = middle - 1;
    }
    return { role, content: characters.slice(0, lower).join("") + "…" };
  }

  function guidanceMessages(messages, mode) {
    const pairs = [];
    for (let i = 1; i < messages.length; i++) {
      const user = messages[i - 1];
      const assistant = messages[i];
      if (isComplete(user, "user") && isComplete(assistant, "assistant")) pairs.push([user, assistant]);
    }
    if (!pairs.length) return [];
    // Keep the owner's goal in view even when the recent turns fill the context budget.
    const goalIndex = Math.max(0, pairs.findIndex(([user]) => !user.generated));
    const goal = pairs[goalIndex].map(boundedMessage);
    const recent = [];
    let used = encodedSize({ mode, messages: goal });
    for (let i = pairs.length - 1; i > goalIndex && recent.length < 62; i--) {
      const pair = pairs[i].map(boundedMessage);
      const added = encodedSize(pair);
      if (used + added > contextBytes) break;
      recent.unshift(...pair);
      used += added;
    }
    return [...goal, ...recent];
  }

  function chosenLimit() {
    const count = Number(limit.value);
    return Number.isInteger(count) && count >= 1 && count <= maximumTurns ? count : 0;
  }

  function report(text) {
    if (status.textContent !== text) status.textContent = text;
  }

  function clearSuggestions() {
    suggestionContext = null;
    suggestions.hidden = true;
    suggestions.replaceChildren();
  }

  function render(state = chat.getState()) {
    const eligible = isLocalReady(state) && hasCompletedTurn(state.conversation?.messages || []);
    const running = active?.mode === "loop" && !active.stopped;
    const available = eligible && !active && !state.busy && !composer.value;
    mount.hidden = !eligible;
    suggest.disabled = !available;
    limit.disabled = Boolean(active) || state.busy;
    start.hidden = running;
    start.disabled = !available || !chosenLimit();
    stop.hidden = !running;
    for (const button of suggestions.querySelectorAll("button")) button.disabled = !available;
  }

  function interrupt(message, cancelReply = true) {
    if (!active || active.stopped) return;
    active.stopped = true;
    report(message);
    active.controller.abort();
    if (active.sending && cancelReply) chat.cancel();
    render();
  }

  function onStateChange() {
    const state = chat.getState();
    const thread = state.conversation?.id;
    if (!active && (state.provider !== previousProvider || thread !== previousThread)) report("");
    previousProvider = state.provider;
    previousThread = thread;
    if (suggestionContext && (!isLocalReady(state) || !sameContext(state, suggestionContext))) {
      clearSuggestions();
      report("");
    }
    if (active && !active.stopped) {
      const currentThread = thread === active.context.id;
      const changedBeforeSend = !active.sending && (state.busy || !sameContext(state, active.context));
      if (!isLocalReady(state) || !currentThread || changedBeforeSend) {
        interrupt(active.mode === "loop"
          ? "Ralph Loop stopped because the local chat or conversation changed."
          : "Suggestions cleared because the local chat or conversation changed.");
        return;
      }
      if (composer.value) {
        onDraftInput();
        return;
      }
    }
    render(state);
  }

  async function requestPrompts(operation, messages) {
    const response = await fetch("/api/assist", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Satelligence-Client": "web" },
      body: JSON.stringify({ mode: operation.mode, messages }),
      redirect: "error",
      signal: operation.controller.signal
    });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const { prompts } = await response.json();
    const maximum = operation.mode === "loop" ? 1 : 3;
    const maxLength = composer.maxLength > 0 ? composer.maxLength : 20000;
    if (!Array.isArray(prompts) || prompts.length > maximum
        || prompts.some((prompt) => typeof prompt !== "string" || !prompt.trim() || prompt.length > maxLength)) {
      throw new Error("invalid model response");
    }
    return prompts.map((prompt) => prompt.trim());
  }

  function showSuggestions(prompts, context) {
    suggestionContext = context;
    for (const prompt of prompts) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "iteration-button iteration-suggestion";
      button.textContent = prompt;
      button.addEventListener("click", () => {
        const state = chat.getState();
        if (active || state.busy || !isLocalReady(state) || !sameContext(state, context) || composer.value) return;
        chat.setDraft(prompt);
        clearSuggestions();
        report("Suggestion added to your draft.");
        render();
      });
      item.append(button);
      suggestions.append(item);
    }
    suggestions.hidden = !prompts.length;
    report(prompts.length ? "Choose a suggestion to add it to your draft." : "The local model returned no suggestions.");
  }

  function comparable(text) {
    return text.normalize("NFKC").toLowerCase().trim().replace(/[.!?。！？]+$/u, "")
      .replace(/\s+/g, " ").trim();
  }

  async function runLoop(operation, turns) {
    for (let turn = 1; turn <= turns; turn++) {
      const state = chat.getState();
      const before = state.conversation.messages;
      const plannedIndex = before.length;
      const seenPrompts = new Set();
      const seenReplies = new Set();
      for (const message of before) {
        if (isComplete(message, "user")) seenPrompts.add(comparable(message.content));
        if (isComplete(message, "assistant")) seenReplies.add(comparable(message.content));
      }
      report("Ralph Loop · Choosing turn " + turn + " of " + turns + "…");
      const [prompt] = await requestPrompts(operation, guidanceMessages(before, "loop"));
      if (operation.stopped) return;
      onStateChange();
      if (operation.stopped) return;
      if (!prompt) {
        report("Ralph Loop complete. The local model proposed no further turn.");
        return;
      }
      const promptKey = comparable(prompt);
      if (!promptKey || seenPrompts.has(promptKey)) {
        report("Ralph Loop stopped before sending a repeated or empty prompt.");
        return;
      }
      operation.sending = true;
      report("Ralph Loop · Writing reply " + turn + " of " + turns + "…");
      const sent = await chat.sendGenerated(prompt, operation.context.id);
      operation.sending = false;
      if (operation.stopped) return;
      if (!sent) {
        report("Ralph Loop stopped because the reply did not complete.");
        return;
      }
      const after = chat.getState();
      const messages = after.conversation?.messages || [];
      const [user, reply] = messages.slice(plannedIndex);
      if (!isLocalReady(after) || after.busy || after.conversation?.id !== operation.context.id
          || messages.length !== plannedIndex + 2 || !user?.generated || !reply?.generated
          || !isComplete(user, "user") || user.content !== prompt || !isComplete(reply, "assistant")) {
        report("Ralph Loop stopped because the conversation did not advance.");
        return;
      }
      const replyKey = comparable(reply.content);
      if (!replyKey || seenReplies.has(replyKey)) {
        report("Ralph Loop stopped because the reply repeated earlier content.");
        return;
      }
      operation.context = transcriptContext(after);
    }
    report("Ralph Loop reached its " + turns + "-turn limit.");
  }

  async function begin(mode) {
    if (active || composer.value) return;
    const state = chat.getState();
    const turns = chosenLimit();
    if (!isLocalReady(state) || state.busy || !state.conversation || (mode === "loop" && !turns)) return;
    if (!hasCompletedTurn(state.conversation.messages)) return;
    clearSuggestions();
    const operation = {
      mode, context: transcriptContext(state), controller: new AbortController(),
      sending: false, stopped: false
    };
    active = operation;
    render(state);
    try {
      if (mode === "loop") await runLoop(operation, turns);
      else {
        report("Finding next-message suggestions…");
        const prompts = await requestPrompts(operation, guidanceMessages(state.conversation.messages, mode));
        if (!operation.stopped) onStateChange();
        if (!operation.stopped) showSuggestions(prompts, operation.context);
      }
    } catch (error) {
      if (!operation.stopped) {
        report((mode === "loop" ? "Ralph Loop failed. " : "Suggestions failed. ") +
          (error instanceof Error && /^HTTP \d+$/.test(error.message) ? error.message + "." : "The local model response was unavailable."));
      }
    } finally {
      active = null;
      render();
    }
  }

  function onDraftInput() {
    if (active) interrupt(active.mode === "loop" ? "Ralph Loop stopped when you edited the draft." : "Suggestions stopped when you edited the draft.");
    else render();
  }

  suggest.addEventListener("click", () => begin("suggest"));
  start.addEventListener("click", () => begin("loop"));
  stop.addEventListener("click", () => interrupt("Ralph Loop stopped."));
  document.getElementById("stop-button")?.addEventListener("click", () => {
    if (active?.sending) interrupt("Ralph Loop stopped.", false);
  });
  limit.addEventListener("input", () => render());
  composer.addEventListener("beforeinput", onDraftInput);
  composer.addEventListener("input", onDraftInput);
  document.addEventListener("satelligence:state", onStateChange);
  window.addEventListener("pagehide", () => interrupt("Local chat follow-up stopped when you left the page."));
  window.addEventListener("popstate", () => interrupt("Local chat follow-up stopped when you navigated."));
  onStateChange();
})();
