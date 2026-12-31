(function () {
  "use strict";

  function readJsonScript(id, fallback) {
    const el = document.getElementById(id);
    if (!el) return fallback;
    try {
      return JSON.parse(el.textContent);
    } catch (err) {
      return fallback;
    }
  }

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  const config = readJsonScript("editor-config", null);
  const initialDelta = readJsonScript("initial-delta", { ops: [{ insert: "\n" }] });
  let currentShares = readJsonScript("initial-shares", []);

  if (!config) return;

  // Initialize Quill 2.x with strict format allowlist matching backend validation.
  const quill = new Quill("#quillEditor", {
    theme: "snow",
    placeholder: "Start writing your document...",
    formats: ["bold", "italic", "underline", "strike", "header", "size", "list", "align"],
    modules: {
      toolbar: {
        container: "#editor-toolbar",
        handlers: {
          undo: function () {
            this.quill.history.undo();
          },
          redo: function () {
            this.quill.history.redo();
          },
        },
      },
      history: {
        delay: 800,
        maxStack: 200,
        userOnly: true,
      },
    },
  });

  // Load persisted Delta silently so it does not trigger dirty/unsaved state.
  quill.setContents(initialDelta, "silent");
  quill.history.clear();

  // DOM references
  const titleInput = document.getElementById("docTitleInput");
  const manualSaveBtn = document.getElementById("manualSaveBtn");
  const saveStatusBadge = document.getElementById("saveStatusBadge");
  const saveStatusIcon = document.getElementById("saveStatusIcon");
  const saveStatusText = document.getElementById("saveStatusText");
  const lastSavedMeta = document.getElementById("lastSavedMeta");
  const errorBanner = document.getElementById("editorErrorBanner");

  // Save state machine (prevents overlapping saves and false success messages)
  let contentDirty = false;
  let titleDirty = false;
  let contentRevision = 0;
  let titleRevision = 0;
  let isSaving = false;
  let pendingFollowUpSave = false;
  let autosaveTimer = null;
  let lastSavedTitle = config.initialTitle || "Untitled document";

  function setErrorBanner(message) {
    if (!errorBanner) return;
    if (!message) {
      errorBanner.textContent = "";
      errorBanner.classList.add("d-none");
    } else {
      errorBanner.textContent = message;
      errorBanner.classList.remove("d-none");
    }
  }

  function setStatus(state, label) {
    if (!saveStatusBadge || !saveStatusIcon || !saveStatusText) return;
    saveStatusBadge.classList.remove(
      "status-saved",
      "status-unsaved",
      "status-saving",
      "status-error"
    );
    saveStatusIcon.className = "bi";

    if (state === "saved") {
      saveStatusBadge.classList.add("status-saved");
      saveStatusIcon.classList.add("bi-cloud-check");
    } else if (state === "unsaved") {
      saveStatusBadge.classList.add("status-unsaved");
      saveStatusIcon.classList.add("bi-dot");
    } else if (state === "saving") {
      saveStatusBadge.classList.add("status-saving");
      saveStatusIcon.classList.add("bi-arrow-repeat");
    } else if (state === "error") {
      saveStatusBadge.classList.add("status-error");
      saveStatusIcon.classList.add("bi-exclamation-triangle-fill");
    }

    saveStatusText.textContent = label;
  }

  function hasUnsavedChanges() {
    return contentDirty || titleDirty;
  }

  function scheduleAutosave() {
    if (autosaveTimer) {
      window.clearTimeout(autosaveTimer);
    }
    const delay = typeof config.autosaveDelayMs === "number" ? config.autosaveDelayMs : 2000;
    autosaveTimer = window.setTimeout(() => {
      autosaveTimer = null;
      if (hasUnsavedChanges()) {
        performSave({ triggeredBy: "autosave" });
      }
    }, delay);
  }

  async function postJson(url, bodyObj) {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCsrfToken(),
        "X-Requested-With": "XMLHttpRequest",
        Accept: "application/json",
      },
      body: JSON.stringify(bodyObj),
    });

    if (response.redirected && response.url.includes("/accounts/login")) {
      throw new Error("Your session has expired. Please sign in again before saving.");
    }

    let data = null;
    try {
      data = await response.json();
    } catch (err) {
      data = null;
    }

    if (!response.ok || !data || data.status !== "ok") {
      const msg = (data && data.error) || `Request failed (HTTP ${response.status}).`;
      throw new Error(msg);
    }

    return data;
  }

  async function performSave({ triggeredBy }) {
    if (autosaveTimer) {
      window.clearTimeout(autosaveTimer);
      autosaveTimer = null;
    }

    if (isSaving) {
      pendingFollowUpSave = true;
      return;
    }

    const shouldSaveTitle = config.isOwner && titleInput && titleDirty;
    const shouldSaveContent = contentDirty || triggeredBy === "manual";

    if (!shouldSaveTitle && !shouldSaveContent) {
      return;
    }

    isSaving = true;
    if (manualSaveBtn) manualSaveBtn.disabled = true;
    setStatus("saving", "Saving...");

    let encounteredError = null;
    let updatedAtDisplay = null;

    try {
      if (shouldSaveTitle) {
        const submittedTitleRev = titleRevision;
        const rawTitle = titleInput.value.trim();
        if (!rawTitle) {
          throw new Error("Document title cannot be empty.");
        }
        const renameData = await postJson(config.renameUrl, { title: rawTitle });
        lastSavedTitle = renameData.title;
        if (titleRevision === submittedTitleRev) {
          titleDirty = false;
          titleInput.value = renameData.title;
          document.title = `${renameData.title} · DocSpace`;
        }
        if (renameData.updated_at_display) {
          updatedAtDisplay = renameData.updated_at_display;
        }
      }

      if (shouldSaveContent) {
        const submittedContentRev = contentRevision;
        const delta = quill.getContents();
        const saveData = await postJson(config.saveUrl, { content: delta });
        if (contentRevision === submittedContentRev) {
          contentDirty = false;
        }
        if (saveData.updated_at_display) {
          updatedAtDisplay = saveData.updated_at_display;
        }
      }

      setErrorBanner("");
      if (updatedAtDisplay && lastSavedMeta) {
        lastSavedMeta.textContent = `Updated ${updatedAtDisplay}`;
      }

      if (hasUnsavedChanges()) {
        setStatus("unsaved", "Unsaved changes");
      } else {
        setStatus("saved", "Saved");
      }
    } catch (err) {
      encounteredError = err.message || "Failed to save changes.";
      setErrorBanner(`Save failed: ${encounteredError} Your local edits are still on screen.`);
      setStatus("error", "Save failed");
    } finally {
      isSaving = false;
      if (manualSaveBtn) manualSaveBtn.disabled = false;

      if (pendingFollowUpSave && !encounteredError) {
        pendingFollowUpSave = false;
        if (hasUnsavedChanges()) {
          performSave({ triggeredBy: "autosave" });
        }
      } else {
        pendingFollowUpSave = false;
      }
    }
  }

  // Track content edits
  quill.on("text-change", (_delta, _oldDelta, source) => {
    if (source !== "user") return;
    contentDirty = true;
    contentRevision += 1;
    setStatus("unsaved", "Unsaved changes");
    scheduleAutosave();
  });

  // Track title edits (owners only)
  if (config.isOwner && titleInput) {
    titleInput.addEventListener("input", () => {
      const currentValue = titleInput.value;
      titleDirty = currentValue.trim() !== lastSavedTitle;
      titleRevision += 1;
      if (hasUnsavedChanges()) {
        setStatus("unsaved", "Unsaved changes");
        scheduleAutosave();
      } else {
        setStatus("saved", "Saved");
      }
    });

    titleInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        titleInput.blur();
        performSave({ triggeredBy: "manual" });
      }
    });

    titleInput.addEventListener("blur", () => {
      if (titleDirty) {
        performSave({ triggeredBy: "autosave" });
      }
    });
  }

  // Manual save button
  if (manualSaveBtn) {
    manualSaveBtn.addEventListener("click", () => {
      performSave({ triggeredBy: "manual" });
    });
  }

  // Retry on clicking error badge
  if (saveStatusBadge) {
    saveStatusBadge.addEventListener("click", () => {
      if (saveStatusBadge.classList.contains("status-error")) {
        performSave({ triggeredBy: "manual" });
      }
    });
  }

  // Ctrl+S / Cmd+S shortcut
  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      performSave({ triggeredBy: "manual" });
    }
  });

  // Warn before navigating away with unsaved changes
  window.addEventListener("beforeunload", (event) => {
    if (hasUnsavedChanges() || isSaving) {
      event.preventDefault();
      event.returnValue = "";
    }
  });

  // Document Sharing Modal (owners only)
  const shareModal = document.getElementById("shareModal");
  const shareGrantForm = document.getElementById("shareGrantForm");
  const shareEmailInput = document.getElementById("shareEmailInput");
  const shareGrantBtn = document.getElementById("shareGrantBtn");
  const shareFeedback = document.getElementById("shareFeedback");
  const sharesListContainer = document.getElementById("sharesListContainer");
  const shareCountBadge = document.getElementById("shareCountBadge");

  function setShareFeedback(message, isError) {
    if (!shareFeedback) return;
    if (!message) {
      shareFeedback.textContent = "";
      shareFeedback.classList.add("d-none");
      shareFeedback.classList.remove("alert-danger", "alert-success");
      return;
    }
    shareFeedback.textContent = message;
    shareFeedback.classList.remove("d-none", "alert-danger", "alert-success");
    shareFeedback.classList.add(isError ? "alert-danger" : "alert-success");
  }

  function updateShareBadge() {
    if (!shareCountBadge) return;
    const count = currentShares.length;
    shareCountBadge.textContent = String(count);
    shareCountBadge.classList.toggle("d-none", count === 0);
  }

  function renderSharesList() {
    if (!sharesListContainer) return;
    sharesListContainer.textContent = "";

    if (!currentShares.length) {
      const empty = document.createElement("div");
      empty.className = "p-3 text-center text-muted small";
      empty.textContent = "Only you have access to this document right now.";
      sharesListContainer.appendChild(empty);
      updateShareBadge();
      return;
    }

    currentShares.forEach((share) => {
      const row = document.createElement("div");
      row.className = "d-flex align-items-center justify-content-between gap-2 p-3";

      const left = document.createElement("div");
      left.className = "d-flex align-items-center gap-2 min-w-0";

      const avatar = document.createElement("div");
      avatar.className = "user-avatar user-avatar-sm";
      avatar.setAttribute("aria-hidden", "true");
      avatar.textContent = (share.username || "?").slice(0, 1).toUpperCase();

      const info = document.createElement("div");
      info.className = "min-w-0";

      const nameEl = document.createElement("div");
      nameEl.className = "small fw-semibold text-truncate";
      nameEl.textContent = share.display_name || share.username;

      const emailEl = document.createElement("div");
      emailEl.className = "xsmall text-muted text-truncate";
      emailEl.textContent = share.email;

      info.appendChild(nameEl);
      info.appendChild(emailEl);
      left.appendChild(avatar);
      left.appendChild(info);

      const right = document.createElement("div");
      right.className = "d-flex align-items-center gap-2 flex-shrink-0";

      const roleBadge = document.createElement("span");
      roleBadge.className = "badge bg-light text-secondary border fw-normal";
      roleBadge.textContent = "Editor";

      const revokeBtn = document.createElement("button");
      revokeBtn.type = "button";
      revokeBtn.className = "btn btn-sm btn-outline-danger py-0 px-2";
      revokeBtn.textContent = "Remove";
      revokeBtn.setAttribute("aria-label", `Remove access for ${share.email}`);
      revokeBtn.addEventListener("click", () => handleRevokeShare(share, revokeBtn));

      right.appendChild(roleBadge);
      right.appendChild(revokeBtn);

      row.appendChild(left);
      row.appendChild(right);
      sharesListContainer.appendChild(row);
    });

    updateShareBadge();
  }

  async function refreshShares() {
    if (!config.sharesListUrl) return;
    try {
      const response = await fetch(config.sharesListUrl, {
        headers: {
          "X-Requested-With": "XMLHttpRequest",
          Accept: "application/json",
        },
      });
      if (!response.ok) return;
      const data = await response.json();
      if (Array.isArray(data.shares)) {
        currentShares = data.shares;
        renderSharesList();
      }
    } catch (err) {
      // Keep existing rendered shares on transient fetch failure.
    }
  }

  async function handleRevokeShare(share, buttonEl) {
    setShareFeedback("", false);
    buttonEl.disabled = true;
    buttonEl.textContent = "...";
    try {
      const data = await postJson(share.revoke_url, {});
      currentShares = currentShares.filter((item) => item.id !== share.id);
      renderSharesList();
      setShareFeedback(data.message || "Access removed.", false);
    } catch (err) {
      buttonEl.disabled = false;
      buttonEl.textContent = "Remove";
      setShareFeedback(err.message || "Could not remove access.", true);
    }
  }

  if (shareModal) {
    renderSharesList();
    shareModal.addEventListener("show.bs.modal", () => {
      setShareFeedback("", false);
      if (shareEmailInput) shareEmailInput.value = "";
      refreshShares();
    });
  }

  if (shareGrantForm && shareEmailInput && config.shareGrantUrl) {
    shareGrantForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      setShareFeedback("", false);

      const email = shareEmailInput.value.trim();
      if (!email) {
        setShareFeedback("Please enter an email address.", true);
        return;
      }

      if (shareGrantBtn) shareGrantBtn.disabled = true;
      try {
        const data = await postJson(config.shareGrantUrl, { email });
        if (data.share) {
          currentShares.push(data.share);
          renderSharesList();
        }
        shareEmailInput.value = "";
        setShareFeedback(data.message || "Document shared.", false);
      } catch (err) {
        setShareFeedback(err.message || "Unable to share document.", true);
      } finally {
        if (shareGrantBtn) shareGrantBtn.disabled = false;
      }
    });
  }
})();
