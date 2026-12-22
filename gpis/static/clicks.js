(function () {
  const cfg = window.GPIS;
  const canvas = document.getElementById("canvas");
  const ctx = canvas.getContext("2d");
  const status = document.getElementById("status");
  const errorBox = document.getElementById("error");
  const img = new Image();
  let clicks = [];

  function draw() {
    ctx.drawImage(img, 0, 0);
    clicks.forEach((c, i) => {
      ctx.beginPath();
      ctx.arc(c.x, c.y, 11, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(255, 64, 64, 0.85)";
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#fff";
      ctx.stroke();
      if (cfg.showNumbers) {
        ctx.fillStyle = "#fff";
        ctx.font = "bold 12px sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(String(i + 1), c.x, c.y);
      }
    });
    status.textContent = clicks.length + (clicks.length === 1 ? " click" : " clicks");
  }

  img.onload = function () {
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    draw();
  };
  img.src = cfg.imageUrl;

  canvas.addEventListener("click", function (e) {
    if (clicks.length >= cfg.maxClicks) return;
    const r = canvas.getBoundingClientRect();
    // Convert from displayed size to the image's own pixel grid.
    const x = (e.clientX - r.left) * (canvas.width / r.width);
    const y = (e.clientY - r.top) * (canvas.height / r.height);
    clicks.push({ x: x, y: y });
    draw();
  });

  document.getElementById("undo").onclick = function () { clicks.pop(); draw(); };
  document.getElementById("clear").onclick = function () { clicks = []; draw(); };

  document.getElementById("submit").onclick = async function () {
    errorBox.hidden = true;
    if (clicks.length < cfg.minClicks) {
      errorBox.textContent = "Click at least " + cfg.minClicks + " regions.";
      errorBox.hidden = false;
      return;
    }
    const res = await fetch(cfg.submitUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clicks: clicks })
    });
    const data = await res.json();
    if (data.ok) {
      window.location = data.redirect;
    } else {
      errorBox.textContent = data.error;
      errorBox.hidden = false;
      clicks = [];
      draw();
    }
  };
})();
