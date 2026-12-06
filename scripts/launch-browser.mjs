import {chromium} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {showreelRoutes, verifyShowreelControls} from './showreel-controls.mjs';
import {elementOverflow} from './element-overflow.mjs';
import fs from 'node:fs/promises';import path from 'node:path';
async function captureGallery(page, width) {
  await page.locator('img[loading="lazy"]').evaluateAll(images => {
    images.forEach(image => { image.loading = 'eager'; });
  });
  await page.waitForFunction(() => [...document.images].every(image => image.complete && image.naturalWidth > 0));
  try {
    await page.screenshot({
      path: `test-results/demos-gallery-${width}.png`,
      fullPage: true,
      animations: 'disabled',
      timeout: 20000,
    });
  } catch (error) {
    if (error.name !== 'TimeoutError') throw error;
    console.warn(`Gallery screenshot timed out at ${width}px. The image, axe and overflow checks still run.`);
  }
}

const root=path.resolve('_site');
async function html(dir){const out=[];for(const e of await fs.readdir(dir,{withFileTypes:true})){const p=path.join(dir,e.name);if(e.isDirectory())out.push(...await html(p));else if(e.name.endsWith('.html'))out.push(path.relative(root,p).split(path.sep).join('/'));}return out.sort();}
const all=await html(root);const arg=n=>process.argv.find(v=>v.startsWith(n+'='))?.split('=')[1];const width=Number(arg('--width')||320);const [part,total]=(arg('--shard')||'1/1').split('/').map(Number);const targets=all.filter((name,i)=>arg('--route')?name===arg('--route'):i%total===part-1);const findings=[];
const completed=[];
const renderProfiles={};
await fs.mkdir('test-results',{recursive:true});
const saveProgress=()=>fs.writeFile(`test-results/axe-${width}-${part}.json`,JSON.stringify({width,routes:targets,completed,renderProfiles,findings},null,2)+'\n');
await saveProgress();
const browser=await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try{const ctx=await browser.newContext({viewport:{width,height:900},reducedMotion:'reduce'});
await ctx.route('**/*',async r=>{const u=new URL(r.request().url());if(u.hostname!=='ew.test'){
 const fixtures={'/react@18.3.1/umd/react.production.min.js':'node_modules/react/umd/react.production.min.js','/react-dom@18.3.1/umd/react-dom.production.min.js':'node_modules/react-dom/umd/react-dom.production.min.js','/@babel/standalone@7.29.0/babel.min.js':'node_modules/@babel/standalone/babel.min.js','/three@0.160.0/build/three.min.js':'node_modules/three/build/three.min.js'};
 if(u.hostname==='unpkg.com'&&fixtures[u.pathname])return r.fulfill({path:path.resolve(fixtures[u.pathname]),contentType:'text/javascript',headers:{'access-control-allow-origin':'*'}});
 if(u.hostname==='fonts.googleapis.com')return r.fulfill({body:'',contentType:'text/css'});
 return r.abort();
}let f=path.resolve(root,'.'+decodeURIComponent(u.pathname));if(f!==root&&!f.startsWith(root+path.sep))return r.abort();try{if((await fs.stat(f)).isDirectory())f=path.join(f,'index.html');await r.fulfill({path:f,contentType:({'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml','.png':'image/png','.webp':'image/webp','.jpg':'image/jpeg','.woff2':'font/woff2'})[path.extname(f)]||'application/octet-stream'});}catch{await r.fulfill({status:404,body:'Missing'});}});
if(width<700){const probe=await ctx.newPage();await probe.goto('https://ew.test/',{waitUntil:'load'});await probe.evaluate(()=>{document.body.style.overflowX='hidden';const el=document.createElement('div');el.id='negative-wide';el.style.cssText='width:600px;height:20px';document.body.append(el);});if(!(await probe.evaluate(elementOverflow)).some(e=>e.id==='negative-wide'))throw new Error('Hidden-body negative overflow was missed');console.log('Planted hidden-body overflow detected at '+width);
await probe.goto('https://ew.test/',{waitUntil:'load'});
await probe.evaluate(()=>{document.documentElement.style.overflowX='visible';document.body.style.overflowX='visible';const wrapper=document.createElement('div');wrapper.style.opacity='0';wrapper.innerHTML='<div id="transparent-wide" style="width:600px;height:20px"></div>';document.body.append(wrapper);});
const transparentGeometry=await probe.evaluate(()=>document.documentElement.scrollWidth);
const transparentElements=await probe.evaluate(elementOverflow);
if(transparentElements.some(e=>e.id==='transparent-wide')||!(transparentElements.length>0||transparentGeometry>width+1)||transparentGeometry<=width+1)throw new Error('Transparent-wrapper layout overflow negative failed');
console.log('Planted transparent-wrapper document overflow detected at '+width);
await probe.goto('https://ew.test/demos/orbit-census/',{waitUntil:'load'});
await probe.evaluate(()=>{const label=document.createElement('div');label.className='lab3';label.style.cssText='position:absolute;left:0;top:0';label.innerHTML='<button id="label-wide-control" style="width:600px;height:20px">Wide control</button>';document.body.append(label);});
if(!(await probe.evaluate(elementOverflow)).some(e=>e.id==='label-wide-control'))throw new Error('Interactive globe-label negative failed');
console.log('Planted interactive globe-label overflow detected at '+width);await probe.close();}
for(const target of targets){const p=await ctx.newPage();p.setDefaultTimeout(15000);const runtimeErrors=[];if(showreelRoutes.has(target)){p.on('pageerror',e=>runtimeErrors.push(e.message));p.on('console',m=>{if(m.type()==='error')runtimeErrors.push(m.text());});}try{const auditUrl=new URL(target,'https://ew.test/');if(target==='demos/windfield/index.html'){auditUrl.searchParams.set('q','low');renderProfiles[target]='supported q=low; viewport and accessibility rules unchanged';}if(target==='demos/living-scene/index.html'){auditUrl.searchParams.set('detail','5');renderProfiles[target]='supported detail=5 (Lowest) for software WebGL; viewport, accessibility rules and real control assertions unchanged';}await p.goto(auditUrl.href,{waitUntil:'domcontentloaded',timeout:20000});await p.waitForTimeout(500);const mount={'demos/atmosphere/index.html':'root','demos/chronicles-of-bone/index.html':'root','demos/solar-system-field-lab/index.html':'app-root'}[target];if(mount)await p.waitForFunction(id=>document.getElementById(id)?.children.length>0,mount);const count=await p.locator('a[href],button,input,select,textarea,[tabindex="0"]').evaluateAll(nodes=>nodes.filter(n=>!n.disabled&&n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden').length);for(let k=0;k<Math.min(3,count);k++){await p.keyboard.press('Tab');const focus=await p.evaluate(()=>{const n=document.activeElement,r=n?.getBoundingClientRect();return {tag:n?.tagName,visible:!!r&&r.width>0&&r.height>0&&getComputedStyle(n).visibility!=='hidden'};});if(['BODY','HTML'].includes(focus.tag)||!focus.visible)throw new Error('Keyboard Tab did not reach a visible control');}if(target==='demos/index.html')await captureGallery(p,width);const a=await new AxeBuilder({page:p}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']).analyze();const bad=a.violations.filter(v=>['serious','critical'].includes(v.impact)).map(v=>({id:v.id,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}));const geometry=await p.evaluate(()=>({width:innerWidth,html:document.documentElement.scrollWidth,body:document.body.scrollWidth}));const elementFindings=await p.evaluate(elementOverflow);const overflow=elementFindings.length>0 || geometry.html>width+1;if(bad.length||overflow)findings.push({target,width,bad,overflow,geometry,elementFindings,textOverflow:overflow?await p.evaluate(()=>{const out=[];const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);while(w.nextNode()){const n=w.currentNode;if(!n.textContent.trim()||['SCRIPT','STYLE'].includes(n.parentElement.tagName))continue;const r=document.createRange();r.selectNodeContents(n);if([...r.getClientRects()].some(r=>r.right>innerWidth+1))out.push({text:n.textContent.slice(0,80),parent:n.parentElement.className});}return out.slice(0,8);}):[],wide:overflow?await p.evaluate(()=>[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.right>innerWidth+1||r.left< -1}).slice(0,12).map(e=>({tag:e.tagName,cls:e.className,width:e.getBoundingClientRect().width,left:e.getBoundingClientRect().left,text:e.textContent.slice(0,60)}))):[]});if(showreelRoutes.has(target)){await verifyShowreelControls(p,target);if(runtimeErrors.length)throw Error(runtimeErrors.join('; '));}console.log(`${target} ${width}px: ${bad.length} axe rules, overflow=${overflow}`);}catch(e){if(showreelRoutes.has(target))await p.screenshot({path:`test-results/failure-${target.split('/')[1]}-${width}.png`}).catch(()=>{});findings.push({target,width,error:e.message,runtimeErrors});}finally{completed.push(target);await saveProgress();await p.close();}}
await ctx.close();}finally{await browser.close();}
await saveProgress();if(findings.length){console.error(JSON.stringify(findings,null,2));process.exitCode=1;}else console.log(`All ${targets.length}/${all.length} routes passed at ${width}px (shard ${part}/${total})`);
