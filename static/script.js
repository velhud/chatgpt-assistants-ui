/********************************************************************
 * GLOBALS & ONLOAD
 ********************************************************************/

document.addEventListener("DOMContentLoaded", () => {
  // Configure Marked.js
  marked.setOptions({
    highlight: function(code, lang) {
      if (lang && hljs.getLanguage(lang)) {
        return hljs.highlight(code, { language: lang }).value;
      }
      return hljs.highlightAuto(code).value;
    },
    breaks: true // Interpret newlines as <br>
  });

  refreshChatList().then(() => {
      // After loading chat list, check for active chat
      fetch("/list_chats")
          .then((res) => res.json())
          .then((data) => {
              if (data.activeChatId) {
                  loadChatMessages(data.activeChatId);
              }
          })
          .catch((err) => console.error(err));
  });
});

/********************************************************************
 * CHAT MANAGEMENT
 ********************************************************************/

/**
 * Create a new chat
 */
function createNewChat() {
  fetch("/create_chat", {
    method: "POST"
  })
    .then((res) => res.json())
    .then((data) => {
      // The new chat is created with chatId
      refreshChatList().then(() => {
        // Then set it as active and reload messages
        setActiveChat(data.chatId);
      });
    })
    .catch((err) => console.error(err));
}

/**
 * Refresh the chat list on the sidebar
 */
function refreshChatList() {
  return fetch("/list_chats")
    .then((res) => res.json())
    .then((data) => {
      const { chats, activeChatId } = data;
      const chatListDiv = document.getElementById("chat-list");
      chatListDiv.innerHTML = "";

      chats.forEach((chat) => {
        const chatItem = document.createElement("div");
        chatItem.classList.add("chat-item");
        if (chat.chatId === activeChatId) {
          chatItem.classList.add("active");
        }

        // Chat name section
        const nameSpan = document.createElement("div");
        nameSpan.classList.add("chat-item-name");
        nameSpan.textContent = chat.name;

        // On click of name, set active chat
        nameSpan.onclick = () => setActiveChat(chat.chatId);

        chatItem.appendChild(nameSpan);

        // A simple "delete" button
        const deleteBtn = document.createElement("button");
        deleteBtn.classList.add("delete-btn");
        deleteBtn.innerText = "✕";
        deleteBtn.onclick = (e) => {
          e.stopPropagation();
          deleteChat(chat.chatId);
        };
        chatItem.appendChild(deleteBtn);

        // Double-click to rename
        chatItem.ondblclick = () => renameChatPrompt(chat.chatId, chat.name);

        chatListDiv.appendChild(chatItem);
      });
    })
    .catch((err) => console.error(err));
}

/**
 * Set a given chatId as active chat
 */
function setActiveChat(chatId) {
  fetch("/set_active_chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chatId })
  })
      .then((res) => res.json())
      .then((data) => {
          // Reload chat list to highlight active chat
          refreshChatList();
          // Show messages
          loadChatMessages(chatId);
          // Update chat title
          fetch("/list_chats")
              .then((r) => r.json())
              .then((d) => {
                  const chat = d.chats.find((x) => x.chatId === chatId);
                  if (chat) {
                      document.getElementById("chat-title").innerText = chat.name;
                  }
              });
      })
      .catch((err) => console.error(err));
}

/**
 * Rename chat with a prompt
 */
function renameChatPrompt(chatId, oldName) {
  const newName = prompt("Enter a new name for this chat:", oldName);
  if (newName === null) return; // user cancelled
  renameChat(chatId, newName);
}

function renameChat(chatId, newName) {
  fetch("/rename_chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chatId, newName })
  })
    .then((res) => res.json())
    .then((data) => {
      if (data.status === "ok") {
        refreshChatList();
      } else {
        alert("Error renaming chat: " + data.message);
      }
    })
    .catch((err) => console.error(err));
}

/**
 * Delete a chat
 */
function deleteChat(chatId) {
  if (!confirm("Are you sure you want to delete this chat?")) return;
  fetch("/delete_chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chatId })
  })
    .then((res) => res.json())
    .then((data) => {
      if (data.status === "ok") {
        refreshChatList();
        // Could also clear messages area if this was the active chat
        const chatMessages = document.getElementById("chat-messages");
        chatMessages.innerHTML = "";
        document.getElementById("chat-title").innerText = "Select or Create a Chat";
      } else {
        alert("Error deleting chat: " + data.message);
      }
    })
    .catch((err) => console.error(err));
}

/********************************************************************
 * LOADING & DISPLAYING MESSAGES
 ********************************************************************/

/**
 * Load messages for a given chatId
 */
function loadChatMessages(chatId) {
  if (!chatId) return;

  fetch("/get_messages", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chatId })
  })
      .then((res) => res.json())
      .then((data) => {
          const chatMessagesDiv = document.getElementById("chat-messages");
          chatMessagesDiv.innerHTML = "";

          if (data.messages && data.messages.length > 0) {
              data.messages.forEach((msg) => {
                  displayMessage(msg.role, msg.content);
              });
          }

          // Scroll to bottom
          chatMessagesDiv.scrollTop = chatMessagesDiv.scrollHeight;
      })
      .catch((err) => {
          console.error("Error loading messages:", err);
          document.getElementById("chat-messages").innerHTML =
              '<div class="error-message">Error loading messages</div>';
      });
}

/********************************************************************
 * SENDING MESSAGES
 ********************************************************************/

/**
 * Send a message to the active chat
 */
function sendMessage() {
  const input = document.getElementById("user-input");
  const message = input.value.trim();
  if (!message) {
    alert("Please type a message first.");
    return;
  }

  // Get the active chat from the server
  fetch("/list_chats")
    .then((res) => res.json())
    .then((data) => {
      const { activeChatId } = data;
      if (!activeChatId) {
        alert("No active chat selected.");
        return;
      }

      // Display user's message optimistically
      displayMessage("user", message);

      input.value = "";

      // Send to server
      fetch("/send_message", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, chatId: activeChatId })
      })
        .then((r) => r.json())
        .then((d) => {
          displayMessage("assistant", d.assistant_message);
        })
        .catch((err) => console.error(err));
    })
    .catch((err) => console.error(err));
}

/**
 * Format message using Marked.js and Highlight.js
 */
function displayMessage(role, text) {
  const chatMessagesDiv = document.getElementById("chat-messages");
  const messageEl = document.createElement("div");
  messageEl.classList.add("message", role);

  const contentWrapper = document.createElement("div");
  contentWrapper.classList.add("message-content-wrapper");

  const contentDiv = document.createElement("div");
  contentDiv.classList.add("message-content");

  if (role === 'assistant') {
      // Use marked.parse to convert Markdown to HTML
      contentDiv.innerHTML = marked.parse(text);

      // Post-process to add Copy buttons to code blocks
      addCopyButtons(contentDiv);
  } else {
      contentDiv.textContent = text;
  }

  contentWrapper.appendChild(contentDiv);
  messageEl.appendChild(contentWrapper);

  chatMessagesDiv.appendChild(messageEl);
  chatMessagesDiv.scrollTop = chatMessagesDiv.scrollHeight;
}

/**
 * Add Copy buttons to all <pre> blocks in the given container
 */
function addCopyButtons(container) {
  const preBlocks = container.querySelectorAll('pre');

  preBlocks.forEach((pre) => {
    // Only process if it hasn't been processed yet
    if (pre.querySelector('.code-header')) return;

    // Get the code element
    const code = pre.querySelector('code');
    if (!code) return;

    // Try to detect language class (hljs puts 'language-xxx')
    let language = 'Code';
    code.classList.forEach(cls => {
      if (cls.startsWith('language-')) {
        language = cls.replace('language-', '');
      }
    });

    // Create wrapper for the whole block if needed, but we styled 'pre' to be relative
    // Create header
    const header = document.createElement('div');
    header.className = 'code-header';

    const langSpan = document.createElement('span');
    langSpan.textContent = language;

    const copyBtn = document.createElement('button');
    copyBtn.className = 'copy-btn';
    copyBtn.innerHTML = `
      <svg stroke="currentColor" fill="none" stroke-width="2" viewBox="0 0 24 24" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
      Copy code
    `;

    copyBtn.addEventListener('click', () => {
      const codeText = code.innerText; // Get raw text
      navigator.clipboard.writeText(codeText).then(() => {
        const originalHtml = copyBtn.innerHTML;
        copyBtn.innerHTML = `
          <svg stroke="currentColor" fill="none" stroke-width="2" viewBox="0 0 24 24" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg"><polyline points="20 6 9 17 4 12"></polyline></svg>
          Copied!
        `;
        setTimeout(() => {
          copyBtn.innerHTML = originalHtml;
        }, 2000);
      }).catch(err => {
        console.error('Failed to copy: ', err);
      });
    });

    header.appendChild(langSpan);
    header.appendChild(copyBtn);

    // Insert header before the code element
    pre.insertBefore(header, code);
  });
}

/**
 * Press Enter to send
 */
function checkEnter(event) {
  if (event.key === "Enter") {
    sendMessage();
  }
}
