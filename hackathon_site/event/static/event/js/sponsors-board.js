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
    const cta = find("cta");
    if (
        ![rig, stage, head, list, bench, track, svg, position, toggle, cta].every(
            Boolean
        )
    )
        return;

    /* ---------- data ---------- */
    // Empty sockets and the CTA button point to the same place (the sponsorship email).
    const SPONSOR_LINK = cta.getAttribute("href");
    const DEFAULT_PINS = 16; // pins per side, i.e. DIP-32
    const SOCKET_PINS = 14;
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
            etch: s.etch === undefined ? true : s.etch,
        }))
        .concat([
            { open: true, pins: SOCKET_PINS, label: "Open socket" },
            { open: true, pins: SOCKET_PINS, label: "Your chip here" },
        ]);

    const LED_COLORS = [
        { c: "#FFB21E", d: "#8A5200" }, // amber
        { c: "#33DF78", d: "#0D6A31" }, // green
        { c: "#4C8DFF", d: "#123F95" }, // blue
        { c: "#FF5AA8", d: "#8A1550" }, // pink
    ];
    const PWR_COLOR = { c: "#FF4B3E", d: "#8E1A12" };

    /* ---------- geometry (all in breadboard pitches: 1 = 2.54 mm) ---------- */
    const U = 10; // SVG units per pitch
    const H = 23.4; // board height
    const SEG = 63; // columns per 830-tie board
    const R = {
        a: 4.2,
        b: 5.2,
        c: 6.2,
        d: 7.2,
        e: 8.2,
        f: 9.2,
        g: 10.2,
        h: 13.2,
        i: 14.2,
        j: 15.2,
        k: 16.2,
        l: 17.2,
        m: 18.2,
        n: 19.2,
    };
    const RAIL = { tm: 1.2, tp: 2.2, bm: 21.2, bp: 22.2 };
    const TRENCH = 11.7;

    const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
    const segOf = (g) => Math.floor(g / SEG);
    const X = (g) => segOf(g) * 64 + 1 + (g % SEG);
    const P = (g, y) => [X(g), y];
    const railOK = (g) => (g % SEG) % 6 !== 5;
    const fit = (start, len) =>
        segOf(start) === segOf(start + len - 1) ? start : (segOf(start) + 1) * SEG + 2;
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
    const pwr = { L: 4, side: "bottom", color: PWR_COLOR, in: [], out: [] };
    leds.push(pwr);

    let cur = 9;
    SPONSORS.forEach((s, i) => {
        const side = i % 2 ? "bottom" : "top";
        const start = fit(cur, s.pins);
        const end = start + s.pins - 1;
        chips.push(Object.assign({}, s, { i, side, start, end, ref: "U" + (i + 1) }));
        if (i < SPONSORS.length - 1) {
            leds.push({
                L: fit(end + 4, 2),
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
    W([[LEAD_X, RAIL.bp], P(0, RAIL.bp)], "red", { cable: true, offboard: true });
    W([[LEAD_X, RAIL.bm], P(1, RAIL.bm)], "black", { cable: true, offboard: true });
    W([P(2, RAIL.bp), P(2, RAIL.tp)], "red");
    W([P(3, RAIL.bm), P(3, RAIL.tm)], "black");

    // PWR LED: anode strap from + rail, cathode out to the first chip
    pwr.in.push(W([P(pwr.L, R.n), P(pwr.L, RAIL.bp)], "red"));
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
        if (c.side === "top") strap(c.start - 2, R.a, RAIL.tp, "red", 3.2);
        else strap(c.start - 2, R.n, RAIL.bm, "black", 20.25);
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
            const vx = s1 >= L + 3 ? s1 : L + 3;
            const pts =
                vx === s1
                    ? [P(L + 1, R.n), [X(L + 1), 20.05], [X(s1), 20.05], P(s1, R.g)]
                    : [
                          P(L + 1, R.n),
                          [X(L + 1), 20.05],
                          [X(vx), 20.05],
                          [X(vx), TRENCH],
                          [X(s1), TRENCH],
                          P(s1, R.g),
                      ];
            l.out.push(W(pts, "signal"));
        }
    });

    const lastChip = chips[chips.length - 1];
    const S = segOf(lastChip.end) + 2; // one extra board trailing off-screen
    const VB = { x: -11, y: -1.2, w: S * 64 + 12, h: H + 2.6 };
    const END_PITCH = X(lastChip.end) + 0.6 + 4.5; // where the scroll stops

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
        let out = "";
        let holes = "";
        const sq = 0.4;
        const hole = (x, y) =>
            `M${fx(x - sq / 2)} ${fx(y - sq / 2)}h${fx(sq)}v${fx(sq)}h${-fx(sq)}z`;
        for (let s = 0; s < S; s++) {
            const x0 = s * 64;
            out += `<rect class="sb-under" x="${fx(x0 + 0.25)}" y="${fx(
                0.35
            )}" width="${fx(63.8)}" height="${fx(H)}" rx="5"/>`;
            out += `<rect class="sb-face" x="${fx(x0 + 0.08)}" y="0" width="${fx(
                63.84
            )}" height="${fx(H)}" rx="4.5"/>`;
            [3.2, 20.3].forEach((y) => {
                out += `<line class="sb-groove" x1="${fx(x0 + 0.5)}" x2="${fx(
                    x0 + 63.5
                )}" y1="${fx(y)}" y2="${fx(y)}"/>`;
            });
            out += `<rect class="sb-trench" x="${fx(x0 + 0.55)}" y="${fx(
                TRENCH - 0.45
            )}" width="${fx(62.9)}" height="${fx(0.9)}" rx="3"/>`;
            [
                [0.55, "sb-blue"],
                [2.85, "sb-red"],
                [20.6, "sb-blue"],
                [22.85, "sb-red"],
            ].forEach(([y, cl]) => {
                out += `<line class="${cl}" x1="${fx(x0 + 1.4)}" x2="${fx(
                    x0 + 62.6
                )}" y1="${fx(y)}" y2="${fx(y)}"/>`;
            });
            [
                [1.0, "−", "#2E6FD8"],
                [2.75, "+", "#D9443A"],
                [21.05, "−", "#2E6FD8"],
                [22.8, "+", "#D9443A"],
            ].forEach(([y, t, c]) => {
                [0.62, 63.38].forEach((dx) => {
                    out += `<text class="sb-sign" x="${fx(x0 + dx)}" y="${fx(
                        y
                    )}" fill="${c}" text-anchor="middle">${t}</text>`;
                });
            });
            for (let k = 0; k < SEG; k++) {
                const x = x0 + 1 + k;
                for (const y of Object.values(R)) holes += hole(x, y);
                if (k % 6 !== 5)
                    for (const y of Object.values(RAIL)) holes += hole(x, y);
                if (k === 0 || (k + 1) % 5 === 0) {
                    [3.78, 20.06].forEach((y) => {
                        out += `<text class="sb-print" x="${fx(x)}" y="${fx(
                            y
                        )}" text-anchor="middle">${k + 1}</text>`;
                    });
                }
            }
            "abcdefghijklmn".split("").forEach((ch) => {
                out += `<text class="sb-print" x="${fx(x0 + 0.45)}" y="${fx(
                    R[ch] + 0.16
                )}" text-anchor="middle">${ch}</text>`;
            });
            out += `<text class="sb-print" x="${fx(x0 + 62.6)}" y="${fx(
                23.18
            )}" text-anchor="end">BB${s + 1}</text>`;
        }
        // hole lip (light bottom-right edge) then the hole itself
        out += `<path class="sb-lip" d="${holes}" transform="translate(.6 .6)"/>`;
        out += `<path class="sb-hole" d="${holes}"/>`;
        return out;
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

    function dateCode(dt = new Date()) {
        const t = new Date(Date.UTC(dt.getFullYear(), dt.getMonth(), dt.getDate()));
        const day = t.getUTCDay() || 7;
        t.setUTCDate(t.getUTCDate() + 4 - day);
        const y = t.getUTCFullYear();
        const wk = Math.ceil(((t - Date.UTC(y, 0, 1)) / 864e5 + 1) / 7);
        return String(y % 100).padStart(2, "0") + String(wk).padStart(2, "0");
    }
    const DC = dateCode();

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
            const x = X(g);
            legs += `<rect x="${fx(x - 0.27)}" y="${fx(y0 - 0.22)}" width="${fx(
                0.54
            )}" height="${fx(0.3)}" fill="url(#sb-metalH)"/>`;
            legs += `<rect x="${fx(x - 0.15)}" y="${fx(pT - 0.1)}" width="${fx(
                0.3
            )}" height="${fx(y0 - pT + 0.1)}" fill="url(#sb-metalH)"/>`;
            legs += `<rect x="${fx(x - 0.27)}" y="${fx(y1 - 0.08)}" width="${fx(
                0.54
            )}" height="${fx(0.3)}" fill="url(#sb-metalH)"/>`;
            legs += `<rect x="${fx(x - 0.15)}" y="${fx(y1)}" width="${fx(
                0.3
            )}" height="${fx(pB + 0.1 - y1)}" fill="url(#sb-metalH)"/>`;
        }
        if (c.open) return socketSVG(c, { x0, x1, pT, pB, mid });

        const w = x1 - x0;
        const size = Math.min(2.3, (w - 4.4) / (c.name.length * 0.56));
        const name = (extra) =>
            `<text class="sb-t-name${extra}" x="${fx((x0 + x1) / 2)}" y="${fx(
                mid + size * 0.34 - 0.35
            )}" font-size="${fx(size)}" text-anchor="middle">${esc(c.name)}</text>`;
        const etch =
            c.etch === false
                ? ""
                : c.etch === "silhouette"
                ? "sb-etchShape"
                : "sb-etch";
        // The name is drawn too and shown only if the logo fails to load.
        const face = c.logo
            ? `<image class="sb-chip-logo" href="${esc(c.logo)}" x="${fx(
                  x0 + 2
              )}" y="${fx(y0 + 0.7)}" width="${fx(w - 4)}" height="${fx(
                  y1 - y0 - 2
              )}" preserveAspectRatio="xMidYMid meet"${
                  etch ? ` filter="url(#${etch})"` : ""
              }/>${name(" sb-t-fallback")}`
            : name("");
        const inner = `
            <rect class="sb-chip-shadow" x="${fx(x0 + 0.12)}" y="${fx(
            y0 + 0.3
        )}" width="${fx(w)}" height="${fx(y1 - y0)}" rx="2" filter="url(#sb-soft)"/>
            ${legs}
            <g class="sb-chip-lift">
                <rect x="${fx(x0)}" y="${fx(y0)}" width="${fx(w)}" height="${fx(
            y1 - y0
        )}" rx="1.6" fill="url(#sb-epoxy)"/>
                <rect x="${fx(x0 + 0.14)}" y="${fx(y0 + 0.14)}" width="${fx(
            w - 0.28
        )}" height="${fx(
            y1 - y0 - 0.28
        )}" rx="1.2" fill="none" stroke="#FFFFFF" stroke-opacity=".06" stroke-width=".6"/>
                <path d="M${fx(x0)} ${fx(mid - 0.42)}A${fx(0.42)} ${fx(
            0.42
        )} 0 0 1 ${fx(x0)} ${fx(mid + 0.42)}Z" fill="#090A0B"/>
                <circle cx="${fx(x0 + 0.9)}" cy="${fx(y1 - 1.45)}" r="${fx(
            0.2
        )}" fill="#0B0C0D" stroke="#FFFFFF" stroke-opacity=".09" stroke-width=".4"/>
                <circle cx="${fx(x0 + 1.4)}" cy="${fx(y0 + 0.9)}" r="${fx(
            0.42
        )}" fill="#000" fill-opacity=".22" stroke="#FFFFFF" stroke-opacity=".05" stroke-width=".4"/>
                <circle cx="${fx(x1 - 1.4)}" cy="${fx(y0 + 0.9)}" r="${fx(
            0.42
        )}" fill="#000" fill-opacity=".22" stroke="#FFFFFF" stroke-opacity=".05" stroke-width=".4"/>
                ${face}
                <text class="sb-t-etch" x="${fx(x0 + 1.6)}" y="${fx(y1 - 0.6)}">${
            c.ref
        }  DIP-${c.pins * 2}</text>
                <text class="sb-t-etch" x="${fx(x1 - 0.7)}" y="${fx(
            y1 - 0.6
        )}" text-anchor="end">e3 ${DC}</text>
                <rect class="sb-chip-focus" x="${fx(x0 - 0.35)}" y="${fx(
            y0 - 0.35
        )}" width="${fx(w + 0.7)}" height="${fx(y1 - y0 + 0.7)}" rx="2.4"/>
            </g>`;
        // The board is aria-hidden and its chips are kept out of the tab order: keyboard
        // and screen-reader users get the visually hidden list of links instead.
        return c.url
            ? `<a class="sb-chip" data-chip="${c.i}" href="${esc(
                  c.url
              )}" target="_blank" rel="noopener" tabindex="-1">${inner}</a>`
            : `<g class="sb-chip sb-chip--nolink" data-chip="${c.i}">${inner}</g>`;
    }

    function socketSVG(c, g) {
        const { x0, x1, pT, pB, mid } = g;
        const fx0 = x0 - 0.2;
        const fx1 = x1 + 0.2;
        const fy0 = pT - 0.55;
        const fy1 = pB + 0.55;
        const wx0 = fx0 + 0.95;
        const wx1 = fx1 - 0.95;
        const wy0 = pT + 0.62;
        const wy1 = pB - 0.62;
        const frame = `M${fx(fx0)} ${fx(fy0)}H${fx(fx1)}V${fx(fy1)}H${fx(fx0)}Z M${fx(
            wx0
        )} ${fx(wy0)}V${fx(wy1)}H${fx(wx1)}V${fx(wy0)}Z`;
        let contacts = "";
        for (let col = c.start; col <= c.end; col++) {
            const x = X(col);
            [pT, pB].forEach((y) => {
                contacts += `<circle cx="${fx(x)}" cy="${fx(y)}" r="${fx(
                    0.29
                )}" fill="url(#sb-gold)"/><circle cx="${fx(x)}" cy="${fx(y)}" r="${fx(
                    0.12
                )}" fill="#2B1F05"/>`;
            });
        }
        const cx = (wx0 + wx1) / 2;
        const tw = Math.min(wx1 - wx0 - 1.4, 10.5);
        const th = 1.55;
        const tape =
            `M${fx(cx - tw / 2)} ${fx(mid - th / 2)}l${fx(0.22)} ${fx(0.3)}l${fx(
                -0.2
            )} ${fx(0.32)}l${fx(0.24)} ${fx(0.3)}l${fx(-0.22)} ${fx(0.33)}l${fx(
                0.18
            )} ${fx(0.3)}` +
            `H${fx(cx + tw / 2)}l${fx(-0.2)} ${fx(-0.3)}l${fx(0.22)} ${fx(-0.32)}l${fx(
                -0.18
            )} ${fx(-0.3)}l${fx(0.2)} ${fx(-0.33)}l${fx(-0.22)} ${fx(-0.3)}Z`;
        const label = c.label || "Open socket";
        const inner = `
            <rect class="sb-chip-shadow" x="${fx(fx0 + 0.1)}" y="${fx(
            fy0 + 0.25
        )}" width="${fx(fx1 - fx0)}" height="${fx(
            fy1 - fy0
        )}" rx="1.5" filter="url(#sb-soft)" style="opacity:.22"/>
            <g class="sb-chip-lift">
                <path d="${frame}" fill="url(#sb-socket)" fill-rule="evenodd"/>
                <path d="${frame}" fill="none" stroke="#FFFFFF" stroke-opacity=".07" stroke-width=".5"/>
                <path d="M${fx(fx0)} ${fx(mid - 0.5)}A${fx(0.5)} ${fx(0.5)} 0 0 1 ${fx(
            fx0
        )} ${fx(mid + 0.5)}Z" fill="#141516"/>
                ${contacts}
                <text class="sb-t-etch" x="${fx(fx0 + 0.48)}" y="${fx(
            mid + 0.18
        )}" text-anchor="middle" style="fill:#7D8287">${c.ref}</text>
                <g transform="rotate(-2.2 ${fx(cx)} ${fx(mid)})">
                    <path d="${tape}" fill="#000" opacity=".12" transform="translate(.6 1)"/>
                    <path d="${tape}" fill="#EBDFAE"/>
                    <text class="sb-t-tape" x="${fx(cx)}" y="${fx(
            mid + 0.08
        )}" text-anchor="middle">${esc(label)}</text>
                    <text class="sb-t-tape-sub" x="${fx(cx)}" y="${fx(
            mid + 0.58
        )}" text-anchor="middle">${c.ref}, ${
            c.pins * 2
        }-pin, waiting for a sponsor</text>
                </g>
                <rect class="sb-chip-focus" x="${fx(fx0 - 0.35)}" y="${fx(
            fy0 - 0.35
        )}" width="${fx(fx1 - fx0 + 0.7)}" height="${fx(fy1 - fy0 + 0.7)}" rx="2.4"/>
            </g>`;
        return `<a class="sb-chip sb-chip--open" data-chip="${c.i}" href="${esc(
            SPONSOR_LINK
        )}" tabindex="-1">${inner}</a>`;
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
        // Etched logos: the chip is printed in light grey wherever the logo is dark or
        // coloured. Light/white parts of the logo (and a white background) are left
        // unprinted, so marks with white detail stay readable on the black epoxy.
        // sb-etchShape is the mock's original etch: the logo's whole alpha shape.
        let d = `
            <linearGradient id="sb-boardGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" style="stop-color:var(--sb-board-hi)"/><stop offset=".55" style="stop-color:var(--sb-board)"/><stop offset="1" style="stop-color:var(--sb-board-lo)"/>
            </linearGradient>
            <linearGradient id="sb-trenchGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" style="stop-color:var(--sb-trench-b)"/><stop offset=".55" style="stop-color:var(--sb-trench-a)"/><stop offset="1" style="stop-color:var(--sb-board-hi)"/>
            </linearGradient>
            <linearGradient id="sb-epoxy" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#324e71"/><stop offset=".12" stop-color="#18375e"/><stop offset="1" stop-color="#091d3a"/>
            </linearGradient>
            <linearGradient id="sb-socket" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#3A3D41"/><stop offset="1" stop-color="#232528"/>
            </linearGradient>
            <linearGradient id="sb-metalH" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0" stop-color="#7F868C"/><stop offset=".45" stop-color="#F2F4F5"/><stop offset="1" stop-color="#8E959A"/>
            </linearGradient>
            <radialGradient id="sb-gold" cx=".4" cy=".35" r=".7">
                <stop offset="0" stop-color="#FBE29A"/><stop offset=".6" stop-color="#C99A35"/><stop offset="1" stop-color="#7A5815"/>
            </radialGradient>
            <filter id="sb-etch" color-interpolation-filters="sRGB">
                <feColorMatrix type="matrix" values="0 0 0 0 .83  0 0 0 0 .84  0 0 0 0 .85  -1.254 -4.22 -.426 0 5.6" result="ink"/>
                <feComposite in="ink" in2="SourceAlpha" operator="in" result="cut"/>
                <feColorMatrix in="cut" type="matrix" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 .95 0"/>
            </filter>
            <filter id="sb-etchShape" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="0 0 0 0 .83  0 0 0 0 .84  0 0 0 0 .85  0 0 0 .95 0"/></filter>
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
        if (chip.open) continue;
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
    const MAX_BOARD = 440;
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
            clamp(avail, MIN_BOARD, Math.min(MAX_BOARD, Math.max(254, vw * 0.36)))
        );
        const pp = boardH / VB.h; // px per pitch
        // the board's left edge and its scroll end line up with the heading
        const gutter = Math.max(
            16,
            head.getBoundingClientRect().left - stage.getBoundingClientRect().left
        );

        if (boardH !== st.boardH) {
            bench.style.height = boardH + "px";
            svg.style.width = (VB.w * pp).toFixed(1) + "px";
            svg.style.height = boardH + "px";
        }
        const baseX = gutter + 2.4 * pp - (0 - VB.x) * pp;
        const dist = Math.max(0, baseX + (END_PITCH - VB.x) * pp - (vw - gutter));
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

        const threshold = st.vw * 0.77;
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
