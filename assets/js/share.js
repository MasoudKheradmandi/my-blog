// Progressive enhancement for copy-link, native Web Share API, and article read-completion tracking.
document.addEventListener("DOMContentLoaded", () => {
  const copyButtons = document.querySelectorAll("[data-copy-url]");
  copyButtons.forEach((button) => {
    button.addEventListener("click", async () => {
      const urlToCopy = button.getAttribute("data-copy-url") || window.location.href;
      const labelEl = button.querySelector("[data-copy-label]");
      const originalText = labelEl ? labelEl.textContent : "";

      try {
        await navigator.clipboard.writeText(urlToCopy);
        button.classList.add("is-copied");
        if (labelEl) {
          labelEl.textContent = "لینک کپی شد!";
        }
        setTimeout(() => {
          button.classList.remove("is-copied");
          if (labelEl) {
            labelEl.textContent = originalText;
          }
        }, 2200);
      } catch {
        window.prompt("برای کپی کردن لینک مقاله، کلیدهای Ctrl+C را بزنید:", urlToCopy);
      }
    });
  });

  const nativeShareButtons = document.querySelectorAll("[data-native-share]");
  nativeShareButtons.forEach((button) => {
    button.addEventListener("click", async (event) => {
      if (!navigator.share) {
        return;
      }
      event.preventDefault();
      const title = button.getAttribute("data-share-title") || document.title;
      const url = button.getAttribute("data-share-url") || window.location.href;
      try {
        await navigator.share({ title, url });
      } catch {
        // User cancelled share sheet
      }
    });
  });

  // Read-completion tracking on article detail pages
  const articleEl = document.querySelector("article[data-track-read-url]");
  const trackUrl = articleEl ? articleEl.getAttribute("data-track-read-url") : "";
  const proseBody = document.getElementById("article-prose-body");

  if (articleEl && trackUrl && proseBody) {
    const csrfToken = articleEl.getAttribute("data-csrf-token") || "";
    const startTime = Date.now();
    let maxReported = 0;
    let readSent = false;
    let timerId = null;

    const computeProseProgress = () => {
      const rect = proseBody.getBoundingClientRect();
      const totalHeight = Math.max(1, proseBody.offsetHeight);
      const viewportBottom = window.innerHeight;
      const scrolledInProse = viewportBottom - rect.top;
      const pct = Math.round((scrolledInProse / totalHeight) * 100);
      return Math.max(0, Math.min(100, pct));
    };

    const sendProgress = (progress) => {
      if (readSent && progress <= maxReported) return;
      maxReported = Math.max(maxReported, progress);
      if (progress >= 65) {
        readSent = true;
      }
      fetch(trackUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify({ progress }),
        keepalive: true,
      }).catch(() => {});
    };

    const checkScroll = () => {
      const pct = computeProseProgress();
      const elapsedSec = (Date.now() - startTime) / 1000;
      if (!readSent && pct >= 65 && elapsedSec >= 5) {
        sendProgress(pct);
      }
    };

    window.addEventListener(
      "scroll",
      () => {
        if (timerId) return;
        timerId = setTimeout(() => {
          timerId = null;
          checkScroll();
        }, 400);
      },
      { passive: true }
    );

    // Also check after 6 seconds in case the article fits within viewport without scrolling
    setTimeout(checkScroll, 6000);
  }
});
