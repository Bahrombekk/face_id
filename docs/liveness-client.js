/**
 * NDT Face — Liveness WebSocket klienti (freymvork-siz, bog'liqliksiz).
 *
 * Kamerani ochadi, kadrlarni /liveness/ws ga yuboradi, holatlarni callback'lar
 * orqali qaytaradi. Oxirida onLive (tirik) yoki onSpoof (soxta) chaqiriladi.
 *
 * Foydalanish qo'llanmasi: liveness-integration.md
 *
 * Brauzer talabi: HTTPS/WSS (kamera ruxsati faqat xavfsiz kontekstda).
 */
export class NDTLiveness {
  /**
   * @param {Object} opts
   * @param {string}  opts.host      - "face.example.com" yoki location.host
   * @param {string}  opts.apiKey    - loyiha kaliti (proj-...)
   * @param {string} [opts.personId] - 1:1 tekshiruv uchun shaxs ID (yo'q bo'lsa 1:N)
   * @param {boolean}[opts.identify=true] - false → bazasiz sof liveness
   * @param {HTMLVideoElement} opts.video - kadr olinadigan <video> elementi
   * @param {number} [opts.fps=4]    - sekundiga necha kadr yuboriladi (default ~4)
   * @param {number} [opts.jpegQuality=0.82]
   * @param {(status:string, data:object)=>void} [opts.onStatus]
   * @param {(result:object)=>void} [opts.onLive]
   * @param {(result:object)=>void} [opts.onSpoof]
   * @param {(err:any)=>void}       [opts.onError]
   */
  constructor(opts) {
    this.opts = Object.assign({ identify: true, fps: 4, jpegQuality: 0.82 }, opts);
    this._ws = null;
    this._timer = null;
    this._stream = null;
    this._busy = false;      // bir vaqtda bitta kadr "uchmoqda"
    this._done = false;      // live/spoof kelgach qayta ishlamaymiz
    this._canvas = document.createElement("canvas");
  }

  async start() {
    const o = this.opts;
    // 1) Kamera
    try {
      this._stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      o.video.srcObject = this._stream;
      await o.video.play().catch(() => {});
    } catch (e) {
      this._emitError(e);
      return;
    }

    // 2) WebSocket
    const proto = location.protocol === "https:" ? "wss" : "ws";
    let url = `${proto}://${o.host}/api/liveness/ws?api_key=${encodeURIComponent(o.apiKey)}`;
    if (o.personId) url += `&person_id=${encodeURIComponent(o.personId)}`;
    if (o.identify === false) url += `&identify=0`;

    this._ws = new WebSocket(url);
    this._ws.onopen = () => this._startSending();
    this._ws.onmessage = (ev) => this._onMessage(ev);
    this._ws.onerror = () => this._emitError(new Error("WebSocket xato"));
    this._ws.onclose = () => { if (!this._done) this._emitError(new Error("WebSocket yopildi")); };
  }

  stop() {
    this._done = true;
    if (this._timer) { clearInterval(this._timer); this._timer = null; }
    if (this._ws) { try { this._ws.close(); } catch {} this._ws = null; }
    if (this._stream) { this._stream.getTracks().forEach((t) => t.stop()); this._stream = null; }
  }

  // ── ichki ──

  _startSending() {
    const interval = Math.max(100, Math.round(1000 / this.opts.fps));
    this._timer = setInterval(() => {
      if (this._busy || this._done) return;
      if (!this._ws || this._ws.readyState !== WebSocket.OPEN) return;
      const frame = this._capture();
      if (!frame) return;
      this._busy = true;
      this._ws.send(frame);
    }, interval);
  }

  _capture() {
    const v = this.opts.video;
    if (v.readyState < 2 || !v.videoWidth) return null;
    this._canvas.width = v.videoWidth;
    this._canvas.height = v.videoHeight;
    this._canvas.getContext("2d").drawImage(v, 0, 0);
    return this._canvas.toDataURL("image/jpeg", this.opts.jpegQuality);
  }

  _onMessage(ev) {
    this._busy = false;
    if (this._done) return;
    let d;
    try { d = JSON.parse(ev.data); } catch { return; }
    if (d.type === "ping") return;

    // Oraliq holatlar
    if (this.opts.onStatus) {
      try { this.opts.onStatus(d.status, d); } catch {}
    }

    if (d.status === "live") {
      this._done = true;
      this.stop();
      this.opts.onLive && this.opts.onLive(d);
    } else if (d.status === "spoof") {
      this._done = true;
      this.stop();
      this.opts.onSpoof && this.opts.onSpoof(d);
    }
    // no_face/too_far/too_close/look_*/in_range/error → onStatus orqali berildi
  }

  _emitError(e) {
    if (this._done) return;
    this.stop();
    this.opts.onError && this.opts.onError(e);
  }
}
