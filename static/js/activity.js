/**
 * SightSathi AI - 8-Round E-Direction Visual Awareness Activity
 * Shrinks the letter E every round and rotates randomly (right, down, left, up).
 */

(function () {
  const TOTAL_ROUNDS = 8;
  const FONT_SIZES = [120, 102, 86, 72, 58, 46, 34, 24];
  const DIRECTIONS = [
    { name: "right", deg: 0 },
    { name: "down", deg: 90 },
    { name: "left", deg: 180 },
    { name: "up", deg: 270 },
  ];

  const eGlyph = document.getElementById("eGlyph");
  const roundLabel = document.getElementById("roundLabel");
  const progressFill = document.getElementById("activityProgress");
  const statusBox = document.getElementById("activityStatus");
  const arrowButtons = document.querySelectorAll("[data-dir]");

  if (!eGlyph) return;

  let currentRound = 0;
  let correctCount = 0;
  let currentDir = "right";
  let locked = false;

  function renderRound() {
    const dirObj = DIRECTIONS[Math.floor(Math.random() * DIRECTIONS.length)];
    currentDir = dirObj.name;
    const size = FONT_SIZES[currentRound] || 24;

    eGlyph.style.fontSize = `${size}px`;
    eGlyph.style.transform = `rotate(${dirObj.deg}deg)`;
    roundLabel.textContent = `Round ${currentRound + 1} of ${TOTAL_ROUNDS}`;
    progressFill.style.width = `${(currentRound / TOTAL_ROUNDS) * 100}%`;
    locked = false;
  }

  async function finishActivity() {
    locked = true;
    progressFill.style.width = "100%";
    arrowButtons.forEach((btn) => (btn.disabled = true));
    statusBox.textContent = "Analyzing your screening and generating your problem report...";
    statusBox.className = "flash flash-info";
    statusBox.style.display = "block";

    try {
      const response = await fetch("/api/activity", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ correct: correctCount, total: TOTAL_ROUNDS }),
      });
      const data = await response.json();
      if (!response.ok || !data.redirect) {
        throw new Error(data.error || "Could not save activity results.");
      }
      window.location.href = data.redirect;
    } catch (err) {
      statusBox.textContent = err.message || "Network error while saving results.";
      statusBox.className = "flash flash-danger";
      arrowButtons.forEach((btn) => (btn.disabled = false));
      locked = false;
    }
  }

  function handleAnswer(chosenDir) {
    if (locked || currentRound >= TOTAL_ROUNDS) return;
    locked = true;

    if (chosenDir === currentDir) {
      correctCount += 1;
    }

    currentRound += 1;
    if (currentRound >= TOTAL_ROUNDS) {
      finishActivity();
    } else {
      setTimeout(renderRound, 140);
    }
  }

  arrowButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      handleAnswer(btn.getAttribute("data-dir"));
    });
  });

  document.addEventListener("keydown", (event) => {
    const keyMap = {
      ArrowUp: "up",
      ArrowDown: "down",
      ArrowLeft: "left",
      ArrowRight: "right",
    };
    const mapped = keyMap[event.key];
    if (mapped) {
      event.preventDefault();
      handleAnswer(mapped);
    }
  });

  renderRound();
})();
