// Sponsors breadboard on the landing page (section#sponsors, event/sponsors-board.html).
// Every sponsor in window.SPONSORS_DATA (sponsors-data.js) becomes a DIP chip on a long
// breadboard, wired to the next chip through an LED. The stage is pinned with
// position: sticky while the page scrolls natively; the scroll progress through the
// section slides the board sideways and lights each LED as it comes into view.
// Styles: styles/scss/_sponsors-board.scss.
(function () {
    "use strict";

    const root = document.getElementById("sponsors");
    if (!root || !root.classList.contains("sponsorsBoard")) return;

    const find = (name) => root.querySelector(".sponsorsBoard-" + name);
    const rig = find("rig");
    const stage = find("stage");
    const head = find("head");
    const list = find("list");
    const bench = find("bench");
    const track = find("track");
    const svg = find("svg");
    const position = find("position");
    const toggle = find("switch");
    if (![rig, stage, head, list, bench, track, svg, position, toggle].every(Boolean))
        return;

    /* ---------- data ---------- */
    const DEFAULT_PINS = 16; // pins per side, i.e. DIP-32
    const staticUrl = root.dataset.base;
    const assetUrl = (path) =>
        /^([a-z][a-z0-9+.-]*:|\/)/i.test(path) ? path : staticUrl + path;
    const pinsOf = (value, fallback) => {
        const n = Math.round(Number(value));
        return n >= 4 && n <= 30 ? n : fallback;
    };
    const data = Array.isArray(window.SPONSORS_DATA) ? window.SPONSORS_DATA : [];
    const SPONSORS = data
        .filter((s) => s && s.name)
        .map((s) => ({
            name: String(s.name),
            url: s.website ? String(s.website) : "",
            logo: s.logo ? assetUrl(String(s.logo)) : "",
            pins: pinsOf(s.pins, DEFAULT_PINS),
            etch: s.etch || false,
        }));
    if (!SPONSORS.length) return;

    const GOLD = { c: "#ffc344", d: "#a45b0d" };
    const ICE = { c: "#75f1ff", d: "#075188" };
    const LED_COLORS = [ICE, GOLD];

    /* ---------- geometry (all in breadboard pitches: 1 = 2.54 mm) ---------- */
    const U = 10; // SVG units per pitch
    const H = 23.4; // board height
    // Only the rows used by legs and wires need coordinates.
    const R = {
        a: 4.2,
        f: 9.2,
        g: 10.2,
        h: 13.2,
        i: 14.2,
        m: 18.2,
        n: 19.2,
    };
    const RAIL = { tm: 1.2, tp: 2.2, bm: 21.2, bp: 22.2 };
    const TRENCH = 11.7;

    const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
    const X = (g) => 1 + g;
    const P = (g, y) => [X(g), y];
    const railOK = (g) => g % 6 !== 5;
    const fx = (v) => +(v * U).toFixed(2);
    const esc = (s) =>
        String(s).replace(
            /[&<>"]/g,
            (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch])
        );

    /* ---------- place parts ---------- */
    const chips = [];
    const leds = [];
    const wires = [];
    function clean(pts) {
        const out = [];
        for (const p of pts) {
            const q = out[out.length - 1];
            if (q && Math.abs(q[0] - p[0]) < 1e-6 && Math.abs(q[1] - p[1]) < 1e-6)
                continue;
            out.push(p.slice());
        }
        for (let i = out.length - 2; i > 0; i--) {
            const a = out[i - 1];
            const b = out[i];
            const c = out[i + 1];
            const vx = Math.abs(a[0] - b[0]) < 1e-6 && Math.abs(b[0] - c[0]) < 1e-6;
            const hz = Math.abs(a[1] - b[1]) < 1e-6 && Math.abs(b[1] - c[1]) < 1e-6;
            if (vx || hz) out.splice(i, 1);
        }
        return out;
    }
    function W(pts, kind, o = {}) {
        const w = Object.assign(
            { id: "sb-w" + wires.length, pts: clean(pts), kind },
            o
        );
        wires.push(w);
        return w;
    }
    function strap(col, fromY, railY, kind, lane) {
        if (railOK(col)) return W([P(col, fromY), P(col, railY)], kind);
        const rc = railOK(col - 1) ? col - 1 : col + 1;
        return W([P(col, fromY), [X(col), lane], [X(rc), lane], P(rc, railY)], kind);
    }

    // power-indicator LED sits bottom-left, fed straight from the + rail
    const pwr = { L: 4, side: "bottom", color: GOLD, in: [], out: [] };
    leds.push(pwr);

    let cur = 9;
    SPONSORS.forEach((s, i) => {
        const side = i % 2 ? "bottom" : "top";
        const start = cur;
        const end = start + s.pins - 1;
        chips.push(Object.assign({}, s, { i, side, start, end }));
        if (i < SPONSORS.length - 1) {
            leds.push({
                L: end + 4,
                side,
                color: LED_COLORS[i % LED_COLORS.length],
                chip: i,
                in: [],
                out: [],
            });
        }
        cur = end + 3;
    });

    // power entry: bench supply leads into the bottom rails, then bridged to the top rails.
    // The leads start far left of the viewBox (the SVG overflows visibly) so they still
    // run in from off-screen when a wide page puts the board's left edge mid-screen.
    const LEAD_X = -90;
    W([[LEAD_X, RAIL.bp], P(0, RAIL.bp)], "power", { cable: true, offboard: true });
    W([[LEAD_X, RAIL.bm], P(1, RAIL.bm)], "ground", { cable: true, offboard: true });
    W([P(2, RAIL.bp), P(2, RAIL.tp)], "power");
    W([P(3, RAIL.bm), P(3, RAIL.tm)], "ground");

    // PWR LED: anode strap from + rail, cathode out to the first chip
    pwr.in.push(W([P(pwr.L, R.n), P(pwr.L, RAIL.bp)], "power"));
    {
        const s1 = chips[0].start - 1;
        pwr.out.push(
            W(
                [P(pwr.L + 1, R.n), [X(pwr.L + 1), 20.05], [X(s1), 20.05], P(s1, R.g)],
                "signal"
            )
        );
    }

    // rail straps for each part
    chips.forEach((c) => {
        if (c.side === "top") strap(c.start - 2, R.a, RAIL.tp, "power", 3.2);
        else strap(c.start - 2, R.n, RAIL.bm, "ground", 20.25);
    });

    // chip -> LED -> next chip
    leds.slice(1).forEach((l) => {
        const c = chips[l.chip];
        const n = chips[l.chip + 1];
        const L = l.L;
        const s1 = n.start - 1;
        if (l.side === "top") {
            l.in.push(
                W(
                    [
                        P(c.end + 1, R.f),
                        [X(c.end + 1), TRENCH],
                        [X(L), TRENCH],
                        P(L, R.g),
                    ],
                    "signal"
                )
            );
            l.out.push(
                W(
                    [P(L + 1, R.g), [X(L + 1), 12.65], [X(s1), 12.65], P(s1, R.i)],
                    "signal"
                )
            );
        } else {
            l.in.push(
                W(
                    [
                        P(c.end + 1, R.i),
                        [X(c.end + 1), 20.05],
                        [X(L), 20.05],
                        P(L, R.n),
                    ],
                    "signal"
                )
            );
            // Route around the LED on the return to the top strip.
            const vx = L + 3;
            l.out.push(
                W(
                    [
                        P(L + 1, R.n),
                        [X(L + 1), 20.05],
                        [X(vx), 20.05],
                        [X(vx), TRENCH],
                        [X(s1), TRENCH],
                        P(s1, R.g),
                    ],
                    "signal"
                )
            );
        }
    });

    const lastChip = chips[chips.length - 1];
    const boardWidth = X(lastChip.end) + 3;
    const VB = { x: -11, y: -1.2, w: boardWidth + 12, h: H + 2.6 };

    /* ---------- SVG builders ---------- */
    function rpath(pts, r = 0.55) {
        let d = `M${fx(pts[0][0])} ${fx(pts[0][1])}`;
        for (let i = 1; i < pts.length - 1; i++) {
            const [x0, y0] = pts[i - 1];
            const [x1, y1] = pts[i];
            const [x2, y2] = pts[i + 1];
            const l1 = Math.hypot(x1 - x0, y1 - y0);
            const l2 = Math.hypot(x2 - x1, y2 - y1);
            const rr = Math.min(r, l1 / 2, l2 / 2);
            const ax = x1 - ((x1 - x0) / l1) * rr;
            const ay = y1 - ((y1 - y0) / l1) * rr;
            const bx = x1 + ((x2 - x1) / l2) * rr;
            const by = y1 + ((y2 - y1) / l2) * rr;
            d += ` L${fx(ax)} ${fx(ay)} Q${fx(x1)} ${fx(y1)} ${fx(bx)} ${fx(by)}`;
        }
        const l = pts[pts.length - 1];
        return d + ` L${fx(l[0])} ${fx(l[1])}`;
    }
    function trim(pts, a, b) {
        const p = pts.map((q) => q.slice());
        const mv = (i, j, t) => {
            const dx = p[j][0] - p[i][0];
            const dy = p[j][1] - p[i][1];
            const l = Math.hypot(dx, dy) || 1;
            const tt = Math.min(t, l * 0.45);
            p[i][0] += (dx / l) * tt;
            p[i][1] += (dy / l) * tt;
        };
        if (a) mv(0, 1, a);
        if (b) mv(p.length - 1, p.length - 2, b);
        return p;
    }

    function boardSVG() {
        // The four rails and the two terminal strips share one socket pitch.
        const width = fx(boardWidth);
        const strips = [R.a, R.h].map(
            (y) =>
                `<rect x="6" y="${fx(y - 0.5)}" width="${
                    width - 12
                }" height="70" fill="url(#sb-holes)"/>`
        );
        const rails = [0, 200].map(
            (y) => `
            <g transform="translate(0 ${y})">
                <rect x="15" y="7" width="${
                    width - 30
                }" height="20" fill="url(#sb-rail-holes)"/>
                <path d="M15 5H${width - 15}M7 12h5m${
                width - 24
            } 0h5" stroke="#bcefff"/>
                <path d="M15 29H${width - 15}M7 22h5m-2.5 -2.5v5M${
                width - 12
            } 22h5m-2.5 -2.5v5" stroke="#ffcf56"/>
            </g>`
        );
        return `
            <rect width="${width}" height="${fx(H)}" y="10" rx="12" fill="#103e78"/>
            <rect width="${width}" height="${fx(H)}" y="5" rx="12" fill="#1666af"/>
            <rect class="sb-face" width="${width}" height="${fx(H)}" rx="12"/>
            <rect x="3" y="2" width="${
                width - 6
            }" height="229" rx="10" stroke="#a9e4ff" stroke-width=".8" fill="none"/>
            <rect x="5" y="33" width="${
                width - 10
            }" height="168" rx="6" fill="url(#sb-field)"/>
            <rect x="6" y="${fx(TRENCH - 0.45)}" width="${
            width - 12
        }" height="9" rx="4.5" fill="#125491" stroke="#8cdbff" stroke-width=".8"/>
            ${strips.join("")}
            <g fill="none" stroke-linecap="round" stroke-width="1.6">${rails.join(
                ""
            )}</g>`;
    }

    function wireSVG(w) {
        const endTrim = 0.42;
        const body = trim(w.pts, w.offboard ? 0 : endTrim, endTrim);
        const d = rpath(body);
        const a = w.pts[0];
        const a2 = body[0];
        const b = w.pts[w.pts.length - 1];
        const b2 = body[body.length - 1];
        let metal = `M${fx(b[0])} ${fx(b[1])}L${fx(b2[0])} ${fx(b2[1])}`;
        if (!w.offboard)
            metal = `M${fx(a[0])} ${fx(a[1])}L${fx(a2[0])} ${fx(a2[1])}` + metal;
        const caps = (w.offboard ? [b] : [a, b])
            .map(
                (p) =>
                    `<circle class="sb-w-cap" cx="${fx(p[0])}" cy="${fx(
                        p[1]
                    )}" r="1.15"/>`
            )
            .join("");
        const live = w.led
            ? `<path class="sb-w-flow" d="${d}"/><path class="sb-w-spark" d="${d}" pathLength="100" style="stroke:${w.led.c}"/>`
            : "";
        return `<g class="sb-wire sb-k-${w.kind}${w.cable ? " sb-cable" : ""}" id="${
            w.id
        }">
            <path class="sb-w-shadow" d="${d}" transform="translate(1.4 2.2)"/>
            <path class="sb-w-metal" d="${metal}"/>${caps}
            <path class="sb-w-lo" d="${d}"/><path class="sb-w-body" d="${d}"/>
            <path class="sb-w-hi" d="${d}" transform="translate(-.75 -.75)"/>${live}</g>`;
    }

    function chipSVG(c) {
        const top = c.side === "top";
        const pT = top ? R.a : R.h;
        const pB = top ? R.g : R.n;
        const x0 = X(c.start) - 0.6;
        const x1 = X(c.end) + 0.6;
        const y0 = pT + 0.42;
        const y1 = pB - 0.42;
        const mid = (y0 + y1) / 2;
        let legs = "";
        for (let g = c.start; g <= c.end; g++) {
            legs += `<use href="#sb-pins" x="${fx(X(g))}" y="${fx(pT)}"/>`;
        }

        const w = x1 - x0;
        const size = Math.min(2.3, (w - 4.4) / (c.name.length * 0.56));
        const name = (extra) =>
            `<text class="sb-t-name${extra}" x="${fx((x0 + x1) / 2)}" y="${fx(
                mid + size * 0.34
            )}" font-size="${fx(size)}" text-anchor="middle">${esc(c.name)}</text>`;
        const etch =
            c.etch === false
                ? ""
                : c.etch === "silhouette"
                ? "sb-etchShape"
                : "sb-etch";
        // A white inset keeps dark marks legible without recolouring the artwork.
        const label =
            c.logo && !etch
                ? `<rect class="sb-chip-label" x="${fx(x0 + 1.2)}" y="${fx(
                      y0 + 0.48
                  )}" width="${fx(w - 2.4)}" height="${fx(
                      y1 - y0 - 0.96
                  )}" rx="3.6" fill="white"/>`
                : "";
        const face = c.logo
            ? `<image class="sb-chip-logo" href="${esc(c.logo)}" x="${fx(
                  x0 + 2
              )}" y="${fx(y0 + 0.92)}" width="${fx(w - 4)}" height="${fx(
                  y1 - y0 - 1.84
              )}" preserveAspectRatio="xMidYMid meet"${
                  etch ? ` filter="url(#${etch})"` : ""
              }/>${name(" sb-t-fallback")}`
            : name("");
        const inner = `
            <rect class="sb-chip-shadow" x="${fx(x0)}" y="${fx(y0 + 0.35)}" width="${fx(
            w
        )}" height="${fx(y1 - y0)}" rx="6" filter="url(#sb-soft)"/>
            ${legs}
            <g class="sb-chip-lift">
                <rect x="${fx(x0)}" y="${fx(y0 + 0.25)}" width="${fx(w)}" height="${fx(
            y1 - y0
        )}" rx="6" fill="#071f42"/>
                <rect x="${fx(x0)}" y="${fx(y0)}" width="${fx(w)}" height="${fx(
            y1 - y0
        )}" rx="6" fill="url(#sb-epoxy)" stroke="#0b3769" stroke-width="1.5"/>
                <rect x="${fx(x0) + 2}" y="${fx(y0) + 2}" width="${
            fx(w) - 4
        }" height="${
            fx(y1 - y0) - 4
        }" rx="4" fill="none" stroke="#6384a9" stroke-width=".8"/>
                <circle cx="${fx(x0) + 7}" cy="${fx(y0) + 8}" r="2.2" fill="#ffcc57"/>
                ${label}${face}
                <rect class="sb-chip-focus" x="${fx(x0)}" y="${fx(y0)}" width="${fx(
            w
        )}" height="${fx(y1 - y0)}" rx="6"/>
            </g>`;
        // The board is aria-hidden and its chips are kept out of the tab order: keyboard
        // and screen-reader users get the visually hidden list of links instead.
        return c.url
            ? `<a class="sb-chip" data-chip="${c.i}" href="${esc(
                  c.url
              )}" target="_blank" rel="noopener" tabindex="-1">${inner}</a>`
            : `<g class="sb-chip sb-chip--nolink" data-chip="${c.i}">${inner}</g>`;
    }

    function ledSVG(l, k) {
        const top = l.side === "top";
        const legY = top ? R.f : R.m;
        const ax = X(l.L);
        const kx = X(l.L + 1);
        const cx = (ax + kx) / 2;
        const rimY = legY - 1.15;
        const r = 0.64;
        const domeTop = rimY - 2.1;
        const dome = `M${fx(cx - r)} ${fx(rimY)}V${fx(domeTop + r)}A${fx(r)} ${fx(
            r
        )} 0 0 1 ${fx(cx + r)} ${fx(domeTop + r)}V${fx(rimY)}Z`;
        const rim = `<rect x="${fx(cx - 0.8)}" y="${fx(rimY - 0.06)}" width="${fx(
            1.6
        )}" height="${fx(0.34)}" rx="1"`;
        const legs = `M${fx(ax)} ${fx(legY)}V${fx(legY - 0.42)}L${fx(ax + 0.14)} ${fx(
            legY - 0.66
        )}V${fx(rimY + 0.2)}M${fx(kx)} ${fx(legY)}V${fx(rimY + 0.2)}`;
        return `<g class="sb-led" id="sb-led${k}">
            <ellipse class="sb-led-pool" cx="${fx(cx)}" cy="${fx(legY - 1.2)}" rx="${fx(
            3.8
        )}" ry="${fx(2.8)}" fill="url(#sb-lp${k})"/>
            <path d="${legs}" stroke="#55595D" stroke-width="2" fill="none" stroke-linecap="round"/>
            <path d="${legs}" stroke="#C9CED2" stroke-width="1.2" fill="none" stroke-linecap="round"/>
            <circle class="sb-led-bloom" cx="${fx(cx)}" cy="${fx(
            domeTop + 1.0
        )}" r="${fx(1.7)}" fill="${l.color.c}" filter="url(#sb-bloom)"/>
            <ellipse cx="${fx(cx + 0.25)}" cy="${fx(rimY + 0.5)}" rx="${fx(
            0.95
        )}" ry="${fx(0.28)}" fill="#000" opacity=".16"/>
            ${rim} fill="url(#sb-lo${k})"/>
            <path d="${dome}" fill="url(#sb-lo${k})"/>
            <rect x="${fx(cx - 0.36)}" y="${fx(rimY - 0.95)}" width="${fx(
            0.14
        )}" height="${fx(0.95)}" fill="#000" opacity=".32"/>
            <path d="M${fx(cx + 0.1)} ${fx(rimY)}V${fx(rimY - 0.72)}L${fx(
            cx + 0.44
        )} ${fx(rimY - 1.08)}V${fx(rimY - 0.74)}L${fx(cx + 0.26)} ${fx(
            rimY - 0.6
        )}V${fx(rimY)}Z" fill="#000" opacity=".32"/>
            <path d="M${fx(cx - 0.29)} ${fx(rimY - 0.95)}Q${fx(cx - 0.05)} ${fx(
            rimY - 1.45
        )} ${fx(cx + 0.3)} ${fx(
            rimY - 1.0
        )}" stroke="#000" stroke-opacity=".3" stroke-width=".25" fill="none"/>
            <g class="sb-led-lit">
                ${rim} fill="url(#sb-ln${k})"/>
                <path d="${dome}" fill="url(#sb-ln${k})"/>
                <circle cx="${fx(cx + 0.1)}" cy="${fx(rimY - 1.0)}" r="${fx(
            0.34
        )}" fill="#FFFFFF"/>
            </g>
            <path d="${dome}" fill="none" stroke="${
            l.color.d
        }" stroke-opacity=".55" stroke-width=".5"/>
            <path d="M${fx(cx - 0.42)} ${fx(rimY - 0.25)}V${fx(domeTop + 0.66)}Q${fx(
            cx - 0.42
        )} ${fx(domeTop + 0.24)} ${fx(cx - 0.1)} ${fx(
            domeTop + 0.14
        )}" stroke="#FFFFFF" stroke-opacity=".6" stroke-width="1.1" fill="none" stroke-linecap="round"/>
        </g>`;
    }

    function defs() {
        // Etch coloured artwork in white, preserving negative space in the logo.
        let d = `
            <linearGradient id="sb-boardGrad" x2="0" y2="1">
                <stop stop-color="#288fd5"/><stop offset="1" stop-color="#1665ae"/>
            </linearGradient>
            <linearGradient id="sb-field" x2="0" y2="1">
                <stop stop-color="#60bdf1"/><stop offset="1" stop-color="#3798dd"/>
            </linearGradient>
            <pattern id="sb-holes" patternUnits="userSpaceOnUse" x="5" y="7" width="10" height="10">
                <rect x="3.1" y="3.8" width="3.8" height="3.8" rx="1.1" fill="#b3edff" opacity=".58"/>
                <rect x="3.1" y="3.1" width="3.8" height="3.8" rx="1.1" fill="#125897" opacity=".78"/>
            </pattern>
            <pattern id="sb-rail-holes" patternUnits="userSpaceOnUse" x="5" y="7" width="60" height="10">
                <path d="M3.2 5h44" stroke="#103e78" stroke-width="3.6" stroke-dasharray="3.6 6.4"/>
            </pattern>
            <linearGradient id="sb-epoxy" x2=".9" y2="1">
                <stop stop-color="#355581"/><stop offset="1" stop-color="#101d41"/>
            </linearGradient>
            <linearGradient id="sb-metalH">
                <stop stop-color="#ed9214"/><stop offset=".42" stop-color="#fff4a5"/><stop offset="1" stop-color="#ffae24"/>
            </linearGradient>
            <g id="sb-pins" fill="url(#sb-metalH)" stroke="#c57d12" stroke-width=".4">
                <rect x="-2.6" y="-2" width="5.2" height="9" rx="1"/>
                <rect x="-2.6" y="53" width="5.2" height="10" rx="1"/>
            </g>
            <filter id="sb-etch" color-interpolation-filters="sRGB">
                <feColorMatrix type="matrix" values="0 0 0 0 .97  0 0 0 0 .99  0 0 0 0 1  -1.254 -4.22 -.426 0 5.6" result="ink"/>
                <feComposite in="ink" in2="SourceAlpha" operator="in" result="cut"/>
                <feColorMatrix in="cut" type="matrix" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0"/>
            </filter>
            <filter id="sb-etchShape" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="0 0 0 0 .97  0 0 0 0 .99  0 0 0 0 1  0 0 0 1 0"/></filter>
            <filter id="sb-soft" x="-20%" y="-40%" width="140%" height="180%"><feGaussianBlur stdDeviation="2.4"/></filter>
            <filter id="sb-bloom" x="-150%" y="-150%" width="400%" height="400%"><feGaussianBlur stdDeviation="9"/></filter>
`;
        leds.forEach((l, k) => {
            const { c, d: dk } = l.color;
            d += `
            <linearGradient id="sb-lo${k}" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0" stop-color="${dk}" stop-opacity=".85"/><stop offset=".42" stop-color="${c}" stop-opacity=".5"/><stop offset="1" stop-color="${dk}" stop-opacity=".9"/>
            </linearGradient>
            <radialGradient id="sb-ln${k}" cx=".55" cy=".62" r=".75">
                <stop offset="0" stop-color="#FFFFFF"/><stop offset=".35" stop-color="${c}"/><stop offset="1" stop-color="${c}" stop-opacity=".92"/>
            </radialGradient>
            <radialGradient id="sb-lp${k}">
                <stop offset="0" stop-color="${c}" stop-opacity=".62"/><stop offset=".45" stop-color="${c}" stop-opacity=".22"/><stop offset="1" stop-color="${c}" stop-opacity="0"/>
            </radialGradient>`;
        });
        return `<defs>${d}</defs>`;
    }

    // tag wires that feed or leave an LED so they get flow + spark
    leds.forEach((l) =>
        [...l.in, ...l.out].forEach((w) => {
            w.led = l.color;
        })
    );

    /* ---------- assemble ---------- */
    svg.setAttribute("viewBox", `${VB.x * U} ${VB.y * U} ${VB.w * U} ${VB.h * U}`);
    svg.innerHTML =
        defs() +
        boardSVG() +
        `<g>${wires.map(wireSVG).join("")}</g>` +
        `<g>${chips.map(chipSVG).join("")}</g>` +
        `<g>${leds.map(ledSVG).join("")}</g>`;

    const ledEls = leds.map((_, k) => svg.querySelector("#sb-led" + k));
    const wireEls = {};
    svg.querySelectorAll(".sb-wire").forEach((el) => {
        wireEls[el.id] = el;
    });
    const chipEls = chips.map((c) => svg.querySelector(`.sb-chip[data-chip="${c.i}"]`));
    svg.querySelectorAll(".sb-chip-logo").forEach((img) => {
        img.addEventListener("error", () =>
            img.closest(".sb-chip").classList.add("is-logo-missing")
        );
    });

    // The same links serve as the logo directory and the board's keyboard controls.
    for (const chip of chips) {
        const item = document.createElement("li");
        const card = document.createElement(chip.url ? "a" : "span");
        card.className = "sponsor-card";
        if (chip.url) {
            card.href = chip.url;
            card.target = "_blank";
            card.rel = "noopener noreferrer";
            card.dataset.chip = chip.i;
        }
        if (chip.logo) {
            const logo = new Image();
            logo.alt = chip.name;
            logo.addEventListener("error", () => (card.textContent = chip.name));
            logo.src = chip.logo;
            card.append(logo);
        } else card.textContent = chip.name;
        item.append(card);
        list.append(item);
    }

    /* ---------- LED state ---------- */
    const shortScreen = matchMedia("(max-height: 530px)");
    let showGrid = false;
    const state = leds.map(() => false);
    const timers = leds.map(() => []);

    function runSpark(w) {
        const el = wireEls[w.id];
        el.classList.add("is-live");
        el.classList.add("is-run");
    }
    function turnOn(k, delay) {
        const l = leds[k];
        timers[k].push(setTimeout(() => l.in.forEach(runSpark), delay));
        timers[k].push(
            setTimeout(() => {
                ledEls[k].classList.add("is-on");
                l.out.forEach(runSpark);
            }, delay + 220)
        );
    }
    function turnOff(k) {
        timers[k].forEach(clearTimeout);
        timers[k] = [];
        ledEls[k].classList.remove("is-on");
        [...leds[k].in, ...leds[k].out].forEach((w) =>
            wireEls[w.id].classList.remove("is-live", "is-run")
        );
    }
    function setStates(next) {
        let stagger = 0;
        next.forEach((on, k) => {
            if (on === state[k]) return;
            state[k] = on;
            if (on) {
                turnOn(k, stagger * 140);
                stagger++;
            } else {
                turnOff(k);
            }
        });
    }

    /* ---------- sizing + scroll ---------- */
    // An element as tall as the smallest viewport (mobile toolbars shown). The board is
    // sized from it so it does not rescale while toolbars slide in and out mid-scroll;
    // the pinned stage itself follows 100dvh.
    const vhProbe = document.createElement("div");
    vhProbe.className = "sponsorsBoard-vhProbe";
    vhProbe.setAttribute("aria-hidden", "true");
    root.appendChild(vhProbe);

    const MIN_BOARD = 160;
    const MAX_BOARD = 390;
    const st = { ready: false };
    let raf = 0;
    let onScreen = !("IntersectionObserver" in window);

    function layout() {
        toggle.hidden = shortScreen.matches || !landingMotion.enabled;
        toggle.textContent = showGrid ? "View circuit" : "Show all logos";
        const useBoard = !toggle.hidden && !showGrid;
        root.classList.toggle("is-board", useBoard);
        st.ready = false;
        if (!useBoard) {
            rig.style.removeProperty("height");
            setStates(leds.map(() => false));
            return;
        }
        const vw = stage.clientWidth;
        const stageH = stage.clientHeight;
        if (!vw || !stageH) return;
        const cs = getComputedStyle(stage);
        const top = parseFloat(cs.top) || 0;
        const gap = parseFloat(cs.rowGap) || 20;
        const padY =
            (parseFloat(cs.paddingTop) || 0) + (parseFloat(cs.paddingBottom) || 0);
        const stableH = Math.min(stageH, vhProbe.offsetHeight - top) || stageH;
        const avail =
            stableH - padY - head.offsetHeight - position.offsetHeight - gap * 2 - 8;
        if (avail < MIN_BOARD) {
            // Keep links in normal flow at high zoom or with larger default type.
            root.classList.remove("is-board");
            rig.style.removeProperty("height");
            toggle.hidden = true;
            setStates(leds.map(() => false));
            return;
        }
        const boardH = Math.round(
            clamp(avail, MIN_BOARD, Math.min(MAX_BOARD, Math.max(266, vw * 0.32)))
        );
        const pp = boardH / VB.h; // px per pitch
        // Align each end with the content gutter, centring the board if it fits.
        const gutter = Math.max(
            16,
            head.getBoundingClientRect().left - stage.getBoundingClientRect().left
        );

        if (boardH !== st.boardH) {
            bench.style.height = boardH + "px";
            svg.style.width = (VB.w * pp).toFixed(1) + "px";
            svg.style.height = boardH + "px";
        }
        const visibleWidth = boardWidth * pp;
        const baseX = Math.max(gutter, (vw - visibleWidth) / 2) + VB.x * pp;
        const dist = Math.max(0, visibleWidth + 2 * gutter - vw);
        Object.assign(st, { vw, pp, top, boardH, baseX, dist });
        position.disabled = !dist;
        // Limit the vertical travel even on narrow screens with many sponsors.
        st.travel = Math.min(dist, stableH * 1.65);
        rig.style.height = Math.round(stageH + st.travel) + "px";
        st.ready = true;
        update();
    }

    function update() {
        raf = 0;
        if (!st.ready || !onScreen) return;
        const r = rig.getBoundingClientRect();
        const progress = st.travel ? clamp((st.top - r.top) / st.travel) : 1;
        const tx = st.baseX - progress * st.dist;
        track.style.transform = `translate3d(${tx.toFixed(1)}px, 0, 0)`;

        const threshold = st.vw * 0.88;
        setStates(
            leds.map(
                (l) =>
                    tx + (X(l.L) + 0.5 - VB.x) * st.pp < threshold || progress > 0.995
            )
        );

        // Keep the native slider in sync with page scrolling and keyboard focus.
        const percent = Math.round(progress * 100);
        if (position.valueAsNumber !== percent) position.valueAsNumber = percent;
        position.style.setProperty("--progress", percent + "%");
    }
    const requestUpdate = () => {
        if (!raf) raf = requestAnimationFrame(update);
    };

    function scrollToProgress(p) {
        if (!st.ready) return;
        const top = rig.getBoundingClientRect().top + window.pageYOffset - st.top;
        window.scrollTo({
            top: Math.round(top + clamp(p) * st.travel),
            behavior: "instant",
        });
    }
    // progress that centres a given board position (in pitches) in the viewport
    function progressFor(pitch) {
        const tx = st.vw / 2 - (pitch - VB.x) * st.pp;
        return st.dist ? (st.baseX - tx) / st.dist : 0;
    }

    position.addEventListener("input", () => {
        scrollToProgress(position.valueAsNumber / 100);
    });

    /* ---------- keyboard focus on the hidden sponsor links ---------- */
    // Tabbing through the visually hidden list slides the matching chip into view and
    // shows its focus ring, so sighted keyboard users can see where they are.
    let focusedChip = null;
    list.addEventListener("focusin", (e) => {
        if (!st.ready) return;
        const link = e.target.closest("[data-chip]");
        const chip = link && chips[Number(link.getAttribute("data-chip"))];
        if (!chip) return;
        if (focusedChip) focusedChip.classList.remove("is-focused");
        focusedChip = chipEls[chip.i];
        if (focusedChip) focusedChip.classList.add("is-focused");
        requestAnimationFrame(() =>
            scrollToProgress(progressFor((X(chip.start) + X(chip.end)) / 2))
        );
    });
    list.addEventListener("focusout", () => {
        if (focusedChip) focusedChip.classList.remove("is-focused");
        focusedChip = null;
    });

    /* ---------- events ---------- */
    toggle.addEventListener("click", () => {
        showGrid = !showGrid;
        layout();
        root.scrollIntoView({ block: "start" });
    });
    document.addEventListener("motionchange", layout);
    shortScreen.addEventListener("change", layout);
    window.addEventListener(
        "scroll",
        () => {
            if (onScreen) requestUpdate();
        },
        { passive: true }
    );
    // No per-frame work (or wire animation) while the section is off screen.
    if ("IntersectionObserver" in window) {
        new IntersectionObserver(
            (entries) => {
                onScreen = entries[entries.length - 1].isIntersecting;
                root.classList.toggle("is-idle", !onScreen);
                if (onScreen) requestUpdate();
            },
            { threshold: 0.05 }
        ).observe(rig);
    }

    let layoutTimer = 0;
    const scheduleLayout = () => {
        clearTimeout(layoutTimer);
        layoutTimer = setTimeout(layout, 120);
    };
    window.addEventListener("resize", () => {
        requestUpdate();
        scheduleLayout();
    });
    window.addEventListener("orientationchange", scheduleLayout);
    window.addEventListener("load", scheduleLayout);
    window.addEventListener("pageshow", requestUpdate);
    if ("ResizeObserver" in window) {
        // Watch stable viewport changes without observing the grid/board switch itself.
        const ro = new ResizeObserver(scheduleLayout);
        ro.observe(vhProbe);
    }
    layout();
    if (document.fonts && document.fonts.ready)
        document.fonts.ready.then(scheduleLayout);
})();
