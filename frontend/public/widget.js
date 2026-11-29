(function () {
  const currentScript = document.currentScript;
  const agentSlug = currentScript.getAttribute("data-agent");
  const apiKey = currentScript.getAttribute("data-api-key");

  if (!agentSlug) return;

  const style = document.createElement("style");
  style.innerHTML = `
    .agent-studio-bubble {
      position: fixed;
      bottom: 24px;
      right: 24px;
      width: 56px;
      height: 56px;
      border-radius: 50%;
      background: #0284c7;
      color: #fff;
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      box-shadow: 0 4px 14px rgba(0,0,0,0.18);
      z-index: 999999;
      transition: transform 0.2s;
    }
    .agent-studio-bubble:hover { transform: scale(1.05); }
    .agent-studio-window {
      position: fixed;
      bottom: 92px;
      right: 24px;
      width: 360px;
      height: 520px;
      background: #ffffff;
      border-radius: 16px;
      box-shadow: 0 10px 30px rgba(0,0,0,0.15);
      border: 1px solid #e2e8f0;
      display: none;
      flex-direction: column;
      overflow: hidden;
      z-index: 999999;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
    .agent-studio-header {
      padding: 14px 16px;
      background: #0284c7;
      color: #fff;
      font-size: 14px;
      font-weight: 600;
    }
    .agent-studio-messages {
      flex: 1;
      padding: 12px;
      overflow-y: auto;
      font-size: 13px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .agent-studio-msg {
      padding: 8px 12px;
      border-radius: 12px;
      max-width: 85%;
      line-height: 1.4;
    }
    .agent-studio-msg.human {
      align-self: flex-end;
      background: #0284c7;
      color: #fff;
    }
    .agent-studio-msg.ai {
      align-self: flex-start;
      background: #f1f5f9;
      color: #0f172a;
    }
    .agent-studio-input-area {
      padding: 10px;
      border-top: 1px solid #e2e8f0;
      display: flex;
      gap: 8px;
    }
    .agent-studio-input {
      flex: 1;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 13px;
      outline: none;
    }
    .agent-studio-btn {
      background: #0284c7;
      color: #fff;
      border: none;
      border-radius: 8px;
      padding: 8px 14px;
      font-size: 13px;
      cursor: pointer;
    }
  `;
  document.head.appendChild(style);

  const bubble = document.createElement("div");
  bubble.className = "agent-studio-bubble";
  bubble.innerHTML = `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a10 10 0 0 1 10 10c0 5.523-4.477 10-10 10a9.96 9.96 0 0 1-4.78-1.22L2 22l1.22-5.22A9.96 9.96 0 0 1 2 12C2 6.477 6.477 2 12 2z"/></svg>`;
  document.body.appendChild(bubble);

  const win = document.createElement("div");
  win.className = "agent-studio-window";
  win.innerHTML = `
    <div class="agent-studio-header">Chat Assistant</div>
    <div class="agent-studio-messages" id="as-messages">
      <div class="agent-studio-msg ai">Hello! How can I assist you today?</div>
    </div>
    <form class="agent-studio-input-area" id="as-form">
      <input type="text" class="agent-studio-input" id="as-input" placeholder="Type a message..." required />
      <button type="submit" class="agent-studio-btn">Send</button>
    </form>
  `;
  document.body.appendChild(win);

  let isOpen = false;
  bubble.onclick = () => {
    isOpen = !isOpen;
    win.style.display = isOpen ? "flex" : "none";
  };

  const form = win.querySelector("#as-form");
  const input = win.querySelector("#as-input");
  const messages = win.querySelector("#as-messages");

  form.onsubmit = async (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;

    const userDiv = document.createElement("div");
    userDiv.className = "agent-studio-msg human";
    userDiv.innerText = text;
    messages.appendChild(userDiv);
    input.value = "";
    messages.scrollTop = messages.scrollHeight;

    const aiDiv = document.createElement("div");
    aiDiv.className = "agent-studio-msg ai";
    aiDiv.innerText = "...";
    messages.appendChild(aiDiv);
    messages.scrollTop = messages.scrollHeight;

    try {
      const res = await fetch("http://localhost:8000/v1/agents/" + agentSlug + "/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: "Bearer " + apiKey,
        },
        body: JSON.stringify({ message: text }),
      });

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let accumulated = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value);
        const lines = chunk.split("\n");
        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.substring(6));
              if (data.text) {
                accumulated += data.text;
                aiDiv.innerText = accumulated;
                messages.scrollTop = messages.scrollHeight;
              }
            } catch (err) {}
          }
        }
      }
    } catch (err) {
      aiDiv.innerText = "Error connecting to agent.";
    }
  };
})();
