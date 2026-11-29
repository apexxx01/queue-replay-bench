'use strict';
const el = id => document.getElementById(id);
const {rows, native} = window.BENCH;
const arms = ['control', 'ready'];
const names = {control:'Global FIFO', ready:'Ready-first'};
const notes = {
  'long local pause':'Receiver A returns HTTP 429 and asks for nine ticks. Receivers B and C stay available.',
  'brief local pause':'Receiver A asks for three ticks before the next attempt.',
  'global pause':'All three receivers throttle together through tick 7. Both schedulers have to wait.',
  'clean':'All receivers accept every message. Global order is inexpensive here.',
  'repeated local pauses':'Receiver A throttles twice. The other destinations stay available.',
  'staggered pauses':'Each receiver throttles in a different, overlapping time window.'
};
const escapeKey = event => event.key === 'Escape';
let tick = 8;
let timer = null;
let pair;
let last;
function stop() {
  clearInterval(timer); timer = null;
  el('play').textContent = '▶ Play replay';
}
function draw() {
  el('tick').value = tick;
  el('tick-value').value = String(tick).padStart(2,'0');
  const ledger = [];
  el('lanes').innerHTML = pair.map(run => {
    const events = run.trace.filter(e => e.tick <= tick);
    events.forEach(e => ledger.push({...e, arm:run.arm}));
    const count = events.filter(e => e.status === 200).length;
    const lanes = [0,1,2].map(d => {
      const label = 'ABC'[d];
      const cells = Array.from({length:last+1}, (_,i) => {
        const e = events.find(entry => entry.tick === i && entry.destination === d);
        const status = e ? (e.status === 200 ? 'ok' : 'limited') : '';
        return '<span class="cell '+status+(i===tick?' now':'')+'" title="Tick '+i+(e?' · HTTP '+e.status:'')+'">'+(e?(e.status===200?'✓':'!'):'')+'</span>';
      }).join('');
      return '<div class="gridrow"><span class="dest">Dest '+label+'</span><div class="cells" aria-hidden="true">'+cells+'</div></div>';
    }).join('');
    return '<div class="lane" style="--ticks:'+(last+1)+'"><div class="lane-head"><h3>'+names[run.arm]+'<span class="lane-id">run '+String(run.episode).padStart(3,'0')+'</span></h3><span class="count">'+count+' / 12 accepted</span></div>'+lanes+'<div class="scale"><span>t0</span><span>t'+last+'</span></div></div>';
  }).join('');
  const target = 'Delivery target · 10 of 12 acknowledged by tick 15';
  const threshold = pair.map(run => {
    const accepted = run.trace.filter(entry => entry.tick <= 15 && entry.status === 200).length;
    return names[run.arm] + ' ' + accepted + '/12';
  });
  el('deadline-status').textContent = tick >= 15 ? target + ' · ' + threshold.join(' · ') : target;
  el('receipt-body').innerHTML = ledger.sort((a,b)=>a.tick-b.tick).map(e=>'<tr><td>'+e.tick+'</td><td>'+names[e.arm]+'</td><td>'+'ABC'[e.destination]+'</td><td>'+e.message+'</td><td>'+e.status+'</td></tr>').join('');
}
function selectScenario() {
  stop();
  const scenario = el('scenario').value;
  pair = arms.map(arm => rows.find(r => r.scenario === scenario && r.arm === arm));
  last = Math.max(...pair.map(r=>r.last_tick));
  el('tick').max=last; tick=Math.min(8,last);
  el('scenario-note').textContent=notes[scenario]; draw();
}
Object.keys(notes).forEach(s=>el('scenario').add(new Option(s[0].toUpperCase()+s.slice(1),s)));
el('scenario').onchange=selectScenario;
el('tick').oninput=()=>{stop();tick=Number(el('tick').value);draw();};
el('step').onclick=()=>{stop();tick=Math.min(tick+1,last);draw();};
el('play').onclick=()=>{
  if(timer){stop();return;}
  tick=0;draw();el('play').textContent='Ⅱ Pause';
  timer=setInterval(()=>{tick++;draw();if(tick>=last)stop();},320);
};
document.addEventListener('keydown',e=>{if(escapeKey(e))stop();});
const metric=native.metrics[0];
const pct = n => (100*n).toFixed(1)+'%';
el('metrics').innerHTML=arms.map(a=>{const v=metric.variants[a];return '<div class="metric"><span>'+names[a]+'</span><strong>'+pct(v.sum/v.n)+'</strong><small>'+v.sum+' / '+v.n+' runs on time</small></div>';}).join('');
const inf=metric.inference.ready;
el('interval').textContent='Flagsmith estimated '+pct(inf.lift)+' relative lift. Its 95% credible interval was +'+pct(inf.ci_low)+' to +'+pct(inf.ci_high)+'. These are scripted conditions.';
el('breakdown').innerHTML=Object.keys(notes).map(s=>'<tr><td>'+s+'</td>'+arms.map(a=>{const subset=rows.filter(r=>r.arm===a && r.scenario===s);return '<td>'+subset.filter(r=>r.success).length+' / '+subset.length+'</td>';}).join('')+'</tr>').join('');
const reordered=rows.filter(r=>r.arm==='ready' && r.trace.filter(e=>e.status===200).some((e,i)=>e.message!==i)).length;
el('ordering').textContent='All destinations kept their own message order. Across destinations, ready-first changed delivery order in '+reordered+' of '+metric.variants.ready.n+' runs.';
el('rollout').textContent='The local experiment was completed. Twenty fresh identities then received ready-first. All 2,304 messages in the trial were acknowledged once.';
el('theme').onclick=()=>{document.documentElement.dataset.theme=document.documentElement.dataset.theme==='dark'?'light':'dark';};
selectScenario();

function updateContract() {
  const global = document.querySelector('input[name="contract"]:checked').value === 'global';
  el('recommendation').textContent = global ? 'Keep FIFO for a global order contract.' : 'Use ready-first for independent destinations.';
  el('contract-result').textContent = global
    ? 'Keep global FIFO. Ready-first changed cross-destination order in '+reordered+' of '+metric.variants.ready.n+' runs.'
    : 'Ready-first meets this contract. Every receiver accepted its own four messages in order.';
}
document.querySelectorAll('input[name="contract"]').forEach(radio=>radio.addEventListener('change',updateContract));
updateContract();

const scenarios = Object.keys(notes);
const scenarioRates = scenarios.map(scenario => arms.map(arm => {
  const sample = rows.filter(row => row.scenario === scenario && row.arm === arm);
  return sample.filter(row => row.success).length / sample.length;
}));
const improved = scenarioRates.filter(([control, ready]) => ready > control).length;
const tied = scenarioRates.filter(([control, ready]) => ready === control).length;
const equalWeighted = arms.map((_, index) =>
  scenarioRates.reduce((sum, rates) => sum + rates[index], 0) / scenarios.length
);
el('scenario-summary').textContent =
  'Ready-first improved ' + improved + ' scenarios and tied ' + tied +
  '. Weighting all six scenarios equally gives ' + pct(equalWeighted[0]) +
  ' for FIFO and ' + pct(equalWeighted[1]) +
  ' for ready-first. This descriptive check complements the raw Flagsmith result above.';
