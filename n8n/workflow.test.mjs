// Offline only. Execute the exported Code nodes on synthetic inputs, never Gmail.
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { test } from 'node:test';

const wf = JSON.parse(readFileSync(new URL('./medisync-automation.json', import.meta.url)));
const nodes = new Map(wf.nodes.map(n => [n.name,n]));
const run = (name, json, request) => {
  const js = nodes.get(name).parameters.jsCode;
  const code = new Function('$input', '$', js);
  return code({first:()=>({json})}, () => ({first:()=>({json:{request}})}))[0].json;
};
const id=randomUUID();
const sample={id,record:randomUUID(),created:'2026-12-26T08:45:00',event:'appointment.confirmed'};
function validate(label,body=sample,key=id,mime='application/json') {
  const stripped=run(label+' envelope',{body,headers:{'content-type':mime,'idempotency-key':key,'x-medisync-secret':'do-not-echo'}});
  assert(!JSON.stringify(stripped).includes('do-not-echo'));
  return run('Validate and set test mode',stripped);
}
const render=(request,body,statusCode=200)=>run('Design email',{statusCode,body},request);

test('three authenticated POST triggers, no credentials, delivery disabled',()=>{
  assert.equal(wf.active,false);
  assert(!wf.meta && !wf.pinData && !wf.staticData);
  assert.equal(wf.nodes.filter(n=>n.type.endsWith('.webhook')).length,3);
  for(const node of wf.nodes){
    assert(!node.credentials);
    const p=node.parameters;
    if(node.type.endsWith('.webhook')){
      assert.equal(p.httpMethod,'POST');
      assert.equal(p.authentication,'headerAuth');
      assert.equal(p.responseMode,'responseNode');
    }
    if(node.type.endsWith('.httpRequest')){
      assert.equal(p.genericAuthType,'httpHeaderAuth');
      assert.equal(p.options.redirect.redirect.followRedirects,false);
      assert(p.url.startsWith('http://127.0.0.1:8000/api/v1/automation/mail/'));
    }
    if(node.type.endsWith('.gmail')){
      assert.equal(p.emailType,'html');
      assert.equal(p.sendTo,'={{ $json.recipient }}');
      assert.equal(node.retryOnFail,false);
    }
  }
  for(const [name,outputs] of Object.entries(wf.connections)){
    assert(nodes.has(name));
    for(const {node} of outputs.main.flat())assert(nodes.has(node));
  }
  assert.equal(wf.connections['Approved live claim?'].main[0][0].node,'Send approved email');
  assert.equal(wf.connections['Approved live claim?'].main[1][0].node,'Preview or skip');
});

test('invalid envelopes, recipients, timestamps, wrong route and retries',()=>{
  assert.equal(validate('Appointments',{...sample,recipient:'bad@example.invalid'}).code,400);
  assert.equal(validate('Appointments',{...sample,dryRun:false}).code,400);
  assert.equal(validate('Appointments',{...sample,created:'2026-02-30T09:00:00'}).code,400);
  assert.equal(validate('Appointments',sample,'mismatch').code,409);
  assert.equal(validate('Appointments',sample,id,'text/plain').code,415);
  assert.equal(validate('Notifications').code,422);
  assert.equal(validate('Daily reports',null).code,400);
  const {request}=validate('Appointments');
  for(const status of ['duplicate','ignored','stale'])assert.equal(render(request,{status}).send,false);
  assert.equal(render(request,{},403).code,403);
  assert.equal(render(request,{status:'claimed',event:sample.event,fields:{}}).send,false);
});

const appointment={doctor:'A <Test> & B',slot:'2027-01-02 10:00',zone:'Asia/Kolkata'};
for(const [label,event,fields] of [
  ['Appointments','appointment.confirmed',appointment],
  ['Appointments','appointment.cancelled',appointment],
  ['Appointments','appointment.reminder',appointment],
  ['Notifications','inventory.low_stock',{item:'Item <Test>',remaining:0,threshold:2}],
  ['Notifications','admin.notice',{issued:'2026-12-25 08:00:00'}],
  ['Daily reports','report.daily',{date:'2026-12-25',bookings:9,receipts:'INR 15.00'}],
]){
  test(event+' preview, escaping and fail-closed dispatch',()=>{
    const {request}=validate(label,{...sample,event});
    assert.equal(request.dryRun,true);
    const preview=render(request,{status:'preview',event,fields});
    assert(!preview.send && !preview.recipient);
    assert(preview.html.includes('<table') && !preview.html.includes('<Test>'));
    if(fields.doctor)assert(preview.html.includes('A &lt;Test&gt; &amp; B'));
    const live={...request,dryRun:false};
    const claimed={status:'claimed',event,fields,id,claim:randomUUID(),recipient:'approved@example.invalid'};
    assert.equal(render(live,claimed).send,true);
    assert.equal(render(live,{...claimed,recipient:'a@example.invalid,b@example.invalid'}).send,false);
    assert.equal(render(request,claimed).send,false);
    assert.equal(render(live,{...claimed,event:'unknown'}).send,false);
  });
}

test('Cloud export differs only in name, instructions and HTTPS callback origin',()=>{
  const cloud=JSON.parse(readFileSync(new URL('./medisync-cloud.json',import.meta.url)));
  assert.equal(cloud.nodes.length,20);
  cloud.name=wf.name;
  for(const n of cloud.nodes){
    if(n.name==='Setup')n.parameters.content=nodes.get(n.name).parameters.content;
    if(n.type.endsWith('.httpRequest')){
      assert.equal(new URL(n.parameters.url).origin,'https://staging.example.invalid');
      n.parameters.url=n.parameters.url.replace('https://staging.example.invalid','http://127.0.0.1:8000');
    }
  }
  assert.deepEqual(cloud,wf);
});
