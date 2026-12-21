/* Offline renderer. Images and intersections are computed from native CT. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const entries = window.PAPYRUS_STUDIES;
  const methods = [
    ["thin", "Thin plate", "#ff998a", "Bending energy only"],
    ["geometric", "Geometric front", "#9fc5ff", "Before correction"],
    ["front", "Papyrus Front", "#46e2d7", "With learned correction"],
    ["reference", "Reference mesh", "#ffd16b", "Withheld from the solver"],
  ];
  const panels = ["ua", "ub", "xa", "xb"].map($);
  const modes = Array.from(document.querySelectorAll("button[data-mode]"));
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  let current, face, xy, serial = 0, frame = 0;
  const center = {u: [.5, .5], x: [.5, .5]};
  const status = (s, err = false) => {
    $("status").textContent = s;
    $("status").dataset.error = String(err);
  };
  if (!Array.isArray(entries) || !entries.length) {
    status("Missing catalog.js. Open index.html from the complete gallery folder.", true);
    return;
  }
  for (const id of ["a", "b"]) {
    for (const [key, name] of methods) $(id).add(new Option(name, key));
  }
  entries.forEach((e, i) => $("site").add(new Option((i+1)+" · "+e.title, String(i))));
  $("a").value = "geometric";
  $("b").value = "front";
  $("site").value = "0";

  function layout(el) {
    const top = el.id[0] === "u";
    const [w, h] = top ? current.pixels : [640, 400];
    const cw = el.clientWidth, ch = el.clientHeight;
    const scale = Math.min(cw/w, ch/h)*Number($("zoom").value);
    const [cx, cy] = center[el.id[0]];
    function offset(size, actual, mid) {
      return actual <= size ? (size-actual)/2 : clamp(size/2-mid*actual, size-actual, 0);
    }
    return {top, w, h, cw, ch, scale, dx: offset(cw, w*scale, cx), dy: offset(ch, h*scale, cy)};
  }
  function paths(ctx, segments, step, color, weight) {
    ctx.beginPath();
    for (const [ax, ay, bx, by] of segments) {
      ctx.moveTo(ax*step+.5, ay*step+.5);
      ctx.lineTo(bx*step+.5, by*step+.5);
    }
    ctx.lineCap = "round";
    ctx.lineWidth = weight;
    ctx.strokeStyle = color;
    ctx.stroke();
  }
  function scaleBar(ctx, um, scale, w, h) {
    const px = 1000*scale/um;
    const mm = [2, 1, .5, .2, .1, .05].find(n => n*px <= Math.min(120, w*.32)) || .05;
    const length = px*mm;
    ctx.fillStyle = "rgba(5,18,25,.91)";
    ctx.fillRect(6, h-43, Math.max(length+18, 76), 37);
    ctx.fillStyle = "#eff6fa";
    ctx.font = "12px system-ui";
    ctx.fillText(mm+" mm", 14, h-24);
    ctx.fillRect(14, h-17, length, 2);
  }
  function paint(el) {
    const {top, w, h, cw, ch, scale, dx, dy} = layout(el);
    if (cw < 1 || ch < 1) return;
    const key = $(el.id[1]).value;
    const k = methods.findIndex(x => x[0]===key);
    const slot = Number($("slice").value);
    const section = current.sections[slot];
    const channel = top ? "uv" : "xy";
    const ratio = Math.min(window.devicePixelRatio || 1, 2.5);
    const ctx = el.getContext("2d");
    el.width = Math.floor(cw*ratio);
    el.height = Math.floor(ch*ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    if (!face || !xy) return;
    ctx.save();
    ctx.translate(dx, dy);
    ctx.scale(scale, scale);
    ctx.beginPath();
    ctx.rect(0, 0, w, h);
    ctx.clip();
    ctx.imageSmoothingQuality = "high";
    if (top) ctx.drawImage(face, w*(k%2), h*Math.floor(k/2), w, h, 0, 0, w, h);
    else ctx.drawImage(xy, 0, slot*h, w, h, 0, 0, w, h);
    if (!top && $("reference").checked && key!=="reference") {
      paths(ctx, section.paths.reference.xy, 1, "#0a171e", 4.5/scale);
      paths(ctx, section.paths.reference.xy, 1, methods[3][2], 2.5/scale);
    }
    if ($("lines").checked) {
      const seg = section.paths[key][channel];
      paths(ctx, seg, top ? 5 : 1, "#06131a", 3.3/scale);
      paths(ctx, seg, top ? 5 : 1, methods[k][2], 1.75/scale);
    }
    ctx.restore();
    if (!top && !section.paths[key].xy.length && $("lines").checked) {
      ctx.fillStyle = "#0a171e";
      ctx.fillRect(4,4, Math.min(cw-8,190),26);
      ctx.font = "12px system-ui";
      ctx.fillStyle = methods[k][2];
      ctx.fillText("Trace outside crop",12,22);
    }
    scaleBar(ctx, current.pitch_um*(top ? 5.07/5 : 1), scale, cw, ch);
  }
  function redraw() {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      if (!current) return;
      $("amount").textContent = Number($("zoom").value).toFixed(1)+"×";
      const [x,y,z] = current.sections[Number($("slice").value)].origin;
      $("section").textContent = "z "+z+" · x "+x+"–"+(x+639)+" · y "+y+"–"+(y+399);
      for (const [id, card] of [["a", "left"], ["b", "right"]]) {
        const meta = methods.find(s => s[0]===$(id).value);
        $(card).style.setProperty("--color", meta[2]);
        $(card).querySelector("span").textContent = meta[3];
      }
      panels.forEach(paint);
    });
  }
  function reset() {
    $("zoom").value = "1";
    for (const key of ["u","x"]) center[key] = [.5, .5];
    redraw();
  }
  async function change(i) {
    const token = ++serial;
    const idx = (i+entries.length)%entries.length;
    current = entries[idx];
    $("site").value = String(idx);
    $("title").textContent = current.title;
    $("static").href = current.id+"-comparison.jpg";
    const size = current.sections[0].bounds.map(d => ((d-1)*5.07*current.pitch_um/1000).toFixed(1));
    $("extent").textContent = size.join(" × ")+" mm nominal";
    const label = current.id==="w059-L2" ? "Failure on a reserved extension" : "Reserved benchmark region";
    $("meta").textContent = (current.code==="0139" ? label : "Transfer check against a public mesh")
      +" · "+current.pitch_um.toFixed(3)+" µm per voxel";
    face = xy = null;
    reset();
    status("Loading local images…");
    const images = [new Image(),new Image()];
    images[0].src = current.id+"-surfaces.jpg";
    images[1].src = current.id+"-sections.png";
    try {
      await Promise.all(images.map(im => im.decode()));
      if (token!==serial) return;
      if (images[0].naturalWidth!==2*current.pixels[0] || images[0].naturalHeight!==2*current.pixels[1]
          || images[1].naturalWidth!==640 || images[1].naturalHeight!==800) throw Error("Mismatched image size");
      [face,xy] = images;
      status("Drag to pan both views in a row. The lower panels share physical coordinates. The upper panels can slide along the sheet.");
      redraw();
    } catch {
      if (token===serial) status("Cannot open the image pair. Keep every file in the gallery together.", true);
    }
  }
  for (const el of panels) {
    let drag = null;
    const group = el.id[0];
    function pan(x, y) {
      const {w,h,scale,cw,ch} = layout(el);
      function shift(value, delta, p, screen) {
        const edge = Math.min(.5, screen/(2*p));
        return clamp(value+delta/p,edge,1-edge);
      }
      center[group] = [shift(center[group][0],x,w*scale,cw),shift(center[group][1],y,h*scale,ch)];
      redraw();
    }
    el.addEventListener("pointerdown", e => {
      if (e.button!==0 || drag) return;
      el.setPointerCapture(e.pointerId);
      drag = [e.clientX,e.clientY,e.pointerId];
      el.classList.add("drag");
    });
    el.addEventListener("pointermove", e => {
      if (!drag || e.pointerId!==drag[2]) return;
      pan(drag[0]-e.clientX,drag[1]-e.clientY);
      drag = [e.clientX,e.clientY,e.pointerId];
    });
    el.addEventListener("lostpointercapture", () => {drag = null; el.classList.remove("drag");});
    el.addEventListener("keydown", e => {
      const dist = {ArrowUp:[0,-42],ArrowDown:[0,42],ArrowLeft:[-42,0],ArrowRight:[42,0]}[e.key];
      if (dist) { e.preventDefault(); pan(...dist); }
    });
    el.addEventListener("dblclick", reset);
  }
  for (const id of ["a","b","lines","reference","zoom","slice"]) $(id).addEventListener("input",redraw);
  $("site").addEventListener("change", () => change(Number($("site").value)));
  $("next").addEventListener("click", () => change(Number($("site").value)+1));
  $("prev").addEventListener("click", () => change(Number($("site").value)-1));
  $("reset").addEventListener("click", reset);
  for (const mode of modes) mode.addEventListener("click", () => {
    $("study").dataset.mode = mode.dataset.mode;
    for (const button of modes) button.setAttribute("aria-pressed", String(mode===button));
    redraw();
  });
  window.addEventListener("resize",redraw);
  change(0);
})();
