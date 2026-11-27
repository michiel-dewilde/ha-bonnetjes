// Bonnetjes card: photograph a receipt and hand it in to Home Assistant.
// type: custom:bonnetjes-card
// optional: title, entity (sensor.bonnetjes_<name>_open, shows the open count),
//           persoon (admins only: hand in for someone else), max_size (px, default 2000)
const BONNETJES_VERSION = "1.0.0";

class BonnetjesCard extends HTMLElement {
  setConfig(config) {
    this._config = { title: "Bonnetje doorgeven", max_size: 2000, ...config };
    this._status = "";
    this._busy = false;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._renderCount();
  }

  getCardSize() { return 2; }

  static getStubConfig() { return { title: "Bonnetje doorgeven" }; }

  _render() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const t = this._config.title;
    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 16px; }
        .head { display: flex; align-items: center; gap: 8px; font-size: 1.1em; font-weight: 500; }
        .count { margin-left: auto; font-size: 0.9em; color: var(--secondary-text-color); }
        .buttons { display: flex; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
        button { flex: 1 1 140px; display: flex; align-items: center; justify-content: center; gap: 8px;
                 padding: 12px; border: none; border-radius: 12px; font-size: 1em; cursor: pointer;
                 background: var(--primary-color); color: var(--text-primary-color, #fff); }
        button.secondary { background: var(--secondary-background-color); color: var(--primary-text-color); }
        button[disabled] { opacity: 0.5; cursor: default; }
        .status { margin-top: 10px; min-height: 1.2em; color: var(--secondary-text-color); }
        .status.ok { color: var(--success-color, #43a047); }
        .status.err { color: var(--error-color, #db4437); }
        input { display: none; }
      </style>
      <ha-card>
        <div class="head"><ha-icon icon="mdi:receipt-text-outline"></ha-icon><span>${t}</span><span class="count"></span></div>
        <div class="buttons">
          <button id="cam"><ha-icon icon="mdi:camera"></ha-icon>Foto nemen</button>
          <button id="gal" class="secondary"><ha-icon icon="mdi:image"></ha-icon>Uit galerij</button>
        </div>
        <div class="status"></div>
        <input id="fcam" type="file" accept="image/*" capture="environment">
        <input id="fgal" type="file" accept="image/*,application/pdf">
      </ha-card>`;
    const $ = (id) => this.shadowRoot.getElementById(id);
    $("cam").addEventListener("click", () => $("fcam").click());
    $("gal").addEventListener("click", () => $("fgal").click());
    for (const id of ["fcam", "fgal"]) {
      $(id).addEventListener("change", (ev) => {
        const file = ev.target.files && ev.target.files[0];
        ev.target.value = "";
        if (file) this._upload(file);
      });
    }
    this._renderCount();
  }

  _renderCount() {
    if (!this.shadowRoot || !this._hass || !this._config || !this._config.entity) return;
    const el = this.shadowRoot.querySelector(".count");
    const st = this._hass.states[this._config.entity];
    if (el) el.textContent = st ? `${st.state} open` : "";
  }

  _setStatus(text, cls) {
    const el = this.shadowRoot.querySelector(".status");
    el.textContent = text;
    el.className = "status" + (cls ? " " + cls : "");
  }

  _setBusy(busy) {
    this._busy = busy;
    this.shadowRoot.querySelectorAll("button").forEach((b) => (b.disabled = busy));
  }

  async _shrink(file) {
    // Scale photos down to max_size px (JPEG 0.85). PDFs and failures go up unchanged.
    if (!file.type.startsWith("image/") || typeof createImageBitmap !== "function") return file;
    try {
      const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
      const scale = Math.min(1, this._config.max_size / Math.max(bmp.width, bmp.height));
      if (scale === 1 && file.type === "image/jpeg") return file;
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(bmp.width * scale);
      canvas.height = Math.round(bmp.height * scale);
      canvas.getContext("2d").drawImage(bmp, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise((res) => canvas.toBlob(res, "image/jpeg", 0.85));
      return blob ? new File([blob], "bonnetje.jpg", { type: "image/jpeg" }) : file;
    } catch (e) {
      return file;
    }
  }

  async _upload(file) {
    if (this._busy) return;
    this._setBusy(true);
    this._setStatus("Bezig met versturen…");
    try {
      const body = new FormData();
      if (this._config.persoon) body.append("persoon", this._config.persoon);
      body.append("file", await this._shrink(file));
      const resp = await this._hass.fetchWithAuth("/api/bonnetjes/upload", { method: "POST", body });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(data.message || `HTTP ${resp.status}`);
      this._setStatus(`Verstuurd ✓ (${data.bestand})`, "ok");
    } catch (e) {
      this._setStatus(`Niet gelukt: ${e.message}`, "err");
    } finally {
      this._setBusy(false);
    }
  }
}

if (!customElements.get("bonnetjes-card")) {
  customElements.define("bonnetjes-card", BonnetjesCard);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "bonnetjes-card", name: "Bonnetjes", description: "Foto van een bonnetje doorgeven" });
  console.info(`%c BONNETJES-CARD %c ${BONNETJES_VERSION} `, "background:#4caf50;color:#fff", "");
}
