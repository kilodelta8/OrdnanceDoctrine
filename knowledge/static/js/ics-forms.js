/*==========================================
 * @author: John S. Durham
 * @date: 12/09/2026
 * @file: ics-forms.js
 * @description: Air-gapped client-side controller for fillable NIMS/ICS forms (ICS-201, 205, 205A, 213, 214, 309) and local Red-Light Night Vision theme toggling, supporting dynamic table rows, RAM-only sessionStorage drafts, JSON export/import, print hardcopy, and OPSEC form wipe.
 * @andMore: License: GPL-3.0; Dependencies: Vanilla ES5/ES6 browser APIs only; Target: Offline Kiwix ZIM browser runtime; OPSEC: Zero network calls; exported JSON files belong in LUKS2-encrypted /data/ordnance-local/ics-forms/.
 *==========================================*/
(function () {
  "use strict";

  var STORAGE_KEY_PREFIX = "ordnance_ics_draft_v1_";

  /** @brief Query first matching DOM element within root. */
  function qs(sel, root) {
    return (root || document).querySelector(sel);
  }

  /** @brief Query all matching DOM elements within root as an Array. */
  function qsa(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }

  /**
   * @brief Initialize the local Red-Light Night Vision toggle button.
   * Complements Nginx sub_filter theme injection when browsing directly on loopback.
   */
  function initThemeToggle() {
    var btn = qs("#toggle-redlight");
    if (!btn) {
      return;
    }
    var saved = null;
    try {
      saved = window.localStorage.getItem("ordnance_theme");
    } catch (_) {
      saved = null;
    }
    if (saved === "red" && document.documentElement.getAttribute("data-theme") !== "red") {
      document.documentElement.setAttribute("data-theme", "red");
    }
    function syncLabel() {
      var isRed = document.documentElement.getAttribute("data-theme") === "red";
      btn.textContent = isRed ? "Mode: Red-Light NV" : "Mode: Tactical Dark";
      btn.setAttribute("aria-pressed", isRed ? "true" : "false");
    }
    syncLabel();
    btn.addEventListener("click", function () {
      var isRed = document.documentElement.getAttribute("data-theme") === "red";
      if (isRed) {
        document.documentElement.removeAttribute("data-theme");
        try {
          window.localStorage.removeItem("ordnance_theme");
        } catch (_) {}
      } else {
        document.documentElement.setAttribute("data-theme", "red");
        try {
          window.localStorage.setItem("ordnance_theme", "red");
        } catch (_) {}
      }
      syncLabel();
    });
  }

  function utcNowIso() {
    return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  }

  function utcDateStr() {
    return new Date().toISOString().slice(0, 10);
  }

  function utcTimeStr() {
    return new Date().toISOString().slice(11, 16) + "Z";
  }

  function setStatus(msg) {
    var el = qs("#ics-status-msg");
    if (el) {
      el.textContent = msg;
    }
  }

  function activateTab(formId) {
    qsa(".ics-tab").forEach(function (tab) {
      var active = tab.getAttribute("data-form") === formId;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", active ? "true" : "false");
    });
    qsa(".ics-form-panel").forEach(function (panel) {
      panel.classList.toggle("active", panel.id === "panel-" + formId);
    });
    if (window.history && window.history.replaceState) {
      window.history.replaceState(null, "", "#" + formId);
    }
  }

  function serializeForm(panel) {
    var formId = panel.getAttribute("data-form-id");
    var payload = {
      schema: "ordnanceos.ics.v1",
      form: formId,
      exported_utc: utcNowIso(),
      opsec_target_path: "/data/ordnance-local/ics-forms/",
      fields: {},
      tables: {}
    };

    qsa("[data-field]", panel).forEach(function (el) {
      payload.fields[el.getAttribute("data-field")] = el.value;
    });

    qsa("table[data-table]", panel).forEach(function (tbl) {
      var tname = tbl.getAttribute("data-table");
      var rows = [];
      qsa("tbody tr", tbl).forEach(function (tr) {
        var rowObj = {};
        var hasData = false;
        qsa("[data-col]", tr).forEach(function (inp) {
          var k = inp.getAttribute("data-col");
          rowObj[k] = inp.value;
          if (inp.value && inp.value.trim() !== "") {
            hasData = true;
          }
        });
        if (hasData) {
          rows.push(rowObj);
        }
      });
      payload.tables[tname] = rows;
    });

    return payload;
  }

  function addTableRow(table, values) {
    var tbody = qs("tbody", table);
    var templateRow = qs("tbody tr", table);
    if (!tbody || !templateRow) {
      return;
    }
    var clone = templateRow.cloneNode(true);
    qsa("[data-col]", clone).forEach(function (inp) {
      var col = inp.getAttribute("data-col");
      if (values && Object.prototype.hasOwnProperty.call(values, col)) {
        inp.value = values[col];
      } else if (col === "time" && !values) {
        inp.value = utcTimeStr();
      } else {
        inp.value = "";
      }
    });
    tbody.appendChild(clone);
  }

  function populateForm(panel, data) {
    if (!data || typeof data !== "object") {
      return;
    }
    if (data.fields) {
      qsa("[data-field]", panel).forEach(function (el) {
        var key = el.getAttribute("data-field");
        if (Object.prototype.hasOwnProperty.call(data.fields, key)) {
          el.value = data.fields[key];
        }
      });
    }
    if (data.tables) {
      qsa("table[data-table]", panel).forEach(function (tbl) {
        var tname = tbl.getAttribute("data-table");
        var rows = data.tables[tname];
        if (!Array.isArray(rows) || rows.length === 0) {
          return;
        }
        var tbody = qs("tbody", tbl);
        var existing = qsa("tr", tbody);
        for (var i = existing.length - 1; i >= 1; i--) {
          tbody.removeChild(existing[i]);
        }
        qsa("[data-col]", existing[0]).forEach(function (inp) {
          var col = inp.getAttribute("data-col");
          inp.value = Object.prototype.hasOwnProperty.call(rows[0], col) ? rows[0][col] : "";
        });
        for (var r = 1; r < rows.length; r++) {
          addTableRow(tbl, rows[r]);
        }
      });
    }
  }

  function saveDraft(panel) {
    var formId = panel.getAttribute("data-form-id");
    var data = serializeForm(panel);
    try {
      window.sessionStorage.setItem(STORAGE_KEY_PREFIX + formId, JSON.stringify(data));
      setStatus("Saved ephemeral session draft for " + formId.toUpperCase() + " (RAM-only sessionStorage).");
    } catch (_) {
      setStatus("Session storage unavailable; use Export JSON to save to /data/ordnance-local/ics-forms/.");
    }
  }

  function restoreDraft(panel) {
    var formId = panel.getAttribute("data-form-id");
    try {
      var raw = window.sessionStorage.getItem(STORAGE_KEY_PREFIX + formId);
      if (raw) {
        populateForm(panel, JSON.parse(raw));
      }
    } catch (_) {}
  }

  function exportJson(panel) {
    var data = serializeForm(panel);
    var stamp = utcNowIso().replace(/[:]/g, "").replace("T", "_");
    var filename = data.form + "_" + stamp + ".json";
    var blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);
    setStatus("Exported " + filename + " — store inside /data/ordnance-local/ics-forms/ for LUKS2 protection.");
  }

  function clearForm(panel) {
    qsa("[data-field]", panel).forEach(function (el) {
      el.value = "";
    });
    qsa("table[data-table]", panel).forEach(function (tbl) {
      var tbody = qs("tbody", tbl);
      var rows = qsa("tr", tbody);
      for (var i = rows.length - 1; i >= 1; i--) {
        tbody.removeChild(rows[i]);
      }
      if (rows[0]) {
        qsa("[data-col]", rows[0]).forEach(function (inp) {
          inp.value = "";
        });
      }
    });
    var formId = panel.getAttribute("data-form-id");
    try {
      window.sessionStorage.removeItem(STORAGE_KEY_PREFIX + formId);
    } catch (_) {}
    setStatus("Cleared all fields and session draft for " + formId.toUpperCase() + ".");
  }

  function initIcsForms() {
    var tabs = qsa(".ics-tab");
    if (tabs.length === 0) {
      return;
    }

    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        activateTab(tab.getAttribute("data-form"));
      });
    });

    qsa(".ics-form-panel").forEach(function (panel) {
      restoreDraft(panel);

      qsa("[data-default='today']", panel).forEach(function (el) {
        if (!el.value) {
          el.value = utcDateStr();
        }
      });
      qsa("[data-default='now-utc']", panel).forEach(function (el) {
        if (!el.value) {
          el.value = utcTimeStr();
        }
      });

      qsa("[data-action='add-row']", panel).forEach(function (btn) {
        btn.addEventListener("click", function () {
          var tableName = btn.getAttribute("data-target-table");
          var tbl = qs("table[data-table='" + tableName + "']", panel);
          if (tbl) {
            addTableRow(tbl, null);
          }
        });
      });

      var btnSave = qs("[data-action='save-draft']", panel);
      if (btnSave) {
        btnSave.addEventListener("click", function () {
          saveDraft(panel);
        });
      }

      var btnExport = qs("[data-action='export-json']", panel);
      if (btnExport) {
        btnExport.addEventListener("click", function () {
          exportJson(panel);
        });
      }

      var btnPrint = qs("[data-action='print-form']", panel);
      if (btnPrint) {
        btnPrint.addEventListener("click", function () {
          window.print();
        });
      }

      var btnClear = qs("[data-action='clear-form']", panel);
      if (btnClear) {
        btnClear.addEventListener("click", function () {
          clearForm(panel);
        });
      }

      var importInput = qs("[data-action='import-json']", panel);
      if (importInput) {
        importInput.addEventListener("change", function (ev) {
          var file = ev.target.files && ev.target.files[0];
          if (!file) {
            return;
          }
          var reader = new FileReader();
          reader.onload = function () {
            try {
              var parsed = JSON.parse(reader.result);
              populateForm(panel, parsed);
              setStatus("Loaded JSON form from " + file.name + ".");
            } catch (err) {
              setStatus("Failed to parse JSON: " + err.message);
            }
          };
          reader.readAsText(file);
        });
      }
    });

    var hash = (window.location.hash || "").replace(/^#/, "");
    if (hash && qs("#panel-" + hash)) {
      activateTab(hash);
    } else {
      activateTab(tabs[0].getAttribute("data-form"));
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initThemeToggle();
    initIcsForms();
  });
})();
