// Starts a run on the public sample, then asks the keeper for its progress every two seconds.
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

  const body = $("numbers").tBodies[0];
  body.replaceChildren();
  const b = r.before;
  if (b && b.page_one) {
    const a = after || null;
    const pair = (f) => a ? [f(b), f(a)] : [f(b)];
    body.append(row("Match with the saved picture", ...pair((m) => m.page_one.score.toFixed(3))));
    body.append(row("Words on top of other words", ...pair((m) => `${m.collision_pct.toFixed(1)}%`)));
    body.append(row("Words behind a picture", ...pair((m) => `${m.covered_pct.toFixed(1)}%`)));
    body.append(row("Saved words missing", ...pair(words)));
  }
  $("after-head").hidden = !after;
  $("numbers").hidden = !(b && b.page_one);
  $("why").replaceChildren(...(r.why || []).map((w) => line(w)));
  $("facts").textContent = `Checked in ${Math.round(r.seconds)} seconds with LibreOffice ${r.libreoffice}` +
    (r.tries ? `, ${r.tries} repair tries.` : ", no repair needed.");

  const pics = { "hidden-picture": "hidden-picture.png", "plain": "plain-page1.png", "after": "rescued-page1.png" };
  for (const [id, name] of Object.entries(pics)) {
    const there = run.files.includes(name) && !(id === "after" && !after);
    $(id).closest("figure").hidden = !there;
    if (there) $(id).src = base + name;
  }
  $("dl-pdf").href = base + "rescued.pdf";
  $("dl-odg").href = base + "rescued.odg";
  $("dl-receipt").href = base + "receipt.json";
  $("link").href = `/?run=${run.id}#try`;
  $("result").hidden = false;
}

function draw(run, fresh) {
  const box = document.querySelector(`input[name="file"][value="${CSS.escape(run.file)}"]`);
  if (box) box.checked = true;
  title(run.file);
  const all = lines(run.lines);
  $("lines").replaceChildren(...all.map((t, i) => line(t, i === all.length - 1 && run.status === "running")));
  if (run.status === "queued") {
    $("slip-head").textContent = run.ahead ? `Waiting. ${run.ahead} ${run.ahead === 1 ? "file is" : "files are"} ahead of this one.` : "Starting";
  } else if (run.status === "running") {
    $("slip-head").textContent = `Checking ${run.file}`;
  } else if (run.status === "failed") {
    $("slip-head").textContent = `${run.file} has no stamp`;
    $("lines").append(line(run.error, true));
  } else {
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
      break;
    }
    const run = await reply.json();
    seenRunning = seenRunning || run.status !== "done";
    draw(run, fresh && seenRunning);
    if (run.status === "done" || run.status === "failed") break;
    await new Promise((ok) => setTimeout(ok, 2000));
  }
  $("go").disabled = false;
}

$("start").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("problem").hidden = true;
  $("go").disabled = true;
  $("result").hidden = true;
  $("page").hidden = true;
  $("empty").hidden = false;
  $("stamp-spot").replaceChildren();
  $("page-caption").textContent = "";
  $("lines").replaceChildren();
  $("slip-head").textContent = "Sending the file to the keeper";
  try {
    const reply = await fetch("/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ file: picked() }),
    });
    const body = await reply.json();
    if (!reply.ok) throw new Error(body.error);
    history.replaceState(null, "", `/?run=${body.id}#try`);
    follow(body.id, true);
  } catch (error) {
    $("problem").textContent = error.message || "The keeper didn't answer. Check your connection and press the button again.";
    $("problem").hidden = false;
    $("slip-head").textContent = "Nothing running";
    $("go").disabled = false;
  }
});

function picked() {
  const on = document.querySelector('input[name="file"]:checked');
  return on ? on.value : "";
}

function title(name) {
  $("window-title").textContent = name ? `AsPrinted, ${name}` : "AsPrinted";
}

for (const input of document.querySelectorAll('input[name="file"]')) {
  input.addEventListener("change", () => title(picked()));
}
title(picked());

const asked = new URLSearchParams(location.search).get("run");
if (asked && /^[0-9a-f]{12}$/.test(asked)) follow(asked, false);
