/**
 * SightSathi AI - Live Eye Scan (30-second PC Webcam + MediaPipe Face Mesh)
 * Video stays strictly in the browser; only calculated numeric metrics are sent.
 */

(function () {
  const SCAN_DURATION_SEC = 30;
  const LONG_CLOSURE_MS = 600;

  // MediaPipe 468-point eye landmarks
  const RIGHT_EYE = [33, 160, 158, 133, 153, 144];
  const LEFT_EYE = [362, 385, 387, 263, 373, 380];

  const startBtn = document.getElementById("startScanBtn");
  const stopBtn = document.getElementById("stopScanBtn");
  const videoEl = document.getElementById("scanVideo");
  const overlayEl = document.getElementById("scanOverlay");
  const statusBanner = document.getElementById("scanStatusBanner");
  const compatWarning = document.getElementById("scanCompatWarning");
  const timerEl = document.getElementById("scanTimer");
  const liveBlinksEl = document.getElementById("liveBlinks");
  const liveEarEl = document.getElementById("liveEar");
  const liveQualityEl = document.getElementById("liveQuality");
  const scanProgress = document.getElementById("scanProgress");

  if (!startBtn || !videoEl || !overlayEl) return;

  const overlayCtx = overlayEl.getContext("2d");
  const lumaCanvas = document.createElement("canvas");
  lumaCanvas.width = 96;
  lumaCanvas.height = 72;
  const lumaCtx = lumaCanvas.getContext("2d", { willReadFrequently: true });

  let stream = null;
  let faceMesh = null;
  let scanning = false;
  let rafId = null;
  let timerInterval = null;
  let scanStartMs = 0;

  // Per-scan accumulators
  let totalFrames = 0;
  let faceFrames = 0;
  let earSamples = [];
  let earLeftSum = 0;
  let earRightSum = 0;
  let faceWidthSum = 0;
  let brightnessSum = 0;
  let brightnessSamples = 0;

  let blinks = 0;
  let longClosures = 0;
  let isClosed = false;
  let closedStartMs = 0;
  let longClosureCountedForBlink = false;

  function showStatus(msg, level = "info") {
    statusBanner.textContent = msg;
    statusBanner.className = `flash flash-${level}`;
    statusBanner.style.display = "block";
  }

  function checkEnvironmentSupport() {
    const isLocalhost =
      location.hostname === "localhost" ||
      location.hostname === "127.0.0.1" ||
      location.hostname === "[::1]";
    const secureOk = window.isSecureContext || isLocalhost;

    if (!secureOk || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      compatWarning.style.display = "block";
      compatWarning.innerHTML =
        "<strong>Camera Access Notice:</strong> Live webcam scanning requires <code>localhost</code> or <code>HTTPS</code>. " +
        "On a phone over plain <code>http://&lt;LAN-IP&gt;:5000</code>, browsers block live webcam streams. " +
        "Please use <strong>Eye Photo</strong> on your phone, and run <strong>Live Eye Scan</strong> on your PC.";
      startBtn.disabled = true;
      return false;
    }

    if (typeof window.FaceMesh === "undefined") {
      compatWarning.style.display = "block";
      compatWarning.innerHTML =
        "<strong>CDN Required:</strong> MediaPipe Face Mesh failed to load. " +
        "Live Eye Scan needs an active internet connection to load the model files from CDN.";
      startBtn.disabled = true;
      return false;
    }
    return true;
  }

  function dist(a, b) {
    return Math.hypot(a.x - b.x, a.y - b.y);
  }

  function computeEAR(landmarks, idx) {
    const p1 = landmarks[idx[0]];
    const p2 = landmarks[idx[1]];
    const p3 = landmarks[idx[2]];
    const p4 = landmarks[idx[3]];
    const p5 = landmarks[idx[4]];
    const p6 = landmarks[idx[5]];
    const vertical = dist(p2, p6) + dist(p3, p5);
    const horizontal = 2.0 * dist(p1, p4);
    return horizontal > 0 ? vertical / horizontal : 0;
  }

  function computeAdaptiveThreshold() {
    if (earSamples.length < 10) return 0.21;
    const sorted = [...earSamples].sort((a, b) => a - b);
    const p75 = sorted[Math.floor(sorted.length * 0.75)];
    return Math.min(0.28, Math.max(0.16, p75 * 0.72));
  }

  function sampleBrightness() {
    if (videoEl.readyState < 2) return;
    lumaCtx.drawImage(videoEl, 0, 0, lumaCanvas.width, lumaCanvas.height);
    const pixels = lumaCtx.getImageData(0, 0, lumaCanvas.width, lumaCanvas.height).data;
    let sum = 0;
    const count = pixels.length / 4;
    for (let i = 0; i < pixels.length; i += 4) {
      sum += 0.299 * pixels[i] + 0.587 * pixels[i + 1] + 0.114 * pixels[i + 2];
    }
    brightnessSum += sum / count;
    brightnessSamples += 1;
  }

  function drawEyeOutline(landmarks, indices, color) {
    overlayCtx.strokeStyle = color;
    overlayCtx.lineWidth = 2;
    overlayCtx.beginPath();
    indices.forEach((ptIdx, i) => {
      const pt = landmarks[ptIdx];
      const x = pt.x * overlayEl.width;
      const y = pt.y * overlayEl.height;
      if (i === 0) overlayCtx.moveTo(x, y);
      else overlayCtx.lineTo(x, y);
    });
    overlayCtx.closePath();
    overlayCtx.stroke();
  }

  function onFaceMeshResults(results) {
    if (!scanning) return;
    totalFrames += 1;
    sampleBrightness();

    overlayEl.width = videoEl.videoWidth || 640;
    overlayEl.height = videoEl.videoHeight || 480;
    overlayCtx.clearRect(0, 0, overlayEl.width, overlayEl.height);

    const faces = results.multiFaceLandmarks || [];
    if (faces.length > 0) {
      const lm = faces[0];
      faceFrames += 1;

      const earR = computeEAR(lm, RIGHT_EYE);
      const earL = computeEAR(lm, LEFT_EYE);
      const earNow = (earL + earR) / 2.0;

      earSamples.push(earNow);
      earLeftSum += earL;
      earRightSum += earR;

      // Face width proxy between left and right cheek edges (landmarks 234 & 454)
      const fw = Math.abs(lm[454].x - lm[234].x) * 100.0;
      faceWidthSum += fw;

      const threshold = computeAdaptiveThreshold();
      const now = performance.now();

      if (earNow < threshold) {
        if (!isClosed) {
          isClosed = true;
          closedStartMs = now;
          longClosureCountedForBlink = false;
        } else if (!longClosureCountedForBlink && now - closedStartMs >= LONG_CLOSURE_MS) {
          longClosures += 1;
          longClosureCountedForBlink = true;
        }
      } else if (isClosed) {
        const closedDuration = now - closedStartMs;
        if (closedDuration >= 60) {
          blinks += 1;
        }
        isClosed = false;
      }

      const eyeColor = earNow < threshold ? "#f59e0b" : "#06b6d4";
      drawEyeOutline(lm, RIGHT_EYE, eyeColor);
      drawEyeOutline(lm, LEFT_EYE, eyeColor);

      liveBlinksEl.textContent = String(blinks);
      liveEarEl.textContent = earNow.toFixed(3);
    }

    const q = totalFrames > 0 ? Math.round((faceFrames / totalFrames) * 100) : 0;
    liveQualityEl.textContent = `${q}%`;
  }

  function cleanupCamera() {
    scanning = false;
    if (rafId) cancelAnimationFrame(rafId);
    if (timerInterval) clearInterval(timerInterval);
    if (stream) {
      stream.getTracks().forEach((t) => t.stop());
      stream = null;
    }
    startBtn.disabled = false;
    stopBtn.disabled = true;
  }

  async function finishScan() {
    const elapsedSec = Math.max(1, (performance.now() - scanStartMs) / 1000);
    cleanupCamera();

    const quality = totalFrames > 0 ? (faceFrames / totalFrames) * 100.0 : 0.0;
    if (faceFrames === 0 || quality < 60.0) {
      showStatus(
        `Scan rejected: face was detected in only ${quality.toFixed(0)}% of frames (minimum 60% required). Please center your face in good light and try again.`,
        "danger"
      );
      return;
    }

    const earLeftAvg = earLeftSum / faceFrames;
    const earRightAvg = earRightSum / faceFrames;
    const earAvg = (earLeftAvg + earRightAvg) / 2.0;
    const maxEar = Math.max(earLeftAvg, earRightAvg, 0.001);
    const asym = (Math.abs(earLeftAvg - earRightAvg) / maxEar) * 100.0;
    const blinkRate = (blinks / elapsedSec) * 60.0;
    const faceWidth = faceWidthSum / faceFrames;
    const brightness = brightnessSamples > 0 ? brightnessSum / brightnessSamples : 128;

    showStatus("Scan complete! Computing awareness findings and saving report...", "info");

    try {
      const res = await fetch("/api/eyescan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          duration: Number(elapsedSec.toFixed(1)),
          blinks,
          blink_rate: Number(blinkRate.toFixed(1)),
          ear_avg: Number(earAvg.toFixed(3)),
          asym: Number(asym.toFixed(1)),
          long_closures: longClosures,
          quality: Number(quality.toFixed(1)),
          face_width: Number(faceWidth.toFixed(1)),
          brightness: Number(brightness.toFixed(1)),
        }),
      });
      const data = await res.json();
      if (!res.ok || !data.redirect) {
        throw new Error(data.error || "Failed to save eye scan.");
      }
      window.location.href = data.redirect;
    } catch (err) {
      showStatus(err.message || "Error saving eye scan.", "danger");
    }
  }

  async function startScan() {
    if (!checkEnvironmentSupport()) return;

    // Reset state
    totalFrames = 0;
    faceFrames = 0;
    earSamples = [];
    earLeftSum = 0;
    earRightSum = 0;
    faceWidthSum = 0;
    brightnessSum = 0;
    brightnessSamples = 0;
    blinks = 0;
    longClosures = 0;
    isClosed = false;

    liveBlinksEl.textContent = "0";
    liveEarEl.textContent = "--";
    liveQualityEl.textContent = "0%";
    scanProgress.style.width = "0%";
    timerEl.textContent = `${SCAN_DURATION_SEC}s`;
    showStatus("Requesting camera permission and loading Face Mesh...", "info");

    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
        audio: false,
      });
      videoEl.srcObject = stream;
      await videoEl.play();

      if (!faceMesh) {
        faceMesh = new window.FaceMesh({
          locateFile: (file) =>
            `https://cdn.jsdelivr.net/npm/@mediapipe/face_mesh@0.4.1633559619/${file}`,
        });
        faceMesh.setOptions({
          maxNumFaces: 1,
          refineLandmarks: true,
          minDetectionConfidence: 0.5,
          minTrackingConfidence: 0.5,
        });
        faceMesh.onResults(onFaceMeshResults);
      }

      scanning = true;
      scanStartMs = performance.now();
      startBtn.disabled = true;
      stopBtn.disabled = false;
      showStatus("Scanning... Keep looking naturally at the screen for 30 seconds.", "success");

      timerInterval = setInterval(() => {
        const elapsed = (performance.now() - scanStartMs) / 1000;
        const remaining = Math.max(0, Math.ceil(SCAN_DURATION_SEC - elapsed));
        timerEl.textContent = `${remaining}s`;
        scanProgress.style.width = `${Math.min(100, (elapsed / SCAN_DURATION_SEC) * 100)}%`;
        if (elapsed >= SCAN_DURATION_SEC) {
          finishScan();
        }
      }, 200);

      let processingFrame = false;
      const processLoop = async () => {
        if (!scanning) return;
        if (!processingFrame && videoEl.readyState >= 2) {
          processingFrame = true;
          try {
            await faceMesh.send({ image: videoEl });
          } catch (err) {
            cleanupCamera();
            showStatus(
              "Needs internet connection to load MediaPipe Face Mesh models from CDN.",
              "danger"
            );
            return;
          } finally {
            processingFrame = false;
          }
        }
        rafId = requestAnimationFrame(processLoop);
      };
      rafId = requestAnimationFrame(processLoop);
    } catch (err) {
      cleanupCamera();
      showStatus(
        "Camera permission was denied or no webcam was found. Please allow camera access or use Eye Photo on mobile.",
        "danger"
      );
    }
  }

  startBtn.addEventListener("click", startScan);
  stopBtn.addEventListener("click", () => {
    cleanupCamera();
    overlayCtx.clearRect(0, 0, overlayEl.width, overlayEl.height);
    showStatus("Scan cancelled. Nothing was uploaded.", "warning");
  });

  checkEnvironmentSupport();
})();
