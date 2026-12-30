// Static craft rules for this page. Each rule names what it protects; a failure prints the file, the line and the text.
// Run: node demos/hypocentre/tools/lint-craft.mjs   (exit code 1 on any failure)
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = f => readFileSync(join(root, f), 'utf8');
const css = read('styles.css'), html = read('index.html');
const js = readdirSync(join(root, 'src')).filter(f => f.endsWith('.js')).map(f => ['src/' + f, read('src/' + f)]);
const fails = [], counts = {};
const lineOf = (text, index) => text.slice(0, index).split('\n').length;
function rule(name, file, text, re, ok = () => false) {
  counts[name] = counts[name] || 0;
  for (const m of text.matchAll(re)) { counts[name]++; if (!ok(m)) fails.push(`${name}\n    ${file}:${lineOf(text, m.index)}  ${m[0].slice(0, 110)}`); }
}
const cssNoComments = css.replace(/\/\*[\s\S]*?\*\//g, m => m.replace(/[^\n]/g, ' '));

// Structure: a stray closing brace silently swallows the rule after it, so every brace in the style sheet must pair up.
{ const name = 'every brace in the style sheet pairs up', bare = cssNoComments.replace(/(["'])(?:(?!\1)[^\\\n]|\\.)*\1/g, m => ' '.repeat(m.length)); counts[name] = 0; let depth = 0;
  for (let i = 0; i < bare.length; i++) { const ch = bare[i]; if (ch === '{') { depth++; counts[name]++; } else if (ch === '}') { if (--depth < 0) { fails.push(`${name}\n    styles.css:${lineOf(bare, i)}  a closing brace with nothing open`); depth = 0; } } }
  if (depth) fails.push(`${name}\n    styles.css  ${depth} left open at the end`); }

// Motion
rule('never "transition: all"', 'styles.css', cssNoComments, /transition(-property)?\s*:[^;}]*\ball\b[^;}]*/g);
rule('transitions and animations run 300 ms or less', 'styles.css', cssNoComments, /(?:transition|animation)(?:-duration)?\s*:[^;}]*/g,
  m => [...m[0].matchAll(/(\d*\.?\d+)(ms|s)\b/g)].every(t => (t[2] === 's' ? +t[1] * 1000 : +t[1]) <= 300));
rule('only transform, opacity and colour are animated, never layout', 'styles.css', cssNoComments, /transition\s*:[^;}]*/g,
  m => !/\b(width|height|inline-size|block-size|top|left|right|bottom|inset|margin|padding|font-size)\b/.test(m[0]));
rule('nothing grows from scale(0)', 'styles.css', cssNoComments, /scale\(\s*0(\.0+)?\s*\)/g);
rule('a pressed control scales to 0.97', 'styles.css', cssNoComments, /:active\s*\{[^}]*\}/g, m => !/scale\(/.test(m[0]) || /scale\(0\.97\)/.test(m[0]));
rule('reduced motion is honoured in the style sheet', 'styles.css', css, /^[\s\S]*$/g, m => /prefers-reduced-motion:\s*reduce/.test(m[0]));
for (const [f, t] of js) rule('no animation library and no setInterval-driven motion', f, t, /\bsetInterval\s*\(|from ['"](gsap|animejs|framer-motion|motion)['"]/g);

// Type
rule('no font weight below 400', 'styles.css', cssNoComments, /font(?:-weight)?\s*:\s*[^;}]*/g, m => { const w = m[0].match(/(?:font-weight\s*:\s*|font\s*:\s*(?:italic\s+|normal\s+)*)(\d{3})\b/); return !w || +w[1] >= 400; });
rule('numbers in the table use tabular numerals', 'styles.css', css, /^[\s\S]*$/g, m => /font-variant-numeric:\s*[^;]*tabular-nums/.test(m[0]));
rule('headlines are balanced', 'styles.css', css, /^[\s\S]*$/g, m => /text-wrap:\s*balance/.test(m[0]));
const seen = html.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>|<[^>]*>/g, m => m.replace(/[^\n]/g, ' '));
rule('no straight quotes in text a person reads (page)', 'index.html', seen, /["']/g);
rule('no three full stops in place of an ellipsis (page)', 'index.html', seen, /\.\.\./g);
for (const [f, t] of [['index.html', html], ['styles.css', css], ...js, ['DESIGN.md', read('DESIGN.md')], ['LEDGER.md', read('LEDGER.md')]]) rule('no em dashes anywhere', f, t, /\u2014/g);
// Strings a person reads in script: titles, placeholders and text set from code.
for (const [f, t] of js) rule('no three full stops in place of an ellipsis (script strings)', f, t, /(['"`])(?:(?!\1)[^\\\n]|\\.)*\.\.\.(?:(?!\1)[^\\\n]|\\.)*\1/g, m => /^['"`]\.\.\.|\[\.\.\.|\(\.\.\./.test(m[0]));

// Colour and depth
rule('colours are written in OKLCH (no hex, rgb or hsl in the style sheet)', 'styles.css', cssNoComments, /#[0-9a-fA-F]{3,8}\b|\b(?:rgb|rgba|hsl|hsla)\(/g);
rule('shadows have two layers', 'styles.css', cssNoComments, /box-shadow\s*:\s*[^;}]*/g, m => /none|inset/.test(m[0]) || /:\s*0 0 0 \d/.test(m[0]) /* a ring, not a lift */ || m[0].split(/,(?![^(]*\))/).length >= 2);

// Focus and input
rule('every outline removed is replaced for keyboard focus', 'styles.css', cssNoComments, /([^{}]+)\{[^}]*outline\s*:\s*(?:none|0)\b[^}]*\}/g,
  m => { const sel = m[1].trim().split(',')[0].trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); return new RegExp(sel + '[^{}]*:focus-visible|\\[tabindex="-1"\\]').test(cssNoComments) || /scroller|pal-input|#stage/.test(m[1]) /* not focus stops, or focus shown another way */; });
rule('a focus-visible style exists for rows, buttons and the palette', 'styles.css', css, /^[\s\S]*$/g, m => (m[0].match(/:focus-visible/g) || []).length >= 4);
rule('selection is styled', 'styles.css', css, /^[\s\S]*$/g, m => /::selection/.test(m[0]));

// Run time
for (const [f, t] of [['index.html', html], ['styles.css', cssNoComments], ...js]) rule('no request leaves this site', f, t, /(?:src|href)\s*=\s*["']https?:\/\/[^"']*|url\(\s*["']?https?:\/\/[^)]*|fetch\(\s*["'`]https?:\/\/[^"'`]*|import\s[^;]*["']https?:\/\/[^"']*/g);
for (const [f, t] of js) rule('no console output left in the page script (errors aside)', f, t, /console\.(log|debug|info|warn)\(/g);

const names = Object.keys(counts);
console.log(`${names.length} rules over styles.css, index.html and ${js.length} scripts`);
if (fails.length) { console.log(`\n${fails.length} failure${fails.length > 1 ? 's' : ''}:\n`); for (const f of fails) console.log('  ' + f); process.exit(1); }
console.log('all rules hold');
