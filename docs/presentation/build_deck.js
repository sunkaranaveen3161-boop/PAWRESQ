/* PAWRESQ project review deck generator.
 * Run from docs/presentation:  node build_deck.js
 * Needs env PPTX_SKILL_DIR (for apply_theme.js) — optional; without it the theme colours are not embedded.
 * Output: PAWRESQ_Project_Review.pptx
 */
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const gi = require("react-icons/gi");

const OUT = path.join(__dirname, "PAWRESQ_Project_Review.pptx");

// ------------------------------------------------------------------ theme & palette
const THEME = {
  name: "PAWRESQ",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B2A2F", lt1: "FFFFFF", dk2: "0F4C5C", lt2: "EEF6F5",
    accent1: "1A7F86", accent2: "F28C28", accent3: "E5484D",
    accent4: "2E9E6B", accent5: "5B5BD6", accent6: "F2B33D",
    hlink: "1A7F86", folHlink: "5B5BD6",
  },
};
const P = {
  tealDark: "0F4C5C", teal: "1A7F86", orange: "F28C28", red: "E5484D", green: "2E9E6B",
  violet: "5B5BD6", amber: "C98A12", amberFill: "F2B33D", text: "1B2A2F", muted: "6B7C80",
  light: "EEF6F5", border: "D9E3E4", screen: "F4F7F7", white: "FFFFFF",
  redLight: "FDECEC", greenLight: "E6F5EE", violetLight: "EEEEFB", orangeLight: "FEF1E4",
  amberLight: "FDF4DF", tealLight: "E3F1F1", grey: "C5D0D2", ink: "1F2A2E",
};

// ------------------------------------------------------------------ icons
const ICONS = {
  paw: fa.FaPaw, dog: fa.FaDog, cat: fa.FaCat, bird: fa.FaDove, cow: gi.GiCow,
  ambulance: fa.FaAmbulance, pin: fa.FaMapMarkerAlt, camera: fa.FaCamera, bell: fa.FaBell,
  user: fa.FaUser, search: fa.FaSearch, robot: fa.FaRobot, notes: fa.FaNotesMedical,
  syringe: fa.FaSyringe, check: fa.FaCheckCircle, checkPlain: fa.FaCheck, times: fa.FaTimesCircle,
  clock: fa.FaClock, phone: fa.FaPhoneAlt, route: fa.FaRoute, back: fa.FaArrowLeft, plus: fa.FaPlus,
  filter: fa.FaFilter, calendar: fa.FaCalendarAlt, pdf: fa.FaFilePdf, fileimg: fa.FaFileImage,
  stetho: fa.FaStethoscope, envelope: fa.FaEnvelope, lock: fa.FaLock, eye: fa.FaEye, home: fa.FaHome,
  list: fa.FaClipboardList, warn: fa.FaExclamationTriangle, info: fa.FaInfoCircle, wifi: fa.FaWifi,
  signal: fa.FaSignal, battery: fa.FaBatteryFull, send: fa.FaPaperPlane, hands: fa.FaHandsHelping,
  shield: fa.FaUserShield, db: fa.FaDatabase, cloud: fa.FaCloud, brain: fa.FaBrain,
  history: fa.FaHistory, chevron: fa.FaChevronRight, crosshairs: fa.FaCrosshairs, pills: fa.FaPills,
  upload: fa.FaCloudUploadAlt, clip: fa.FaPaperclip, book: fa.FaBookMedical, hourglass: fa.FaHourglassHalf,
  unlink: fa.FaUnlink, question: fa.FaQuestionCircle, heart: fa.FaHeart, mobile: fa.FaMobileAlt,
};
const iconCache = new Map();
async function iconData(name, color) {
  const key = `${name}|${color}`;
  if (!iconCache.has(key)) {
    const Comp = ICONS[name];
    if (!Comp) throw new Error(`Unknown icon ${name}`);
    const svg = renderToStaticMarkup(React.createElement(Comp, { color: `#${color}`, size: 256 }));
    const buf = await sharp(Buffer.from(svg)).resize(256, 256, { fit: "contain", background: { r: 0, g: 0, b: 0, alpha: 0 } }).png().toBuffer();
    iconCache.set(key, `image/png;base64,${buf.toString("base64")}`);
  }
  return iconCache.get(key);
}

// ------------------------------------------------------------------ globals set in main()
let pres, SH;
const shadow = (o = {}) => ({ type: "outer", color: "000000", opacity: 0.22, blur: 10, offset: 4, angle: 90, ...o });

// ------------------------------------------------------------------ drawing helpers
function T(s, text, x, y, w, h, o = {}) {
  s.addText(text, { x, y, w, h, margin: 0, fontSize: 12, color: P.text, valign: "top", isTextBox: true, ...o });
}
function box(s, text, x, y, w, h, o = {}) {
  const { shape = SH.RECTANGLE, fill = P.white, line = null, lineW = 1, r, ...rest } = o;
  const opts = {
    shape, x, y, w, h, margin: 0, fontSize: 11, color: P.text, align: "center", valign: "middle",
    fill: { color: fill }, line: line ? { color: line, width: lineW } : { type: "none" }, ...rest,
  };
  if (r !== undefined) opts.rectRadius = r;
  s.addText(text, opts);
}
function rect(s, x, y, w, h, o = {}) {
  const { shape = SH.RECTANGLE, fill = P.white, line = null, lineW = 1, r, dash, transparency, shadowOn, objectName } = o;
  const opts = { x, y, w, h, fill: { color: fill } };
  if (transparency !== undefined) opts.fill.transparency = transparency;
  opts.line = line ? { color: line, width: lineW } : { type: "none" };
  if (line && dash) opts.line.dashType = dash;
  if (r !== undefined) opts.rectRadius = r;
  if (shadowOn) opts.shadow = shadow(typeof shadowOn === "object" ? shadowOn : {});
  if (objectName) opts.objectName = objectName;
  s.addShape(shape, opts);
}
function line(s, x1, y1, x2, y2, o = {}) {
  const ln = { color: o.color || P.text, width: o.width || 1.25 };
  if (o.dash) ln.dashType = o.dash;
  if (o.begin) ln.beginArrowType = o.begin;
  if (o.end) ln.endArrowType = o.end;
  const opts = { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), line: ln };
  if (x2 < x1) opts.flipH = true;
  if (y2 < y1) opts.flipV = true;
  s.addShape(SH.LINE, opts);
}
function poly(s, pts, o = {}) {
  for (let i = 0; i < pts.length - 1; i++) {
    const last = i === pts.length - 2;
    line(s, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], { ...o, end: last ? o.end : undefined });
  }
}
async function icon(s, name, color, x, y, size) {
  s.addImage({ data: await iconData(name, color), x, y, w: size, h: size });
}
async function circleIcon(s, name, iconColor, bg, x, y, d, ratio = 0.52) {
  rect(s, x, y, d, d, { shape: SH.OVAL, fill: bg });
  const is = d * ratio;
  await icon(s, name, iconColor, x + (d - is) / 2, y + (d - is) / 2, is);
}
function numBadge(s, n, x, y, d = 0.42, fill = P.orange) {
  box(s, String(n), x, y, d, d, { shape: SH.OVAL, fill, color: P.white, bold: true, fontSize: 13 });
}

// ------------------------------------------------------------------ phone mock-up kit
class Phone {
  constructor(s, x, y, w = 2.6, h = 5.55) {
    this.s = s; this.x = x; this.y = y; this.w = w; this.h = h; this.b = 0.085;
    this.ox = x + this.b; this.oy = y + this.b; this.sw = w - 2 * this.b; this.sh = h - 2 * this.b;
    this.P = 0.14; this.cw = this.sw - 2 * this.P; this.bg = P.screen;
  }
  frame(bg = P.screen) {
    this.bg = bg;
    rect(this.s, this.x, this.y, this.w, this.h, { shape: SH.ROUNDED_RECTANGLE, fill: P.ink, line: P.ink, lineW: 0.5, r: 0.32, shadowOn: true });
    rect(this.s, this.ox, this.oy, this.sw, this.sh, { shape: SH.ROUNDED_RECTANGLE, fill: bg, r: 0.25 });
  }
  r(x, y, w, h, o = {}) { rect(this.s, this.ox + x, this.oy + y, w, h, o); }
  rr(x, y, w, h, o = {}) { rect(this.s, this.ox + x, this.oy + y, w, h, { shape: SH.ROUNDED_RECTANGLE, r: 0.08, ...o }); }
  t(text, x, y, w, h, o = {}) { T(this.s, text, this.ox + x, this.oy + y, w, h, { fontSize: 8.5, ...o }); }
  bx(text, x, y, w, h, o = {}) { box(this.s, text, this.ox + x, this.oy + y, w, h, { fontSize: 8.5, ...o }); }
  ln(x1, y1, x2, y2, o = {}) { line(this.s, this.ox + x1, this.oy + y1, this.ox + x2, this.oy + y2, o); }
  async i(name, color, x, y, size) { await icon(this.s, name, color, this.ox + x, this.oy + y, size); }
  async ci(name, iconColor, bg, x, y, d, ratio) { await circleIcon(this.s, name, iconColor, bg, this.ox + x, this.oy + y, d, ratio); }

  async statusBar(light) {
    const c = light ? P.white : P.text;
    this.t("9:41", 0.24, 0.07, 0.5, 0.16, { fontSize: 8, bold: true, color: c });
    this.rr(this.sw / 2 - 0.3, 0.07, 0.6, 0.15, { fill: "0B0F10", r: 0.075 });
    await this.i("signal", c, this.sw - 0.66, 0.085, 0.12);
    await this.i("wifi", c, this.sw - 0.5, 0.085, 0.12);
    await this.i("battery", c, this.sw - 0.34, 0.07, 0.16);
  }
  async header(title, { back = true, right = null, h = 0.82, color = P.tealDark } = {}) {
    this.rr(0, 0, this.sw, h + 0.3, { fill: color, r: 0.25 });
    this.r(0, h, this.sw, 0.32, { fill: this.bg });
    await this.statusBar(true);
    if (back) await this.i("back", P.white, 0.17, 0.44, 0.15);
    if (title) this.t(title, back ? 0.42 : 0.18, 0.39, this.sw - 0.95, 0.26, { fontSize: 11.5, bold: true, color: P.white });
    if (right) await this.i(right, P.white, this.sw - 0.36, 0.43, 0.17);
  }
  bottomNav(items, active) {
    const top = this.sh - 0.52;
    this.rr(0, top - 0.25, this.sw, 0.77, { fill: P.white, r: 0.25 });
    this.r(0, top - 0.25, this.sw, 0.25, { fill: this.bg });
    this.ln(0, top, this.sw, top, { color: P.border, width: 0.75 });
    this.navItems = { items, active, top };
  }
  async drawNavIcons() {
    const { items, active, top } = this.navItems;
    const n = items.length, cell = this.sw / n;
    for (let k = 0; k < n; k++) {
      const c = k === active ? P.teal : "93A3A6";
      await this.i(items[k][0], c, k * cell + cell / 2 - 0.09, top + 0.08, 0.18);
      this.t(items[k][1], k * cell, top + 0.29, cell, 0.16, { fontSize: 8, color: c, bold: k === active, align: "center" });
    }
  }
  card(x, y, w, h, o = {}) { this.rr(x, y, w, h, { fill: P.white, line: P.border, lineW: 0.75, r: 0.09, ...o }); }
  pill(text, x, y, w, color, bg) { this.bx(text, x, y, w, 0.21, { shape: SH.ROUNDED_RECTANGLE, r: 0.105, fill: bg, color, bold: true, fontSize: 8 }); }
  async button(text, x, y, w, h, { fill = P.teal, color = P.white, line = null, iconName = null } = {}) {
    this.bx(iconName ? `      ${text}` : text, x, y, w, h, { shape: SH.ROUNDED_RECTANGLE, r: 0.1, fill, color, line, lineW: 1, bold: true, fontSize: 9.5 });
    if (iconName) {
      const tw = text.length * 0.064 + 0.3;
      await this.i(iconName, color, x + w / 2 - tw / 2, y + h / 2 - 0.075, 0.15);
    }
  }
  async input(label, value, x, y, w, { iconName = null, h = 0.33, muted = false } = {}) {
    if (label) this.t(label, x, y, w, 0.16, { fontSize: 8, color: P.muted, bold: true });
    const by = label ? y + 0.17 : y;
    this.card(x, by, w, h, { r: 0.07 });
    let tx = x + 0.1;
    if (iconName) { await this.i(iconName, P.muted, x + 0.09, by + h / 2 - 0.07, 0.14); tx = x + 0.3; }
    this.t(value, tx, by + 0.02, w - (tx - x) - 0.06, h - 0.04, { fontSize: 8.5, color: muted ? "93A3A6" : P.text, valign: "middle" });
  }
  chip(text, x, y, w, active = false, color = P.teal) {
    this.bx(text, x, y, w, 0.26, {
      shape: SH.ROUNDED_RECTANGLE, r: 0.13, fill: active ? color : P.white, line: active ? color : P.border, lineW: 0.75,
      color: active ? P.white : P.text, bold: active, fontSize: 8,
    });
  }
  async photo(x, y, w, h, kind = "dog", { r = 0.08 } = {}) {
    const look = {
      dog: ["F6DDBF", "B8762C"], dog2: ["E9D3C0", "7A4E2A"], cat: ["E7E3F6", "7C74B8"],
      dogBlack: ["DCE3E6", "2F3B40"], bird: ["DDEFF2", "3D8C99"],
    }[kind] || ["F6DDBF", "B8762C"];
    this.rr(x, y, w, h, { fill: look[0], r });
    const ic = Math.min(w, h) * 0.55;
    const name = kind.startsWith("dog") ? "dog" : kind;
    await this.i(name, look[1], x + (w - ic) / 2, y + (h - ic) / 2, ic);
  }
  async map(x, y, w, h, { pin = true } = {}) {
    this.rr(x, y, w, h, { fill: "DCEBDF", r: 0.09 });
    rect(this.s, this.ox + x + w * 0.62, this.oy + y + 0.08, w * 0.3, h * 0.35, { shape: SH.ROUNDED_RECTANGLE, fill: "C6E2C9", r: 0.06 });
    this.r(x, y + h * 0.48, w, 0.07, { fill: P.white });
    this.r(x + w * 0.3, y, 0.07, h, { fill: P.white });
    this.ln(x + 0.05, y + h - 0.05, x + w * 0.62, y + 0.06, { color: "F5F7F7", width: 3 });
    this.r(x, y + h * 0.78, w * 0.55, 0.05, { fill: "F9E3B4" });
    if (pin) await this.i("pin", P.red, x + w / 2 - 0.13, y + h / 2 - 0.3, 0.26);
  }
  avatar(initials, x, y, d, fill = P.teal) {
    this.bx(initials, x, y, d, d, { shape: SH.OVAL, fill, color: P.white, bold: true, fontSize: 9 });
  }
  async aiCard(x, y, w, h, text) {
    this.rr(x, y, w, h, { fill: P.violetLight, line: "D6D6F5", lineW: 0.75, r: 0.08 });
    await this.i("robot", P.violet, x + 0.1, y + 0.08, 0.16);
    this.t("AI description · may be inaccurate", x + 0.32, y + 0.08, w - 0.4, 0.16, { fontSize: 8, bold: true, color: P.violet });
    this.t(text, x + 0.1, y + 0.27, w - 0.2, h - 0.3, { fontSize: 8, color: P.text });
  }
}

// ------------------------------------------------------------------ app screens
async function screenLogin(p) {
  p.frame(P.white);
  const { sw, P: pad, cw } = p;
  p.rr(0, 0, sw, 1.6, { fill: P.tealDark, r: 0.25 });
  p.r(0, 1.25, sw, 0.7, { shape: SH.OVAL, fill: P.tealDark });
  await p.statusBar(true);
  await p.ci("paw", P.white, P.orange, sw / 2 - 0.31, 0.42, 0.62, 0.55);
  p.t("PAWRESQ", 0, 1.13, sw, 0.32, { fontSize: 17, bold: true, color: P.white, align: "center" });
  p.t("Report · Rescue · Reunite", 0, 1.46, sw, 0.2, { fontSize: 8.5, color: "CFE7E4", align: "center" });
  p.t("Welcome back", pad, 2.12, cw, 0.28, { fontSize: 13, bold: true });
  p.t("Log in to continue", pad, 2.4, cw, 0.18, { fontSize: 8.5, color: P.muted });
  await p.input("Email", "ravi.k@example.com", pad, 2.68, cw, { iconName: "envelope" });
  await p.input("Password", "••••••••••", pad, 3.24, cw, { iconName: "lock" });
  await p.i("eye", P.muted, pad + cw - 0.24, 3.5, 0.14);
  p.t("Forgot password?", pad, 3.8, cw, 0.18, { fontSize: 8, color: P.teal, bold: true, align: "right" });
  await p.button("Log in", pad, 4.05, cw, 0.4);
  p.t([
    { text: "New to PAWRESQ? ", options: { color: P.muted } },
    { text: "Create account", options: { color: P.teal, bold: true } },
  ], 0, 4.55, sw, 0.18, { fontSize: 8.5, align: "center" });
  await p.button("Register as a rescuer", pad, 4.84, cw, 0.34, { fill: P.white, color: P.orange, line: P.orange, iconName: "hands" });
}

async function screenHome(p) {
  p.frame();
  const { sw, P: pad, cw } = p;
  p.bottomNav([["home", "Home"], ["search", "Lost/Found"], ["paw", "Animals"], ["robot", "Assistant"]], 0);
  await p.header("", { back: false, h: 0.95 });
  p.t("Hello, Ravi", 0.18, 0.36, 1.8, 0.26, { fontSize: 13, bold: true, color: P.white });
  await p.i("pin", "CFE7E4", 0.18, 0.66, 0.12);
  p.t("Gachibowli, Hyderabad", 0.34, 0.645, 1.6, 0.16, { fontSize: 8, color: "CFE7E4" });
  await p.i("bell", P.white, sw - 0.38, 0.42, 0.19);
  p.r(sw - 0.24, 0.41, 0.08, 0.08, { shape: SH.OVAL, fill: P.orange });
  // SOS card
  p.rr(pad, 1.08, cw, 0.8, { fill: P.red, r: 0.12 });
  await p.ci("ambulance", P.red, P.white, pad + 0.13, 1.24, 0.48, 0.55);
  p.t("Report an Emergency", pad + 0.72, 1.17, 1.4, 0.24, { fontSize: 11, bold: true, color: P.white });
  p.t("Injured, trapped or sick animal? Get help fast", pad + 0.72, 1.41, 1.38, 0.4, { fontSize: 8, color: P.white });
  // tiles
  const tw = (cw - 0.12) / 2;
  const tiles = [
    ["search", P.violet, P.violetLight, "Lost & Found", "12 active nearby"],
    ["paw", P.teal, P.tealLight, "My Animals", "1 pet · 1 reminder"],
    ["robot", P.orange, P.orangeLight, "Care Assistant", "Ask anything"],
    ["list", P.green, P.greenLight, "My Reports", "1 active"],
  ];
  for (let k = 0; k < 4; k++) {
    const x = pad + (k % 2) * (tw + 0.12), y = 2.0 + Math.floor(k / 2) * 0.9;
    p.card(x, y, tw, 0.8);
    await p.ci(tiles[k][0], tiles[k][1], tiles[k][2], x + 0.12, y + 0.1, 0.34, 0.5);
    p.t(tiles[k][3], x + 0.12, y + 0.48, tw - 0.18, 0.17, { fontSize: 9, bold: true });
    p.t(tiles[k][4], x + 0.12, y + 0.63, tw - 0.18, 0.15, { fontSize: 8, color: P.muted });
  }
  p.t("Recent activity", pad, 3.86, cw, 0.2, { fontSize: 9.5, bold: true });
  p.card(pad, 4.1, cw, 0.66);
  await p.photo(pad + 0.1, 4.2, 0.46, 0.46, "dog");
  p.t("ER-1001", pad + 0.64, 4.18, 0.7, 0.18, { fontSize: 8.5, bold: true });
  p.pill("ON THE WAY", pad + cw - 0.8, 4.18, 0.72, P.orange, P.orangeLight);
  p.t("Injured dog · Arjun is 1.2 km away", pad + 0.64, 4.42, 1.45, 0.3, { fontSize: 8, color: P.muted });
  await p.drawNavIcons();
}

async function screenNotifications(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("Notifications");
  p.t("Mark all read", p.sw - 0.95, 0.43, 0.8, 0.18, { fontSize: 8, color: "CFE7E4", align: "right" });
  const items = [
    ["check", P.green, P.greenLight, "Rescuer accepted", "Arjun Rao accepted ER-1001 and is 1.2 km away.", "2m", true],
    ["ambulance", P.orange, P.orangeLight, "Report submitted", "ER-1001 was sent to 2 nearby rescuers.", "10m", false],
    ["search", P.violet, P.violetLight, "Possible match for Bruno", "A dog found near Kondapur is an 86% match.", "1h", true],
    ["syringe", P.teal, P.tealLight, "Vaccination due soon", "Bruno's rabies booster is due on 2 Jan.", "3h", false],
    ["info", P.muted, "E8EEEF", "Welcome to PAWRESQ", "Add your pet to keep its health records.", "1d", false],
  ];
  p.t("Today", pad, 0.98, cw, 0.18, { fontSize: 8.5, bold: true, color: P.muted });
  let y = 1.2;
  for (const [ic, c, bg, title, msg, time, unread] of items) {
    p.card(pad, y, cw, 0.74, unread ? { fill: "F7FBFB" } : {});
    await p.ci(ic, c, bg, pad + 0.1, y + 0.12, 0.38, 0.5);
    p.t(title, pad + 0.58, y + 0.09, 1.3, 0.18, { fontSize: 8.5, bold: true });
    p.t(time, pad + cw - 0.5, y + 0.09, 0.4, 0.16, { fontSize: 8, color: P.muted, align: "right" });
    p.t(msg, pad + 0.58, y + 0.3, cw - 0.72, 0.4, { fontSize: 8, color: P.muted });
    if (unread) p.r(pad + cw - 0.15, y + 0.33, 0.08, 0.08, { shape: SH.OVAL, fill: P.orange });
    y += 0.82;
  }
}

async function screenReportDetails(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("Report Emergency");
  p.t("Step 1 of 2 · Details", pad, 0.97, cw, 0.17, { fontSize: 8, color: P.muted, bold: true });
  p.rr(pad, 1.17, cw, 0.05, { fill: P.border, r: 0.025 });
  p.rr(pad, 1.17, cw / 2, 0.05, { fill: P.teal, r: 0.025 });
  p.t("Photos", pad, 1.31, cw, 0.18, { fontSize: 9, bold: true });
  await p.photo(pad, 1.51, 0.62, 0.62, "dog");
  await p.photo(pad + 0.72, 1.51, 0.62, 0.62, "dog2");
  p.rr(pad + 1.44, 1.51, 0.62, 0.62, { fill: P.white, line: P.teal, lineW: 1, dash: "dash", r: 0.08 });
  await p.i("camera", P.teal, pad + 1.65, 1.6, 0.2);
  p.t("Add", pad + 1.44, 1.86, 0.62, 0.16, { fontSize: 8, color: P.teal, bold: true, align: "center" });
  p.t("Animal type", pad, 2.25, cw, 0.18, { fontSize: 9, bold: true });
  const at = ["Dog", "Cat", "Cow", "Bird"];
  at.forEach((a, k) => p.chip(a, pad + k * 0.545, 2.46, 0.5, k === 0));
  ["Goat", "Sheep", "Other"].forEach((a, k) => p.chip(a, pad + k * 0.545, 2.78, 0.5));
  p.t("What happened?", pad, 3.13, cw, 0.18, { fontSize: 9, bold: true });
  ["Injured", "Accident", "Sick"].forEach((a, k) => p.chip(a, pad + k * 0.725, 3.34, 0.68, k === 0, P.red));
  ["Trapped", "Abandoned", "In danger"].forEach((a, k) => p.chip(a, pad + k * 0.725, 3.66, 0.68));
  p.t("Description", pad, 4.02, cw, 0.18, { fontSize: 9, bold: true });
  p.card(pad, 4.22, cw, 0.56, { r: 0.07 });
  p.t("Brown dog near the bus stop, limping with a wound on its back leg.", pad + 0.1, 4.27, cw - 0.2, 0.48, { fontSize: 8.5 });
  await p.button("Next: Location", pad, 4.88, cw, 0.38);
}

async function screenReportLocation(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("Report Emergency");
  p.t("Step 2 of 2 · Location", pad, 0.97, cw, 0.17, { fontSize: 8, color: P.muted, bold: true });
  p.rr(pad, 1.17, cw, 0.05, { fill: P.teal, r: 0.025 });
  await p.map(pad, 1.32, cw, 1.45);
  p.bx("Your location", pad + 0.1, 1.42, 0.85, 0.22, { shape: SH.ROUNDED_RECTANGLE, r: 0.11, fill: P.white, fontSize: 8, bold: true, color: P.tealDark });
  await p.button("Use current GPS location", pad, 2.85, cw, 0.3, { fill: P.white, color: P.teal, line: P.teal, iconName: "crosshairs" });
  p.card(pad, 3.23, cw, 0.5);
  await p.i("pin", P.red, pad + 0.1, 3.33, 0.16);
  p.t("Near Gachibowli bus stop", pad + 0.32, 3.29, cw - 0.4, 0.18, { fontSize: 8.5, bold: true });
  p.t("17.4401, 78.3489 · GPS accuracy 12 m", pad + 0.32, 3.49, cw - 0.4, 0.16, { fontSize: 8, color: P.muted });
  await p.input("Contact number", "+91 90000 00002", pad, 3.82, cw, { iconName: "phone" });
  p.rr(pad, 4.42, cw, 0.34, { fill: P.amberLight, r: 0.07 });
  await p.i("info", P.amber, pad + 0.09, 4.51, 0.15);
  p.t("Nearby rescuers are alerted as soon as you submit.", pad + 0.3, 4.46, cw - 0.38, 0.28, { fontSize: 8, color: "7A5A12" });
  await p.button("Submit Emergency", pad, 4.86, cw, 0.38, { fill: P.red, iconName: "ambulance" });
}

async function screenTrack(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("ER-1001");
  p.card(pad, 0.98, cw, 0.78);
  await p.photo(pad + 0.1, 1.08, 0.58, 0.58, "dog");
  p.t("Injured dog", pad + 0.78, 1.06, 1.2, 0.2, { fontSize: 10, bold: true });
  p.pill("ON THE WAY", pad + 0.78, 1.3, 0.78, P.orange, P.orangeLight);
  p.t("Gachibowli · 10:02 AM", pad + 0.78, 1.54, 1.3, 0.16, { fontSize: 8, color: P.muted });
  await p.aiCard(pad, 1.84, cw, 0.72, "A brown dog lying beside the road with a visible wound on its left hind leg.");
  p.card(pad, 2.64, cw, 0.56);
  p.avatar("AR", pad + 0.1, 2.73, 0.38);
  p.t("Arjun Rao", pad + 0.56, 2.7, 1.2, 0.18, { fontSize: 9, bold: true });
  p.t("Rescuer · 1.2 km away", pad + 0.56, 2.9, 1.2, 0.16, { fontSize: 8, color: P.muted });
  await p.ci("phone", P.white, P.green, pad + cw - 0.45, 2.75, 0.34, 0.45);
  p.t("Progress", pad, 3.29, cw, 0.18, { fontSize: 9, bold: true });
  const steps = [
    ["Submitted", "10:02", "done"], ["2 nearby rescuers alerted", "10:02", "done"],
    ["Accepted by Arjun", "10:04", "done"], ["On the way", "10:06", "now"],
    ["Rescued", "", "todo"], ["Closed by admin", "", "todo"],
  ];
  let y = 3.52;
  steps.forEach(([label, time, st], k) => {
    const fill = st === "done" ? P.green : st === "now" ? P.orange : P.white;
    const ln = st === "todo" ? P.grey : fill;
    if (k < steps.length - 1) p.ln(pad + 0.08, y + 0.17, pad + 0.08, y + 0.31, { color: st === "done" ? P.green : P.grey, width: 1.5 });
    p.r(pad, y + 0.01, 0.16, 0.16, { shape: SH.OVAL, fill, line: ln, lineW: 1.25 });
    p.t(label, pad + 0.3, y, 1.4, 0.18, { fontSize: 8.5, bold: st === "now", color: st === "todo" ? P.muted : P.text });
    if (time) p.t(time, pad + cw - 0.55, y, 0.55, 0.18, { fontSize: 8, color: P.muted, align: "right" });
    y += 0.3;
  });
}

async function screenRescuerHome(p) {
  p.frame();
  const { sw, P: pad, cw } = p;
  p.bottomNav([["list", "Requests"], ["ambulance", "My Rescues"], ["history", "History"], ["user", "Profile"]], 0);
  await p.header("", { back: false, h: 0.95 });
  p.t("Hello, Arjun", 0.18, 0.36, 1.8, 0.26, { fontSize: 13, bold: true, color: P.white });
  p.bx("Approved rescuer", 0.18, 0.65, 1.0, 0.2, { shape: SH.ROUNDED_RECTANGLE, r: 0.1, fill: P.green, color: P.white, bold: true, fontSize: 8 });
  await p.i("bell", P.white, sw - 0.38, 0.42, 0.19);
  p.card(pad, 1.08, cw, 0.72);
  p.t("Available for rescues", pad + 0.12, 1.16, 1.5, 0.2, { fontSize: 9.5, bold: true });
  p.rr(pad + cw - 0.58, 1.16, 0.46, 0.24, { fill: P.green, r: 0.12 });
  p.r(pad + cw - 0.35, 1.18, 0.2, 0.2, { shape: SH.OVAL, fill: P.white });
  await p.i("pin", P.muted, pad + 0.12, 1.48, 0.12);
  p.t("Location updated 2 min ago", pad + 0.28, 1.46, 1.4, 0.16, { fontSize: 8, color: P.muted });
  p.t("Refresh", pad + cw - 0.62, 1.46, 0.5, 0.16, { fontSize: 8, color: P.teal, bold: true, align: "right" });
  p.t("New requests near you", pad, 1.92, 1.6, 0.2, { fontSize: 9.5, bold: true });
  p.bx("2", pad + cw - 0.26, 1.92, 0.24, 0.2, { shape: SH.ROUNDED_RECTANGLE, r: 0.1, fill: P.orange, color: P.white, bold: true, fontSize: 8 });
  const reqs = [
    ["dog", "Injured dog", "INJURED", P.red, P.redLight, "1.2 km · 2 min ago"],
    ["cat", "Trapped cat", "TRAPPED", P.amber, P.amberLight, "3.4 km · 6 min ago"],
  ];
  let y = 2.16;
  for (const [kind, title, tag, c, bg, meta] of reqs) {
    p.card(pad, y, cw, 1.24);
    await p.photo(pad + 0.1, y + 0.1, 0.62, 0.62, kind);
    p.t(title, pad + 0.82, y + 0.08, 1.2, 0.2, { fontSize: 10, bold: true });
    p.pill(tag, pad + 0.82, y + 0.32, 0.66, c, bg);
    p.t(meta, pad + 0.82, y + 0.57, 1.3, 0.16, { fontSize: 8, color: P.muted });
    await p.button("Reject", pad + 0.1, y + 0.82, 0.92, 0.32, { fill: P.white, color: P.red, line: P.red });
    await p.button("Accept", pad + 1.12, y + 0.82, 0.93, 0.32, { fill: P.green });
    y += 1.32;
  }
  await p.drawNavIcons();
}

async function screenRequestDetail(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("Rescue Request");
  await p.photo(pad, 0.98, cw, 1.15, "dog", { r: 0.1 });
  p.bx("1 / 2", pad + cw - 0.5, 1.86, 0.42, 0.2, { shape: SH.ROUNDED_RECTANGLE, r: 0.1, fill: P.white, fontSize: 8, bold: true });
  p.t("Injured dog", pad, 2.2, 1.4, 0.24, { fontSize: 12, bold: true });
  p.pill("INJURED", pad + cw - 0.68, 2.23, 0.68, P.red, P.redLight);
  p.t("Reported 10:02 AM · 1.2 km away", pad, 2.45, cw, 0.17, { fontSize: 8, color: P.muted });
  await p.aiCard(pad, 2.68, cw, 0.68, "A brown dog lying beside the road with a visible wound on its left hind leg.");
  p.t("Reporter's note", pad, 3.43, cw, 0.17, { fontSize: 8.5, bold: true });
  p.t("Brown dog near the bus stop, limping with a wound on its back leg.", pad, 3.61, cw, 0.34, { fontSize: 8.5 });
  await p.map(pad, 4.0, cw, 0.66, { pin: false });
  await p.i("pin", P.red, pad + 0.45, 4.17, 0.22);
  p.bx("      Open in Maps", pad + cw - 1.05, 4.38, 0.96, 0.22, { shape: SH.ROUNDED_RECTANGLE, r: 0.11, fill: P.white, fontSize: 8, bold: true, color: P.teal });
  await p.i("route", P.teal, pad + cw - 0.98, 4.42, 0.13);
  await p.button("Reject", pad, 4.84, 0.9, 0.4, { fill: P.white, color: P.red, line: P.red });
  await p.button("Accept Rescue", pad + 1.0, 4.84, 1.15, 0.4, { fill: P.green });
}

async function screenActiveRescue(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("Active Rescue");
  p.card(pad, 0.98, cw, 0.72);
  p.t("ER-1001 · Injured dog", pad + 0.12, 1.05, 1.6, 0.2, { fontSize: 9.5, bold: true });
  p.t("Current status", pad + 0.12, 1.3, 0.9, 0.16, { fontSize: 8, color: P.muted });
  p.pill("ON THE WAY", pad + 0.12, 1.47, 0.78, P.orange, P.orangeLight);
  await p.button("Directions", pad + cw - 0.98, 1.35, 0.88, 0.28, { fill: P.white, color: P.teal, line: P.teal });
  p.t("Update status", pad, 1.78, cw, 0.2, { fontSize: 9.5, bold: true });
  p.rr(pad, 1.98, cw, 0.36, { fill: P.greenLight, line: "BFE3D0", lineW: 0.75, r: 0.08 });
  await p.i("check", P.green, pad + 0.1, 2.07, 0.18);
  p.t("On the way", pad + 0.36, 2.07, 1.2, 0.18, { fontSize: 8.5 });
  p.t("10:06", pad + cw - 0.55, 2.07, 0.45, 0.18, { fontSize: 8, color: P.muted, align: "right" });
  p.rr(pad, 2.4, cw, 0.36, { fill: P.white, line: P.teal, lineW: 1.5, r: 0.08 });
  p.r(pad + 0.1, 2.49, 0.18, 0.18, { shape: SH.OVAL, fill: P.white, line: P.teal, lineW: 1.5 });
  p.t("Animal rescued", pad + 0.36, 2.49, 1.4, 0.18, { fontSize: 8.5, bold: true, color: P.tealDark });
  p.rr(pad, 2.82, cw, 0.36, { fill: P.white, line: P.border, lineW: 0.75, r: 0.08 });
  p.r(pad + 0.1, 2.91, 0.18, 0.18, { shape: SH.OVAL, fill: P.white, line: P.red, lineW: 1.25 });
  p.t("Unable to rescue", pad + 0.36, 2.91, 1.0, 0.18, { fontSize: 8.5, color: P.red });
  p.t("reason needed", pad + cw - 0.85, 2.92, 0.75, 0.16, { fontSize: 8, color: P.muted, align: "right" });
  p.t("Rescue notes", pad, 3.27, cw, 0.18, { fontSize: 9, bold: true });
  p.card(pad, 3.46, cw, 0.5, { r: 0.07 });
  p.t("Wound cleaned and bandaged. Taking him to the shelter.", pad + 0.1, 3.51, cw - 0.2, 0.42, { fontSize: 8.5 });
  p.t("Completion photo (optional)", pad, 4.04, cw, 0.18, { fontSize: 9, bold: true });
  await p.photo(pad, 4.24, 0.5, 0.5, "dog");
  p.rr(pad + 0.6, 4.24, 0.5, 0.5, { fill: P.white, line: P.teal, lineW: 1, dash: "dash", r: 0.08 });
  await p.i("camera", P.teal, pad + 0.76, 4.4, 0.18);
  await p.button("Save Update", pad, 4.86, cw, 0.38);
}

async function screenLFList(p) {
  p.frame();
  const { sw, P: pad, cw } = p;
  p.bottomNav([["home", "Home"], ["search", "Lost/Found"], ["paw", "Animals"], ["robot", "Assistant"]], 1);
  await p.header("Lost & Found", { back: false, right: "filter" });
  p.rr(pad, 0.98, cw, 0.32, { fill: "E3EAEB", r: 0.16 });
  p.bx("Lost (12)", pad + 0.03, 1.01, cw / 2 - 0.03, 0.26, { shape: SH.ROUNDED_RECTANGLE, r: 0.13, fill: P.white, bold: true, color: P.tealDark, fontSize: 8.5 });
  p.t("Found (8)", pad + cw / 2, 1.06, cw / 2, 0.18, { fontSize: 8.5, color: P.muted, align: "center" });
  p.card(pad, 1.38, cw, 0.32, { r: 0.16 });
  await p.i("search", P.muted, pad + 0.12, 1.47, 0.14);
  p.t("Search breed, colour, area", pad + 0.34, 1.45, 1.6, 0.18, { fontSize: 8.5, color: "93A3A6" });
  p.chip("Dog", pad, 1.78, 0.5, true);
  p.chip("Cat", pad + 0.56, 1.78, 0.45);
  p.chip("Within 5 km", pad + 1.07, 1.78, 0.85, true);
  const items = [
    ["dog", "Bruno · Labrador", "Brown · red collar", "Kondapur · 18 Dec"],
    ["dogBlack", "Rocky · Indie dog", "Black · torn left ear", "Gachibowli · 17 Dec"],
    ["dog2", "Max · Beagle", "Tan & white · blue collar", "Madhapur · 16 Dec"],
  ];
  let y = 2.14;
  for (const [kind, name, look, where] of items) {
    p.card(pad, y, cw, 0.74);
    await p.photo(pad + 0.08, y + 0.08, 0.58, 0.58, kind);
    p.t(name, pad + 0.76, y + 0.07, 1.0, 0.18, { fontSize: 9, bold: true });
    p.t(look, pad + 0.76, y + 0.28, 1.35, 0.16, { fontSize: 8 });
    await p.i("pin", P.muted, pad + 0.76, y + 0.5, 0.11);
    p.t(where, pad + 0.9, y + 0.48, 1.2, 0.16, { fontSize: 8, color: P.muted });
    p.pill("LOST", pad + cw - 0.48, y + 0.08, 0.4, P.red, P.redLight);
    y += 0.8;
  }
  p.bx("      Report", sw - 1.02, 4.5, 0.88, 0.32, { shape: SH.ROUNDED_RECTANGLE, r: 0.16, fill: P.orange, color: P.white, bold: true, fontSize: 9, shadow: shadow({ blur: 6, offset: 2, opacity: 0.25 }) });
  await p.i("plus", P.white, sw - 0.9, 4.59, 0.14);
  await p.drawNavIcons();
}

async function screenFoundForm(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("Report Lost / Found");
  p.rr(pad, 0.98, cw, 0.3, { fill: "E3EAEB", r: 0.15 });
  p.t("Lost", pad, 1.03, cw / 2, 0.18, { fontSize: 8.5, color: P.muted, align: "center" });
  p.bx("Found", pad + cw / 2, 1.01, cw / 2 - 0.03, 0.24, { shape: SH.ROUNDED_RECTANGLE, r: 0.12, fill: P.white, bold: true, color: P.green, fontSize: 8.5 });
  p.t("Photos", pad, 1.36, cw, 0.18, { fontSize: 9, bold: true });
  await p.photo(pad, 1.55, 0.56, 0.56, "dog");
  p.rr(pad + 0.66, 1.55, 0.56, 0.56, { fill: P.white, line: P.teal, lineW: 1, dash: "dash", r: 0.08 });
  await p.i("camera", P.teal, pad + 0.85, 1.72, 0.18);
  p.t("Animal type", pad, 2.18, cw, 0.18, { fontSize: 9, bold: true });
  ["Dog", "Cat", "Bird", "Other"].forEach((a, k) => p.chip(a, pad + k * 0.545, 2.37, 0.5, k === 0));
  await p.input("Breed", "Labrador (unsure)", pad, 2.72, 1.04, { h: 0.3 });
  await p.input("Colour", "Brown", pad + 1.11, 2.72, 1.04, { h: 0.3 });
  await p.input("Identifying marks", "Red collar, white chest patch", pad, 3.25, cw, { h: 0.3 });
  p.t("Where & when found", pad, 3.78, cw, 0.16, { fontSize: 8, color: P.muted, bold: true });
  await p.input("", "Kondapur metro", pad, 3.95, 1.3, { iconName: "pin", h: 0.3 });
  await p.input("", "19 Dec", pad + 1.37, 3.95, 0.78, { iconName: "calendar", h: 0.3 });
  p.rr(pad, 4.36, cw, 0.38, { fill: P.violetLight, r: 0.07 });
  await p.i("search", P.violet, pad + 0.09, 4.47, 0.14);
  p.t("We'll compare your photo with lost reports nearby.", pad + 0.3, 4.4, cw - 0.38, 0.32, { fontSize: 8, color: "3E3E9E" });
  await p.button("Submit Report", pad, 4.86, cw, 0.38);
}

async function screenMatches(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("Possible Matches");
  p.t("Compared with lost reports nearby. Check carefully before contacting.", pad, 0.96, cw, 0.32, { fontSize: 8, color: P.muted });
  p.card(pad, 1.32, cw, 2.52, { shadowOn: { blur: 6, offset: 2, opacity: 0.12 } });
  await p.photo(pad + 0.1, 1.42, 0.93, 0.85, "dog");
  await p.photo(pad + 1.12, 1.42, 0.93, 0.85, "dog");
  p.t("You found · 19 Dec", pad + 0.1, 2.3, 0.93, 0.16, { fontSize: 8, color: P.muted, align: "center" });
  p.t("Bruno · lost 18 Dec", pad + 1.12, 2.3, 0.93, 0.16, { fontSize: 8, color: P.muted, align: "center" });
  p.t("86%", pad + 0.1, 2.48, 0.62, 0.36, { fontSize: 18, bold: true, color: P.teal });
  p.t("match score", pad + 0.72, 2.6, 1.0, 0.18, { fontSize: 8, color: P.muted });
  p.rr(pad + 0.1, 2.88, cw - 0.2, 0.06, { fill: P.border, r: 0.03 });
  p.rr(pad + 0.1, 2.88, (cw - 0.2) * 0.86, 0.06, { fill: P.teal, r: 0.03 });
  p.chip("Same type", pad + 0.1, 3.02, 0.64);
  p.chip("Brown", pad + 0.8, 3.02, 0.48);
  p.chip("2.1 km", pad + 1.34, 3.02, 0.5);
  await p.button("Not a match", pad + 0.1, 3.4, 0.86, 0.34, { fill: P.white, color: P.muted, line: P.border });
  await p.button("Contact owner", pad + 1.03, 3.4, 1.02, 0.34);
  p.card(pad, 3.94, cw, 0.6);
  await p.photo(pad + 0.08, 4.02, 0.44, 0.44, "dogBlack");
  p.t("Rocky · Indie dog", pad + 0.62, 4.03, 1.2, 0.18, { fontSize: 9, bold: true });
  p.t("61% match · 6.5 km away", pad + 0.62, 4.24, 1.3, 0.16, { fontSize: 8, color: P.muted });
  await p.i("chevron", P.muted, pad + cw - 0.24, 4.17, 0.14);
  p.rr(pad, 4.64, cw, 0.5, { fill: P.amberLight, r: 0.07 });
  await p.i("info", P.amber, pad + 0.09, 4.72, 0.15);
  p.t("A match score is a hint, not proof. Compare photos and marks.", pad + 0.3, 4.68, cw - 0.38, 0.44, { fontSize: 8, color: "7A5A12" });
}

async function screenAnimalProfile(p) {
  p.frame();
  const { sw, P: pad, cw } = p;
  p.bottomNav([["home", "Home"], ["search", "Lost/Found"], ["paw", "Animals"], ["robot", "Assistant"]], 2);
  await p.header("My Animals", { back: false, right: "plus" });
  p.card(pad, 0.98, cw, 1.0);
  p.r(pad + 0.12, 1.12, 0.72, 0.72, { shape: SH.OVAL, fill: "F6DDBF" });
  await p.i("dog", "B8762C", pad + 0.29, 1.29, 0.38);
  p.t("Bruno", pad + 0.96, 1.08, 1.1, 0.26, { fontSize: 13, bold: true });
  p.t("Labrador · Male · 3 yrs", pad + 0.96, 1.36, 1.15, 0.18, { fontSize: 8.5, color: P.muted });
  p.pill("Brown", pad + 0.96, 1.62, 0.45, P.tealDark, P.tealLight);
  p.pill("Red collar", pad + 1.45, 1.62, 0.6, P.tealDark, P.tealLight);
  const tabs = ["Health", "Documents", "Reminders"];
  tabs.forEach((t, k) => {
    const x = pad + k * (cw / 3);
    p.t(t, x, 2.08, cw / 3, 0.2, { fontSize: 9, bold: k === 0, color: k === 0 ? P.teal : P.muted, align: "center" });
  });
  p.rr(pad + 0.12, 2.31, cw / 3 - 0.24, 0.04, { fill: P.teal, r: 0.02 });
  p.ln(pad, 2.35, pad + cw, 2.35, { color: P.border, width: 0.75 });
  const recs = [
    ["syringe", P.green, P.greenLight, "Rabies vaccine", "Vaccination · 2 Jan 2026", false],
    ["pills", P.teal, P.tealLight, "Deworming tablet", "Deworming · 10 Oct 2026", false],
    ["stetho", P.violet, P.violetLight, "Ear infection check", "Vet visit · 21 Nov 2026", true],
  ];
  let y = 2.46;
  for (const [ic, c, bg, title, sub, doc] of recs) {
    p.card(pad, y, cw, 0.54);
    await p.ci(ic, c, bg, pad + 0.1, y + 0.1, 0.34, 0.5);
    p.t(title, pad + 0.54, y + 0.08, 1.3, 0.18, { fontSize: 9, bold: true });
    p.t(sub, pad + 0.54, y + 0.28, 1.3, 0.16, { fontSize: 8, color: P.muted });
    await p.i(doc ? "clip" : "chevron", P.muted, pad + cw - 0.25, y + 0.2, 0.14);
    y += 0.62;
  }
  p.rr(pad, 4.34, cw, 0.42, { fill: P.amberLight, r: 0.07 });
  await p.i("bell", P.amber, pad + 0.1, 4.47, 0.15);
  p.t("Rabies booster due 2 Jan 2027", pad + 0.33, 4.45, cw - 0.4, 0.2, { fontSize: 8.5, bold: true, color: "7A5A12" });
  await p.drawNavIcons();
}

async function screenReminders(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("Bruno · Reminders");
  p.t("Upcoming", pad, 0.97, cw, 0.2, { fontSize: 9.5, bold: true });
  const rem = [["02", "JAN", "Rabies booster", "Vaccination · in 13 days"], ["10", "JAN", "Next deworming", "Deworming · in 21 days"]];
  let y = 1.2;
  for (const [d, m, title, sub] of rem) {
    p.card(pad, y, cw, 0.58);
    p.rr(pad + 0.09, y + 0.08, 0.42, 0.42, { fill: P.tealLight, r: 0.07 });
    p.t(d, pad + 0.09, y + 0.1, 0.42, 0.22, { fontSize: 11, bold: true, color: P.tealDark, align: "center" });
    p.t(m, pad + 0.09, y + 0.31, 0.42, 0.16, { fontSize: 8, bold: true, color: P.teal, align: "center" });
    p.t(title, pad + 0.62, y + 0.1, 1.3, 0.18, { fontSize: 9, bold: true });
    p.t(sub, pad + 0.62, y + 0.31, 1.3, 0.16, { fontSize: 8, color: P.muted });
    await p.i("bell", P.orange, pad + cw - 0.27, y + 0.2, 0.16);
    y += 0.66;
  }
  p.rr(pad, 2.55, cw, 0.34, { fill: P.white, line: P.teal, lineW: 1, dash: "dash", r: 0.08 });
  p.t("+  Add reminder", pad, 2.62, cw, 0.2, { fontSize: 9, bold: true, color: P.teal, align: "center" });
  p.t("Documents", pad, 3.02, cw, 0.2, { fontSize: 9.5, bold: true });
  const docs = [["pdf", P.red, "Vaccination certificate.pdf", "240 KB · 2 Jan 2026"], ["fileimg", P.violet, "Prescription – Nov.jpg", "1.1 MB · 21 Nov 2026"]];
  y = 3.24;
  for (const [ic, c, name, meta] of docs) {
    p.card(pad, y, cw, 0.46);
    await p.i(ic, c, pad + 0.12, y + 0.11, 0.24);
    p.t(name, pad + 0.46, y + 0.06, 1.65, 0.18, { fontSize: 8.5, bold: true });
    p.t(meta, pad + 0.46, y + 0.25, 1.6, 0.16, { fontSize: 8, color: P.muted });
    y += 0.52;
  }
  await p.button("Upload document", pad, 4.33, cw, 0.34, { fill: P.white, color: P.teal, line: P.teal, iconName: "upload" });
  await p.i("lock", P.muted, pad + 0.12, 4.79, 0.12);
  p.t("Private: only you can see these files.", pad + 0.3, 4.77, cw - 0.3, 0.17, { fontSize: 8, color: P.muted });
}

async function screenAssistant(p) {
  p.frame();
  const { P: pad, cw } = p;
  await p.header("Care Assistant");
  p.rr(pad, 0.98, cw, 0.36, { fill: P.amberLight, r: 0.07 });
  await p.i("info", P.amber, pad + 0.09, 1.08, 0.15);
  p.t("General guidance only. In an emergency, contact a vet.", pad + 0.3, 1.01, cw - 0.36, 0.32, { fontSize: 8, color: "7A5A12" });
  p.rr(pad + 0.42, 1.44, cw - 0.42, 0.46, { fill: P.teal, r: 0.1 });
  p.t("I found an injured puppy on the road. What should I do?", pad + 0.52, 1.48, cw - 0.6, 0.4, { fontSize: 8.5, color: P.white });
  p.rr(pad, 2.0, cw - 0.2, 1.62, { fill: P.white, line: P.border, lineW: 0.75, r: 0.1 });
  const steps = [
    "Move it away from traffic only if it is safe for you.",
    "Approach slowly and gently cover it with a towel.",
    "Do not give food, water or any medicine.",
    "Contact a vet, or report an emergency in PAWRESQ.",
  ];
  p.t([
    { text: "Here's what you can do safely:", options: { bold: true, breakLine: true } },
    ...steps.map((st, k) => ({ text: `${k + 1}. ${st}`, options: { breakLine: k < steps.length - 1 } })),
  ], pad + 0.1, 2.07, cw - 0.4, 1.5, { fontSize: 8.5, paraSpaceAfter: 2 });
  p.t("Sources", pad, 3.7, 0.5, 0.18, { fontSize: 8, color: P.muted, bold: true });
  p.chip("Rescue guide p.4", pad + 0.5, 3.66, 0.9);
  p.chip("Dog care", pad + 1.46, 3.66, 0.62);
  p.rr(pad, 4.04, cw - 0.2, 0.38, { fill: P.redLight, r: 0.08 });
  await p.i("warn", P.red, pad + 0.1, 4.15, 0.15);
  p.t("Bleeding heavily? Report an emergency", pad + 0.33, 4.13, cw - 0.55, 0.2, { fontSize: 8, bold: true, color: P.red });
  p.rr(pad, 4.88, cw, 0.38, { fill: P.white, line: P.border, lineW: 0.75, r: 0.19 });
  p.t("Ask about animal care…", pad + 0.15, 4.98, 1.5, 0.2, { fontSize: 8.5, color: "93A3A6" });
  await p.ci("send", P.white, P.teal, pad + cw - 0.34, 4.92, 0.3, 0.5);
}

// ------------------------------------------------------------------ layouts
function defineLayouts() {
  pres.defineSlideMaster({
    title: "TITLE",
    background: { color: P.tealDark },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.2, w: 7.4, h: 1.3, fontSize: 54, bold: true, color: P.white, align: "left", valign: "bottom", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "subtitle", type: "body", x: 0.8, y: 3.65, w: 7.0, h: 1.1, fontSize: 20, color: "CFE7E4", align: "left", valign: "top", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: P.white },
    objects: [
      { placeholder: { options: { name: "kicker", type: "body", x: 0.6, y: 0.3, w: 9, h: 0.3, fontSize: 12, bold: true, color: P.orange, align: "left", margin: 0, valign: "top" }, text: "" } },
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.58, w: 12.1, h: 0.7, fontSize: 30, bold: true, color: P.tealDark, align: "left", margin: 0, valign: "top" }, text: "" } },
    ],
    slideNumber: { x: 12.25, y: 7.08, w: 0.7, h: 0.3, fontSize: 10, color: P.muted, align: "right" },
  });
}
function content(section, kicker, title) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(kicker, { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  return s;
}

// ------------------------------------------------------------------ slides
async function slideTitle() {
  pres.addSection({ title: "Introduction" });
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Introduction" });
  s.addText("PAWRESQ", { placeholder: "title" });
  s.addText("An AI-Driven Platform for Smart Animal Emergency Response and Rescue", { placeholder: "subtitle" });
  await circleIcon(s, "paw", P.white, P.orange, 0.8, 1.05, 0.95, 0.55);
  T(s, "Report  ·  Rescue  ·  Reunite  ·  Remember", 0.8, 5.0, 7.2, 0.4, { fontSize: 18, bold: true, color: P.orange });
  T(s, "Project review  |  Mobile app (Flutter) · FastAPI · MySQL · AI", 0.8, 6.55, 7.6, 0.35, { fontSize: 13, color: "9CC7C3" });
  rect(s, 8.4, 0.85, 5.8, 5.8, { shape: SH.OVAL, fill: P.teal, transparency: 50 });
  const ph = new Phone(s, 9.95, 0.98);
  await screenHome(ph);
  s.addNotes("Introduce PAWRESQ: one mobile app that connects people who find animals in trouble with nearby volunteer rescuers, helps reunite lost pets with owners, keeps pets' health records, and answers general animal-care questions. The phone on the right is the real home screen design.");
}

async function slideProblem() {
  pres.addSection({ title: "Problem Description" });
  const s = content("Problem Description", "PROBLEM DESCRIPTION", "Animal emergencies need faster, connected help");
  T(s, "Today there is no single place to report an animal in trouble, coordinate a rescue, find a lost pet, or keep its health records.", 0.6, 1.55, 3.75, 2.2, { fontSize: 19, color: P.tealDark });
  T(s, "Result: rescues are delayed, lost pets rarely get home, and vaccinations are missed.", 0.6, 3.85, 3.75, 1.1, { fontSize: 15, italic: true, color: P.orange });
  await circleIcon(s, "dog", P.teal, P.tealLight, 0.6, 5.3, 1.45, 0.55);
  const cards = [
    ["question", "Whom do I call?", "People see injured animals but don't know whom to contact."],
    ["unlink", "Disconnected rescue", "Reporting and rescuer coordination happen in separate places."],
    ["hourglass", "Slow response", "Rescue waits when one administrator has to coordinate everything."],
    ["search", "Lost pets stay lost", "Lost and found posts are scattered across groups and pages."],
    ["syringe", "Forgotten health history", "Owners forget vaccinations, treatments and vet visits."],
    ["book", "Unreliable advice", "People lack trustworthy, general animal-care guidance."],
  ];
  for (let k = 0; k < 6; k++) {
    const x = 4.75 + (k % 3) * 2.7, y = 1.55 + Math.floor(k / 3) * 2.8;
    rect(s, x, y, 2.55, 2.6, { shape: SH.ROUNDED_RECTANGLE, fill: P.light, r: 0.12 });
    await circleIcon(s, cards[k][0], P.red, P.redLight, x + 0.25, y + 0.25, 0.65, 0.5);
    T(s, cards[k][1], x + 0.25, y + 1.05, 2.1, 0.6, { fontSize: 15, bold: true, color: P.tealDark });
    T(s, cards[k][2], x + 0.25, y + 1.65, 2.1, 0.85, { fontSize: 12, color: P.muted });
  }
  s.addNotes("Explain the six real-world gaps. Key point: the people who find an animal, the people who can rescue it, and the owners who lost it are not connected. PAWRESQ connects them in one app.");
}

async function slideSolution() {
  const s = content("Problem Description", "PROPOSED SOLUTION", "PAWRESQ brings rescue, reunion and care into one app");
  const mods = [
    ["ambulance", P.red, "Emergency Reporting", "AI photo description (trial)", ["Report with photo + GPS location", "In-app request to nearby rescuers", "First rescuer to accept gets the case; admin can assign"]],
    ["search", P.violet, "Lost & Found", "AI: CLIP image matching", ["Post lost or found animals", "Photos compared to suggest matches", "Owners verify and mark Reunited"]],
    ["notes", P.green, "Animal Records", "Private to the owner", ["Profiles, vaccinations, vet visits", "Store certificates and prescriptions", "Reminders for upcoming doses"]],
    ["robot", P.orange, "Care Assistant", "AI: LLM + RAG", ["Answers general care questions", "Grounded in a curated knowledge base", "Never diagnoses or prescribes"]],
  ];
  for (let k = 0; k < 4; k++) {
    const [ic, c, title, tag, bullets] = mods[k];
    const x = 0.6 + k * 3.07, y = 1.5;
    rect(s, x, y, 2.92, 3.55, { shape: SH.ROUNDED_RECTANGLE, fill: P.white, line: P.border, lineW: 1, r: 0.12 });
    await circleIcon(s, ic, P.white, c, x + 0.25, y + 0.25, 0.7, 0.5);
    T(s, title, x + 0.25, y + 1.08, 2.5, 0.4, { fontSize: 17, bold: true, color: P.tealDark });
    T(s, tag, x + 0.25, y + 1.48, 2.5, 0.28, { fontSize: 11, bold: true, color: c });
    T(s, bullets.map((b, i) => ({ text: b, options: { bullet: true, breakLine: i < bullets.length - 1 } })), x + 0.25, y + 1.85, 2.5, 1.6, { fontSize: 12.5, paraSpaceAfter: 6 });
  }
  T(s, "Who uses it", 0.6, 5.25, 4, 0.3, { fontSize: 13, bold: true, color: P.tealDark });
  const roles = [
    ["user", P.teal, "Public User", "Reports emergencies, posts lost/found, keeps pet records"],
    ["hands", P.orange, "Rescuer", "Approved volunteer who accepts nearby rescue requests"],
    ["shield", P.violet, "Admin / NGO Coordinator", "Approves rescuers, monitors and assigns cases"],
  ];
  for (let k = 0; k < 3; k++) {
    const x = 0.6 + k * 4.1;
    rect(s, x, 5.6, 3.95, 0.95, { shape: SH.ROUNDED_RECTANGLE, fill: P.light, r: 0.1 });
    await circleIcon(s, roles[k][0], P.white, roles[k][1], x + 0.2, 5.77, 0.6, 0.5);
    T(s, roles[k][2], x + 0.95, 5.7, 2.9, 0.3, { fontSize: 14, bold: true, color: P.tealDark });
    T(s, roles[k][3], x + 0.95, 6.0, 2.9, 0.5, { fontSize: 11.5, color: P.muted });
  }
  T(s, "Built with: Flutter app · FastAPI · MySQL · AWS S3 · ChromaDB · CLIP · Groq LLM", 0.6, 6.72, 11, 0.3, { fontSize: 11, color: P.muted });
  s.addNotes("Four modules solve the problems. Emphasise that rescue is not auto-assigned: nearby rescuers get an in-app request and the first to accept gets the case, while the admin can step in. AI is used where it helps (photo matching, care answers) but never as the final decision maker.");
}

function actor(s, cx, cy, label, color) {
  rect(s, cx - 0.17, cy - 0.62, 0.34, 0.34, { shape: SH.OVAL, fill: P.white, line: color, lineW: 2 });
  line(s, cx, cy - 0.28, cx, cy + 0.15, { color, width: 2 });
  line(s, cx - 0.32, cy - 0.12, cx + 0.32, cy - 0.12, { color, width: 2 });
  line(s, cx, cy + 0.15, cx - 0.26, cy + 0.52, { color, width: 2 });
  line(s, cx, cy + 0.15, cx + 0.26, cy + 0.52, { color, width: 2 });
  T(s, label, cx - 0.9, cy + 0.6, 1.8, 0.3, { fontSize: 13, bold: true, color, align: "center" });
}

async function slideUseCase() {
  pres.addSection({ title: "UML Diagrams" });
  const s = content("UML Diagrams", "UML DIAGRAMS · 1 / 5", "Use case diagram");
  rect(s, 2.1, 1.4, 8.95, 5.85, { shape: SH.ROUNDED_RECTANGLE, fill: "FAFCFC", line: P.grey, lineW: 1.25, r: 0.15 });
  T(s, "PAWRESQ System", 2.3, 1.48, 3, 0.3, { fontSize: 12, bold: true, color: P.muted });
  const uc = (label, x, y, w, h, fill, ln, color) =>
    box(s, label, x, y, w, h, { shape: SH.OVAL, fill, line: ln, lineW: 1.25, fontSize: 11.5, color });
  const user = ["Report Emergency (photo + GPS)", "Track Emergency Status", "Post Lost / Found Report", "View Possible Matches", "Manage Animal Records", "Set Health Reminders", "Ask Care Assistant"];
  const admin = ["Approve / Reject Rescuers", "Monitor All Emergencies", "Assign / Reassign Rescuer", "Close Emergency Case", "Manage Users & View Stats"];
  const resc = ["Set Availability & Location", "View Nearby Requests", "Accept / Reject Request", "Update Rescue Status"];
  const ux = 2.45, rx = 7.15, cwid = 3.6;
  actor(s, 1.15, 4.3, "Public User", P.teal);
  actor(s, 12.1, 3.0, "Admin", P.violet);
  actor(s, 12.1, 5.85, "Rescuer", P.orange);
  user.forEach((u, k) => {
    const y = 1.85 + k * 0.76;
    line(s, 1.47, 4.15, ux, y + 0.26, { color: P.teal, width: 1 });
    uc(u, ux, y, cwid, 0.52, P.tealLight, P.teal, P.tealDark);
  });
  admin.forEach((u, k) => {
    const y = 1.85 + k * 0.6;
    line(s, 11.78, 2.88, rx + cwid, y + 0.24, { color: P.violet, width: 1 });
    uc(u, rx, y, cwid, 0.48, P.violetLight, P.violet, "2E2E8A");
  });
  resc.forEach((u, k) => {
    const y = 4.95 + k * 0.55;
    line(s, 11.78, 5.73, rx + cwid, y + 0.23, { color: P.orange, width: 1 });
    uc(u, rx, y, cwid, 0.46, P.orangeLight, P.orange, "8A4A0E");
  });
  T(s, "All actors also register / log in and receive in-app notifications.", 0.3, 5.55, 1.7, 1.3, { fontSize: 11, italic: true, color: P.muted });
  s.addNotes("Three actors. Public users report and track emergencies, use Lost & Found, keep animal records and ask the assistant. Rescuers set availability, see nearby requests and accept or reject them. The admin approves rescuers, monitors cases and can assign or reassign when nobody accepts.");
}

function classBox(s, x, y, w, name, attrs, methods, color) {
  const nameH = 0.34, lh = 0.19;
  const attrH = attrs.length * lh + 0.1;
  const methH = 0.27;
  const h = nameH + attrH + methH;
  rect(s, x, y, w, h, { fill: P.white, line: color, lineW: 1.25 });
  box(s, name, x, y, w, nameH, { fill: color, line: color, lineW: 1.25, color: P.white, bold: true, fontSize: 12 });
  T(s, attrs.map((a, i) => ({ text: `+ ${a}`, options: { breakLine: i < attrs.length - 1 } })), x + 0.1, y + nameH + 0.04, w - 0.15, attrH, { fontSize: 10, lineSpacing: 13.5 });
  line(s, x, y + nameH + attrH, x + w, y + nameH + attrH, { color, width: 1 });
  T(s, methods, x + 0.1, y + nameH + attrH + 0.04, w - 0.15, methH - 0.05, { fontSize: 10, color: P.muted, italic: true });
  return { x, y, w, h, b: y + h, r: x + w, cy: y + h / 2 };
}
function mult(s, text, x, y, o = {}) { T(s, text, x, y, 0.45, 0.2, { fontSize: 10, bold: true, color: P.text, ...o }); }

async function slideClass() {
  const s = content("UML Diagrams", "UML DIAGRAMS · 2 / 5", "Class diagram");
  const W = 2.65, c1 = 0.55, c2 = 3.75, cU = 5.35, c3 = 6.95, c4 = 10.15, r1 = 1.42, r2 = 3.37, r3 = 5.32;
  const RP = classBox(s, c1, r1, W, "RescuerProfile", ["user_id: int", "supported_animal_types", "latitude, longitude", "approval, availability"], "updateLocation(), setAvailability()", P.orange);
  const ER = classBox(s, c2, r1, W, "EmergencyReport", ["report_code: str", "animal_type, emergency_type", "latitude, longitude", "status, ai_description"], "submit(), close()", P.red);
  const EA = classBox(s, c3, r1, W, "EmergencyAssignment", ["emergency_report_id", "rescuer_id", "assignment_status", "distance_km"], "accept(), reject()", P.red);
  const UP = classBox(s, c4, r1, W, "Upload", ["owner_user_id", "purpose", "storage_key (S3)", "content_type, file_size"], "presign(), confirm()", P.muted);
  const RM = classBox(s, c1, r2, W, "Reminder", ["animal_profile_id", "reminder_type", "due_at", "is_done"], "markDone()", P.green);
  const US = classBox(s, cU, r2, W, "User", ["id: int", "name, email", "password_hash", "role, account_status"], "register(), login()", P.tealDark);
  const NO = classBox(s, c4, r2, W, "Notification", ["user_id", "title, message", "notification_type", "is_read"], "markRead()", P.amber);
  const HR = classBox(s, c1, r3, W, "HealthRecord", ["animal_profile_id", "record_type", "title", "record_date"], "update(), delete()", P.green);
  const AP = classBox(s, c2, r3, W, "AnimalProfile", ["owner_user_id", "animal_name, animal_type", "breed, date_of_birth", "gender, colour"], "addHealthRecord()", P.green);
  const LF = classBox(s, c3, r3, W, "LostFoundReport", ["report_type (LOST/FOUND)", "animal_type, breed, colour", "latitude, longitude", "status"], "findMatches(), resolve()", P.violet);
  const LM = classBox(s, c4, r3, W, "LostFoundMatch", ["lost_report_id", "found_report_id", "image_score", "final_score"], "notifyOwner()", P.violet);
  const L = (x1, y1, x2, y2) => line(s, x1, y1, x2, y2, { color: P.text, width: 1.25 });
  // User – EmergencyReport (reports)
  L(5.9, ER.b, 5.9, r2); mult(s, "1", 5.98, r2 - 0.22); mult(s, "*", 5.98, ER.b + 0.01);
  // User – EmergencyAssignment (rescuer)
  L(7.45, EA.b, 7.45, r2); mult(s, "1", 7.53, r2 - 0.22); mult(s, "*", 7.53, EA.b + 0.01);
  // ER – EA
  L(ER.r, r1 + 0.75, c3, r1 + 0.75); mult(s, "1", ER.r + 0.04, r1 + 0.52); mult(s, "*", c3 - 0.16, r1 + 0.52);
  // User – RescuerProfile
  L(RP.r, RP.b, cU, r2); mult(s, "0..1", RP.r - 0.42, RP.b + 0.02); mult(s, "1", cU - 0.18, r2 - 0.24);
  // User – Upload
  L(US.r, r2, c4, UP.b); mult(s, "1", US.r + 0.06, r2 - 0.24); mult(s, "*", c4 - 0.14, UP.b + 0.02);
  // User – Notification
  L(US.r, r2 + 0.75, c4, r2 + 0.75); mult(s, "1", US.r + 0.06, r2 + 0.52); mult(s, "*", c4 - 0.16, r2 + 0.52);
  // User – AnimalProfile
  L(5.9, US.b, 5.9, r3); mult(s, "1", 5.98, US.b + 0.01); mult(s, "*", 5.98, r3 - 0.22);
  // User – LostFoundReport
  L(7.45, US.b, 7.45, r3); mult(s, "1", 7.53, US.b + 0.01); mult(s, "*", 7.53, r3 - 0.22);
  // LostFoundReport – LostFoundMatch
  L(LF.r, r3 + 0.75, c4, r3 + 0.75); mult(s, "1", LF.r + 0.04, r3 + 0.52); mult(s, "*", c4 - 0.16, r3 + 0.52);
  // AnimalProfile – HealthRecord
  L(HR.r, r3 + 0.75, c2, r3 + 0.75); mult(s, "*", HR.r + 0.05, r3 + 0.52); mult(s, "1", c2 - 0.16, r3 + 0.52);
  // AnimalProfile – Reminder
  L(RM.r, RM.b, c2, r3); mult(s, "*", RM.r - 0.18, RM.b + 0.02); mult(s, "1", c2 - 0.2, r3 - 0.24);
  // HealthRecord – Reminder
  L(1.85, RM.b, 1.85, r3); mult(s, "0..1", 1.93, r3 - 0.22); mult(s, "*", 1.93, RM.b + 0.01);
  s.addNotes("User is the centre: a user reports emergencies, posts lost/found reports, owns animal profiles, uploads files and receives notifications. A rescuer is a User with a RescuerProfile; each EmergencyAssignment links one rescuer to one emergency, which gives a full history of requests. Lost & found matches link a LOST and a FOUND report with a similarity score.");
}

async function slideSequence() {
  const s = content("UML Diagrams", "UML DIAGRAMS · 3 / 5", "Sequence diagram: emergency rescue (first acceptance wins)");
  const lanes = [["Public User", "(App)"], ["FastAPI", "Backend"], ["MySQL", ""], ["Groq Vision", "(AI)"], ["Rescuer A", "(App)"], ["Rescuer B", "(App)"], ["Admin", "(App)"]];
  const xs = lanes.map((_, k) => 1.15 + k * 1.84);
  const colors = [P.teal, P.tealDark, P.muted, P.violet, P.orange, P.orange, P.violet];
  lanes.forEach(([a, b], k) => {
    box(s, b ? `${a}\n${b}` : a, xs[k] - 0.75, 1.38, 1.5, 0.55, { shape: SH.ROUNDED_RECTANGLE, r: 0.08, fill: colors[k], color: P.white, bold: true, fontSize: 11 });
    line(s, xs[k], 1.93, xs[k], 7.02, { color: P.grey, width: 1, dash: "dash" });
  });
  rect(s, xs[1] - 0.07, 2.05, 0.14, 4.85, { fill: P.tealLight, line: P.tealDark, lineW: 0.75 });
  const msgs = [
    [0, 1, "1. submit report (photos, GPS)"],
    [1, 2, "2. save report · AWAITING_RESCUER"],
    [1, 3, "3. describe photo (background)"],
    [3, 1, "4. visible-condition description", "ret"],
    [1, 2, "5. find eligible rescuers within 5 km"],
    [1, 4, "6. in-app rescue request"],
    [1, 5, "7. in-app rescue request"],
    [4, 1, "8. Accept"],
    [1, 2, "9. atomic UPDATE (only if unassigned) → ACCEPTED", "ok"],
    [5, 1, "10. Accept"],
    [1, 5, "11. 409: case already taken", "err"],
    [1, 0, "12. Arjun accepted, on the way"],
    [1, 6, "13. notify: case accepted"],
    [4, 1, "14. status ON_THE_WAY → RESCUED"],
    [6, 1, "15. verify and close case"],
  ];
  msgs.forEach(([a, b, label, kind], k) => {
    const y = 2.28 + k * 0.32;
    const x1 = xs[a] + (a === 1 ? 0.07 : 0), x2 = xs[b] + (b === 1 ? (a < 1 ? -0.07 : 0.07) : 0);
    const color = kind === "err" ? P.red : kind === "ok" ? P.green : P.text;
    line(s, x1, y, x2, y, { color, width: 1.25, end: "triangle", dash: kind === "ret" || kind === "err" ? "dash" : undefined });
    const span = Math.abs(x2 - x1), short = span < 3.3;
    const lx = short ? Math.min(x1, x2) + 0.1 : Math.min(x1, x2), lw = short ? 3.3 : span;
    T(s, label, lx, y - 0.22, lw, 0.2, { fontSize: 10, color: kind === "err" ? P.red : kind === "ok" ? "1F7A51" : P.text, bold: kind === "ok" || kind === "err", align: short ? "left" : "center" });
  });
  s.addNotes("Walk through one rescue. The backend saves the report, asks the AI for a photo description in the background (the report never waits for it), and sends an in-app request to eligible rescuers nearby. When two rescuers accept at the same time, a single atomic database update lets only the first one win; the second gets 'case already taken'. The reporter and admin are notified and the rescuer updates the status until the admin closes the case.");
}

async function slideActivity() {
  const s = content("UML Diagrams", "UML DIAGRAMS · 4 / 5", "Activity diagram: Lost & Found matching");
  const act = (label, x, y, w, h = 0.8, fill = P.tealLight, ln = P.teal) =>
    box(s, label, x, y, w, h, { shape: SH.ROUNDED_RECTANGLE, r: 0.18, fill, line: ln, lineW: 1.25, fontSize: 12, color: P.tealDark });
  const dec = (label, x, y, w = 1.9, h = 1.2) =>
    box(s, label, x, y, w, h, { shape: SH.DIAMOND, fill: P.orangeLight, line: P.orange, lineW: 1.25, fontSize: 11, color: "8A4A0E", bold: true });
  const arrow = (pts, guard, gx, gy) => {
    poly(s, pts, { color: P.text, width: 1.25, end: "triangle" });
    if (guard) T(s, guard, gx, gy, 0.6, 0.22, { fontSize: 10.5, bold: true, color: P.orange });
  };
  const start = (x, y) => rect(s, x, y, 0.32, 0.32, { shape: SH.OVAL, fill: P.text });
  const end = (x, y) => { rect(s, x, y, 0.36, 0.36, { shape: SH.OVAL, fill: P.white, line: P.text, lineW: 1.5 }); rect(s, x + 0.07, y + 0.07, 0.22, 0.22, { shape: SH.OVAL, fill: P.text }); };
  // Row 1
  start(0.6, 1.84);
  act("User reports a FOUND animal with photo", 1.25, 1.6, 2.45);
  act("Photo uploaded to S3 and verified", 4.05, 1.6, 2.45);
  act("CLIP converts the photo into an image embedding", 6.85, 1.6, 2.6);
  act("Search ChromaDB for similar LOST-report photos", 9.8, 1.6, 2.9);
  arrow([[0.92, 2.0], [1.25, 2.0]]);
  arrow([[3.7, 2.0], [4.05, 2.0]]);
  arrow([[6.5, 2.0], [6.85, 2.0]]);
  arrow([[9.45, 2.0], [9.8, 2.0]]);
  // Row 2 (right → left)
  act("Keep only ACTIVE reports of the same animal type", 9.8, 3.25, 2.9);
  arrow([[11.25, 2.4], [11.25, 3.25]]);
  dec("Similar reports found?", 7.35, 3.05);
  arrow([[9.8, 3.65], [9.25, 3.65]]);
  act("Rank by photo + colour/breed + distance; save top 5", 3.95, 3.25, 2.95);
  arrow([[7.35, 3.65], [6.9, 3.65]], "Yes", 6.95, 3.35);
  act("Notify the lost-report owner (in-app)", 0.6, 3.25, 2.95, 0.8, P.violetLight, P.violet);
  arrow([[3.95, 3.65], [3.55, 3.65]]);
  // No branch from D1
  act("No match yet: report stays searchable", 9.8, 5.25, 2.9, 0.8, "F1F4F4", P.grey);
  arrow([[8.3, 4.25], [8.3, 4.7], [11.25, 4.7], [11.25, 5.25]], "No", 8.4, 4.3);
  end(12.25, 6.32);
  arrow([[11.25, 6.05], [11.25, 6.5], [12.25, 6.5]]);
  // Row 3
  dec("Owner: same animal?", 1.13, 5.05);
  arrow([[2.08, 4.05], [2.08, 5.05]]);
  act("Owner contacts the finder", 3.65, 5.25, 2.3);
  arrow([[3.03, 5.65], [3.65, 5.65]], "Yes", 3.1, 5.35);
  act("Mark both reports REUNITED; remove their vectors", 6.3, 5.25, 2.95, 0.8, P.greenLight, P.green);
  arrow([[5.95, 5.65], [6.3, 5.65]]);
  end(7.6, 6.42);
  arrow([[7.78, 6.05], [7.78, 6.42]]);
  act("\"Not a match\": keep searching", 0.6, 6.5, 2.95, 0.5, "F1F4F4", P.grey);
  arrow([[2.08, 6.25], [2.08, 6.5]], "No", 2.15, 6.22);
  s.addNotes("When someone reports a found animal, its photo is turned into a CLIP embedding and compared with lost-report photos in ChromaDB. Only active reports of the same animal type are kept, then candidates are ranked using the photo score plus colour/breed and distance. The owner is notified and decides; the score is never treated as proof. Reunited reports are removed from the search index.");
}

async function slideState() {
  const s = content("UML Diagrams", "UML DIAGRAMS · 5 / 5", "State diagram: emergency report status");
  const W = 1.75, H = 0.72, top = 2.15, bot = 3.95;
  const xs = [0.6, 2.7, 4.8, 6.9, 9.0, 11.1];
  const st = (label, x, y, fill, w = W) => box(s, label, x, y, w, H, { shape: SH.ROUNDED_RECTANGLE, r: 0.2, fill, color: P.white, bold: true, fontSize: 11 });
  const names = ["SUBMITTED", "AWAITING_\nRESCUER", "ACCEPTED", "ON_THE_WAY", "RESCUED", "CLOSED"];
  const fills = [P.teal, P.teal, P.green, P.green, P.green, P.tealDark];
  names.forEach((n, k) => st(n, xs[k], top, fills[k]));
  st("UNDER_REVIEW", 2.7, bot, P.violet);
  st("ASSIGNED", 5.3, bot, P.violet);
  st("UNABLE_TO_\nRESCUE", 8.75, bot, P.red, 2.0);
  const A = (pts) => poly(s, pts, { color: P.text, width: 1.25, end: "triangle" });
  const badge = (n, x, y) => numBadge(s, n, x - 0.16, y - 0.16, 0.32);
  // start & end
  rect(s, 1.33, 1.42, 0.3, 0.3, { shape: SH.OVAL, fill: P.text });
  A([[1.48, 1.72], [1.48, top]]);
  rect(s, 11.8, 1.38, 0.36, 0.36, { shape: SH.OVAL, fill: P.white, line: P.text, lineW: 1.5 });
  rect(s, 11.87, 1.45, 0.22, 0.22, { shape: SH.OVAL, fill: P.text });
  A([[11.98, top], [11.98, 1.74]]);
  const mid = top + H / 2;
  // main path
  for (let k = 0; k < 5; k++) { A([[xs[k] + W, mid], [xs[k + 1], mid]]); }
  badge(1, 2.525, mid - 0.25); badge(2, 4.625, mid - 0.25); badge(3, 6.725, mid - 0.25); badge(4, 8.825, mid - 0.25); badge(5, 10.925, mid - 0.25);
  // 6 AWAITING -> UNDER_REVIEW
  A([[3.58, top + H], [3.58, bot]]); badge(6, 3.36, 3.41);
  // 7 UNDER_REVIEW -> ASSIGNED
  A([[4.45, bot + H / 2], [5.3, bot + H / 2]]); badge(7, 4.88, bot + H / 2 - 0.22);
  // 8 ASSIGNED -> ACCEPTED
  A([[6.05, bot], [6.05, top + H]]); badge(8, 6.27, 3.41);
  // 9 UNDER_REVIEW -> ACCEPTED (late accept)
  A([[4.3, bot], [5.0, top + H]]); badge(9, 4.45, 3.3);
  // 10 ACCEPTED -> AWAITING (cancel) arc above
  A([[5.4, top], [5.4, 1.78], [3.9, 1.78], [3.9, top]]); badge(10, 4.65, 1.78);
  // 11 ON_THE_WAY -> UNABLE
  A([[7.9, top + H], [9.0, bot]]); badge(11, 8.25, 3.3);
  // 12 UNABLE -> CLOSED
  A([[10.75, bot + H / 2], [11.98, bot + H / 2], [11.98, top + H]]); badge(12, 11.35, bot + H / 2);
  // legend
  T(s, "Transitions", 0.6, 4.98, 4, 0.3, { fontSize: 13, bold: true, color: P.tealDark });
  const legend = [
    "Report saved; in-app request sent to nearby rescuers",
    "First rescuer to accept gets the case (atomic)",
    "Rescuer starts travelling",
    "Animal rescued",
    "Admin verifies and closes the case",
    "No rescuer nearby / all rejected / 2 min passed",
    "Admin assigns a specific rescuer",
    "Assigned rescuer confirms (or declines → review)",
    "A notified rescuer accepts late",
    "Rescuer cancels → request sent again",
    "Rescue not possible (reason required)",
    "Admin closes the case",
  ];
  legend.forEach((txt, k) => {
    const col = Math.floor(k / 4), row = k % 4;
    const x = 0.6 + col * 4.1, y = 5.4 + row * 0.38;
    box(s, String(k + 1), x, y, 0.3, 0.3, { shape: SH.OVAL, fill: P.orange, color: P.white, bold: true, fontSize: 10 });
    T(s, txt, x + 0.4, y + 0.03, 3.65, 0.26, { fontSize: 11 });
  });
  s.addNotes("Every emergency moves through these statuses and the backend rejects any other change. Green is the normal path. Violet states need the admin: UNDER_REVIEW when nobody can or will take the case, ASSIGNED when the admin picks a rescuer. The admin can also reassign or close at any open status. Every change is stored in emergency_status_history.");
}

function dataTable(s, header, rows, x, y, colW, o = {}) {
  const fs = o.fontSize || 10.5;
  const head = header.map((h) => ({ text: h, options: { bold: true, color: P.tealDark, fill: { color: P.tealLight }, fontSize: fs } }));
  const body = rows.map((r, ri) => r.map((c) => ({ text: String(c), options: { fill: { color: ri % 2 ? "F7FAFA" : P.white }, fontSize: fs, color: c === "NULL" ? "93A3A6" : P.text, italic: c === "NULL" } })));
  s.addTable([head, ...body], { x, y, w: colW.reduce((a, b) => a + b, 0), colW, border: { type: "solid", pt: 0.75, color: P.border }, valign: "middle", rowH: o.rowH || 0.3, autoPage: false });
}
function tableLabel(s, name, desc, x, y, w = 12) {
  T(s, [
    { text: name, options: { bold: true, color: P.tealDark, fontSize: 14 } },
    { text: `   ${desc}`, options: { color: P.muted, fontSize: 11.5 } },
  ], x, y, w, 0.3, { valign: "bottom" });
}

async function slideDbOverview() {
  pres.addSection({ title: "Sample Database" });
  const s = content("Sample Database", "SAMPLE DATABASE · 1 / 4", "Database design: 12 MySQL tables");
  const rows = [
    ["users", "Every account (User, Rescuer, Admin)", "id, email, password_hash, role"],
    ["rescuer_profiles", "Rescuer details and approval", "user_id, latitude, longitude, approval"],
    ["emergency_reports", "Emergency reports", "report_code, emergency_type, status"],
    ["emergency_status_history", "Every status change (audit)", "emergency_report_id, from/to status"],
    ["emergency_assignments", "Rescue requests and assignments", "rescuer_id, assignment_status, distance"],
    ["lost_found_reports", "Lost and found posts", "report_type, animal_type, breed, status"],
    ["lost_found_matches", "AI-suggested matches", "lost/found report ids, final_score"],
    ["animal_profiles", "Users' own animals", "owner_user_id, animal_name, breed"],
    ["animal_health_records", "Vaccinations, visits, treatments", "animal_profile_id, record_type, date"],
    ["reminders", "Upcoming health reminders", "animal_profile_id, due_at, is_done"],
    ["uploads", "Photo and document files", "owner_user_id, purpose, storage_key"],
    ["notifications", "In-app notifications", "user_id, title, notification_type, is_read"],
  ];
  const head = ["Table", "Stores", "Key columns"].map((h) => ({ text: h, options: { bold: true, color: P.white, fill: { color: P.tealDark }, fontSize: 11.5 } }));
  const body = rows.map((r, ri) => r.map((c, ci) => ({ text: c, options: { fontSize: 11, bold: ci === 0, color: ci === 0 ? P.tealDark : ci === 2 ? P.muted : P.text, fill: { color: ri % 2 ? "F7FAFA" : P.white } } })));
  s.addTable([head, ...body], { x: 0.6, y: 1.45, w: 8.75, colW: [2.45, 2.95, 3.35], border: { type: "solid", pt: 0.75, color: P.border }, valign: "middle", rowH: 0.395, autoPage: false });
  const stores = [
    ["db", P.teal, "MySQL 8", "Source of truth for every record, status and history."],
    ["cloud", P.orange, "AWS S3", "Photos and documents. MySQL keeps only the file key."],
    ["brain", P.violet, "ChromaDB", "Vector index: CLIP photo embeddings and care-guide text."],
  ];
  for (let k = 0; k < 3; k++) {
    const y = 1.45 + k * 1.75;
    rect(s, 9.65, y, 3.1, 1.6, { shape: SH.ROUNDED_RECTANGLE, fill: P.light, r: 0.12 });
    await circleIcon(s, stores[k][0], P.white, stores[k][1], 9.85, y + 0.22, 0.6, 0.5);
    T(s, stores[k][2], 10.6, y + 0.3, 2.05, 0.35, { fontSize: 16, bold: true, color: P.tealDark });
    T(s, stores[k][3], 9.85, y + 0.92, 2.75, 0.6, { fontSize: 11.5, color: P.muted });
  }
  s.addNotes("Twelve tables in MySQL, the source of truth. Files go to S3; MySQL stores only their keys. ChromaDB is a search index for photo embeddings and the care-guide text, rebuilt from MySQL if needed. The next three slides show sample rows that tell one connected story.");
}

async function slideDbUsers() {
  const s = content("Sample Database", "SAMPLE DATABASE · 2 / 4", "Sample data: users and rescuers");
  tableLabel(s, "users", "every account; passwords are stored only as bcrypt hashes", 0.6, 1.4);
  dataTable(s, ["id", "name", "email", "phone", "password_hash", "role", "account_status", "created_at"], [
    [1, "Admin", "admin@example.com", "NULL", "$2b$12$Kq9…vW", "ADMIN", "ACTIVE", "2026-12-01 09:00"],
    [2, "Ravi Kumar", "ravi.k@example.com", "+919000000002", "$2b$12$7hT…Qe", "USER", "ACTIVE", "2026-12-02 10:15"],
    [3, "Sneha Reddy", "sneha.r@example.com", "+919000000003", "$2b$12$Lp2…xA", "USER", "ACTIVE", "2026-12-03 18:40"],
    [4, "Arjun Rao", "arjun.rao@example.com", "+919000000004", "$2b$12$Zm8…rT", "RESCUER", "ACTIVE", "2026-12-04 08:05"],
    [5, "Priya Sharma", "priya.s@example.com", "+919000000005", "$2b$12$Ae4…pL", "RESCUER", "ACTIVE", "2026-12-05 12:30"],
    [6, "Kiran Das", "kiran.d@example.com", "+919000000006", "$2b$12$Wd1…nC", "RESCUER", "ACTIVE", "2026-12-18 16:20"],
  ], 0.6, 1.8, [0.5, 1.5, 2.35, 1.55, 1.75, 1.05, 1.5, 1.95]);
  tableLabel(s, "rescuer_profiles", "extra details for rescuers; an admin must approve them first", 0.6, 4.25);
  dataTable(s, ["user_id", "supported_animal_types", "address", "latitude", "longitude", "availability_status", "approval_status", "last_location_updated_at"], [
    [4, "[\"DOG\", \"CAT\"]", "Gachibowli", "17.4401", "78.3489", "AVAILABLE", "APPROVED", "2026-12-20 10:00"],
    [5, "[\"DOG\", \"CAT\", \"BIRD\"]", "Madhapur", "17.4486", "78.3908", "AVAILABLE", "APPROVED", "2026-12-20 09:58"],
    [6, "[\"COW\", \"GOAT\"]", "Secunderabad", "17.4399", "78.4983", "UNAVAILABLE", "PENDING", "2026-12-18 16:25"],
  ], 0.6, 4.65, [0.85, 2.05, 1.45, 1.0, 1.05, 1.75, 1.55, 2.45]);
  rect(s, 0.6, 6.05, 12.15, 0.62, { shape: SH.ROUNDED_RECTANGLE, fill: P.orangeLight, r: 0.1 });
  T(s, "Only APPROVED, AVAILABLE rescuers with a recent location get rescue requests, so Kiran (6) gets none until approved.", 0.85, 6.14, 11.7, 0.45, { fontSize: 13, color: "8A4A0E", valign: "middle" });
  s.addNotes("Six sample accounts: one admin, two public users (Ravi and Sneha) and three rescuers. Note that passwords are never stored, only bcrypt hashes. Arjun and Priya are approved and available; Kiran is still waiting for admin approval.");
}

async function slideDbEmergency() {
  const s = content("Sample Database", "SAMPLE DATABASE · 3 / 4", "Sample data: emergencies and rescue requests");
  tableLabel(s, "emergency_reports", "status follows the state diagram; ai_description is a hint only", 0.6, 1.4);
  dataTable(s, ["id", "report_code", "user_id", "animal_type", "emergency_type", "address", "status", "assigned_\nrescuer_id", "ai_description"], [
    [1, "ER-1001", 2, "DOG", "INJURED", "Near Gachibowli bus stop", "ON_THE_WAY", 4, "A brown dog lying beside the road with a visible wound on its left hind leg."],
    [2, "ER-1002", 3, "CAT", "TRAPPED", "Drain near Madhapur metro", "UNDER_REVIEW", "NULL", "A small white cat inside a narrow drain opening; the image is dark and unclear."],
    [3, "ER-1003", 3, "BIRD", "SICK", "Kondapur park", "CLOSED", 5, "A pigeon sitting on the ground with ruffled feathers; no visible wound."],
  ], 0.6, 1.8, [0.4, 0.95, 0.72, 1.12, 1.45, 1.65, 1.35, 0.95, 3.56], { rowH: 0.42 });
  tableLabel(s, "emergency_assignments", "one row per rescuer request: the full history is kept", 0.6, 3.95);
  dataTable(s, ["id", "emergency_report_id", "rescuer_id", "round", "assignment_status", "distance_km", "rejection_reason", "notified_at", "responded_at"], [
    [1, 1, 4, 1, "ACCEPTED", "1.2", "NULL", "2026-12-20 10:02", "2026-12-20 10:04"],
    [2, 1, 5, 1, "EXPIRED", "3.8", "NULL", "2026-12-20 10:02", "NULL"],
    [3, 2, 5, 1, "REJECTED", "2.9", "Not equipped for a drain rescue", "2026-12-20 11:15", "2026-12-20 11:17"],
    [4, 3, 5, 1, "COMPLETED", "2.4", "NULL", "2026-12-19 17:40", "2026-12-19 17:42"],
  ], 0.6, 4.35, [0.4, 1.75, 0.95, 0.7, 1.6, 1.05, 2.4, 1.65, 1.65]);
  rect(s, 0.6, 6.05, 12.15, 0.62, { shape: SH.ROUNDED_RECTANGLE, fill: P.orangeLight, r: 0.1 });
  T(s, "ER-1001: Arjun (4) accepted first, so Priya's request expired.  ER-1002: the only nearby rescuer rejected, so it went to UNDER_REVIEW for the admin.", 0.85, 6.14, 11.7, 0.45, { fontSize: 13, color: "8A4A0E", valign: "middle" });
  s.addNotes("ER-1001 is the rescue from the sequence diagram: both rescuers were notified, Arjun accepted first and Priya's request expired automatically. ER-1002 shows the fallback: the only eligible rescuer rejected, so the case moved to UNDER_REVIEW and the admin was notified. ER-1003 is a completed and closed case.");
}

async function slideDbLostFound() {
  const s = content("Sample Database", "SAMPLE DATABASE · 4 / 4", "Sample data: Lost & Found and animal records");
  tableLabel(s, "lost_found_reports", "", 0.6, 1.38, 6);
  dataTable(s, ["id", "code", "type", "animal", "name", "breed", "colour", "marks", "status"], [
    [1, "LF-1001", "LOST", "DOG", "Bruno", "Labrador", "Brown", "Red collar", "ACTIVE"],
    [2, "LF-1002", "FOUND", "DOG", "NULL", "Labrador?", "Brown", "Red collar, white chest", "ACTIVE"],
    [3, "LF-1003", "LOST", "CAT", "Milo", "Persian", "White", "Blue eyes", "REUNITED"],
  ], 0.6, 1.72, [0.35, 0.8, 0.7, 0.7, 0.65, 0.85, 0.7, 1.55, 0.95], { fontSize: 10 });
  tableLabel(s, "lost_found_matches", "", 0.6, 3.05, 6);
  dataTable(s, ["id", "lost_report_id", "found_report_id", "image_score", "final_score", "distance_km"], [
    [1, 1, 2, "0.91", "0.86", "2.1"],
  ], 0.6, 3.39, [0.4, 1.35, 1.45, 1.2, 1.1, 1.2], { fontSize: 10 });
  // ChromaDB card
  rect(s, 0.6, 4.2, 7.25, 2.0, { shape: SH.ROUNDED_RECTANGLE, fill: P.tealDark, r: 0.12 });
  await circleIcon(s, "brain", P.white, P.violet, 0.85, 4.42, 0.5, 0.5);
  T(s, "ChromaDB · animal_image_embeddings", 1.5, 4.47, 6, 0.35, { fontSize: 14, bold: true, color: P.white });
  T(s, [
    { text: "id: \"LF-1001-img-1\"", options: { breakLine: true } },
    { text: "embedding: [0.021, -0.113, 0.087, … 512 numbers from CLIP]", options: { breakLine: true } },
    { text: "metadata: { report_id: \"LF-1001\", animal_type: \"dog\", report_type: \"LOST\",", options: { breakLine: true } },
    { text: "                    location: \"Kondapur\", image_key: \"lost-found/2026/12/9f61….jpg\" }" },
  ], 0.85, 5.05, 6.9, 1.4, { fontSize: 11.5, color: "CFE7E4", paraSpaceAfter: 3 });
  // right column: animal tables
  tableLabel(s, "animal_profiles", "private to the owner", 8.2, 1.38, 4.6);
  dataTable(s, ["id", "owner", "name", "breed", "born"], [
    [1, 2, "Bruno", "Labrador", "2023-08-14"],
    [2, 3, "Milo", "Persian", "2022-03-02"],
  ], 8.2, 1.72, [0.35, 0.65, 0.85, 1.2, 1.5], { fontSize: 10 });
  tableLabel(s, "animal_health_records", "", 8.2, 2.95, 4.6);
  dataTable(s, ["id", "animal", "record_type", "title", "date"], [
    [1, 1, "VACCINATION", "Rabies vaccine", "2026-01-02"],
    [2, 1, "DEWORMING", "Deworming tablet", "2026-10-10"],
    [3, 1, "VET_VISIT", "Ear infection", "2026-11-21"],
  ], 8.2, 3.29, [0.35, 0.65, 1.2, 1.35, 1.0], { fontSize: 10 });
  tableLabel(s, "reminders", "", 8.2, 4.83, 4.6);
  dataTable(s, ["id", "animal", "title", "due_at", "is_done"], [
    [1, 1, "Rabies booster", "2027-01-02", 0],
    [2, 1, "Next deworming", "2027-01-10", 0],
  ], 8.2, 5.17, [0.35, 0.65, 1.55, 1.3, 0.7], { fontSize: 10 });
  s.addNotes("Ravi lost Bruno (LF-1001); Sneha found a brown Labrador with a red collar (LF-1002). CLIP gave a 0.91 image score and the final score with colour and distance is 0.86, so Ravi was notified. Milo's report is REUNITED, so it never appears as a candidate again. On the right, Bruno's private health records and upcoming reminders that drive the reminder notifications.");
}

async function appSlide(kicker, title, lead, items, screens, notes) {
  const s = content("App Pages", kicker, title);
  T(s, lead, 0.6, 1.5, 3.55, 0.9, { fontSize: 15, italic: true, color: P.teal });
  items.forEach(([head, desc], k) => {
    const y = 2.6 + k * 1.45;
    numBadge(s, k + 1, 0.6, y, 0.42);
    T(s, head, 1.17, y + 0.02, 3.0, 0.32, { fontSize: 14, bold: true, color: P.tealDark });
    T(s, desc, 1.17, y + 0.36, 3.0, 0.95, { fontSize: 12, color: P.muted });
  });
  const px = [4.45, 7.25, 10.05];
  for (let k = 0; k < 3; k++) {
    const ph = new Phone(s, px[k], 1.42);
    await screens[k](ph);
    numBadge(s, k + 1, px[k] - 0.16, 1.28, 0.42);
  }
  s.addNotes(notes);
  return s;
}

async function slidesApp() {
  pres.addSection({ title: "App Pages" });
  await appSlide("APP PAGES · 1 / 5", "Getting started", "One login for all three roles; each sees their own home screen.",
    [["Login", "Email and password with JWT sessions. Volunteers register as rescuers from here."],
     ["Home", "One-tap emergency report, quick access to every module and recent activity."],
     ["Notifications", "In-app updates: rescuer accepted, possible matches, reminders."]],
    [screenLogin, screenHome, screenNotifications],
    "Login is shared by all roles. The home screen puts the emergency report button first. Notifications are in-app only: the app fetches them from the backend, so the backend is always the source of truth.");
  await appSlide("APP PAGES · 2 / 5", "Reporting an emergency", "A report takes two short steps, then the reporter can follow every update.",
    [["Details", "Photos, animal type, what happened and a short description."],
     ["Location", "GPS location and contact number. Nearby rescuers are alerted on submit."],
     ["Track report", "AI photo description, assigned rescuer and a live status timeline."]],
    [screenReportDetails, screenReportLocation, screenTrack],
    "Walk through ER-1001. Step 1 captures photos and what happened; step 2 captures the GPS location. After submitting, the tracking screen shows the AI description (clearly labelled as possibly inaccurate), the rescuer who accepted, and each status change.");
  await appSlide("APP PAGES · 3 / 5", "Rescuer app", "Rescuers choose which nearby requests to take; nothing is auto-assigned.",
    [["Requests", "Availability switch, location refresh and nearby requests to accept or reject."],
     ["Request details", "Photos, AI description, reporter's note and directions before deciding."],
     ["Active rescue", "Update status, add notes and an optional completion photo."]],
    [screenRescuerHome, screenRequestDetail, screenActiveRescue],
    "Arjun is available, so he receives the request for ER-1001. He reviews the details and accepts; if Priya also taps accept, she is told the case is already taken. During the rescue he updates the status, and the reporter and admin see each update.");
  await appSlide("APP PAGES · 4 / 5", "Lost & Found", "Photos are compared automatically; people make the final call.",
    [["Browse", "Lost and found lists with search and filters by animal and distance."],
     ["Report found", "Photo, breed, colour, marks, place and date of finding."],
     ["Possible matches", "Side-by-side photos with a match score and the reasons for it."]],
    [screenLFList, screenFoundForm, screenMatches],
    "Sneha reports a found brown Labrador. CLIP compares the photo with nearby lost reports and Bruno comes up as an 86% match with the same type, colour and only 2.1 km apart. The app clearly says the score is a hint, not proof; Ravi confirms and contacts Sneha.");
  await appSlide("APP PAGES · 5 / 5", "My animals and care assistant", "Private health records, timely reminders and safe general advice.",
    [["Animal profile", "Profile with vaccinations, deworming and vet visits."],
     ["Reminders & documents", "Upcoming doses with reminders; certificates and prescriptions stored privately."],
     ["Care assistant", "Answers general questions with sources and points to a vet or an emergency report."]],
    [screenAnimalProfile, screenReminders, screenAssistant],
    "Bruno's records belong only to Ravi; even the admin cannot see them. Reminders come from the health records. The care assistant answers from a curated knowledge base, shows its sources, never diagnoses or prescribes, and points urgent cases to a vet or an emergency report.");
}

async function slideThanks() {
  pres.addSection({ title: "Closing" });
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Closing" });
  s.addText("Thank You", { placeholder: "title" });
  s.addText("Questions and discussion", { placeholder: "subtitle" });
  T(s, "PAWRESQ: Report · Rescue · Reunite · Remember", 0.8, 5.0, 7.2, 0.4, { fontSize: 18, bold: true, color: P.orange });
  rect(s, 8.4, 0.85, 5.8, 5.8, { shape: SH.OVAL, fill: P.teal, transparency: 50 });
  await circleIcon(s, "paw", P.white, P.orange, 9.85, 2.3, 2.9, 0.55);
  s.addNotes("Thank the panel and invite questions. Good demo follow-ups: the two-rescuers-accept-at-once case, how Lost & Found matching works, and why AI outputs are only hints.");
}

// ------------------------------------------------------------------ main
async function main() {
  pres = new pptxgen();
  SH = pres.shapes;
  pres.layout = "LAYOUT_WIDE";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "PAWRESQ – Project Review";
  pres.subject = "AI-driven animal emergency response and rescue platform";
  pres.author = "PAWRESQ Team";
  defineLayouts();
  await slideTitle();
  await slideProblem();
  await slideSolution();
  await slideUseCase();
  await slideClass();
  await slideSequence();
  await slideActivity();
  await slideState();
  await slideDbOverview();
  await slideDbUsers();
  await slideDbEmergency();
  await slideDbLostFound();
  await slidesApp();
  await slideThanks();
  await pres.writeFile({ fileName: OUT });
  const skill = process.env.PPTX_SKILL_DIR;
  if (skill) {
    const { applyTheme } = require(path.join(skill, "scripts", "apply_theme.js"));
    await applyTheme(OUT, THEME);
  } else {
    console.warn("PPTX_SKILL_DIR not set: theme colours not embedded");
  }
  console.log("Wrote", OUT, fs.statSync(OUT).size, "bytes");
}

main().catch((e) => { console.error(e); process.exit(1); });
