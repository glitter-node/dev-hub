import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const destination = fileURLToPath(new URL('../app/static/css/theme-hue.css', import.meta.url));
const white = [255, 255, 255];
const darkSurface = [25, 34, 49];

function oklch(lightness, chroma, hue) {
  const angle = hue * Math.PI / 180;
  const a = chroma * Math.cos(angle);
  const b = chroma * Math.sin(angle);
  const l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const linear = [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
  return linear.map(value => value <= 0.0031308 ? 12.92 * value : 1.055 * value ** (1 / 2.4) - 0.055);
}

function gamutColor(lightness, chroma, hue) {
  let low = 0;
  let high = chroma;
  for (let iteration = 0; iteration < 18; iteration++) {
    const middle = (low + high) / 2;
    const values = oklch(lightness, middle, hue);
    if (values.every(value => value >= 0 && value <= 1)) low = middle;
    else high = middle;
  }
  return oklch(lightness, low, hue).map(value => Math.round(Math.max(0, Math.min(1, value)) * 255));
}

function surfacePalette(hue, dark) {
  const roles = dark ? {
    canvas: [.145, .014], surface: [.215, .015], raised: [.265, .017], sunken: [.19, .015],
    header: [.205, .013], sidebar: [.225, .016], input: [.275, .018], border: [.375, .019],
    strong: [.64, .024], 'hover-bg': [.315, .02], selected: [.32, .032], table: [.255, .017],
  } : {
    canvas: [.956, .014], surface: [.995, .003], raised: [.985, .006], sunken: [.965, .012],
    header: [.995, .003], sidebar: [.99, .005], input: [.975, .012], border: [.875, .018],
    strong: [.55, .027], 'hover-bg': [.942, .018], selected: [.92, .038], table: [.965, .012],
  };
  return Object.fromEntries(Object.entries(roles).map(([role, [lightness, chroma]]) => [role, gamutColor(lightness, chroma, hue)]));
}

function hsl(hue, saturation, lightness) {
  const chroma = (1 - Math.abs(2 * lightness - 1)) * saturation;
  const segment = hue / 60;
  const secondary = chroma * (1 - Math.abs(segment % 2 - 1));
  const channels = segment < 1 ? [chroma, secondary, 0] : segment < 2 ? [secondary, chroma, 0] : segment < 3 ? [0, chroma, secondary] : segment < 4 ? [0, secondary, chroma] : segment < 5 ? [secondary, 0, chroma] : [chroma, 0, secondary];
  const offset = lightness - chroma / 2;
  return channels.map(channel => Math.round((channel + offset) * 255));
}

function luminance(channels) {
  const linear = channels.map(channel => {
    const value = channel / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}

function contrast(first, second) {
  const values = [luminance(first), luminance(second)].sort((a, b) => b - a);
  return (values[0] + 0.05) / (values[1] + 0.05);
}

function hex(channels) {
  return `#${channels.map(channel => channel.toString(16).padStart(2, '0')).join('')}`;
}

function blend(first, second, amount) {
  return first.map((channel, index) => Math.round(channel * (1 - amount) + second[index] * amount));
}

function saturation(hue) {
  const bump = (center, width) => {
    const difference = Math.abs(hue - center);
    const distance = Math.min(difference, 360 - difference);
    return Math.exp(-((distance / width) ** 2));
  };
  return 0.72 + 0.06 * bump(60, 35) - 0.08 * bump(125, 50) - 0.04 * bump(185, 35) + 0.02 * bump(300, 45);
}

function primary(hue, background, target, direction) {
  const start = direction === 'dark' ? 65 : 55;
  const end = direction === 'dark' ? 5 : 95;
  const step = direction === 'dark' ? -1 : 1;
  for (let lightness = start; direction === 'dark' ? lightness >= end : lightness <= end; lightness += step) {
    const color = hsl(hue, saturation(hue), lightness / 100);
    if (contrast(color, background) >= target) return color;
  }
  throw new Error(`No accessible hue palette for ${hue}`);
}

function soft(background, foreground) {
  for (let percent = 16; percent >= 1; percent--) {
    const color = blend(background, foreground, percent / 100);
    if (contrast(color, foreground) >= 4.5) return color;
  }
  return background;
}

const defaults = '--color-surface-raised:var(--color-surface);--color-surface-sunken:var(--color-bg);--color-surface-overlay:var(--color-surface);--color-header:var(--color-surface);--color-sidebar:var(--color-surface);--color-footer:var(--color-surface);--color-input-bg:var(--color-surface);--color-input-border:var(--color-border);--color-border-strong:var(--color-border);--color-divider:var(--color-border);--color-text-secondary:var(--color-muted);--color-text-muted:var(--color-muted);--color-hover-bg:var(--color-bg);--color-active-bg:var(--color-primary-soft);--color-table-header:var(--color-bg);--color-table-row-hover:var(--color-hover-bg);--color-table-row-selected:var(--color-primary-soft);--color-overlay:rgb(0 0 0 / 55%);--color-focus:var(--color-primary)';
const adaptive = dark => {
  const prefix = dark ? 'dark' : 'light';
  return `--color-bg:var(--hue-${prefix}-canvas);--color-surface:var(--hue-${prefix}-surface);--color-surface-raised:var(--hue-${prefix}-raised);--color-surface-sunken:var(--hue-${prefix}-sunken);--color-surface-overlay:var(--hue-${prefix}-raised);--color-header:var(--hue-${prefix}-header);--color-sidebar:var(--hue-${prefix}-sidebar);--color-footer:var(--hue-${prefix}-header);--color-input-bg:var(--hue-${prefix}-input);--color-input-border:var(--hue-${prefix}-strong);--color-border:var(--hue-${prefix}-border);--color-border-strong:var(--hue-${prefix}-strong);--color-divider:var(--hue-${prefix}-border);--color-hover-bg:var(--hue-${prefix}-hover-bg);--color-active-bg:var(--hue-${prefix}-selected);--color-selected-bg:var(--hue-${prefix}-selected);--color-table-header:var(--hue-${prefix}-table);--color-table-row-hover:var(--hue-${prefix}-hover-bg);--color-table-row-selected:var(--hue-${prefix}-selected)`;
};
const rules = [`:root{--color-primary-foreground:#fff;--color-primary-active:#163d95;--color-primary-soft:#e7efff;--color-primary-border:#245bd6;--color-link-hover:#1949b5;--color-danger-foreground:#fff;--color-accent:var(--color-primary);--color-accent-foreground:var(--color-primary-foreground);--color-accent-muted:var(--color-primary-soft);--color-accent-soft:var(--color-primary-soft);--color-accent-border:var(--color-primary-border);--color-selected-bg:var(--color-primary-soft);--color-selected-foreground:var(--color-primary);--color-selected-border:var(--color-primary-border);${defaults}}`,
  `:root[data-theme=dark]{--color-primary-foreground:#101622;--color-primary-active:#c9d9ff;--color-primary-soft:#253b60;--color-primary-border:#8aafff;--color-link-hover:#d0dfff;--color-danger-foreground:#101622}`,
  `@media(prefers-color-scheme:dark){:root[data-theme=system]{--color-primary-foreground:#101622;--color-primary-active:#c9d9ff;--color-primary-soft:#253b60;--color-primary-border:#8aafff;--color-link-hover:#d0dfff;--color-danger-foreground:#101622}}`,
  `:root[data-theme-hue]{${adaptive(false)};--color-primary:var(--hue-light-primary);--color-primary-hover:var(--hue-light-hover);--color-primary-active:var(--hue-light-active);--color-primary-soft:var(--hue-light-soft);--color-primary-border:var(--hue-light-primary);--color-link:var(--hue-light-primary);--color-link-hover:var(--hue-light-hover);--focus-ring:0 0 0 3px var(--hue-light-soft)}`,
  `:root[data-theme=dark][data-theme-hue]{${adaptive(true)};--color-primary:var(--hue-dark-primary);--color-primary-hover:var(--hue-dark-hover);--color-primary-active:var(--hue-dark-active);--color-primary-soft:var(--hue-dark-soft);--color-primary-border:var(--hue-dark-primary);--color-primary-foreground:#101622;--color-link:var(--hue-dark-primary);--color-link-hover:var(--hue-dark-hover);--focus-ring:0 0 0 3px var(--hue-dark-soft)}`,
  `@media(prefers-color-scheme:dark){:root[data-theme=system][data-theme-hue]{${adaptive(true)};--color-primary:var(--hue-dark-primary);--color-primary-hover:var(--hue-dark-hover);--color-primary-active:var(--hue-dark-active);--color-primary-soft:var(--hue-dark-soft);--color-primary-border:var(--hue-dark-primary);--color-primary-foreground:#101622;--color-link:var(--hue-dark-primary);--color-link-hover:var(--hue-dark-hover);--focus-ring:0 0 0 3px var(--hue-dark-soft)}}`];

let minimumContrast = Infinity;
for (let hue = 0; hue < 360; hue++) {
  const light = primary(hue, white, 6.2, 'dark');
  const lightHover = primary(hue, white, 7, 'dark');
  const lightActive = primary(hue, white, 8, 'dark');
  const dark = primary(hue, darkSurface, 6.2, 'light');
  const darkHover = primary(hue, darkSurface, 7, 'light');
  const darkActive = primary(hue, darkSurface, 8, 'light');
  const lightSoft = soft(white, light);
  const darkSoft = soft(darkSurface, dark);
  const surfaces = { light: surfacePalette(hue, false), dark: surfacePalette(hue, true) };
  for (const [mode, palette] of Object.entries(surfaces)) {
    const foreground = mode === 'light' ? [23, 32, 51] : [237, 242, 250];
    const accent = mode === 'light' ? light : dark;
    if (contrast(foreground, palette.canvas) < 4.5 || contrast(foreground, palette.surface) < 4.5 || contrast(foreground, palette.input) < 4.5 || contrast(palette.strong, palette.input) < 3 || contrast(accent, palette.selected) < 4.5) {
      throw new Error(`Palette contrast needs adjustment for ${mode} hue ${hue}`);
    }
  }
  minimumContrast = Math.min(minimumContrast, contrast(light, white), contrast(dark, darkSurface), contrast(light, lightSoft), contrast(dark, darkSoft));
  const surfaceTokens = Object.entries(surfaces).flatMap(([mode, colors]) => Object.entries(colors).map(([role, color]) => `--hue-${mode}-${role}:${hex(color)}`)).join(';');
  const rule = `:root[data-theme-hue="${hue}"]{--hue-light-primary:${hex(light)};--hue-light-hover:${hex(lightHover)};--hue-light-active:${hex(lightActive)};--hue-light-soft:${hex(lightSoft)};--hue-dark-primary:${hex(dark)};--hue-dark-hover:${hex(darkHover)};--hue-dark-active:${hex(darkActive)};--hue-dark-soft:${hex(darkSoft)};${surfaceTokens}}`;
  const names = [...rule.matchAll(/(--hue-[\w-]+):/g)].map(match => match[1]);
  if (new Set(names).size !== names.length) throw new Error(`Duplicate hue token for ${hue}`);
  rules.push(rule);
}

rules.push(`.button-primary,.button-primary:visited,.button-primary:hover{color:var(--color-primary-foreground)}.button-primary:active{background:var(--color-primary-active)}a:where(:not(.button):not(.nav-link):not(.dropdown-option):not(.brand):not(.stat-card)):hover{color:var(--color-link-hover)}.nav-link:hover,.nav-link[aria-current=page],.admin-sidebar a:hover,.admin-sidebar a[aria-current=page],.account-nav a:hover,.account-nav a[aria-current=page]{background:var(--color-selected-bg);color:var(--color-selected-foreground)}.button-tertiary,.button-tertiary:visited{background:var(--color-primary-soft)}.pagination>span{padding:var(--space-1) var(--space-2);border-radius:var(--radius-sm);background:var(--color-selected-bg);color:var(--color-selected-foreground)}.brand span{color:var(--color-accent)}`);
rules.push(`.site-header{background:var(--color-header)}.site-footer{background:var(--color-footer)}.admin-sidebar{background:var(--color-sidebar)}.panel{background:var(--color-surface-raised)}.dropdown-menu,.modal{background:var(--color-surface-overlay);border-color:var(--color-border-strong)}input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=range]),select,textarea{background:var(--color-input-bg);border-color:var(--color-input-border)}th{background:var(--color-table-header)}tbody tr:hover{background:var(--color-table-row-hover)}tbody tr[aria-selected=true]{background:var(--color-table-row-selected)}.recent-row,.role-assignment,.session-row,.permission-list li,th,td{border-color:var(--color-divider)}.button-secondary:hover,.button-ghost:hover,.dropdown-trigger:hover,.dropdown-trigger[aria-expanded=true],.dropdown-option:hover,.dropdown-option:focus-visible{background:var(--color-hover-bg)}.session-current{background:var(--color-active-bg)}.modal::backdrop{background:var(--color-overlay)}.button-danger,.button-danger:visited{color:var(--color-danger-foreground)}.button:disabled,.dropdown-trigger:disabled{opacity:.55}.button-primary:focus-visible,.button-danger:focus-visible{outline-color:var(--color-focus)}.button-secondary,.dropdown-trigger,.account-nav a{border-color:var(--color-border-strong)}`);
rules.push(`input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=range]):invalid:not(:placeholder-shown),textarea:invalid:not(:placeholder-shown){border-color:var(--color-danger)}`);
rules.push(`.theme-hue-trigger{min-width:var(--control-height);padding:0 var(--space-2)}.theme-hue-trigger .icon{color:var(--color-primary)}.theme-hue-swatch{display:inline-block;width:.6rem;height:.6rem;border-radius:50%;background:var(--color-primary);border:1px solid var(--color-primary-border)}.theme-hue-menu{width:min(20rem,calc(100vw - 1.5rem));max-width:calc(100vw - 1.5rem);padding:var(--space-4)}.theme-hue-menu h2{font-size:1rem;margin-bottom:var(--space-3)}.theme-hue-control{display:grid;gap:var(--space-3);min-width:0}.theme-hue-heading{display:flex;align-items:center;gap:var(--space-2)}.theme-hue-heading label{display:inline;font-weight:var(--weight-medium);margin-right:auto}.theme-hue-heading output{font-variant-numeric:tabular-nums;color:var(--color-primary);background:var(--color-selected-bg);border:1px solid var(--color-selected-border);border-radius:var(--radius-sm);padding:var(--space-1) var(--space-2);font-weight:var(--weight-bold)}.theme-hue-control .alert{margin:0}.hue-global-message{margin-top:var(--space-2)}.theme-hue-reset{padding:0 var(--space-2);color:var(--color-primary);background:var(--color-selected-bg);border-color:var(--color-selected-border)}.theme-hue-reset:hover{background:var(--color-hover-bg)}.theme-hue-range{appearance:none;width:100%;min-width:0;height:1.5rem;padding:0;border:0;background:transparent;cursor:pointer;touch-action:none}.theme-hue-range::-webkit-slider-runnable-track{height:.75rem;border-radius:999px;background:linear-gradient(to right,#d77f89 0%,#d9a36f 12%,#c3bd74 23%,#8cba81 35%,#72b9a8 48%,#79abc8 61%,#9296cb 73%,#b994c4 85%,#d77f89 100%)}.theme-hue-range::-moz-range-track{height:.75rem;border-radius:999px;background:linear-gradient(to right,#d77f89 0%,#d9a36f 12%,#c3bd74 23%,#8cba81 35%,#72b9a8 48%,#79abc8 61%,#9296cb 73%,#b994c4 85%,#d77f89 100%)}.theme-hue-range::-webkit-slider-thumb{appearance:none;width:1.25rem;height:1.25rem;margin-top:-.25rem;border:3px solid #fff;border-radius:50%;background:#172033;box-shadow:0 0 0 2px #172033}.theme-hue-range::-moz-range-thumb{width:.95rem;height:.95rem;border:3px solid #fff;border-radius:50%;background:#172033;box-shadow:0 0 0 2px #172033}.theme-hue-range:focus-visible{outline:2px solid var(--color-primary);outline-offset:4px}.theme-hue-control .button{white-space:normal;text-align:center}`);
rules.push(`@media(max-width:600px){.preference-controls{flex-wrap:wrap}.theme-hue-menu{position:fixed;left:.75rem;right:.75rem;top:8rem;width:auto;max-width:none}}`);

writeFileSync(destination, `${rules.join('\n')}\n`);
process.stdout.write(`Generated ${rules.length} CSS rules; minimum calculated accent contrast ${minimumContrast.toFixed(2)}:1\n`);
