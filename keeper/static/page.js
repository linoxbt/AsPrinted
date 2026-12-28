// Starts a run on a public sample, then asks the keeper for its progress every two seconds.
const $ = (id) => document.getElementById(id);
const CLASS = { "Verified": "verified", "Repaired": "repaired" };
let shown = null;

function line(text, last) {
  const li = document.createElement("li");
  li.textContent = text;
  if (last) li.className = "last";
  return li;
}

function lines(all) {
  // The repair tries count up one by one; only the newest is worth keeping on the slip.
  const out = [];
  for (const text of all) {
    if (/^Try \d+ of \d+/.test(text) && out.length && /^Try \d+ of \d+/.test(out[out.length - 1])) out[out.length - 1] = text;
    else out.push(text);
  }
  return out;
}

function number(n) {
  return n.toLocaleString("en");
}

function words(m) {
  return m.words_lost ? `${number(m.words_lost.missing)} of ${number(m.words_lost.stored)}` : "Couldn't read";
}

function row(label, before, after) {
  const tr = document.createElement("tr");
  const th = document.createElement("th");
  th.scope = "row";
  th.textContent = label;
  tr.append(th);
  for (const value of after === undefined ? [before] : [before, after]) {
    const td = document.createElement("td");
    td.textContent = value;
    tr.append(td);
  }
  return tr;
}

function stamp(word, pressed) {
  const s = document.createElement("span");
  s.className = `stamp ${CLASS[word] || "eyes"}${pressed ? " pressed" : ""}`;
  s.textContent = word;
  return s;
}

function status(word) {
  $("status").textContent = word;
  $("status").classList.toggle("running", word === "checking" || word === "waiting");
}

function clear() {
  $("result").hidden = true;
  $("info-none").hidden = false;
  $("page").hidden = true;
  $("empty").hidden = false;
  $("stamp-spot").replaceChildren();
  $("page-caption").textContent = "";
  $("lines").replaceChildren();
}

function result(run, fresh) {
  const r = run.receipt;
  const base = `/runs/${run.id}/`;
  const after = r.after;
  $("empty").hidden = true;
  $("page").src = base + (run.files.includes("rescued-page1.png") ? "rescued-page1.png" : "plain-page1.png");
  $("page").alt = `Page one of ${run.file}, stamped ${r.stamp}`;
  $("page").hidden = false;
  $("stamp-spot").replaceChildren(stamp(r.stamp, fresh));
  $("page-caption").textContent = `${run.file}, page one${after ? " after repair" : ""}`;

  const tag = document.createElement("span");
  tag.className = `tag ${CLASS[r.stamp] || "eyes"}`;
  tag.textContent = r.stamp;
  $("stamp-tag").replaceChildren(tag);

  const body = $("numbers").tBodies[0];
  body.replaceChildren();
  const b = r.before;
  if (b && b.page_one) {
    const pair = (f) => after ? [f(b), f(after)] : [f(b)];
    body.append(row("Picture match", ...pair((m) => m.page_one.score.toFixed(3))));
    body.append(row("Words on top", ...pair((m) => `${m.collision_pct.toFixed(1)}%`)));
    body.append(row("Behind a picture", ...pair((m) => `${m.covered_pct.toFixed(1)}%`)));
    body.append(row("Words missing", ...pair(words)));
  }
  $("after-head").hidden = !after;
  $("numbers").hidden = !(b && b.page_one);
  $("why").replaceChildren(...(r.why || []).map((w) => line(w)));
  $("facts").textContent = `${Math.round(r.seconds)} s, LibreOffice ${r.libreoffice}, ` +
    (r.tries ? `${r.tries} repair tries` : "no repair needed");

  const pics = { "hidden-picture": "hidden-picture.png", "plain": "plain-page1.png", "after": "rescued-page1.png" };
  for (const [id, name] of Object.entries(pics)) {
    const there = run.files.includes(name) && !(id === "after" && !after);
    $(id).closest("figure").hidden = !there;
    if (there) $(id).src = base + name;
  }
  $("dl-pdf").href = base + "rescued.pdf";
  $("dl-odg").href = base + "rescued.odg";
  $("dl-receipt").href = base + "receipt.json";
  $("link").href = `/check?run=${run.id}`;
  $("info-none").hidden = true;
  $("result").hidden = false;
}

function draw(run, fresh) {
  if ([...$("file").options].some((o) => o.value === run.file)) pick(run.file);
  $("window-title").textContent = run.file;
  for (const a of document.querySelectorAll("[data-run]")) a.setAttribute("aria-current", String(a.dataset.run === run.id));
  const all = lines(run.lines);
  $("lines").replaceChildren(...all.map((t, i) => line(t, i === all.length - 1 && run.status === "running")));
  if (run.status === "queued") {
    status("waiting");
    $("slip-head").textContent = run.ahead ? `Waiting. ${run.ahead} ${run.ahead === 1 ? "file is" : "files are"} ahead of this one.` : "Starting";
  } else if (run.status === "running") {
    status("checking");
    $("slip-head").textContent = `Checking ${run.file}`;
  } else if (run.status === "failed") {
    status("no stamp");
    $("slip-head").textContent = `${run.file} has no stamp`;
    $("lines").append(line(run.error, true));
  } else {
    status("done");
    $("slip-head").textContent = `${run.file} is done`;
    result(run, fresh);
  }
}

async function follow(id, fresh) {
  shown = id;
  let seenRunning = false;
  while (shown === id) {
    const reply = await fetch(`/runs/${id}`);
    if (!reply.ok) {
      $("slip-head").textContent = "This run can't be found. It may be too old to keep.";
      status("idle");
      break;
    }
    const run = await reply.json();
    seenRunning = seenRunning || run.status !== "done";
    if (shown !== id) break;
    draw(run, fresh && seenRunning);
    if (run.status === "done" || run.status === "failed") break;
    await new Promise((ok) => setTimeout(ok, 2000));
  }
  $("go").disabled = false;
}

function pick(name) {
  $("file").value = name;
  for (const chip of document.querySelectorAll(".chip")) chip.setAttribute("aria-pressed", String(chip.dataset.file === name));
}

for (const chip of document.querySelectorAll(".chip")) chip.addEventListener("click", () => pick(chip.dataset.file));
$("file").addEventListener("change", () => pick($("file").value));
pick($("file").value);

const onChecker = Boolean($("app"));

for (const tab of document.querySelectorAll(".tab")) {
  tab.addEventListener("click", () => {
    for (const other of document.querySelectorAll(".tab")) {
      const on = other === tab;
      other.setAttribute("aria-selected", String(on));
      $(other.getAttribute("aria-controls")).hidden = !on;
    }
  });
}

for (const a of document.querySelectorAll("[data-run]")) {
  a.addEventListener("click", (event) => {
    event.preventDefault();
    history.replaceState(null, "", `/check?run=${a.dataset.run}`);
    clear();
    follow(a.dataset.run, false);
  });
}

$("start").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("problem").hidden = true;
  $("go").disabled = true;
  if (onChecker) {
    shown = null;
    clear();
    $("window-title").textContent = $("file").value;
    status("waiting");
    $("slip-head").textContent = "Sending the file to the keeper";
    $("checker").scrollIntoView();
  }
  try {
    const reply = await fetch("/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ file: $("file").value }),
    });
    const body = await reply.json();
    if (!reply.ok) throw new Error(body.error);
    if (!onChecker) {
      location.href = `/check?run=${body.id}&new=1`;
      return;
    }
    history.replaceState(null, "", `/check?run=${body.id}`);
    follow(body.id, true);
  } catch (error) {
    $("problem").textContent = error.message || "The keeper didn't answer. Check your connection and press the button again.";
    $("problem").hidden = false;
    $("go").disabled = false;
    if (onChecker) {
      $("start").scrollIntoView();
      $("slip-head").textContent = "Nothing running";
      status("idle");
    }
  }
});

if (onChecker) {
  const query = new URLSearchParams(location.search);
  const asked = query.get("run");
  const first = asked && /^[0-9a-f]{12}$/.test(asked) ? asked : $("app").dataset.latest;
  // A run started from the home page arrives with new=1, so its stamp is pressed when it lands.
  if (first) follow(first, query.has("new"));
  if (query.has("new")) history.replaceState(null, "", `/check?run=${first}`);
}
