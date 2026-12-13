// Save / load slots, stored in this browser's localStorage.
// The server builds each snapshot (/api/save) and validates it on load (/api/load).
(() => {
  const STORAGE_KEY = "heavensboroughSaves";
  const SLOT_COUNT = 3;

  function readSaves() {
    try {
      const saves = JSON.parse(localStorage.getItem(STORAGE_KEY));
      return Array.isArray(saves) ? saves : [];
    } catch {
      return [];
    }
  }

  function writeSaves(saves) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(saves));
  }

  function formatDate(timestamp) {
    const date = new Date(timestamp);
    return Number.isNaN(date.getTime()) ? "" : date.toLocaleString();
  }

  // ---------- Dialog ----------
  const dialog = document.createElement("dialog");
  dialog.id = "save-load-dialog";
  dialog.innerHTML = `
    <h2 id="save-load-title"></h2>
    <ul id="save-slots"></ul>
    <div id="save-load-status" role="status"></div>
    <button type="button" id="save-load-close">Close</button>
  `;
  document.body.appendChild(dialog);

  const title = dialog.querySelector("#save-load-title");
  const slotList = dialog.querySelector("#save-slots");
  const status = dialog.querySelector("#save-load-status");
  dialog.querySelector("#save-load-close").addEventListener("click", () => dialog.close());

  let mode = "load";

  function setStatus(message, isError = false) {
    status.textContent = message;
    status.classList.toggle("error", isError);
  }

  function renderSlots() {
    const saves = readSaves();
    slotList.replaceChildren();

    for (let index = 0; index < SLOT_COUNT; index += 1) {
      const save = saves[index];
      const item = document.createElement("li");
      item.className = "save-slot";

      const slotButton = document.createElement("button");
      slotButton.type = "button";
      slotButton.className = "save-slot-button";

      const heading = document.createElement("strong");
      heading.textContent = `Slot ${index + 1}`;
      slotButton.appendChild(heading);

      const details = document.createElement("span");
      details.className = "save-slot-details";
      if (save) {
        const summary = save.summary || {};
        details.textContent =
          `${formatDate(save.savedAt)} · Health ${summary.health} · Sanity ${summary.sanity}`;
        const preview = document.createElement("em");
        preview.className = "save-slot-preview";
        preview.textContent = summary.preview || "";
        slotButton.append(details, preview);
      } else {
        details.textContent = "Empty";
        slotButton.appendChild(details);
        if (mode === "load") {
          slotButton.disabled = true;
        }
      }

      slotButton.addEventListener("click", () =>
        mode === "save" ? saveToSlot(index) : loadFromSlot(index),
      );
      item.appendChild(slotButton);

      if (save) {
        const deleteButton = document.createElement("button");
        deleteButton.type = "button";
        deleteButton.className = "save-slot-delete";
        deleteButton.textContent = "Delete";
        deleteButton.setAttribute("aria-label", `Delete slot ${index + 1}`);
        deleteButton.addEventListener("click", () => deleteSlot(index));
        item.appendChild(deleteButton);
      }

      slotList.appendChild(item);
    }
  }

  function open(newMode) {
    mode = newMode;
    title.textContent = mode === "save" ? "Save Game" : "Load Game";
    setStatus("");
    renderSlots();
    dialog.showModal();
  }

  async function saveToSlot(index) {
    const saves = readSaves();
    if (saves[index] && !window.confirm(`Overwrite the save in slot ${index + 1}?`)) {
      return;
    }

    try {
      const response = await fetch("/api/save", { cache: "no-store" });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Save failed (${response.status})`);
      }
      saves[index] = { ...data, savedAt: Date.now() };
      writeSaves(saves);
      renderSlots();
      setStatus(`Game saved to slot ${index + 1}.`);
    } catch (error) {
      console.error("Could not save the game:", error);
      setStatus(`Could not save: ${error.message}`, true);
    }
  }

  async function loadFromSlot(index) {
    const save = readSaves()[index];
    if (!save) {
      return;
    }

    try {
      const response = await fetch("/api/load", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ version: save.version, state: save.state }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Load failed (${response.status})`);
      }
      window.location.href = data.redirect;
    } catch (error) {
      console.error("Could not load the game:", error);
      setStatus(`Could not load: ${error.message}`, true);
    }
  }

  function deleteSlot(index) {
    if (!window.confirm(`Delete the save in slot ${index + 1}?`)) {
      return;
    }
    const saves = readSaves();
    saves[index] = null;
    writeSaves(saves);
    renderSlots();
    setStatus(`Slot ${index + 1} deleted.`);
  }

  // Any element with data-save-load="save" or "load" opens the dialog
  document.querySelectorAll("[data-save-load]").forEach((trigger) => {
    trigger.addEventListener("click", (event) => {
      event.preventDefault();
      open(trigger.dataset.saveLoad);
    });
  });
})();
