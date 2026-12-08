/**
 * SightSathi AI - Eye Photo Analysis (Phone Camera / Gallery)
 * Resizes image to max 800px in the browser, runs MediaPipe Face Mesh in
 * staticImageMode, computes openness, symmetry, sclera redness vs cheek skin,
 * brightness and face width, then uploads JPEG + metrics to /api/eyephoto.
 */

(function () {
  const MAX_SIDE = 800;
  const RIGHT_EYE = [33, 160, 158, 133, 153, 144];
  const LEFT_EYE = [362, 385, 387, 263, 373, 380];

  const cameraInput = document.getElementById("cameraInput");
  const galleryInput = document.getElementById("galleryInput");
  const analyzeBtn = document.getElementById("analyzePhotoBtn");
  const previewCanvas = document.getElementById("photoCanvas");
  const previewWrap = document.getElementById("photoPreviewWrap");
  const statusBox = document.getElementById("photoStatus");
  const cdnNotice = document.getElementById("photoCdnNotice");

  if (!previewCanvas || !analyzeBtn) return;

  const ctx = previewCanvas.getContext("2d", { willReadFrequently: true });
  let selectedLoaded = false;

  function showStatus(msg, level = "info") {
    statusBox.textContent = msg;
    statusBox.className = `flash flash-${level}`;
    statusBox.style.display = "block";
  }

  if (typeof window.FaceMesh === "undefined" && cdnNotice) {
    cdnNotice.style.display = "block";
    cdnNotice.innerHTML =
      "<strong>Needs Internet:</strong> MediaPipe Face Mesh models load from CDN. Please check your internet connection and reload.";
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

  function samplePatchRedExcess(imgData, w, h, cx, cy, radius) {
    const x0 = Math.max(0, Math.floor(cx - radius));
    const x1 = Math.min(w - 1, Math.ceil(cx + radius));
    const y0 = Math.max(0, Math.floor(cy - radius));
    const y1 = Math.min(h - 1, Math.ceil(cy + radius));
    let totalExcess = 0;
    let count = 0;

    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const i = (y * w + x) * 4;
        const r = imgData[i];
        const g = imgData[i + 1];
        const b = imgData[i + 2];
        // Red excess relative to green/blue channels
        totalExcess += r - (g + b) / 2.0;
        count += 1;
      }
    }
    return count > 0 ? totalExcess / count : 0;
  }

  function computeRednessIndex(landmarks, imgData, w, h) {
    // Sclera region approximation: midpoints between eye corners and upper/lower lids
    const rightScleraX = ((landmarks[33].x + landmarks[133].x) / 2.0) * w;
    const rightScleraY = ((landmarks[159].y + landmarks[145].y) / 2.0) * h;
    const leftScleraX = ((landmarks[362].x + landmarks[263].x) / 2.0) * w;
    const leftScleraY = ((landmarks[386].y + landmarks[374].y) / 2.0) * h;

    // Cheek skin reference landmarks below each eye (118 right cheek, 347 left cheek)
    const rightCheekX = landmarks[118].x * w;
    const rightCheekY = landmarks[118].y * h;
    const leftCheekX = landmarks[347].x * w;
    const leftCheekY = landmarks[347].y * h;

    const rEye = Math.max(2, Math.round(w * 0.008));
    const rCheek = Math.max(4, Math.round(w * 0.018));

    const scleraExcess =
      (samplePatchRedExcess(imgData, w, h, rightScleraX, rightScleraY, rEye) +
        samplePatchRedExcess(imgData, w, h, leftScleraX, leftScleraY, rEye)) /
      2.0;

    const cheekExcess =
      (samplePatchRedExcess(imgData, w, h, rightCheekX, rightCheekY, rCheek) +
        samplePatchRedExcess(imgData, w, h, leftCheekX, leftCheekY, rCheek)) /
      2.0;

    // Relative redness scaled to 0..100
    const diff = scleraExcess - cheekExcess * 0.6;
    return Math.min(100, Math.max(0, Number(((diff + 15) * 1.4).toFixed(1))));
  }

  function computeAverageBrightness(imgData) {
    let sum = 0;
    const pixels = imgData.length / 4;
    for (let i = 0; i < imgData.length; i += 4) {
      sum += 0.299 * imgData[i] + 0.587 * imgData[i + 1] + 0.114 * imgData[i + 2];
    }
    return pixels > 0 ? sum / pixels : 128;
  }

  function handleFileSelected(file) {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      const img = new Image();
      img.onload = () => {
        const scale = Math.min(1, MAX_SIDE / Math.max(img.width, img.height));
        const targetW = Math.max(1, Math.round(img.width * scale));
        const targetH = Math.max(1, Math.round(img.height * scale));
        previewCanvas.width = targetW;
        previewCanvas.height = targetH;
        ctx.drawImage(img, 0, 0, targetW, targetH);

        previewWrap.style.display = "block";
        analyzeBtn.disabled = false;
        selectedLoaded = true;
        showStatus("Photo ready (resized to max 800px). Click 'Analyze & Save Photo' to continue.", "info");
      };
      img.onerror = () => {
        showStatus("Could not decode the selected image file.", "danger");
      };
      img.src = ev.target.result;
    };
    reader.readAsDataURL(file);
  }

  if (cameraInput) {
    cameraInput.addEventListener("change", (e) => handleFileSelected(e.target.files[0]));
  }
  if (galleryInput) {
    galleryInput.addEventListener("change", (e) => handleFileSelected(e.target.files[0]));
  }

  async function runStaticFaceMesh(canvas) {
    if (typeof window.FaceMesh === "undefined") {
      throw new Error("Needs internet connection to load MediaPipe Face Mesh models from CDN.");
    }
    return new Promise((resolve, reject) => {
      const fm = new window.FaceMesh({
        locateFile: (file) =>
          `https://cdn.jsdelivr.net/npm/@mediapipe/face_mesh@0.4.1633559619/${file}`,
      });
      fm.setOptions({
        staticImageMode: true,
        maxNumFaces: 1,
        refineLandmarks: true,
        minDetectionConfidence: 0.5,
      });
      fm.onResults((results) => resolve(results));
      fm.send({ image: canvas }).catch(() =>
        reject(new Error("Needs internet connection to load MediaPipe Face Mesh models from CDN."))
      );
    });
  }

  analyzeBtn.addEventListener("click", async () => {
    if (!selectedLoaded) return;
    analyzeBtn.disabled = true;
    showStatus("Running MediaPipe Face Mesh on your photo...", "info");

    try {
      const results = await runStaticFaceMesh(previewCanvas);
      const faces = results.multiFaceLandmarks || [];
      if (faces.length === 0) {
        showStatus(
          "No face was clearly detected. Please try a well-lit, front-facing photo looking at the camera.",
          "warning"
        );
        analyzeBtn.disabled = false;
        return;
      }

      const lm = faces[0];
      const w = previewCanvas.width;
      const h = previewCanvas.height;
      const imgData = ctx.getImageData(0, 0, w, h).data;

      const earRight = computeEAR(lm, RIGHT_EYE);
      const earLeft = computeEAR(lm, LEFT_EYE);
      const maxEar = Math.max(earLeft, earRight, 0.001);
      const asym = (Math.abs(earLeft - earRight) / maxEar) * 100.0;
      const redness = computeRednessIndex(lm, imgData, w, h);
      const brightness = computeAverageBrightness(imgData);
      const faceWidth = Math.abs(lm[454].x - lm[234].x) * 100.0;

      showStatus("Uploading JPEG and metrics securely...", "info");

      const blob = await new Promise((resolve) =>
        previewCanvas.toBlob(resolve, "image/jpeg", 0.9)
      );
      if (!blob) {
        throw new Error("Failed to encode JPEG image.");
      }

      const formData = new FormData();
      formData.append("photo", blob, "eye_photo.jpg");
      formData.append("ear_left", earLeft.toFixed(3));
      formData.append("ear_right", earRight.toFixed(3));
      formData.append("asym", asym.toFixed(1));
      formData.append("redness", redness.toFixed(1));
      formData.append("brightness", brightness.toFixed(1));
      formData.append("face_width", faceWidth.toFixed(1));

      const response = await fetch("/api/eyephoto", {
        method: "POST",
        body: formData,
      });
      const data = await response.json();
      if (!response.ok || !data.redirect) {
        throw new Error(data.error || "Upload failed.");
      }
      window.location.href = data.redirect;
    } catch (err) {
      showStatus(err.message || "Could not analyze photo.", "danger");
      analyzeBtn.disabled = false;
    }
  });
})();
