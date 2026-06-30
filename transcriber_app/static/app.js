let events = null;
let browserTarget = null;
let browserMode = "file";
let currentBrowserPath = "";

const $ = (id) => document.getElementById(id);

function setStatus(text) { $("status").textContent = text; }

function appendTranscript(line) {
  const box = $("transcript");
  box.textContent += line + "\n";
  box.scrollTop = box.scrollHeight;
}

function setRunning(running) {
  $("startBtn").disabled = running;
  $("stopBtn").disabled = !running;
}

async function startJob() {
  $("transcript").textContent = "";
  $("barFill").style.width = "0%";
  setStatus("Starting");
  const response = await fetch("/api/start", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      audioPath: $("audioPath").value.trim(),
      modelPath: $("modelPath").value.trim(),
      outputPath: $("outputPath").value.trim(),
      language: $("language").value.trim() || "bn",
      beamSize: 5
    })
  });
  const data = await response.json();
  if (!response.ok) {
    setStatus("Error");
    appendTranscript("[error] " + data.error);
    return;
  }
  setRunning(true);
  if (events) events.close();
  events = new EventSource("/api/events");
  events.addEventListener("status", (ev) => {
    const data = JSON.parse(ev.data);
    setStatus(data.message || data.state);
  });
  events.addEventListener("metadata", (ev) => {
    const data = JSON.parse(ev.data);
    $("audioProgress").textContent = "00:00 / " + data.durationText;
    appendTranscript("# Output: " + data.outputPath);
    appendTranscript("# Language: " + data.language + " (" + data.languageProbability.toFixed(3) + ")");
  });
  events.addEventListener("segment", (ev) => {
    const data = JSON.parse(ev.data);
    appendTranscript(data.line);
    $("elapsed").textContent = data.elapsedText;
    $("eta").textContent = data.etaText;
    $("audioProgress").textContent = data.line.slice(1, data.line.indexOf("]")).split(" - ")[1] + " / " + $("audioProgress").textContent.split(" / ")[1];
    $("barFill").style.width = Math.max(0, Math.min(100, data.progress * 100)).toFixed(1) + "%";
  });
  events.addEventListener("error", (ev) => {
    try {
      const data = JSON.parse(ev.data);
      appendTranscript("[error] " + data.message);
    } catch (_) {}
    setStatus("Error");
    setRunning(false);
  });
  events.addEventListener("closed", () => {
    setRunning(false);
    if (events) events.close();
  });
}

async function stopJob() {
  await fetch("/api/stop", {method: "POST"});
  setStatus("Stopping");
}

async function loadBrowser(path = "") {
  const response = await fetch("/api/list?path=" + encodeURIComponent(path));
  const data = await response.json();
  if (!response.ok) {
    alert(data.error);
    return;
  }
  currentBrowserPath = data.path || "";
  $("browserPath").value = currentBrowserPath;
  const list = $("browserList");
  list.innerHTML = "";
  data.items.forEach((item) => {
    const button = document.createElement("button");
    button.className = "browser-item";
    button.innerHTML = `<span>${item.type}</span><span>${item.name}</span>`;
    button.addEventListener("click", () => {
      if (item.type === "dir") {
        if (browserMode === "dir") {
          browserTarget.value = item.path;
        }
        loadBrowser(item.path);
      } else if (browserMode === "file") {
        browserTarget.value = item.path;
        $("browserDialog").close();
      }
    });
    list.appendChild(button);
  });
  $("upBtn").onclick = () => loadBrowser(data.parent || "");
}

function openBrowser(targetId, mode) {
  browserTarget = $(targetId);
  browserMode = mode;
  $("saveName").style.display = mode === "save" ? "block" : "none";
  $("saveName").value = browserTarget.value.split(/[\\/]/).pop() || "transcript.txt";
  const startPath = mode === "save" ? browserTarget.value.replace(/[\\/][^\\/]*$/, "") : browserTarget.value;
  $("browserDialog").showModal();
  loadBrowser(startPath);
}

document.querySelectorAll("[data-browse]").forEach((button) => {
  button.addEventListener("click", () => openBrowser(button.dataset.browse, button.dataset.mode));
});
$("goBtn").addEventListener("click", () => loadBrowser($("browserPath").value.trim()));
$("closeBrowser").addEventListener("click", () => $("browserDialog").close());
$("chooseBtn").addEventListener("click", () => {
  if (browserMode === "save") {
    const sep = currentBrowserPath.endsWith("\\") ? "" : "\\";
    browserTarget.value = currentBrowserPath + sep + ($("saveName").value.trim() || "transcript.txt");
  } else if (browserMode === "dir") {
    browserTarget.value = currentBrowserPath;
  }
  $("browserDialog").close();
});
$("startBtn").addEventListener("click", startJob);
$("stopBtn").addEventListener("click", stopJob);
$("clearBtn").addEventListener("click", () => $("transcript").textContent = "");
