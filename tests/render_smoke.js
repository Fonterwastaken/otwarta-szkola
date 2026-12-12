/* Rendering smoke tests in a Node VM; not a browser or layout test. */
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.join(__dirname,'..');let state=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const app={innerHTML:''};const document={querySelector:s=>s==='#app'?app:{},documentElement:{dataset:{}},addEventListener(){}};
let source=fs.readFileSync(path.join(root,'web/app.js'),'utf8').split('(async()=>{try{const config=')[0];
let ctx=vm.createContext({document,window:{addEventListener(){}},console,Date,JSON,Intl});
vm.runInContext(source+'\n'+fs.readFileSync(path.join(root,'web/features.js'),'utf8'),ctx);
for(let v of state){ctx.incoming=v;vm.runInContext("S=incoming;child=S.students[0]?.id;group=S.groups[0]?.id;subject=S.subjects[0]?.id;preview=null",ctx);let pages=vm.runInContext('navs[currentRole()].map(x=>x[0])',ctx);for(let p of pages){ctx.target=p;vm.runInContext('page=target;render()',ctx);assert.ok(app.innerHTML.includes('<h1>'),v.me.id+' '+p);assert.ok(!app.innerHTML.includes('undefined · undefined'),v.me.id+' '+p)}}
console.log(`Rendered ${state.length} role/fixture states across their navigation routes (Node VM only).`);
