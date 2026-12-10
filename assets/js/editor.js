// Rich Editorial Studio JS: toolbar actions, media upload drawer, and live preview
document.addEventListener("DOMContentLoaded", () => {
  const getCookie = (name) => {
    const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
    return match ? decodeURIComponent(match[2]) : "";
  };

  const escapeHtml = (str) =>
    String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  document.querySelectorAll("[data-rich-studio]").forEach((studio) => {
    const textarea = studio.querySelector("textarea");
    const previewUrl = studio.getAttribute("data-preview-url");
    const uploadUrl = studio.getAttribute("data-upload-url");
    const workspace = studio.querySelector("[data-rich-workspace]");
    const previewOutput = studio.querySelector("[data-preview-output]");
    const readingBadge = studio.querySelector("[data-reading-badge]");
    const drawer = studio.querySelector("[data-rich-drawer]");
    const drawerTitle = studio.querySelector("[data-drawer-title]");
    const drawerBody = studio.querySelector("[data-drawer-body]");
    const csrfInput = document.querySelector("input[name='csrfmiddlewaretoken']");
    const csrfToken = (csrfInput ? csrfInput.value : "") || getCookie("csrftoken");

    if (!textarea) return;

    const insertAtCursor = (before, after = "", placeholder = "") => {
      const start = textarea.selectionStart ?? textarea.value.length;
      const end = textarea.selectionEnd ?? textarea.value.length;
      const selected = textarea.value.slice(start, end) || placeholder;
      const replacement = `${before}${selected}${after}`;
      textarea.value =
        textarea.value.slice(0, start) + replacement + textarea.value.slice(end);
      textarea.focus();
      const cursorPos = start + before.length + selected.length;
      textarea.setSelectionRange(cursorPos, cursorPos);
      schedulePreview();
    };

    const insertBlock = (snippet) => {
      const start = textarea.selectionStart ?? textarea.value.length;
      const prefix = start > 0 && textarea.value[start - 1] !== "\n" ? "\n\n" : "";
      const suffix = "\n\n";
      insertAtCursor(prefix + snippet + suffix);
    };

    // Live Preview
    let previewTimer = null;
    const refreshPreview = async () => {
      if (!previewUrl || !previewOutput) return;
      if (workspace.classList.contains("is-write")) return;

      const content = textarea.value;
      if (!content.trim()) {
        previewOutput.innerHTML =
          '<p class="rich-preview-empty">برای مشاهده پیش‌نمایش زنده، متن مقاله را بنویسید...</p>';
        if (readingBadge) readingBadge.textContent = "—";
        return;
      }

      try {
        const res = await fetch(previewUrl, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken,
          },
          body: JSON.stringify({ content }),
        });
        if (!res.ok) return;
        const data = await res.json();
        let tocHtml = "";
        if (Array.isArray(data.toc) && data.toc.length > 0) {
          const items = data.toc
            .map((t) => `<li><a href="#${escapeHtml(t.id)}">${escapeHtml(t.text)}</a></li>`)
            .join("");
          tocHtml = `<nav class="toc-card"><p class="toc-title">آنچه در این مقاله می‌خوانید:</p><ol class="toc-list">${items}</ol></nav>`;
        }
        previewOutput.innerHTML = `${tocHtml}<div class="prose-body">${data.html || ""}</div>`;
        if (readingBadge) {
          const mins = String(data.reading_time || 1).replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[d]);
          readingBadge.textContent = `حدود ${mins} دقیقه مطالعه`;
        }
      } catch {
        // Ignore transient preview errors
      }
    };

    const schedulePreview = () => {
      clearTimeout(previewTimer);
      previewTimer = setTimeout(refreshPreview, 320);
    };

    textarea.addEventListener("input", schedulePreview);
    refreshPreview();

    // Mode switcher
    studio.querySelectorAll("[data-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.getAttribute("data-mode");
        studio.querySelectorAll("[data-mode]").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        workspace.classList.remove("is-split", "is-write", "is-preview");
        workspace.classList.add(`is-${mode}`);
        if (mode !== "write") refreshPreview();
      });
    });

    // Quick inline actions
    const actions = {
      h2: () => insertBlock("## عنوان بخش جدید"),
      h3: () => insertBlock("### زیرتیتر بخش"),
      h4: () => insertBlock("#### تیتر جزئی"),
      bold: () => insertAtCursor("**", "**", "متن مهم"),
      mark: () => insertAtCursor("<mark>", "</mark>", "نکته برجسته"),
      "inline-code": () => insertAtCursor("`", "`", "code"),
      kbd: () => insertAtCursor("<kbd>", "</kbd>", "Ctrl"),
      abbr: () => insertAtCursor('<abbr title="توضیح کامل اصطلاح">', "</abbr>", "SEO"),
      link: () => insertAtCursor("[", "](https://example.com)", "متن لینک"),
      quote: () =>
        insertBlock("> متن نقل‌قول اینجا قرار می‌گیرد.\n>\n> — نام منبع یا نویسنده"),
      table: () =>
        insertBlock(
          "| ستون اول | ستون دوم | وضعیت |\n| --- | --- | --- |\n| مورد اول | توضیح کوتاه | فعال |\n| مورد دوم | توضیح کوتاه | پیشنهادی |"
        ),
      dl: () =>
        insertBlock(
          ":::dl\nاصطلاح اول :: توضیح دقیق اصطلاح اول در این قسمت نوشته می‌شود.\nاصطلاح دوم :: توضیح دقیق اصطلاح دوم.\n:::"
        ),
    };

    studio.querySelectorAll("[data-action]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const act = btn.getAttribute("data-action");
        if (actions[act]) actions[act]();
      });
    });

    // Drawer helpers
    const closeDrawer = () => {
      drawer.hidden = true;
      drawerBody.innerHTML = "";
    };
    studio.querySelector("[data-drawer-close]")?.addEventListener("click", closeDrawer);

    const uploadMediaFile = async (file, altText, statusEl) => {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("alt_text", altText || "");
      if (statusEl) statusEl.textContent = "در حال آپلود...";
      const res = await fetch(uploadUrl, {
        method: "POST",
        headers: { "X-CSRFToken": csrfToken },
        body: fd,
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        throw new Error(data.error || "خطا در آپلود فایل");
      }
      if (statusEl) statusEl.textContent = "آپلود با موفقیت انجام شد!";
      return data;
    };

    const openModal = (type) => {
      drawer.hidden = false;
      if (type === "code") {
        drawerTitle.textContent = "افزودن بلوک کد با هدر نام فایل";
        drawerBody.innerHTML = `
          <div class="rich-drawer-grid">
            <div class="rich-drawer-field">
              <label>زبان برنامه‌نویسی</label>
              <input type="text" id="rc-lang" value="python" dir="ltr">
            </div>
            <div class="rich-drawer-field">
              <label>عنوان یا مسیر فایل در هدر</label>
              <input type="text" id="rc-title" value="views.py" dir="ltr">
            </div>
          </div>
          <div class="rich-drawer-field" style="margin-bottom:0.75rem">
            <label>کد</label>
            <textarea id="rc-code" rows="5" dir="ltr" placeholder="def hello():&#10;    return 'Hello'"></textarea>
          </div>
          <div class="rich-drawer-actions">
            <button type="button" class="rich-insert-btn" id="rc-submit">درج بلوک کد</button>
          </div>
        `;
        drawerBody.querySelector("#rc-submit").addEventListener("click", () => {
          const lang = drawerBody.querySelector("#rc-lang").value.trim() || "text";
          const title = drawerBody.querySelector("#rc-title").value.trim() || lang;
          const code = drawerBody.querySelector("#rc-code").value || "# کد شما";
          insertBlock(`\`\`\`${lang} title="${title}"\n${code}\n\`\`\``);
          closeDrawer();
        });
      } else if (type === "callout") {
        drawerTitle.textContent = "افزودن باکس نکته / اطلاعیه / هشدار";
        drawerBody.innerHTML = `
          <div class="rich-drawer-grid">
            <div class="rich-drawer-field">
              <label>نوع باکس</label>
              <select id="rco-kind">
                <option value="note">نکته کلیدی (سبز زمردی)</option>
                <option value="info">اطلاعیه / نکته فنی (آبی)</option>
                <option value="warn">هشدار مهم (زرد کهربایی)</option>
              </select>
            </div>
            <div class="rich-drawer-field">
              <label>عنوان باکس</label>
              <input type="text" id="rco-title" value="نکته کلیدی:">
            </div>
          </div>
          <div class="rich-drawer-field" style="margin-bottom:0.75rem">
            <label>متن داخل باکس</label>
            <textarea id="rco-body" rows="3" placeholder="توضیح نکته را بنویسید..."></textarea>
          </div>
          <div class="rich-drawer-actions">
            <button type="button" class="rich-insert-btn" id="rco-submit">درج باکس</button>
          </div>
        `;
        drawerBody.querySelector("#rco-submit").addEventListener("click", () => {
          const kind = drawerBody.querySelector("#rco-kind").value;
          const title = drawerBody.querySelector("#rco-title").value.trim();
          const body = drawerBody.querySelector("#rco-body").value.trim() || "متن نکته";
          insertBlock(`:::${kind} ${title}\n${body}\n:::`);
          closeDrawer();
        });
      } else if (type === "faq") {
        drawerTitle.textContent = "افزودن آکاردئون پرسش و پاسخ (بدون جاوااسکریپت)";
        drawerBody.innerHTML = `
          <div class="rich-drawer-grid">
            <div class="rich-drawer-field">
              <label>عنوان پرسش</label>
              <input type="text" id="rf-q" placeholder="مثلاً: چطور سرعت لود تصاویر را بالا ببریم؟">
            </div>
            <div class="rich-drawer-field">
              <label>وضعیت پیش‌فرض</label>
              <select id="rf-open">
                <option value="">بسته</option>
                <option value="[open]">باز در ابتدا</option>
              </select>
            </div>
          </div>
          <div class="rich-drawer-field" style="margin-bottom:0.75rem">
            <label>پاسخ کامل</label>
            <textarea id="rf-a" rows="3" placeholder="پاسخ را اینجا بنویسید..."></textarea>
          </div>
          <div class="rich-drawer-actions">
            <button type="button" class="rich-insert-btn" id="rf-submit">درج پرسش و پاسخ</button>
          </div>
        `;
        drawerBody.querySelector("#rf-submit").addEventListener("click", () => {
          const q = drawerBody.querySelector("#rf-q").value.trim() || "پرسش متداول";
          const openFlag = drawerBody.querySelector("#rf-open").value;
          const a = drawerBody.querySelector("#rf-a").value.trim() || "پاسخ توضیحی";
          insertBlock(`:::faq${openFlag} ${q}\n${a}\n:::`);
          closeDrawer();
        });
      } else if (type === "figure") {
        drawerTitle.textContent = "آپلود یا درج تصویر تکی با زیرنویس";
        drawerBody.innerHTML = `
          <div class="rich-drawer-grid">
            <div class="rich-drawer-field">
              <label>انتخاب فایل تصویر از سیستم (PNG/JPG/WebP/SVG)</label>
              <input type="file" id="rfig-file" accept="image/*,.svg">
            </div>
            <div class="rich-drawer-field">
              <label>یا آدرس تصویر (URL)</label>
              <input type="text" id="rfig-url" dir="ltr" placeholder="/media/uploads/...">
            </div>
            <div class="rich-drawer-field">
              <label>متن جایگزین سئو (Alt)</label>
              <input type="text" id="rfig-alt" placeholder="توضیح تصویر">
            </div>
            <div class="rich-drawer-field">
              <label>زیرنویس زیر تصویر (Caption)</label>
              <input type="text" id="rfig-cap" placeholder="توضیح نمایشی زیر تصویر">
            </div>
          </div>
          <div class="rich-drawer-actions">
            <button type="button" class="rich-insert-btn" id="rfig-submit">آپلود و درج تصویر</button>
            <span class="rich-upload-status" id="rfig-status"></span>
          </div>
        `;
        drawerBody.querySelector("#rfig-submit").addEventListener("click", async () => {
          const fileInput = drawerBody.querySelector("#rfig-file");
          const urlInput = drawerBody.querySelector("#rfig-url");
          const altInput = drawerBody.querySelector("#rfig-alt");
          const capInput = drawerBody.querySelector("#rfig-cap");
          const statusEl = drawerBody.querySelector("#rfig-status");

          try {
            let finalUrl = urlInput.value.trim();
            if (fileInput.files && fileInput.files[0]) {
              const uploaded = await uploadMediaFile(
                fileInput.files[0],
                altInput.value.trim(),
                statusEl
              );
              finalUrl = uploaded.url;
            }
            if (!finalUrl) {
              statusEl.textContent = "لطفاً یک فایل انتخاب کنید یا آدرس تصویر را وارد نمایید.";
              return;
            }
            const alt = altInput.value.trim() || "تصویر مقاله";
            const cap = capInput.value.trim();
            insertBlock(`:::figure ${finalUrl} | ${alt} | ${cap}`);
            closeDrawer();
          } catch (err) {
            statusEl.textContent = err.message;
          }
        });
      } else if (type === "gallery") {
        drawerTitle.textContent = "درج گالری دوتایی تصاویر کنار هم";
        drawerBody.innerHTML = `
          <div class="rich-drawer-grid">
            <div class="rich-drawer-field">
              <label>تصویر اول (آپلود یا URL)</label>
              <input type="file" id="rg-file1" accept="image/*,.svg" style="margin-bottom:0.35rem">
              <input type="text" id="rg-url1" dir="ltr" placeholder="/static/images/post-web-vitals.svg">
              <input type="text" id="rg-cap1" placeholder="کپشن تصویر ۱" style="margin-top:0.35rem">
            </div>
            <div class="rich-drawer-field">
              <label>تصویر دوم (آپلود یا URL)</label>
              <input type="file" id="rg-file2" accept="image/*,.svg" style="margin-bottom:0.35rem">
              <input type="text" id="rg-url2" dir="ltr" placeholder="/static/images/post-semantic-html.svg">
              <input type="text" id="rg-cap2" placeholder="کپشن تصویر ۲" style="margin-top:0.35rem">
            </div>
          </div>
          <div class="rich-drawer-actions">
            <button type="button" class="rich-insert-btn" id="rg-submit">درج گالری دوتایی</button>
            <span class="rich-upload-status" id="rg-status"></span>
          </div>
        `;
        drawerBody.querySelector("#rg-submit").addEventListener("click", async () => {
          const statusEl = drawerBody.querySelector("#rg-status");
          try {
            let url1 = drawerBody.querySelector("#rg-url1").value.trim();
            let url2 = drawerBody.querySelector("#rg-url2").value.trim();
            const cap1 = drawerBody.querySelector("#rg-cap1").value.trim() || "تصویر ۱";
            const cap2 = drawerBody.querySelector("#rg-cap2").value.trim() || "تصویر ۲";
            const f1 = drawerBody.querySelector("#rg-file1").files?.[0];
            const f2 = drawerBody.querySelector("#rg-file2").files?.[0];

            if (f1) url1 = (await uploadMediaFile(f1, cap1, statusEl)).url;
            if (f2) url2 = (await uploadMediaFile(f2, cap2, statusEl)).url;

            if (!url1 || !url2) {
              statusEl.textContent = "هر دو تصویر اول و دوم را انتخاب یا آدرس‌دهی کنید.";
              return;
            }
            insertBlock(`:::gallery\n${url1} | ${cap1} | ${cap1}\n${url2} | ${cap2} | ${cap2}\n:::`);
            closeDrawer();
          } catch (err) {
            statusEl.textContent = err.message;
          }
        });
      } else if (type === "video") {
        drawerTitle.textContent = "درج ویدیوی HTML5 یا امبد آپارات / یوتیوب";
        drawerBody.innerHTML = `
          <div class="rich-drawer-grid">
            <div class="rich-drawer-field">
              <label>آپلود فایل ویدیو (MP4 / WebM)</label>
              <input type="file" id="rv-file" accept="video/mp4,video/webm,video/ogg">
            </div>
            <div class="rich-drawer-field">
              <label>یا لینک ویدیوی آپارات / یوتیوب / MP4</label>
              <input type="text" id="rv-url" dir="ltr" placeholder="https://www.aparat.com/v/...">
            </div>
            <div class="rich-drawer-field">
              <label>زیرنویس ویدیو</label>
              <input type="text" id="rv-cap" placeholder="توضیح ویدیوی آموزشی">
            </div>
          </div>
          <div class="rich-drawer-actions">
            <button type="button" class="rich-insert-btn" id="rv-submit">درج ویدیو</button>
            <span class="rich-upload-status" id="rv-status"></span>
          </div>
        `;
        drawerBody.querySelector("#rv-submit").addEventListener("click", async () => {
          const statusEl = drawerBody.querySelector("#rv-status");
          try {
            let url = drawerBody.querySelector("#rv-url").value.trim();
            const file = drawerBody.querySelector("#rv-file").files?.[0];
            const cap = drawerBody.querySelector("#rv-cap").value.trim();
            if (file) {
              url = (await uploadMediaFile(file, cap, statusEl)).url;
            }
            if (!url) {
              statusEl.textContent = "لطفاً لینک ویدیو یا فایل MP4 را انتخاب کنید.";
              return;
            }
            insertBlock(`:::video ${url} | ${cap}`);
            closeDrawer();
          } catch (err) {
            statusEl.textContent = err.message;
          }
        });
      }
    };

    studio.querySelectorAll("[data-modal]").forEach((btn) => {
      btn.addEventListener("click", () => openModal(btn.getAttribute("data-modal")));
    });
  });
});
