(function () {
  "use strict";

  const MAX_IMPORT_BYTES = 1024 * 1024; // 1 MB

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  // Auto-dismiss transient success alerts after 4.5s.
  document.querySelectorAll(".docspace-messages .alert-success").forEach((alertEl) => {
    window.setTimeout(() => {
      const instance = bootstrap.Alert.getOrCreateInstance(alertEl);
      instance.close();
    }, 4500);
  });

  // Wire Rename modal dynamically from trigger button dataset.
  const renameModal = document.getElementById("renameModal");
  if (renameModal) {
    renameModal.addEventListener("show.bs.modal", (event) => {
      const trigger = event.relatedTarget;
      if (!trigger) return;
      const form = document.getElementById("renameForm");
      const input = document.getElementById("renameTitleInput");
      form.setAttribute("action", trigger.getAttribute("data-rename-url") || "");
      input.value = trigger.getAttribute("data-doc-title") || "";
    });

    renameModal.addEventListener("shown.bs.modal", () => {
      const input = document.getElementById("renameTitleInput");
      if (input) {
        input.focus();
        input.select();
      }
    });
  }

  // Wire Delete confirmation modal dynamically using textContent (XSS-safe).
  const deleteModal = document.getElementById("deleteModal");
  if (deleteModal) {
    deleteModal.addEventListener("show.bs.modal", (event) => {
      const trigger = event.relatedTarget;
      if (!trigger) return;
      const form = document.getElementById("deleteForm");
      const titleEl = document.getElementById("deleteDocTitle");
      form.setAttribute("action", trigger.getAttribute("data-delete-url") || "");
      titleEl.textContent = trigger.getAttribute("data-doc-title") || "this document";
    });
  }

  // Enhanced AJAX TXT import with inline validation errors inside the modal.
  const importModal = document.getElementById("importModal");
  const importForm = document.getElementById("importForm");
  const importFileInput = document.getElementById("importFileInput");
  const importErrorAlert = document.getElementById("importErrorAlert");
  const importSubmitBtn = document.getElementById("importSubmitBtn");
  const importSpinner = document.getElementById("importSpinner");
  const importSubmitLabel = document.getElementById("importSubmitLabel");

  function showImportError(message) {
    if (!importErrorAlert) return;
    importErrorAlert.textContent = message;
    importErrorAlert.classList.remove("d-none");
  }

  function clearImportError() {
    if (!importErrorAlert) return;
    importErrorAlert.textContent = "";
    importErrorAlert.classList.add("d-none");
  }

  function setImportLoading(loading) {
    if (!importSubmitBtn) return;
    importSubmitBtn.disabled = loading;
    if (importSpinner) importSpinner.classList.toggle("d-none", !loading);
    if (importSubmitLabel) {
      importSubmitLabel.textContent = loading ? "Importing..." : "Import & Open";
    }
  }

  if (importModal) {
    importModal.addEventListener("show.bs.modal", () => {
      clearImportError();
      setImportLoading(false);
      if (importForm) importForm.reset();
    });
  }

  if (importForm && importFileInput) {
    importFileInput.addEventListener("change", clearImportError);

    importForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearImportError();

      const file = importFileInput.files && importFileInput.files[0];
      if (!file) {
        showImportError("Please select a .txt file to import.");
        return;
      }

      if (!file.name.toLowerCase().endsWith(".txt")) {
        showImportError("Only plain-text (.txt) files are supported.");
        return;
      }

      if (file.size > MAX_IMPORT_BYTES) {
        showImportError("File size exceeds the 1 MB maximum limit.");
        return;
      }

      setImportLoading(true);
      try {
        const formData = new FormData(importForm);
        const response = await fetch(importForm.getAttribute("action"), {
          method: "POST",
          headers: {
            "X-CSRFToken": getCsrfToken(),
            "X-Requested-With": "XMLHttpRequest",
            Accept: "application/json",
          },
          body: formData,
        });

        if (response.redirected && response.url.includes("/accounts/login")) {
          showImportError("Your session has expired. Please refresh and sign in again.");
          setImportLoading(false);
          return;
        }

        const data = await response.json().catch(() => null);
        if (!response.ok || !data || data.status !== "ok") {
          const msg =
            (data && data.error) ||
            "Unable to import file. Please ensure it is a valid UTF-8 .txt file under 1 MB.";
          showImportError(msg);
          setImportLoading(false);
          return;
        }

        window.location.assign(data.redirect_url);
      } catch (err) {
        showImportError("Network error while uploading the file. Please try again.");
        setImportLoading(false);
      }
    });
  }
})();
