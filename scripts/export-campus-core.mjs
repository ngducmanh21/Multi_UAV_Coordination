import fs from 'node:fs';
import crypto from 'node:crypto';
import {buildNetwork} from '../web/app/campus-network.js';
const root='web/assets/campus/';
const raw=['airspace.json','collision-source.json'].map(f=>fs.readFileSync(root+f,'utf8'));
const [layout,source]=raw.map(JSON.parse), graph=buildNetwork(layout,source);
const ids=new Map([...graph.nodes.keys()].map((id,i)=>[id,String(i)]));
const data={version:'utc-campus-core-1',sha256:crypto.createHash('sha256').update(raw.join('\n')).digest('hex'),layout,source,
  nodes:Object.fromEntries([...graph.nodes].map(([id,n])=>[ids.get(id),n.p])),
  node_ids:Object.fromEntries(ids),
  edges:graph.edges.map(e=>[ids.get(e.a),ids.get(e.b)]),
  edge_metadata:graph.edges.map(e=>({...e,a:ids.get(e.a),b:ids.get(e.b)})),
  pads:layout.pads.map(p=>({...p,node:ids.get('pad:'+p.id)})),
  action_size:1+Math.max(...[...graph.adj.values()].map(a=>a.length))};
data.asset_sha256=Object.fromEntries(['utc-campus.glb','extension.glb','stands.glb'].map(f=>[f,crypto.createHash('sha256').update(fs.readFileSync(root+f)).digest('hex')]));
data.sha256=crypto.createHash('sha256').update(raw.join('\n')+JSON.stringify([data.nodes,data.edges,data.asset_sha256])).digest('hex');
fs.writeFileSync(root+'network.json',JSON.stringify(data));
console.log('CAMPUS_CORE',Object.keys(data.nodes).length,data.edges.length,data.action_size,data.sha256);
