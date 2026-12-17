// The viewer: pick a floor plan, ask the server to trace it, then edit
// the walls on a canvas. Everything lives in the `state` object below.
// Nothing is saved anywhere, so reloading the page starts over.

const canvas = document.getElementById('canvas');
const ctx = canvas.getContext('2d');
const el = (id) => document.getElementById(id);

const COLOURS = { exterior: '#1a5fd0', interior: '#d22020', selected: '#f0a000', vertex: '#1a9a3a' };
const GRAB = 10; // how close (in screen pixels) a click must be to count as a hit

const state = {
  plan: null,         // name of the chosen floor plan
  pictures: {},       // original, cleaned, skeleton: the images that can be shown
  graph: null,        // { vertices: [...], edges: [...] } once traced
  width: 0,           // size of the original image; graph coordinates use it
  height: 0,
  view: 'original',   // which picture is on screen: original, cleaned, skeleton, walls
  selectedEdge: null, // the wall the user clicked, if any
  selectedVertex: null, // the corner the user clicked, if any
  dragging: null,     // the vertex being dragged, if any
  moved: false,       // whether the current drag has moved the corner yet
  drawing: false,     // true while the Draw wall tool is on
  drawFrom: null,     // the corner the next drawn wall starts from
  pointer: null,      // last pointer position, for the wall being drawn
  history: [],        // earlier copies of the graph, for Undo
};

// ---- start up: fill the model list and the gallery ----

async function start() {
  const info = await (await fetch('/api/plans')).json();

  for (const model of info.models) {
    const label = model === 'saved' ? 'saved result (no API call)' : `model: ${model}`;
    el('model').add(new Option(label, model));
  }

  fillGallery(info.plans);
}

// One button per picture in plans/. Returns the buttons by plan name.
function fillGallery(plans) {
  const buttons = {};
  el('gallery').replaceChildren();
  for (const plan of plans) {
    const button = document.createElement('button');
    const picture = document.createElement('img');
    picture.src = plan.image;
    picture.alt = '';
    button.append(picture, plan.name);
    button.onclick = () => choosePlan(plan, button);
    el('gallery').append(button);
    buttons[plan.name] = button;
  }
  return buttons;
}

// Send a picture from this computer to the server, which saves it in plans/.
el('add-plan').onchange = async () => {
  const file = el('add-plan').files[0];
  el('add-plan').value = '';
  if (!file) return;

  const response = await fetch(`/api/plans?name=${encodeURIComponent(file.name)}`, { method: 'POST', body: file });
  if (!response.ok) {
    setStatus(`Could not add the picture: ${(await response.json()).detail}`, true);
    return;
  }
  const added = await response.json();
  const info = await (await fetch('/api/plans')).json();
  const buttons = fillGallery(info.plans);
  buttons[added.name].scrollIntoView({ block: 'nearest' });
  choosePlan(added, buttons[added.name]);
};

async function choosePlan(plan, button) {
  for (const other of el('gallery').children) other.classList.remove('chosen');
  button.classList.add('chosen');

  state.plan = plan.name;
  state.pictures = { original: await loadImage(plan.image) };
  // An empty graph, so walls can be drawn by hand without tracing.
  resetGraph({ vertices: [], edges: [] });
  state.width = state.pictures.original.naturalWidth;
  state.height = state.pictures.original.naturalHeight;

  // Give the canvas the same shape as the image.
  canvas.height = Math.round(canvas.width * state.height / state.width);

  el('trace').disabled = false;
  el('download').disabled = false;
  el('save').disabled = false;

  // Walls saved earlier for this plan? Carry on from them.
  const saved = await fetch(`/api/plans/${encodeURIComponent(plan.name)}/walls`);
  if (saved.ok) {
    const walls = await saved.json();
    resetGraph({ vertices: walls.vertices, edges: walls.edges });
    showView('walls');
    return;
  }
  setStatus('Press Trace to find the walls, or open Walls and draw them yourself.');
  showView('original');
}

function loadImage(source) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = reject;
    image.src = source;
  });
}

// ---- ask the server to trace ----

el('trace').onclick = async () => {
  el('trace').disabled = true;
  setStatus('Tracing... a model call takes around ten seconds.');

  const response = await fetch('/api/trace', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ plan: state.plan, model: el('model').value }),
  });
  el('trace').disabled = false;

  if (!response.ok) {
    const problem = await response.json();
    setStatus(`Could not trace: ${problem.detail}`, true);
    return;
  }

  const result = await response.json();
  resetGraph(result.graph);
  state.pictures.cleaned = await loadImage(result.cleaned);
  state.pictures.skeleton = await loadImage(result.skeleton);
  showView('walls');
};

// ---- drawing ----

function resetGraph(graph) {
  state.graph = graph;
  state.history = [];
  state.drawing = false;
  clearSelection();
}

function clearSelection() {
  state.selectedEdge = null;
  state.selectedVertex = null;
  state.dragging = null;
  state.drawFrom = null;
}

function showView(view) {
  if (view !== 'walls' && state.drawing) stopDrawing();
  state.view = view;
  for (const button of el('views').children) {
    const name = button.dataset.view;
    button.classList.toggle('chosen', name === view);
    button.disabled = name === 'walls' ? !state.graph : !state.pictures[name];
  }
  draw();
}

for (const button of el('views').children) {
  button.onclick = () => showView(button.dataset.view);
}

// Graph coordinates are in image pixels. The canvas is a different size,
// so every position is multiplied by this before it is drawn.
function scale() {
  return canvas.width / state.width;
}

function draw() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!state.pictures.original) return;

  if (state.view !== 'walls') {
    ctx.drawImage(state.pictures[state.view], 0, 0, canvas.width, canvas.height);
    el('wall-tools').hidden = true;
    return;
  }

  // Walls view: the original plan, faded, with the traced walls on top.
  ctx.globalAlpha = 0.3;
  ctx.drawImage(state.pictures.original, 0, 0, canvas.width, canvas.height);
  ctx.globalAlpha = 1;

  const s = scale();
  const position = vertexLookup();
  ctx.lineCap = 'round';

  for (const edge of state.graph.edges) {
    const a = position[edge.from], b = position[edge.to];
    const selected = edge === state.selectedEdge;
    ctx.strokeStyle = selected ? COLOURS.selected : COLOURS[edge.type];
    ctx.lineWidth = selected ? 7 : 4;
    ctx.beginPath();
    ctx.moveTo(a.x * s, a.y * s);
    ctx.lineTo(b.x * s, b.y * s);
    ctx.stroke();
  }

  // The wall being drawn, from the last corner to the pointer.
  if (state.drawFrom && state.pointer) {
    ctx.strokeStyle = COLOURS.selected;
    ctx.lineWidth = 3;
    ctx.setLineDash([8, 6]);
    ctx.beginPath();
    ctx.moveTo(state.drawFrom.x * s, state.drawFrom.y * s);
    ctx.lineTo(state.pointer.x * s, state.pointer.y * s);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  const target = mergeTarget();
  for (const vertex of state.graph.vertices) {
    const marked = vertex === state.selectedVertex || vertex === state.drawFrom || vertex === target;
    ctx.fillStyle = marked ? COLOURS.selected : COLOURS.vertex;
    ctx.beginPath();
    ctx.arc(vertex.x * s, vertex.y * s, vertex === target ? 10 : marked ? 7 : 5, 0, Math.PI * 2);
    ctx.fill();
  }

  describeGraph();
}

function vertexLookup() {
  const lookup = {};
  for (const vertex of state.graph.vertices) lookup[vertex.id] = vertex;
  return lookup;
}

function describeGraph() {
  const edges = state.graph.edges;
  const exterior = edges.filter((edge) => edge.type === 'exterior').length;
  let text = `${state.graph.vertices.length} corners, ${edges.length} walls ` +
             `(${exterior} exterior, ${edges.length - exterior} interior).`;
  const open = edges.length > 0 && !exteriorIsClosed();
  if (open) text += ' The outer wall has a gap: check the blue walls.';
  if (state.drawing) {
    text = 'Drawing: click to place corners. Click a corner or a wall to join it. ' +
           'Click the last corner again, or press Esc, to finish.';
  }
  setStatus(text, open && !state.drawing);

  el('wall-tools').hidden = false;
  el('draw-wall').classList.toggle('chosen', state.drawing);
  el('undo').disabled = state.history.length === 0;
  el('switch-type').hidden = !state.selectedEdge;
  el('delete').hidden = !state.selectedEdge && !state.selectedVertex;
  el('delete').textContent = state.selectedEdge ? 'Delete wall' : 'Delete corner';
  let info = '';
  if (state.selectedEdge) info = `Selected: ${state.selectedEdge.type} wall`;
  if (state.selectedVertex) info = 'Selected: corner. Drag it onto another corner to merge them.';
  el('wall-info').textContent = info;
  canvas.style.cursor = state.drawing ? 'crosshair' : 'default';
}

// Same rule as the Python side: in a closed outline, every corner on an
// exterior wall has at least two exterior walls meeting at it.
function exteriorIsClosed() {
  const count = {};
  for (const edge of state.graph.edges) {
    if (edge.type !== 'exterior') continue;
    count[edge.from] = (count[edge.from] || 0) + 1;
    count[edge.to] = (count[edge.to] || 0) + 1;
  }
  const counts = Object.values(count);
  return counts.length > 0 && counts.every((n) => n >= 2);
}

function setStatus(text, warning = false) {
  el('status').textContent = text;
  el('status').classList.toggle('warning', warning);
}

// ---- editing with the mouse ----

// Where the pointer is, in image pixels.
function pointerPosition(event) {
  const box = canvas.getBoundingClientRect();
  const onCanvasX = (event.clientX - box.left) * (canvas.width / box.width);
  const onCanvasY = (event.clientY - box.top) * (canvas.height / box.height);
  return { x: onCanvasX / scale(), y: onCanvasY / scale() };
}

function distanceToSegment(p, a, b) {
  const dx = b.x - a.x, dy = b.y - a.y;
  if (dx === 0 && dy === 0) return Math.hypot(p.x - a.x, p.y - a.y);
  let t = ((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy);
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(p.x - (a.x + t * dx), p.y - (a.y + t * dy));
}

function reach() {
  return GRAB / scale(); // the grab distance, converted to image pixels
}

function vertexNear(p, except = null) {
  return state.graph.vertices.find(
    (v) => v !== except && Math.hypot(v.x - p.x, v.y - p.y) < reach()
  ) || null;
}

function edgeNear(p) {
  const position = vertexLookup();
  return state.graph.edges.find(
    (edge) => distanceToSegment(p, position[edge.from], position[edge.to]) < reach()
  ) || null;
}

// The corner the dragged corner would merge into if it were dropped now.
function mergeTarget() {
  return state.dragging && state.moved ? vertexNear(state.dragging, state.dragging) : null;
}

// ---- changing the graph ----

// Keep a copy of the graph before a change, so Undo can bring it back.
function remember() {
  state.history.push(JSON.stringify(state.graph));
  if (state.history.length > 100) state.history.shift();
}

function undo() {
  if (state.history.length === 0) return;
  state.graph = JSON.parse(state.history.pop());
  clearSelection();
  draw();
}

function nextId(list) {
  return list.reduce((highest, item) => Math.max(highest, item.id), -1) + 1;
}

function addVertex(p) {
  const vertex = { id: nextId(state.graph.vertices), x: p.x, y: p.y };
  state.graph.vertices.push(vertex);
  return vertex;
}

function addEdge(a, b, type) {
  const exists = state.graph.edges.some(
    (edge) => (edge.from === a.id && edge.to === b.id) || (edge.from === b.id && edge.to === a.id)
  );
  if (a === b || exists) return;
  state.graph.edges.push({ id: nextId(state.graph.edges), from: a.id, to: b.id, type });
}

// Put a new corner on a wall, at the point nearest to p, cutting the wall in two.
function splitEdge(edge, p) {
  const position = vertexLookup();
  const a = position[edge.from], b = position[edge.to];
  const dx = b.x - a.x, dy = b.y - a.y;
  const t = ((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy);
  const vertex = addVertex({ x: a.x + t * dx, y: a.y + t * dy });
  const end = edge.to;
  edge.to = vertex.id;
  state.graph.edges.push({ id: nextId(state.graph.edges), from: vertex.id, to: end, type: edge.type });
  return vertex;
}

// Move every wall of `gone` onto `kept`, then drop walls that became a
// point or a copy of another wall.
function mergeVertices(gone, kept) {
  const graph = state.graph;
  const seen = new Set();
  graph.edges = graph.edges.filter((edge) => {
    if (edge.from === gone.id) edge.from = kept.id;
    if (edge.to === gone.id) edge.to = kept.id;
    const key = `${Math.min(edge.from, edge.to)}-${Math.max(edge.from, edge.to)}`;
    if (edge.from === edge.to || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
  graph.vertices = graph.vertices.filter((vertex) => vertex !== gone);
}

// Remove corners that no wall uses any more.
function removeUnusedVertices() {
  const used = new Set(state.graph.edges.flatMap((edge) => [edge.from, edge.to]));
  state.graph.vertices = state.graph.vertices.filter((vertex) => used.has(vertex.id));
}

function deleteSelection() {
  const graph = state.graph;
  if (!state.selectedEdge && !state.selectedVertex) return;
  remember();
  if (state.selectedEdge) {
    graph.edges = graph.edges.filter((edge) => edge !== state.selectedEdge);
  } else {
    // A corner takes its walls with it.
    const id = state.selectedVertex.id;
    graph.edges = graph.edges.filter((edge) => edge.from !== id && edge.to !== id);
  }
  removeUnusedVertices();
  clearSelection();
  draw();
}

// ---- drawing a wall by hand ----

function stopDrawing() {
  state.drawing = false;
  state.drawFrom = null;
  removeUnusedVertices(); // a first corner that never got a wall
}

// One click while drawing: use the corner or wall under the pointer, or
// make a new corner, and join it to the corner before it.
function drawClick(p) {
  const before = JSON.stringify(state.graph);
  const existing = vertexNear(p);
  const wall = existing ? null : edgeNear(p);
  const vertex = existing || (wall ? splitEdge(wall, p) : addVertex(p));

  if (!state.drawFrom) {
    state.drawFrom = vertex;
  } else if (vertex === state.drawFrom) {
    state.drawFrom = null; // clicked the last corner again: this wall is finished
    removeUnusedVertices();
  } else {
    addEdge(state.drawFrom, vertex, 'interior');
    // Ending on something that was already there finishes the wall.
    state.drawFrom = existing || wall ? null : vertex;
  }
  if (JSON.stringify(state.graph) !== before) state.history.push(before);
}

// ---- the mouse and the keyboard ----

canvas.onpointerdown = (event) => {
  if (state.view !== 'walls') return;
  const p = pointerPosition(event);
  state.pointer = p;

  if (state.drawing) {
    drawClick(p);
    draw();
    return;
  }

  // A corner under the pointer? Select it and start dragging it.
  state.selectedVertex = vertexNear(p);
  state.dragging = state.selectedVertex;
  state.moved = false;
  state.selectedEdge = state.selectedVertex ? null : edgeNear(p);
  if (state.dragging) canvas.setPointerCapture(event.pointerId);
  draw();
};

canvas.onpointermove = (event) => {
  if (state.view !== 'walls') return;
  state.pointer = pointerPosition(event);
  if (state.dragging) {
    if (!state.moved) remember();
    state.moved = true;
    state.dragging.x = state.pointer.x;
    state.dragging.y = state.pointer.y;
    draw();
  } else if (state.drawFrom) {
    draw();
  }
};

canvas.onpointerup = () => {
  // Dropped on another corner: the two become one.
  const target = mergeTarget();
  if (target) {
    mergeVertices(state.dragging, target);
    state.selectedVertex = target;
  }
  state.dragging = null;
  if (state.view === 'walls') draw();
};

el('draw-wall').onclick = () => {
  if (state.drawing) {
    stopDrawing();
  } else {
    clearSelection();
    state.drawing = true;
  }
  draw();
};

el('undo').onclick = undo;
el('delete').onclick = deleteSelection;

el('switch-type').onclick = () => {
  remember();
  const edge = state.selectedEdge;
  edge.type = edge.type === 'exterior' ? 'interior' : 'exterior';
  draw();
};

document.onkeydown = (event) => {
  if (state.view !== 'walls') return;
  if (event.key === 'Escape') {
    if (state.drawFrom) { state.drawFrom = null; removeUnusedVertices(); }
    else if (state.drawing) stopDrawing();
    else clearSelection();
    draw();
  } else if (event.key === 'Delete' || event.key === 'Backspace') {
    event.preventDefault();
    deleteSelection();
  } else if (event.key.toLowerCase() === 'z' && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    undo();
  }
};

// ---- save and download ----

// The walls as they are on screen, in the file format.
function wallsDocument() {
  const round = (n) => Math.round(n * 10) / 10;
  return {
    image: { width: state.width, height: state.height },
    vertices: state.graph.vertices.map((v) => ({ id: v.id, x: round(v.x), y: round(v.y) })),
    edges: state.graph.edges,
  };
}

// Save keeps the walls with the plan, so picking it again carries on from here.
el('save').onclick = async () => {
  const response = await fetch(`/api/plans/${encodeURIComponent(state.plan)}/walls`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(wallsDocument()),
  });
  if (response.ok) setStatus(`Saved to ${(await response.json()).saved}.`);
  else setStatus('Could not save the walls.', true);
};

el('download').onclick = () => {
  const file = new Blob([JSON.stringify(wallsDocument(), null, 2)], { type: 'application/json' });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(file);
  link.download = `${state.plan}.walls.json`;
  link.click();
  URL.revokeObjectURL(link.href);
};

start();
