// Run with node --test tools/tour.test.mjs. Simulated callbacks test the
// scheduler on arbitrary displays without claiming to measure a real GPU.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";

const read = file => readFileSync(new URL("../" + file, import.meta.url), "utf8");
const story = read("story.js");
const ids = [...read("index.html").matchAll(/<section id="([^"]+)"/g)].map(m => m[1]);

function setup(reduce = false) {
  let now = 0, frame, timer, position, updates = 0;
  function node() {
    const elements = new Map();
    return Object.assign(new EventTarget(), {
      classList: {toggle(){}, add(){}, remove(){}, contains(){return false;}}, style: {}, dataset: {}, children: [],
      closest(){return null;}, contains(){return false;},
      setAttribute(){}, removeAttribute(){}, toggleAttribute(){}, querySelectorAll: () => [],
      querySelector(key) {
        if (!elements.has(key)) elements.set(key, node());
        return elements.get(key);
      }
    });
  }
  const sections = ids.map((id, i) => Object.assign(node(), {id, offsetTop: i * 720}));
  const links = ids.map(id => Object.assign(node(), {hash: "#" + id}));
  const document = Object.assign(node(), {documentElement: node()});
  document.documentElement.scrollHeight = ids.length * 720;
  document.querySelectorAll = s => s === "main section" ? sections : s.startsWith("a[") ? links : [];
  document.querySelector(".chapters").querySelectorAll = () => links;
  const window = Object.assign(node(), {scrollY: 0, innerHeight: 720, scrollTo({top}) { this.scrollY = top; }});
  runInNewContext(story, {
    document, window, location: {search: ""}, URLSearchParams,
    createStudio: () => ({resize(){}, render(p){position = p; updates++;}}),
    createSoundscape: () => ({chapter(){}, sweep(){}}),
    matchMedia: () => Object.assign(node(), {matches: reduce}),
    performance: {now: () => now},
    requestAnimationFrame(fn) { assert.ok(!frame); return frame = fn; },
    cancelAnimationFrame() { frame = null; },
    setTimeout(fn, ms) { assert.ok(!timer); return timer = {fn, at: now + ms}; },
    clearTimeout() { timer = null; }
  }, {filename: "story.js"});
  const tour = document.querySelector(".tour");
  return {
    click: () => tour.dispatchEvent(new Event("click")),
    motion: () => document.querySelector(".motion").dispatchEvent(new Event("click")),
    key: key => document.dispatchEvent(Object.assign(new Event("keydown"), {key})),
    link: i => links[i].dispatchEvent(Object.assign(new Event("click"), {button: 0})),
    scroll(i) { window.scrollY = 720*i; window.dispatchEvent(new Event("scroll")); },
    position: () => position,
    page: () => Number(document.querySelector(".number").textContent),
    label: () => tour.querySelector("span").textContent,
    // Deliver timers and animation callbacks in chronological order. The
    // default 10 ms steps hit both the 1190 ms and 15000 ms boundaries.
    wait(ms, hz = 100) {
      const start = now, before = updates;
      for (let i = 1; ; i++) {
        const next = start + Math.round(i * 10000 / hz) / 10;
        const end = Math.min(next, start + ms);
        while (timer && timer.at <= end) {
          const {at, fn} = timer;
          timer = null;
          now = at;
          fn();
        }
        now = end;
        if (next > end) break;
        if (frame) {
          const fn = frame;
          frame = null;
          fn(now);
        }
      }
      return updates - before;
    }
  };
}

for (const hz of [60,90,120,144,165,240]) {
  test(`continuous scene and transition updates at ${hz} Hz`, () => {
    const tour = setup();
    // Establish a previous frame at the left edge of the measured interval.
    tour.wait(1000,hz);
    tour.key("ArrowDown");
    const fps = tour.wait(5000,hz) / 5;
    assert.equal(fps, Math.min(hz,120));
    assert.equal(tour.page(), 2);
  });
}

for (const reduced of [false, true]) {
  test(`every page gets 15 seconds, reduced motion ${reduced}`, () => {
    const tour = setup(reduced);
    tour.click();
    for (let page = 1; page <= ids.length; page++) {
      tour.wait(14999);
      assert.equal(tour.page(), page);
      assert.equal(tour.position(), page-1);
      assert.equal(tour.label(), "Pause");
      tour.wait(1);
      if (page < ids.length && !reduced) {
        tour.wait(1180);
        assert.ok(tour.position() > page-1 && tour.position() < page);
        tour.wait(10);
        assert.equal(tour.position(), page);
      }
    }
    assert.equal(tour.label(), "Replay tour");
    tour.click();
    if (!reduced) tour.wait(1190);
    assert.equal(tour.page(), 1);
  });
}

test("pause preserves remaining reading time", () => {
  const tour = setup(true);
  tour.click();
  tour.wait(6100);
  tour.click();
  tour.wait(39000);
  assert.equal(tour.label(), "Resume");
  tour.click();
  tour.wait(8899);
  assert.equal(tour.page(), 1);
  tour.wait(1);
  assert.equal(tour.page(), 2);
});

test("links, scrolling, and keyboard navigation interrupt the tour", () => {
  const tour = setup();
  tour.click();
  tour.link(5);
  tour.wait(1190);
  assert.equal(tour.page(), 6);
  assert.equal(tour.label(), "Play tour");
  tour.scroll(3);
  tour.wait(2000);
  assert.equal(tour.page(), 4);
  tour.key("End");
  tour.wait(1190);
  assert.equal(tour.page(), ids.length);
  tour.key("Home");
  tour.wait(1190);
  assert.equal(tour.page(), 1);
});

test("reduced motion stops the continuous loop and skips transitions", () => {
  const tour = setup(true);
  tour.key("PageDown");
  assert.equal(tour.page(), 2);
  assert.equal(tour.wait(1000), 0);
  tour.motion();
  assert.equal(tour.wait(1000), 100);
  tour.motion();
  assert.equal(tour.wait(1000), 0);
});
