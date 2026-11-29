// Minimal progressive enhancement: like/dismiss, refresh, and profile upload via fetch.
(function () {
  "use strict";

  function say(message) {
    const el = document.getElementById("status");
    if (el) el.textContent = message;
  }

  async function call(url, options) {
    const res = await fetch(url, Object.assign({ method: "POST" }, options || {}));
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data;
  }

  document.addEventListener("click", async (event) => {
    const feedback = event.target.closest("button[data-action]");
    if (feedback) {
      const item = feedback.closest(".rec");
      try {
        await call(`/api/recommendations/${feedback.dataset.id}/${feedback.dataset.action}`);
        if (item) item.remove();
        say("Saved.");
      } catch (err) {
        say(err.message);
      }
      return;
    }

    if (event.target.closest("#refresh")) {
      say("Refreshing... this can take a minute.");
      try {
        const result = await call("/api/recommendations/refresh");
        say(`Done: ${result.new} new recommendations.`);
        location.reload();
      } catch (err) {
        say(err.message);
      }
    }
  });

  const upload = document.getElementById("upload-form");
  if (upload) {
    upload.addEventListener("submit", async (event) => {
      event.preventDefault();
      say("Uploading...");
      try {
        const result = await call("/api/profile", { body: new FormData(upload) });
        say(`Loaded ${result.artists} artists (${result.tracks} tracks). Go back and refresh.`);
      } catch (err) {
        say(err.message);
      }
    });
  }
})();
