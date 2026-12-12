import test from 'node:test';import assert from 'node:assert/strict';import * as M from '../../designer/v3/model.mjs';import * as P from '../../designer/v3/presentation.mjs';import {styleFor} from '../../designer/v3/layout.mjs';
test('preferences default to Basic, persist separately, and tolerate storage failure',()=>{const data=new Map(),storage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)};const p=new P.EditorPreferences('isolated',storage);assert.equal(p.value.detail,0);p.set({detail:2});assert.equal(new P.EditorPreferences('isolated',storage).value.detail,2);assert.ok(!JSON.stringify(M.defaults()).includes('leftTab'));let message='';const failed=new P.EditorPreferences('failed',{getItem(){throw Error('blocked');},setItem(){throw Error('full');}},m=>message=m);failed.set({detail:1});assert.equal(failed.value.detail,1);assert.match(message,/session/);});
test('every registry and style property has presentation metadata',()=>{for(const [type,d]of Object.entries(M.registry))for(const key of d.properties){assert.ok(P.properties[key],type+': '+key);assert.ok([0,1,2].includes(P.properties[key].minimumDetail));}for(const key of Object.keys(M.defaultStyle))assert.ok(P.properties['style.'+key]);});
test('numeric appearance presets remove conflicting legacy panel variants',()=>{const w=M.widget('number','inset'),t=M.starter();for(const effect of P.appearancePresets){const geometry=[w.x,w.y,w.w,w.h],signal=w.signal;P.applyAppearance(w,effect);assert.equal(P.effectiveAppearance(w,styleFor(t,w)),effect);assert.deepEqual([w.x,w.y,w.w,w.h],geometry);assert.equal(w.signal,signal);} });
test('warning presentation converts thresholds and reverses reciprocal comparisons',()=>{const v=M.vehicle(),w=M.widget('warning');v.units.temperature='F';w.warning={mode:'custom',threshold:100,direction:'above'};assert.deepEqual(P.warningPresentation(w,v),{unit:'°F',threshold:212,direction:'above'});P.setWarningPresentation(w,v,194,'below');assert.equal(w.warning.threshold,90);w.signal='consumption';w.warning={mode:'custom',threshold:10,direction:'above'};v.units.consumption='mpg UK';assert.equal(P.warningPresentation(w,v).direction,'below');P.setWarningPresentation(w,v,30,'above');assert.equal(w.warning.direction,'below');assert.ok(Math.abs(w.warning.threshold-282.480936/30)<.0001);assert.throws(()=>P.setWarningPresentation(w,v,0,'above'));});
test('every instrument with a caption can drop it in Basic, and then fills the space', async () => {
  const { measurement } = await import('../../designer/v3/layout.mjs');
  const def = P.properties.labelPosition;
  assert.equal(def.minimumDetail, 0);
  assert.equal(def.section, 'content');
  const theme = M.starter(), ctx = { font: '', measureText: (t) => ({ width: String(t).length * 10 }) },
    plotH = (w) => measurement(ctx, w, theme, { vehicle: M.vehicle() }).plot.h;
  for (const type of Object.keys(M.registry)) {
    const w = M.widget(type);
    assert.equal(def.appliesTo(w), !['shape', 'label'].includes(type), type);
    if (['shape', 'label'].includes(type)) continue;
    assert.ok(P.properties.labelMode.appliesTo(w), type);
    const shown = plotH(w);
    w.labelPosition = 'hidden';
    assert.ok(!P.properties.labelMode.appliesTo(w), type + ': no caption, no caption text');
    assert.ok(plotH(w) > shown, type + ': the instrument grows into the caption space');
  }
});
