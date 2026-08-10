# NDT Face — Liveness integratsiya qo'llanmasi

Bu hujjat tashqi tizimlar (HRM, kirish nazorati, mobil ilova) **jonli yuz
tekshiruvini** (liveness) NDT Face platformasiga ulash uchun. Ulash bitta
WebSocket orqali amalga oshadi — kadrlarni yuborasiz, server har kadrni
tahlil qilib holat qaytaradi, oxirida `live` (tirik) yoki `spoof` (soxta) beradi.

---

## 1. Umumiy oqim

```
Kamera  ──kadr(JPEG base64)──▶  WebSocket /liveness/ws  ──holat──▶  Klient UI
                                        │
                    joylashish → tekstura → (challenge) → tasdiq
                                        │
                                   {status:"live", snapshot_id, live_photo}
                                        │
              ixtiyoriy: POST /compare (etalon rasm bilan 1:1 solishtirish)
```

Server 5 qatlamli himoya bilan har kadrni tekshiradi (tekstura anti-spoof,
telefon/ekran detektori, harakat/qarash challenge). Integrator uchun bularning
ichki ishlashi shaffof — siz faqat **holatlarga** qarab UI ko'rsatasiz.

---

## 2. WebSocket ulanish

```
wss://<host>/api/liveness/ws?api_key=<PROJ_KEY>&person_id=<ID>&identify=<0|1>
```

| Parametr | Majburiy | Izoh |
|---|---|---|
| `api_key` | ha* | Loyiha kaliti (`proj-...`). *Admin panel JWT cookie bilan ham ishlaydi. |
| `person_id` | yo'q | 1:1 tekshiruv — liveness'dan keyin aynan shu shaxs bilan solishtiriladi. |
| `identify` | yo'q | `1` (default) — liveness'dan keyin bazadan qidiradi. `0` — bazasiz sof liveness (natija faqat `live`/`spoof`, keyin o'zingiz `/compare` qilasiz). |

**Protokol (matn freymlar):**
- Klient → server: har ~250ms bir kadr, **JPEG base64** (data-URL `data:image/jpeg;base64,...` yoki xom base64). Bir vaqtda faqat bitta kadr "uchmoqda" bo'lsin (javob kelguncha yangi yubormang).
- Server → klient: har kadrga bitta JSON javob.

---

## 3. Server javob holatlari (`status`)

| status | Ma'nosi | Klient UI (tavsiya) |
|---|---|---|
| `no_face` | Yuz topilmadi | "Yuzingizni kameraga qarating" |
| `too_far` | Yuz kichik (uzoq) | "Yaqinroq keling" |
| `too_close` | Yuz katta (yaqin) | "Uzoqroq turing" |
| `in_range` | Tekshirilmoqda | progress bar (`progress`: 0–1) |
| `look_left` | **Challenge:** chapga qarang | "Ozroq chapga qarang" |
| `look_right` | **Challenge:** o'ngga qarang | "Ozroq o'ngga qarang" |
| `live` | ✅ Tirik yuz tasdiqlandi | Muvaffaqiyat, ulanish yopiladi |
| `spoof` | ❌ Soxta (foto/ekran/video) | Rad etildi, ulanish yopiladi |
| `error` | Kadr xatosi (bitta kadr) | E'tiborsiz qoldiring, davom eting |
| — (`{"type":"ping"}`) | Tirik-ulanish signali | E'tiborsiz qoldiring |

`look_left`/`look_right` — faqat loyihada **motion_challenge** yoqilgan bo'lsa
keladi. Javobda `"challenge": true` bo'ladi.

### `live` javobi
```jsonc
{
  "status": "live",
  "snapshot_id": "8f...uuid",          // saqlangan jonli kadr ID'si
  "live_photo": "/snapshots/8f..._live.jpg",
  // identify=1 bo'lsa qo'shimcha:
  "found": true,
  "matches": [{ "person_id": "123", "confidence": 0.87, "metadata": {} }],
  "top_candidate": { "person_id": "123", "confidence": 0.87 }
}
```
`live_photo` — integrator kadrni o'zi buferlamasdan to'g'ridan-to'g'ri
`/compare` ga bera oladigan URL.

### `spoof` javobi
```jsonc
{ "status": "spoof", "reason": "no_motion|texture|phone|challenge|cloud|wrong_direction", "det": {...} }
```

---

## 4. Ixtiyoriy: 1:1 solishtirish (`/compare`)

Bazasiz (enroll'siz) etalon rasm bilan solishtirish — masalan pasport rasmi vs
jonli kadr:

```
POST /api/compare
Header: X-API-Key: <PROJ_KEY>
Body:  { "image1": "<etalon base64/URL>", "image2": "<live_photo URL yoki base64>" }
```
```jsonc
{ "same_person": true, "similarity": 0.83, "confidence": 83.0, "threshold": 0.45, "snapshot_id": "..." }
```

`image2` sifatida `live` javobidagi `live_photo` URL'ini bersangiz bo'ladi.

---

## 5. Tayyor JavaScript klient

`liveness-client.js` faylini qarang — freymvork-siz, bitta klass. Misol:

```html
<video id="cam" autoplay playsinline muted></video>
<p id="msg"></p>
<script type="module">
import { NDTLiveness } from "./liveness-client.js";

const live = new NDTLiveness({
  host: location.host,                 // yoki "face.example.com"
  apiKey: "proj-...",
  personId: "12345",                   // 1:1 uchun; yo'q bo'lsa 1:N
  identify: true,                      // false → bazasiz sof liveness
  video: document.getElementById("cam"),
  onStatus: (status, data) => {
    document.getElementById("msg").textContent = ({
      no_face: "Yuzingizni kameraga qarating",
      too_far: "Yaqinroq keling", too_close: "Uzoqroq turing",
      look_left: "Ozroq chapga qarang", look_right: "Ozroq o'ngga qarang",
      in_range: `Tekshirilmoqda ${Math.round((data.progress||0)*100)}%`,
    })[status] ?? status;
  },
  onLive: (result) => {
    console.log("TIRIK ✅", result);   // result.snapshot_id, result.matches, ...
    live.stop();
  },
  onSpoof: (result) => {
    console.log("SOXTA ❌", result.reason);
    live.stop();
  },
  onError: (e) => console.error(e),
});

live.start();
</script>
```

---

## 6. Eslatmalar

- **HTTPS/WSS majburiy** — brauzer kameraga faqat xavfsiz kontekstda ruxsat beradi.
- Kadr o'lchami: 640×480 atrofida yetarli (katta kadr sekinlashtiradi).
- Sessiya odatda 3–10 soniyada tugaydi; `live`/`spoof` kelganda WS o'zi yopiladi.
- Bitta yuz butun sessiya davomida kuzatiladi — yuz almashsa (boshqa odam/rasm
  tutilsa) tekshiruv qaytadan boshlanadi.
- `identify=0` rejimi auditda natijani `live` deb yozadi (bazadan qidirmaydi).
