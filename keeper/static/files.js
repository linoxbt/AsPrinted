// Sends the chosen file as it is. The keeper queues it for a bench and never opens it.
const form = document.getElementById("upload");
const pick = document.getElementById("pick");
const send = document.getElementById("send");
const text = document.getElementById("drop-text");
const problem = document.getElementById("problem");

function say(message) {
  problem.textContent = message;
  problem.hidden = !message;
}

pick.addEventListener("change", () => {
  const file = pick.files[0];
  text.textContent = file ? `${file.name}, ${Math.max(1, Math.round(file.size / 1024)).toLocaleString()} KB` : "Choose a .pub file";
  send.disabled = !file;
  say("");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = pick.files[0];
  if (!file) return;
  send.disabled = true;
  send.textContent = "Sending";
  try {
    const reply = await fetch(`/uploads?name=${encodeURIComponent(file.name)}`, {
      method: "POST", body: file, headers: { "Content-Type": "application/octet-stream" },
    });
    const data = await reply.json().catch(() => ({}));
    if (!reply.ok) throw new Error(data.error || `The desk did not take the file (HTTP ${reply.status}). Try again in a minute.`);
    location.href = `/app?run=${data.id}`;
  } catch (e) {
    say(e.message);
    send.disabled = false;
    send.textContent = "Check this file";
  }
});
