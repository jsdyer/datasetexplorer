// Independent, temporary results. The main search never contacts this provider.
const box = document.querySelector("#other-collection");
if (box) {
  const field = box.querySelector("input"),
    form = box.querySelector("form"),
    list = box.querySelector("ol"),
    notice = box.querySelector("[role=status]"),
    direct = box.querySelector(".external-search"),
    run = form.querySelector("button");
  const { provider, route, search, hostname } = box.dataset;
  let job;
  function reset() {
    job?.abort();
    job = null;
    run.disabled = false;
    notice.textContent = "";
    list.replaceChildren();
    direct.href = search + encodeURIComponent(field.value.trim());
  }
  field.addEventListener("input", reset);
  box.addEventListener("toggle", () => {
    if (box.open && !field.value) {
      field.value = document.querySelector("#query")?.value.slice(0, 100) || "";
      reset();
    }
  });
  box.querySelectorAll("[data-example]").forEach(
    (btn) =>
      (btn.onclick = () => {
        field.value = btn.dataset.example;
        reset();
        form.requestSubmit();
      }),
  );
  function node(tag, text) {
    const el = document.createElement(tag);
    el.textContent = text;
    return el;
  }
  form.onsubmit = async (e) => {
    e.preventDefault();
    reset();
    const q = field.value.trim();
    if (q.length < 2) {
      notice.textContent = "Try at least two characters.";
      return;
    }
    const current = (job = new AbortController());
    run.disabled = true;
    notice.textContent = "Searching " + provider + "…";
    try {
      const r = await fetch(
        "https://coolcode-visitor-api.jeffdyer.workers.dev/api/" + route,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ q }),
          signal: current.signal,
          credentials: "omit",
          cache: "no-store",
          referrerPolicy: "no-referrer",
        },
      );
      if (current !== job) return;
      if (r.status === 429) {
        notice.textContent =
          "The shared search allowance is busy. Try again later or open the source below.";
        return;
      }
      if (!r.ok) throw Error();
      const { rows } = await r.json();
      if (current !== job) return;
      for (const row of rows) {
        if (!row.url.startsWith("https://" + hostname + "/")) continue;
        const item = node("li", ""),
          link = node("a", row.title);
        link.href = row.url;
        link.rel = "noreferrer";
        item.append(link);
        if (row.info) item.append(node("p", row.info));
        if (
          row.image &&
          /^https:\/\/(nrs\.harvard\.edu|images\.harvardartmuseums\.org)\//.test(
            row.image,
          )
        ) {
          const image = document.createElement("img");
          image.alt = row.title;
          image.loading = "lazy";
          image.referrerPolicy = "no-referrer";
          image.onerror = () => image.remove();
          image.src = row.image;
          item.append(image);
        }
        if (row.note) item.append(node("p", row.note));
        list.append(item);
      }
      const n = list.children.length;
      notice.textContent = n
        ? "Showing " +
          n +
          (n === 1 ? " match" : " matches") +
          " from " +
          provider +
          ". Open a title for the original record."
        : "No matches here. Try a shorter phrase or search the source directly.";
    } catch {
      if (current === job)
        notice.textContent =
          "Search unavailable. Open the source below to try there.";
    } finally {
      if (current === job) run.disabled = false;
    }
  };
  reset();
}
